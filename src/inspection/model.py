"""Frozen multiscale PatchCore variant and two image-level controls."""
import random
from dataclasses import dataclass

import numpy as np
import torch
from torch.nn import functional as F
from torch.utils.data import DataLoader
from torchvision import models
from torchvision.models.feature_extraction import create_feature_extractor
from tqdm.auto import tqdm

from .common import CATEGORIES
from .data import Images


@dataclass(frozen=True)
class Config:
    category:str="bottle"
    method:str="patchcore"
    backbone:str="wide_resnet50_2"
    layers:tuple=("layer2","layer3")
    size:int=224
    batch:int=8
    workers:int=2
    dimension:int=1024
    ratio:float=.1
    capacity:int=25000
    neighbors:int=1
    seed:int=42
    device:str="cuda"
    quantile:float=.95
    pixel_quantile:float=.995
    smoke:bool=True
    amp:bool=False
    half_bank:bool=False
    sampling:str="greedy"

    def __post_init__(self):
        if self.category not in CATEGORIES or self.method not in ("patchcore","global","centroid"):
            raise ValueError("Unknown category or method")
        if self.backbone not in ("wide_resnet50_2","resnet50","resnet18"):
            raise ValueError("Unsupported backbone")
        if not self.layers or not set(self.layers)<={"layer1","layer2","layer3","layer4"}:
            raise ValueError("Use residual stages layer1 through layer4")
        if not (0<self.ratio<=1 and 0<self.quantile<=1 and 0<self.pixel_quantile<=1 and 1<=self.neighbors<=self.capacity and min(self.batch,self.dimension)>0 and 64<=self.size<=1024 and self.sampling in ("greedy","uniform")):
            raise ValueError("Invalid model configuration")

def gpu(device):
    from google.colab import runtime  # noqa: F401
    if torch.device(device).type!="cuda" or not torch.cuda.is_available():
        raise RuntimeError("Select a GPU in Colab and reconnect. CPU fallback is disabled.")
    torch.cuda.set_device(torch.device(device) if ":" in device else 0)

def extractor(c):
    gpu(c.device)
    random.seed(c.seed)
    np.random.seed(c.seed)
    torch.manual_seed(c.seed)
    torch.backends.cudnn.benchmark=False
    torch.backends.cudnn.deterministic=True
    torch.backends.cuda.matmul.allow_tf32=False
    weights=models.get_model_weights(c.backbone).IMAGENET1K_V1
    model=models.get_model(c.backbone,weights=weights)
    return create_feature_extractor(model,return_nodes=list(c.layers)).eval().requires_grad_(False).to(c.device)

def batches(paths,c):
    return DataLoader(Images(paths,c.size),batch_size=c.batch,num_workers=c.workers,pin_memory=True)

def embeddings(net,x,c):
    with torch.autocast("cuda",enabled=c.amp):
        outputs=net(x.to(c.device,non_blocking=True))
    features=[outputs[k].float() for k in c.layers]
    if c.method!="patchcore":
        return F.normalize(features[-1].mean((2,3)),dim=1)
    size=features[0].shape[-2:]
    levels=[F.interpolate(F.avg_pool2d(z,3,1,1,count_include_pad=False),size=size,mode="bilinear",align_corners=False) for z in features]
    patches=torch.cat(levels,dim=1).permute(0,2,3,1)
    # Reduce channels independently at every grid location.
    pooled=F.adaptive_avg_pool1d(patches.flatten(0,2)[:,None,:],c.dimension)
    return F.normalize(pooled[:,0],dim=1).reshape(*patches.shape[:3],c.dimension)

def coreset(vectors,c):
    n=len(vectors)
    count=min(c.capacity,max(c.neighbors,int(c.ratio*n)))
    if count>=n:
        return vectors
    gen=torch.Generator(device=c.device).manual_seed(c.seed)
    if c.sampling=="uniform":
        return vectors[torch.randperm(n,device=c.device,generator=gen)[:count]]
    # Farthest-first traversal in a seeded 64-dimensional projection.
    projection=torch.randn(vectors.shape[1],64,generator=gen,device=c.device)/8
    projected=vectors@projection
    norm=projected.square().sum(1)
    closest=torch.full_like(norm,float("inf"))
    chosen=torch.empty(count,dtype=torch.long,device=c.device)
    index=torch.randint(n,(1,),generator=gen,device=c.device)
    for i in tqdm(range(count),desc="Selecting coreset"):
        chosen[i:i+1]=index
        center=projected.index_select(0,index)[0]
        dist=norm+center.square().sum()-2*torch.mv(projected,center)
        closest=torch.minimum(closest,dist)
        closest.index_fill_(0,index,-float("inf"))
        index=closest.argmax().reshape(1)
    return vectors.index_select(0,chosen)

def build_bank(features,c):
    vectors=features.reshape(-1,features.shape[-1]).to(c.device)
    if c.method=="patchcore":
        vectors=coreset(vectors,c)
    if c.method=="centroid":
        vectors=vectors.mean(0,keepdim=True)
    if c.method!="centroid" and c.neighbors>len(vectors):
        raise ValueError("Fewer bank entries than requested neighbors")
    return vectors.half() if c.half_bank else vectors

def nearest(x,bank,k):
    best=[]
    for chunk in x.split(512):
        distances=chunk.new_full((len(chunk),k),float("inf"))
        for block in bank.split(4096):
            d=torch.cdist(chunk,block.float())
            distances=torch.cat([distances,d],1).topk(k,largest=False).values
        best.append(distances.mean(1))
    return torch.cat(best)

def score(net,x,bank,c):
    z=embeddings(net,x,c)
    d=nearest(z.reshape(-1,z.shape[-1]),bank,1 if c.method=="centroid" else c.neighbors)
    if c.method!="patchcore":
        return d,None
    maps=d.view(z.shape[:-1])
    field=F.interpolate(maps[:,None],size=(c.size,c.size),mode="bilinear",align_corners=False)[:,0]
    return maps.amax((1,2)),field

def calibrate(net,bank,paths,c):
    scores,fields=[],[]
    for x in tqdm(batches(paths,c),desc="Normal calibration"):
        s,m=score(net,x,bank,c)
        scores.extend(s.cpu().tolist())
        if m is not None:
            fields.append(m.cpu().numpy().ravel())
    threshold=float(np.quantile(scores,c.quantile,method="higher"))
    pixel=float(np.quantile(np.concatenate(fields),c.pixel_quantile,method="higher")) if fields else None
    return threshold,pixel

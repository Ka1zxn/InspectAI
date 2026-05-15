"""Content-addressed checkpoints. Drive is used only at stage boundaries."""
import json
import platform
import shutil
from dataclasses import asdict, replace
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import torch
from tqdm.auto import tqdm

from .common import checksum, publish
from .data import digest, split
from .model import Config, batches, build_bank, calibrate, embeddings, extractor, gpu


def fingerprint(obj):
    return sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()[:16]

def versions():
    return {"python":platform.python_version(),"cuda":str(torch.version.cuda),**{k:version(k) for k in ["torch","torchvision","numpy","pillow","scipy","scikit-learn","mlflow","pandas"]}}

def setup(drive,work):
    for folder in ["project", "datasets", "checkpoints", "models", "experiments", "metrics", "inspections", "exports", "reports", "logs"]:
        (drive/folder).mkdir(parents=True,exist_ok=True)
    work.mkdir(parents=True,exist_ok=True)

def key(c):
    return Path(c.category)/c.method

def timer():
    torch.cuda.synchronize()
    return perf_counter()

def save_tensor(tensor,folder,name,work):
    local=work/(name+".pt")
    torch.save(tensor.detach().contiguous().cpu(),local)
    h=checksum(local)
    publish(local,folder/local.name)
    return h

def read_tensor(folder,name,expected,work):
    local=work/(name+".pt")
    if not local.exists() or checksum(local)!=expected:
        shutil.copyfile(folder/local.name,local)
    if checksum(local)!=expected:
        raise ValueError("Corrupted tensor checkpoint")
    t=torch.load(local,map_location="cpu",weights_only=True)
    if not isinstance(t,torch.Tensor) or not t.is_floating_point() or not torch.isfinite(t).all():
        raise ValueError("Invalid feature tensor")
    return t

def write_json(obj,path,work):
    tmp=work/"metadata.json"
    tmp.write_text(json.dumps(obj,allow_nan=False,indent=2))
    publish(tmp,path)

def context(c,root,stats):
    train,cal=split(root,10 if c.smoke else 0,c.seed)
    details={"dataset": stats["dataset_sha256"],"train_sha256": digest(train),"cal_sha256": digest(cal),"train_count": len(train),"cal_count": len(cal),"versions": versions(),"weights": "IMAGENET1K_V1","transform": "RGB square bilinear ImageNet mean/std","pipeline": "v1"}
    run=fingerprint([details,asdict(c)])
    return train,cal,details,run

@torch.inference_mode()
def features(c,train,details,drive,work,net):
    # Exclude search and calibration settings so ablations can reuse identical features.
    cache_id=fingerprint([details,c.backbone,c.layers,c.size,c.dimension,c.amp,c.method=="patchcore",c.batch])
    folder=drive/"checkpoints"/c.category/"features"/cache_id
    manifest=folder/"features.json"
    if manifest.exists():
        info=json.loads(manifest.read_text())
        print("Restoring feature cache",cache_id)
        return read_tensor(folder,cache_id,info["sha256"],work),info["seconds"]
    start=timer()
    z=torch.cat([embeddings(net,x,c).cpu() for x in tqdm(batches(train,c),desc="Extracting train features")])
    elapsed=timer()-start
    h=save_tensor(z,folder,cache_id,work)
    write_json({"seconds": elapsed,"sha256": h},manifest,work)
    return z,elapsed

@torch.inference_mode()
def fit(c,root,stats,drive,work):
    gpu(c.device)
    torch.cuda.reset_peak_memory_stats()
    train,cal,details,run=context(c,root,stats)
    folder=drive/"models"/key(c)/run/"v1"
    if (folder/"model.json").exists():
        print("Reusing calibrated model",folder)
        return load(folder,work,c.device)
    net=extractor(c)
    checkpoint=drive/"checkpoints"/key(c)/run/"v1"
    done=checkpoint/"bank.json"
    if done.exists():
        info=json.loads(done.read_text())
        bank=read_tensor(checkpoint,"bank",info["bank_sha256"],work).to(c.device)
    else:
        z,extract_seconds=features(c,train,details,drive,work,net)
        start=timer()
        bank=build_bank(z,c)
        del z
        build_seconds=timer()-start
        info={"extract_seconds": extract_seconds,"bank_seconds": build_seconds,"bank_sha256": save_tensor(bank,checkpoint,"bank",work)}
        write_json(info,done,work)
    start=timer()
    threshold,pixel=calibrate(net,bank,cal,c)
    elapsed=timer()-start
    publish(work/"bank.pt",folder/"bank.pt")
    model=dict(version=run+"-v1",category=c.category,method=c.method,config=json.loads(json.dumps(asdict(c))),threshold=threshold,pixel_threshold=pixel,bank_rows=len(bank),bank_dim=bank.shape[1],artifact_bytes=(work/"bank.pt").stat().st_size,fit_seconds=info["extract_seconds"]+info["bank_seconds"]+elapsed,fit_peak_mb=torch.cuda.max_memory_allocated()/2**20,**details,**info)
    write_json(model,folder/"model.json",work)
    print("Model saved",folder)
    return net,bank,model

def load(folder,work,device="cuda"):
    gpu(device)
    meta=json.loads((folder/"model.json").read_text())
    c=replace(Config(**meta["config"]),device=device)
    if meta["method"]!=c.method or meta["category"]!=c.category or meta["pipeline"]!="v1":
        raise ValueError("Artifact metadata mismatch")
    for k in ("torch","torchvision","pillow"):
        if version(k)!=meta["versions"][k]:
            raise ValueError(f"Restore {k} {meta['versions'][k]} for this artifact")
    bank=read_tensor(folder,"bank",meta["bank_sha256"],work)
    if list(bank.shape)!=[meta["bank_rows"],meta["bank_dim"]] or not len(bank):
        raise ValueError("Bank shape mismatch")
    return extractor(c),bank.to(device),meta


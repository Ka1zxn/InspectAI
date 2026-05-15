"""Load category-relative MVTec trees. Keep original pixels out of reports by default."""
import random
from collections import Counter
from hashlib import sha256
from pathlib import Path

import numpy as np
from PIL import Image
from torch.utils.data import Dataset
from torchvision.transforms import Compose, Normalize, Resize, ToTensor

from .common import decode


def transform(size:int):
    return Compose([Resize((size,size)), ToTensor(), Normalize([.485,.456,.406],[.229,.224,.225])])

def split(root: Path, limit:int, seed:int):
    paths=sorted((root/"train/good").glob("*.png"))
    random.Random(seed).shuffle(paths)
    paths=paths[:limit or None]
    if len(paths)<5:
        raise ValueError("Need at least five PNGs under train/good.")
    n=max(2,len(paths)//5)
    return paths[n:],paths[:n]

def describe(root:Path):
    paths=list(root.glob("*/*/*.png"))
    return {"folders":dict(Counter(p.parent.relative_to(root).as_posix() for p in paths)),
            "dimensions":dict(Counter(str(decode(p).size) for p in paths if "ground_truth" not in p.parts))}

def digest(paths:list[Path])->str:
    result=sha256()
    for p in paths:
        result.update(p.relative_to(p.parents[2]).as_posix().encode())
        result.update(sha256(p.read_bytes()).digest())
    return result.hexdigest()

def mask(root:Path,p:Path,size:int):
    if p.parent.name=="good":
        return np.zeros((size,size),dtype=bool)
    path=root/"ground_truth"/p.parent.name/(p.stem+"_mask.png")
    if not path.exists():
        raise ValueError(f"Missing mask {path}")
    with Image.open(path) as m:
        return np.asarray(m.convert("L").resize((size,size), Image.Resampling.NEAREST))>0

class Images(Dataset):
    def __init__(self,paths,size):
        self.paths=paths
        self.prepare=transform(size)
    def __len__(self):
        return len(self.paths)
    def __getitem__(self,index):
        return self.prepare(decode(self.paths[index]))


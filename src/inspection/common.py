"""Small shared contract primitives. No tensor runtime required."""
import os
import shutil
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageOps

CATEGORIES=["bottle", "cable", "capsule", "carpet", "grid", "hazelnut", "leather", "metal_nut", "pill", "screw", "tile", "toothbrush", "transistor", "wood", "zipper"]

def decode(source):
    with Image.open(source, formats=("PNG","JPEG")) as image:
        if min(image.size)<32 or image.width*image.height>8_000_000 or getattr(image,"is_animated",False):
            raise ValueError("Expected one PNG or JPEG, 32 px minimum and 8 MP maximum.")
        return ImageOps.exif_transpose(image).convert("RGB")

def checksum(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):
            h.update(block)
    return h.hexdigest()

def publish(source,dest):
    dest=Path(dest)
    dest.parent.mkdir(exist_ok=True,parents=True)
    temp=dest.with_name(uuid4().hex+".partial")
    shutil.copyfile(source,temp)
    os.replace(temp,dest)

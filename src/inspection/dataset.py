"""MVTec AD acquisition for Colab. Only copy validated regular PNG members."""
import re
import shutil
import tarfile
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import urlopen

from PIL import Image

from .common import CATEGORIES, checksum, decode, publish

URL="https://mvtec-datasets.com/datasets/mvtec_anomaly_detection/"


def _fetch_archive(category, archive, upload=None):
    """Fetch a public category archive, or accept the official download after HTTP 403."""
    name = category + ".tar.xz"
    try:
        with urlopen(URL + name, timeout=120) as response:
            from tqdm.auto import tqdm

            with (
                archive.open("wb") as out,
                tqdm(
                    total=int(response.headers.get("Content-Length", 0)),
                    unit="B",
                    unit_scale=True,
                    desc=name,
                ) as bar,
            ):
                while block := response.read(1 << 20):
                    out.write(block)
                    bar.update(len(block))
        return URL + name
    except HTTPError as exc:
        if exc.code != 403:
            raise
        if upload is None:
            from google.colab import files

            upload = files.upload
        print(
            "MVTec denied direct archive access (HTTP 403). Download the official MVTec AD "
            "archive through its download page and choose the .tar.xz or .txz file below. "
            "The notebook will extract only the configured category and validate it."
        )
        uploaded = upload()
        candidates = {
            filename: data
            for filename, data in uploaded.items()
            if filename.lower().endswith((".tar.xz", ".txz"))
        }
        if len(candidates) != 1:
            raise ValueError(
                "Choose exactly one official MVTec archive ending in .tar.xz or .txz."
            ) from exc
        filename, data = next(iter(candidates.items()))
        archive.write_bytes(data)
        return "official MVTec archive uploaded as " + filename

def acquire(category,drive,work):
    if category not in CATEGORIES:
        raise ValueError("Unknown MVTec category")
    name=category+".tar.xz"
    archive=work/name
    cache=drive/"datasets"/name
    source="verified Drive archive cache"
    if cache.exists():
        shutil.copyfile(cache,archive)
    else:
        source=_fetch_archive(category,archive)
    key=checksum(archive)
    receipt=cache.with_suffix(".sha256")
    if receipt.exists() and key!=receipt.read_text().strip():
        raise ValueError("Drive archive checksum changed. Inspect cache before retrying.")
    target=work/(category+"-"+key)
    if not target.exists():
        with TemporaryDirectory(dir=work) as temp:
            root=Path(temp)/"images"
            with tarfile.open(archive,"r:xz") as tar:
                _extract_category(tar, category, root)
            root.rename(target)
    stats=validate(target)
    if not cache.exists():
        publish(archive,cache)
    receipt.write_text(key)
    return target,dict(stats,category=category,archive_sha256=key,source=source)


def _extract_category(tar, category, root):
    total = 0
    for item in tar:
        if not item.isfile():
            continue
        parts = PurePosixPath(item.name).parts
        category_index = next((i for i, part in enumerate(parts) if part in CATEGORIES), None)
        if category_index is None or parts[category_index] != category:
            continue
        relative = parts[category_index + 1 :]
        relative_name = "/".join(relative)
        if not re.fullmatch(
            r"(train|test|ground_truth)/[a-z0-9_]+/\d+(_mask)?\.png", relative_name
        ):
            raise ValueError(f"Unexpected {category} archive member: {item.name}")
        total += item.size
        if item.size > 32_000_000 or total > 3_000_000_000:
            raise ValueError("Unexpected dataset size")
        destination = root.joinpath(*relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        source = tar.extractfile(item)
        if source is None:
            raise ValueError(f"Could not read archive member: {item.name}")
        with source, destination.open("xb") as output:
            shutil.copyfileobj(source, output)

def validate(root):
    from tqdm.auto import tqdm

    from .data import describe, digest, split

    paths=sorted(root.glob("*/*/*.png"))
    train=list(root.glob("train/*/*.png"))
    good=list(root.glob("test/good/*.png"))
    bad=[p for p in root.glob("test/*/*.png") if p.parent.name!="good"]
    if not good or not bad or any(p.parent.name!="good" for p in train):
        raise ValueError("Unexpected split structure")
    split(root,0,0)
    expected=set()
    for p in tqdm(bad,desc="Checking masks"):
        m=root/"ground_truth"/p.parent.name/(p.stem+"_mask.png")
        expected.add(m)
        with Image.open(m,formats=["PNG"]) as im:
            im.load()
            if im.size!=decode(p).size or not im.convert("L").getbbox():
                raise ValueError(f"Invalid mask {m}")
    if expected!=set(root.glob("ground_truth/*/*.png")):
        raise ValueError("Unexpected masks")
    return dict(describe(root),dataset_sha256=digest(paths),train=len(train),normal=len(good),defective=len(bad))

def examples(root):
    import matplotlib.pyplot as plt

    from .data import mask
    good=next(root.glob("test/good/*.png"))
    bad=next(p for p in root.glob("test/*/*.png") if p.parent.name!="good")
    _,axes=plt.subplots(1,3,figsize=(11,4))
    for ax,title,img in zip(axes,["Normal",bad.parent.name,"Mask"],[decode(good),decode(bad),mask(root,bad,512)]):
        ax.imshow(img,cmap="gray")
        ax.set_title(title)
        ax.axis("off")
    plt.show()

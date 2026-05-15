"""Final test metrics. The thresholds are inputs, never estimated here."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import torch
from scipy import ndimage
from scipy.integrate import trapezoid
from sklearn import metrics as sk
from tqdm.auto import tqdm

from .common import decode
from .data import mask
from .model import Config, batches, score
from .training import timer
from .visualization import render


def aupro(truth,maps):
    """Exact empirical region-weighted ROC, integrated up to background FPR 0.30."""
    weights=np.ones(truth.shape,dtype=np.float64)
    for y,w in zip(truth,weights):
        labels,n=ndimage.label(y,structure=np.ones((3,3)))
        if n:
            sizes=np.bincount(labels.ravel())
            w[y]=1/sizes[labels[y]]
    x,y,_=sk.roc_curve(truth.ravel(),maps.ravel(),sample_weight=weights.ravel(),drop_intermediate=False)
    stop=np.searchsorted(x,.3,side="right")
    return float(trapezoid(np.r_[y[:stop],np.interp(.3,x,y)],np.r_[x[:stop],.3])/.3)

def measures(y,s,t,masks=None,fields=None,pixel=None):
    pred=s>t
    matrix=sk.confusion_matrix(y,pred,labels=[0,1])
    values={"auroc": sk.roc_auc_score(y,s),"average_precision": sk.average_precision_score(y,s),"precision": sk.precision_score(y,pred,zero_division=0),"recall": sk.recall_score(y,pred),"f1": sk.f1_score(y,pred),"balanced_accuracy": sk.balanced_accuracy_score(y,pred)}
    if masks is not None:
        p=fields>pixel
        overlap=(p&masks).sum()
        values.update(pixel_auroc=sk.roc_auc_score(masks.ravel(),fields.ravel()),pixel_ap=sk.average_precision_score(masks.ravel(),fields.ravel()),iou=overlap/(p|masks).sum(),dice=2*overlap/(p.sum()+masks.sum()),aupro_30=aupro(masks,fields))
    fpr,tpr,_=sk.roc_curve(y,s)
    precision,recall,_=sk.precision_recall_curve(y,s)
    return {k:float(v) for k,v in values.items()},matrix.tolist(),np.c_[fpr,tpr].tolist(),np.c_[recall,precision].tolist()

def plot(frame,report,out):
    fig,axes=plt.subplots(2,2,figsize=(11,8))
    for axis,key,x,y in [(axes[0,0],"roc","False positive rate","True positive rate"),(axes[0,1],"pr","Recall","Precision")]:
        axis.plot(*np.array(report[key]).T)
        axis.set(xlabel=x,ylabel=y,title=key.upper())
    sns.heatmap(report["confusion"],annot=True,fmt="d",ax=axes[1,0],cmap="Blues")
    axes[1,0].set(xlabel="Prediction",ylabel="Truth")
    sns.histplot(frame,x="score",hue="defect",ax=axes[1,1],element="step")
    axes[1,1].axvline(report["model"]["threshold"],color="red")
    fig.tight_layout()
    fig.savefig(out/"evaluation.png")
    plt.close(fig)

def panel(path,field,c,meta,root,out,title):
    image=decode(path)
    panels={"Source":image}
    if field is not None:
        panels.update(render(image,field,meta["pixel_threshold"]))
        panels["Truth"]=mask(root,path,c.size)
    fig,axes=plt.subplots(1,len(panels),figsize=(3*len(panels),3),squeeze=False)
    for ax,(label,img) in zip(axes[0],panels.items()):
        ax.imshow(img,cmap="gray")
        ax.set_title(label)
        ax.axis("off")
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(out/(title+".png"))
    plt.close(fig)

@torch.inference_mode()
def evaluate(bundle,root,out):
    net,bank,meta=bundle
    c=Config(**meta["config"])
    out.mkdir(parents=True,exist_ok=True)
    paths=sorted(root.glob("test/*/*.png"))
    if c.smoke:
        paths=[p for label in [False,True] for p in [v for v in paths if (v.parent.name!="good")==label][:3]]
    rows=[]
    fields=[]
    examples=[]
    torch.cuda.reset_peak_memory_stats()
    total=0
    for x in tqdm(batches(paths,c),desc="Official test"):
        start=timer()
        scores,maps=score(net,x,bank,c)
        elapsed=timer()-start
        total+=elapsed
        for i,s in enumerate(scores.cpu().tolist()):
            path=paths[len(rows)]
            y=path.parent.name!="good"
            pred=s>meta["threshold"]
            case=("T" if pred==y else "F")+("P" if pred else "N")
            field=None if maps is None else maps[i].cpu().numpy()
            if field is not None:
                fields.append(field)
            if case not in examples:
                panel(path,field,c,meta,root,out,case)
                examples.append(case)
            rows.append({"path": path.relative_to(root).as_posix(),"defect": path.parent.name,"truth": y,"score": s,"prediction": pred,"case": case,"batch_ms_per_image": elapsed*1000/len(x)})
    frame=pd.DataFrame(rows)
    frame.to_csv(out/"predictions.csv",index=False)
    masks=np.stack([mask(root,p,c.size) for p in paths]) if fields else None
    metrics,matrix,roc,pr=measures(frame.truth.to_numpy(),frame.score.to_numpy(),meta["threshold"],masks,np.stack(fields) if fields else None,meta["pixel_threshold"])
    metrics.update(ms_per_image=1000*total/len(rows),images_per_second=len(rows)/total,peak_gpu_mb=torch.cuda.max_memory_allocated()/2**20,score_seconds=total)
    report={"model": meta,"metrics": metrics,"confusion": matrix,"roc": roc,"pr": pr,"examples": examples}
    plot(frame,report,out)
    return report

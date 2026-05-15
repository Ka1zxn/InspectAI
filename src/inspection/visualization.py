"""Render in oriented source coordinates, with fixed calibration scale."""
import cv2
import numpy as np
from PIL import Image


def render(image,field,pixel):
    aligned=cv2.resize(field,image.size,interpolation=cv2.INTER_LINEAR)
    mask=(aligned>pixel).astype("uint8")*255
    colored=cv2.applyColorMap(np.clip(aligned*170/max(pixel,1e-8),0,255).astype("uint8"),cv2.COLORMAP_TURBO)
    heat=Image.fromarray(colored[:,:,::-1].copy())
    overlay=np.array(Image.blend(image,heat,.45))
    contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(overlay,contours,-1,(255,255,255),2)
    for contour in sorted(contours,key=cv2.contourArea,reverse=True)[:10]:
        x,y,w,h=cv2.boundingRect(contour)
        if w*h>=64:
            cv2.rectangle(overlay,(x,y),(x+w-1,y+h-1),(255,190,10),2)
    return {"heatmap":heat,"overlay":Image.fromarray(overlay),"region":Image.fromarray(mask)}

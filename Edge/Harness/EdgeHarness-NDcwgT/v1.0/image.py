"""Prepare the pinned input frame outside timed inference."""
import cv2
import sys
import numpy as np

path = sys.argv[1] if len(sys.argv)>1 else '/usr/src/tensorrt/data/resnet50/tabby_tiger_cat.jpg'
a = cv2.imread(path)
if a is None:
    raise SystemExit("Missing input image: "+path)
h,w = a.shape[:2]
scale = 640/max(h,w)
r = cv2.resize(a,(int(w*scale),int(h*scale)))
canvas = np.full((640,640,3),114,dtype=np.uint8)
canvas[:r.shape[0],:r.shape[1]]=r
canvas.transpose(2,0,1).astype('float32').tofile("frame.bin")

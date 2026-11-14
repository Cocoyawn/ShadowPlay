"""Validate a test_layers.gd eight-layer export; requires Pillow + NumPy only for QA."""
from pathlib import Path
import json
import sys
from PIL import Image
import numpy as np
root=Path(sys.argv[1])
meta=json.loads((root/'latest.json').read_text())
assert meta['alpha_mode']=='straight'
assert set(meta['layers'])=={'background','terrain','player','targets','effects','ui','mask','debug'}
for name,relative in meta['layers'].items():
    image=np.array(Image.open(root/relative).convert('RGBA'))
    assert image.shape==(720,1280,4),name
    if name not in ('background','mask'):
        assert image[:,:,3].min()==0 and image[:,:,3].max()>0,name
    if name=='mask':
        assert np.unique(image.reshape(-1,4),axis=0).tolist()==[[0,0,0,255],[255,255,255,255]]
    if name=='player':
        partial=image[(image[:,:,3]>10)&(image[:,:,3]<100)]
        assert partial[:,1].max()>200,'PNG must be straight alpha'
        assert (image[:100,:,3]==0).all(),'UI leaked into player output'
print('PASS: eight layers, transparent PNGs, straight alpha, pure binary mask, no UI in player')

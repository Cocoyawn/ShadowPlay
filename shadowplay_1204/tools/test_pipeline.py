import json
from pathlib import Path
import sys
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touchdesigner'))
from shadowplay_td_core import pack_map,unpack_map,Pipeline,homography,remove_speckles

CONFIG=json.loads((Path(__file__).resolve().parents[1]/'touchdesigner/config.json').read_text())


def test_codec_orientation_bits_and_header():
    m=np.zeros((72,128),np.uint8);m[0,0]=1;m[0,7]=1;m[71,127]=1
    data=pack_map(m,123,42,1,100)
    assert len(data)==1184 and data[32]==129 and data[-1]==1
    result=unpack_map(data)
    assert result['sequence']==42 and result['session']==123
    assert np.array_equal(result['cells'],m)


def test_codec_rejects_bad_input():
    with pytest.raises(ValueError):pack_map(np.zeros((128,72)),0,0)
    with pytest.raises(ValueError):pack_map(np.full((72,128),2),0,0)
    with pytest.raises(ValueError):unpack_map(b'bad')
    with pytest.raises(ValueError):unpack_map(pack_map(np.zeros((72,128)),1,1,2))


def test_homography_corners_and_skew():
    points=np.array([[.1,.1],[.85,.05],[.95,.9],[.05,.95]])
    h=homography(points)
    source=np.array([[0,0,1],[1,0,1],[1,1,1],[0,1,1]]).T
    mapped=h@source
    assert np.allclose((mapped[:2]/mapped[2]).T,points)
    with pytest.raises(ValueError):homography([[0,0],[1,1],[1,0],[0,1]])


def test_shadow_stability_removal_and_green_exclusion():
    p=Pipeline(CONFIG);f=np.ones((720,1280,3),np.float32)*.92
    f[300:400,500:700]=.1
    f[200:230,100:130]=[.1,.85,.2]
    assert not p.process(f).any()
    mask=p.process(f)
    assert mask[35,60]==1 and mask[21,11]==0
    f[:]=.92
    assert p.process(f)[35,60]==1
    assert p.process(f)[35,60]==0


def test_holes_and_thin_rods_survive():
    m=np.zeros((72,128),np.uint8);m[20:50,20:50]=1;m[25:45,25:45]=0
    m[10,10:40]=1;m[2,2]=1
    clean=remove_speckles(m,3)
    assert clean[30,30]==0 and clean[20,30]==1 and clean[10,20]==1 and clean[2,2]==0


def test_resolution_guard_and_background():
    config={**CONFIG,'camera_size':[640,360],'use_background':True}
    p=Pipeline(config)
    with pytest.raises(ValueError):p.process(np.ones((72,128,3)))
    f=np.ones((360,640,3),np.float32)*.9
    with pytest.raises(RuntimeError):p.process(f)
    p.capture_background();assert not p.process(f).any()
    f[100:200,200:300]=.1
    p.process(f);assert p.process(f).any()


def test_sample_cell_centers_top_left():
    config={**CONFIG,'stable_frames':1,'min_component_cells':1}
    p=Pipeline(config);f=np.ones((720,1280,3),np.float32)
    f[:100,:100]=0
    result=p.process(f)
    assert result[0,0]==1 and result[-1,-1]==0 and result[-1,0]==0


def test_reference_palette_and_mint_player():
    """RGB software regression, not a substitute for camera exposure calibration."""
    bg=np.array([225,210,215],np.float32)/255
    shadow=np.array([47,34,79],np.float32)/255
    p=Pipeline(CONFIG);f=np.empty((720,1280,3),np.float32);f[:]=bg
    f[300:400,500:700]=shadow
    p.process(f);mask=p.process(f)
    assert mask[35,60]==1 and mask[10,10]==0
    # Bright green-dominant facets must not erase the occupied cells they overlay.
    for color in ([88,237,187],[194,255,214],[38,185,155],[164,255,67],[227,255,154],[66,237,164]):
        f[300:400,500:700]=np.array(color,np.float32)/255
        p.process(f);mask=p.process(f)
        assert mask[35,60]==1

from PIL import Image, ImageChops, ImageStat
from pathlib import Path
CROP=(1775,445,2495,700)
def roi(path):
    im=Image.open(path)
    if im.size==(720,255):return im.convert('RGB')
    assert im.size==(2560,1600),'Unexpected display size'
    return im.convert('RGB').crop(CROP)
def distance(a,b):
    return sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3
def classify(image, visible, hidden):
    a,b,c=map(roi,(image,visible,hidden))
    d,e,f=distance(a,b),distance(a,c),distance(b,c)
    assert f>=3.0,'Insufficient separation between layout references'
    best=min(d,e)
    assert best<=f*.32 and abs(d-e)>=f*.4, f'Ambiguous Basic layout: visible {d:.3f}, hidden {e:.3f}, separation {f:.3f}'
    return ('visible' if d<e else 'hidden'), (d,e,f)
if __name__=='__main__':
    import sys
    print(classify(*sys.argv[1:4]))

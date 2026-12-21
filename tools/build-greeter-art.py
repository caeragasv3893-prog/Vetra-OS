"""Rebuild the Vetra greeter's Aurora artwork from its shipped Íris photograph.
Development tool only. No NumPy dependency or image processing in the greeter.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "live/root/usr/local/share/vetra"
W,H = 1536,1664
y, x = np.mgrid[0:H,0:W].astype("float32")
x/=W-1; y/=H-1

# Local frosted pigment, not a screen capture: no private session content enters the artwork.
paper = ImageOps.fit(Image.open(ASSETS/"Íris.jpg").convert("RGB"),(W,H)).filter(ImageFilter.GaussianBlur(38))
p = np.asarray(paper,dtype="float32") / 255.
texture = (p.mean(axis=2)-0.58)
base=np.zeros((H,W,3),dtype="float32") + [6.3,6.1,13.2]
def ink(intensity, rgb):
    global base
    base += np.asarray(intensity)[...,None] * np.asarray(rgb)
# A single continuous diagonal horizon: long, diffuse body / narrow ridge / gentle afterglow.
# The sweep approaches the left edge, then turns away before it reaches the clock.
ridge=.11+.51*x-.25*x*x+.065*np.sin(3.2*x-.45)
d=y-ridge
mass=np.exp(-((x-.46)/.81)**2)
ink(np.exp(-((x-.50)/.75)**2-((y-.24)/.28)**2),[38,18,91])
ink(np.exp(-((x-.12)/.77)**2-((y-.02)/.33)**2),[39,24,76])
cool=np.clip((x-.20)*1.3,0,1)
a=mass*np.exp(-(d/(.105+.065*x))**2)
ink(a*(1-cool),[115,54,151])
ink(a*cool,[45,79,167])
a2=mass*np.exp(-((d+.027)/(.039+.04*x))**2)
ink(a2*(1-cool),[48,28,36]);ink(a2*cool,[29,42,38])
# The face below the ridge feels like dyed or frosted glass instead of a pasted glow.
ink(np.exp(-((x-.44)/.6)**2-((y-.55)/.26)**2),[23,9,47])
ink(texture*14,[1.0,0.7,1.35])
# Faint dithering in the image only: native text and controls remain clean.
rng=np.random.default_rng(411)
base+=rng.normal(0,.61,(H,W,1))
out = ASSETS / "greeter-art" / "aurora.jpg"
out.parent.mkdir(exist_ok=True)
Image.fromarray(np.uint8(np.clip(base,0,255))).save(out,quality=94,subsampling=0,optimize=True)

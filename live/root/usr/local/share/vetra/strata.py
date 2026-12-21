"""Generate Vetra's two native 4K wallpapers from a stack of curved surfaces."""
from math import exp, cos, tanh, pi
from pathlib import Path
from PIL import Image,ImageChops

def bell(t): return exp(-t*t)

def render(width=3840):
    height=width*9//16
    # Position and curvature of every crest are evaluated at display resolution.
    # Work in vertical scanlines so the lighting terms can be shared.
    data=bytearray()
    for i in range(width):
        x=i/width
        ridge=.53-.35*tanh((x-.59)*4.5)-.10*x-.19*(x-.3)**2
        back=ridge-.13-.11*cos(5.2*x-.35)
        front=.93-.47*tanh(3.8*(x-.37))-.06*x-.83*(x-.62)**2
        base=.98-.21*tanh(6*(x-.71))-.69*(x-.5)**2
        surfaces=[
           (0, .35, .02, .10, 0, .2),
           (back, .37, .1+.29*bell((x-.76)/.29), .078, .0,.06),
           (ridge, .15+.15*bell((x-.13)/.3), .16+.98*bell((x-.55)/.18)+.21*bell((x-.85)/.09), .16, .99*bell((x-.45)/.157),.6),
           (front, .22,.12+.61*bell((x-.69)/.26), .24, .12,.07),
           (base, .17, .05+.14*bell((x-.88)/.17), .32, .0,.04)]
        layer=0
        for j in range(height):
            y=j/height
            while layer<4 and y>=surfaces[layer+1][0]: layer+=1
            crest,spread,gain,ambient,warm,edge=surfaces[layer]
            u=(y-crest)/spread
            if layer==0:
                v=.012+.22*bell((x-.49)/.29)*bell((y-.79)/.45)+.06*bell((x-.13)/.47)*bell((y-.21)/.4)
            else:
                v=ambient*exp(-u*2.9)+gain*(.53*exp(-u*2.7)+.22*exp(-u*14)+.13*exp(-u*100)+edge*.23*exp(-u*400))
                v*=1+.056*cos(2*pi*68*(u**.73)+x*2)*exp(-u*2)
            v*=1-.62*exp(-y*12)
            c=v*(1-v)
            data.extend((min(255,max(0,int(8+245*v+c*(175*warm-68)))),
                         min(255,max(0,int(10+241*v+c*(22*warm-20)))),
                         min(255,max(0,int(14+240*v+c*(48-215*warm))))))
    dark=Image.frombytes("RGB",(height,width),bytes(data)).transpose(Image.Transpose.TRANSPOSE)
    pale=dark.point([max(0,int(b-v**.84*k)) for b,k in [(248,1.56),(245,1.33),(240,1.06)] for v in range(256)])
    noise=Image.effect_noise(dark.size,3.8).convert("RGB")
    for title,pic in [("Seda",dark),("Giz",pale)]:
        ImageChops.add(pic,noise,offset=-128).save(Path(__file__).with_name(title+".jpg"),quality=96,subsampling=0)
if __name__=="__main__": render()

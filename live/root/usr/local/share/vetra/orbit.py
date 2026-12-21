"""Luz and Eclipse. Render once, from an angular light field, at ISO build time."""
from math import hypot, atan2, cos, sin, exp
from pathlib import Path
from PIL import Image, ImageChops

def render(width=1920):
    height=width*9//16
    pixels=bytearray()
    for j in range(height):
        y=j/height-.497
        for i in range(width):
            x=(i/width-.504)*16/9
            u=x*.895-y*.446
            v=y*.895+x*.446
            t=atan2(v*1.69,u)
            r=hypot(u,v*1.69)
            a=cos(t*2+.9)
            k=r-.503-.038*cos(3*t-.64)-.04*sin(2*t)
            roll=.062*sin(3*t+1.6)+.02*sin(t)
            q=k+roll
            light=.5+.5*cos(t+2.35)
            peak=.13+.87*(.5+.5*cos(2*t+.45))**2
            haze=.52*exp(-abs(k)*5.9)+.33*exp(-abs(q)*11)
            rim=.6*exp(-abs(k)*64)+.88*exp(-abs(k)*360)
            bend=.65*exp(-abs(q)*32)+.53*exp(-abs(q)*147)
            glow=peak*(1.12*haze+.83*rim+.74*bend)
            ice=(1-light)**2
            pink=(.5+.5*sin(3*t+.2))**3
            f=exp(-abs(k+.10)*9)*(.5+.5*sin(2*t))
            wave=exp(-abs(q+.1+.14*sin(t+.6))*13)*peak
            red=6+glow*(108+77*pink-85*ice)+f*14+wave*23
            green=7+glow*(68+110*ice-23*pink)+f*9+wave*13
            blue=16+glow*(231-84*pink)+f*47+wave*74
            shine=max(0,glow-.92)*125
            pixels.extend((min(255,int(red+shine)),min(255,int(green+shine)),min(255,int(blue+shine))))
    base=Image.frombytes("RGB",(width,height),bytes(pixels))
    light=base.point([min(255,round(b+v*k)) for b,k in [(223,.24),(219,.29),(242,.08)] for v in range(256)])
    light=ImageChops.subtract(light,base.point([int(v*f) for f in (.63,.53,.21) for v in range(256)]))
    for title,pic in [("Eclipse",base),("Luz",light)]:
        pic=pic.resize((3840,2160),Image.Resampling.LANCZOS)
        noise=Image.effect_noise(pic.size,2.1).convert("RGB")
        ImageChops.add(pic,noise,offset=-128).save(Path(__file__).with_name(title+".jpg"),quality=95,subsampling=0)
if __name__=="__main__":
    render()

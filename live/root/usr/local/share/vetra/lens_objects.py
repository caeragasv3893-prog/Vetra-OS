"""Vector objects for the Vetra application shelf, on a 40-unit artboard.
A shape can be the tile (calendar/notebook) instead of floating as an emblem.
Native paths only. Blue, red, green and warm daylight material reads at Dock size.
"""
from math import cos,sin,pi
from shelf_figures import PAINT,EXTRA,symbol
def p(d,f,attr=''):return f'<path d="{d}" fill="{f}" {attr}/>'
def l(d,col,s=1):return p(d,'none',f'stroke="{col}" stroke-width="{s}" stroke-linecap="round" stroke-linejoin="round"')
def c(x,y,r,col):return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}"/>'
def rect(x,y,w,h,rx,col):return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{col}"/>'
W='#fffeff';D='#303644'
PALETTE={
'files':('#3fb9ff','#126df6'),'web':('#ffffff','#edf4ff'),'notes':('#fffefa','#f6f7f8'),'photos':('#ffffff','#f0f3ff'),'media':('#ff608e','#ff2254'),'terminal':('#47515c','#101318'),'settings':('#e2e4e9','#aeb6bf'),'agenda':('#fff','#f8f6f3'),'mail':('#3674f6','#03baff'),'store':('#0c77ff','#04bcff'),'writer':('#2386ff','#0cc4ff'),'tables':('#12b65c','#74dc55'),'slides':('#2079ff','#58c5ff'),'capture':('#576891','#afa9eb'),'voice':('#101116','#26252b'),'archive':('#e0ac62','#af6e32'),'remote':('#1b82cf','#5caec3'),'install':('#e7eaf0','#adb7c7'),'devices':('#657a94','#3d5069'),'backup':('#0ea890','#36ceac'),'history':('#f1f0ec','#d7dce4'),'personal':('#b78adc','#7659cb'),'events':('#fa8b4b','#f14940'),'tasks':('#fcfdff','#ebeff3'),'calc':('#f1f3f5','#dce2e7'),'pdf':('#eb5654','#f89370'),'monitor':('#24282f','#101319'),'display':('#d7def0','#a0b7d0'),'updates':('#e8edf2','#bac7cf'),'trash':('#fbfdff','#b3c2d0'),'grid':('#d1ced8','#e6e2ea'),'unsupported':('#c7d0da','#aab4c6')}
PALETTE.update(PAINT)
def obj(name,day):
    v=symbol(name,day)
    if v is not None:return v
    milk='url(#milk)';silver='url(#silver)';sky='url(#sky)';ink='#434755'
    if name=='install':
        return p('M9 10q.3-2 2.7-2h16q2.3 0 2.8 2l4.2 17.5q.7 3-2 3H7.5q-2.6 0-2-3Z',silver)+p('M5.5 26.4h29v2.7q0 2-2 2h-25q-2 0-2-2Z','#667386')+c(27.5,28.6,.85,'#88f2b1')+p('M18.5 9.5h3v7.9h4.2L20 23.5l-5.8-6.1h4.3Z','#2477cb')
    if name=='updates':
        return c(20,20,14.4,'#74889b')+c(20,19.5,13.2,'#d7e2eb')+l('M10.8 19.5a9.3 9.3 0 0 1 16.9-4.9l1.9 2.7m0-5.4v5.4h-5.5M29.2 21.4a9.4 9.4 0 0 1-16.7 4.7l-2.2-2.9m0 5.2v-5.2H16','#536b82',1.8)
    if name=='grid':
        tones=('#44b5f8','#60cfb7','#f88170','#efb659','#9775d6','#78b2e8','#5bb577','#e68aa8','#8e98b9')
        return ''.join(rect(7+9*x,7+9*y,7.7,7.7,2.1,tones[y*3+x]) for y in range(3) for x in range(3))
    if name=='voice':
        return ''.join(rect(3.2+i*2.15,20-h/2,1.05,h,.52,'#ff565c' if 4<=i<=10 else '#efefef') for i,h in enumerate((5,8,16,9,25,17,29,20,31,19,23,11,16,9,6,3)))
    if name=='display':
        return rect(3.9,7.4,32.2,23.2,2.7,'#445166')+rect(5.6,9,28.8,18.3,1.3,'url(#sky)')+p('M5.6 24.5Q17 16.4 25.6 17.4l8.8-2.6v12.4H5.6Z','#7eefdd')+l('M20 30v3.7M13 34h14','#758295',1.6)
    if name=='history':
        return c(20,20,15.1,'#252629')+''.join(l(f'M{20+12.6*sin(i*pi/6):.2f} {20-12.6*cos(i*pi/6):.2f}L{20+13.9*sin(i*pi/6):.2f} {20-13.9*cos(i*pi/6):.2f}',W,.85) for i in range(12))+l('M20 9.6V20l7 3.1',W,1.6)+l('M13.5 25l9.1-7.6','#fd6c59',.75)+c(20,20,1.35,'#f37762')
    return None

DEFS="""<linearGradient id="porcelain" x2="22%" y2="100%"><stop stop-color="#f8fcff"/><stop offset=".49" stop-color="#d8efff"/><stop offset="1" stop-color="#9bd1f4"/></linearGradient>
<linearGradient id="silver" x2="0%" y2="100%"><stop stop-color="#f8fcff"/><stop offset="1" stop-color="#abb4c1"/></linearGradient>
<linearGradient id="steel" x2="22%" y2="100%"><stop stop-color="#b3bac1"/><stop offset=".43" stop-color="#515d68"/><stop offset=".78" stop-color="#7c8792"/><stop offset="1" stop-color="#45515d"/></linearGradient>
<linearGradient id="gold" x2="0%" y2="100%"><stop stop-color="#ffdf4f"/><stop offset="1" stop-color="#ffc52d"/></linearGradient>
<linearGradient id="sky" x2="20%" y2="100%"><stop stop-color="#06bdff"/><stop offset=".65" stop-color="#008df6"/><stop offset="1" stop-color="#0c68dd"/></linearGradient>
<linearGradient id="folder" x2="0%" y2="100%"><stop stop-color="#b8efff"/><stop offset=".13" stop-color="#7bd8ff"/><stop offset="1" stop-color="#3eabed"/></linearGradient>"""

DEFS+=EXTRA

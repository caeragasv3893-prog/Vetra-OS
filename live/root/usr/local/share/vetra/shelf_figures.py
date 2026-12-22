"""Vetra's original optical-size figures for the native application shelf.
Each foreground and all material planes are independent vector objects. The guide
for placement is a 40-unit box; there are no traced or bundled vendor assets.
"""
from datetime import date
from math import cos,sin,pi
def shape(d,f):return f'<path d="{d}" fill="{f}"/>'
def stroke(d,f,s=1):return f'<path d="{d}" fill="none" stroke="{f}" stroke-width="{s}" stroke-linecap="round" stroke-linejoin="round"/>'
def circ(x,y,r,f):return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}"/>'
def box(x,y,w,h,r,f):return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}"/>'
def oval(x,y,rx,ry,f):return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{f}"/>'
WHITE='#fffefd'; SILK='url(#clay)'; SILVER='url(#alloy)'; AMBER='url(#amber)'
PAINT={
 'files':('#00beef','#0089ef'),'web':('#ffffff','#edf0f3'),'media':('#ffffff','#f2f2f2'),'photos':('#ffffff','#f3f4f3'),
 'writer':('#cb4304','#97050c'),'slides':('#026cae','#101c70'),'tables':('#066702','#002b2c'),
 'settings':('#aaa9ac','#69686e'),'calc':('#d7d6d4','#b9b8b6'),'capture':('#ffffff','#f4f4f6'),
 'store':('#049cf7','#2062e8'),'notes':('#fffefa','#f4f4f4'),'tasks':('#fafbfc','#ededef'),
 'agenda':('#ffffff','#f4f4f4'),'mail':('#0199ff','#0079fc'),'terminal':('#19191b','#0e0e10'),
 'voice':('#17171a','#070709'),'monitor':('#2e3033','#17191c'),'pdf':('#fffefd','#e9e9e9'),'grid':('#fff','#f3f5f6'),
 'trash':('#b7c0c3','#738893')}
EXTRA="""
<linearGradient id="clay" x2="0%" y2="100%"><stop stop-color="#fff"/><stop offset=".58" stop-color="#fff"/><stop offset="1" stop-color="#dcecf4"/></linearGradient>
<linearGradient id="alloy" x2="13%" y2="100%"><stop stop-color="#fafafa"/><stop offset=".55" stop-color="#d6d5d9"/><stop offset="1" stop-color="#9b9ba0"/></linearGradient>
<linearGradient id="amber" x2="100%" y2="80%"><stop stop-color="#ffec6e"/><stop offset=".45" stop-color="#ffc425"/><stop offset="1" stop-color="#ff8612"/></linearGradient>
<linearGradient id="greenGlass" x2="25%" y2="100%"><stop stop-color="#36c225"/><stop offset=".52" stop-color="#07aa0b"/><stop offset="1" stop-color="#06db1b"/></linearGradient>
<linearGradient id="lectern" x2="0%" y2="100%"><stop stop-color="#5abaff"/><stop offset=".65" stop-color="#048ed9"/><stop offset="1" stop-color="#0385d5"/></linearGradient>
<linearGradient id="frost" x2="0%" y2="100%"><stop stop-color="#f9fdff"/><stop offset="1" stop-color="#c1e3ff"/></linearGradient>
<linearGradient id="blueglass" x2="25%" y2="100%"><stop stop-color="#c3eaff"/><stop offset="1" stop-color="#359fff"/></linearGradient>
<linearGradient id="greyglass" x2="80%" y2="100%"><stop stop-color="#d7e2e8" stop-opacity=".8"/><stop offset=".35" stop-color="#a3afba" stop-opacity=".38"/><stop offset=".75" stop-color="#82909b" stop-opacity=".45"/><stop offset="1" stop-color="#b6c4ca" stop-opacity=".7"/></linearGradient>
"""
def gear(x,y,inner,outer,n=32):
 def pt(j,r):
  t=j*2*pi/n;return f'{x+r*cos(t):.3f} {y+r*sin(t):.3f}'
 pts=[]
 for i in range(n):
  pts.extend(pt(i+offset,r) for offset,r in ((-.48,inner),(-.28,inner),(-.22,outer),(.18,outer),(.26,inner)))
 return 'M'+'L'.join(pts)+'Z'
def symbol(n,day):
 d=shape;l=stroke;c=circ;b=box
 if n=='files':
  return (d('M22.3 2.4H27Q37.6 2.4 37.6 13V27Q37.6 37.6 27 37.6H21.9Q21.7 34.6 21.3 31.7Q19.9 28.4 19.5 24.7L16.3 24.2Q17.1 16.8 19.6 9.5Z','url(#frost)')+
   l('M22 3.8Q18.4 12.2 16.8 23.8l3.2.5','#b4daf4',.55)+b(10.3,14,1.8,4.35,.9,'#122c44')+b(25,13,1.8,4.1,.9,'#122637')+l('M9.8 25.9Q16.5 31.4 24.4 27.1Q27.7 25.6 29.8 22.6','#152832',1.3))
 if n=='web':
  ticks=''.join(l(f'M{20+(13.35 if i%3 else 12.65)*sin(i*pi/18):.2f} {20-(13.35 if i%3 else 12.65)*cos(i*pi/18):.2f}L{20+14.25*sin(i*pi/18):.2f} {20-14.25*cos(i*pi/18):.2f}',WHITE,.39 if i%3 else .57) for i in range(36))
  return c(20,20.2,15.1,'#cddfe9')+c(20,19.9,14.95,'url(#sky)')+ticks+d('M30.8 7.8L22.1 21.8 17.7 18.1Z','#f94137')+d('M30.8 7.8L20 20 17.7 18.1Z','#ff6655')+d('M9.3 32.2L17.7 18.1 22.1 21.8Z','#fff')+d('M9.3 32.2L20 20l2.1 1.8Z','#c9deeb')+c(20,20,1.12,'#fff')+c(20,20,.48,'#d53630')
 if n=='photos':
  # Individual glass vanes sit in a pinwheel. Leave the actual small central aperture.
  colors=('#ff9a06','#ffd323','#8dcc12','#00bc88','#119fdf','#7672df','#f14e9b','#fa5958')
  return ''.join(f'<g transform="rotate({-4+i*45} 20 20)" opacity=".8">'+
      d('M15.85 8.6C15.85 2.35 23.8 1.82 24.7 8.05C25.6 13.5 22.9 18.4 19.9 22.2C17.7 19.8 14.7 13.7 15.85 8.6Z',col)+'</g>' for i,col in enumerate(colors))+c(20,20,.87,'#fff9e6')
 if n=='notes':
  return (d('M2.3 10.8Q2.7 2.35 13 2.35H27Q37.25 2.35 37.7 10.8Z','url(#gold)')+
    ''.join(c(4.4+i*2.35,12.2,.53,'#d7cdb5') for i in range(14))+
    l('M7.5 20.5H32.5M7.5 29.4H32.5','#c6c6c6',1.05)+l('M7.5 21.15H32.5M7.5 30.05H32.5','#fff',.45))
 if n=='media':
  return d('M15.2 12.4Q15.2 11.2 16.2 10.9L28.7 7.5Q29.9 7.2 29.9 8.5V26Q29.9 29 26.4 30.3Q22.2 31.8 21.9 28.9Q21.7 26.25 25.3 24.95L27.4 24.25V14L17.6 16.6v12.05q0 3.4-3.7 4.4-4.1 1-4.5-1.6-.4-2.7 3.1-4.2l2.7-.85Z','#111113')+l('M16.4 11.9l12.1-3.3','#3d3d3f',.55)
 if n=='mail':
  return (b(6.7,11,26.6,18.3,2.4,'#1276d1')+b(6.7,10.3,26.6,18.3,2.4,'url(#blueglass)')+
   d('M7.4 27.1l9.1-8.8q3.5-3.1 7 0l9.1 8.8q-.3 1.4-2 1.4H9.4q-1.5 0-2-1.4Z','#deefff')+
   d('M7.5 11Q8.2 10.3 9.3 10.3h21.4q1.3 0 2 .8l-10.3 9.2q-2.4 2.3-4.9 0Z',SILK)+l('M8.2 12l9.5 8.5q2.4 2.3 4.6.1l9.7-8.7','#c8dff1',.47))
 if n=='agenda':
  v,wd=day if isinstance(day,tuple) else (day or date.today().day,date.today().weekday())
  wd=('Seg','Ter','Qua','Qui','Sex','Sáb','Dom')[wd]
  return f'<text x="20" y="12.2" fill="#e23128" text-anchor="middle" font-family="sans-serif" font-weight="600" font-size="7.5">{wd}</text><text x="20" y="32.4" fill="#121213" text-anchor="middle" font-family="sans-serif" font-size="23.4">{v}</text>'
 if n=='tasks':
  return ''.join(c(8.9,y,3.38,col)+c(8.9,y,1.8,'#fff')+c(8.9,y,.99,col)+l(f'M15.2 {y}h17.5','#aeb0b2',.95) for y,col in ((10.8,'#008aff'),(20,'#eb372d'),(29.2,'#fb920c')))
 if n=='slides':
  return (b(17.65,19,4.7,12.2,1.4,'url(#blueglass)')+b(12.7,31.2,14.6,2.7,1.35,'url(#blueglass)')+
   d('M10 8.9q.3-1.55 1.9-1.55h16.2q1.6 0 1.9 1.55l1.8 9.7q.45 2.6-2 2.6H10.2q-2.45 0-2-2.6Z','url(#lectern)')+
   l('M11.5 8.2H28.3','#a7dcfe',.55)+c(20,14.2,4.35,'#54b6f3')+d('M20 14.2V9.9Q22.9 10.1 24.2 13.2L20 14.2Z','#82d2ff')+d('M20 14.2l3.3 3.1q1.35-1.45.95-4.05Z','#399ddb'))
 if n=='writer':
  return (l('M10.2 32.5h19.3','#ee8a17',1.8)+d('M7.9 32L9.95 26.6 26.4 8.25Q28.3 6.4 30.2 8l.85.75Q32.52 10.1 31 12l-18.2 17.95Z',AMBER)+
   d('M7.9 32l2.05-5.4 2.85 3.35Z','#ffd961')+d('M7.9 32l.55-1.6 1.05.95Z','#8a5112')+l('M11.1 26.45L27.15 8.65','#ffdb5b',.57)+l('M13.55 28.5L29.9 10.8','#ff9719',.67))
 if n=='tables':
  return (b(6.5,31.1,27,2.45,1.22,'#95e947')+b(7.5,21.4,6.65,8.35,1.7,'url(#greenGlass)')+
    b(16.6,7.3,6.7,22.45,1.8,'url(#greenGlass)')+b(25.7,14.9,6.65,14.85,1.65,'url(#greenGlass)')+
    l('M8.8 22.15h4.0M18 8.15h4M27 15.7h4','#58d53c',.48))
 if n=='capture':
  return (l('M8.3 14.6v-4.45q0-2 2.05-2h4M25.3 8.15h4.35q2.05 0 2.05 2v4.45M31.7 25.35v4.6q0 2-2.05 2H25.3M14.4 31.95h-4.05q-2.05 0-2.05-2v-4.6','#646466',1.65)+
    d('M13.45 16.6h2.85l1.05-1.85h5.35l1.2 1.85h2.9q1.8 0 1.8 1.8v6.2q0 1.8-1.8 1.8H13.45q-1.8 0-1.8-1.8v-6.2q0-1.8 1.8-1.8Z','#202021')+
    c(20,21,3.6,'#535358')+c(20,21,2.5,'#2d3340')+c(20,20.8,1.5,'#484f61')+c(25.3,18.3,.77,'#ffe290'))
 if n=='terminal':
  return l('M9.6 12.8l6.5 4.2-6.5 4.1','#fff',1.56)+l('M17.3 24.4h6.4','#858587',1.2)
 if n=='store':
  # Three frosted fabrication strokes: offset junctions distinguish the Vetra mark.
  return l('M10.2 29.9L21.7 9.8','#a7c7f5',2.9)+l('M18.5 9.8l11.6 20.15','#bdd9f9',2.95)+l('M8.8 24.6h22.4','#dbf3ff',2.85)+l('M18.4 9.7l11.2 19.6','#f4fbff',1.2)+l('M10.5 29.2l4.85-8.5','#e8f8ff',1.05)+l('M9 24.1h15.2','#fafdff',.7)
 if n=='calc':
  return (b(10.45,5.25,19.1,29.3,2.8,'#a1a1a2')+b(10.5,5,19,29.4,2.8,'#303032')+
    b(12.4,7.5,15.2,7.5,1.45,'#0e0e10')+b(13.1,8.2,13.8,6.05,1,'#7c7c7d')+
    ''.join(c(x,y,1.82,'#f9a31d' if x==25.45 else '#e5e5e5')+c(x-.35,y-.4,.65,'#ffc156' if x==25.45 else '#f7f7f7') for y in (18.8,23.9,29) for x in (14.55,20,25.45)))
 if n=='settings':
  return (shape(gear(20,20.5,12.7,14.7), '#56565c')+shape(gear(20,19.9,12.4,15.0,33),'#f1f0f3')+
   c(20,19.9,11.5,'#515158')+c(20,19.9,10.65,'#a4a4a8')+
   ''.join(l(f'M{20+7.7*cos(i*pi/15):.2f} {19.9+7.7*sin(i*pi/15):.2f}L{20+10.2*cos(i*pi/15):.2f} {19.9+10.2*sin(i*pi/15):.2f}','#69696f',1.05) for i in range(30))+
   c(20,19.9,7.45,'#88898d')+l('M20 19.9l-5.2-9M20 19.9l10.4-.7M20 19.9l-5.1 8.8','#ededf1',2.45)+c(20,19.9,2.75,'#dfdfe0')+c(20,19.9,1.65,'#6a6b71'))
 if n=='monitor':
  return (b(3.9,4.2,32.2,31.5,6.1,'#182321')+
     ''.join(l(f'M{x} 6.4v27','#35433e',.38) for x in range(8,35,4))+
     ''.join(l(f'M6.1 {y}h27.5','#35433e',.38) for y in range(8,34,4))+
     l('M5.2 22.5l4.7-.5 2.0-1.5 1.7 1.7 2.6.1 2.0-9.2 2.15 16.7 1.95-12 1.75 4.5 1.8-.9 2.4.1 2.15-2.7 1.5 2.2h2.5','#69e18c',.85))
 if n=='voice':
  bars=(2.0,4.4,6.6,3.8,13.3,24.5,15.7,7.8,28.5,15.1,10.2,4.7,7.8,12.2,5.6,2.4,5.2,4.6,2.4,1.3,1.0)
  return (''.join(b(4.5+1.50*i,20.0-v*.5,.92,v,.46,'#ff553b' if i<11 else '#eeeff1') for i,v in enumerate(bars))+
      l('M21.0 6.8v26.35','#1689ff',.74)+c(21.,6.05,1.02,'#069dff')+c(21.,33.87,.91,'#057efa'))
 if n=='pdf':
  # A luminous paper image and optical ring, with no external image or filters.
  defs='<defs><linearGradient id="prism" x1="20%" y1="0%" x2="53%" y2="100%"><stop stop-color="#00b6ff"/><stop offset=".25" stop-color="#15cdff"/><stop offset=".57" stop-color="#a8acfa"/><stop offset=".79" stop-color="#f6a0d4"/><stop offset="1" stop-color="#ffe2a6"/></linearGradient><radialGradient id="violetGlow" cx="70%" cy="80%" r="85%"><stop stop-color="#f381e8"/><stop offset=".43" stop-color="#67b6ff"/><stop offset="1" stop-color="#1ae1ff" stop-opacity="0"/></radialGradient><linearGradient id="prismRim" x1="16%" y1="0%" x2="82%" y2="100%"><stop stop-color="#fff"/><stop offset=".34" stop-color="#a3aeb2"/><stop offset=".52" stop-color="#6e787f"/><stop offset=".80" stop-color="#e4e6e9"/><stop offset="1" stop-color="#90979d"/></linearGradient><radialGradient id="prismLens" cx="33%" cy="40%" r="80%"><stop stop-color="#ffade9"/><stop offset=".35" stop-color="#ffc2ef"/><stop offset=".62" stop-color="#b58cf4"/><stop offset="1" stop-color="#80e2fb"/></radialGradient></defs>'
  return (defs+b(6.2,7.2,26.8,25.9,4.65,'url(#prism)')+b(6.2,7.2,26.8,25.9,4.65,'url(#violetGlow)')+
    d('M7.4 25.75q5.3-7.5 9.2-2.85 2 2.8 7.3 1.65 8.6-1.6 8.75 4.9-.5 3.4-4.8 3.4h-16.5q-3.85 0-3.95-3.5Z','#fcadea').replace('<path ','<path opacity=".36" ')+
    c(26.65,27.15,9.3,'#c1c3c4')+c(26.3,26.6,9.07,'url(#prismRim)')+c(26.3,26.6,7.42,'#e6e9eb')+
    c(26.3,26.6,6.22,'#20272d')+c(26.3,26.6,4.65,'#424d5c')+c(26.3,26.6,3.85,'url(#prismLens)')+
    l('M20.1 24.7q1.25-4.15 4.65-4.55','#4b535b',.52)+l('M21.1 32.2q3.0 3.2 7.5 1.0','#fafbfc',.56))
 if n=='grid':
  return (b(7,7.8,26,6.5,2.4,'#a9b5c3')+l('M10.2 10.5h14','#e6edf2',.7)+
   ''.join(b(7+9.3*x,17.1+8.45*y,7.25,6.9,1.7,('#59b8f5','#ee6788','#67ceb1','#fdba64','#84a4e7','#9980cd')[x+y*3]) for y in range(2) for x in range(3)))
 if n=='trash':
  return (d('M5.2 6.8Q20.2 2.8 34.8 6.8L31.5 30Q31.1 33.25 28.1 34Q20 36.3 11.8 34Q8.8 33.25 8.35 30Z','url(#greyglass)')+
    l('M5.55 7l3.45 23.2q.4 2.7 3 3.4 7.9 2.2 15.9 0 2.55-.7 3-3.45L34.4 7','#d7dfe2',.75)+
    oval(20,6.95,14.6,2.55,'#8a9ba3')+oval(20,6.65,13.85,1.7,'#63757e')+
    l('M6.5 6.55Q20 3.9 33.4 6.55','#ecf6fa',.77)+l('M9.2 10.3l2.9 20.9q.25 1.3 1.85 1.6','#c9d4db',.55))
 return None

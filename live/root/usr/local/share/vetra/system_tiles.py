"""Original Vetra enamel-and-glass application tiles. All coordinates in logical units.

Each tile has the same optical perimeter; the lens and object are separate shapes.
No bitmaps, SVG filters or external assets. QtSvg can render this at any DPR.
"""
from datetime import date
from lens_objects import PALETTE,DEFS,obj

# A continuous 9.6-unit corner, not a circle inscribed in a tile.
EDGE = 'M13 2H27C35 2 38 5 38 13V27C38 35 35 38 27 38H13C5 38 2 35 2 27V13C2 5 5 2 13 2Z'
# Cold-to-warm dyads are intentionally different by function, not by launch order.
PIGMENTS = PALETTE

def path(d,fill,attr=''):
    return f'<path d="{d}" fill="{fill}" {attr}/>'

def line(d,fill='#fcfdff',width=1.6):
    return path(d,'none',f'stroke="{fill}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"')

def circle(x,y,r,fill):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>'

def rounded(x,y,w,h,r,fill):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'

def shade(color,factor):
    if len(color)==4:color="#"+"".join(x*2 for x in color[1:])
    vals=[min(255,round(int(color[k:k+2],16)*factor)) for k in (1,3,5)]
    return '#'+''.join(f'{v:02x}' for v in vals)

def glyph(name,mark,lo,day):
    milk='url(#milk)'
    if name=='files':
        return (path('M6.5 13Q6.5 11 9 11H15L18 14H30Q32 14 32 16V28H8Z','#174e86')+
                rounded(9,14,21,12,1.8,'#deeffb')+
                path('M7.5 18Q7.5 16 10 16H31.5Q33.5 16 33 18.5L31.5 27Q31 29.5 28 29.5H10Q7.5 29.5 7.5 27Z','url(#face)')+
                line('M9 17.4H31','#fbfdff',.85))
    if name=='web':
        # A wind-rose instrument; forked white arrow and a coral counterweight.
        return (circle(20,20,13,'#c8ddeb')+circle(20,20,11.8,'#284b6a')+
                line('M20 9.6v2M30.4 20h-2M20 30.4v-2M9.6 20h2','#c6dce9',1)+
                path('M27.8 11L22.5 22.2L17.6 17.6Z','#fffaf0')+
                path('M12.2 29L17.6 17.6L22.5 22.2Z','#ef9f80')+circle(20,20,1.4,'#e2edf4'))
    if name=='notes':
        return (rounded(8.5,8,23,25.5,2.4,'#a47b37')+
                rounded(8.5,7,23,25,2.4,milk)+path('M8.5 10Q8.5 7 11 7H29Q31.5 7 31.5 10V13H8.5Z','#e7b448')+
                line('M12.5 17H27M12.5 21H27M12.5 25H22','#8e8d86',1.25))
    if name=='photos':
        return (rounded(7,8,26,24,3,'#eaf2ed')+
                path('M9 11H31V28H9Z','#75b7c9')+circle(25,15,2.6,'#ffe4a3')+
                path('M9 25L16 17L26 28H9Z','#3c7979')+
                path('M9 27L23 19L31 26V28H9Z','#20575f'))
    if name=='media':
        return (circle(21,19,12,'#813551')+circle(21,18,11,milk)+
                path('M18 12Q18 11 19 11.6L27 17Q28 17.8 27 18.5L19 24Q18 24.7 18 23Z','#a34562')+
                line('M8 31h9M10 28h3','#f8c7c7',1))
    if name=='terminal':
        return rounded(6.7,9,26.6,22,3,'#151820')+line('M10 13.2H30','#8395a3',.9)+line('M11.5 17l5 4-5 4M19 25h7','#c5f0d7',1.9)
    if name=='settings':
        return (line('M10 12.5H30M10 20H30M10 27.5H30','#405064',2.1)+
                ''.join(circle(x,y+.9,3.55,'#45505f')+circle(x,y,3.4,milk) for x,y in [(15,12.5),(25,20),(18,27.5)]))
    if name=='agenda':
        value=day or date.today().day
        return (rounded(8,8,24,25,3,lo)+rounded(8,7.5,24,24.5,3,'#faf9f2')+
                path('M8 10Q8 7.5 11 7.5H29Q32 7.5 32 10V14H8Z','#be564c')+
                f'<text x="20" y="27.8" text-anchor="middle" font-family="sans-serif" font-size="14" font-weight="bold" fill="#303941">{value}</text>')
    if name=='mail':
        return (rounded(6.5,11,27,19,2.5,'#275e90')+rounded(6.5,10,27,19,2.5,milk)+
                line('M8 12l11 8.5q1 1 2 0L32 12','#4b82ae',1.5))
    if name in ('writer','tables','slides','pdf'):
        obj=path('M11 6.8H24L30 12.8V31Q30 33 28 33H12Q10 33 10 31V9Q10 6.8 11 6.8Z',milk)+path('M24 7v6h6Z','#becad0')
        return obj+line({'writer':'M14 17h12M14 21h12M14 25h8','tables':'M14 17h12v10H14ZM14 21h12M19 17v10','slides':'M14 26V21M19 26v-9M24 26v-7','pdf':'M14 25q7-6 7-11-3 7 5 10-7-3-12 1'}[name],lo,1.6)
    if name=='grid':
        return ''.join(rounded(8.5+8*x,8.5+8*y,6.6,6.6,2.1,['#eaebef','#b9dbe7','#e7cda7'][(x+2*y)%3]) for x in range(3) for y in range(3))
    if name=='trash':
        return path('M10 13h20l-2 17q-.3 2-3 2H15q-2.7 0-3-2Z',milk)+line('M9 11.5h22M16 8.5h8','#ecf2f4',2.1)+line('M16 17l.6 10M20 17v10M24 17l-.6 10',lo,1.2)
    if name in ('display','remote'):
        return (rounded(6,9,28,19,2.6,milk)+path('M8 11h24v13H8Z','#325a86')+path('M8 21Q18 21 24 16L32 13v11H8Z','#6399bb')+
                (line('M20 28v3M14 32h12','#eef1ef',1.9) if name=='display' else rounded(25,17,8,15,2,'#d7e8ee')+rounded(26.5,19,5,9,1,lo)))
    if name=='voice':
        return ''.join(rounded(8+i*3.1,20-h/2,1.9,h,.9,'#fff8f1') for i,h in enumerate((5,11,8,19,13,22,10,6)))
    if name=='monitor':
        return rounded(6.7,9,26.6,22,3,'#223b44')+line('M9 23h5l3-7 4 11 3-7h7','#a2e8ca',1.7)
    if name=='calc':
        return rounded(9,6.5,22,27,3.2,'#37363b')+rounded(12,9.5,16,6.5,1.5,'#e6e5d7')+''.join(circle(x,y,1.8,'#edd3aa' if x==26 else '#e9e9e4') for x in (14,20,26) for y in (20,25,30))
    if name=='archive':
        return path('M7 14L20 9l13 5v13L20 32 7 27Z','#d4ab72')+path('M7 14l13-5 13 5-13 5Z','#f3d9a1')+path('M17 10.1l4.5-1.6 12 4.7-4.1 1.6Z','#fff0c7')+line('M20 19v12M8 14l12 5 12-5',lo,1)
    if name=='store':
        return path('M9 15h22l1 14q0 2-3 2H11q-3 0-3-2Z',milk)+line('M15 16v-3a5 5 0 0 1 10 0v3',lo,1.7)+line('M15 21l4 4 7-7',lo,1.5)
    # Peripheral utilities retain the Vetra symbol vocabulary on enamel.
    return line(mark,'#121b2c',2.1).replace('<path','<path transform="translate(6.5 7.4) scale(1.11)" opacity=".30"') + line(mark,'#fffaf5',1.85).replace('<path','<path transform="translate(6.5 6.4) scale(1.11)"')

def tile(name,mark,dark,day=None):
    hi,lo=PIGMENTS.get(name,('#8cabc8','#526e98'))
    if dark:
        hi=shade(hi,.77);lo=shade(lo,.77)
    defs=f'''<defs>
    <linearGradient id="pig" x1="0%" y1="0%" x2="28%" y2="100%"><stop stop-color="{hi}"/><stop offset="1" stop-color="{lo}"/></linearGradient>
    <linearGradient id="rim" x1="0%" y1="0%" x2="18%" y2="100%"><stop stop-color="white" stop-opacity=".85"/><stop offset=".46" stop-color="white" stop-opacity=".27"/><stop offset="1" stop-color="{lo}"/></linearGradient>
    <linearGradient id="milk" x2="15%" y2="100%"><stop stop-color="#fff"/><stop offset="1" stop-color="#d8e6e7"/></linearGradient>
    <linearGradient id="face" x2="0%" y2="100%"><stop stop-color="#b5ecfe"/><stop offset="1" stop-color="#6cbbec"/></linearGradient>
    {DEFS}<clipPath id="field">{path(EDGE,"white")}</clipPath></defs>'''
    under=path(EDGE,'#182431','transform="translate(0 .75)" opacity=".38"')
    body=path(EDGE,'url(#pig)','stroke="url(#rim)" stroke-width=".40"')
    object_art=obj(name,day)
    if object_art is None:object_art=glyph(name,mark,lo,day)
    if dark and name=='tasks':object_art=object_art.replace('#aeb0b2','#59616a')
    if name=='trash':return defs+'<g opacity="'+('.91' if dark else '1')+'">'+object_art+'</g>'
    return defs+'<g transform="translate(-.76 -.76) scale(1.038)">'+under+body+'<g clip-path="url(#field)">'+object_art+'</g></g>'

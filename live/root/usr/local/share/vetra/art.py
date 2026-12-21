"""Original vector artwork shared by the shell, window frames and apps."""
from pathlib import Path
from functools import lru_cache
from PyQt6.QtCore import QByteArray, Qt, QRectF, QSize
from PyQt6.QtGui import QIcon, QIconEngine, QPainter, QPixmap, QColor
from PyQt6.QtSvg import QSvgRenderer

# Pictograms use a 24-unit grid. Application tiles are rendered at multiple scales.
paths={
"focus-ring":"M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18",
"rail-folder":"M3 7V5q0-1 1-1h5l2 2h9q1 0 1 2v10q0 2-2 2H5q-2 0-2-2z M3 9h18",
"focus-moon":"M20 14A9 9 0 0 1 10 4a8.6 8.6 0 1 0 10 10z",
"focus-work":"M3 7h18v13H3z M9 7V4h6v3M3 12q9 3 18 0M12 12v3",
"focus-person":"M12 4a3.5 3.5 0 1 0 .1 0M5 20q0-6 7-6t7 6z",
"info":"M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18M12 11v6M12 7h.01",
"panel-right":"M4 5h16q1 0 1 1v12q0 1-1 1H4q-1 0-1-1V6q0-1 1-1zM14 5v14",
"mute":"M3 10h4l5-5v14l-5-5H3z M16 9l6 6 M16 15l6-6",
"contrast":"M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18M12 3v18M15 5v14M18 7v10",
"sun":"M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1 1M18 18l1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0",
"offline":"M3 3l18 18M2 9l4-2M9 5q6-2 13 3M5 13l4-2M15 10l4 2M8 17l4-2M12 21h.1",
"trash":"M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3M10 10v7M14 10v7",
"agenda":"M4 5h16v16H4zM8 3v5M16 3v5M4 10h16M8 14h2M14 14h2M8 17h2",
"store":"M4 8h16l1 13H3zM8 10V7a4 4 0 0 1 8 0v3",
"mail":"M3 5h18v14H3zM3 6l9 7 9-7",
"writer":"M5 4h14v16H5zM8 8h8M8 12h8M8 16h4",
"tables":"M3 4h18v16H3zM3 9h18M3 14h18M10 9v11M16 9v11",
"slides":"M3 4h18v13H3zM12 17v4M8 21h8M7 13v-3M12 13V7M17 13V9",
"capture":"M3 9V4h5M16 4h5v5M21 15v5h-5M8 20H3v-5M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
"voice":"M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0zM5 10v2a7 7 0 0 0 14 0v-2M12 19v3",
"archive":"M3 4h18v5H3zM5 9v11h14V9M10 13h4",
"remote":"M2 5h15v11H2zM9 16v4M5 20h8M18 10h4v11h-6v-3",
"install":"M3 16l2.2-5h3M21 16l-2.2-5h-3M3 16h18v4H3z M16.7 18h1 M12 2.5v10M8.8 9.2l3.2 3.3 3.2-3.3",
"devices":"M5 5h14v14H5zM9 9h6v6H9zM8 2v3M16 2v3M8 19v3M16 19v3M2 8h3M2 16h3M19 8h3M19 16h3",
"backup":"M12 2l9 4v5q0 7-9 11-9-4-9-11V6zM8 12l3 3 5-6",
"events":"M4 17h16l-2-3V9a6 6 0 0 0-12 0v5zM10 20q2 3 4 0",
"tasks":"M2 5h13v13H2zM17 7h5v13H9",
"history":"M3 6v5h5M3 11a9 9 0 1 1 2 7M12 7v6l4 2",
"personal":"M5 16l11-12 4 4-12 11H4zM13 7l4 4",
"copy":"M4 15V3h12M8 7h12v14H8z",
"paste":"M8 5H4v16h16V5h-4M9 3h6v4H9zM8 12h8M8 16h6",
"cut":"M6 15L19 3M5 3l14 12M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0 M21 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0",

"search":"M16 16l5 5 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0",
"settings":"M12 2l2 .3.8 2.4 2 .9 2.2-1 2.1 3.5-2 1.8v4.2l2 1.8-2.1 3.5-2.2-1-2 .9-.8 2.4-2 .3-2-.3-.8-2.4-2-.9-2.2 1-2.1-3.5 2-1.8V9.9l-2-1.8L5 4.6l2.2 1 2-.9.8-2.4z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0",
"web":"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M3 12h18 M12 3q-8 9 0 18 8-9 0-18",
"notes":"M5 6h14M5 11h10M5 16h6 M13 21l1-4 6-6 3 3-6 6z",
"photos":"M3 17l6-6 4 4 3-3 5 5M3 7q0-3 3-3h12q3 0 3 3v10q0 3-3 3H6q-3 0-3-3z M16 8a1 1 0 1 1-2 0 1 1 0 1 1 2 0",
"audio":"M3 10h4l5-5v14l-5-5H3z M16 9q3 3 0 6 M19 6q6 6 0 12",
"media":"M9 18V5l11-2v13M9 9l11-2 M9 18a3 2.5 0 1 1-6 0 3 2.5 0 0 1 6 0 M20 16a3 2.5 0 1 1-6 0 3 2.5 0 1 1 6 0",
"terminal":"M4 6l6 6-6 6M13 18h7",
"calc":"M4 7h6M7 4v6M15 7h6M5 15l4 4M9 15l-4 4M15 15h6M15 19h6",
"pdf":"M5 4q0-1 1-1h8l5 5v12q0 1-1 1H6q-1 0-1-1zM14 3v6h5M8 13h8M8 17h6",
"monitor":"M2 12h5l3-7 4 14 3-7h5",
"display":"M2 6q0-2 2-2h16q2 0 2 2v10q0 1-2 1H4q-2 0-2-2zM12 17v3M8 20h8",
"updates":"M4 10a8 8 0 0 1 14-3l2 2M20 4v5h-5M20 14a8 8 0 0 1-14 3l-2-2M4 20v-5h5",
"net":"M2 8q10-8 20 0M5 12q7-6 14 0M8 16q4-4 8 0M12 20h.1",
"user":"M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21q0-7 8-7t8 7",
"power":"M12 2v9M7 5a8.5 8.5 0 1 0 10 0",
"home":"M4 10l8-7 8 7v10H4zM10 20v-6h4v6",
"download":"M12 3v13M6 10l6 6 6-6M4 17v4h16v-4",
"back":"M10 5l-7 7 7 7M3 12h18","next":"M14 5l7 7-7 7M21 12H3",
"up":"M5 10l7-7 7 7M12 3v18","add":"M5 12h14M12 5v14",
"grid":"M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
"list":"M3 6h18M3 12h18M3 18h18",
"folder":"M3 6q0-2 2-2h5l3 3h6q2 0 2 2v9q0 2-2 2H5q-2 0-2-2zM3 10h18",
"close":"M5 5l14 14M19 5L5 19","max":"M5 5h14v14H5z","min":"M5 12h14",
"theme":"M20 15a9 9 0 0 1-11-11 9 9 0 1 0 11 11",
"play":"M7 4l12 8-12 8z","pause":"M8 5v14M16 5v14",
}
colors={
"trash":("#819aba","#405c7e"),"agenda":("#fe7769","#c63245"),"store":("#768aff","#434ac3"),
"mail":("#62bafa","#1460c1"),"writer":("#8ba4ff","#4052cf"),"tables":("#56d599","#067657"),
"slides":("#ffb254","#df541b"),"capture":("#62c3fd","#1766c1"),"voice":("#fb7f99","#b82950"),
"archive":("#ffc562","#b77829"),"remote":("#7e9aea","#465996"),"install":("#aa95bf","#665476"),"devices":("#73a4ae","#365968"),
"backup":("#55cebd","#087e78"),"history":("#5cc8cc","#1769a2"),"personal":("#c989ff","#7657ca"),
"events":("#608afc","#2655b9"),"tasks":("#7cadf7","#1c489e"),

"web":("#44dadd","#1463df"),"notes":("#ffce57","#ea8621"),"photos":("#49d9b2","#008480"),
"media":("#ff7799","#d02776"),"settings":("#8e9bb2","#384860"),"terminal":("#485166","#111928"),
"calc":("#9279fc","#5237ca"),"pdf":("#ff8077","#da3542"),"monitor":("#51c2fa","#386be4"),
"display":("#75bad6","#427794"),"updates":("#5e89ff","#2743bf"),
}
aliases={"edit-find":"search","user-identity":"user","preferences-system":"settings",
"system-reboot":"updates","system-shutdown":"power","network-wired":"net",
"audio-volume-high":"audio","video-display":"display","preferences-desktop-theme":"theme",
"battery":"power","system-software-update":"updates","folder-documents":"pdf",
"folder-downloads":"download","folder-pictures":"photos","folder-music":"media",
"folder-videos":"play","user-home":"home","computer":"display","go-previous":"back",
"go-next":"next","go-up":"up","list-add":"add","view-list-icons":"grid",
"view-list-details":"list","folder-new":"folder","document-open":"folder"}
def tile_art(name,ink):
    a,b=colors.get(name,("#689bff","#3258d6"))
    def grad(id,top,bottom):
        return f'<linearGradient id="{id}" x2="0" y2="1"><stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'
    def plate(top,bottom):
        return grad('p',top,bottom)+'<rect x="1.5" y="1.5" width="37" height="37" rx="10" fill="url(#p)" stroke="#ffffff" stroke-opacity=".32" stroke-width=".8"/>'
    def circle(x,y,r,c):
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>'
    def path(d,c):
        return f'<path d="{d}" fill="{c}"/>'
    def line(d,c,w=2):
        return f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
    if name=="grid":
        return ''.join(circle(x,y,2.4,ink) for x in (11,20,29) for y in (11,20,29))
    if name=="tasks":
        return ('<rect x="4" y="7" width="25" height="20" rx="4" fill="#809ccc"/>'
                '<rect x="11" y="14" width="25" height="20" rx="4" fill="#f3f6ff" stroke="#6884b1"/>')
    if name=="display":
        return (grad('screen','#8acbff','#484bc7')+line('M20 30V36M13 36H27','#c2c7d4',2.6)+
                '<rect x="1" y="4" width="38" height="27" rx="4" fill="url(#screen)" stroke="#d4dbe8" stroke-width="1.5"/>'+
                path('M2 25Q15 25 22 17T38 8V26Q38 30 35 30H5Q2 30 2 25','#333b85'))
    if name=="trash":
        return (grad('bin','#f0f3f6','#8c9aac')+path('M6 9H34L31 35Q31 38 26 38H14Q9 38 9 35Z','url(#bin)')+
            line('M5 8H35M15 4H25','#e3e7ed',3.3)+line('M14 15L15 31M20 15V31M26 15L25 31','#78889f',1.8))
    if name=="web":
        return (grad('sky','#60d8ff','#3648dc')+circle(20,20,18.6,'url(#sky)')+
            path('M7 23L32 8L24 33L17 24Z','#d4e6ff')+
            path('M7 23L32 8L16 21Z','#ffffff')+path('M16 21L32 8L17 29Z','#1b4299')+
            path('M19 22L32 8L24 33Z','#fff'))
    if name=="notes":
        return (grad('paper','#ffeb9c','#ffbe44')+path('M5 8Q5 2 11 2H30Q36 2 36 8V28L26 38H11Q5 38 5 32Z','url(#paper)')+
            path('M26 38V32Q26 28 30 28H36Z','#fff7db')+
            line('M15 13H29M15 18H26','#805529',1.7)+line('M4 10H8M4 16H8M4 22H8M4 28H8','#fff5d5',2.6))
    if name=="photos":
        return (plate('#bcdfff','#819ef9')+circle(25,13,6,'#fff5bf')+
            path('M1.5 28L12 14Q13 13 14 14L34 36Q32 38.5 27 38.5H12Q1.5 38.5 1.5 28','#2a8b8d')+
            path('M4 35L23 20Q25 18 27 20L38.5 29Q38 38.5 29 38.5H12Q7 38.5 4 35','#195369')+
            path('M3 33Q17 23 38 29Q37 39 27 38.5H12Q5 38 3 33','#83d2aa'))
    if name=="media":
        return (grad('m','#ff9269','#e02f58')+circle(20,20,18.5,'url(#m)')+path('M14.8 12Q14.8 10 17 11L30 19Q31 20 30 21L17 29Q14.8 30 14.8 28Z','#fff'))
    if name=="terminal":
        return (plate('#363940','#101114')+line('M9 13L16 20L9 27','#f4f4f4',2.6)+line('M20 27H30','#8cdeca',2.4))
    if name=="settings":
        return (plate('#e6edf5','#8896a8')+line('M9 14H31M9 26H31','#414c61',4)+
            circle(16,14,5.4,'#596576')+circle(16,13.4,4.6,'white')+
            circle(25,26,5.4,'#596576')+circle(25,25.4,4.6,'white'))
    if name=="mail":
        return (plate('#57caff','#1969e6')+'<rect x="5.5" y="10" width="29" height="21" rx="3" fill="white"/>'+line('M5 12L19 22Q20 23 21 22L35 12','#328bfa',1.6))
    if name in ("writer","tables","slides"):
        return (plate(a,b)+path('M9 6H24L31 13V34H9Z','#fff')+path('M24 6V13H31Z','#cbd9ee')+
            line({'writer':'M13 17H27M13 21H27M13 25H23','tables':'M13 17H27V28H13ZM13 22H27M19 17V28','slides':'M14 27V22M20 27V16M26 27V19'}[name],b,1.7))
    if name=="agenda":
        from datetime import date
        return plate('#ffffff','#edf1f8')+line('M10 8H30','#ef5954',3)+f'<text x="20" y="31" text-anchor="middle" font-family="Noto Sans" font-size="21" fill="#1c2531">{date.today().day}</text>'
    return plate(a,b)+f'<path d="{paths.get(name,paths["grid"])}" transform="translate(6 6) scale(1.167)" fill="none" stroke="#fff" stroke-width="1.95" stroke-linecap="round" stroke-linejoin="round"/>'

@lru_cache(None)
def cached_icon(name,tile,ink):
    if name.startswith("/") or name=="files":
        file=Path(name) if name.startswith("/") else Path(__file__).with_name("folder.svg")
        if file.name=="vetra.svg" and not file.is_file():
            file=Path(__file__).resolve().parents[3]/"share/icons/hicolor/scalable/apps/vetra.svg"
        if file.name=="vetra.svg" and file.is_file():
            return render(file.read_bytes().replace(b"#f8fafc",ink.encode()))
        return render(file.read_bytes()) if file.is_file() else QIcon()
    name=aliases.get(name,name)
    if tile:
        body=tile_art(name,ink)
    else:
        body=f'<path d="{paths.get(name,paths["grid"])}" fill="none" stroke="{ink}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" transform="translate(2 2) scale(1.5)"/>'
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 40 40">{body}</svg>'
    return render(svg.encode())

class VectorIcon(QIconEngine):
    """Render each requested physical size from SVG; never stretch a cached low-res icon."""
    def __init__(self, source):
        super().__init__()
        self.source=source
        self.renderer=QSvgRenderer(QByteArray(source))
        self._cache={}
    def clone(self):
        return VectorIcon(self.source)
    def key(self):
        return "VetraVector"
    def actualSize(self,size,mode,state):
        return size
    def paint(self,painter,rect,mode,state):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if mode==QIcon.Mode.Disabled:
            painter.setOpacity(painter.opacity()*.45)
        self.renderer.render(painter,QRectF(rect))
        painter.restore()
    def pixmap(self,size,mode,state):
        if not size.isValid() or size.isEmpty(): return QPixmap()
        key=(size.width(),size.height(),mode,state)
        if key in self._cache: return QPixmap(self._cache[key])
        pix=QPixmap(size)
        pix.fill(Qt.GlobalColor.transparent)
        painter=QPainter(pix)
        self.paint(painter,pix.rect(),mode,state)
        painter.end()
        if len(self._cache)>=32: self._cache.pop(next(iter(self._cache)))
        self._cache[key]=QPixmap(pix)
        return pix
    def scaledPixmap(self,size,mode,state,scale):
        # Qt 6.8+ passes logical dimensions. Paint at device resolution.
        pix=self.pixmap(QSize(int(size.width()*scale+.5),int(size.height()*scale+.5)),mode,state)
        pix.setDevicePixelRatio(scale)
        return pix

def render(source):
    return QIcon(VectorIcon(source))

@lru_cache(None)
def document(kind):
    color=colors.get(kind,colors["notes"])[1]
    mark=paths.get(kind,paths["notes"])
    svg=f"""<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
    <rect x="14" y="6" width="43" height="55" rx="6" fill="#243355" opacity=".14"/>
    <path d="M20 3h23l13 13v36q0 6-6 6H20q-6 0-6-6V9q0-6 6-6Z" fill="#fff" stroke="#cdd4e0"/>
    <path d="M43 3v9q0 4 4 4h9" fill="{color}" opacity=".28"/>
    <path d="M24 21h21M24 28h21M24 35h21M24 42h17" stroke="{color}" stroke-width="2.5" opacity=".34" stroke-linecap="round"/>
    <rect x="4" y="26" width="30" height="30" rx="8" fill="{color}"/>
    <path d="{mark}" transform="translate(8 30) scale(.91)" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>"""
    return render(svg.encode())

symbol_names={}

def icon(name,tile=False):
    from theme import colors
    result=cached_icon(name,tile,colors()[2])
    if not tile: symbol_names[result.cacheKey()]=name
    return result

@lru_cache(None)
def place_icon(symbol):
    if not symbol: return icon("files")
    folder=Path(__file__).with_name("folder.svg").read_text()
    colors={"writer":("#adcaff","#5579ea"),"photos":("#c7b1ff","#895ada"),
            "copy":("#c2d3e2","#7891ae"),"media":("#ffa9ba","#eb5887"),
            "user":("#ffd38b","#eb9240"),"download":("#85e5db","#299b95"),"play":("#aeb6ff","#655ccc")}
    if symbol in colors:
        a,b=colors[symbol]
        folder=folder.replace("#89d6ff",a).replace("#3184ed",b).replace("#ace4ff",a).replace("#2273db",b)
    stamp=f'<path d="{paths[symbol]}" transform="translate(20 27)" fill="none" stroke="#ffffff" stroke-opacity=".87" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>'
    return render(folder.replace("</svg>",stamp+"</svg>").encode())

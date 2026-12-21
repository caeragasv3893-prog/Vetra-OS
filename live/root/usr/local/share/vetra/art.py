"""Original vector artwork shared by the shell, window frames and apps."""
from pathlib import Path
from functools import lru_cache
from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

# Pictograms use a 24-unit grid. Application tiles are rendered at multiple scales.
paths={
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
"archive":("#ffc562","#b77829"),"remote":("#7e9aea","#465996"),"devices":("#73a4ae","#365968"),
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
@lru_cache(None)
def cached_icon(name,tile,ink):
    if name.startswith("/") or name=="files":
        file=Path(name) if name.startswith("/") else Path(__file__).with_name("folder.svg")
        return render(QSvgRenderer(str(file)))
    name=aliases.get(name,name)
    body=""
    stroke=ink
    if tile:
        a,b=colors.get(name,("#77a8fb","#3661c7"))
        body=f"""<defs>
        <linearGradient id="t" x2=".42" y2="1"><stop stop-color="{a}"/><stop offset=".6" stop-color="{b}"/><stop offset="1" stop-color="#18192b"/></linearGradient>
        <linearGradient id="rim" x2=".55" y2="1"><stop stop-color="#fff"/><stop offset=".55" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>
        <rect x="1" y="1" width="38" height="38" rx="13" fill="#171822"/>
        <rect x="1" y="1" width="38" height="38" rx="13" fill="url(#t)" opacity=".42" stroke="url(#rim)" stroke-width="1.2"/>
        <path d="M3 16Q3 3 16 3H25Q35 3 36 11Q16 10 3 26Z" fill="#fff" opacity=".055"/>"""
        stroke="#f8f6ff"
    path=paths.get(name,paths["grid"])
    transform="translate(6.8 6.8) scale(1.10)" if tile else "translate(2 2) scale(1.5)"
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 40 40">{body}<path d="{path}" fill="none" stroke="{stroke}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" transform="{transform}"/></svg>'
    renderer=QSvgRenderer(QByteArray(svg.encode()))
    return render(renderer)

def render(renderer):
    result=QIcon()
    for size in (14,16,18,19,20,22,23,24,28,29,32,35,40,46,62,64,96):
        pix=QPixmap(size,size)
        pix.fill(Qt.GlobalColor.transparent)
        p=QPainter(pix)
        renderer.render(p)
        p.end()
        result.addPixmap(pix)
    return result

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
    return render(QSvgRenderer(QByteArray(svg.encode())))

symbol_names={}

def icon(name,tile=False):
    from theme import colors
    result=cached_icon(name,tile,colors()[2])
    if not tile: symbol_names[result.cacheKey()]=name
    return result

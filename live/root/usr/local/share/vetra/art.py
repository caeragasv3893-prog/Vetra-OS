"""Original vector artwork shared by the shell, window frames and apps."""
from pathlib import Path
from functools import lru_cache
from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

# Pictograms use a 24-unit grid. Application tiles are rendered at multiple scales.
paths={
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
def icon(name,tile=False):
    if name.startswith("/") or name=="files":
        file=Path(name) if name.startswith("/") else Path(__file__).with_name("folder.svg")
        return render(QSvgRenderer(str(file)))
    name=aliases.get(name,name)
    body=""
    stroke="#253040"
    if tile:
        a,b=colors.get(name,("#77a8fb","#3661c7"))
        body=f'<defs><linearGradient id="t" x2="0.35" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs><rect x="1" y="1" width="38" height="38" rx="10" fill="url(#t)"/>'
        stroke="#ffffff"
    path=paths.get(name,paths["grid"])
    transform="translate(6 6) scale(1.16)" if tile else "translate(2 2) scale(1.5)"
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 40 40">{body}<path d="{path}" fill="none" stroke="{stroke}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" transform="{transform}"/></svg>'
    renderer=QSvgRenderer(QByteArray(svg.encode()))
    return render(renderer)

def render(renderer):
    result=QIcon()
    for size in (16,20,24,32,40,64,96):
        pix=QPixmap(size,size)
        pix.fill(Qt.GlobalColor.transparent)
        p=QPainter(pix)
        renderer.render(p)
        p.end()
        result.addPixmap(pix)
    return result

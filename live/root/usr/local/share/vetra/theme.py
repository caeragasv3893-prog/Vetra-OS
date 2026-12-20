"""Shared Vetra colour and scale preferences."""
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPalette,QColor
from data import prefs

THEMES={"Pérola":("#f6f7fa","#ffffff","#202631","#e7eaf0","#dce7fe","#3562d3","#58677c"),
        "Bruma":("#ebf3f5","#f9fefe","#172b38","#dae8ed","#c4e7ef","#147e92","#456677"),
        "Areia":("#faf6f0","#fffdfa","#342a21","#efe7dc","#f3dfc5","#ae5e24","#685649"),
        "Noite":("#1c202b","#141821","#f2f4fb","#2b3140","#364772","#426de4","#aab4ca"),
        "Ameixa":("#252232","#1c1926","#f7f2ff","#3a324b","#51416c","#8151c9","#bfb2d4"),
        "Contraste":("#000000","#0d0d0d","#ffffff","#292929","#155289","#1455b4","#efefef")}
ACCENTS=["#3562d3","#7249c6","#16745c","#af4248","#af5f22","#12788e"]

def colors(config=None):
    cfg=prefs() if config is None else config
    bg,base,fg,hover,tint,ac,muted=THEMES.get(cfg.get("theme"),THEMES["Pérola"])
    return bg,base,fg,hover,tint,cfg["accent"] if cfg.get("accent") in ACCENTS else ac,muted

def apply(app,css):
    app._theme_key=None
    def refresh():
        cfg=prefs()
        key=(cfg.get("theme"),cfg.get("accent"),cfg.get("large"))
        if app._theme_key==key: return
        app._theme_key=key
        bg,base,fg,hover,tint,ac,muted=colors(cfg)
        palette=QPalette()
        for role,value in [("Window",bg),("Base",base),("Button",bg),("Text",fg),("WindowText",fg),
                           ("ButtonText",fg),("Highlight",ac),("HighlightedText","#ffffff"),
                           ("PlaceholderText",muted),("AlternateBase",hover),("ToolTipBase",bg),("ToolTipText",fg)]:
            palette.setColor(getattr(QPalette.ColorRole,role),QColor(value))
        app.setPalette(palette)
        out=css
        for keys,v in [(["#202631","#202630","#242831","#152b51"],fg),
                       (["#536073","#526078","#58677c"],muted),
                       (["#f6f7fa","#f7f8fb","#f7f8fa"],bg),
                       (["#dce7fe","#e2e8f4","#e0e9fb","#d3ddf2","#d3dcef"],tint),
                       (["#e6e9ef","#e9ebef","#e4e9f2","#e4e8f1","#e5e9f2","#e8ecf3","#edf2fc"],hover),
                       (["#3562d3","#3864d6","#3765d6","#3466dd","#476fd7","#4b78e1"],ac),
                       (["#dfe4ec","#cdd1d9","#d3d8e2","#d6dbe4","#e3e5e9"],hover)]:
            for k in keys: out=out.replace(k,v)
        for token in ("background:white;","background: white;","background:#fff;"):
            out=out.replace(token,"background:"+base+";")
        if cfg.get("large"): out=out.replace("10pt","11pt").replace("9pt","10pt")
        out+=f"""
        QMenu {{background:{bg};color:{fg};padding:6px;border:1px solid {hover};}}
        QMenu::item {{padding:8px 26px 8px 12px;border-radius:6px;}}
        QMenu::item:selected {{background:{tint};}}
        QMenu::separator {{height:1px;background:{hover};margin:5px 8px;}}
        QToolTip {{background:{bg};color:{fg};padding:6px;border:1px solid {hover};}}
        QLineEdit,QPlainTextEdit,QTableWidget,QListWidget,QComboBox {{color:{fg};}}
        """
        app.setStyleSheet(out)
    refresh()
    app.theme_timer=QTimer(app)
    app.theme_timer.timeout.connect(refresh)
    app.theme_timer.start(1000)

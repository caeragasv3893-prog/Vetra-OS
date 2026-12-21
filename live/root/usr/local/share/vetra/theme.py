"""Shared Vetra colour and scale preferences."""
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPalette,QColor
from data import prefs

THEMES={"Pérola":("#f5f5f6","#ffffff","#191b20","#e8e9eb","#e1e6ed","#275bc9","#606570"),
        "Bruma":("#ebf3f5","#f9fefe","#172b38","#dae8ed","#c4e7ef","#147e92","#456677"),
        "Areia":("#faf6f0","#fffdfa","#342a21","#efe7dc","#f3dfc5","#ae5e24","#685649"),
        "Noite":("#191a1d","#222327","#f7f7f8","#323438","#35393f","#2762ca","#adb0b8"),
        "Ameixa":("#252232","#1c1926","#f7f2ff","#3a324b","#51416c","#8151c9","#bfb2d4"),
        "Contraste":("#000000","#0d0d0d","#ffffff","#292929","#155289","#1455b4","#efefef")}
ACCENTS=["#3562d3","#7249c6","#16745c","#af4248","#af5f22","#12788e"]

def colors(config=None):
    cfg=prefs() if config is None else config
    bg,base,fg,hover,tint,ac,muted=THEMES.get(cfg.get("theme"),THEMES["Noite"])
    return bg,base,fg,hover,tint,cfg["accent"] if cfg.get("accent") in ACCENTS else ac,muted

def apply(app,css):
    import motion
    motion.install(app)
    app._theme_key=None
    def refresh():
        cfg=prefs()
        app.still=cfg.get("still",False)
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
        out+=f"""
        QScrollBar:vertical {{background:transparent;width:10px;margin:2px;}}
        QScrollBar::handle:vertical {{background:{muted};min-height:26px;border-radius:3px;}}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
        QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{background:transparent;}}
        QCheckBox {{spacing:9px;}}
        QCheckBox::indicator {{width:17px;height:17px;border-radius:5px;border:1px solid {muted};background:{base};}}
        QCheckBox::indicator:checked {{background:{ac};border:3px solid {tint};width:13px;height:13px;}}
        """
        ink="#d5e0f0" if QColor(bg).lightness()<128 else ac
        out+=f"""
        QFrame#sheet {{border:0;background:transparent;}}
        QPushButton#digit {{background:{base};color:{fg};}}
        QPushButton#digit:hover {{background:{hover};}}
        QPushButton#digit:pressed {{background:{tint};}}
        QComboBox::drop-down {{border:0;width:28px;}}
        QWidget#caption QLabel {{font-weight:600;color:{fg};background:transparent;}}
        QLabel#title {{font-size:17pt;font-weight:600;}}
        QPushButton#primary {{background:{fg};color:{bg};padding:9px 15px;border-radius:12px;font-weight:600;}}
        QPushButton#primary:hover {{background:{ink};color:{bg};}}
        QPushButton#close:hover {{background:#c54a63;}}
        QPushButton[here="true"] {{color:{ink};background:{tint};}}
        QPushButton#place {{text-align:left;padding:10px 12px;border-radius:10px;}}
        QTabBar::tab:selected {{background:{base};color:{fg};border-radius:12px;}}
        QListWidget::item {{padding:8px;border-radius:9px;}}
        QListWidget::item:selected {{background:{tint};color:{fg};}}
        QLineEdit,QComboBox {{padding:9px 12px;border-radius:11px;border:1px solid {hover};}}
        QLineEdit:focus,QPlainTextEdit:focus {{border:1px solid {ink};}}
        QSlider::groove:horizontal {{background:{hover};height:6px;border-radius:3px;}}
        QSlider::sub-page:horizontal {{background:{ink};border-radius:3px;}}
        QSlider::handle:horizontal {{background:{fg};border:1px solid {hover};width:16px;margin:-6px 0;border-radius:9px;}}
        QToolButton#appTile {{background:transparent;border-radius:14px;font-size:9pt;}}
        QToolButton#appTile:hover {{background:{tint};}}
        QLineEdit#find {{background:{base};border:1px solid {hover};border-radius:13px;font-size:11pt;padding:11px 13px;}}
        QLineEdit#find:focus {{border-color:{tint};}}
        QLabel#section {{color:{muted};font-weight:500;font-size:10pt;}}
        """
        out+=f"""
        QListWidget#sidebar {{background:transparent;border:0;padding:0;outline:0;}}
        QListWidget#sidebar::item {{border-radius:10px;padding:12px 10px;}}
        QListWidget#sidebar::item:hover {{background:{hover};}}
        QListWidget#sidebar::item:selected {{background:{tint};color:{fg};font-weight:600;}}
        QPushButton:disabled {{color:{muted};}}
        QPushButton#view:checked {{background:{tint};color:{fg};}}
        QPushButton#view {{border-radius:9px;padding:7px 10px;}}
        QFrame#hairline {{background:{hover};border:0;}}
        QComboBox {{padding:10px 16px;background:{base};}}
        QComboBox QAbstractItemView {{background:{bg};color:{fg};padding:5px;outline:0;}}
        QComboBox QAbstractItemView::item {{padding:8px;}}
        QFrame#sheet QLineEdit#find {{background:{base};border-radius:14px;}}
        """
        out+=f"""
        QLineEdit#omni {{font-size:13pt;background:{base};border-radius:23px;border:1px solid {hover};padding:8px 18px;}}
        QLineEdit#omni:focus {{border:1px solid {tint};}}
        QPushButton#shelf {{font-size:10pt;font-weight:500;border-radius:16px;background:transparent;color:{muted};padding:0;}}
        QPushButton#shelf:hover {{color:{fg};background:{hover};}}
        QPushButton#shelf:checked {{color:{bg};background:{fg};}}
        """
        out+=f"""
        QFrame#browser {{background:{base};border-radius:16px;}}
        QListView#fileGrid,QTreeView#fileGrid {{background:{base};padding:8px 0;border:none;}}
        QFrame#browser QLineEdit,QLineEdit#path {{background:{bg};border:1px solid {hover};border-radius:12px;padding:8px;}}
        QLineEdit#path {{background:{base};}}
        QFrame#browser QLineEdit:focus,QLineEdit#path:focus {{border:1px solid {muted};}}
        QLabel#pageTitle {{font-size:17pt;font-weight:600;color:{fg};}}
        QLabel#hint {{color:{muted};font-size:9pt;}}
        QPushButton#newObject {{background:{tint};border-radius:11px;padding:8px;}}
        QPushButton#newObject:hover {{background:{hover};}}
        QProgressBar {{border:0;background:{hover};border-radius:2px;}}
        QProgressBar::chunk {{background:{ink};border-radius:2px;}}
        """
        out+=f"""
        QPushButton#quickSwitch {{text-align:left;padding:8px 10px;border-radius:12px;}}
        QPushButton#quickSwitch:checked {{background:{fg};color:{bg};}}
        QPushButton#quickSwitch:checked:hover {{background:{ink};}}
        """
        out+=f"""
        QFrame#fileInspector {{background:{bg};border:1px solid {hover};border-radius:13px;}}
        QFrame#fileInspector QLabel {{background:transparent;padding:0;}}
        QFrame#fileInspector QLabel#fileMark {{padding:8px 0 2px;}}
        QFrame#fileInspector QLabel#fileName {{font-size:12pt;font-weight:600;color:{fg};padding-bottom:4px;}}
        QFrame#fileInspector QLabel#fileLegend {{font-size:9pt;color:{muted};padding-top:6px;}}
        QFrame#fileInspector QLabel#fileValue {{font-size:10pt;color:{fg};}}
        QPushButton#fileSmall,QPushButton#noteTool {{padding:0;border-radius:8px;}}
        QPlainTextEdit#notePaper {{background:{base};color:{fg};font:12pt 'Noto Sans';
            border:1px solid {hover};border-radius:13px;padding:17px;}}
        QPlainTextEdit#notePaper:focus {{border-color:{muted};}}
        """
        app.setStyleSheet(out)
        from art import symbol_names,icon
        from PyQt6.QtWidgets import QAbstractButton
        for widget in app.allWidgets():
            if isinstance(widget,QAbstractButton):
                name=symbol_names.get(widget.icon().cacheKey())
                if name: widget.setIcon(icon(name))
    app.refresh_theme=refresh
    refresh()
    app.theme_timer=QTimer(app)
    app.theme_timer.timeout.connect(refresh)
    app.theme_timer.start(1000)

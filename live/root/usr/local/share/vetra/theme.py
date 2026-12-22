"""Shared Vetra colour and scale preferences."""
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPalette,QColor,QFont,QFontDatabase
from pathlib import Path
from functools import lru_cache
from data import prefs

THEMES={"Pérola":("#f1f1f4","#ffffff","#19191c","#e2e3e7","#daebff","#0366cb","#595961"),
        "Bruma":("#ebf3f5","#f9fefe","#172b38","#dae8ed","#c4e7ef","#147e92","#456677"),
        "Areia":("#faf6f0","#fffdfa","#342a21","#efe7dc","#f3dfc5","#ae5e24","#685649"),
        "Noite":("#111113","#1b1b1e","#f5f5f7","#29292d","#28394e","#096ccf","#b4b4bf"),
        "Ameixa":("#16121d","#201a2a","#f6f1ff","#322740","#443454","#7756b4","#bfb2d4"),
        "Contraste":("#000000","#0d0d0d","#ffffff","#292929","#155289","#1455b4","#efefef")}
ACCENTS=["#3562d3","#7249c6","#16745c","#af4248","#af5f22","#12788e"]

@lru_cache(maxsize=1)
def ui_family():
    families=set(QFontDatabase.families())
    for name in ("Inter Variable","Inter","Noto Sans"):
        if name in families: return name
    return "Sans Serif"

def colors(config=None):
    cfg=prefs() if config is None else config
    bg,base,fg,hover,tint,ac,muted=THEMES.get(cfg.get("theme"),THEMES["Pérola"])
    return bg,base,fg,hover,tint,cfg["accent"] if cfg.get("accent") in ACCENTS else ac,muted

def apply(app,css):
    import motion
    motion.install(app)
    app._theme_key=None
    def refresh():
        cfg=prefs()
        app.still=cfg.get("still",False)
        app.solidNativeControls=cfg.get("solid_surfaces",False) or cfg.get("theme")=="Contraste"
        key=(cfg.get("theme"),cfg.get("accent"),cfg.get("large"),app.solidNativeControls)
        if app._theme_key==key: return
        app._theme_key=key
        bg,base,fg,hover,tint,ac,muted=colors(cfg)
        palette=QPalette()
        for role,value in [("Window",bg),("Base",base),("Button",bg),("Text",fg),("WindowText",fg),
                           ("ButtonText",fg),("Highlight",ac),("HighlightedText","#ffffff"),
                           ("PlaceholderText",muted),("AlternateBase",hover),("ToolTipBase",bg),("ToolTipText",fg),
                           # QtPdf and item delegates read these directly, not QSS.
                           ("Dark",bg),("Mid",hover),("Midlight",tint),("Light",base),("Shadow",bg),
                           ("Link",("#b2ade4" if QColor(bg).lightness()<128 else ac))]:
            palette.setColor(getattr(QPalette.ColorRole,role),QColor(value))
        app.setPalette(palette)
        family=ui_family()
        app.setFont(QFont(family,11 if cfg.get("large") else 10))
        out=css.replace("Noto Sans",family)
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
        # Place art where it carries content. The native canvas itself stays ink
        # or pearl; one hairline separates layers without tinting every window.
        dark=QColor(bg).lightness()<128
        neutral=cfg.get("theme") in (None,"Noite","Pérola")
        focus=("#ada8dc" if dark else "#655c9f") if neutral else (
               fg if cfg.get("theme")=="Contraste" else ink)
        primary=fg
        primary_hover=("#d5d4dd" if dark else "#37373e") if neutral else ink
        hair=("#33343a" if dark else "#dbdce1") if neutral else hover
        scroll=("#64666e" if dark else "#91929a") if neutral else muted
        title_pt=21 if cfg.get("large") else 19
        arrow=(Path(__file__).with_name("ui-chevron-dark.svg" if dark else "ui-chevron-light.svg")).as_posix()
        out+=f"""
        QMainWindow {{background:{bg};}}
        QWidget#caption QLabel {{font-weight:500;}}
        QPushButton#primary {{background:{primary};color:{bg};border:1px solid transparent;border-radius:12px;padding:9px 16px;font-weight:600;}}
        QPushButton#primary:hover {{background:{primary_hover};}}
        QPushButton#primary:disabled {{background:{hover};color:{muted};}}
        QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus {{border:1px solid {focus};}}
        QComboBox::down-arrow {{image:url({arrow});width:14px;height:14px;}}
        QComboBox::drop-down {{border:0;width:28px;}}
        QScrollBar:vertical {{background:transparent;width:8px;margin:2px;}}
        QScrollBar::handle:vertical {{background:{scroll};min-height:28px;border-radius:3px;}}
        QScrollBar::handle:vertical:hover {{background:{muted};}}
        QScrollBar:horizontal {{background:transparent;height:8px;margin:2px;}}
        QScrollBar::handle:horizontal {{background:{scroll};min-width:28px;border-radius:3px;}}
        QScrollBar::handle:horizontal:hover {{background:{muted};}}
        QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {{width:0;}}
        QScrollBar::add-page:horizontal,QScrollBar::sub-page:horizontal {{background:transparent;}}
        QTabWidget::pane {{border:0;}}
        QTabBar::tab {{background:transparent;color:{muted};border:0;border-radius:9px;padding:8px 13px;margin:2px;}}
        QTabBar::tab:selected {{color:{fg};background:{base};}}
        QTabBar::tab:hover:!selected {{color:{fg};background:{hover};}}
        QLabel#pageTitle,QLabel#title {{font-size:{title_pt}pt;font-weight:500;}}
        QFrame#browser {{background:{base};border-radius:15px;border:0;}}
        QFrame#hairline {{background:{hair};border:0;}}
        QLineEdit#find:focus,QLineEdit#omni:focus,QLineEdit#path:focus,
        QFrame#browser QLineEdit:focus,QPlainTextEdit#notePaper:focus {{border:1px solid {focus};}}
        QTabBar::tab:focus {{border-bottom:1px solid {focus};}}
        QPushButton:focus {{outline:1px solid {focus};outline-offset:-1px;}}
        """
        # Explicit historical font declarations in appended per-app rules must
        # resolve to the same family as the rest of the system.
        out=out.replace("Noto Sans",family)
        out+=f"""
        QPushButton,QToolButton#appTile {{border-radius:14px;}}
        QLineEdit,QComboBox {{border-radius:16px;}}
        QPlainTextEdit,QTextEdit,QTableView,QTreeView,QListView {{border-radius:16px;}}
        QFrame#browser,QFrame#deskPane,QFrame#fileInspector {{border-radius:22px;}}
        QMenu {{border-radius:14px;padding:8px;}}
        QMenu::item,QListWidget::item,QListWidget#sidebar::item {{border-radius:12px;}}
        QPushButton#primary {{background:{ac};color:#ffffff;border-radius:18px;}}
        QPushButton#primary:hover {{background:{ac};color:#ffffff;}}
        QSlider::groove:horizontal {{height:10px;border-radius:5px;}}
        QSlider::sub-page:horizontal {{background:{fg};border-radius:5px;}}
        QSlider::handle:horizontal {{width:14px;margin:-2px 0;border-radius:7px;}}
        """
        if cfg.get("theme")!="Contraste":
            out+=f"""
            QListWidget#sidebar {{background:{base};border-radius:18px;padding:5px}}
            QListWidget#sidebar::item:selected {{background:{tint};border-radius:11px}}
            QMenu {{background:{base};border:1px solid {hover};padding:6px;}}
            QMenu::item {{padding:7px 22px 7px 13px;border-radius:9px;}}
            QMenu::item:selected {{background:{ac};color:white;}}
            QToolTip {{border:1px solid {hover};padding:6px 10px;}}
            QTabBar::tab {{font-weight:500;border-radius:12px;padding:7px 13px;}}
            QTabBar::tab:selected {{color:{fg};background:{base};}}
            QPushButton#primary {{background:{ac};color:white;font-weight:600;border-radius:16px;}}
            QPushButton#primary:hover {{background:{QColor(ac).lighter(112).name()};}}
            QPushButton#primary:pressed {{background:{QColor(ac).darker(115).name()};}}
            QPushButton#primary:disabled {{background:{hover};color:{muted};}}
            QHeaderView::section {{background:{base};color:{muted};border:none;padding:5px;}}
            """
        if app.applicationName().startswith("vetra-") and "QFrame#outer" in css:
            from native_chrome import application_styles
            out+=application_styles(bg,base,fg,hover,tint,ac,muted,cfg.get("theme")=="Contraste")
        # Scoped descendant styles retain explicit boundaries in accessibility
        # mode even when applications provide their own native document styles.
        for top in app.topLevelWidgets():
            if top.objectName()=="vetraNativeWindow":top.setProperty("vetraContrast",cfg.get("theme")=="Contraste")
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

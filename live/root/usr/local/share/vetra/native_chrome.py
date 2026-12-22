"""Vetra native window metrics; logical units scale with the platform DPR.

The control vocabulary follows Golden Gate: unified toolbars, edge-to-edge
sidebars and compact consistent window corners. No Apple binary assets.
"""
from PyQt6.QtGui import QColor,QPalette

FRAME_RADIUS=26
TITLE_HEIGHT=48
SIDE_WIDTH=142
COLLAPSED_WIDTH=44

def mix(a,b,t):
    a,b=QColor(a),QColor(b)
    return QColor.fromRgbF(a.redF()*(1-t)+b.redF()*t,a.greenF()*(1-t)+b.greenF()*t,a.blueF()*(1-t)+b.blueF()*t)

def sidebar_fill(p):
    base=p.color(QPalette.ColorRole.Base)
    window=p.color(QPalette.ColorRole.Window)
    ink=p.color(QPalette.ColorRole.WindowText)
    return mix(base,ink,.024 if base.lightness()<128 else .016)

def rail_ink(p,active):
    if not active:return p.color(QPalette.ColorRole.PlaceholderText).name()
    color=p.color(QPalette.ColorRole.Highlight)
    return mix(color,"#ffffff",.32).name() if p.color(QPalette.ColorRole.Window).lightness()<128 else color.name()

def application_styles(bg,base,fg,hover,tint,ac,muted,contrast=False):
    # Scoped to first-party application processes. Shell, installer and greeter
    # keep their own surface layout/contrast rules.
    hair=fg if contrast else mix(base,fg,.19).name()
    field=mix(base,fg,.057).name()
    rail_secondary=fg if contrast else mix(fg,base,.035).name()
    field_edge=fg if contrast else "transparent"
    # Keep the selected row legible even when a white window moves under Noite.
    # A denser neutral *local* fill retains live transmission, without an outline.
    rail_select=("rgba(76,76,80,196)" if QColor(bg).lightness()<128 else "rgba(0,0,0,16)") if not contrast else tint
    primary="#ffffff" if QColor(ac).lightness()<156 else "#141416"
    return f"""
    QFrame#toolCapsule,QFrame#fileSwitch {{background:transparent;border:0;}}
    QFrame#toolCapsule QPushButton {{padding:0;border:0;border-radius:12px;background:transparent;}}
    QFrame#toolCapsule QPushButton:hover {{background:{hover};}}
    QFrame#toolCapsule QPushButton:focus {{border:1px solid {ac};}}
    QWidget#windowTools QPushButton#newObject {{background:transparent;}}
    QFrame#browser {{ background:{base}; border:0; border-radius:0; }}
    QFrame#fileInspector {{ background:{base};border:0;border-left:1px solid {hair};border-radius:0; }}
    QFrame#filesRail,QFrame#settingsRail {{ background:transparent;border:0;border-radius:0; }}
    QFrame#filesRail QLabel#section {{color:{rail_secondary};font-weight:600;font-size:8pt;padding:2px 6px;}}
    QFrame#filesRail QPushButton {{background:transparent;color:{fg};border:1px solid transparent;border-radius:7px;}}
    QFrame#filesRail QPushButton:hover {{background:{hover};}}
    QFrame#filesRail QPushButton[here="true"] {{background:{rail_select};color:{fg};font-weight:600;}}
    QFrame#filesRail QPushButton:focus {{border:1px solid {ac};}}
    QLineEdit#fileSearch,QLineEdit#settingsFilter {{background:{field};border:1px solid {field_edge};border-radius:8px;padding:3px 6px;}}
    QLineEdit#fileSearch:focus,QLineEdit#settingsFilter:focus {{border:1px solid {ac};}}
    QWidget#windowTools QPushButton,QWidget#caption QPushButton {{padding:2px 6px;border:1px solid transparent;border-radius:7px;}}
    QWidget#windowTools QPushButton:hover,QWidget#caption QPushButton:hover {{background:{hover};}}
    QWidget#windowTools QPushButton:focus,QWidget#caption QPushButton:focus {{border:1px solid {ac};}}
    QWidget#windowTools QPushButton:checked {{background:{tint};}}
    QPushButton#primary {{background:{ac};color:{primary};border-radius:8px;padding:6px 12px;}}
    QComboBox,QLineEdit,QFrame#browser QLineEdit,QPlainTextEdit#notePaper {{border:1px solid {field_edge};}}
    QComboBox:focus,QLineEdit:focus,QFrame#browser QLineEdit:focus,QPlainTextEdit#notePaper:focus {{border:1px solid {ac};}}
    QComboBox {{background:{field};border-radius:7px;}}
    QLineEdit {{background:{field};}}
    QFrame#settingsRail QLabel#hint {{color:{rail_secondary};}}
    QLineEdit {{border-radius:7px;}}
    QMenu {{background:{base};border:1px solid {hair};border-radius:10px;padding:5px;}}
    QMenu::item {{border-radius:5px;padding:5px 24px 5px 10px;}}
    QScrollBar:vertical {{width:8px;}}
    QSlider::groove:horizontal {{height:4px;border-radius:2px;}}
    QSlider::sub-page:horizontal {{background:{ac};border-radius:2px;}}
    QSlider::handle:horizontal {{width:14px;margin:-5px 0;border-radius:7px;}}
    """

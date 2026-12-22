"""Native live glass: transparent neutral planes over the compositor's real scene.
Only desktop-owned artwork (widgets and overview) uses the cached wallpaper.
No screen reads, backdrop copies, per-frame filtering or simulated edge lens.
"""
from collections import OrderedDict

from PIL import Image, ImageFilter
from PyQt6.QtCore import QPoint, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPixmap


# Only the current and outgoing wallpaper can appear in the same frame.
_cache = OrderedDict()
_MAX_EDGE = 720
_SIGMA = 21.0  # radius in desktop logical pixels, independent of resolution
def _sample(source, viewport):
    """Return bounded, opaque RGB texture representing precisely the viewport."""
    w, h = viewport.width(), viewport.height()
    if source.isNull() or w < 1 or h < 1:
        return None
    key = (source.cacheKey(), w, h)
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]

    scale = min(0.25, _MAX_EDGE / max(w, h))
    sw, sh = max(1, round(w * scale)), max(1, round(h * scale))
    # Render the *visible* slice directly into a small image. Copying / scaling
    # a full ultrawide source first can need far more memory than the screen.
    sample = QImage(sw, sh, QImage.Format.Format_RGB888)
    sample.fill(Qt.GlobalColor.black)
    painter = QPainter(sample)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    crop = QRectF(-((w - source.width()) // 2), -((h - source.height()) // 2), w, h)
    painter.drawPixmap(QRectF(0, 0, sw, sh), source, crop)
    painter.end()

    raw = sample.constBits().asstring(sample.sizeInBytes())
    pixels = Image.frombytes("RGB", (sw, sh), raw, "raw", "RGB", sample.bytesPerLine(), 1)
    # Pillow's C implementation has bounded cost and extends boundary pixels.
    # No dark or transparent fringe at any screen edge.
    blurred = pixels.filter(ImageFilter.GaussianBlur(radius=_SIGMA * scale))
    data = blurred.tobytes()
    image = QImage(data, sw, sh, sw * 3, QImage.Format.Format_RGB888)
    texture = QPixmap.fromImage(image.copy())
    _cache[key] = texture
    if len(_cache) > 2:
        _cache.popitem(last=False)
    return texture


def _draw_layer(p, box, origin, desktop, image):
    if image is None:
        return
    tx = _sample(image, desktop.size())
    if tx is None:
        return
    # Supply a wallpaper-coordinate source rectangle for just the visible
    # surface. Moving a sheet by one pixel moves its sample by one pixel,
    # including on a monitor whose screen origin is not (0,0).
    sx, sy = tx.width() / desktop.width(), tx.height() / desktop.height()
    src = QRectF((origin.x()+box.x())*sx, (origin.y()+box.y())*sy,
                 box.width()*sx, box.height()*sy)
    p.drawPixmap(box, tx, src)


def live_surface(surface,desktop):
    """External popups have their own compositor registration; never assume one."""
    cfg=desktop.cfg
    if cfg.get("solid_surfaces") or cfg.get("still") or cfg.get("theme")=="Contraste":return False
    if hasattr(surface,"property"):
        own=surface.property("vetraOwnGlass")
        if own is not None:return bool(own)
    return bool(getattr(desktop,"live_glass_active",False))


def dark_film(config):
    return config.get("theme") in {"Noite","Ameixa","Contraste"}


def control_ink(config):
    return "#fafafa" if dark_film(config) else "#101010"


def live_coat(role,config,base):
    """One neutral sheet per surface. Transmission follows function, not wallpaper.
    A Dock icon has its own substrate. Control text needs more protection than a
    symbol. White/black converses are chosen without ever reading other windows.
    The notification timeline ("controls") has its own light foreground policy.
    """
    dark=dark_film(config)
    if role=="top":return QColor(0,0,0,0)
    if role=="dock":
        # No stock wallpaper-specific grey palette. Neutral dye gives the Dock
        # form on flat backgrounds, and 86–89% of the underlying scene remains.
        return QColor(6,6,6,36) if dark else QColor(255,255,255,28)
    if role=="controls":return QColor(4,4,4,165)
    if role=="controlGlyph":
        return QColor(3,3,3,117) if dark else QColor(250,250,250,104)
    if role=="controlLabel":
        return QColor(3,3,3,146) if dark else QColor(250,250,250,132)
    # QMenu, Spotlight and date sheets use the system palette for labels. These
    # are not disabled-background demos: remain legible on a white/black app.
    return QColor(3,3,3,157) if dark else QColor(253,253,253,153)


def paint_material(p,surface,desktop,base_color,role,radius=0,bounds=None,*,clear=True):
    """Paint one shape. Live backdrops are rendered by the native compositor.
    For disjoint islands, clear the widget once before painting with clear=False.
    """
    box=QRectF(surface.rect() if bounds is None else bounds)
    if box.isEmpty():return
    p.save()
    try:
        cfg=desktop.cfg;bg=QColor(base_color)
        solid=cfg.get("solid_surfaces") or cfg.get("theme")=="Contraste"
        if role=="overview" and not solid:
            # This full-screen overview is a wallpaper illustration, not glass.
            p.fillRect(box,bg)
            origin=desktop.mapFromGlobal(surface.mapToGlobal(QPoint()))
            _draw_layer(p,box,origin,desktop,desktop.image)
            prev=getattr(desktop,"previous",None);mix=max(0.,min(1.,getattr(desktop,"mix",1.)))
            if prev is not None and mix<1:
                p.setOpacity(1-mix);_draw_layer(p,box,origin,desktop,prev);p.setOpacity(1.)
            tint=QColor(bg);tint.setAlpha(159 if bg.lightness()<128 else 207);p.fillRect(box,tint)
            return
        live=not solid and role!="overview" and live_surface(surface,desktop)
        if live:
            bg=live_coat(role,cfg,bg)
            if clear:
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
                p.fillRect(box,Qt.GlobalColor.transparent)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        elif clear:
            # XShape, not alpha, bounds an opaque fallback. It must not depend
            # on artwork, window contents, an unavailable owner or ambient tint.
            p.fillRect(box,bg)
        if radius<=0:
            if live or not clear:p.fillRect(box,bg)
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg);p.drawRoundedRect(box,radius,radius)
        if cfg.get("theme")=="Contraste":
            edge=QColor(Qt.GlobalColor.white)
        elif role=="dock":
            # Exactly one subpixel-accurate physical edge. Menus and controls
            # are delimited by their silhouettes, not a row of nested strokes.
            edge=QColor(255,255,255,39) if dark_film(cfg) else QColor(0,0,0,20)
        else:return
        pen=QPen(edge);pen.setCosmetic(True);pen.setWidthF(1);p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush)
        half=.5/max(1.,p.device().devicePixelRatioF())
        p.drawRoundedRect(box.adjusted(half,half,-half,-half),max(0.,radius-half),max(0.,radius-half))
    finally:p.restore()


def island_surface(p,surface,desktop,box,radius):
    # Legacy popup callers have already painted their substrate; don't add
    # another ring in normal use. Keyboard focus is painted by the control.
    if desktop.cfg.get("theme")=="Contraste":
        p.setPen(QPen(Qt.GlobalColor.white,0));p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(box,radius,radius)


# Compatibility for apps on a mixed-version session. No file IO, idle poll or
# bitmap can stand in for live compositing; callers using the old API stay solid.
class WindowGlass:
    texture=None
    def __init__(self,window):pass
    def refresh(self):pass
    def draw(self,*_):pass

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


def paint_material(p,surface,desktop,base_color,role,radius=0,bounds=None):
    """Fill once. Only the compositor blurs/recomposes moving windows."""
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
            # Max-white still leaves a dark readable substrate behind white
            # labels. The shelf can be clearer; its symbols carry their own ink.
            alpha={"dock":91,"controls":180,"sheet":184,"centre":184,"top":0}.get(role,185)
            neutral=22 if role=="controls" else bg.lightness()
            bg=QColor(neutral,neutral,neutral,alpha)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            p.fillRect(box,Qt.GlobalColor.transparent)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        else:
            p.fillRect(box,bg)
        if radius>0:
            p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg);p.drawRoundedRect(box,radius,radius)
            dark=bg.lightness()<128
            edge=QColor(255,255,255,37) if dark else QColor(0,0,0,28)
            if cfg.get("theme")=="Contraste":edge=QColor(Qt.GlobalColor.white)
            pen=QPen(edge);pen.setCosmetic(True);pen.setWidthF(1)
            p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush)
            half=.5/max(1.,p.device().devicePixelRatioF())
            p.drawRoundedRect(box.adjusted(half,half,-half,-half),radius,radius)
        elif live:p.fillRect(box,bg)
    finally:p.restore()


def island_surface(p,surface,desktop,box,radius):
    """A single neutral hairline; no glow, gradients or invented corner lighting."""
    p.setPen(QPen(QColor(255,255,255,33),0));p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(box,radius,radius)


# Compatibility for apps on a mixed-version session. No file IO, idle poll or
# bitmap can stand in for live compositing; callers using the old API stay solid.
class WindowGlass:
    texture=None
    def __init__(self,window):pass
    def refresh(self):pass
    def draw(self,*_):pass

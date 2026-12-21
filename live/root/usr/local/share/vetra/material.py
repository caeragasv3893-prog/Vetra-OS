"""Vetra's wallpaper glass; never samples the screen or another application.

The stock session has no compositor. Diffuse the *decoded wallpaper*, not any
UI, once per image/viewport. All chrome samples that same surface in desktop
coordinates. This is intentionally not a live blur of windows behind a panel.
"""
from collections import OrderedDict

from PIL import Image, ImageFilter
from PyQt6.QtCore import QPoint, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPixmap


# Only the current and outgoing wallpaper can appear in the same frame.
_cache = OrderedDict()
_MAX_EDGE = 720
_SIGMA = 21.0  # radius in desktop logical pixels, independent of resolution
# Alpha on top of the diffused wallpaper, not opacity of the whole widget.
# A mostly-white wallpaper under dark chrome must still allow light labels.
_TINT = {"dock": (178, 210), "top": (188, 219),
         "sheet": (151, 196), "overview": (159, 207)}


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


def paint_material(p, surface, desktop, base_color, role, radius=0):
    """Paint a material below native content. Contraste/solid draw no image."""
    p.save()
    try:
        box = QRectF(surface.rect())
        if box.isEmpty():
            return
        cfg = desktop.cfg
        bg = QColor(base_color)
        dark = bg.lightness() < 128
        solid = cfg.get("solid_surfaces",False) or cfg.get("theme")=="Contraste"
        # ARGB is only used once OUR opt-in compositor is running. It supplies
        # the backdrop; foreground glyphs stay native, untinted and sharp.
        live = role != "overview" and getattr(desktop,"live_glass_active",False) and not solid
        if live:
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            p.fillRect(box, Qt.GlobalColor.transparent)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            color=QColor(bg)
            color.setAlpha(_TINT[role][0 if dark else 1])
            p.setBrush(color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(box,radius,radius)
        else:
            # Even an ARGB window must paint fully opaque without a compositor.
            p.fillRect(box, bg)
        if not solid and not live:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            origin = desktop.mapFromGlobal(surface.mapToGlobal(QPoint(0, 0)))
            _draw_layer(p, box, origin, desktop, desktop.image)
            prev = getattr(desktop, "previous", None)
            mix = max(0., min(1., getattr(desktop, "mix", 1.)))
            if prev is not None and mix < 1.:
                p.setOpacity(1. - mix)
                _draw_layer(p, box, origin, desktop, prev)
                p.setOpacity(1.)
            tint = QColor(bg)
            tint.setAlpha(_TINT[role][0 if dark else 1])
            p.fillRect(box, tint)
        if radius > 0 and box.width() > 2 and box.height() > 2:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            edge = QColor(255,255,255,61) if dark else QColor(24,29,37,44)
            if cfg.get("theme") == "Contraste":
                edge = QColor(Qt.GlobalColor.white)
            # One physical pixel at 100%, 125%, 150% and 200% scale.
            dpr = max(1., float(p.device().devicePixelRatioF()))
            half = 0.5/dpr
            pen = QPen(edge)
            pen.setCosmetic(True)
            pen.setWidthF(1.)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(box.adjusted(half,half,-half,-half), radius, radius)
    finally:
        p.restore()


def glass_path():
    import os
    from pathlib import Path
    root=os.environ.get("XDG_RUNTIME_DIR")
    if not root:return None
    return Path(root)/"vetra-frost.png"


def publish_glass(desktop):
    """Share only the low-resolution blurred wallpaper, never screen pixels."""
    from PyQt6.QtCore import QSaveFile, QIODevice, QFileDevice
    target=glass_path()
    if not target:return
    if desktop.cfg.get("solid_surfaces") or desktop.cfg.get("theme")=="Contraste":
        try:target.unlink(missing_ok=True)
        except OSError:pass
        return
    tx=_sample(desktop.image,desktop.size())
    if not tx:return
    out=QSaveFile(str(target))
    if not out.open(QIODevice.OpenModeFlag.WriteOnly):return
    out.setPermissions(QFileDevice.Permission.ReadOwner|QFileDevice.Permission.WriteOwner)
    if tx.save(out,"PNG",85):out.commit()
    else:out.cancelWriting()


class WindowGlass:
    """One cached, aligned wallpaper layer behind the native window's content."""
    def __init__(self,window):
        from PyQt6.QtCore import QTimer
        self.window=window
        self.path=glass_path()
        self.stamp=None
        self.texture=None
        self.timer=QTimer(window,interval=900)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def refresh(self):
        if not self.path:return
        try:
            st=self.path.stat()
            stamp=(st.st_ino,st.st_mtime_ns)
        except OSError:stamp=None
        if self.stamp==stamp:return
        self.stamp=stamp
        self.texture=QPixmap(str(self.path)) if stamp else None
        self.window.update()

    def draw(self,p,bg):
        pic=self.texture
        if pic is None or pic.isNull():return
        window=self.window
        g=window.screen().geometry()
        xy=window.mapToGlobal(QPoint())-g.topLeft()
        sx,sy=pic.width()/max(1,g.width()),pic.height()/max(1,g.height())
        box=QRectF(window.rect())
        p.save()
        p.setOpacity(.27 if bg.lightness()<128 else .18)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(box,pic,QRectF(xy.x()*sx,xy.y()*sy,box.width()*sx,box.height()*sy))
        p.restore()

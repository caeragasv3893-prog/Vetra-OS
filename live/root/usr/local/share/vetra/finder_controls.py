"""Small native tools and bounded raster thumbnails for the file browser."""
import os,stat
from pathlib import Path
from collections import OrderedDict
from PyQt6.QtCore import (Qt,QSize,QRectF,QBuffer,QIODevice,QObject,pyqtSignal,QRunnable,QThreadPool)
from PyQt6.QtGui import QIconEngine,QIcon,QPixmap,QPainter,QPen,QColor,QLinearGradient,QPalette,QImageReader,QImage
from PyQt6.QtWidgets import QApplication,QFrame,QHBoxLayout,QListView,QLabel
from art import icon

class MarkEngine(QIconEngine):
    def __init__(self,key):super().__init__();self.key=key
    def clone(self):return MarkEngine(self.key)
    def pixmap(self,size,mode,state):
        pic=QPixmap(size);pic.fill(Qt.GlobalColor.transparent)
        p=QPainter(pic);self.paint(p,pic.rect(),mode,state);p.end();return pic
    def paint(self,p,rect,mode,state):
        p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing);p.translate(rect.x(),rect.y());p.scale(rect.width()/20,rect.height()/20)
        pal=QApplication.palette();c=pal.color(QPalette.ColorRole.WindowText);c.setAlpha(95 if mode==QIcon.Mode.Disabled else 228)
        pen=QPen(c,1.4);pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin);pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush)
        if self.key in ("nav-back","nav-forward"):
            from PyQt6.QtCore import QPointF
            if self.key=="nav-back":points=(QPointF(12,4),QPointF(6.5,10),QPointF(12,16))
            else:points=(QPointF(8,4),QPointF(13.5,10),QPointF(8,16))
            p.drawPolyline(points)
        elif self.key=="columns":
            p.drawRoundedRect(QRectF(1.7,3.8,16.6,12.4),1.6,1.6)
            for x in (7,13):p.drawLine(x,4,x,16)
        elif self.key=="gallery":
            p.translate(0,1.25)
            p.drawRoundedRect(QRectF(1.8,3.3,16.4,10.2),1.5,1.5)
            for x in (2,7,12,17):p.drawLine(x,16,x+1,16)
        elif self.key=="tag":
            from PyQt6.QtGui import QPainterPath
            q=QPainterPath();q.moveTo(2.2,10.2);q.lineTo(10.2,2.4);q.lineTo(17.6,2.4);q.lineTo(17.6,9.8);q.lineTo(9.8,17.6);q.closeSubpath();p.drawPath(q);p.drawEllipse(QRectF(13.4,5.1,1.7,1.7))
        p.restore()
def mark(key):return QIcon(MarkEngine(key)) if key in ("columns","gallery","tag","nav-back","nav-forward") else icon(key)
from surface_optics import draw_lens
from motion import tween
from PyQt6.QtWidgets import QPushButton,QStyleOptionButton,QStyle
class Capsule(QFrame):
    def __init__(self,parent=None):
        super().__init__(parent);self.heat=0.
    def warm(self,end):
        start=self.heat
        def step(t):self.heat=start+(end-start)*t;self.update()
        tween(self,"_shine",95,step)
    def enterEvent(self,e):self.warm(1.);super().enterEvent(e)
    def leaveEvent(self,e):self.warm(0.);super().leaveEvent(e)
    def paintEvent(self,event):
        p=QPainter(self);draw_lens(p,self,QRectF(self.rect()),self.heat)
        # One physical hairline between the view modes; never between the two
        # stem halves of an icon. Layout geometry also covers compact windows.
        if self.objectName()=="fileSwitch" and self.layout():
            from surface_optics import light
            ink=QApplication.palette().color(QPalette.ColorRole.WindowText);pen=QPen(light(ink,22),1/max(1.,p.device().devicePixelRatioF()))
            p.setPen(pen)
            for i in range(1,self.layout().count()):
                w=self.layout().itemAt(i).widget()
                if w and w.isVisible():p.drawLine(w.x(),10,w.x(),self.height()-11)

class GlassButton(QPushButton):
    """Retains native keyboard, action, focus, accessible name and icon painting."""
    def __init__(self,*args):
        super().__init__(*args);self.heat=0.
    def warm(self,end):
        start=self.heat
        def step(t):self.heat=start+(end-start)*t;self.update()
        tween(self,"_shine",90,step)
    def enterEvent(self,e):self.warm(1.);super().enterEvent(e)
    def leaveEvent(self,e):self.warm(0.);super().leaveEvent(e)
    def paintEvent(self,e):
        grouped=isinstance(self.parentWidget(),Capsule)
        if not grouped and not self.property("glassAction"):return super().paintEvent(e)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect=QRectF(self.rect());checked=self.isChecked()
        if not self.isEnabled():p.setOpacity(.47)
        if not grouped or checked or self.heat or self.isDown():
            if grouped:p.setOpacity((.98 if checked or self.isDown() else self.heat*.65)*p.opacity())
            draw_lens(p,self,rect,self.heat,self.isDown() or checked,self.objectName()=="primary")
            p.setOpacity(1 if self.isEnabled() else .47)
            if checked:
                from surface_optics import curve,light
                p.fillPath(curve(rect.adjusted(2,2,-2,-2),rect.height()/2-2),light(QApplication.palette().color(QPalette.ColorRole.WindowText),12))
        opt=QStyleOptionButton();self.initStyleOption(opt)
        if self.objectName()=="primary":
            opt.palette.setColor(QPalette.ColorRole.ButtonText,QApplication.palette().color(QPalette.ColorRole.Base))
        if not self.text().strip() and not self.icon().isNull():
            # Files has an intentional left-align rule for labels, never for these symbols.
            from PyQt6.QtCore import QRect
            ir=QRect(0,0,self.iconSize().width(),self.iconSize().height());ir.moveCenter(self.rect().center())
            self.icon().paint(p,ir,Qt.AlignmentFlag.AlignCenter,QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled)
        else:self.style().drawControl(QStyle.ControlElement.CE_PushButtonLabel,opt,p,self)
        if self.hasFocus() and self.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange):
            c=self.palette().color(QPalette.ColorRole.WindowText);p.setPen(QPen(c,1.5));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRoundedRect(rect.adjusted(1,1,-1,-1),rect.height()/2-1,rect.height()/2-1)
def capsule(parent,widgets):
    box=Capsule(parent);box.setObjectName("toolCapsule")
    layout=QHBoxLayout(box);layout.setContentsMargins(2,1,2,1);layout.setSpacing(0)
    for w in widgets:layout.addWidget(w)
    box.setFixedSize(sum(w.width() for w in widgets)+4,max(w.height() for w in widgets)+2)
    return box

RASTER=(".jpg",".jpeg",".png",".webp")
def bounded_image(path,size):
    # lstat + NOFOLLOW + fstat protect against symlinks, pipes, devices and
    # replacements; JPEG/PNG/WebP only. Never open documents in a decoder.
    try:
        info=path.lstat()
        if path.suffix.casefold() not in RASTER or not stat.S_ISREG(info.st_mode) or info.st_size>8*2**20:return QImage()
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as f:
            s=os.fstat(f.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_size>8*2**20:return QImage()
            raw=f.read(8*2**20+1)
        if len(raw)>8*2**20:return QImage()
        buf=QBuffer();buf.setData(raw);buf.open(QIODevice.OpenModeFlag.ReadOnly);reader=QImageReader(buf)
        if bytes(reader.format()).lower() not in (b"png",b"jpeg",b"webp"):return QImage()
        dims=reader.size()
        if not dims.isValid() or dims.width()*dims.height()>16_000_000 or max(dims.width(),dims.height())>13000:return QImage()
        reader.setAutoTransform(True);dims.scale(QSize(size,size),Qt.AspectRatioMode.KeepAspectRatio);reader.setScaledSize(dims)
        return reader.read()
    except (OSError,ValueError):return QImage()

class Load(QRunnable):
    def __init__(self,owner,key):super().__init__();self.owner=owner;self.key=key
    def run(self):self.owner.finished.emit(self.key,bounded_image(Path(self.key[0]),self.key[2]))

class Thumbnails(QObject):
    finished=pyqtSignal(object,QImage);changed=pyqtSignal()
    def __init__(self):
        super().__init__();self.pool=QThreadPool(self);self.pool.setMaxThreadCount(2)
        self.memo=OrderedDict();self.waiting=set();self.finished.connect(self.ready)
    def ready(self,key,image):
        self.waiting.discard(key);self.memo[key]=QPixmap.fromImage(image) if not image.isNull() else None
        while len(self.memo)>100:self.memo.popitem(last=False)
        large=[k for k in self.memo if k[2]>200]
        for k in large[:-8]:self.memo.pop(k,None)
        self.changed.emit()
    def get(self,info,size=144):
        if not info or info.isSymLink() or not info.isFile() or "."+info.suffix().lower() not in RASTER:return None
        key=(info.absoluteFilePath(),info.lastModified().toMSecsSinceEpoch(),size)
        if key in self.memo:self.memo.move_to_end(key);return self.memo[key]
        if key not in self.waiting and len(self.waiting)<12:
            self.waiting.add(key);self.pool.start(Load(self,key))
        return None

def thumbnails():
    app=QApplication.instance()
    if not hasattr(app,"_file_thumbnails"):
        app._file_thumbnails=Thumbnails();app.aboutToQuit.connect(lambda:app._file_thumbnails.pool.waitForDone(3000))
    return app._file_thumbnails

class Gallery(QListView):
    def __init__(self,thumbs):
        super().__init__();self.thumbs=thumbs;self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static);self.setWrapping(False);self.setFlow(QListView.Flow.LeftToRight)
        self.setGridSize(QSize(88,86));self.setIconSize(QSize(52,52))
        self.stage=QLabel(self);self.stage.setAlignment(Qt.AlignmentFlag.AlignCenter);self.stage.setAccessibleName("Pré-visualização da seleção")
        self.stage.setStyleSheet("padding:0;background:transparent;")
        self.thumbs.changed.connect(self.updateImage)
    def resizeEvent(self,e):
        h=max(0,self.height()-100);self.setViewportMargins(0,h,0,0);self.stage.setGeometry(0,0,self.width(),h)
        super().resizeEvent(e);self.updateImage()
    def currentChanged(self,current,old):
        super().currentChanged(current,old);self.updateImage()
    def updateImage(self):
        if not self.isVisible() or not hasattr(self,"stage"):return
        idx=self.currentIndex()
        if not idx.isValid():self.stage.clear();return
        from file_workspace import source_info
        limit=max(30,min(self.stage.width()-28,self.stage.height()-14,460));dpr=self.devicePixelRatioF()
        pic=self.thumbs.get(source_info(idx),600)
        if pic is not None:
            pix=pic.scaled(int(limit*dpr),int(limit*dpr),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation);pix.setDevicePixelRatio(dpr)
        else:
            ico=idx.data(Qt.ItemDataRole.DecorationRole);size=min(limit,96)
            if not ico:self.stage.clear();return
            pix=ico.pixmap(QSize(size,size),dpr)
        self.stage.setPixmap(pix)


def tag_selection(title,selected,on):
    # The names list is read-modify-written under the same advisory lock as
    # every desktop setting so two Files windows do not lose each other's tags.
    import fcntl,data
    fd=os.open(data.CONFIG.with_suffix(".lock"),os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"w") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX);cfg=data.prefs();key="filetags:"+title
        old=cfg.get(key,[]);picked=set(selected)
        kept=[v for v in old if isinstance(v,str) and v not in picked] if isinstance(old,list) else []
        cfg[key]=(kept+list(dict.fromkeys(selected)) if on else kept)[-1000:]
        data.write_json(data.CONFIG,cfg)

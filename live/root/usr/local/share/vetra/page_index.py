"""Lazy native PDF thumbnail rail; independent renderer, bounded memory and queue."""
from collections import OrderedDict
from PyQt6.QtCore import Qt, QObject, QRunnable, QThreadPool, pyqtSignal, QAbstractListModel, QModelIndex, QSize, QTimer, QRectF
from PyQt6.QtGui import QImage, QPainter, QColor, QPen, QPalette
from PyQt6.QtWidgets import QListView, QStyledItemDelegate, QStyle, QAbstractItemView
from PyQt6.QtPdf import QPdfDocument


class Delivery(QObject):
    done=pyqtSignal(int,object)


class RenderBatch(QRunnable):
    def __init__(self,path,seq,pages,scale,sink):
        super().__init__();self.path=path;self.seq=seq;self.pages=pages;self.scale=scale;self.sink=sink
    def run(self):
        images={}
        try:
            # Do not use the UI's document from another thread.
            doc=QPdfDocument(None)
            if doc.load(self.path)==QPdfDocument.Error.None_:
                for page in self.pages:
                    size=doc.pagePointSize(page).toSize().scaled(QSize(round(84*self.scale),round(91*self.scale)),Qt.AspectRatioMode.KeepAspectRatio)
                    image=doc.render(page,size)
                    if not image.isNull():images[page]=image
            doc.close()
        finally:self.sink.done.emit(self.seq,images)


class Pages(QAbstractListModel):
    def __init__(self,owner):super().__init__(owner);self.count=0
    def rowCount(self,parent=QModelIndex()):return 0 if parent.isValid() else self.count
    def data(self,index,role=Qt.ItemDataRole.DisplayRole):
        if index.isValid() and role in (Qt.ItemDataRole.DisplayRole,Qt.ItemDataRole.AccessibleTextRole):return f"Página {index.row()+1}"
    def reset(self,count):self.beginResetModel();self.count=count;self.endResetModel()


class Tiles(QStyledItemDelegate):
    def __init__(self,rail):super().__init__(rail);self.rail=rail
    def sizeHint(self,option,index):return QSize(100,114)
    def paint(self,p,op,ix):
        p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r=QRectF(op.rect).adjusted(3,3,-3,-3);pal=op.palette
        selected=bool(op.state&QStyle.StateFlag.State_Selected)
        p.setPen(QPen(pal.color(QPalette.ColorRole.PlaceholderText),1) if selected else Qt.PenStyle.NoPen)
        p.setBrush(pal.color(QPalette.ColorRole.AlternateBase) if selected else Qt.BrushStyle.NoBrush);p.drawRoundedRect(r,8,8)
        image=self.rail.cache.get(ix.row())
        if image and not image.isNull():
            size=image.size().scaled(QSize(min(round(r.width()-14),76),80),Qt.AspectRatioMode.KeepAspectRatio)
            box=QRectF(r.center().x()-size.width()/2,r.top()+7,size.width(),size.height())
            p.fillRect(box,Qt.GlobalColor.white);p.drawImage(box,image)
        else:
            p.setPen(QPen(pal.color(QPalette.ColorRole.PlaceholderText),.8));p.setBrush(pal.color(QPalette.ColorRole.Base))
            box=QRectF(r.center().x()-21,r.top()+15,42,58);p.drawRoundedRect(box,2,2)
        p.setFont(op.font);p.setPen(pal.color(QPalette.ColorRole.Text if selected else QPalette.ColorRole.PlaceholderText))
        p.drawText(r.adjusted(0,r.height()-24,0,-2),Qt.AlignmentFlag.AlignCenter,str(ix.row()+1));p.restore()


class Rail(QListView):
    def __init__(self,parent):
        super().__init__(parent)
        self.setObjectName("pdfRail");self.setAccessibleName("Miniaturas de páginas")
        self.setFixedWidth(113);self.setSpacing(0)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setUniformItemSizes(True);self.dataModel=Pages(self);self.setModel(self.dataModel);self.setItemDelegate(Tiles(self))
        self.pool=QThreadPool(self);self.pool.setMaxThreadCount(1)
        self.signal=Delivery(self);self.signal.done.connect(self.on_images)
        self.cache=OrderedDict();self.attempted=set();self.path="";self.serial=0;self.working=False;self.closing=False;self.draw_thumbs=True
        self.defer=QTimer(self);self.defer.setSingleShot(True);self.defer.setInterval(45);self.defer.timeout.connect(self.request)
        self.verticalScrollBar().valueChanged.connect(lambda _:self.defer.start())
        self.setStyleSheet("QListView#pdfRail {padding:2px;background:palette(base);border:1px solid palette(alternate-base);border-radius:11px;}")
    def resetDocument(self,path,count):
        self.serial+=1;self.path=str(path);self.draw_thumbs=path.stat().st_size<=32*1024**2 and count<=1000
        self.cache.clear();self.attempted.clear();self.dataModel.reset(count);self.defer.start()
    def current(self,i):
        if not 0<=i<self.dataModel.count:return
        index=self.dataModel.index(i,0)
        if self.currentIndex()!=index:self.setCurrentIndex(index);self.scrollTo(index)
        self.defer.start()
    def showEvent(self,event):super().showEvent(event);self.defer.start()
    def request(self):
        if self.closing or self.working or not self.path or not self.draw_thumbs or not self.isVisible():return
        first=self.indexAt(self.viewport().rect().topLeft()).row()
        if first<0:first=max(0,self.verticalScrollBar().value()//114)
        pages=[n for n in range(first,min(self.dataModel.count,first+max(2,self.height()//114+2))) if n not in self.cache and n not in self.attempted]
        if not pages:return
        pages=pages[:5];self.working=True;self.attempted.update(pages)
        self.pool.start(RenderBatch(self.path,self.serial,pages,min(2,self.devicePixelRatioF()),self.signal))
    def on_images(self,seq,images):
        self.working=False
        if self.closing:return
        if seq==self.serial:
            self.cache.update(images)
            while len(self.cache)>22:
                n,_=self.cache.popitem(last=False);self.attempted.discard(n)
            self.viewport().update()
        self.defer.start()
    def finish(self):
        self.closing=True;self.defer.stop();self.pool.waitForDone();return True

"""Small original Tejo install volume. Drawn with native paths at device scale."""
from PyQt6.QtCore import Qt,QRectF,QPointF,QSize
from PyQt6.QtGui import QPainter,QPainterPath,QColor,QLinearGradient,QPen
from PyQt6.QtWidgets import QWidget
from PyQt6.QtSvg import QSvgRenderer
from pathlib import Path
class Seal(QWidget):
    def __init__(self):
        super().__init__();self.setFixedSize(104,104)
        self.art=QSvgRenderer(str(Path(__file__).with_name('greeter-art')/'tejo.svg'),self)
        self.setAccessibleName("Vetra OS")
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);r=QRectF(1,1,102,102)
        clip=QPainterPath();clip.addEllipse(r);p.setClipPath(clip)
        p.fillPath(clip,QColor('#375681'));self.art.render(p,QRectF(-79,-18,220,128))
        p.setClipping(False);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor(48,58,77,85),.9));p.drawEllipse(r)

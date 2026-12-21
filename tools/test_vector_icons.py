#!/usr/bin/env python3
"""Native Qt SVG raster regression at fractional scales; no screen capture."""
import os,sys
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root if (root/'art.py').is_file() else root/'live/root/usr/local/share/vetra'))
from PyQt6.QtCore import QSize, QRect
from PyQt6.QtGui import QIcon, QPainter, QPixmap, QColor
from PyQt6.QtWidgets import QApplication
from art import cached_icon, paths, colors, document, place_icon
app=QApplication([])
checks=0
for name in (*colors, 'files','grid','search','panel-right','info'):
    for variant in (True,False):
        icon=cached_icon(name,variant,'#edf2f8')
        for size in (19,37,48):
            for scale in (1.,1.25,1.5,2.):
                pix=icon.pixmap(QSize(size,size),scale)
                assert not pix.isNull(), name
                assert pix.width()==int(size*scale+.5), (name,size,scale,pix.width())
                assert pix.height()==pix.width() and abs(pix.devicePixelRatio()-scale)<.03, (name,size,scale)
                img=pix.toImage()
                assert any(img.pixelColor(x,y).alpha()>0 for x,y in ((pix.width()//2,pix.height()//2),(pix.width()//3,pix.height()//3),(pix.width()//2,pix.height()//3),(pix.width()//2,pix.height()//4))) or any(img.pixelColor(x,y).alpha()>0 for y in range(img.height()) for x in range(img.width())),name
                checks+=1
for role in ('writer','photos','copy','media','user','download','play'):
    assert not place_icon(role).isNull()
    assert not document(role).isNull()
    checks+=2
print(f'VETRA_VECTOR_OK {checks} exact-size raster cases')

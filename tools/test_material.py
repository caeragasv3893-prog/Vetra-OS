"""Run with QT_QPA_PLATFORM=offscreen python3 tools/test_material.py."""
import os
import sys
import unittest
from pathlib import Path
from statistics import median
from time import perf_counter
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"))

from PyQt6.QtCore import QPoint, QRect, QSize, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication
import material


class Surface:
    def __init__(self,x,y,w,h):
        self.pos,self.area=QPoint(x,y),QSize(w,h)
    def rect(self): return QRect(QPoint(),self.area)
    def size(self): return self.area
    def width(self): return self.area.width()
    def height(self): return self.area.height()
    def mapToGlobal(self,pos): return self.pos+pos
    def mapFromGlobal(self,pos): return pos-self.pos


def wallpaper(size,left,right):
    pic=QPixmap(size); pic.fill(QColor(left))
    p=QPainter(pic)
    p.fillRect(size.width()//2,0,size.width(),size.height(),QColor(right))
    p.end()
    return pic


def render(surface,desk,dpr=1,role="overview"):
    image=QImage(round(surface.width()*dpr),round(surface.height()*dpr),
                 QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    image.setDevicePixelRatio(dpr)
    p=QPainter(image)
    if role=="overview" and not (desk.cfg.get("solid_surfaces") or desk.cfg.get("theme")=="Contraste"):
        # Check the diffused source used by the desktop widgets, without a
        # subsequent opaque tint obscuring its interpolation gradient.
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        area=material.QRectF(surface.rect());origin=desk.mapFromGlobal(surface.mapToGlobal(QPoint()))
        material._draw_layer(p,area,origin,desk,desk.image)
        if desk.previous is not None and desk.mix<1:
            p.setOpacity(1-desk.mix);material._draw_layer(p,area,origin,desk,desk.previous)
        p.setOpacity(1.);p.fillRect(area,QColor(25,26,29,50))
    else:material.paint_material(p,surface,desk,"#191a1d",role)
    p.end()
    return image


class MaterialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        material._cache.clear()
        self.desk=Surface(-670,90,600,300)
        self.desk.image=wallpaper(self.desk.size(),"black","white")
        self.desk.cfg={}
        self.desk.previous=None
        self.desk.mix=1.
    def test_straddling_edge_blurs_instead_of_blocking(self):
        image=render(self.desk,self.desk)
        ramp=[image.pixelColor(x,150).red() for x in range(255,347)]
        self.assertGreater(len(set(ramp)),40)
        self.assertTrue(all(b>=a for a,b in zip(ramp,ramp[1:])))
    def test_adjacent_surfaces_match_the_same_desktop_pixels(self):
        large=Surface(-500,140,330,100)
        tile=Surface(-380,150,90,80)
        one=render(large,self.desk)
        two=render(tile,self.desk)
        for x in range(0,tile.width(),3):
            for y in range(0,tile.height(),7):
                self.assertLessEqual(abs(one.pixelColor(120+x,10+y).red()-two.pixelColor(x,y).red()),1)
    def test_wide_wallpaper_keeps_its_center_crop(self):
        self.desk.image=wallpaper(QSize(900,300),"red","blue")
        out=render(self.desk,self.desk)
        self.assertGreater(out.pixelColor(160,150).red(),out.pixelColor(160,150).blue())
        self.assertLess(out.pixelColor(440,150).red(),out.pixelColor(440,150).blue())
        mid=out.pixelColor(300,150)
        self.assertLess(abs(mid.red()-mid.blue()),8)
    def test_transitions_match_previous_and_new_wall(self):
        self.desk.previous=wallpaper(self.desk.size(),"red","red")
        colors=[]
        for t in (0.,.5,1.):
            self.desk.mix=t
            colors.append(render(self.desk,self.desk).pixelColor(500,150).green())
        self.assertLess(colors[0],colors[1]); self.assertLess(colors[1],colors[2])
    def test_solid_modes_do_not_touch_texture_cache(self):
        for cfg in ({"solid_surfaces":True},{"theme":"Contraste"}):
            self.desk.cfg=cfg
            image=render(self.desk,self.desk)
            self.assertEqual(image.pixelColor(95,150).name(),"#191a1d")
            self.assertEqual(image.pixelColor(505,150).name(),"#191a1d")
        self.assertEqual(len(material._cache),0)
    def test_native_roles_transparent_only_when_supported(self):
        for role in ("dock","centre","controls","sheet"):
            self.desk.live_glass_active=True;self.desk.cfg={}
            image=render(self.desk,self.desk,role=role)
            color=image.pixelColor(220,150)
            self.assertTrue(0<color.alpha()<255)
            self.assertLessEqual(max(color.red(),color.green(),color.blue())-min(color.red(),color.green(),color.blue()),1)
            for active,cfg in ((False,{}),(True,{"still":True}),(True,{"solid_surfaces":True}),(True,{"theme":"Contraste"})):
                self.desk.live_glass_active=active;self.desk.cfg=cfg
                out=render(self.desk,self.desk,role=role)
                self.assertEqual(out.pixelColor(220,150).alpha(),255)
                self.assertEqual(out.pixelColor(220,150),out.pixelColor(520,150))
        self.assertFalse(material._cache,"native surfaces must not read wallpaper")
    def test_device_scale_does_not_change_logical_geometry(self):
        top=Surface(-420,110,100,75)
        reference=render(top,self.desk)
        for dpr in (1.25,1.5,2.):
            image=render(top,self.desk,dpr)
            for x in range(4,96,7):
                delta=reference.pixelColor(x,34).red()-image.pixelColor(int((x+.5)*dpr),int(34.5*dpr)).red()
                self.assertLessEqual(abs(delta),2)
    def test_filter_is_bounded_and_cached(self):
        for n in range(3):
            pic=wallpaper(QSize(3840,2160),"black",["red","blue","white"][n])
            a=material._sample(pic,QSize(3840,2160))
            b=material._sample(pic,QSize(3840,2160))
            self.assertLessEqual(max(a.width(),a.height()),material._MAX_EDGE)
            self.assertEqual(a.cacheKey(),b.cacheKey())
        self.assertEqual(len(material._cache),2)


if __name__=="__main__":
    unittest.main()

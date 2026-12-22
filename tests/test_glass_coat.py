"""Painter-level gates for transmission, contrast and clean, disjoint AA contours."""
from pathlib import Path
import os,sys,unittest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"))
from PyQt6.QtCore import QRectF,Qt
from PyQt6.QtGui import QImage,QPainter,QColor
from PyQt6.QtWidgets import QApplication,QWidget
from material import control_ink,live_coat,paint_material

app=QApplication.instance() or QApplication([])
def lum(x):
    v=x/255
    return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def ratio(a,b):
    hi,lo=sorted([lum(a),lum(b)],reverse=True)
    return (hi+.05)/(lo+.05)
def mixture(c,back):
    f=c.alphaF()
    return round(f*c.red()+back*(1-f))

class CoatTests(unittest.TestCase):
    def test_text_and_glyph_against_every_achromatic_substrate(self):
        for theme in ("Pérola","Noite"):
            cfg={"theme":theme}
            for role,minimum in (("controlLabel",4.5),("controlGlyph",3)):
                c=live_coat(role,cfg,QColor("black"));ink=QColor(control_ink(cfg)).red()
                self.assertEqual(c.red(),c.blue());self.assertEqual(c.green(),c.blue())
                self.assertGreaterEqual(min(ratio(ink,mixture(c,b)) for b in range(256)),minimum)
            self.assertGreater(1-live_coat("dock",cfg,QColor("black")).alphaF(),.85)
            self.assertGreater(live_coat("controlLabel",cfg,QColor()).alpha(),live_coat("controlGlyph",cfg,QColor()).alpha())
    def test_contour_antialias_and_no_sibling_erasure(self):
        class D:cfg={"theme":"Pérola"};live_glass_active=True
        for f in (1,1.5,2):
            s=QWidget();s.resize(160,70)
            im=QImage(round(160*f),round(70*f),QImage.Format.Format_ARGB32_Premultiplied)
            im.setDevicePixelRatio(f);im.fill(Qt.GlobalColor.transparent)
            p=QPainter(im)
            for x in (4,81):paint_material(p,s,D,"#303030","controlLabel",20,QRectF(x,8,66,50),clear=False)
            p.end()
            self.assertEqual(im.pixelColor(round(40*f),round(33*f)).alpha(),132)
            self.assertEqual(im.pixelColor(round(118*f),round(33*f)).alpha(),132)
            self.assertEqual(im.pixelColor(round(75*f),round(33*f)).alpha(),0)
            alphas={im.pixelColor(x,y).alpha() for x in range(round(4*f),round(35*f)) for y in range(round(8*f),round(32*f))}
            self.assertTrue(any(0<a<132 for a in alphas));self.assertLessEqual(max(alphas),132) # no rim
    def test_every_safe_fallback_is_opaque(self):
        for prefs,active in (({},False),({"still":True},True),({"solid_surfaces":True},True),({"theme":"Contraste"},True)):
            class D:cfg=prefs;live_glass_active=active
            im=QImage(80,80,QImage.Format.Format_ARGB32_Premultiplied);im.fill(Qt.GlobalColor.transparent)
            s=QWidget();s.resize(80,80);p=QPainter(im);paint_material(p,s,D,"#303030","controlLabel",24);p.end()
            self.assertEqual(im.pixelColor(40,40).rgba(),QColor("#303030").rgba())
if __name__=="__main__":unittest.main()

#!/usr/bin/env python3
"""Measure actual Desktop paint regions and verify unchanged layout stays stable.
Run in a disposable X11 or Qt offscreen test session; uses temporary HOME.
"""
from pathlib import Path
import argparse, inspect, json, os, sys, tempfile

p=argparse.ArgumentParser(description=__doc__)
root=Path(__file__).resolve().parents[1]
p.add_argument('--source',type=Path,default=root if (root/'desktop.py').is_file() else root/'live/root/usr/local/share/vetra')
p.add_argument('--require-partial',action='store_true')
p.add_argument('--size',default='1920x1080')
a=p.parse_args()
# This process never uses personal HOME or preferences.
with tempfile.TemporaryDirectory(prefix='vetra-refresh-') as home:
    os.environ['HOME']=home
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    sys.path.insert(0,str(a.source.resolve()))
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import QEvent, QObject
    from PyQt6.QtTest import QTest
    from desktop import Desktop
    from data import DESK, modify
    app=QApplication([]);app.still=True
    modify(stats=True,clock=False)  # Test the opt-in live stats, then a clean desktop.
    class Meter(QObject):
        def __init__(self): super().__init__();self.rects=[]
        def eventFilter(self,obj,event):
            if event.type()==QEvent.Type.Paint:
                region=event.region(); rect=region.boundingRect()
                self.rects.append(rect.width()*rect.height())
            return False
    d=Desktop({'trash':'Reciclagem','web':'Navegador','notes':'Notas'}); d.timer.stop()
    w,h=map(int,a.size.split('x'));d.resize(w,h);d.last=None;d.refresh()
    meter=Meter();d.installEventFilter(meter);d.show();QTest.qWait(120)
    screen=d.width()*d.height();assert screen>0
    if a.require_partial and (a.source/"Eclipse.jpg").is_file():
        assert not d.wall.exists(),"packaged wallpaper should not generate an unused fallback"
    assert meter.rects and max(meter.rects)>=screen*.8,(meter.rects,screen)
    def beat():
        if 'periodic' in inspect.signature(d.refresh).parameters:d.refresh(periodic=True)
        else:d.refresh()
        QTest.qWait(100)
    original=d.positions.copy()
    meter.rects.clear()
    for _ in range(6):beat()
    steady=list(meter.rects);assert d.positions==original
    assert steady,'stats widget did not update'
    (DESK/'QA.txt').write_text('Vetra QA',encoding='utf-8');beat();assert str(DESK/'QA.txt') in d.entries
    modify(stats=False,clock=False,calendar=False);beat();meter.rects.clear()
    for _ in range(4):beat()
    idle=list(meter.rects)
    if a.require_partial:
        assert max(steady)<screen*.15,('steady repaint too large',steady,screen)
        assert not idle,('no widgets but still repainting',idle)
    print('VETRA_DESKTOP_REFRESH_OK',json.dumps({'actual_size':[d.width(),d.height()],'screen_area':screen,'steady_repaints':steady,'widgetless_repaints':idle,'mean_fraction':sum(steady)/len(steady)/screen,'directory_change_detected':True}))
    d.close()

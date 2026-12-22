"""Hit-test all visible native window/Files toolbar buttons, including search's own action.
Run only in a disposable graphical account, with VETRA_SRC, HOME and VETRA_OPTICS_HOME set.
"""
import os,sys,runpy,tempfile,traceback
from pathlib import Path
from itertools import combinations
from PyQt6.QtCore import Qt,QPoint,QRect,QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication,QAbstractButton,QWidget,QLineEdit
src=Path(os.environ["VETRA_SRC"]);sys.path.insert(0,str(src))
home=Path.home().resolve()
assert str(home)==os.environ["VETRA_OPTICS_HOME"] and home.is_relative_to(Path(tempfile.gettempdir())) and home!=Path(tempfile.gettempdir())
import data
data.modify(still=True);doc=home/"Documentos";doc.mkdir(exist_ok=True)
original=QApplication.exec
def dispatch():
    g=sys._getframe(1).f_globals;app=QApplication.instance()
    def task():
        rc=1
        try:
            w=g["win"];p=g["tabs"].currentWidget();w.raise_();w.activateWindow()
            n=0
            for width in [380,400,410,440,480,520,538,650,850]:
                w.resize(width,398);QTest.qWait(60)
                assert abs(w.width()-width)<=1,(width,w.width())
                for opened in [False,True]:
                    if opened:QTest.keyClick(w,Qt.Key.Key_F,Qt.KeyboardModifier.ControlModifier)
                    QTest.qWait(60)
                    assert p.search.isVisible()==opened,(width,opened)
                    if opened:assert p.search.hasFocus()
                    real=[]
                    for owner in (w.caption,p.toolbar):
                        real.extend(x for x in owner.findChildren(QWidget) if isinstance(x,(QAbstractButton,QLineEdit)) and x.isVisibleTo(w) and x not in real)
                    regions={}
                    for b in real:
                        r=QRect(b.mapTo(w,QPoint()),b.size());regions[b]=r
                        assert w.rect().contains(r),(width,opened,b.accessibleName(),r,w.rect())
                        h=app.widgetAt(b.mapToGlobal(b.rect().center()))
                        assert h is b or (h and b.isAncestorOf(h)),(width,opened,b.accessibleName(),str(h))
                    for a,b in combinations(real,2):
                        if not (a.isAncestorOf(b) or b.isAncestorOf(a)):
                            assert regions[a].intersected(regions[b]).isEmpty(),(width,opened,a.accessibleName(),b.accessibleName(),regions[a],regions[b])
                    if opened:
                        for x in p.search.findChildren(QAbstractButton):
                            if x.defaultAction() is p.features.scopeAction:
                                assert x.isVisible() and app.widgetAt(x.mapToGlobal(x.rect().center())) is x
                                break
                        else:raise AssertionError("real native search scope action not represented")
                        QTest.keyClick(p.search,Qt.Key.Key_Escape)
                        QTest.qWait(60)
                    n+=1
                b=p.mode.button(3);h=app.widgetAt(b.mapToGlobal(b.rect().center()));QTest.mouseClick(h,Qt.MouseButton.LeftButton)
                assert p.stack.currentIndex()==3
                observed=[]
                def dismiss():
                    m=app.activePopupWidget();observed.append(any(a.text()=="Nome" for a in m.actions()) if m else False)
                    if m:QTest.keyClick(m,Qt.Key.Key_Escape)
                QTimer.singleShot(100,dismiss);b=p.sortAnchor;h=app.widgetAt(b.mapToGlobal(b.rect().center()));QTest.mouseClick(h,Qt.MouseButton.LeftButton)
                assert observed==[True]
                if width in (380,850) and os.environ.get("VETRA_TOOL_SHOTS"):
                    dst=Path(os.environ["VETRA_TOOL_SHOTS"]);dst.mkdir(exist_ok=True,parents=True)
                    w.grab().save(str(dst/(str(width)+".png")))
            print("PASS:",n,"closed/open geometries + 9 pointer Gallery/Sort actions, all clickable/search sub-controls/rect containment; DPR",w.devicePixelRatioF(),flush=True)
            rc=0
        except BaseException:traceback.print_exc()
        finally:app.exit(rc)
    QTimer.singleShot(150,task);QTimer.singleShot(20000,lambda:app.exit(124));return original()
QApplication.exec=staticmethod(dispatch)
sys.argv=[str(src/"files.py"),str(doc)];runpy.run_path(sys.argv[0],run_name="__main__")

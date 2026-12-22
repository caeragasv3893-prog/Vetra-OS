"""Native entry-point smoke with synthetic HOME and XDG dirs. Never run on a personal home.

Run as: python3 live/tests/explorer_workflow_smoke.py [--screenshots OUTPUT]
with a disposable graphical session and optional VETRA_SRC for staged source.
"""
import argparse,os,runpy,subprocess,sys,tempfile,time,traceback
from pathlib import Path
from PyQt6.QtCore import QEvent,QTimer,Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication,QDialog,QLabel,QLineEdit,QPlainTextEdit,QPushButton
if "--case" not in sys.argv:
 parser=argparse.ArgumentParser();parser.add_argument("--screenshots",type=Path);args=parser.parse_args()
 with tempfile.TemporaryDirectory(prefix="vetra-explorer-test-") as work:
  root=Path(work);home=root/"home";home.mkdir();runtime=root/"run";runtime.mkdir(mode=0o700);(root/"fixture").touch()
  src=Path(os.environ["VETRA_SRC"]) if os.environ.get("VETRA_SRC") else Path(__file__).resolve().parents[1]/"root/usr/local/share/vetra"
  shots=args.screenshots.resolve() if args.screenshots else root/"screens";shots.mkdir(parents=True,exist_ok=True)
  env=dict(os.environ,HOME=str(home),XDG_CACHE_HOME=str(root/"cache"),XDG_DATA_HOME=str(root/"data"),XDG_CONFIG_HOME=str(root/"conf"),XDG_RUNTIME_DIR=str(runtime),VETRA_EXPLORER_FIXTURE=str(root),VETRA_SRC=str(src),VETRA_SHOTS=str(shots))
  for step in ("primary","relaunch"):subprocess.run([sys.executable,__file__,"--case",step],env=env,check=True,timeout=32)
 raise SystemExit(0)

root=Path(os.environ["VETRA_EXPLORER_FIXTURE"])
assert (root/"fixture").is_file() and Path.home()==root/"home" and root.parent==Path(tempfile.gettempdir())
src=Path(os.environ["VETRA_SRC"]);sys.path.insert(0,str(src))
shots=Path(os.environ["VETRA_SHOTS"]);case=sys.argv[-1];home=Path.home()
docs=home/"Transferências";project=docs/"Estúdio da Ilha";nested=project/"Notas de campo";target=nested/"Relatório do rio.md"
if case=='primary':
 nested.mkdir(parents=True);target.write_text("Amostra de água · 17 dezembro.\nRibeira da ilha.\n")
 (nested/"Relatório da floresta.txt").write_text("Outro local experimental.")
 (project/"Desenhos").mkdir();(project/".rascunho.md").touch();q=QImage(160,115,QImage.Format.Format_RGB32);q.fill(0x7793a9);q.save(str(project/"Desenhos"/"Mapa.png"))
 out=home/"fora do projeto";out.mkdir();(out/"Relatório externo.txt").touch();(nested/"ref").symlink_to(out,target_is_directory=True)
def wait(fn,desc):
 end=time.monotonic()+3.5
 while time.monotonic()<end:
  QTest.qWait(20)
  if fn():return
 raise AssertionError(desc)
def key(w,k,mod=Qt.KeyboardModifier.NoModifier):QTest.keyClick(w,k,mod);QTest.qWait(30)
ctrl=Qt.KeyboardModifier.ControlModifier;shift=Qt.KeyboardModifier.ShiftModifier
orig=QApplication.exec
def dispatch():
 g=sys._getframe(1).f_globals;app=QApplication.instance()
 def task():
  rc=1
  try:
   w=g["win"];p=g["tabs"].currentWidget();w.activateWindow();w.raise_();QTest.qWait(250)
   assert p.path==docs
   from explorer_features import quick_preview
   if case=="primary":
    if "crumbs" in g:
     from native_chrome import SIDE_WIDTH,COLLAPSED_WIDTH
     wide = p.width()>=800
     expanded=max(SIDE_WIDTH,min(190,round(p.width()*.167)))-3
     initial=expanded if wide else COLLAPSED_WIDTH
     opposite=COLLAPSED_WIDTH if wide else expanded
     assert p.rail.width()==initial
     current=p.places[docs];assert current.property("here") and current.accessibleName() and current.toolTip()
     next(a for a in p.features.places_menu(w).actions() if a.text().startswith("Barra lateral")).trigger();QTest.qWait(70)
     assert p.rail.width()==opposite
     assert current.text().strip()==(current.accessibleName() if not wide else "")
     next(a for a in p.features.places_menu(w).actions() if a.text().startswith("Barra lateral")).trigger();QTest.qWait(70);assert p.rail.width()==initial
     assert g["toolPages"].currentWidget() is p.toolbar and w.caption.title.text().startswith(p.title())
     assert p.viewSwitch.width() in (100,136)  # all four real modes fit at compact and native widths
     assert p.stack.currentIndex()==0
     for i in (2,3,0):
      QTest.mouseClick(p.mode.button(i),Qt.MouseButton.LeftButton);assert p.stack.currentIndex()==i
     key(w,Qt.Key.Key_F,ctrl);wait(lambda:p.search.hasFocus(),"toolbar search expands");key(p.search,Qt.Key.Key_Escape)
     wait(lambda:p.searchGroup.isVisible(),"toolbar search folds")
     assert len(p.tagButtons)==5
     p.showView(0);first=p.views[0].gridSize().height();p.setDensity(True)
     assert p.views[0].gridSize().height()<first
     p.setDensity(False);p.showView(1)
     key(w,Qt.Key.Key_L,ctrl);wait(lambda:g["address"].hasFocus(),"real Ctrl+L location editor")
     g["address"].setText(str(project));key(g["address"],Qt.Key.Key_Return)
     wait(lambda:p.path==project,"path entry navigated")
     crumb=next((x for x in g["crumbs"].findChildren(QPushButton) if x.isVisible() and x.accessibleName()=="Ir para "+str(docs)),None)
     if crumb:
      QTest.mouseClick(crumb,Qt.MouseButton.LeftButton)
     else:
      overflow=next(x for x in g["crumbs"].findChildren(QPushButton) if x.isVisible() and x.accessibleName()=="Pastas anteriores")
      def ancestor():
       m=app.activePopupWidget();act=next(a for a in m.actions() if a.text()=="Transferências")
       QTest.mouseClick(m,Qt.MouseButton.LeftButton,pos=m.actionGeometry(act).center())
      QTimer.singleShot(100,ancestor);QTest.mouseClick(overflow,Qt.MouseButton.LeftButton)
     wait(lambda:p.path==docs,"ancestor breadcrumb mouse click")
    p.go(project);p.stack.currentWidget().setFocus();key(w,Qt.Key.Key_D,ctrl)
    assert project in p.features.bookmarks();p.go(docs)
    menu=p.features.places_menu(w);sub=next(a.menu() for a in menu.actions() if a.menu());fav=sub.actions()[0]
    fav.trigger();assert p.path==project
    key(w,Qt.Key.Key_H,ctrl);assert p.features.hidden();key(w,Qt.Key.Key_H,ctrl);assert not p.features.hidden()
    key(w,Qt.Key.Key_F,ctrl|shift);wait(lambda:p.features.dialog and p.features.dialog.isVisible(),"native search dialog")
    d=p.features.dialog;d.query.setText("relatorio");wait(lambda:d.tree.topLevelItemCount()==2,"case/accent and no symlink traversal")
    d.query.setText("rio relatorio");wait(lambda:d.tree.topLevelItemCount()==1,"nested result")
    key(d.query,Qt.Key.Key_Down);assert d.tree.currentItem().text(0)==target.name
    preview_status=[]
    def editor_close():
     dialog=app.activeModalWidget()
     if isinstance(dialog,QDialog):
      edit=dialog.findChild(QPlainTextEdit)
      preview_status.append(bool(edit and "Ribeira da ilha" in edit.toPlainText() and edit.isReadOnly()))
      key(dialog,Qt.Key.Key_Escape)
    QTimer.singleShot(200,editor_close);key(d.tree,Qt.Key.Key_Space)
    assert preview_status==[True] and d.tree.currentItem().text(0)==target.name and d.tree.hasFocus()
    d.grab().save(str(shots/"pesquisa-subpastas.png"))
    key(d.tree,Qt.Key.Key_Return);wait(lambda:p.path==nested and p.selected()==[target],"reveal and select")
    import data
    from finder_controls import bounded_image
    def choose_popup(item):
     m=app.activePopupWidget();action=next(a for a in m.actions() if a.text()==item)
     m.setActiveAction(action);QTest.keyClick(m,Qt.Key.Key_Return)
    QTimer.singleShot(100,lambda:choose_popup("Azul"));p.assignTags()
    wait(lambda:str(target) in data.prefs().get("filetags:Azul",[]),"assign tag persisted after invoking its native menu action")
    p.go(project);QTimer.singleShot(100,lambda:choose_popup(target.name));p.tagMenu("Azul")
    wait(lambda:p.path==nested and p.selected()==[target],"real tagged selection and reveal")
    raster=project/"Desenhos/Mapa.png";link=project/"Desenhos/Foto.png";link.symlink_to(raster)
    pipe=project/"Desenhos/Canal.png";os.mkfifo(pipe)
    assert not bounded_image(raster,70).isNull() and bounded_image(link,70).isNull() and bounded_image(pipe,70).isNull()
    p.go(project);p.step(-1);wait(lambda:p.path==nested and p.selected()==[target],"back restores selection")
    key(w,Qt.Key.Key_Return,ctrl);wait(lambda:g["tabs"].count()==2,"open sibling tab")
    other=g["tabs"].currentWidget()
    assert g["toolPages"].currentWidget() is other.toolbar and other is not p
    other.search.setText("absent-only-in-second-tab")
    key(w,Qt.Key.Key_Tab,ctrl|shift);assert g["tabs"].currentWidget() is p
    assert g["toolPages"].currentWidget() is p.toolbar and not p.search.text()
    key(w,Qt.Key.Key_Tab,ctrl);assert g["tabs"].currentWidget() is other and other.search.text()=="absent-only-in-second-tab"
    key(w,Qt.Key.Key_W,ctrl);wait(lambda:g["tabs"].count()==1 and g["toolPages"].currentWidget() is p.toolbar,"close tab restores correct native toolbar")
    # Space preview is explicitly read-only; symlinks/FIFOs must not be dereferenced.
    for f,hint in ((nested/"ref","simbólica"),(nested/"canal.txt","tipo de item")):
     if f.name=="canal.txt":os.mkfifo(f)
     checked=[]
     def observe():
      dlg=app.activeModalWidget()
      checked.append(any(hint in lab.text() for lab in dlg.findChildren(QLabel)))
      key(dlg,Qt.Key.Key_Escape)
     QTimer.singleShot(140,observe);quick_preview(p,f);assert checked==[True]
    print("PASS native: favourite from toolbar menu and persisted; hidden files; recursive accent-insensitive search; no symlink traversal; Space read-only preview and Esc restores focus; reveal/select; history restores selection; native tab shortcuts; FIFO/link preview refused.",flush=True)
   else:
    import data
    assert str(target) in data.prefs()["filetags:Azul"]
    assert project in p.features.bookmarks()
    p.features.visit(project);assert p.path==project
    print("PASS separate fresh Files process: favourite survived relaunch and opens the right real folder.",flush=True)
   rc=0
  except BaseException:traceback.print_exc()
  finally:app.exit(rc)
 QTimer.singleShot(130,task);QTimer.singleShot(18000,lambda:app.exit(124))
 return orig()
QApplication.exec=staticmethod(dispatch)
sys.argv=[str(src/"files.py"),str(docs)]
runpy.run_path(sys.argv[0],run_name="__main__")

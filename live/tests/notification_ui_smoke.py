"""Private Qt test: read/filter/dismiss, no replay after quiet/lock, full/light/compact layouts."""
import os,tempfile,sys,time
from pathlib import Path
base=Path(__file__).resolve().parents[1];src=base if (base/"notifications.py").is_file() else base/"root/usr/local/share/vetra"; sys.path.insert(0,str(src))
with tempfile.TemporaryDirectory() as tmp:
    os.environ["HOME"]=tmp
    from PyQt6.QtWidgets import QApplication,QVBoxLayout,QWidget
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from inbox import local,Inbox
    from data import modify
    from notifications import Bell,Delivery,NotificationCenter
    from window import STYLE
    import theme
    # Upgrades also harden existing inbox/archive, preserving previous records.
    import json,stat
    archive=Path(tmp)/"test-old";priv=archive/"inbox";priv.mkdir(parents=True);priv.chmod(0o755)
    legacy=archive/"events.json";legacy.write_text(json.dumps([["08:30","Item de teste legado"]]));legacy.chmod(0o644)
    old=Inbox(archive);assert len(old.list())==1
    assert stat.S_IMODE(priv.stat().st_mode)==0o700 and stat.S_IMODE(legacy.stat().st_mode)==0o600
    for f in priv.iterdir():assert stat.S_IMODE(f.stat().st_mode)==0o600
    old.db.close();old=Inbox(archive);assert len(old.list())==1;old.db.close()
    app=QApplication(["vetra-test-inbox"]); theme.apply(app,STYLE)
    c=NotificationCenter(); c.resize(565,395); c.show(); app.processEvents()
    mid=c.book.post("Notas","Item de teste","Detalhe privado de teste."); c.refresh(True); app.processEvents()
    assert c.list.count()==1 and c.rail.number.text()=="1"
    c.filter(True); c.mark(True); assert c.list.count()==0 and c.empty.isVisible()
    c.filter(False); c.mark(); assert c.rail.number.text()=="1"
    bell=Bell(lambda:None); lock=[False]; d=Delivery(bell,lambda:None,lambda:lock[0])
    c.setQuiet(60); c.book.post("Teste","Em silêncio"); d.tick(); assert not d.toast.isVisible()
    c.setQuiet(0); d.tick(); assert not d.toast.isVisible()
    lock[0]=True; c.book.post("Teste","Bloqueada"); d.tick(); assert not d.toast.isVisible()
    lock[0]=False; d.tick(); assert not d.toast.isVisible()
    fresh=c.book.post("Teste","Aviso aberto","Corpo em texto simples; https://example.invalid não é aberto.")
    d.tick(); assert d.toast.isVisible() and d.toast.mid==fresh
    local().dismiss(fresh); d.tick(); assert not d.toast.isVisible()
    for mode in ("Pérola","Noite"):
        modify(theme=mode,still=True); app.refresh_theme(); c.refresh(True)
        for width in (540,780):
            c.resize(width,390); app.processEvents(); c.refresh(True)
            for w in [c.read,c.remove,c.all,c.reading,c.rail,*c.rail.filters]:
                pt=w.mapTo(c,w.rect().center()); assert c.rect().contains(pt), (mode,width,w)
    c.filter(False);c.resize(412,430);app.processEvents()
    longbody="Leva o gravador, dois auscultadores e as notas para a reunião das 16h30."
    r=c.book.post("Calendário","Reunião de projeto",longbody);c.refresh(True);c.list.setCurrentRow(0);app.processEvents()
    assert c.detail.isVisible() and c.detail.toPlainText()==longbody
    title="Reagendamento da reunião de revisão do projeto e das atividades previstas para a tarde"
    r=c.book.post("Calendário",title,"16h30");c.refresh(True);c.list.setCurrentRow(0);app.processEvents()
    assert c.detail.isVisible() and c.detail.toPlainText()==title+"\n16h30"
    c.markAll(); assert c.book.unread()==0; c.dismiss()
    print("PASS: unread filter/mark/dismiss, timed quiet and no replay after DND/lock, banner/withdraw, responsive light/dark")

"""Non-destructive installer policy, confirmation and Qt wizard checks. No real disks opened."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]/"root/usr/local/share/vetra"
sys.path.insert(0,str(ROOT))
import install_worker as engine

MARK=(engine.MAGIC+b"a1"*16+b"\n").ljust(512,b"\0")
DISK={"kname":"vda","type":"disk","size":16*1024**3,"ro":False,"rm":False,"hotplug":False,
      "tran":None,"model":None,"fstype":None,"pttype":None,"mountpoints":[None],"maj:min":"252:0"}

class Policy(unittest.TestCase):
    def allowed(self,d=None,platform="qemu",virtio=True,holders=False,block=True,
                marker=MARK,signatures=""):
        return engine.eligible(d or DISK,platform,virtio,holders,block,marker,signatures)

    def test_allowed_targets(self):
        virtio=self.allowed()
        self.assertEqual(virtio["device"],"/dev/vda")
        self.assertEqual(virtio["confirm"],"INSTALAR VDA A1A1A1")
        self.assertIsNotNone(self.allowed(dict(DISK,kname="sdb",model="VBOX HARDDISK"),"oracle",False))
        self.assertIsNotNone(self.allowed(dict(DISK,kname="sda",model="QEMU HARDDISK"),"qemu",False))

    def test_real_signature_probe(self):
        # Both inputs are regular files in a private directory; never probe a host block device.
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            image=Path(tmp)/"candidate.raw"
            image.write_bytes(MARK)
            self.assertEqual(engine.signatures(image),"")
            self.assertEqual(image.read_bytes(),MARK)
            # Even a disk which bears the correct Vetra marker must be rejected if formatted.
            with image.open("r+b") as f:f.truncate(4*1024**2)
            image.chmod(0o600)
            subprocess.run(["mkswap",image],capture_output=True,check=True)
            with image.open("r+b") as f:f.write(MARK)
            before=image.read_bytes()
            found=engine.signatures(image)
            self.assertIn("swap",found)
            self.assertIsNone(self.allowed(signatures=found))
            self.assertEqual(image.read_bytes(),before)

    def test_blank_scan_reads_every_byte(self):
        import io
        length=2*(4*1024**2)+1249
        source=bytearray(length);source[:512]=MARK
        info={"bytes":length,"id":"a1"*16+":254:0"}
        seen=[]
        stream=io.BytesIO(source)
        engine.verify_blank_disk(stream,info,seen.append)
        self.assertEqual(stream.tell(),length)
        self.assertIn(100,seen)
        # Dirty byte at marker, padding, first body byte, both sides of
        # an internal read boundary, middle of the second chunk and final byte.
        for offset in (0,198,512,4*1024**2-1,4*1024**2,6*1024**2,length-1):
            with self.subTest(offset=offset):
                source[offset]^=1
                with self.assertRaises(engine.Refused):engine.verify_blank_disk(io.BytesIO(source),info)
                source[offset]^=1
        with self.assertRaises(engine.Refused):engine.verify_blank_disk(io.BytesIO(source[:-1]),info)
        with self.assertRaises(engine.Refused):engine.verify_blank_disk(io.BytesIO(source),dict(info,id="bb"*16+":254:0"))

    def test_disk_guards(self):
        for kv in [
            {"kname":"nvme0n1"},{"kname":"vda1"},{"kname":"loop0"},{"kname":"../sda"},
            {"type":"part"},{"ro":True},{"hotplug":True},{"rm":True},{"size":4096},{"tran":"usb"},
            {"tran":"iscsi"},{"children":[{}]},{"mountpoints":["/"]},{"pttype":"gpt"},
            {"fstype":"ext4"},{"fstype":"swap"}]:
            with self.subTest(kv=kv):self.assertIsNone(self.allowed(dict(DISK,**kv)))
        for kw in [{"platform":"none"},{"platform":"vmware"},{"holders":True},
                   {"virtio":False},{"block":False},{"marker":b""},{"marker":b"x"+MARK},
                   {"marker":MARK+b"other data"},{"signatures":"ext4"}]:
            with self.subTest(kw=kw):self.assertIsNone(self.allowed(**kw))
        self.assertIsNone(self.allowed(dict(DISK,model="Real Disk",kname="sda"),"oracle",False))

    def test_identifier_and_confirmation_together(self):
        d=self.allowed()
        with patch.object(engine,"disks",return_value=[d]):
            self.assertEqual(engine.target(dict(d)),d)
            for kv in [{"device":"/dev/vdb"},{"id":"other"},{"confirm":"yes"},{"confirm":"INSTALAR VDB A1A1A1"}]:
                with self.subTest(kv=kv), self.assertRaises(engine.Refused):engine.target(dict(d,**kv))
        with patch.object(engine,"disks",return_value=[]),self.assertRaises(engine.Refused):
            engine.target(dict(d))
    def test_user_rules(self):
        engine.credentials("bruno","eight-or-more")
        for user,pw in [("root","x"*10),("a:b","x"*10),("vetra","short"),("vetra","two\nlines"),
                        ("user","te:st:pw"),("Auser","long password"),("-option","xyzxyzxyz")]:
            with self.subTest(user=user),self.assertRaises(engine.Refused):engine.credentials(user,pw)

def wizard():
    from PyQt6.QtWidgets import QApplication,QListWidgetItem
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from installer import Installer
    import theme
    from window import STYLE
    d=Policy().allowed()
    app=QApplication(["vetra-test-install"]);app.setStyle("Fusion");theme.apply(app,STYLE)
    class Fixture(Installer):
        def start_job(self,mode,request=None):
            if mode=="list":
                self.disks=[d];self.list.addItem(QListWidgetItem("VirtIO · 16 GiB – disco de teste"))
                self.list.setCurrentRow(-1);self.notice.setText("Seleciona um destino para continuar.");self.update_buttons()
            else:
                self.submitted=dict(request);self.busy=True;self.progress.setRange(0,0);self.update_buttons()
                self.noteStage("A copiar o sistema da ISO");self.status.setText("Simulação da cópia da ISO · sem escrita no disco.")
    w=Fixture()
    if os.getenv("VETRA_INSTALLER_TEST_SIZE"):
        width,height=(int(x) for x in os.environ["VETRA_INSTALLER_TEST_SIZE"].split("x"))
        w.resize(width,height)
    w.show()
    def click(b):QTest.mouseClick(b,Qt.MouseButton.LeftButton);app.processEvents()
    destination=os.getenv("VETRA_INSTALLER_EVIDENCE")
    def capture(name):
        if destination:
            QTest.qWait(160)
            sc=w.steps.currentWidget()
            assert sc.horizontalScrollBar().maximum()==0, name+" needs horizontal scrolling"
            assert w.next.isVisible() and w.next.geometry().bottom()<w.next.parentWidget().height(),name+" footer clipping"
            assert w.grab().save(str(Path(destination)/f"installer-{name}.png"))
    capture("welcome");click(w.next)
    assert w.steps.currentIndex()==1 and not w.next.isEnabled()
    capture("disk");w.list.setCurrentRow(0);click(w.next);capture("account")
    w.user.setText("bruno");w.pw.setText("dummytest");w.again.setText("mismatch");click(w.next)
    assert w.steps.currentIndex()==2 and "coincidem" in w.notice.text()
    w.again.setText("dummytest");click(w.next)
    assert w.steps.currentIndex()==3 and not w.next.isEnabled()
    w.consent.setChecked(True);w.confirm.setText("yes");assert not w.next.isEnabled()
    w.confirm.setText(d["confirm"]);assert w.next.isEnabled()
    w.back.click();app.processEvents();w.next.click();app.processEvents()
    assert not w.confirm.text() and not w.consent.isChecked() and not w.next.isEnabled()
    capture("review")
    w.consent.setChecked(True);w.confirm.setText(d["confirm"]);click(w.next)
    assert w.steps.currentIndex()==4 and w.submitted["device"]=="/dev/vda" and not w.pw.text() and not w.again.text()
    assert not w.next.isEnabled()
    capture("progress");w.busy=False;w.close()
    print("VETRA_INSTALLER_WIZARD_OK (fixture-only, no disk access)")

if __name__=="__main__":
    if "--wizard" in sys.argv:wizard()
    else:unittest.main()

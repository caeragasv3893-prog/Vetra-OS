"""Nonblocking bridge from native Qt to the login's GLib/MPRIS bus."""
import json, os, sys, tempfile
from pathlib import Path
from PyQt6.QtCore import QObject, QProcess, QTimer, QSize, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QImage

class Link(QObject):
    message=pyqtSignal(dict)
    def __init__(self,parent,mode):
        super().__init__(parent);self.mode=mode;self.proc=None;self.last=None
    def start(self):
        if self.proc:return
        p=QProcess(self);self.proc=p
        p.setProgram("/usr/bin/python3");p.setArguments(["-I",str(Path(__file__).with_name("music_bus.py")),self.mode])
        p.setStandardErrorFile(os.devnull)
        p.readyReadStandardOutput.connect(lambda:self.drain(p))
        p.started.connect(lambda:self.write(self.last) if self.last and self.proc is p else None)
        p.finished.connect(lambda *_:self.gone(p))
        p.errorOccurred.connect(lambda *_:self.gone(p) if p.state()==QProcess.ProcessState.NotRunning else None)
        p.start()
    def drain(self,p):
        while p.canReadLine():
            row=bytes(p.readLine(131072))
            if self.proc is not p:continue
            try:
                o=json.loads(row)
                if isinstance(o,dict):self.message.emit(o)
            except ValueError:pass
    def gone(self,p):
        if self.proc is p:
            self.proc=None
            if self.mode=="follow":self.message.emit({"track":{}})
        p.deleteLater()
    def write(self,o):
        if self.mode=="export":self.last=o
        if o and self.proc and self.proc.state()==QProcess.ProcessState.Running:
            self.proc.write(json.dumps(o,separators=(",",":")).encode("ascii")+b"\n")
    def stop(self):
        p,self.proc=self.proc,None;self.last=None
        if p:p.closeWriteChannel();p.terminate()

def publish(win,player,queue,load):
    """Export actual state & transport. The helper exits when this player's pipe closes."""
    from PyQt6.QtMultimedia import QMediaPlayer,QMediaMetaData
    link=Link(win,"export");tmp=tempfile.TemporaryDirectory(prefix="vetra-cover-")
    cache=[None,""];last=[None];PS=QMediaPlayer.PlaybackState
    refresh=QTimer(win);refresh.setSingleShot(True)
    def state():
        item=queue.currentItem();idx=queue.currentRow();meta=player.metaData()
        artwork=meta.value(QMediaMetaData.Key.CoverArtImage);signature=artwork.cacheKey() if isinstance(artwork,QImage) and not artwork.isNull() else None
        if signature!=cache[0]:
            old=cache[1];cache[:]=[signature,""]
            if signature is not None:
                dest=Path(tmp.name)/("art-%d.png"%signature)
                if artwork.scaled(QSize(192,192),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation).save(str(dest)):cache[1]=str(dest)
            if old:Path(old).unlink(missing_ok=True)
        status={PS.PlayingState:"Playing",PS.PausedState:"Paused"}.get(player.playbackState(),"Stopped")
        data={"status":status,"id":"/org/vetra/Multimedia/track/"+str(idx) if item else "",
              "title":(meta.stringValue(QMediaMetaData.Key.Title) or (Path(item.data(Qt.ItemDataRole.UserRole)).stem if item else ""))[:500],
              "artist":meta.stringValue(QMediaMetaData.Key.ContributingArtist)[:500],
              "art":QUrl.fromLocalFile(cache[1]).toString() if cache[1] else "",
              "length":player.duration()*1000,"prev":idx>0,"next":0<=idx<queue.count()-1}
        if data!=last[0]:last[0]=data;link.write({**data,"position":player.position()*1000})
    refresh.timeout.connect(state)
    for signal in (player.playbackStateChanged,player.metaDataChanged,player.durationChanged,player.sourceChanged,
                   queue.currentRowChanged,queue.model().rowsInserted,queue.model().rowsRemoved):
        signal.connect(lambda *_:refresh.start(0))
    def accept(o):
        method=o.get("method")
        if method=="Previous":load(queue.currentRow()-1)
        elif method=="Next":load(queue.currentRow()+1)
        elif method=="Stop":player.stop()
        elif method=="Pause" or (method=="PlayPause" and player.playbackState()==PS.PlayingState):player.pause()
        elif method in ("Play","PlayPause") and queue.currentItem():player.play()
    link.message.connect(accept);link.start();state()
    return link,tmp

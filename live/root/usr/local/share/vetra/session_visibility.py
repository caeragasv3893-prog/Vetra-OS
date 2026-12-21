"""Notification privacy across the session's VT, logind and the screen locker."""
import os
from pathlib import Path
from PyQt6.QtCore import QObject,pyqtSlot
from PyQt6.QtDBus import QDBus,QDBusConnection,QDBusMessage

class Visibility(QObject):
    def __init__(self,parent):
        super().__init__(parent)
        self.vt=os.getenv("XDG_VTNR",""); self.inactive=self.locked=self.saver=False
        self.system=QDBusConnection.systemBus(); self.session=QDBusConnection.sessionBus()
        def query(bus,dest,path,iface,method,args=()):
            if not bus.isConnected(): return None
            m=QDBusMessage.createMethodCall(dest,path,iface,method); m.setArguments(list(args))
            r=bus.call(m,QDBus.CallMode.Block,270)
            if r.type()==QDBusMessage.MessageType.ReplyMessage and r.arguments(): return r.arguments()[0]
        dest="org.freedesktop.login1"; props="org.freedesktop.DBus.Properties"; iface=dest+".Session"
        sid=os.getenv("XDG_SESSION_ID","")
        path=query(self.system,dest,"/org/freedesktop/login1",dest+".Manager","GetSession",[sid]) if sid else None
        if hasattr(path,"path"): path=path.path()
        if path:
            self.system.connect(dest,str(path),props,"PropertiesChanged",self.updateSession)
            self.inactive=query(self.system,dest,str(path),props,"Get",[iface,"Active"]) is False
            self.locked=query(self.system,dest,str(path),props,"Get",[iface,"LockedHint"]) is True
        dest="org.freedesktop.ScreenSaver"; path="/org/freedesktop/ScreenSaver"
        self.session.connect(dest,path,dest,"ActiveChanged",self.updateSaver)
        # Do not activate a screen saver purely to query its initial state.
        if self.session.isConnected() and self.session.interface().isServiceRegistered(dest).value():
            self.saver=bool(query(self.session,dest,path,dest,"GetActive"))
    @pyqtSlot(str,'QVariantMap','QStringList')
    def updateSession(self,iface,values,invalid):
        if iface!="org.freedesktop.login1.Session": return
        if "Active" in values: self.inactive=not bool(values["Active"])
        if "LockedHint" in values: self.locked=bool(values["LockedHint"])
    @pyqtSlot(bool)
    def updateSaver(self,active): self.saver=active
    def obscured(self):
        if self.inactive or self.locked or self.saver: return True
        if self.vt.isdecimal():
            try: return Path("/sys/class/tty/tty0/active").read_text().strip()!="tty"+self.vt
            except OSError: pass
        return False

"""Decide whether notification text may appear; never lock/unlock or authenticate."""
import os
from pathlib import Path
from PyQt6.QtCore import QObject,QTimer,pyqtSignal,pyqtSlot
from PyQt6.QtDBus import (QDBusConnection,QDBusMessage,QDBusPendingCallWatcher,QDBusPendingReply,
                           QDBusServiceWatcher,QDBusVariant)
LOGIN="org.freedesktop.login1"
SESSION=LOGIN+".Session"
SAVER="org.freedesktop.ScreenSaver"
PROPS="org.freedesktop.DBus.Properties"
DBUS="org.freedesktop.DBus"
MANAGER="/org/freedesktop/login1"
SCREEN="/org/freedesktop/ScreenSaver"

def exact_bool(value):
    while isinstance(value,QDBusVariant):value=value.variant()
    return value if type(value) is bool else None

def hidden(installed,active,locked,saver,vt,buses_ok=True):
    # For an installed session, silence is never evidence that showing text is safe.
    if active is False or locked is True or saver is True or vt is False:return True
    return bool(installed and (active is not True or locked is not False or
                               saver is not False or vt is None or not buses_ok))

class Visibility(QObject):
    changed=pyqtSignal()
    def __init__(self,parent,*,installed=None):
        super().__init__(parent)
        self.installed=bool(installed) if installed is not None else any(Path(p).is_file() for p in ("/etc/vetra/installed","/etc/vetra-installed"))
        self.vt=os.getenv("XDG_VTNR","");self.sid=os.getenv("XDG_SESSION_ID","")
        self.active=self.locked=self.saver=None
        self.saver_seen=False  # Once seen, a disappearing locker is never an unlock.
        self.system=QDBusConnection.systemBus();self.session=QDBusConnection.sessionBus()
        self._lp=self._sp=0;self._path="";self._await={};self._last=None;self._polls=0
        self._locking=False;self._observed=False;self._system_up=self.system.isConnected();self._session_up=self.session.isConnected()
        self.log_owner=QDBusServiceWatcher(LOGIN,self.system,QDBusServiceWatcher.WatchModeFlag.WatchForOwnerChange,self)
        self.saver_owner=QDBusServiceWatcher(SAVER,self.session,QDBusServiceWatcher.WatchModeFlag.WatchForOwnerChange,self)
        self.log_owner.serviceOwnerChanged.connect(self._log_owner)
        self.saver_owner.serviceOwnerChanged.connect(self._saver_owner)
        self.session.connect(SAVER,SCREEN,SAVER,"ActiveChanged",self.updateSaver)
        # One non-blocking read on startup. No screensaver is activated just to query its state.
        self._refresh_log();self._refresh_saver()
        self.timer=QTimer(self);self.timer.timeout.connect(self._watch);self.timer.start(850)
    def _ask(self,bus,dest,path,iface,method,args,callback):
        if not bus.isConnected():return
        msg=QDBusMessage.createMethodCall(dest,path,iface,method);msg.setArguments(args);msg.setAutoStartService(False)
        watcher=QDBusPendingCallWatcher(bus.asyncCall(msg,450),self);self._await[watcher]=callback
        def ready(*_):
            cb=self._await.pop(watcher,None)
            if cb is None:return
            reply=QDBusPendingReply(watcher).reply()
            values=reply.arguments() if reply.type()==QDBusMessage.MessageType.ReplyMessage else []
            watcher.deleteLater();cb(values[0] if values else None)
        watcher.finished.connect(ready)
        if watcher.isFinished():QTimer.singleShot(0,ready)
    def _emit(self,force=False):
        if self._locking:
            if self.locked is True or self.saver is True or self.active is False:self._observed=True
            if self._observed and self.active is True and self.locked is False and self.saver is False:
                self._locking=self._observed=False
        now=self.obscured()
        if force or self._last!=now:
            self._last=now;self.changed.emit()
    def _set_path(self,path):
        if self._path==path:return
        if self._path:
            self.system.disconnect(LOGIN,self._path,PROPS,"PropertiesChanged",self.updateSession)
            self.system.disconnect(LOGIN,self._path,SESSION,"Lock",self.requested)
        self._path=path
        if path:
            self.system.connect(LOGIN,path,PROPS,"PropertiesChanged",self.updateSession)
            self.system.connect(LOGIN,path,SESSION,"Lock",self.requested)
    def _refresh_log(self):
        self._lp+=1;epoch=self._lp
        def resolve(sid):
            if epoch!=self._lp or not isinstance(sid,str) or not sid:return
            self._ask(self.system,LOGIN,MANAGER,LOGIN+".Manager","GetSession",[sid],resolved)
        def resolved(path):
            if epoch!=self._lp:return
            if hasattr(path,"path"):path=path.path()
            if isinstance(path,str) and path.startswith(MANAGER+"/session/") and path.rsplit("/",1)[-1] not in ("self","auto"):
                self._set_path(path);snapshot(path)
        def snapshot(path):
            for prop,field in (("Active","active"),("LockedHint","locked")):
                def got(value,field=field):
                    if epoch==self._lp:setattr(self,field,exact_bool(value));self._emit()
                self._ask(self.system,LOGIN,path,PROPS,"Get",[SESSION,prop],got)
        if self._path:snapshot(self._path)
        elif self.sid:resolve(self.sid)
        else:
            # Signals are emitted on the real session object, never on this convenience alias.
            self._ask(self.system,LOGIN,MANAGER+"/session/self",PROPS,"Get",[SESSION,"Id"],resolve)
    def _refresh_saver(self):
        self._sp+=1;epoch=self._sp
        def presence(value):
            if epoch!=self._sp:return
            status=exact_bool(value)
            if status is not True:
                self.saver=None
                if status is False and not self.saver_seen:
                    if not self.installed:self.saver=False
                    else:
                        # The installed local QEMU/KVM seat starts a real locker.
                        # Only the explicitly unsupported VirtualBox case can lack one
                        # and still be visible. Trust systemd, not caller-provided DMI/env.
                        def platform(value):
                            if epoch!=self._sp or self.saver_seen:return
                            while isinstance(value,QDBusVariant):value=value.variant()
                            self.saver=False if value=="oracle" else None
                            self._emit()
                        self._ask(self.system,"org.freedesktop.systemd1","/org/freedesktop/systemd1",PROPS,
                                  "Get",["org.freedesktop.systemd1.Manager","Virtualization"],platform)
                self._emit();return
            self.saver_seen=True
            def got(active):
                if epoch==self._sp:self.saver=exact_bool(active);self._emit()
            self._ask(self.session,SAVER,SCREEN,SAVER,"GetActive",[],got)
        self._ask(self.session,DBUS,"/org/freedesktop/DBus",DBUS,"NameHasOwner",[SAVER],presence)
    @pyqtSlot(str,str,str)
    def _log_owner(self,service,old,new):
        self._lp+=1;self._set_path("");self.active=self.locked=None;self._emit(True)
        if new:self._refresh_log()
    @pyqtSlot(str,str,str)
    def _saver_owner(self,service,old,new):
        if old or new:self.saver_seen=True
        self._sp+=1;self.saver=None;self._emit(True)
        self._refresh_saver()
    @pyqtSlot(str,'QVariantMap','QStringList')
    def updateSession(self,iface,values,invalid):
        if iface!=SESSION or not (set(values)|set(invalid))&{"Active","LockedHint"}:return
        self._lp+=1
        for key,field in (("Active","active"),("LockedHint","locked")):
            if key in invalid:setattr(self,field,None)
            elif key in values:setattr(self,field,exact_bool(values[key]))
        self._emit(True)
        if self.active is None or self.locked is None:self._refresh_log()
    @pyqtSlot()
    def requested(self):
        # A request hides previews immediately, but never proves the locker worked;
        # do not treat an Unlock request alone as a successful authenticated resume.
        self._locking=True;self._observed=False;self._emit(True)
    @pyqtSlot(bool)
    def updateSaver(self,active):
        self._sp+=1;self.saver=exact_bool(active);self.saver_seen=True;self._emit(True)
    def _vt_match(self):
        if not self.vt:return True  # A session without a VT still needs positive logind evidence.
        if not self.vt.isdecimal():return None
        try:
            actual=Path("/sys/class/tty/tty0/active").read_text().strip()
            return actual=="tty"+self.vt if actual.startswith("tty") and actual[3:].isdecimal() else None
        except OSError:return None
    def _watch(self):
        # Catch VT-only moves and broken bus connections even if no signal could be delivered.
        self._polls+=1
        up=self.system.isConnected();ss=self.session.isConnected()
        if up!=self._system_up:
            self._system_up=up;self._lp+=1;self._set_path("");self.active=self.locked=None
            if up:self._refresh_log()
        if ss!=self._session_up:
            self._session_up=ss;self._sp+=1;self.saver=None
            if ss:self._refresh_saver()
        self._emit()
        if self._polls%4==0:
            if self.active is None or self.locked is None:self._refresh_log()
            if self.saver is None:self._refresh_saver()
    def obscured(self):
        return self._locking or hidden(self.installed,self.active,self.locked,self.saver,self._vt_match(),
                      self.system.isConnected() and self.session.isConnected())

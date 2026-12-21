"""Non-privileged adapters for native Settings. No stored secrets or shell commands.

NetworkManager/BlueZ use the system's normal D-Bus policy. The UI sends one JSON
request through a private pipe; credentials never become command arguments.
"""
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import time

class DeviceError(Exception):
    pass

def call(*args,timeout=4):
    try:
        p=subprocess.run(args,capture_output=True,text=True,timeout=timeout,
                         env={**os.environ,"LC_ALL":"C","NO_COLOR":"1"})
    except (OSError,subprocess.TimeoutExpired):
        raise DeviceError("Serviço indisponível ou sem resposta.") from None
    if p.returncode:
        raise DeviceError("O serviço recusou o pedido. Verifica as permissões e o dispositivo.")
    return p.stdout

def optional(*args):
    try: return call(*args)
    except DeviceError: return ""

def displays(text):
    out={}; d=None
    for line in text.splitlines():
        if line and not line[0].isspace():
            m=re.match(r"^(\S+) connected(?: primary)? (\d+x\d+)[+-]\d+[+-]\d+",line)
            d={"current":None,"rate":None,"modes":[]} if m else None
            if d is not None: out[m[1]]=d
        elif d is not None:
            m=re.match(r"^\s+(\d+x\d+(?:i)?)\s+(.+)$",line)
            if not m: continue
            d["modes"].append(m[1])
            for rate in m[2].split():
                if "*" in rate:
                    d["current"]=m[1]; d["rate"]=rate.replace("*","").replace("+","")
    return out

def guard(output,mode,seconds=15,stdin=None,signal=None):
    """Owns the rollback, surviving UI close/crash (EOF = revert)."""
    inp=sys.stdin if stdin is None else stdin
    announce=signal if signal is not None else lambda:print("ready",flush=True)
    old=displays(call("xrandr","--query")).get(output)
    if not old or not old["current"] or mode not in old["modes"]: raise DeviceError("Modo indisponível.")
    if mode==old["current"]: return "unchanged"
    call("xrandr","--output",output,"--mode",mode)
    keep=False
    try:
        if displays(call("xrandr","--query")).get(output,{}).get("current")!=mode:
            raise DeviceError("Não foi possível aplicar a resolução.")
        announce()
        readable,_,_=select.select([inp],[],[],seconds)
        requested=bool(readable and inp.readline().strip()=="keep")
        # A virtual monitor can resize or disappear while the question is open.
        if requested:
            if displays(call("xrandr","--query")).get(output,{}).get("current")!=mode:
                raise DeviceError("O ecrã mudou durante a confirmação.")
            keep=True
        return "kept" if keep else "restored"
    finally:
        if not keep:
            d=displays(call("xrandr","--query")).get(output,{})
            if d.get("current")==mode:
                cmd=["xrandr","--output",output,"--mode",old["current"]]
                if old["rate"]: cmd+=["--rate",old["rate"]]
                call(*cmd)
                d=displays(call("xrandr","--query")).get(output,{})
            if d.get("current")!=old["current"] or (old["rate"] and old["rate"]!=d.get("rate")):
                raise DeviceError("Não foi possível confirmar a reposição do modo anterior.")

def ap_mode(flags,wpa,rsn):
    auth=wpa|rsn
    if auth&(0x200|0x2000): return "enterprise"
    if auth&0x400: return "sae"
    if auth&0x100: return "wpa-psk"
    if auth&(0x800|0x1000): return "owe"
    if flags&1 or auth: return "unsupported"
    return "open"

class NM:
    svc="org.freedesktop.NetworkManager"
    props="org.freedesktop.DBus.Properties"
    def __init__(self):
        import dbus
        self.db=dbus
        self.bus=dbus.SystemBus(private=True)
        self.root=self.bus.get_object(self.svc,"/org/freedesktop/NetworkManager")
        self.manager=dbus.Interface(self.root,self.svc)
    def obj(self,path): return self.bus.get_object(self.svc,path)
    def prop(self,obj,iface,key): return self.db.Interface(obj,self.props).Get(iface,key,timeout=4)
    def all(self,path,iface):
        return self.db.Interface(self.obj(path),self.props).GetAll(iface,timeout=4)
    def wifi(self,scan=False):
        result={"devices":[],"aps":[],"radio":bool(self.prop(self.root,self.svc,"WirelessEnabled")),
                "switchable":bool(self.prop(self.root,self.svc,"WirelessHardwareEnabled"))}
        for path in self.manager.GetDevices(timeout=4):
            info=self.all(path,self.svc+".Device"); ty=int(info["DeviceType"])
            if ty not in (1,2): continue
            result["devices"].append({"iface":str(info["Interface"]),"wifi":ty==2,"state":int(info["State"])})
            if ty!=2 or not result["radio"] or int(info["State"])<30: continue
            wireless=self.svc+".Device.Wireless"; obj=self.obj(path); api=self.db.Interface(obj,wireless)
            if scan:
                last=self.prop(obj,wireless,"LastScan")
                api.RequestScan(self.db.Dictionary({},signature="sv"),timeout=5)
                end=time.monotonic()+6
                while time.monotonic()<end and self.prop(obj,wireless,"LastScan")==last: time.sleep(.2)
            active=self.prop(obj,wireless,"ActiveAccessPoint")
            for ap in api.GetAllAccessPoints(timeout=4):
                try: v=self.all(ap,self.svc+".AccessPoint")
                except self.db.DBusException: continue # disappeared during scan
                raw=bytes(v["Ssid"])
                if not raw: continue
                result["aps"].append({"path":str(ap),"device":str(path),"ssid":raw.decode(errors="replace"),
                   "raw":raw.hex(),"strength":int(v["Strength"]),"active":str(active)==str(ap),
                   "mode":ap_mode(int(v["Flags"]),int(v["WpaFlags"]),int(v["RsnFlags"]))})
        return result
    def connect(self,p):
        # Re-read AP identity & security. Never activate an unrelated stale list entry.
        ap=next((x for x in self.wifi()["aps"] if x["path"]==p["path"] and x["device"]==p["device"]
                 and x["raw"]==p["raw"] and x["mode"]==p["mode"]),None)
        if not ap or ap["mode"] not in ("open","owe","sae","wpa-psk"):
            raise DeviceError("Rede alterada, empresarial ou não suportada. Atualiza a lista.")
        d=self.db; raw=bytes.fromhex(ap["raw"])
        conn={"connection":{"type":"802-11-wireless","id":ap["ssid"],"autoconnect":d.Boolean(False)},
              "802-11-wireless":{"ssid":d.ByteArray(raw),"mode":"infrastructure"}}
        if ap["mode"]!="open":
            sec={"key-mgmt":ap["mode"]}
            if ap["mode"]!="owe":
                if not p.get("secret"): raise DeviceError("Introduz a palavra-passe desta rede.")
                sec.update({"psk":p["secret"]})
            conn["802-11-wireless-security"]=sec
        _,active,_=self.manager.AddAndActivateConnection2(d.Dictionary(conn,signature="sa{sv}"),
            d.ObjectPath(ap["device"]),d.ObjectPath(ap["path"]),d.Dictionary({"persist":"volatile"},signature="sv"),timeout=10)
        obj=self.obj(active)
        for _ in range(70):
            state=int(self.prop(obj,self.svc+".Connection.Active","State"))
            if state==2:return True
            if state in (3,4):break
            time.sleep(.4)
        raise DeviceError("Ligação não confirmada. Verifica a rede e a palavra-passe.")
    def radio(self,on):
        self.db.Interface(self.root,self.props).Set(self.svc,"WirelessEnabled",self.db.Boolean(on),timeout=7)

class BlueDevices:
    """One temporary BlueZ client; discovery sessions and commands stay on this bus."""
    def __init__(self):
        import dbus
        self.bus=dbus.SystemBus(private=True);self.db=dbus
        self.manager=self.iface("/","org.freedesktop.DBus.ObjectManager")
    def iface(self,path,name):
        return self.db.Interface(self.bus.get_object("org.bluez",path),name)
    def read(self,discoveries=None):
        objs=self.manager.GetManagedObjects(timeout=4)
        adapters=[];devices=[]
        for path,ifaces in objs.items():
            a=ifaces.get("org.bluez.Adapter1")
            if a is not None:
                adapters.append({"path":str(path),"name":str(a.get("Alias","Bluetooth")),"powered":bool(a["Powered"])})
            d=ifaces.get("org.bluez.Device1")
            if d is None:continue
            adapter=str(d.get("Adapter",""));paired=bool(d.get("Paired"));connected=bool(d.get("Connected"))
            # Never present the stale cache as a list of newly discovered devices.
            if not (paired or connected or (discoveries==adapter and d.get("RSSI") is not None)):continue
            devices.append({"adapter":adapter,"path":str(path),"name":str(d.get("Alias") or d.get("Name") or "Dispositivo"),
                            "paired":paired,"connected":connected,"blocked":bool(d.get("Blocked"))})
        return {"adapters":adapters,"devices":devices}
    def adapter(self,path,need_power=True):
        a=next((x for x in self.read()["adapters"] if x["path"]==path),None)
        if not a or (need_power and not a["powered"]):raise DeviceError("Adaptador indisponível.")
        return a
    def power(self,adapter,on):
        self.adapter(adapter,False)
        self.iface(adapter,"org.freedesktop.DBus.Properties").Set("org.bluez.Adapter1","Powered",self.db.Boolean(on),timeout=5)
        return True
    def scan(self,adapter):
        self.adapter(adapter)
        api=self.iface(adapter,"org.bluez.Adapter1")
        api.StartDiscovery(timeout=4)
        try:
            time.sleep(5)
            return self.read(discoveries=adapter)
        finally:
            # Release only this client's request, even if other apps are scanning.
            api.StopDiscovery(timeout=4)
    def link(self,adapter,path,on):
        self.adapter(adapter)
        d=next((r for r in self.read()["devices"] if r["path"]==path and r["adapter"]==adapter),None)
        if not d or not d["paired"] or d["blocked"]:
            raise DeviceError("O equipamento não está emparelhado ou já não está disponível.")
        if d["connected"]==on:return True
        dev=self.iface(path,"org.bluez.Device1")
        if on:dev.Connect(timeout=15)
        else:dev.Disconnect(timeout=10)
        props=self.iface(path,"org.freedesktop.DBus.Properties")
        for _ in range(12):
            if bool(props.Get("org.bluez.Device1","Connected",timeout=2))==on:return True
            time.sleep(.2)
        raise DeviceError("O Bluetooth ainda não confirmou a alteração. Atualiza o estado.")

def sinks():
    rows=json.loads(call("pactl","--format=json","list","sinks"))
    active=call("pactl","get-default-sink").strip() if rows else ""
    out=[]
    for v in rows:
        channels=[int(c["value_percent"].rstrip("%")) for c in v.get("volume",{}).values()
                  if re.fullmatch(r"\d+%",c.get("value_percent",""))]
        out.append({"name":v["name"],"title":v.get("description") or v["name"],"volume":round(sum(channels)/len(channels)) if channels else None,
                    "mute":bool(v.get("mute")),"default":v["name"]==active})
    return out

def supply(root=Path("/sys/class/power_supply")):
    def field(p,k):
        try:return (p/k).read_text().strip()
        except OSError:return ""
    out=[]
    for path in sorted(root.glob("*")):
        ty=field(path,"type");status=field(path,"status");cap=field(path,"capacity")
        if ty=="Battery" and field(path,"scope")!="Device":
            out.append({"name":path.name,"status":status,"percent":int(cap) if cap.isdecimal() else None})
    return out

def energy():
    # Physical backlight only; if unavailable the separate quick panel names its X11 adjustment.
    raw=optional("brightnessctl","-c","backlight","-m").strip().split(",")
    bright=(int(raw[3][:-1]) if len(raw)>=5 and re.fullmatch(r"\d+%",raw[3]) else None)
    profiles=[l.split(":",1)[0].strip(" *\t") for l in optional("powerprofilesctl","list").splitlines()
              if re.match(r'^\s*\*?\s*(balanced|performance|power-saver):',l)]
    return {"batteries":supply(),"brightness":bright,"profiles":profiles,
            "profile":optional("powerprofilesctl","get").strip() if profiles else ""}

def execute(action,p):
    if action=="display": return displays(call("xrandr","--query"))
    if action in ("net","scan"): return NM().wifi(action=="scan")
    if action=="radio": NM().radio(bool(p["on"]));return True
    if action=="connect": return NM().connect(p)
    if action=="bluetooth":return BlueDevices().read()
    if action=="bt-power":return BlueDevices().power(p["adapter"],bool(p["on"]))
    if action=="bt-scan":return BlueDevices().scan(p["adapter"])
    if action=="bt-link":return BlueDevices().link(p["adapter"],p["device"],bool(p["on"]))
    if action=="sound": return sinks()
    if action in ("default","volume","mute"):
        dev=p["device"]
        if dev not in [s["name"] for s in sinks()]:raise DeviceError("A saída já não está disponível.")
        if action=="default":call("pactl","set-default-sink",dev)
        elif action=="volume":call("pactl","set-sink-volume",dev,f"{max(0,min(100,int(p['value'])))}%")
        else:call("pactl","set-sink-mute",dev,"1" if p["on"] else "0")
        return True
    if action=="energy": return energy()
    if action=="brightness":call("brightnessctl","-c","backlight","set",f"{max(5,min(100,int(p['value'])))}%");return True
    if action=="profile":
        if p["name"] not in energy()["profiles"]:raise DeviceError("Perfil indisponível.")
        call("powerprofilesctl","set",p["name"]);return True
    raise DeviceError("Pedido desconhecido.")

def main():
    if len(sys.argv)==4 and sys.argv[1]=="display-guard":
        try: return 0 if guard(sys.argv[2],sys.argv[3]) in ("kept","unchanged") else 2
        except (OSError,DeviceError):return 3
    try:
        payload=json.load(sys.stdin)
        answer={"ok":True,"data":execute(sys.argv[1],payload)}
    except DeviceError as exc:
        answer={"ok":False,"error":str(exc)}
    except (Exception,):
        # Do not echo backend errors that might contain credentials or device identifiers.
        answer={"ok":False,"error":"O serviço está indisponível ou não autorizou o pedido."}
    print(json.dumps(answer))
    return 0

if __name__=="__main__":sys.exit(main())

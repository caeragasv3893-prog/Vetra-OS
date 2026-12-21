"""Nonprivileged LightDM seat options, outside the authentication conversation.

The GUI launches this immutable helper asynchronously. It cannot grant an
authorization: confirm + re-check the display manager's native policy.
"""
import json
import sys

LAYOUTS={"pt":"Português (Portugal)","us":"Inglês (EUA)","gb":"Inglês (Reino Unido)","br":"Português (Brasil)"}

def layouts(api):
    try:
        active=api.get_layout()
        key=active.get_name() if active else ""
        if not key:return "",{}
        available={}
        for layout in api.get_layouts() or []:
            name=layout.get_name()
            if isinstance(name,str) and len(name)<160 and (name in LAYOUTS or name==key):available[name]=layout
        return (key,available) if key in available else ("",{})
    except Exception:return "",{}

def allowed(api,action):
    try:return bool({"restart":api.get_can_restart,"shutdown":api.get_can_shutdown}[action]())
    except Exception:return False

def inspect(api):
    key,available=layouts(api)
    return {"ok":True,"current":key,"choices":[[k,LAYOUTS.get(k) or str(v.get_description() or k)[:72]] for k,v in available.items()],
            "power":[act for act in ("restart","shutdown") if allowed(api,act)]}

def run(api,args):
    if args==["inspect"]:return inspect(api)
    if len(args)!=2:return {"ok":False}
    mode,value=args
    if mode=="layout":
        _,available=layouts(api)
        if value not in available:return {"ok":False}
        try:
            api.set_layout(available[value])
            actual=api.get_layout()
            return {"ok":bool(actual and actual.get_name()==value)}
        except Exception:return {"ok":False}
    if mode=="power" and allowed(api,value):
        try:return {"ok":bool({"restart":api.restart,"shutdown":api.shutdown}[value]())}
        except Exception:return {"ok":False}
    return {"ok":False}

def main(args):
    try:
        import gi
        gi.require_version("LightDM","1")
        from gi.repository import LightDM
        result=run(LightDM,args)
    except Exception:result={"ok":False}
    print(json.dumps(result,ensure_ascii=True))
    return 0 if result["ok"] else 1

if __name__=="__main__":sys.exit(main(sys.argv[1:]))

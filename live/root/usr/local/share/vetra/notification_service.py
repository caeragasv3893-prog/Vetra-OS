"""Optional per-login freedesktop notification service; session bus activates it on demand."""
import sys
import sqlite3
from gi.repository import Gio, GLib
from inbox import local

IFACE="org.freedesktop.Notifications"
PATH="/org/freedesktop/Notifications"
XML="""<node><interface name="org.freedesktop.Notifications">
<method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/></method>
<method name="GetCapabilities"><arg type="as" direction="out"/></method>
<method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
<method name="CloseNotification"><arg type="u" direction="in"/></method>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
</interface></node>"""

def serve():
    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    book=local()
    # Unique names on a different bus may be recycled; never signal a previous login's sender.
    busid=bus.get_guid()+"/"
    def call(conn,sender,path,iface,method,args,inv):
        try:
            if method=="GetCapabilities": reply=GLib.Variant("(as)",(["body"],))
            elif method=="GetServerInformation": reply=GLib.Variant("(ssss)",("Vetra","Vetra OS","0.12","1.2"))
            elif method=="CloseNotification":
                book.dismiss(args.unpack()[0],busid+sender)
                reply=None
            else:
                # Read only advertised fields: image-data hints/actions never cause allocations, URLs or commands here.
                value=lambda i:args.get_child_value(i)
                hints=value(6); transient=hints.lookup_value("transient",GLib.VariantType.new("b"))
                mid=book.post(value(0).get_string() or "Aplicação",value(3).get_string(),value(4).get_string(),
                    busid+sender,value(1).get_uint32(),value(7).get_int32(),bool(transient and transient.get_boolean()))
                reply=GLib.Variant("(u)",(mid,))
            inv.return_value(reply)
        except KeyError: inv.return_dbus_error(IFACE+".InvalidId","Notificação inexistente ou fechada.")
        except (ValueError,TypeError,sqlite3.Error,OSError):
            inv.return_dbus_error(IFACE+".Failed","Não foi possível guardar a notificação.")
    info=Gio.DBusNodeInfo.new_for_xml(XML)
    bus.register_object(PATH,info.interfaces[0],call,None,None)
    loop=GLib.MainLoop()
    def tick():
        try:
            book.expire()
            for row in book.receipts():
                if row["owner"].startswith(busid):
                    bus.emit_signal(row["owner"][len(busid):],PATH,IFACE,"NotificationClosed",GLib.Variant("(uu)",(row["id"],row["reason"])))
        except (GLib.Error,sqlite3.Error): pass
        return True
    Gio.bus_own_name_on_connection(bus,IFACE,Gio.BusNameOwnerFlags.DO_NOT_QUEUE,None,lambda *_:loop.quit())
    GLib.timeout_add(350,tick)
    loop.run()

if __name__=="__main__": serve()

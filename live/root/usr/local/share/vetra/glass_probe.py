"""One-shot GPU capability check, isolated from the desktop's Qt event loop.
Creates a 1px offscreen GL surface; reads renderer capabilities, never pixels.
No new services/dependencies: QtGui and libGL already ship in Vetra.
"""
def accelerated():
    import ctypes as c
    from PyQt6.QtGui import QGuiApplication,QOpenGLContext,QOffscreenSurface
    app=QGuiApplication(["vetra-compositor-probe"])
    if app.platformName()!="xcb":return False
    ctx=QOpenGLContext()
    if not ctx.create():return False
    surface=QOffscreenSurface()
    surface.setFormat(ctx.format());surface.create()
    if not surface.isValid() or not ctx.makeCurrent(surface):return False
    gl=c.CDLL("libGL.so.1")
    gl.glGetString.argtypes=[c.c_uint];gl.glGetString.restype=c.c_char_p
    vendor=(gl.glGetString(0x1F00) or b"").lower()
    renderer=(gl.glGetString(0x1F01) or b"").lower()
    gl.glXGetCurrentContext.restype=c.c_void_p
    gl.glXGetCurrentDisplay.restype=c.c_void_p
    context=gl.glXGetCurrentContext();dpy=gl.glXGetCurrentDisplay()
    if not renderer or not context or not dpy:return False
    gl.glXIsDirect.argtypes=[c.c_void_p,c.c_void_p];gl.glXIsDirect.restype=c.c_int
    if not gl.glXIsDirect(dpy,context):return False
    if any(w in renderer for w in (b"softpipe",b"llvmpipe",b"software",b"swiftshader",b"swrast",b"lavapipe")):return False
    if vendor==b"nvidia corporation":return True
    # GLX_MESA_query_renderer: query the renderer bound to this actual context.
    x=c.CDLL("libX11.so.6");x.XDefaultScreen.argtypes=[c.c_void_p];x.XDefaultScreen.restype=c.c_int
    gl.glXQueryExtensionsString.argtypes=[c.c_void_p,c.c_int];gl.glXQueryExtensionsString.restype=c.c_char_p
    extensions=(gl.glXQueryExtensionsString(dpy,x.XDefaultScreen(dpy)) or b"").split()
    if b"GLX_MESA_query_renderer" not in extensions:return False
    gl.glXGetProcAddressARB.argtypes=[c.c_char_p];gl.glXGetProcAddressARB.restype=c.c_void_p
    addr=gl.glXGetProcAddressARB(b"glXQueryCurrentRendererIntegerMESA")
    if not addr:return False
    query=c.CFUNCTYPE(c.c_int,c.c_int,c.POINTER(c.c_uint))(addr)
    val=c.c_uint()
    return bool(query(0x8186,c.byref(val)) and val.value==1)

if __name__=="__main__":
    try:good=accelerated()
    except (ImportError,OSError,AttributeError,RuntimeError):good=False
    raise SystemExit(0 if good else 1)

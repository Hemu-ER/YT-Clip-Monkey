"""Stable launcher; validated source overlays can be replaced without EXE updates."""
import ctypes
import importlib.util
import sys
import webbrowser
from pathlib import Path
import portable_update

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    exec(compile(path.read_bytes(),str(path),"exec"),module.__dict__)
    return module

def main():
    # Prevent simultaneous launches from changing the update trial marker.
    mutex=None
    if sys.platform=="win32":
        k=ctypes.windll.kernel32
        k.CreateMutexW.restype=ctypes.c_void_p
        k.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
        mutex=k.CreateMutexW(None,False,"Local\\YTClipMonkeyPortableLauncher")
        if not mutex: return 1
        if k.GetLastError()==183:
            if "--background" not in sys.argv: webbrowser.open("http://127.0.0.1:17943/")
            return 0
    store=portable_update.installed_store()
    folder=store.boot() if store else None
    if folder:
        try:
            load("server",folder/"server.py")
            app=load("portable_app",folder/"portable_app.py")
        except Exception:
            store.rollback()
            sys.modules.pop("server",None);sys.modules.pop("portable_app",None)
            import portable_app as app
    else:
        import portable_app as app
    return app.main()

if __name__=="__main__":
    raise SystemExit(main())

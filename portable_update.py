"""Small, HTTPS-authenticated source updates for the frozen portable launcher.

Only the fixed repository and explicit payload files are accepted. No engine,
launcher, registry or user-data changes are performed by this mechanism.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import threading
from urllib.request import Request, urlopen

BASE = "https://raw.githubusercontent.com/Hemu-ER/YT-Clip-Monkey/main/"
FILES = ("server.py", "portable_app.py", "YT-Clip-Monkey.user.js", "portable-version.json")
LAUNCHER = 2
MAX_FILE = 1024 * 1024
LOCK = threading.RLock()

def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}", value):
        raise ValueError("Invalid update version")
    return tuple(map(int, value.split(".")))

def manifest(raw):
    obj = json.loads(raw)
    version(obj["version"])
    if type(obj["launcher_version"]) is not int or obj["launcher_version"] < 1:
        raise ValueError("Invalid launcher version")
    if set(obj["files"]) != set(FILES):
        raise ValueError("Unexpected update files")
    for name in FILES:
        item = obj["files"][name]
        if type(item["size"]) is not int or not 0 < item["size"] <= MAX_FILE or not re.fullmatch(r"[a-f0-9]{64}",item["sha256"]):
            raise ValueError("Invalid update file metadata")
    return obj

def fetch(name, limit):
    if name not in (*FILES, "portable-update.json"):
        raise ValueError("Unapproved file")
    req = Request(BASE+name, headers={"User-Agent":"YT-Clip-Monkey-Updater","Cache-Control":"no-cache"})
    with urlopen(req, timeout=10) as response:
        if response.geturl() != BASE+name:
            raise ValueError("Unexpected update redirect")
        data = response.read(limit+1)
    if len(data)>limit:
        raise ValueError("Update exceeds size limit")
    return data

def verify(data, metadata):
    if len(data)!=metadata["size"] or hashlib.sha256(data).hexdigest()!=metadata["sha256"]:
        raise ValueError("Update checksum mismatch")

def validate_payload(folder, meta):
    for name in FILES:
        file = folder/name
        if not file.is_file() or file.stat().st_size != meta["files"][name]["size"]:
            raise ValueError("Missing or invalid update file")
        data = file.read_bytes()
        verify(data, meta["files"][name])
        if name.endswith(".py"):
            compile(data, name, "exec")
    v = json.loads((folder/"portable-version.json").read_bytes())
    if v["version"] != meta["version"] or v["launcher_version"] != meta["launcher_version"] or v["api_version"] != 1:
        raise ValueError("Version metadata mismatch")
    source = (folder/"YT-Clip-Monkey.user.js").read_text(encoding="utf-8")
    if not re.search(r"^//\s*@version\s+"+re.escape(meta["version"])+r"\s*$",source,re.M):
        raise ValueError("Userscript version mismatch")

def make_manifest(root):
    meta = json.loads((root/"portable-version.json").read_bytes())
    obj = {"version":meta["version"],"launcher_version":meta["launcher_version"],"files":{}}
    for name in FILES:
        data = (root/name).read_bytes()
        obj["files"][name] = {"size":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    raw = json.dumps(obj,indent=2).encode()+b"\n"
    validate_payload(root,manifest(raw))
    return raw

def atomic_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".state-")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(obj,f);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)

class Store:
    def __init__(self, root, baseline, bundled=None):
        self.root=Path(root)/"data"/"updates"
        self.root.mkdir(parents=True,exist_ok=True)
        self.baseline=baseline
        self.bundled=Path(bundled) if bundled else None
        self.statefile=self.root/"state.json"

    def state(self):
        try:
            obj=json.loads(self.statefile.read_bytes())
            if not isinstance(obj,dict): return {}
            for key in ("active","previous","pending","trial","rejected"):
                if obj.get(key): version(obj[key])
            return obj
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            return {}
    def save(self,s):
        atomic_json(self.statefile,s)
    def enabled(self):
        return self.state().get("automatic",True) is not False
    def toggle(self):
        with LOCK:
            s=self.state();s["automatic"]=not self.enabled();self.save(s)
    def folder(self,v):
        version(v)
        return self.root/("v"+v)
    def valid(self,v):
        if not v or version(v)<=version(self.baseline):
            return None
        folder=self.folder(v)
        try:
            meta=manifest((folder/"manifest.json").read_bytes())
            if meta["version"]!=v or meta["launcher_version"]!=LAUNCHER:
                return None
            validate_payload(folder,meta)
            return folder
        except (OSError,ValueError,KeyError,TypeError,SyntaxError):
            return None

    def stage(self, current, reader=fetch):
        meta=manifest(reader("portable-update.json",65536))
        v=meta["version"]
        with LOCK:
            s=self.state()
            if version(v)<=version(current) or v==s.get("rejected"):
                return "current",current
            if meta["launcher_version"]!=LAUNCHER:
                return "full",v
            if version(v)<=version(s.get("pending") or current) and self.valid(s.get("pending")):
                return "ready",s["pending"]
            # Staging is isolated from both the active and prior versions.
            with tempfile.TemporaryDirectory(dir=self.root,prefix=".stage-") as tmp:
                tmp=Path(tmp)
                previous=self.valid(current) or self.bundled
                for name in FILES:
                    blob=None
                    if previous:
                        try:
                            local=(previous/name).read_bytes()
                            verify(local,meta["files"][name])
                            blob=local
                        except (OSError,ValueError): pass
                    if blob is None:
                        blob=reader(name,meta["files"][name]["size"])
                        verify(blob,meta["files"][name])
                    (tmp/name).write_bytes(blob)
                validate_payload(tmp,meta)
                (tmp/"manifest.json").write_text(json.dumps(meta),encoding="utf-8")
                dest=self.folder(v)
                if not self.valid(v):
                    if dest.exists(): shutil.rmtree(dest)
                    shutil.copytree(tmp,dest)
                s["pending"]=v;self.save(s)
            return "ready",v

    def boot(self):
        with LOCK:
            s=self.state()
            if s.get("trial"):
                # Previous process did not reach its ready checkpoint.
                s["rejected"]=s["trial"];s["active"]=s.get("previous")
                s["trial"]=None
            pending=s.pop("pending",None)
            if pending and pending!=s.get("rejected") and self.valid(pending):
                if not s.get("active") or version(pending)>version(s["active"]):
                    s["previous"]=s.get("active");s["active"]=pending;s["trial"]=pending
            active=self.valid(s.get("active"))
            if not active:
                s["active"]=s.get("previous") if self.valid(s.get("previous")) else None
                active=self.valid(s.get("active"));s["trial"]=None
            self.save(s)
            return active

    def ready(self):
        with LOCK:
            s=self.state();s["trial"]=None;self.save(s)

    def rollback(self):
        with LOCK:
            s=self.state();s["rejected"]=s.get("active");s["active"]=s.get("previous")
            s["previous"]=None;s["pending"]=None;s["trial"]=None;self.save(s)

def installed_store():
    if not getattr(sys,"frozen",False):
        return None
    base=json.loads((Path(sys._MEIPASS)/"portable-version.json").read_bytes())["version"]
    return Store(Path(sys.executable).resolve().parent,base,Path(sys._MEIPASS)/"baseline")

if __name__ == "__main__":
    root=Path(__file__).resolve().parent
    (root/"portable-update.json").write_bytes(make_manifest(root))

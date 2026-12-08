"""Release updater for a configured public GitHub repository. Python stdlib only."""
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import hashlib, io, json, os, re, shutil, socket, stat, sys, tempfile, zipfile
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parent
ASSET = "YT-Clip-Monkey-helper.zip"
MAX_BYTES = 10 * 1024 * 1024
CORE = ("server.py", "update_helper.py", "YT-Clip-Monkey.user.js", "README.txt", "version.json")
INSTALL = CORE + ("START.bat", "UPDATE.bat", "CONFIGURE.bat", "UPDATE_HELPER.bat", "release-config.json")
OWNER_REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def config(root=ROOT):
    path = root / "release-config.json"
    return read_json(path) if path.exists() else {"repository":"","greasyfork_url":"","check_on_start":True}

def version(text):
    m = re.fullmatch(r"v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", text)
    if not m: raise ValueError("Expected a stable X.Y.Z version")
    return tuple(map(int, m.groups()))

def valid_repo(repo):
    return bool(isinstance(repo,str) and OWNER_REPO.fullmatch(repo) and repo.split("/")[1] not in (".",".."))

def valid_greasyfork(url):
    p=urlsplit(url)
    return p.scheme=="https" and p.netloc=="greasyfork.org" and bool(re.fullmatch(r"/(?:[a-zA-Z-]+/)?scripts/\d+(?:-[^/?#]+)?/?",p.path)) and not p.query and not p.fragment

def configure(root=ROOT):
    c = config(root)
    print("Configure the public distribution repository (owner/repo). Leave blank to keep current.")
    repo = input(f"GitHub [{c.get('repository','')}]: ").strip() or c.get("repository","")
    if repo and not valid_repo(repo): raise ValueError("Invalid owner/repo")
    url = input(f"Greasy Fork script page [{c.get('greasyfork_url','')}]: ").strip() or c.get("greasyfork_url","")
    if url and not valid_greasyfork(url): raise ValueError("Expected https://greasyfork.org/.../scripts/<id>")
    c.update(repository=repo,greasyfork_url=url,check_on_start=True)
    tmp=root/"release-config.json.tmp"
    tmp.write_text(json.dumps(c,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    os.replace(tmp,root/"release-config.json")
    print("Saved distribution settings.")

def fetch(url,limit,kind):
    request=Request(url,headers={"User-Agent":"YT-Clip-Monkey-Updater/1","Accept":"application/vnd.github+json" if kind=="api" else "application/octet-stream"})
    with urlopen(request,timeout=5) as response:
        final=urlsplit(response.geturl())
        allowed=("api.github.com",) if kind=="api" else ("github.com","release-assets.githubusercontent.com","objects.githubusercontent.com")
        if final.scheme!="https" or final.hostname not in allowed:
            raise ValueError("Unexpected release download host")
        data=response.read(limit+1)
        if len(data)>limit: raise ValueError("Release response too large")
        return data

def latest(repo,current):
    if not valid_repo(repo): raise ValueError("Configure a valid GitHub repository")
    url=f"https://api.github.com/repos/{repo}/releases/latest"
    try: metadata=json.loads(fetch(url,MAX_BYTES,"api"))
    except HTTPError as e:
        if e.code==404: raise RuntimeError("No public stable release found (or repository does not exist)") from e
        raise
    if metadata.get("draft") or metadata.get("prerelease"): raise ValueError("Not a stable release")
    tag=metadata["tag_name"]
    if version(tag)<=version(current): return None
    assets=[a for a in metadata.get("assets",[]) if a.get("name")==ASSET and a.get("state")=="uploaded"]
    if len(assets)!=1: raise ValueError(f"Release must contain exactly one {ASSET}")
    asset=assets[0]
    digest=asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}",digest): raise ValueError("GitHub asset SHA-256 digest is missing")
    expected=f"https://github.com/{repo}/releases/download/{tag}/{ASSET}"
    if asset.get("browser_download_url","").lower()!=expected.lower(): raise ValueError("Unexpected asset URL")
    size=asset.get("size")
    if type(size) is not int or not 0<size<=MAX_BYTES: raise ValueError("Invalid asset size")
    return {"tag":tag,"url":expected,"digest":digest[7:].lower(),"size":size}

def check_archive(data, release):
    if len(data)!=release["size"] or hashlib.sha256(data).hexdigest()!=release["digest"]:
        raise ValueError("Release SHA-256 or size mismatch")
    files={}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries=z.infolist()
        if len(entries)!=len(INSTALL) or {i.filename for i in entries}!=set(INSTALL):
            raise ValueError("Unexpected, duplicate or missing archive files")
        if sum(i.file_size for i in entries)>MAX_BYTES: raise ValueError("Expanded release too large")
        for info in entries:
            mode=info.external_attr>>16
            if info.is_dir() or stat.S_ISLNK(mode) or info.file_size>MAX_BYTES:
                raise ValueError("Unsafe archive member")
            files[info.filename]=z.read(info)
        if sum(map(len,files.values()))>MAX_BYTES: raise ValueError("Expanded release too large")
    v=json.loads(files["version.json"])
    if version(v["version"])!=version(release["tag"]) or v.get("launcher_version")!=1 or v.get("api_version")!=1:
        raise ValueError("Release requires a new installer or has mismatched version")
    return {name:files[name] for name in CORE}

def running():
    try:
        with socket.create_connection(("127.0.0.1",17943),timeout=.5): return True
    except OSError: return False

@contextmanager
def locked(root):
    path=root/".update.lock"
    try: fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError: raise RuntimeError("Update lock exists. Close other helper windows; if interrupted, see README.")
    try:
        os.write(fd,str(os.getpid()).encode())
        yield
    finally:
        os.close(fd)
        path.unlink(missing_ok=True)

def apply_update(files, root=ROOT):
    if running(): raise RuntimeError("Close the helper before updating.")
    if (root/".update-recovery").exists(): raise RuntimeError("Restore the previous version before updating.")
    with locked(root):
        if running(): raise RuntimeError("Close the helper before updating.")
        with tempfile.TemporaryDirectory(prefix=".update-stage-",dir=root) as tmpdir:
            stage=Path(tmpdir)
            old={}
            for name in CORE:
                if name not in files: raise ValueError("Missing core file")
                target=root/name
                if not target.is_file() or target.is_symlink(): raise ValueError("Current installation missing a core file")
                old[name]=target.read_bytes()
                (stage/name).write_bytes(files[name])
            backup=root/".update-backup"
            backup.mkdir(exist_ok=True)
            for name,value in old.items(): (backup/name).write_bytes(value)
            installed=[]
            try:
                for name in CORE: # version.json last
                    os.replace(stage/name,root/name)
                    installed.append(name)
            except BaseException:
                try:
                    for name in reversed(installed):
                        temp=stage/(name+".rollback")
                        temp.write_bytes(old[name]); os.replace(temp,root/name)
                except BaseException:
                    (root/".update-recovery").write_text("Restore core files from .update-backup.",encoding="utf-8")
                    raise
                raise

def main():
    try:
        if "--configure" in sys.argv:
            configure();return 0
        c=config()
        startup="--startup" in sys.argv
        if not c.get("repository"):
            if not startup: print("No GitHub repository set. Run CONFIGURE.bat first.")
            return 0
        if startup and not c.get("check_on_start",True): return 0
        if running():
            print("Helper is already running. Close it before updating."); return 1
        current=read_json(ROOT/"version.json")["version"]
        rel=latest(c["repository"],current)
        if not rel:
            print(f"Helper {current}: up to date."); return 0
        print(f"Helper update available: {current} -> {rel['tag']}")
        if input("Install verified release? [y/N] ").strip().lower()!="y": return 0
        data=fetch(rel["url"],MAX_BYTES,"asset")
        files=check_archive(data,rel)
        apply_update(files)
        print("Update complete. Existing clips, pairing key, settings and environment preserved.")
        return 0
    except (Exception,KeyboardInterrupt) as e:
        print(f"Update skipped: {e}")
        # A network failure must not prevent the current installation starting.
        return 1

if __name__=="__main__": raise SystemExit(main())

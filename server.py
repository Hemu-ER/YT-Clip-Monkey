"""Loopback-only YouTube clip helper. Python 3.10+."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import html, json, os, re, secrets, shutil, subprocess, sys, threading, webbrowser
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "Clips"
OUT.mkdir(exist_ok=True)
PORT = 17943
TOKEN_PATH = ROOT / ".pairing-token"
LOCK = threading.RLock()
JOBS = {}
ID = re.compile(r"[A-Za-z0-9_-]{11}")
HOST = f"127.0.0.1:{PORT}"
VERSION = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))["version"]

def get_token():
    if not TOKEN_PATH.exists():
        TOKEN_PATH.write_text(secrets.token_urlsafe(32), encoding="ascii")
    return TOKEN_PATH.read_text(encoding="ascii").strip()

def ffmpeg_path():
    native = shutil.which("ffmpeg")
    if native:
        return native
    import imageio_ffmpeg
    name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    dest = ROOT / ".bin" / name
    if not dest.exists():
        dest.parent.mkdir(exist_ok=True)
        shutil.copy2(imageio_ffmpeg.get_ffmpeg_exe(), dest)
        if os.name != "nt":
            dest.chmod(0o755)
    return str(dest)

def runtime():
    for kind, minimum in (("deno", (2, 3)), ("node", (22, 0))):
        path = shutil.which(kind)
        if not path:
            continue
        try:
            result = subprocess.run([path, "--version"], capture_output=True, text=True,
                                    timeout=5, check=True)
            prefix = r"deno " if kind == "deno" else r"v"
            match = re.match(prefix + r"(\d+)\.(\d+)\.\d+", result.stdout.strip())
            if match and tuple(map(int, match.groups())) >= minimum:
                return f"{kind}:{path}"
        except (OSError, subprocess.SubprocessError):
            continue
    return None

def validate(data):
    if not isinstance(data, dict): raise ValueError("Invalid request")
    vid = data.get("video")
    if not isinstance(vid, str) or not ID.fullmatch(vid):
        raise ValueError("Invalid YouTube video ID")
    start, end = data.get("start"), data.get("end")
    if any(type(v) not in (int, float) or not (0 <= v <= 86400) for v in (start, end)):
        raise ValueError("Invalid timestamps")
    if not 0 <= start < end <= 86400 or end-start > 7200:
        raise ValueError("Range must be under 2 hours and end after start")
    quality = data.get("quality", "1080")
    if quality not in ("1080", "720", "480"):
        raise ValueError("Invalid resolution")
    start, end = round(start, 3), round(end, 3)
    if end <= start:
        raise ValueError("Clip is shorter than one millisecond")
    return vid, start, end, quality

def command(job, video, start, end, quality):
    # Fixed URL, argument list, no shell or user-supplied filesystem paths.
    stamp = f"{start:.3f}-{end:.3f}"
    template = f"%(title).100B [{video}]_{stamp}_{job}.%(ext)s"
    args = [sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist",
            "--no-mtime", "--windows-filenames", "--newline", "--no-colors",
            "--encoding", "utf-8", "--no-quiet", "--ffmpeg-location", ffmpeg_path(),
            "--format", f"bv*[ext=mp4][vcodec^=avc1][height<={quality}]+ba[ext=m4a]/b[ext=mp4][height<={quality}]",
            "--merge-output-format", "mp4", "--download-sections", f"*{start:.3f}-{end:.3f}",
            "--force-keyframes-at-cuts", "--paths", str(OUT),
            "--output", template, "--print", "after_move:filepath", "--no-simulate",
            "--progress", "--socket-timeout", "30", "--retries", "3"]
    js = runtime()
    if not js:
        raise RuntimeError("Install Deno >= 2.3 or Node.js >= 22 and restart START.bat.")
    args += ["--no-js-runtimes", "--js-runtimes", js]
    return args + ["--", f"https://www.youtube.com/watch?v={video}"]

def worker(job, spec):
    try:
        args = command(job, *spec)
        with LOCK:
            JOBS[job].update(state="running", message="Downloading / cutting...")
        with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, encoding="utf-8", errors="replace",
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"}) as proc:
            for line in proc.stdout:
                line = line.strip()
                if not line: continue
                try:
                    print(line, flush=True)
                except (OSError, UnicodeError):
                    pass
                with LOCK:
                    j = JOBS[job]
                    j["message"] = line[-350:]
                    if line.startswith(("ERROR:", "WARNING:")):
                        j["warning"] = line[-500:]
                    if JOBS[job].get("cancel"):
                        proc.terminate()
                        break
            rc = proc.wait()
        with LOCK:
            j = JOBS[job]
            files = [p for p in OUT.glob(f"*_{job}.mp4") if p.is_file() and p.stat().st_size > 0]
            if rc == 0 and files:
                j.update(state="done", message=files[0].name, filename=files[0].name)
            else:
                j.update(state="error", message=j.get("warning") or f"Download failed (code {rc}). Check the helper window.")
    except Exception as exc:
        with LOCK:
            JOBS[job].update(state="error", message=str(exc)[:500])

class Handler(BaseHTTPRequestHandler):
    timeout = 10
    def log_message(self, *_): pass
    def respond(self, code, value):
        raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def host_ok(self):
        if self.headers.get("Host") != HOST:
            self.respond(403, {"error":"Invalid host"})
            return False
        return True
    def authorized(self):
        if not self.host_ok(): return False
        if not secrets.compare_digest(self.headers.get("X-Clip-Token", "").encode("utf-8"), TOKEN.encode("utf-8")):
            self.respond(401, {"error":"Pairing key required"})
            return False
        return True
    def do_GET(self):
        if not self.host_ok(): return
        path = urlsplit(self.path)
        if path.path == "/install.user.js":
            raw = (ROOT / "YT-Clip-Monkey.user.js").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers(); self.wfile.write(raw); return
        if path.path == "/":
            # No cross-origin permission; token stays on the local-only setup page.
            try:
                from update_helper import config, valid_greasyfork
                url = config(ROOT).get("greasyfork_url", "")
                install_link = (f'<a href="{html.escape(url, quote=True)}">Greasy Fork에서 스크립트 설치·업데이트</a>'
                                if valid_greasyfork(url) else "")
            except Exception:
                install_link = ""
            body = f"""<!doctype html><meta charset=utf-8><title>YT Clip Monkey</title>
<style>body{{font:16px system-ui,sans-serif;background:#111827;color:#f8fafc;max-width:620px;margin:70px auto;padding:20px}}code{{display:block;background:#263346;padding:16px;overflow-wrap:anywhere;user-select:all}}p{{line-height:1.7}}a{{color:#93c5fd}}</style>
<h1>YT Clip Monkey</h1><p>로컬 다운로드 도우미가 실행 중이야.</p>
<p>{install_link}</p><p><a href="/install.user.js">로컬 사용자 스크립트 설치 (오프라인 대안)</a></p><h2>연결 키</h2><p>유튜브에서 처음 구간 저장을 누르면 아래 키를 입력해.</p><code>{html.escape(TOKEN)}</code>
<p>저장 폴더: <code>{html.escape(str(OUT))}</code></p><p>다운로드 도중에는 실행 창을 닫지 마.</p>"""
            raw = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers(); self.wfile.write(raw); return
        if not self.authorized(): return
        if path.path == "/health":
            self.respond(200, {"ok": True, "version":VERSION, "api_version":1}); return
        if path.path == "/job":
            job = parse_qs(path.query).get("id", [""])[0]
            with LOCK:
                result = dict(JOBS[job]) if job in JOBS else None
            self.respond(200 if result else 404, result or {"error":"Job not found"}); return
        self.respond(404, {"error":"Unknown endpoint"})
    def do_POST(self):
        if not self.authorized(): return
        if self.path != "/clip":
            self.respond(404, {"error":"Unknown endpoint"}); return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096: raise ValueError("Invalid request size")
            if self.headers.get_content_type() != "application/json": raise ValueError("JSON required")
            spec = validate(json.loads(self.rfile.read(size)))
        except (ValueError, TypeError, UnicodeError, RecursionError, TimeoutError) as exc:
            self.respond(400, {"error":str(exc)}); return
        with LOCK:
            if any(j["state"] in ("queued", "running") for j in JOBS.values()):
                self.respond(409, {"error":"Another clip is being saved. Wait for it to finish."}); return
            while len(JOBS) >= 50:
                del JOBS[next(iter(JOBS))]
            job = secrets.token_hex(5)
            JOBS[job] = {"state":"queued", "message":"Waiting..."}
        threading.Thread(target=worker, args=(job,spec), daemon=True).start()
        self.respond(202, {"id":job})

def main():
    global TOKEN
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if "--check-runtime" in sys.argv:
        return 0 if runtime() else 1
    first_start = not TOKEN_PATH.exists()
    TOKEN = get_token()
    if not runtime():
        print("Install Deno >= 2.3 or Node.js >= 22, then restart.", flush=True)
        return 1
    ffmpeg_path()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as exc:
        print(f"Could not start on {HOST}: {exc}"); return 1
    print(f"YT Clip Monkey running: http://{HOST}/\nOutput: {OUT}\nClose the window only after downloads finish.", flush=True)
    if (first_start or "--setup" in sys.argv) and "--no-browser" not in sys.argv:
        webbrowser.open(f"http://{HOST}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

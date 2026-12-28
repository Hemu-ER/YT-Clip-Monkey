"""Loopback-only YouTube clip helper. Python 3.10+."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import html, json, os, re, secrets, shutil, subprocess, sys, threading, webbrowser, tempfile, time, signal
from urllib.parse import urlsplit, parse_qs

PORTABLE = getattr(sys, "frozen", False)
ROOT = Path(sys.executable).resolve().parent if PORTABLE else Path(__file__).resolve().parent
ASSETS = Path(__file__).resolve().parent if PORTABLE else ROOT
DATA = ROOT / "data" if PORTABLE else ROOT
DATA.mkdir(exist_ok=True)
OUT = DATA / "Clips"
OUT.mkdir(exist_ok=True)
PORT = 17943
TOKEN_PATH = DATA / ".pairing-token"
LOCK = threading.RLock()
JOBS = {}
SHUTTING_DOWN = False
PROCESSES = {}
FORMATS = {}
PICK_LOCK = threading.Lock()
SETTINGS = DATA / "clip-settings.json"
ENCODER = None
MODES = ("auto", "fast", "precise")
QUALITIES = ("best", "4320", "2160", "1440", "1080", "720", "480", "360", "240", "144")
def output_folder():
    if SETTINGS.exists():
        return Path(json.loads(SETTINGS.read_text(encoding="utf-8"))["folder"])
    return OUT

def checked_folder(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 1024 or any(ord(c)<32 for c in value):
        raise ValueError("올바른 폴더 경로를 입력해.")
    path = Path(value.strip())
    if not path.is_absolute() or (os.name == "nt" and (str(path).startswith(chr(92)*2) or ":" in str(path)[2:])):
        raise ValueError("로컬 드라이브의 절대 경로만 지원해.")
    path = path.resolve(strict=True)
    if os.name=="nt" and str(path).startswith(chr(92)*2): raise ValueError("로컬 폴더만 지원해.")
    if not path.is_dir(): raise ValueError("저장 폴더가 존재하지 않아.")
    with tempfile.NamedTemporaryFile(dir=path, prefix=".ytclip-check-"): pass
    return path

def save_folder(value):
    path = checked_folder(value)
    with LOCK:
        tmp = SETTINGS.with_suffix(".tmp")
        tmp.write_text(json.dumps({"folder": str(path)}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, SETTINGS)
    return str(path)

def pick_folder():
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        folder = filedialog.askdirectory(initialdir=str(output_folder()), mustexist=True)
        return save_folder(folder) if folder else str(output_folder())
    finally:
        root.destroy()

def safe_name(value):
    if not isinstance(value,str) or len(value)>240: raise ValueError("파일 이름이 너무 길거나 잘못됐어.")
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    if value.lower().endswith(".mp4"): value=value[:-4].rstrip(" .")
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)",value,re.I): value="_"+value
    return value[:100].rstrip(" .")

def publish_file(source, out, name):
    # Reserve without overwrite; move only a completed file on the same volume.
    for i in range(1,10000):
        dest=out/(name+("" if i==1 else f" ({i})")+".mp4")
        try: fd=os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
        except FileExistsError: continue
        os.close(fd)
        try: os.replace(source,dest)
        except BaseException:
            dest.unlink(missing_ok=True)
            raise
        return dest
    raise RuntimeError("같은 이름의 파일이 너무 많아.")

def console_flags():
    return subprocess.CREATE_NO_WINDOW if PORTABLE and os.name == "nt" else 0

def base_args():
    js=runtime()
    if not js: raise RuntimeError("Install Deno >= 2.3 or Node.js >= 22 and restart START.bat.")
    engine = [str(ROOT / "bin" / "yt-dlp.exe")] if PORTABLE else [sys.executable,"-m","yt_dlp"]
    if PORTABLE and not Path(engine[0]).is_file(): raise RuntimeError("Missing bundled yt-dlp.exe.")
    return engine+["--ignore-config","--no-playlist",
            "--no-js-runtimes","--js-runtimes",js,"--socket-timeout","15","--retries","1"]

def video_url(video):
    if not isinstance(video,str) or not ID.fullmatch(video): raise ValueError("Invalid video ID")
    return f"https://www.youtube.com/watch?v={video}"

def format_heights(info):
    return sorted({f["height"] for f in info.get("formats",[]) if
                   type(f.get("height")) is int and f["height"]>0 and
                   f.get("vcodec") not in (None,"none") and not f.get("has_drm") and
                   f.get("protocol") != "mhtml"},reverse=True)

def probe(video):
    url=video_url(video)
    with LOCK:
        cached=FORMATS.get(video)
        if cached and time.monotonic()-cached[0]<600: return cached[1]
    p=subprocess.run(base_args()+["--skip-download","--dump-single-json","--",url],
                     capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=40,creationflags=console_flags())
    if p.returncode: raise RuntimeError(p.stderr.strip()[-450:] or "화질 정보를 확인하지 못했어.")
    info=json.loads(p.stdout)
    heights=format_heights(info)
    if not heights: raise RuntimeError("다운로드 가능한 영상 화질이 없어.")
    data={"heights":heights,"title":str(info.get("title",""))[:160],
          "duration":info.get("duration"),"live":bool(info.get("is_live"))}
    with LOCK:
        if len(FORMATS)>=40: FORMATS.pop(next(iter(FORMATS)))
        FORMATS[video]=(time.monotonic(),data)
    return data

def choose_height(heights, preference):
    return max(heights) if preference=="best" else max((h for h in heights if h<=int(preference)),default=None)

ID = re.compile(r"[A-Za-z0-9_-]{11}")
HOST = f"127.0.0.1:{PORT}"
VERSION = json.loads((ASSETS / ("portable-version.json" if PORTABLE else "version.json")).read_text(encoding="utf-8"))["version"]

def get_token():
    if not TOKEN_PATH.exists():
        TOKEN_PATH.write_text(secrets.token_urlsafe(32), encoding="ascii")
    return TOKEN_PATH.read_text(encoding="ascii").strip()

def ffmpeg_path():
    if PORTABLE:
        path=ROOT / "bin" / "ffmpeg.exe"
        if not path.is_file() or not (path.parent / "ffprobe.exe").is_file(): raise RuntimeError("Missing bundled FFmpeg/FFprobe.")
        return str(path)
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
        path = str(ROOT / "bin" / "deno.exe") if PORTABLE and kind=="deno" and (ROOT / "bin" / "deno.exe").is_file() else (None if PORTABLE else shutil.which(kind))
        if not path:
            continue
        try:
            result = subprocess.run([path, "--version"], capture_output=True, text=True,
                                    timeout=5, check=True, creationflags=console_flags())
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
    if not isinstance(quality,str) or (quality!="best" and (not re.fullmatch(r"[1-9][0-9]{0,3}",quality) or int(quality)>8640)):
        raise ValueError("Invalid resolution")
    start, end = round(start, 3), round(end, 3)
    if end <= start:
        raise ValueError("Clip is shorter than one millisecond")
    return vid, start, end, quality

def options(data):
    mode, whole = data.get("mode", "auto"), data.get("whole", False)
    if not isinstance(mode, str) or mode not in MODES or type(whole) is not bool:
        raise ValueError("Invalid download mode")
    return mode, whole

def whole_confirmed(video, start, end, requested):
    if start != 0 or not requested:
        return False
    try:
        info = probe(video)
        duration = info.get("duration")
        # YouTube metadata can round to seconds; do not expand ordinary manual ranges.
        return not info.get("live") and type(duration) in (float, int) and abs(end-duration) <= 0.75
    except Exception:
        # Preserve section download if metadata is unavailable.
        return False

def ffprobe_path():
    if PORTABLE:
        return str(ROOT / "bin" / "ffprobe.exe")
    return shutil.which("ffprobe")

def inspect_media(path):
    exe = ffprobe_path()
    if not exe:
        return None
    result = subprocess.run([exe,"-v","error","-show_streams","-show_format","-of","json",str(path)],
        capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=25,creationflags=console_flags())
    if result.returncode:
        raise RuntimeError("영상 파일을 검사하지 못했어.")
    return json.loads(result.stdout)

def compatible(info):
    if not info:
        return False
    streams = info.get("streams", [])
    video = next((v for v in streams if v.get("codec_type") == "video" and not v.get("disposition",{}).get("attached_pic")), {})
    audio = next((v for v in streams if v.get("codec_type") == "audio"), None)
    return (video.get("codec_name") == "h264" and video.get("pix_fmt") == "yuv420p"
        and bool(video.get("width")) and bool(video.get("height"))
        and video["width"] % 2 == 0 and video["height"] % 2 == 0
        and (audio is None or audio.get("codec_name") == "aac"))

def encode_args(encoder="libx264"):
    codec = {
        "libx264": ["-preset","fast","-crf","18"],
        "h264_nvenc": ["-preset","p4","-rc","vbr","-cq","19"],
        "h264_qsv": ["-global_quality","19"],
        "h264_amf": ["-quality","balanced","-rc","cqp","-qp_i","19","-qp_p","19"],
    }[encoder]
    return ["-vf","pad=ceil(iw/2)*2:ceil(ih/2)*2","-c:v",encoder,*codec,
            "-pix_fmt","yuv420p","-c:a","aac","-b:a","192k"]

def select_encoder():
    global ENCODER
    if ENCODER is not None:
        return ENCODER
    # A listed encoder is not evidence that a GPU/driver can actually use it.
    # Probe a real tiny encode; cache only for the lifetime of this helper.
    for candidate in ("h264_nvenc","h264_qsv","h264_amf") if os.name == "nt" else ():
        try:
            result = subprocess.run([ffmpeg_path(),"-nostdin","-v","error","-f","lavfi","-i",
                "color=size=128x128:rate=30","-frames:v","3","-an",*encode_args(candidate),"-f","null","-"],
                capture_output=True,timeout=5,creationflags=console_flags())
            if result.returncode == 0:
                ENCODER = candidate
                return ENCODER
        except (OSError,subprocess.SubprocessError):
            pass
    ENCODER = "libx264"
    return ENCODER

def command(job, video, start, end, quality, stage=None, mode="auto", whole=False, encoder="libx264"):
    stage = stage or OUT
    cap = "" if quality == "best" else f"[height<={quality}]"
    args = base_args()+["--no-mtime","--windows-filenames","--newline","--no-colors",
        "--encoding","utf-8","--ffmpeg-location",ffmpeg_path(),
        "--format",f"bv{cap}+ba/b{cap}","--merge-output-format","mkv",
        "--format-sort","height,fps,vcodec:h264,acodec:aac"]
    if whole:
        # yt-dlp native HLS/DASH only: this does not parallelize FFmpeg or HTTP files.
        args += ["--concurrent-fragments","4"]
    else:
        args += ["--download-sections",f"*{start:.3f}-{end:.3f}"]
        output_args = ["-progress","pipe:1","-nostats","-f","matroska"]
        if mode != "fast":
            # Force precise cuts and produce the final codec on the first encode.
            # Explicit muxer also covers single-format WebM sources.
            args += ["--force-keyframes-at-cuts"]
            output_args += encode_args(encoder)
        args += ["--downloader-args","ffmpeg_o:"+" ".join(output_args)]
    return args+["--paths",str(stage),"--output","clip.%(ext)s",
        "--print","after_move:YTCLIP_HEIGHT=%(height)s","--progress","--no-simulate","--",video_url(video)]

def final_command(source, target, encoder=None):
    args = [ffmpeg_path(),"-nostdin","-hide_banner","-loglevel","warning","-progress","pipe:1","-nostats",
            "-i",str(source),"-map","0:v:0","-map","0:a:0?"]
    args += ["-c","copy"] if encoder is None else encode_args(encoder)
    return args+["-movflags","+faststart","-y",str(target)]

def terminate(proc):
    if proc.poll() is not None: return
    try:
        if os.name=="nt":
            subprocess.run(["taskkill","/PID",str(proc.pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8,creationflags=console_flags())
        else: os.killpg(proc.pid,signal.SIGKILL)
    except (OSError,subprocess.SubprocessError):
        pass
    if proc.poll() is None:
        try: proc.kill()
        except OSError: pass

def run_job(job,args,phase,duration=None):
    with LOCK:
        if JOBS[job].get("cancel"): raise InterruptedError()
        proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            text=True,encoding="utf-8",errors="replace",
            env={**os.environ,"PYTHONIOENCODING":"utf-8"},
            start_new_session=os.name!="nt",
            creationflags=(subprocess.CREATE_NEW_PROCESS_GROUP | console_flags()) if os.name=="nt" else 0)
        PROCESSES[job]=proc
        JOBS[job].update(state="running",phase=phase,message=phase,progress=None)
    warning=""
    try:
        for line in proc.stdout:
            line=line.strip()
            if not line: continue
            match=re.search(r"\[download\]\s+(\d+(?:\.\d+)?)%",line)
            if line.startswith(("ERROR:","WARNING:")): warning=line[-450:]
            with LOCK:
                JOBS[job]["message"]=line[-350:]
                if match: JOBS[job]["progress"]=min(100,float(match.group(1)))
                if line.startswith("YTCLIP_HEIGHT=") and line.split("=",1)[1].isdigit():
                    JOBS[job]["height"]=int(line.split("=",1)[1])
                if duration and line.startswith("out_time_us=") and line.split("=",1)[1].isdigit():
                    JOBS[job]["progress"]=min(99,100*int(line.split("=",1)[1])/(duration*1_000_000))
        rc=proc.wait()
        with LOCK:
            if JOBS[job].get("cancel"): raise InterruptedError()
        if rc: raise RuntimeError(warning or f"{phase} 실패 (code {rc})")
    finally:
        if proc.poll() is None: terminate(proc)
        proc.wait()
        proc.stdout.close()
        with LOCK: PROCESSES.pop(job,None)

def worker(job,spec,out=None,name="",mode="auto",whole=False):
    global ENCODER
    try:
        out=checked_folder(str(out or output_folder()))
        video,start,end,quality=spec
        with LOCK: JOBS[job].update(state="running",phase="다운로드 준비",mode=mode)
        complete=whole_confirmed(video,start,end,whole)
        encoder=select_encoder() if not complete and mode!="fast" else "libx264"
        with tempfile.TemporaryDirectory(prefix=".ytclip-",dir=out) as tmp:
            stage=Path(tmp)
            phase="전체 영상 다운로드" if complete else ("고속 구간 추출" if mode=="fast" else "다운로드 및 구간 추출")
            def download(enc):
                run_job(job,command(job,*spec,stage=stage,mode=mode,whole=complete,encoder=enc),phase,None if complete else end-start)
            try:
                download(encoder)
            except RuntimeError:
                if encoder == "libx264": raise
                # Some drivers pass the small probe but reject larger inputs.
                ENCODER="libx264"
                for child in stage.iterdir():
                    if child.is_file(): child.unlink()
                download("libx264")
            files=[p for p in stage.glob("clip.*") if p.is_file() and p.suffix not in (".part",".ytdl") and p.stat().st_size]
            if len(files)!=1: raise RuntimeError("완성된 구간 영상을 찾을 수 없어.")
            target=stage/"finished.mp4"
            info=inspect_media(files[0])
            copied=False
            if compatible(info):
                try:
                    run_job(job,final_command(files[0],target),"MP4 무손실 포장",end-start)
                    copied=True
                except RuntimeError:
                    target.unlink(missing_ok=True)
            if not copied:
                selected=select_encoder()
                try:
                    run_job(job,final_command(files[0],target,selected),"MP4 호환 변환",end-start)
                except RuntimeError:
                    if selected=="libx264": raise
                    ENCODER="libx264"
                    target.unlink(missing_ok=True)
                    run_job(job,final_command(files[0],target,"libx264"),"MP4 CPU 변환",end-start)
            if not target.is_file() or not target.stat().st_size: raise RuntimeError("MP4 변환 실패")
            final=inspect_media(target)
            if final:
                if not compatible(final): raise RuntimeError("완성 영상의 MP4 호환성 검사 실패")
                duration=float(final.get("format",{}).get("duration",0))
                if duration<=0: raise RuntimeError("완성 영상 길이가 잘못됐어.")
                if not complete and mode!="fast" and abs(duration-(end-start))>0.35:
                    raise RuntimeError("정밀 구간 길이가 요청 범위와 달라. 다른 화질로 다시 시도해.")
            with LOCK:
                if JOBS[job].get("cancel"): raise InterruptedError()
                result=publish_file(target,out,name or f"{video}_{start:.3f}-{end:.3f}")
                JOBS[job].update(state="done",message=result.name,filename=result.name,folder=str(out),progress=100,
                    method="copy" if copied else "encode",whole=complete)
    except Exception as exc:
        with LOCK:
            if JOBS[job].get("cancel") or isinstance(exc,InterruptedError):
                JOBS[job].update(state="cancelled",message="다운로드 취소됨")
            else: JOBS[job].update(state="error",message=str(exc)[:500])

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
            raw = (ASSETS / "YT-Clip-Monkey.user.js").read_bytes()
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
                url = "https://greasyfork.org/ko/scripts/609683-yt-clip-monkey" if PORTABLE else config(ROOT).get("greasyfork_url", "")
                install_link = (f'<a href="{html.escape(url, quote=True)}">Greasy Fork에서 스크립트 설치·업데이트</a>'
                                if valid_greasyfork(url) else "")
            except Exception:
                install_link = ""
            body = f"""<!doctype html><meta charset=utf-8><title>YT Clip Monkey</title>
<style>body{{font:16px system-ui,sans-serif;background:#111827;color:#f8fafc;max-width:620px;margin:70px auto;padding:20px}}code{{display:block;background:#263346;padding:16px;overflow-wrap:anywhere;user-select:all}}p{{line-height:1.7}}a{{color:#93c5fd}}</style>
<h1>YT Clip Monkey</h1><p>로컬 다운로드 도우미가 실행 중이야.</p>
<p><a href="/install.user.js">현재 도우미 버전 사용자 스크립트 설치·업데이트</a></p><p>{install_link}</p><h2>연결 키</h2><p>유튜브에서 처음 구간 저장을 누르면 아래 키를 입력해.</p><code>{html.escape(TOKEN)}</code>
<p>저장 폴더: <code>{html.escape(str(output_folder()))}</code></p><p>{("시스템 트레이에서 실행 중 · 다운로드 도중 종료하지 마." if PORTABLE else "다운로드 도중에는 실행 창을 닫지 마.")}</p>"""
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
            self.respond(200, {"ok": True, "version":VERSION, "api_version":1, "folder":str(output_folder()),"features": ["settings","formats","cancel","modes"]}); return
        if path.path == "/job":
            job = parse_qs(path.query).get("id", [""])[0]
            with LOCK:
                result = dict(JOBS[job]) if job in JOBS else None
            self.respond(200 if result else 404, result or {"error":"Job not found"}); return
        self.respond(404, {"error":"Unknown endpoint"})
    def do_POST(self):
        if not self.authorized(): return
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=8192: raise ValueError("Invalid request size")
            if self.headers.get_content_type()!="application/json": raise ValueError("JSON required")
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict): raise ValueError("Invalid request")
            if self.path=="/formats":
                self.respond(200,probe(data.get("video"))); return
            if self.path=="/settings":
                self.respond(200,{"folder":save_folder(data.get("folder"))}); return
            if self.path=="/pick-folder":
                if not PICK_LOCK.acquire(blocking=False): raise ValueError("이미 폴더 선택 창이 열려 있어.")
                try: folder=pick_folder()
                finally: PICK_LOCK.release()
                self.respond(200,{"folder":folder}); return
            if self.path=="/open-folder":
                folder=checked_folder(str(output_folder()))
                if data.get("id"):
                    with LOCK:
                        j=JOBS.get(data["id"],{})
                        if j.get("state")!="done": raise ValueError("Job not completed")
                        folder=checked_folder(j["folder"])
                if os.name!="nt": raise ValueError("폴더 열기는 Windows에서 지원해.")
                os.startfile(str(folder))
                self.respond(200,{"ok":True}); return
            if self.path=="/cancel":
                with LOCK:
                    j=JOBS.get(data.get("id"),{})
                    if j.get("state") not in ("queued","running"): raise ValueError("진행 중인 작업이 없어.")
                    j["cancel"]=True
                    proc=PROCESSES.get(data["id"])
                if proc: terminate(proc)
                self.respond(200,{"ok":True}); return
            if self.path!="/clip":
                self.respond(404,{"error":"Unknown endpoint"}); return
            spec=validate(data)
            mode,whole=options(data)
            out=checked_folder(str(output_folder()))
            name=safe_name(data.get("name",""))
        except Exception as exc:
            self.respond(400,{"error":str(exc)[:500]}); return
        with LOCK:
            if SHUTTING_DOWN:
                self.respond(503, {"error":"Helper is shutting down."}); return
            if any(j["state"] in ("queued", "running") for j in JOBS.values()):
                self.respond(409, {"error":"Another clip is being saved. Wait for it to finish."}); return
            while len(JOBS) >= 50:
                del JOBS[next(iter(JOBS))]
            job = secrets.token_hex(5)
            JOBS[job] = {"state":"queued", "message":"Waiting..."}
        threading.Thread(target=worker, args=(job,spec,out,name,mode,whole), daemon=True).start()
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
    print(f"YT Clip Monkey running: http://{HOST}/\nOutput: {output_folder()}\nClose the window only after downloads finish.", flush=True)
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

"""Windows portable tray application, built by portable_build.py."""
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import urllib.request
import webbrowser

import server
import portable_update

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "YT Clip Monkey"
SETUP = f"http://{server.HOST}/"
RELEASES = "https://github.com/Hemu-ER/YT-Clip-Monkey/releases"

def startup_command(executable=None):
    return f'"{executable or sys.executable}" --background'

def startup_enabled():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, kind = winreg.QueryValueEx(key, RUN_VALUE)
            return kind == winreg.REG_SZ and value == startup_command()
    except FileNotFoundError:
        return False

def set_startup(enabled):
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, startup_command())
        else:
            # Do not remove an unrelated or another installation's registration.
            try:
                value, _ = winreg.QueryValueEx(key, RUN_VALUE)
                if value == startup_command():
                    winreg.DeleteValue(key, RUN_VALUE)
            except FileNotFoundError:
                pass

def same_helper():
    if not server.TOKEN_PATH.is_file():
        return False
    req = urllib.request.Request(SETUP+'health', headers={'X-Clip-Token':server.TOKEN_PATH.read_text(encoding='ascii').strip()})
    try:
        with urllib.request.urlopen(req, timeout=2) as r:
            h=json.load(r)
            return h.get('ok') is True and h.get('api_version')==1
    except (OSError, ValueError):
        return False

def create_server():
    # Bind before creating/loading the key; only one helper can own this port.
    httpd=server.ThreadingHTTPServer(('127.0.0.1',server.PORT),server.Handler)
    try:
        server.TOKEN=server.get_token()
        if not server.runtime():
            raise RuntimeError('Bundled Deno missing or unsupported.')
        server.ffmpeg_path()
        if not (server.ROOT/'bin'/'yt-dlp.exe').is_file():
            raise RuntimeError('Bundled yt-dlp.exe missing.')
    except BaseException:
        httpd.server_close()
        raise
    return httpd

def notify_error(message):
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, str(message), 'YT Clip Monkey', 0x10)

def make_icon():
    from PIL import Image, ImageDraw
    im=Image.new("RGBA",(64,64),(0,0,0,0))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((4,4,59,59),radius=13,fill="#d92937")
    d.polygon([(25,16),(25,48),(49,32)],fill="white")
    return im

def configure_logging():
    log=server.DATA/'helper.log'
    handler=RotatingFileHandler(log,maxBytes=512_000,backupCount=2,encoding='utf-8')
    logging.basicConfig(level=logging.INFO,handlers=[handler],format='%(asctime)s %(levelname)s %(message)s')

def smoke():
    # Windows CI: no GUI, no YouTube calls, test bundled engine and loopback API.
    from PIL import Image
    import pystray, tkinter
    assert make_icon().size == (64,64)
    for args in ([str(server.ROOT/'bin'/'yt-dlp.exe'),'--version'],
                 [server.ffmpeg_path(),'-version']):
        subprocess.run(args,check=True,timeout=30,stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,creationflags=server.console_flags())
    httpd=create_server()
    t=threading.Thread(target=httpd.serve_forever,daemon=True);t.start()
    try:
        if not same_helper(): raise RuntimeError('Loopback authentication failed')
        # Test actual H.264/AAC generation and ffprobe using bundled binaries.
        with tempfile.TemporaryDirectory() as tmp:
            clip=Path(tmp)/'sample.mp4'
            subprocess.run([server.ffmpeg_path(),'-nostdin','-v','error','-y',
                            '-f','lavfi','-i','testsrc2=size=128x72:rate=25',
                            '-f','lavfi','-i','sine=frequency=440:sample_rate=44100',
                            '-t','1','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac',str(clip)],
                           check=True,timeout=30,creationflags=server.console_flags())
            result=subprocess.run([str(server.ROOT/'bin'/'ffprobe.exe'),'-v','error',
                                   '-show_entries','stream=codec_name','-of','json',str(clip)],
                                  capture_output=True,text=True,check=True,timeout=30,
                                  creationflags=server.console_flags())
            codecs={stream['codec_name'] for stream in json.loads(result.stdout)['streams']}
            if codecs!={'h264','aac'}: raise RuntimeError('Bundled MP4 conversion failed')
            # Exercise the actual bundled yt-dlp + FFmpeg section path against
            # self-generated media; never contact YouTube during CI.
            from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
            from functools import partial
            class QuietHandler(SimpleHTTPRequestHandler):
                def log_message(self,*args): pass
            local=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=tmp))
            thread=threading.Thread(target=local.serve_forever,daemon=True);thread.start()
            try:
                stage=Path(tmp)/'section';stage.mkdir()
                args=server.command('smoke','abcdefghijk',0.2,0.8,'best',stage=stage,mode='precise')
                args[-1]=f'http://127.0.0.1:{local.server_port}/sample.mp4'
                proc=subprocess.run(args, capture_output=True,text=True,encoding='utf-8',errors='replace',
                                    timeout=45,creationflags=server.console_flags())
                if proc.returncode: raise RuntimeError('Section extraction smoke test: '+proc.stderr[-2000:])
                files=list(stage.glob('clip.*'))
                if len(files)!=1: raise RuntimeError('Section output missing')
                info=server.inspect_media(files[0])
                if not server.compatible(info): raise RuntimeError('Section did not produce H.264/AAC')
                if abs(float(info['format']['duration'])-.6)>.15: raise RuntimeError('Section length mismatch')
                target=stage/'finished.mp4'
                subprocess.run(server.final_command(files[0],target),check=True,timeout=15,
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=server.console_flags())
                if not server.compatible(server.inspect_media(target)): raise RuntimeError('Remux failed')
            finally:
                local.shutdown();local.server_close();thread.join(3)
        (server.DATA/'smoke.ok').write_text('PASS',encoding='ascii')
    finally:
        httpd.shutdown();httpd.server_close();t.join(3)
    return 0

def main():
    configure_logging()
    if '--smoke-test' in sys.argv:
        try:
            result=smoke()
            store=portable_update.installed_store()
            if store: store.ready()
            return result
        except Exception:
            logging.exception('Portable smoke test failed')
            return 1
    background='--background' in sys.argv
    try:
        if same_helper():
            if not background: webbrowser.open(SETUP)
            return 0
        httpd=create_server()
    except Exception as e:
        logging.exception('Startup failed')
        if not background: notify_error(f'실행 실패: {e}\n다른 도우미가 실행 중인지 확인하고 data/helper.log를 확인해.')
        return 1
    import pystray
    thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
    stopped=False
    store=portable_update.installed_store()
    checking=threading.Lock()
    def check_updates(icon=None,manual=False):
        if not store or not checking.acquire(blocking=False): return
        try:
            state,v=store.stage(server.VERSION)
            if state=="ready" and icon:
                icon.notify(f"v{v} 준비 완료. 도우미를 다시 시작하면 적용돼.","YT Clip Monkey")
            elif state=="full" and icon:
                icon.notify(f"v{v}는 새 포터블 설치 필요.","YT Clip Monkey")
            elif manual and icon: icon.notify("현재 최신 버전이야.","YT Clip Monkey")
        except Exception:
            logging.exception("Update check failed")
            if manual and icon: icon.notify("업데이트 확인 실패. 기존 버전은 유지돼.","YT Clip Monkey")
        finally: checking.release()
    def periodic(icon):
        import time
        while not stopped:
            if store and store.enabled(): check_updates(icon)
            for _ in range(3600):
                if stopped: return
                time.sleep(6)
    def check_now(icon,item):
        threading.Thread(target=check_updates,args=(icon,True),daemon=True).start()
    def toggle_update(icon,item):
        if store: store.toggle();icon.update_menu()
    def tray_ready(icon):
        icon.visible=True
        if store: store.ready()
        threading.Thread(target=periodic,args=(icon,),daemon=True).start()

    def open_setup(icon,item): webbrowser.open(SETUP)
    def open_folder(icon,item):
        try: os.startfile(str(server.output_folder()))
        except OSError as e: notify_error(e)
    def release_page(icon,item): webbrowser.open(RELEASES)
    def toggle_startup(icon,item):
        try:
            set_startup(not startup_enabled());icon.update_menu()
        except OSError as e:
            notify_error(f'자동 실행 설정 실패: {e}')
    def exit_helper(icon,item):
        nonlocal stopped
        with server.LOCK:
            if any(j.get('state') in ('queued','running') for j in server.JOBS.values()):
                notify_error('다운로드 진행 중이야. 완료하거나 취소한 다음 종료해.')
                return
            server.SHUTTING_DOWN=True
            stopped=True
        icon.stop()

    menu=pystray.Menu(
        pystray.MenuItem('연결 설정 열기',open_setup,default=True),
        pystray.MenuItem('저장 폴더 열기',open_folder),
        pystray.MenuItem('Windows 로그인 시 자동 실행',toggle_startup,checked=lambda item:startup_enabled()),
        pystray.MenuItem('업데이트 확인',check_now),
        pystray.MenuItem('자동 업데이트 확인',toggle_update,checked=lambda item:bool(store and store.enabled())),
        pystray.MenuItem('전체 설치 파일',release_page),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('종료',exit_helper))
    icon=pystray.Icon('YTClipMonkey',make_icon(),f'YT Clip Monkey v{server.VERSION}',menu)
    logging.info('Portable helper started on loopback.')
    if not background: webbrowser.open(SETUP)
    try: icon.run(setup=tray_ready)
    except Exception:
        logging.exception('Tray failed')
        if not background: notify_error('트레이 오류. data/helper.log를 확인해.')
        return 1
    finally:
        httpd.shutdown();httpd.server_close();thread.join(3)
    return 0

if __name__=='__main__': raise SystemExit(main())

import unittest, threading, http.client, json, shutil, tempfile, subprocess, time, sys
from pathlib import Path
from unittest.mock import patch
import server

class TestHelper(unittest.TestCase):
    def setUp(self):
        server.JOBS.clear();server.FORMATS.clear()
    def test_validation(self):
        self.assertEqual(server.validate(dict(video="abcdefghijk",start=1.2,end=4.5,quality="2160")),("abcdefghijk",1.2,4.5,"2160"))
        self.assertEqual(server.validate(dict(video="abcdefghijk",start=1,end=2,quality="best"))[-1],"best")
        for data in [
            dict(video="https://evil.test",start=1,end=2),
            dict(video="abcdefghijk",start=4,end=3),
            dict(video="abcdefghijk",start=True,end=4),
            dict(video="abcdefghijk",start=0,end=9000),
            dict(video="abcdefghijk",start=0,end=4,quality=";bad"),
            dict(video="abcdefghijk",start=1,end=1.0001),
            dict(video="abcdefghijk",start=1,end=2,quality="9999"),
        ]:
            with self.assertRaises(ValueError):server.validate(data)
    def test_runtime(self):
        def run(args, **kwargs):
            return subprocess.CompletedProcess(args,0,stdout="deno 2.2.1" if args[0]=="deno" else "v24.1.0")
        with patch.object(server.shutil,"which",side_effect=lambda x:x),patch.object(server.subprocess,"run",side_effect=run):
            self.assertEqual(server.runtime(),"node:node")
    def test_formats_and_fallback(self):
        info={"formats":[{"height":h,"vcodec":"vp9"} for h in (360,720,1080)]+[{"height":2160,"vcodec":"av1","has_drm":True},{"height":999,"vcodec":"none"}]}
        self.assertEqual(server.format_heights(info),[1080,720,360])
        self.assertEqual(server.choose_height([1080,720,360],"2160"),1080)
        self.assertEqual(server.choose_height([1080,720,360],"best"),1080)
        self.assertIsNone(server.choose_height([1080],"720"))
        with patch.object(server,"base_args",return_value=["yt-dlp"]),patch.object(server.subprocess,"run",return_value=subprocess.CompletedProcess([],0,json.dumps(info),"")) as run:
            self.assertEqual(server.probe("abcdefghijk")["heights"],[1080,720,360])
            server.probe("abcdefghijk");self.assertEqual(run.call_count,1)
    def test_settings_and_names(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);folder=root/"한글";folder.mkdir()
            with patch.object(server,"SETTINGS",root/"settings.json"):
                self.assertEqual(server.save_folder(str(folder)),str(folder.resolve()))
                self.assertEqual(server.output_folder(),folder.resolve())
                for bad in ("relative",str(root/"missing"),"\x00"):
                    with self.assertRaises((ValueError,OSError)):server.save_folder(bad)
            self.assertEqual(server.safe_name("CON.mp4"),"_CON")
            self.assertNotIn("/",server.safe_name("../bad/name.mp4"))
            for i in range(2):
                source=root/"tmp";source.write_bytes(bytes([i]))
                target=server.publish_file(source,folder,"test")
                self.assertEqual(target.name,"test.mp4" if i==0 else "test (2).mp4")
            self.assertEqual((folder/"test.mp4").read_bytes(),b"\0")
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_worker_real_subprocess(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            def cmd(job,*spec,stage,**kwargs):
                return [shutil.which("ffmpeg"),"-v","error","-y","-f","lavfi","-i","testsrc2=size=128x72:rate=25","-t","1.5","-c:v","libvpx-vp9",str(stage/"clip.webm")]
            server.JOBS["testjob"]={"state":"queued"}
            with patch.object(server,"command",side_effect=cmd):
                server.worker("testjob",("abcdefghijk",1,2.5,"720"),out,"한글-테스트")
            self.assertEqual(server.JOBS["testjob"]["state"],"done",server.JOBS)
            target=out/"한글-테스트.mp4"
            meta=json.loads(subprocess.check_output([shutil.which("ffprobe"),"-v","error","-show_entries","format=duration:stream=codec_name","-of","json",str(target)],text=True))
            self.assertEqual(meta["streams"][0]["codec_name"],"h264")
            self.assertAlmostEqual(float(meta["format"]["duration"]),1.5,delta=.05)
            self.assertEqual(list(out.iterdir()),[target])
            server.JOBS["failedjob"]={"state":"queued"}
            with patch.object(server,"command",return_value=[sys.executable,"-c","raise SystemExit(1)"]):
                server.worker("failedjob",("abcdefghijk",1,2.5,"720"),out)
            self.assertEqual(server.JOBS["failedjob"]["state"],"error")
            self.assertEqual(list(out.iterdir()),[target])
    def test_cancel_silent_process(self):
        with tempfile.TemporaryDirectory() as folder:
            server.JOBS["cancel"]={"state":"queued"}
            with patch.object(server,"command",return_value=[sys.executable,"-c","import time; time.sleep(30)"]):
                t=threading.Thread(target=server.worker,args=("cancel",("abcdefghijk",1,2,"720"),Path(folder)));t.start()
                for _ in range(100):
                    if "cancel" in server.PROCESSES:break
                    time.sleep(.02)
                with server.LOCK:
                    server.JOBS["cancel"]["cancel"]=True;proc=server.PROCESSES.get("cancel")
                self.assertIsNotNone(proc);server.terminate(proc);t.join(5)
                self.assertFalse(t.is_alive())
                self.assertEqual(server.JOBS["cancel"]["state"],"cancelled")
                self.assertEqual(list(Path(folder).iterdir()),[])
    def test_command(self):
        with patch.object(server,"ffmpeg_path",return_value="ffmpeg"),patch.object(server,"runtime",return_value="node:node"):
            c=server.command("test","abcdefghijk",1.2,4.5,"2160")
        self.assertEqual(c[c.index("--download-sections")+1],"*1.200-4.500")
        self.assertEqual(c[-1],"https://www.youtube.com/watch?v=abcdefghijk")
        self.assertIn("--force-keyframes-at-cuts",c);self.assertIn("height<=2160",c[c.index("--format")+1])
    def test_mode_options(self):
        self.assertEqual(server.options({}),("auto",False))
        self.assertEqual(server.options({"mode":"fast","whole":True}),("fast",True))
        for data in ({"mode":"unknown"},{"mode":[]},{"whole":1}):
            with self.assertRaises(ValueError): server.options(data)
        with patch.object(server,"probe",return_value={"duration":15,"live":False}):
            self.assertTrue(server.whole_confirmed("abcdefghijk",0,15.5,True))
            self.assertFalse(server.whole_confirmed("abcdefghijk",0,14,True))
            self.assertFalse(server.whole_confirmed("abcdefghijk",1,15,True))
            self.assertFalse(server.whole_confirmed("abcdefghijk",0,15,False))
        with patch.object(server,"probe",return_value={"duration":15,"live":True}):
            self.assertFalse(server.whole_confirmed("abcdefghijk",0,15,True))
        with patch.object(server,"ffmpeg_path",return_value="ffmpeg"),patch.object(server,"runtime",return_value="node:node"):
            full=server.command("test","abcdefghijk",0,15,"1080",whole=True)
            fast=server.command("test","abcdefghijk",1,4,"1080",mode="fast")
            precise=server.command("test","abcdefghijk",1,4,"1080",mode="precise",encoder="h264_nvenc")
        self.assertNotIn("--download-sections",full);self.assertIn("--concurrent-fragments",full)
        self.assertNotIn("--force-keyframes-at-cuts",fast);self.assertIn("--download-sections",fast)
        self.assertIn("--force-keyframes-at-cuts",precise)
        self.assertIn("h264_nvenc",precise[precise.index("--downloader-args")+1])
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_copy_complete_and_precise(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            def cmd(job,*spec,stage,**kwargs):
                return [shutil.which("ffmpeg"),"-v","error","-y","-f","lavfi","-i",
                    "testsrc2=size=72x128:rate=25","-f","lavfi","-i","sine=frequency=400","-t","1.5",
                    "-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(stage/"clip.mkv")]
            for mode,whole in (("auto",True),("precise",False)):
                server.JOBS[mode]={"state":"queued"}
                with patch.object(server,"command",side_effect=cmd) as command,patch.object(server,"probe",return_value={"duration":1.5}),patch.object(server,"select_encoder",return_value="libx264"):
                    server.worker(mode,("abcdefghijk",0,1.5,"1080"),out,mode,mode,whole)
                self.assertEqual(server.JOBS[mode]["state"],"done",server.JOBS)
                self.assertEqual(server.JOBS[mode]["method"],"copy")
                self.assertEqual(command.call_args.kwargs["whole"],whole)
                self.assertTrue(server.compatible(server.inspect_media(out/(mode+".mp4"))))
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_gpu_failure_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            def cmd(job,*spec,stage,encoder,**kwargs):
                if encoder!="libx264":
                    return [sys.executable,"-c","raise SystemExit(1)"]
                return [shutil.which("ffmpeg"),"-v","error","-y","-f","lavfi","-i",
                    "testsrc2=size=128x72:rate=25","-t","1","-c:v","libx264","-pix_fmt","yuv420p",str(stage/"clip.mkv")]
            server.JOBS["gpu"]={"state":"queued"}
            try:
                with patch.object(server,"command",side_effect=cmd) as command,patch.object(server,"select_encoder",return_value="h264_nvenc"):
                    server.worker("gpu",("abcdefghijk",0,1,"1080"),out,"gpu")
                self.assertEqual(server.JOBS["gpu"]["state"],"done",server.JOBS)
                self.assertEqual([call.kwargs["encoder"] for call in command.call_args_list],["h264_nvenc","libx264"])
            finally: server.ENCODER=None
    def test_http(self):
        server.TOKEN="test-secret";h=server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        threading.Thread(target=h.serve_forever,daemon=True).start()
        def req(method,path,body=None,token="test-secret",host=server.HOST):
            c=http.client.HTTPConnection("127.0.0.1",h.server_port,timeout=3)
            c.request(method,path,json.dumps(body) if body is not None else None,{"Host":host,"X-Clip-Token":token,"Content-Type":"application/json"})
            r=c.getresponse();result=(r.status,r.read());c.close();return result
        try:
            self.assertEqual(req("GET","/health")[0],200)
            self.assertEqual(req("GET","/health",token="wrong")[0],401)
            self.assertEqual(req("GET","/",host="evil.test")[0],403)
            self.assertIn(b"test-secret",req("GET","/")[1])
            self.assertIn(b"// ==UserScript==",req("GET","/install.user.js")[1])
            self.assertEqual(req("POST","/clip",dict(video="x",start=1,end=2))[0],400)
            self.assertEqual(req("POST","/settings",{"folder":"x"},token="wrong")[0],401)
            self.assertEqual(req("POST","/settings",{"folder":"relative"})[0],400)
            self.assertEqual(req("GET","/health",token="é")[0],401)
            with patch.object(server,"worker"):
                code,raw=req("POST","/clip",dict(video="abcdefghijk",start=1,end=2))
                self.assertEqual(code,202)
                job=json.loads(raw)["id"]
                self.assertEqual(req("GET","/job?id="+job)[0],200)
                self.assertEqual(req("POST","/clip",dict(video="abcdefghijk",start=1,end=2))[0],409)
                self.assertEqual(req("POST","/cancel",{"id":job})[0],200)
                self.assertTrue(server.JOBS[job]["cancel"])
        finally:h.shutdown();h.server_close()
if __name__=="__main__":unittest.main()

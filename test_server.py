import unittest, threading, http.client, json, shutil, tempfile, subprocess
from pathlib import Path
from unittest.mock import patch
import server

class TestHelper(unittest.TestCase):
    def test_validation(self):
        self.assertEqual(server.validate(dict(video="abcdefghijk",start=1.2,end=4.5,quality="720")),("abcdefghijk",1.2,4.5,"720"))
        for data in [
            dict(video="https://evil.test",start=1,end=2),
            dict(video="abcdefghijk",start=4,end=3),
            dict(video="abcdefghijk",start=True,end=4),
            dict(video="abcdefghijk",start=0,end=9000),
            dict(video="abcdefghijk",start=0,end=4,quality=";bad"),
            dict(video="abcdefghijk",start=1,end=1.0001),
        ]:
            with self.assertRaises(ValueError):server.validate(data)
    def test_runtime(self):
        def which(name): return name
        def run(args, **kwargs):
            return subprocess.CompletedProcess(args,0,stdout="deno 2.2.1" if args[0]=="deno" else "v24.1.0")
        with patch.object(server.shutil,"which",side_effect=which),patch.object(server.subprocess,"run",side_effect=run):
            self.assertEqual(server.runtime(),"node:node")
        with patch.object(server.shutil,"which",side_effect=lambda kind: "node" if kind=="node" else None),patch.object(server.subprocess,"run",return_value=subprocess.CompletedProcess([],0,stdout="v20.1.0")):
            self.assertIsNone(server.runtime())
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_worker_real_subprocess(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            target=out/"한글-테스트_testjob.mp4"
            cmd=[shutil.which("ffmpeg"),"-v","error","-y","-f","lavfi","-i","testsrc2=size=128x72:rate=25","-t","1.5","-c:v","libx264",str(target)]
            server.JOBS["testjob"]={"state":"queued"}
            with patch.object(server,"OUT",out),patch.object(server,"command",return_value=cmd):
                server.worker("testjob",("abcdefghijk",1,2.5,"720"))
            self.assertEqual(server.JOBS["testjob"]["state"],"done")
            self.assertEqual(server.JOBS["testjob"]["filename"],target.name)
            duration=float(subprocess.check_output([shutil.which("ffprobe"),"-v","error","-show_entries","format=duration","-of","csv=p=0",str(target)],text=True))
            self.assertAlmostEqual(duration,1.5,delta=.05)
            server.JOBS["failedjob"]={"state":"queued"}
            with patch.object(server,"OUT",out),patch.object(server,"command",return_value=[server.sys.executable,"-c","raise SystemExit(1)"]):
                server.worker("failedjob",("abcdefghijk",1,2.5,"720"))
            self.assertEqual(server.JOBS["failedjob"]["state"],"error")
    def test_command(self):
        with patch.object(server,"ffmpeg_path",return_value="ffmpeg"),patch.object(server,"runtime",return_value="node:node"):
            c=server.command("test","abcdefghijk",1.2,4.5,"720")
        self.assertEqual(c[c.index("--download-sections")+1],"*1.200-4.500")
        self.assertEqual(c[-1],"https://www.youtube.com/watch?v=abcdefghijk")
        self.assertIn("--force-keyframes-at-cuts",c)
        self.assertIn("height<=720",c[c.index("--format")+1])
    def test_http(self):
        server.TOKEN="test-secret"
        server.JOBS.clear()
        h=server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        t=threading.Thread(target=h.serve_forever,daemon=True);t.start()
        def req(method,path,body=None,token="test-secret",host=server.HOST):
            c=http.client.HTTPConnection("127.0.0.1",h.server_port,timeout=3)
            c.request(method,path,json.dumps(body) if body is not None else None,
                      {"Host":host,"X-Clip-Token":token,"Content-Type":"application/json"})
            r=c.getresponse();result=(r.status,r.read());c.close();return result
        try:
            self.assertEqual(req("GET","/health")[0],200)
            self.assertEqual(req("GET","/health",token="wrong")[0],401)
            self.assertEqual(req("GET","/",host="evil.test")[0],403)
            self.assertIn(b"test-secret",req("GET","/")[1])
            self.assertIn(b"// ==UserScript==",req("GET","/install.user.js")[1])
            self.assertEqual(req("POST","/clip",dict(video="x",start=1,end=2))[0],400)
            self.assertEqual(req("POST","/clip",dict(video="abcdefghijk",start=1,end=2),token="wrong")[0],401)
            self.assertEqual(req("GET","/health",token="é")[0],401)
            with patch.object(server,"worker"):
                code,raw=req("POST","/clip",dict(video="abcdefghijk",start=1,end=2))
                self.assertEqual(code,202)
                self.assertEqual(req("GET","/job?id="+json.loads(raw)["id"])[0],200)
                self.assertEqual(req("POST","/clip",dict(video="abcdefghijk",start=1,end=2))[0],409)
        finally:
            h.shutdown();h.server_close()
if __name__=="__main__":unittest.main()

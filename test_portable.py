import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server
import portable_app as app

class PortableTests(unittest.TestCase):
    def test_startup_command(self):
        self.assertEqual(app.startup_command(r'C:\My Tools\YT ClipMonkey.exe'),
                         r'"C:\My Tools\YT ClipMonkey.exe" --background')
    def test_bundled_engine(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'bin').mkdir()
            for name in ('yt-dlp.exe','deno.exe','ffmpeg.exe','ffprobe.exe'):
                (root/'bin'/name).touch()
            with patch.object(server,'PORTABLE',True),patch.object(server,'ROOT',root),patch.object(server.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'deno 2.3.0','')):
                self.assertEqual(server.base_args()[0],str(root/'bin'/'yt-dlp.exe'))
                self.assertEqual(server.ffmpeg_path(),str(root/'bin'/'ffmpeg.exe'))
                self.assertEqual(server.runtime(),'deno:'+str(root/'bin'/'deno.exe'))
                (root/'bin'/'yt-dlp.exe').unlink()
                with self.assertRaises(RuntimeError): server.base_args()
    def test_duplicate_binding(self):
        with patch.object(server,'ThreadingHTTPServer',side_effect=OSError('occupied')),patch.object(server,'get_token') as token:
            with self.assertRaises(OSError): app.create_server()
        token.assert_not_called()

class PortableUpdateTests(unittest.TestCase):
    def test_small_update_and_rollback(self):
        import portable_update as u
        import json, shutil
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            source=root/'source';source.mkdir()
            repo=Path(__file__).parent
            for name in u.FILES: shutil.copy2(repo/name,source/name)
            install=root/'install';(install/'data'/'Clips').mkdir(parents=True)
            token=install/'data'/'.pairing-token';token.write_bytes(b'secret')
            clip=install/'data'/'Clips'/'a.mp4';clip.write_bytes(b'video')
            v=json.loads((source/'portable-version.json').read_text())
            baseline=v['version'];v['version']='99.0.0'
            (source/'portable-version.json').write_text(json.dumps(v))
            script=source/'YT-Clip-Monkey.user.js'
            script.write_text(script.read_text(encoding='utf-8').replace('@version      '+baseline,'@version      99.0.0'),encoding='utf-8')
            (source/'portable-update.json').write_bytes(u.make_manifest(source))
            calls=[]
            def read(name,limit):
                calls.append(name);return (source/name).read_bytes()
            store=u.Store(install,baseline,repo)
            self.assertEqual(store.stage(baseline,read),('ready','99.0.0'))
            self.assertNotIn('server.py',calls);self.assertNotIn('portable_app.py',calls)
            self.assertEqual(store.boot(),store.folder('99.0.0'))
            self.assertEqual(store.state()['trial'],'99.0.0')
            # Unsuccessful startup rolls back on the next launch.
            self.assertIsNone(store.boot())
            self.assertEqual(store.state()['rejected'],'99.0.0')
            self.assertEqual(token.read_bytes(),b'secret');self.assertEqual(clip.read_bytes(),b'video')
            self.assertEqual(store.stage(baseline,read),('current',baseline))
    def test_corrupt_manifest_and_payload(self):
        import portable_update as u
        import json, shutil
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';source.mkdir()
            repo=Path(__file__).parent
            for name in u.FILES: shutil.copy2(repo/name,source/name)
            v=json.loads((source/'portable-version.json').read_text());baseline=v['version'];v['version']='99.0.1'
            (source/'portable-version.json').write_text(json.dumps(v))
            script=source/'YT-Clip-Monkey.user.js';script.write_text(script.read_text(encoding='utf-8').replace('@version      '+baseline,'@version      99.0.1'),encoding='utf-8')
            raw=u.make_manifest(source)
            store=u.Store(root,baseline)
            with self.assertRaises(ValueError): store.stage(baseline,lambda n,l:raw if n=='portable-update.json' else b'corrupt')
            self.assertIsNone(store.boot())
            obj=json.loads(raw);obj['files']['../unsafe.py']=obj['files']['server.py']
            with self.assertRaises(ValueError):u.manifest(json.dumps(obj))
            obj=json.loads(raw);obj['launcher_version']=u.LAUNCHER+1
            self.assertEqual(store.stage(baseline,lambda n,l:json.dumps(obj).encode()),('full','99.0.1'))
            with self.assertRaises(ValueError):u.version('../escape')
    def test_generated_release_manifest(self):
        import portable_update as u
        root=Path(__file__).parent
        self.assertEqual(u.manifest(u.make_manifest(root)),u.manifest((root/'portable-update.json').read_bytes()))

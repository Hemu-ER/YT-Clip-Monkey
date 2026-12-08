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

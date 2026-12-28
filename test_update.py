import hashlib, io, json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import build_release as b, update_helper as u

class Tests(unittest.TestCase):
    def test_release_validation(self):
        with tempfile.TemporaryDirectory() as t:
            path=b.build(output=Path(t)/u.ASSET,repo="sample/repo")
            data=path.read_bytes()
            tag="v"+json.loads((b.ROOT/"version.json").read_text(encoding="utf-8"))["version"]
            rel={"tag":tag,"size":len(data),"digest":hashlib.sha256(data).hexdigest()}
            files=u.check_archive(data,rel)
            self.assertEqual(set(files),set(u.CORE))
            with self.assertRaises(ValueError):u.check_archive(data+b"x",rel)
            with self.assertRaises(ValueError):u.check_archive(data,{**rel,"tag":"v2.0.0"})
            sink=io.BytesIO()
            with zipfile.ZipFile(sink,"w") as z:z.writestr("../evil.py","evil")
            bad=sink.getvalue()
            with self.assertRaises(ValueError):u.check_archive(bad,{"tag":tag,"size":len(bad),"digest":hashlib.sha256(bad).hexdigest()})
    def test_github_metadata(self):
        meta={"tag_name":"v1.2.1","draft":False,"prerelease":False,"assets":[{"name":u.ASSET,"state":"uploaded","size":123,"digest":"sha256:"+"a"*64,"browser_download_url":f"https://github.com/sample/repo/releases/download/v1.2.1/{u.ASSET}"}]}
        with patch.object(u,"fetch",return_value=json.dumps(meta).encode()):
            self.assertIsNone(u.latest("sample/repo","1.2.1"))
            self.assertEqual(u.latest("sample/repo","1.2.0")["tag"],"v1.2.1")
        meta["assets"][0]["digest"]=""
        with patch.object(u,"fetch",return_value=json.dumps(meta).encode()),self.assertRaises(ValueError):u.latest("sample/repo","1.2.0")
    def test_safe_update(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for p in u.CORE:(root/p).write_bytes(b"old")
            (root/"Clips").mkdir();(root/"Clips"/"a.mp4").write_bytes(b"video")
            (root/".pairing-token").write_bytes(b"secret");(root/"release-config.json").write_bytes(b"settings")
            with patch.object(u,"running",return_value=False):u.apply_update({p:b"new" for p in u.CORE},root)
            for p in u.CORE:
                self.assertEqual((root/p).read_bytes(),b"new")
                self.assertEqual((root/".update-backup"/p).read_bytes(),b"old")
            self.assertEqual((root/"Clips"/"a.mp4").read_bytes(),b"video")
            self.assertEqual((root/".pairing-token").read_bytes(),b"secret")
            self.assertEqual((root/"release-config.json").read_bytes(),b"settings")
            self.assertFalse((root/".update.lock").exists())
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for p in u.CORE:(root/p).write_bytes(b"old")
            replace=u.os.replace
            def fail_once(src,dst):
                if Path(src).name=="YT-Clip-Monkey.user.js":raise OSError("simulated error")
                return replace(src,dst)
            with patch.object(u,"running",return_value=False),patch.object(u.os,"replace",side_effect=fail_once),self.assertRaises(OSError):
                u.apply_update({p:b"new" for p in u.CORE},root)
            for p in u.CORE:self.assertEqual((root/p).read_bytes(),b"old")
    def test_config(self):
        self.assertTrue(u.valid_repo("my-account/yt-clip"))
        self.assertFalse(u.valid_repo("github.com/../../"))
        self.assertTrue(u.valid_greasyfork("https://greasyfork.org/ko/scripts/12345-example"))
        self.assertFalse(u.valid_greasyfork("https://greasyfork.org.evil/scripts/12345"))

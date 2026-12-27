import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import update_check as u

class UpdateTests(unittest.TestCase):
    def test_latest_published_only(self):
        refs = "abc refs/tags/v9.0.0\nabc refs/tags/published-v3.1.0\nabc refs/tags/published-v3.10.0\nabc refs/tags/published-v4.0.0-rc1\n"
        self.assertEqual(u.newest_version(refs, "3.0.0"), "3.10.0")
        self.assertIsNone(u.newest_version(refs, "3.10.0"))
    def test_no_downgrade(self):
        self.assertIsNone(u.newest_version("abc refs/tags/published-v2.0.0", "3.0.0"))
    def test_reject_bad_versions(self):
        for v in ["../main","3.0","1.0.0-rc1","v3.0.0","01.0.0"]:
            with self.assertRaises(ValueError):u.release_url(v)
    def test_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"setup.exe";p.write_bytes(b"example")
            digest=hashlib.sha256(b"example").hexdigest()
            self.assertEqual(u.checksum_for(digest+"  setup.exe\n","setup.exe"),digest)
            self.assertTrue(u.verify_file(p,digest))
            self.assertFalse(u.verify_file(p,"0"*64))
            with self.assertRaises(u.UpdateError):u.checksum_for(digest+"  other.exe","setup.exe")
    def test_noninteractive_check(self):
        with patch.object(u,"git_command",return_value="abc refs/tags/published-v3.1.0") as git:
            self.assertEqual(u.check_latest("3.0.0"),"3.1.0")
            self.assertIn(u.GIT_URL,git.call_args.args[0])
    def test_download_verified_or_rejected(self):
        import io
        import json
        payload=b"verified installer data"
        name="DotWakeSetup-v3.1.0.exe"
        digest=hashlib.sha256(payload).hexdigest()
        manifest=(digest+"  "+name+"\n").encode()
        release={"tag_name":"v3.1.0","draft":False,"prerelease":False,"assets":[
            {"name":name,"id":1,"size":len(payload)},{"name":"SHA256SUMS.txt","id":2,"size":len(manifest)}]}
        def fake(path,token,accept):
            raw=json.dumps(release).encode() if path.startswith("/releases/tags/") else manifest if path.endswith("/2") else payload
            return io.BytesIO(raw)
        with tempfile.TemporaryDirectory() as d, patch.object(u,"_github_credential",return_value="test-only"), patch.object(u,"_open_api",side_effect=fake):
            dest=u.download_installer("3.1.0",d)
            self.assertEqual(dest.read_bytes(),payload)
        payload=b"corrupt installer data!"
        with tempfile.TemporaryDirectory() as d, patch.object(u,"_github_credential",return_value="test-only"), patch.object(u,"_open_api",side_effect=fake):
            with self.assertRaises(u.UpdateError):u.download_installer("3.1.0",d)
            self.assertFalse(list(Path(d).rglob("*.exe")))
if __name__=="__main__":unittest.main()

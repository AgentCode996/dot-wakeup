"""Check the versioned artefacts, help and installer resource wiring."""
import re
import struct
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parent
def read(name):return (ROOT/name).read_text(encoding="utf-8-sig")
class ProductAssets(unittest.TestCase):
    def test_version_matches(self):
        v=re.search(r'^APP_VERSION = "(\d+\.\d+\.\d+)"',read("wake_gui.py"),re.M)[1]
        self.assertIn('AssemblyInformationalVersion("'+v+'")',read("VersionInfo.cs"))
        self.assertIn("DotWake v"+v,read("RELEASE_NOTES.md").splitlines()[0])
        self.assertIn("## v"+v,read("CHANGELOG.md"))
        self.assertIn("StringStruct('ProductVersion','"+v+"')",read("version_info.txt"))
    def test_icon_frames(self):
        data=(ROOT/"app.ico").read_bytes()
        zero,typ,count=struct.unpack_from("<HHH",data)
        self.assertEqual((zero,typ),(0,1))
        self.assertGreaterEqual(count,4)
        for i in range(count):
            w,h,_,_,_,bits,size,offset=struct.unpack_from("<BBBBHHII",data,6+i*16)
            self.assertEqual(w,h)
            self.assertEqual(bits,32)
            self.assertLessEqual(offset+size,len(data))
    def test_help_packaged_in_both_editions(self):
        for name in ("app.ico","USER_GUIDE.md","CHANGELOG.md"):
            self.assertTrue((ROOT/name).is_file())
            for source in ("build-gui.bat","build-full.bat","installer_ui.py","DotWakeBootstrap.cs"):
                self.assertIn(name,read(source),source)
        self.assertIn("Environment.SpecialFolder.Programs",read("DotWakeFullSetup.cs"))
        self.assertIn("IconLocation",read("installer_ui.py"))
        self.assertIn("show_docs",read("wake_gui.py"))
if __name__=="__main__":unittest.main()

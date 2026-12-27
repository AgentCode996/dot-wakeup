import unittest
from unittest.mock import patch
import wake_gui as w

def luminance(h):
    rgb=[int(h[i:i+2],16)/255 for i in (1,3,5)]
    rgb=[v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in rgb]
    return sum(x*y for x,y in zip(rgb,(.2126,.7152,.0722)))
def contrast(a,b):
    a,b=sorted((luminance(a),luminance(b)))
    return (b+.05)/(a+.05)

class ThemeTests(unittest.TestCase):
    def test_unknown_or_old_settings_default_to_system(self):
        self.assertEqual(w.normalize_theme(None),"system")
        self.assertEqual(w.normalize_theme("missing"),"system")
        self.assertEqual(w.normalize_theme("dark"),"dark")
    def test_system_and_explicit_modes(self):
        with patch.object(w,"system_theme",return_value="dark"):
            self.assertEqual(w.resolve_theme("system"),"dark")
            self.assertEqual(w.resolve_theme("light"),"light")
        with patch.object(w,"system_theme",return_value="light"):
            self.assertEqual(w.resolve_theme("system"),"light")
            self.assertEqual(w.resolve_theme("dark"),"dark")
    def test_legibility(self):
        for name,p in w.THEMES.items():
            self.assertGreaterEqual(contrast(p["text"],p["card"]),7,name)
            self.assertGreaterEqual(contrast(p["muted"],p["card"]),4.5,name)
            self.assertGreaterEqual(contrast(p["accent_text"],p["accent"]),4.5,name)
if __name__=="__main__":unittest.main()

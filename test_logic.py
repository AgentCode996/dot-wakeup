import unittest
from dot_wake import classify, transition, safe_url
class Fake:
    def __init__(self, stop_ok=True): self.actions=[]; self.stop_ok=stop_ok
    def start(self): self.actions.append("start"); return True
    def stop(self): self.actions.append("stop"); return self.stop_ok
class Tests(unittest.TestCase):
    def result(self,s,c=.99): return {"text":s,"result":[{"conf":c}]}
    def test_commands(self):
        self.assertEqual(classify(self.result("小 爱 同学"),.8),"wake")
        self.assertEqual(classify(self.result("小爱同学退出"),.8),"stop")
        self.assertIsNone(classify(self.result("我想小爱同学"),.8))
        self.assertIsNone(classify(self.result("小爱同学",.4),.8))
    def test_cycle(self):
        f=Fake()
        s=transition("待机","wake",f)
        self.assertEqual(s,"对话/待确认")
        s=transition(s,"wake",f)
        self.assertEqual(f.actions,["start"])
        self.assertEqual(transition(s,"stop",f),"待机")
    def test_stop_failure(self):
        f=Fake(False)
        self.assertEqual(transition("对话/待确认","stop",f),"对话/待确认")
    def test_dry_run(self):
        f=Fake()
        self.assertEqual(transition("待机","wake",f,True),"对话/待确认")
        self.assertEqual(f.actions,[])
    def test_xiaoai(self):
        self.assertEqual(classify(self.result("\u5c0f\u7231"),.8),"wake")
        self.assertEqual(classify(self.result("\u9000\u51fa"),.8),"stop")
    def test_start_failure_stays_idle(self):
        f=Fake()
        f.start=lambda: False
        self.assertEqual(transition("\u5f85\u673a","wake",f),"\u5f85\u673a")
    def test_urls(self):
        self.assertTrue(safe_url("https://chatgpt.com/dots"))
        self.assertFalse(safe_url("https://chatgpt.com.evil.test/"))
        self.assertFalse(safe_url("http://chatgpt.com/dots"))
if __name__=="__main__": unittest.main()

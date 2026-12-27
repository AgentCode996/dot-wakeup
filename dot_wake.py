"""Windows Dot wake-word prototype. Audio stays in RAM; no audio files or telemetry."""
from __future__ import annotations
import argparse
import os
import json
import queue
import re
import sys
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(os.environ.get("DOT_WAKE_HOME", str(Path(__file__).resolve().parent)))
WAKE = {'\u5c0f\u7231\u540c\u5b66', '\u4f60\u597d\u5c0f\u7231\u540c\u5b66', '\u5c0f\u7231\u540c\u5b66', '\u5c0f\u7231'}
STOP = {'\u5c0f\u7231\u6302\u65ad', '\u5c0f\u7231\u540c\u5b66\u9000\u51fa', '\u5c0f\u7231\u540c\u5b66\u6302\u65ad', '\u7ed3\u675f\u901a\u8bdd', '\u5c0f\u7231\u9000\u51fa', '\u9000\u51fa'}
RESET = {"恢复待机"}
DEFAULT = {
    "model_dir": "vosk-model-small-cn-0.22",
    "dot_url": "https://chatgpt.com/dots",
    "window_title_contains": "ChatGPT",
    "start_button": "",
    "end_button": "",
    "min_confidence": 0.80,
    "microphone_device": None,
}

def normalize(s):
    return re.sub(r"[\s，。！？、,.!?]+", "", s)

def classify(result, minimum):
    phrase = normalize(result.get("text", ""))
    if phrase not in WAKE | STOP | RESET:
        return None
    words = result.get("result", [])
    if not words or min(float(w.get("conf", 0)) for w in words) < minimum:
        return None
    return "wake" if phrase in WAKE else "stop" if phrase in STOP else "reset"

def safe_url(url):
    p = urlparse(url)
    return p.scheme == "https" and p.hostname == "chatgpt.com" and not p.username and not p.password

def config():
    c = dict(DEFAULT)
    f = BASE / "config.json"
    if f.exists():
        c.update(json.loads(f.read_text(encoding="utf-8-sig")))
    else:
        example = BASE / "config.example.json"
        if example.exists():
            c.update(json.loads(example.read_text(encoding="utf-8-sig")))
        f.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
    if not safe_url(c["dot_url"]):
        raise ValueError("dot_url 必须为 https://chatgpt.com 下的链接。")
    if not c["window_title_contains"].strip():
        raise ValueError("窗口标题匹配项不能为空。")
    if c["start_button"] and c["start_button"] == c["end_button"]:
        raise ValueError("开始和结束按钮名称必须不同。")
    return c

class Controller:
    def __init__(self, c):
        self.c = c

    def windows(self):
        from pywinauto import Desktop
        key = self.c["window_title_contains"].casefold()
        return [w for w in Desktop(backend="uia").windows()
                if w.is_visible() and (w.window_text().casefold() == key if self.c.get("window_title_exact") else key in w.window_text().casefold())]

    def list_buttons(self):
        windows = self.windows()
        if not windows:
            print("没有找到匹配窗口。请先打开 Dot 聊天，或修改 config.json 的窗口标题。")
        for w in windows:
            print("\n窗口:", w.window_text())
            for b in w.descendants(control_type="Button"):
                if b.is_visible() and b.window_text().strip():
                    print("  按钮:", repr(b.window_text()))

    def _button_matches(self, w, name, enabled=True):
        parent_name = self.c.get("start_button_parent" if name == self.c.get("start_button") else
                                 "end_button_parent" if name == self.c.get("end_button") else "", "")
        return [b for b in w.descendants(control_type="Button")
                if b.is_visible() and (not enabled or b.is_enabled()) and b.window_text() == name
                and (not parent_name or b.parent().window_text() == parent_name)]

    def _dot_matches(self, w):
        name = self.c.get("dot_chat_name", "dot")
        parent_name = self.c.get("dot_chat_parent", "\u804a\u5929\u5386\u53f2\u8bb0\u5f55")
        matches = []
        for item in w.descendants(control_type="ListItem"):
            if item.window_text() != name or not item.is_visible() or not item.is_enabled():
                continue
            ancestor = item
            for _ in range(5):
                ancestor = ancestor.parent()
                if ancestor.window_text() == parent_name:
                    matches.append(item)
                    break
        return matches

    def _focus(self, w):
        if w.is_minimized():
            w.restore()
        w.set_focus()
        time.sleep(0.25)

    def _checked_click(self, w, find):
        # Reacquire live control after foreground activation; no saved coordinates.
        from pywinauto import Desktop, mouse, keyboard
        import win32gui
        self._focus(w)
        desktop = Desktop(backend="uia")
        deadline = time.monotonic() + 5.0
        last_reason = "target not yet available"
        while time.monotonic() < deadline:
            if win32gui.GetForegroundWindow() != w.handle:
                last_reason = "ChatGPT is not foreground"
                time.sleep(0.25)
                continue
            matches = find(w)
            if len(matches) != 1:
                last_reason = "target missing or not unique"
                time.sleep(0.25)
                continue
            target = matches[0]
            rect = target.rectangle()
            if rect.width() <= 0 or rect.height() <= 0:
                last_reason = "invalid target bounds"
                time.sleep(0.25)
                continue
            x, y = (rect.left + rect.right)//2, (rect.top + rect.bottom)//2
            try:
                root = win32gui.GetAncestor(win32gui.WindowFromPoint((x, y)), 2)
                if root != w.handle:
                    last_reason = "target is covered by another window"
                    time.sleep(0.25)
                    continue
                hit = desktop.from_point(x, y)
                for _ in range(12):
                    if hit is None:
                        break
                    same = hit.element_info == target.element_info
                    # Electron can recreate an equivalent UIA element. Require exact
                    # live name, control type, parent name and rectangle in that case.
                    if not same and hit.element_info.control_type == target.element_info.control_type:
                        same = (hit.window_text() == target.window_text()
                                and hit.parent().window_text() == target.parent().window_text()
                                and hit.rectangle() == rect)
                    if same:
                        if win32gui.GetForegroundWindow() != w.handle:
                            break
                        if win32gui.GetAncestor(win32gui.WindowFromPoint((x, y)), 2) != w.handle:
                            break
                        # The verified live screen point is clicked, not a hard-coded offset.
                        mouse.click(button="left", coords=(x,y))
                        print("Verified exact live control clicked.", flush=True)
                        return True
                    try:
                        hit = hit.parent()
                    except Exception:
                        break
                last_reason = "UIA did not resolve the exact target"
            except Exception as exc:
                last_reason = type(exc).__name__
            # A focused semantic control can also be activated without coordinates.
            try:
                e = target.element_info.element
                if e.CurrentIsKeyboardFocusable:
                    target.set_focus()
                    time.sleep(0.15)
                    if e.CurrentHasKeyboardFocus and win32gui.GetForegroundWindow() == w.handle:
                        keyboard.send_keys("{ENTER}")
                        print("Verified focused control activated.", flush=True)
                        return True
            except Exception:
                pass
            time.sleep(0.25)
        print("No click:", last_reason, flush=True)
        return False

    def invoke_exact(self, name):
        if not name.strip():
            return False
        try:
            windows = self.windows()
            if len(windows) != 1:
                print("No action: ChatGPT window missing or ambiguous.")
                return False
            w = windows[0]
            self._focus(w)
            matches = self._button_matches(w, name)
            if len(matches) != 1:
                print("No action: button missing, disabled, or ambiguous.")
                return False
            try:
                matches[0].invoke()
                return True
            except Exception as exc:
                if type(exc).__name__ != "NoPatternInterfaceError":
                    raise
                print("Invoke unavailable; checking exact control for mouse click.")
                return self._checked_click(w, lambda window: self._button_matches(window, name))
        except Exception as exc:
            print("No action:", type(exc).__name__, str(exc))
            return False

    def call_status(self):
        """Read-only: active, idle, closed, or unknown. Never clicks or focuses."""
        try:
            ws=self.windows()
            if not ws:
                return "closed"
            if len(ws)!=1:
                return "unknown"
            w=ws[0]
            end=self._button_matches(w,self.c["end_button"],enabled=False)
            start=self._button_matches(w,self.c["start_button"],enabled=False)
            if len(end)==1:
                return "active"
            if len(end)==0 and len(start)==1 and start[0].is_enabled():
                return "idle"
        except Exception:
            pass
        return "unknown"

    def _ensure_window(self):
        import os
        windows = self.windows()
        if len(windows) == 1:
            return windows[0]
        if windows:
            print("No action: multiple ChatGPT windows.")
            return None
        app_id = self.c.get("desktop_app_id", "")
        if app_id != "OpenAI.Codex_2p2nqsd0c76g0!App":
            print("No valid installed desktop app ID configured.")
            return None
        # Windows packaged-app activation; opens or reuses the existing app.
        os.startfile("shell:AppsFolder\\" + app_id)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            windows = self.windows()
            if len(windows) == 1:
                return windows[0]
            if len(windows) > 1:
                return None
            time.sleep(0.5)
        return None

    def start(self):
        try:
            w = self._ensure_window()
            if w is None:
                print("Could not locate the ChatGPT desktop window.")
                return False
            self._focus(w)
            deadline = time.monotonic() + 25
            navigated = False
            while time.monotonic() < deadline:
                starts = self._button_matches(w, self.c["start_button"], enabled=False)
                if len(starts) == 1:
                    if not starts[0].is_enabled():
                        print("The call button is disabled (possibly already in a call).")
                        return False
                    if self.invoke_exact(self.c["start_button"]):
                        print("Call button activated; verify the call connects.")
                        return True
                    return False
                if len(starts) > 1:
                    print("Call button ambiguous; no click.")
                    return False
                if not navigated and len(self._dot_matches(w)) == 1:
                    if not self._checked_click(w, self._dot_matches):
                        return False
                    navigated = True
                    time.sleep(0.3)
                time.sleep(0.35)
            print("Dot chat or call button unavailable; open the Dot chat manually.")
        except Exception as exc:
            print("Desktop activation failed:", type(exc).__name__, str(exc))
        return False

    def stop(self):
        if self.invoke_exact(self.c["end_button"]):
            print("已触发配置的结束按钮，请确认通话结束。")
            return True
        print("请手动结束通话，再说“恢复待机”。")
        return False

def transition(state, command, controller, dry=False):
    if state == "待机" and command == "wake":
        print("检测到唤醒词")
        if not dry and not controller.start():
            return state
        return "对话/待确认"
    if state != "待机" and command == "stop":
        print("检测到退出指令")
        return "待机" if dry or controller.stop() else state
    if state != "待机" and command == "reset":
        print("已恢复待机（请确认通话已手动结束）")
        return "待机"
    return state

def listen(c, dry=False):
    import sounddevice as sd
    from vosk import Model, KaldiRecognizer, SetLogLevel
    SetLogLevel(-1)
    model = BASE / c["model_dir"]
    if not model.is_dir():
        raise FileNotFoundError("缺少中文模型。请运行 install.bat。")
    rec = KaldiRecognizer(Model(str(model)), 16000)
    rec.SetWords(True)
    packets = queue.Queue(maxsize=32)
    def callback(indata, frames, t, status):
        try:
            packets.put_nowait(bytes(indata))
        except queue.Full:
            # Drop an old audio block instead of retaining speech indefinitely.
            try:
                packets.get_nowait()
                packets.put_nowait(bytes(indata))
            except (queue.Empty, queue.Full):
                pass
    ctl = Controller(c)
    state = "待机"
    last = 0.0
    print("本地唤醒已启动（" + ("测试模式，不打开/关闭任何程序" if dry else "正式运行") + "）。")
    print("待机：小爱同学。结束：小爱同学退出 / 小爱同学挂断 / 结束通话。Ctrl+C 完全停止监听。")
    print("请使用耳机降低回声误触发。仅在你明确运行此窗口时监听，不开机自启。")
    with sd.RawInputStream(samplerate=16000, blocksize=4000,
                           device=c["microphone_device"], dtype="int16",
                           channels=1, callback=callback):
        while True:
            data = packets.get()
            if rec.AcceptWaveform(data):
                command = classify(json.loads(rec.Result()), float(c["min_confidence"]))
                now = time.monotonic()
                if command and now-last >= 2:
                    new = transition(state, command, ctl, dry)
                    if new != state:
                        state, last = new, now
                        print("状态:", state, flush=True)

def main():
    p = argparse.ArgumentParser(description="本地中文 Dot 唤醒原型")
    p.add_argument("--list-buttons", action="store_true", help="只列出可访问按钮，不点击")
    p.add_argument("--list-devices", action="store_true")
    p.add_argument("--dry-run", action="store_true", help="只测试语音识别，不操作程序")
    args = p.parse_args()
    if sys.platform != "win32":
        raise SystemExit("本程序的运行入口需要 Windows；逻辑测试可在其他平台执行。")
    c = config()
    if args.list_buttons:
        Controller(c).list_buttons()
    elif args.list_devices:
        import sounddevice as sd
        print(sd.query_devices())
    else:
        listen(c, args.dry_run)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n监听已停止。")
    except Exception as e:
        print("\n运行失败:", e)
        sys.exit(1)

"""Dot Wake desktop frontend, with a separate local microphone worker."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback
import time
import re
import codecs

APP_VERSION = "3.3.0"
SOURCE = Path(__file__).resolve().parent
BUNDLE = Path(getattr(sys, "_MEIPASS", SOURCE))
FROZEN = bool(getattr(sys, "frozen", False))
HOME = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "DotWake"
MODEL = "sherpa-onnx-kws-zipformer-wenetspeech-3.3M-2024-01-01"
SETTINGS = HOME / "settings.json"
LOG = HOME / "listener.log"
AUTOSTART_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_NAME = "DotWake"

def startup_command():
    exe = Path(sys.executable)
    if FROZEN:
        args = [str(exe), "--autostart"]
    else:
        pyw = exe.with_name("pythonw.exe")
        if pyw.is_file():
            exe = pyw
        args = [str(exe), str(SOURCE / "wake_gui.py"), "--autostart"]
    return subprocess.list2cmdline(args)

def startup_enabled():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_KEY) as key:
            value, _ = winreg.QueryValueEx(key, AUTOSTART_NAME)
            return bool(value)
    except FileNotFoundError:
        return False

def set_startup(enabled):
    import winreg
    if enabled:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, AUTOSTART_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, AUTOSTART_NAME, 0, winreg.REG_SZ, startup_command())
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, AUTOSTART_NAME)
        except FileNotFoundError:
            pass

ENGINE_DEFAULTS = {"sherpa-onnx": 0.080, "Vosk": 0.500}
DEFAULT = {"wake_word": "小爱同学", "engine": "sherpa-onnx", "threshold": 0.080}

def init_home():
    HOME.mkdir(parents=True, exist_ok=True)
    config = HOME / "config.json"
    if not config.exists():
        example = BUNDLE / "config.example.json"
        config.write_bytes((example if example.exists() else BUNDLE / "config.json").read_bytes())
    os.environ["DOT_WAKE_HOME"] = str(HOME)
    os.environ["DOT_WAKE_MODEL_DIR"] = str(BUNDLE / MODEL)
    os.environ["DOT_WAKE_VOSK_MODEL_DIR"] = str(BUNDLE / "vosk-model-small-cn-0.22")

def load_settings():
    try:
        saved=json.loads(SETTINGS.read_text(encoding="utf-8"))
        if "engine" not in saved: saved["threshold"]=ENGINE_DEFAULTS["sherpa-onnx"]
        return {**DEFAULT, **saved}
    except (OSError, ValueError, TypeError):
        return DEFAULT.copy()

def validate(word, threshold, engine="sherpa-onnx"):
    word=word.strip()
    if not re.fullmatch(r"[㐀-鿿]{2,12}",word):
        raise ValueError("唤醒词请输入 2–12 个中文汉字。")
    if engine not in ENGINE_DEFAULTS:
        raise ValueError("请选择有效的识别引擎。")
    threshold=float(threshold)
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("阈值必须在 0.000–1.000 之间。")
    return {"wake_word":word,"engine":engine,"threshold":threshold}

def save_settings(data):
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(SETTINGS)

def worker_args(data, test):
    command = [sys.executable]
    if not FROZEN:
        command.append(str(SOURCE / "wake_gui.py"))
    return command + ["--worker", "--wake-word", data["wake_word"],
                      "--threshold", str(data["threshold"]), "--engine", data["engine"], "--test" if test else "--live"]

def run_worker(args):
    init_home()
    with LOG.open("w", encoding="utf-8", buffering=1) as log:
        sys.stdout = sys.stderr = log
        try:
            import kws_wake
            cfg = validate(args.wake_word, args.threshold, args.engine)
            print("引擎：",cfg["engine"],"唤醒词：",cfg["wake_word"],"阈值：",cfg["threshold"],flush=True)
            if cfg["engine"]=="Vosk":
                import vosk_wake
                vosk_wake.listen(args.test,cfg["threshold"],cfg["wake_word"])
            else:
                kws_wake.prepare_wake_word(cfg["wake_word"])
                kws_wake.listen(args.test,cfg["threshold"])
        except KeyboardInterrupt:
            print("已停止本地监听。", flush=True)
        except BaseException:
            traceback.print_exc()
            return 1
    return 0

def selftest():
    init_home()
    report = {"frozen": FROZEN, "model_dir": os.environ["DOT_WAKE_MODEL_DIR"]}
    try:
        import tkinter as tk
        import sounddevice
        import sherpa_onnx
        import pywinauto
        import win32gui
        import kws_wake
        root = tk.Tk()
        root.withdraw()
        root.update_idletasks()
        root.destroy()
        kws_wake.prepare_wake_word("小爱同学")
        model = kws_wake.make_spotter("wake", .20)
        assert model.create_stream() is not None
        kws_wake.prepare_wake_word("你好助手")
        model2 = kws_wake.make_spotter("wake", .20)
        assert model2.create_stream() is not None
        kws_wake.prepare_wake_word(load_settings().get("wake_word", "小爱同学"))
        import vosk_wake
        vm=vosk_wake.load_model()
        vr,parts=vosk_wake.make_recognizer(vm,16000,"小爱同学")
        report["vosk_grammar"]=parts
        report["ok"] = True
        report["checks"] = ["Tk window", "sounddevice import", "pywinauto import",
                            "packaged model", "two configurable keywords", "Vosk model and recognizer"]
    except BaseException:
        report["ok"] = False
        report["error"] = traceback.format_exc()
    (HOME / "selftest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1

THEMES = {
    "light": {
        "bg":"#F1F5F9","card":"#FFFFFF","text":"#142437","muted":"#51657B",
        "border":"#DAE4ED","field":"#F7F9FC","hover":"#E7EEF6",
        "accent":"#087E76","accent_hover":"#066760","accent_text":"#FFFFFF",
        "inactive":"#64748B","disabled":"#94A3B8","positive":"#087E76",
        "warning":"#9A5904","error":"#B42318","selection":"#CBECE8",
        "log":"#F7F9FC","focus":"#168F86",
    },
    "dark": {
        "bg":"#101722","card":"#1B2736","text":"#E8F0F7","muted":"#A9BACC",
        "border":"#33475D","field":"#243448","hover":"#30465C",
        "accent":"#28C9B5","accent_hover":"#65DDCE","accent_text":"#062D2B",
        "inactive":"#9BAEC3","disabled":"#73869B","positive":"#49D9C5",
        "warning":"#F7BA65","error":"#FF938A","selection":"#345C62",
        "log":"#142031","focus":"#37C8B9",
    },
}
THEME_LABELS = {"system":"跟随系统","light":"浅色","dark":"深色"}

def normalize_theme(value):
    return value if isinstance(value,str) and value in THEME_LABELS else "system"

def system_theme():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            value,_=winreg.QueryValueEx(key,"AppsUseLightTheme")
        return "light" if value else "dark"
    except (OSError,ImportError):
        return "light"

def resolve_theme(mode):
    normalized=normalize_theme(mode)
    return system_theme() if normalized=="system" else normalized

def set_title_theme(window,dark):
    # Change only this application's native title bar; never alter Windows preferences.
    try:
        import ctypes
        hwnd=ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        value=ctypes.c_int(int(dark))
        for attribute in (20,19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd,attribute,ctypes.byref(value),ctypes.sizeof(value))==0:
                break
    except Exception:
        pass

def launch_gui(autostart=False):
    import tkinter as tk
    from tkinter import ttk, messagebox
    import msvcrt
    init_home()
    lock = (HOME / "gui.lock").open("a+b")
    try:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock.close()
        if autostart: return
        root = tk.Tk(); root.withdraw()
        messagebox.showinfo("Dot 唤醒", "唤醒界面已打开，请使用原来的窗口。")
        root.destroy(); return
    root=tk.Tk()
    timers=set()
    def later(ms,fn):
        token=[None]
        def run():
            timers.discard(token[0]);fn()
        token[0]=root.after(ms,run);timers.add(token[0]);return token[0]
    def cancel_timers(event):
        if event.widget==root:
            for timer in tuple(timers):
                try:root.after_cancel(timer)
                except tk.TclError:pass
            timers.clear()
    root.bind("<Destroy>",cancel_timers,add="+")
    root.title(f"DotWake · v{APP_VERSION}")
    root.geometry("880x620")
    root.minsize(760,565)
    try:root.iconbitmap(str(BUNDLE/"app.ico"))
    except tk.TclError:pass
    style=ttk.Style(root)
    style.theme_use("clam")
    cfg=load_settings()
    theme_mode=tk.StringVar(value=normalize_theme(cfg.get("theme","system")))
    theme_choice=tk.StringVar(value=THEME_LABELS[theme_mode.get()])
    applied_theme=None
    applied_palette={}
    auto_update=tk.BooleanVar(value=bool(cfg.get("auto_check_updates",True)))
    wake=tk.StringVar(value=cfg["wake_word"]); threshold=tk.DoubleVar(value=cfg["threshold"])
    engine=tk.StringVar(value=cfg["engine"] if cfg["engine"] in ENGINE_DEFAULTS else "sherpa-onnx")
    engine_last={**ENGINE_DEFAULTS,**cfg.get("engine_thresholds",{})};engine_last[engine.get()]=cfg["threshold"]
    previous_engine=engine.get(); hint=tk.StringVar(value="")
    value=tk.StringVar(value=f"{threshold.get():.3f}")
    state=tk.StringVar(value="已停止")
    detail=tk.StringVar(value="保存后开始监听即可生效")
    proc=None; log_offset=0; log_tail=""; stopping=False; decoder=codecs.getincrementaldecoder("utf-8")("replace")
    shell=ttk.Frame(root,padding=(20,14));shell.pack(fill="both",expand=True)
    top=ttk.Frame(shell,style="Header.TFrame");top.pack(fill="x",pady=(0,13))
    top.columnconfigure(0,weight=1)
    identity=ttk.Frame(top,style="Header.TFrame");identity.grid(row=0,column=0,sticky="w")
    ttk.Label(identity,text="DotWake",style="Brand.TLabel").pack(side="left")
    ttk.Label(identity,text=f"v{APP_VERSION}",style="Version.TLabel").pack(side="left",padx=(10,0),pady=(4,0))
    nav=ttk.Frame(top,style="Header.TFrame");nav.grid(row=0,column=1,sticky="e")
    ttk.Label(top,text="本地语音唤醒 · 双引擎 · 隐私优先",style="HeaderMuted.TLabel").grid(row=1,column=0,sticky="w",pady=(4,0))
    appearance=ttk.Frame(top,style="Header.TFrame");appearance.grid(row=1,column=1,sticky="e",pady=(4,0))
    ttk.Label(appearance,text="主题",style="HeaderMuted.TLabel").pack(side="left",padx=(0,6))
    themebox=ttk.Combobox(appearance,textvariable=theme_choice,values=list(THEME_LABELS.values()),state="readonly",width=10)
    themebox.pack(side="left")

    hero=ttk.Frame(shell,style="Card.TFrame",padding=(16,13));hero.pack(fill="x",pady=(0,12))
    hero.columnconfigure(0,weight=1)
    ttk.Label(hero,text="运行状态",style="Muted.TLabel").grid(row=0,column=0,sticky="w")
    statusline=ttk.Frame(hero,style="Surface.TFrame");statusline.grid(row=1,column=0,sticky="w",pady=(3,0))
    dot=ttk.Label(statusline,text="●",style="StatusDot.TLabel");dot.pack(side="left",padx=(0,8))
    badge=ttk.Label(statusline,textvariable=state,style="Status.TLabel");badge.pack(side="left")
    ttk.Label(hero,textvariable=detail,style="Muted.TLabel",wraplength=330).grid(row=2,column=0,sticky="w",pady=(3,0))
    actions=ttk.Frame(hero,style="Surface.TFrame");actions.grid(row=0,column=1,rowspan=3,sticky="e",padx=(12,0))

    workspace=ttk.Frame(shell);workspace.pack(fill="both",expand=True)
    workspace.columnconfigure(0,weight=3);workspace.columnconfigure(1,weight=2);workspace.rowconfigure(0,weight=1)
    card=ttk.Frame(workspace,style="Card.TFrame",padding=(16,13));card.grid(row=0,column=0,sticky="nsew",padx=(0,10))
    card.columnconfigure(0,weight=1);card.columnconfigure(1,weight=1)
    ttk.Label(card,text="唤醒设置",style="Section.TLabel").grid(row=0,column=0,columnspan=2,sticky="w",pady=(0,9))
    ttk.Label(card,text="唤醒词 · 2–12 个汉字",style="FieldLabel.TLabel").grid(row=1,column=0,sticky="w",padx=(0,12))
    ttk.Label(card,text="识别引擎",style="FieldLabel.TLabel").grid(row=1,column=1,sticky="w")
    entry=ttk.Entry(card,textvariable=wake,font=("Microsoft YaHei UI",11));entry.grid(row=2,column=0,sticky="ew",padx=(0,12),pady=(4,9))
    enginebox=ttk.Combobox(card,textvariable=engine,values=list(ENGINE_DEFAULTS),state="readonly",width=15)
    enginebox.grid(row=2,column=1,sticky="ew",pady=(4,9))
    ttk.Label(card,textvariable=hint,style="Muted.TLabel",wraplength=380).grid(row=3,column=0,columnspan=2,sticky="w",pady=(0,10))
    def change_engine(event=None):
        nonlocal previous_engine
        try:engine_last[previous_engine]=threshold.get()
        except Exception:pass
        previous_engine=engine.get()
        threshold.set(engine_last.get(previous_engine,ENGINE_DEFAULTS[previous_engine]))
        update_hint()
    def update_hint():
        hint.set("sherpa-onnx · 关键词声学阈值，推荐 0.080" if engine.get()=="sherpa-onnx" else "Vosk · 完整唤醒词的最低置信度，推荐 0.500")
    enginebox.bind("<<ComboboxSelected>>",change_engine);update_hint()
    thresholdhead=ttk.Frame(card,style="Surface.TFrame");thresholdhead.grid(row=4,column=0,sticky="w")
    ttk.Label(thresholdhead,text="识别阈值",style="FieldLabel.TLabel").pack(side="left",padx=(0,10))
    def reset_default():
        threshold.set(ENGINE_DEFAULTS[engine.get()])
    ttk.Button(thresholdhead,text="恢复推荐值",style="Link.TButton",command=reset_default).pack(side="left")
    spin=ttk.Spinbox(card,from_=0.0,to=1.0,increment=.001,textvariable=threshold,format="%.3f",width=10)
    spin.grid(row=4,column=1,sticky="e")
    slider=ttk.Scale(card,from_=0.0,to=1.0,variable=threshold,orient="horizontal",
                     command=lambda v: threshold.set(round(float(v),3)))
    slider.grid(row=5,column=0,columnspan=2,sticky="ew",pady=(5,1))
    hints=ttk.Frame(card,style="Surface.TFrame");hints.grid(row=6,column=0,columnspan=2,sticky="ew")
    ttk.Label(hints,text="更灵敏 · 0",style="Muted.TLabel").pack(side="left")
    ttk.Label(hints,text="1 · 更严格",style="Muted.TLabel").pack(side="right")
    ttk.Separator(card,orient="horizontal").grid(row=7,column=0,columnspan=2,sticky="ew",pady=(10,8))
    prefs=ttk.Frame(card,style="Surface.TFrame");prefs.grid(row=8,column=0,columnspan=2,sticky="ew")
    startup_var=tk.BooleanVar(value=startup_enabled())
    ttk.Checkbutton(prefs,text="开机自启动",variable=startup_var,command=lambda:toggle_startup()).pack(side="left",padx=(0,14))
    ttk.Checkbutton(prefs,text="启动时检查更新",variable=auto_update,command=lambda:save()).pack(side="left")
    ttk.Button(prefs,text="保存设置",style="Secondary.TButton",command=lambda:save()).pack(side="right")
    logframe=ttk.Frame(workspace,style="Card.TFrame",padding=(14,11));logframe.grid(row=0,column=1,sticky="nsew")
    logheader=ttk.Frame(logframe,style="Surface.TFrame");logheader.pack(fill="x",pady=(0,7))
    ttk.Label(logheader,text="运行日志",style="Section.TLabel").pack(side="left")
    ttk.Label(logheader,text="本地记录",style="Muted.TLabel").pack(side="right")
    logbody=ttk.Frame(logframe,style="Surface.TFrame");logbody.pack(fill="both",expand=True)
    logbox=tk.Text(logbody,wrap="word",width=28,height=8,font=("Consolas",10),relief="flat",bd=0,padx=9,pady=8)
    logbox.pack(side="left",fill="both",expand=True)
    scroll=ttk.Scrollbar(logbody,command=logbox.yview);scroll.pack(side="right",fill="y")
    logbox.configure(yscrollcommand=scroll.set,state="disabled")
    ttk.Label(shell,text="通话时释放本地麦克风  ·  关闭窗口或停止按钮可结束监听",style="HeaderMuted.TLabel",wraplength=650).pack(anchor="w",pady=(8,0))

    def refresh_status(*_):
        p=applied_palette or THEMES["light"]
        label=state.get()
        tone=p["error"] if any(x in label for x in ("失败","错误")) else p["warning"] if any(x in label for x in ("启动中","停止中","通话中","重试")) else p["inactive"] if "已停止" in label else p["positive"]
        style.configure("StatusDot.TLabel",background=p["card"],foreground=tone,font=("Segoe UI",16,"bold"))
        style.configure("Status.TLabel",background=p["card"],foreground=tone,font=("Microsoft YaHei UI",17,"bold"))

    def themed_text(widget,p):
        try:widget.configure(bg=p["log"],fg=p["text"],insertbackground=p["text"],selectbackground=p["selection"],selectforeground=p["text"],highlightbackground=p["border"],highlightcolor=p["focus"])
        except tk.TclError:pass

    def paint_native(window,p,dark):
        try:
            window.configure(bg=p["bg"])
            set_title_theme(window,dark)
        except tk.TclError:pass

    def apply_theme(force=False):
        nonlocal applied_theme,applied_palette
        resolved=resolve_theme(theme_mode.get())
        if not force and resolved==applied_theme:return
        applied_theme=resolved;p=THEMES[resolved];applied_palette=p
        style.configure(".",font=("Microsoft YaHei UI",10),background=p["bg"],foreground=p["text"],bordercolor=p["border"],lightcolor=p["border"],darkcolor=p["border"],focuscolor=p["focus"])
        for name in ("TFrame","Header.TFrame"):
            style.configure(name,background=p["bg"])
        style.configure("Card.TFrame",background=p["card"],bordercolor=p["border"],relief="solid",borderwidth=1)
        style.configure("Surface.TFrame",background=p["card"],borderwidth=0)
        style.configure("TLabel",background=p["card"],foreground=p["text"])
        style.configure("Brand.TLabel",background=p["bg"],foreground=p["text"],font=("Segoe UI",23,"bold"))
        style.configure("Version.TLabel",background=p["bg"],foreground=p["accent"],font=("Segoe UI",10,"bold"))
        style.configure("HeaderMuted.TLabel",background=p["bg"],foreground=p["muted"],font=("Microsoft YaHei UI",9))
        style.configure("Muted.TLabel",background=p["card"],foreground=p["muted"],font=("Microsoft YaHei UI",9))
        style.configure("Section.TLabel",background=p["card"],foreground=p["text"],font=("Microsoft YaHei UI",12,"bold"))
        style.configure("FieldLabel.TLabel",background=p["card"],foreground=p["text"],font=("Microsoft YaHei UI",10,"bold"))
        for name in ("TButton","Secondary.TButton","Nav.TButton","Link.TButton"):
            style.configure(name,background=p["field"],foreground=p["text"],bordercolor=p["border"],padding=(10,6),relief="flat")
            style.map(name,background=[("active",p["hover"]),("pressed",p["selection"])],foreground=[("disabled",p["disabled"])])
        style.configure("Nav.TButton",background=p["bg"],padding=(9,5))
        style.configure("Link.TButton",background=p["card"],foreground=p["accent"],padding=(3,3))
        style.configure("Go.TButton",background=p["accent"],foreground=p["accent_text"],font=("Microsoft YaHei UI",11,"bold"),padding=(14,8),borderwidth=0)
        style.map("Go.TButton",background=[("disabled",p["border"]),("pressed",p["accent_hover"]),("active",p["accent_hover"])],foreground=[("disabled",p["disabled"])])
        for name in ("TEntry","TCombobox","TSpinbox"):
            style.configure(name,fieldbackground=p["field"],background=p["field"],foreground=p["text"],insertcolor=p["text"],arrowcolor=p["muted"],padding=5,bordercolor=p["border"],selectbackground=p["selection"],selectforeground=p["text"])
            style.map(name,fieldbackground=[("readonly",p["field"]),("disabled",p["bg"])],foreground=[("disabled",p["disabled"]),("readonly",p["text"])])
        style.configure("TCheckbutton",background=p["card"],foreground=p["text"],indicatorcolor=p["field"],indicatorbackground=p["field"])
        style.map("TCheckbutton",background=[("active",p["card"])],indicatorcolor=[("selected",p["accent"])])
        style.configure("Horizontal.TScale",background=p["card"],troughcolor=p["border"],sliderlength=19)
        style.configure("TSeparator",background=p["border"])
        style.configure("Vertical.TScrollbar",background=p["field"],troughcolor=p["card"],arrowcolor=p["muted"])
        style.configure("TNotebook",background=p["bg"],bordercolor=p["border"])
        style.configure("TNotebook.Tab",background=p["field"],foreground=p["text"],padding=(12,8))
        style.map("TNotebook.Tab",background=[("selected",p["card"]),("active",p["hover"])])
        root.option_add("*TCombobox*Listbox.background",p["field"])
        root.option_add("*TCombobox*Listbox.foreground",p["text"])
        root.option_add("*TCombobox*Listbox.selectBackground",p["selection"])
        root.option_add("*TCombobox*Listbox.selectForeground",p["text"])
        paint_native(root,p,resolved=="dark")
        def walk(w):
            for child in w.winfo_children():
                if isinstance(child,tk.Text):themed_text(child,p)
                if isinstance(child,tk.Toplevel):paint_native(child,p,resolved=="dark")
                walk(child)
        walk(root);refresh_status()
    def switch_theme(event=None):
        theme_mode.set(next((key for key,label in THEME_LABELS.items() if label==theme_choice.get()),"system"))
        apply_theme(True)
        try:
            saved=load_settings();saved["theme"]=theme_mode.get();save_settings(saved)
        except OSError as exc:
            messagebox.showerror("主题保存失败",str(exc),parent=root)
    def follow_system():
        if theme_mode.get()=="system":apply_theme()
        later(2000,follow_system)
    themebox.bind("<<ComboboxSelected>>",switch_theme)
    state.trace_add("write",refresh_status)
    apply_theme(True)
    later(2000,follow_system)
    def append(line):
        logbox.configure(state="normal")
        logbox.insert("end",line)
        if int(logbox.index("end-1c").split(".")[0])>250:
            logbox.delete("1.0","30.0")
        logbox.see("end");logbox.configure(state="disabled")
    def current():
        data=validate(wake.get(),threshold.get(),engine.get())
        engine_last[data["engine"]]=data["threshold"]
        data["engine_thresholds"]=dict(engine_last)
        data["auto_check_updates"]=auto_update.get()
        data["theme"]=theme_mode.get()
        return data
    def toggle_startup():
        try:
            enabled=startup_var.get()
            if enabled:
                save_settings(current())
            set_startup(enabled)
            detail.set("已启用开机自启动" if enabled else "已关闭开机自启动")
        except Exception as exc:
            startup_var.set(startup_enabled())
            messagebox.showerror("开机自启动设置失败",str(exc))
    def save():
        try:
            data=current();save_settings(data);detail.set("已保存，下次开始生效")
        except Exception as exc:
            messagebox.showerror("设置有误",str(exc))
    def set_running(running):
        for button in (start_btn,test_btn):
            button.configure(state="disabled" if running else "normal")
        stop_btn.configure(state="normal" if running else "disabled")
        entry.configure(state="disabled" if running else "normal")
        slider.configure(state="disabled" if running else "normal")
        spin.configure(state="disabled" if running else "normal")
        enginebox.configure(state="disabled" if running else "readonly")
    def start(test=False):
        nonlocal proc,log_offset,log_tail,stopping,decoder
        if proc and proc.poll() is None: return
        try:
            data=current();save_settings(data)
            LOG.write_text("",encoding="utf-8")
            log_offset=0;log_tail="";stopping=False;decoder=codecs.getincrementaldecoder("utf-8")("replace")
            logbox.configure(state="normal");logbox.delete("1.0","end");logbox.configure(state="disabled")
            proc=subprocess.Popen(worker_args(data,test),cwd=str(HOME),creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            state.set("启动中");detail.set("测试模式，不拨号" if test else "正式唤醒模式")
            set_running(True)
        except Exception as exc:
            messagebox.showerror("无法启动",str(exc));set_running(False)
    def stop():
        nonlocal stopping
        if proc and proc.poll() is None:
            stopping=True
            proc.terminate()
            state.set("停止中")
    def close():
        if proc and proc.poll() is None:
            if not messagebox.askokcancel("停止监听","关闭窗口会停止本地唤醒。继续吗？"):return
            proc.terminate()
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:proc.kill()
        root.destroy()
    def poll():
        nonlocal proc,log_offset,log_tail,stopping
        try:
            with LOG.open("rb") as f:
                f.seek(log_offset); data=f.read();log_offset=f.tell()
            if data:
                text=log_tail+decoder.decode(data,final=False)
                lines=text.splitlines(keepends=True)
                log_tail=""
                for line in lines:
                    if not line.endswith(("\n","\r")):log_tail=line;continue
                    append(line)
                    if "待机" in line: state.set("待机 · 正在监听")
                    if "检测到关键词" in line: state.set("识别到唤醒词")
                    if any(x in line for x in ("通话中","通话已打开","监听已暂停","通话状态未明")):
                        state.set("通话中 · 麦克风已释放")
                    if "重试" in line: state.set("重新尝试拨号")
                    if "Traceback" in line: state.set("运行失败")
        except OSError:pass
        if proc and proc.poll() is not None:
            code=proc.returncode;proc=None
            set_running(False)
            state.set("已停止" if stopping or code==0 else f"运行结束 · 错误 {code}")
            detail.set("可以调整设置后重新开始")
        later(200,poll)
    start_btn=ttk.Button(actions,text="开始唤醒",style="Go.TButton",command=lambda:start(False));start_btn.pack(side="left",padx=(0,7))
    test_btn=ttk.Button(actions,text="仅测试识别",command=lambda:start(True));test_btn.pack(side="left",padx=(0,7))
    stop_btn=ttk.Button(actions,text="停止",command=stop,state="disabled");stop_btn.pack(side="left",padx=(0,7))
    from queue import Queue, Empty
    import threading
    import webbrowser
    import update_check
    update_events=Queue()
    update_busy=False
    last_prompted=None
    update_btn=ttk.Button(nav,text="检查更新",style="Nav.TButton",command=lambda:check_updates(True))
    update_btn.pack(side="left",padx=(0,4))
    def check_updates(manual=False):
        nonlocal update_busy
        if update_busy:return
        update_busy=True
        update_btn.configure(state="disabled",text="检查中…")
        def task():
            try:update_events.put(("checked",manual,update_check.check_latest(APP_VERSION)))
            except Exception as exc:update_events.put(("check_error",manual,str(exc)))
        threading.Thread(target=task,daemon=True).start()
    def fetch_update(version):
        nonlocal update_busy
        update_busy=True
        update_btn.configure(state="disabled",text="下载中…")
        def task():
            try:update_events.put(("downloaded",True,update_check.download_installer(version,HOME,FROZEN)))
            except Exception as exc:update_events.put(("download_error",True,(version,str(exc))))
        threading.Thread(target=task,daemon=True).start()
    def handle_updates():
        nonlocal update_busy,last_prompted,proc
        try:
            kind,manual,result=update_events.get_nowait()
            update_busy=False
            update_btn.configure(state="normal",text="检查更新")
            if kind=="checked":
                if not result:
                    if manual:messagebox.showinfo("检查更新",f"当前 v{APP_VERSION} 已是最新版本。",parent=root)
                elif manual or result!=last_prompted:
                    last_prompted=result
                    if messagebox.askyesno("发现新版本",f"当前 v{APP_VERSION}，发现 v{result}。\n是否下载并校验新版安装包？",parent=root):
                        fetch_update(result)
            elif kind=="check_error":
                if manual and messagebox.askyesno("检查更新失败",result+"\n是否打开 GitHub 发行版页面？",parent=root):
                    webbrowser.open(update_check.RELEASES_URL)
            elif kind=="download_error":
                version,error=result
                if messagebox.askyesno("下载更新失败",error+"\n是否打开该版本的下载页面？",parent=root):
                    webbrowser.open(update_check.release_url(version))
            elif kind=="downloaded":
                target=Path(sys.executable).resolve().parent if FROZEN else SOURCE
                installed=FROZEN or ((target/"DotWake.exe").is_file() and (target/"runtime.txt").is_file() and not (target/".git").exists())
                if installed and messagebox.askyesno("安装更新",f"安装包已通过 SHA-256 校验。\n现在停止本地监听、关闭 DotWake 并打开更新安装器？\n原有设置将保留。",parent=root):
                    try:
                        if proc and proc.poll() is None:
                            proc.terminate()
                            try:proc.wait(timeout=3)
                            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=3)
                        subprocess.Popen([str(result),"--target",str(target)],cwd=str(result.parent))
                        root.destroy()
                        return
                    except Exception as exc:messagebox.showerror("无法启动安装器",str(exc),parent=root)
                elif not installed:
                    messagebox.showinfo("下载完成",f"已校验安装包：\n{result}\n源码目录不会被自动覆盖。",parent=root)
        except Empty:pass
        later(150,handle_updates)
    later(150,handle_updates)
    later(4000,lambda:check_updates(False) if auto_update.get() else None)
    docs_window=None
    docs_tabs=None
    def show_docs(start_tab=0):
        nonlocal docs_window,docs_tabs
        if docs_window is not None and docs_window.winfo_exists():
            docs_tabs.select(start_tab);docs_window.lift();docs_window.focus_force()
            return
        docs_window=tk.Toplevel(root)
        docs_window.title(f"DotWake v{APP_VERSION} | \u5e2e\u52a9\u4e0e\u7248\u672c")
        docs_window.geometry("740x600")
        docs_window.minsize(580,420)
        try:docs_window.iconbitmap(str(BUNDLE/"app.ico"))
        except tk.TclError:pass
        tabs=ttk.Notebook(docs_window);docs_tabs=tabs;tabs.pack(fill="both",expand=True,padx=12,pady=12)
        for label,filename in (("\u4f7f\u7528\u624b\u518c","USER_GUIDE.md"),("\u5173\u4e8e\u4e0e\u5386\u53f2\u7248\u672c","CHANGELOG.md")):
            pane=ttk.Frame(tabs,padding=10);tabs.add(pane,text=label)
            text=tk.Text(pane,wrap="word",font=("Microsoft YaHei UI",10),padx=10,pady=10)
            bar=ttk.Scrollbar(pane,command=text.yview);bar.pack(side="right",fill="y")
            text.pack(side="left",fill="both",expand=True);text.configure(yscrollcommand=bar.set)
            try:contents=(BUNDLE/filename).read_text(encoding="utf-8")
            except OSError:contents="\u672c\u5730\u8d44\u6599\u4e0d\u53ef\u7528\uff0c\u8bf7\u5728 GitHub \u4e0a\u67e5\u770b\u3002"
            text.insert("1.0",contents);text.configure(state="disabled")
        tabs.select(start_tab)
        links=ttk.Frame(docs_window);links.pack(fill="x",padx=12,pady=(0,12))
        ttk.Button(links,text="\u5f53\u524d\u7248\u672c\u53d1\u884c\u8bf4\u660e",command=lambda:webbrowser.open(update_check.release_url(APP_VERSION))).pack(side="left",padx=(0,8))
        ttk.Button(links,text="\u5168\u90e8 GitHub \u5386\u53f2\u7248\u672c",command=lambda:webbrowser.open(update_check.RELEASES_URL)).pack(side="left")
        ttk.Button(links,text="\u5173\u95ed",command=docs_window.destroy).pack(side="right")
        apply_theme(True)
    ttk.Button(nav,text="\u5e2e\u52a9",style="Nav.TButton",command=lambda:show_docs(0)).pack(side="left",padx=(0,4))
    ttk.Button(nav,text="\u5173\u4e8e",style="Nav.TButton",command=lambda:show_docs(1)).pack(side="left")
    root.protocol("WM_DELETE_WINDOW",close)
    later(200,poll)
    if autostart and startup_enabled():
        later(1500, lambda: start(False))
    root.mainloop()
    lock.close()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--worker",action="store_true")
    parser.add_argument("--autostart",action="store_true")
    parser.add_argument("--selftest",action="store_true")
    parser.add_argument("--wake-word",default=DEFAULT["wake_word"])
    parser.add_argument("--threshold",type=float,default=DEFAULT["threshold"])
    parser.add_argument("--engine",choices=list(ENGINE_DEFAULTS),default=DEFAULT["engine"])
    parser.add_argument("--test",action="store_true")
    parser.add_argument("--live",action="store_true")
    args=parser.parse_args()
    if args.selftest:return selftest()
    if args.worker:return run_worker(args)
    launch_gui(args.autostart)
    return 0

if __name__=="__main__":
    raise SystemExit(main())

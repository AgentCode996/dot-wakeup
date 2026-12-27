import os,sys,shutil,subprocess,threading,queue,json
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
SOURCE=Path(__file__).resolve().parent
FILES=("DotWake.exe","wake_gui.py","update_check.py","app.ico","USER_GUIDE.md","CHANGELOG.md","kws_wake.py","vosk_wake.py","dot_wake.py","config.json","install_model.py","requirements-gui.txt","README-GUI.txt")
HOME=Path(os.environ.get("LOCALAPPDATA",str(Path.home())))
DEFAULT=HOME/"Programs"/"DotWake"
def cli_python():
 p=Path(sys.executable);q=p.with_name("python.exe")
 return q if q.exists() else p
def run(py,args,cwd,emit):
 env=os.environ.copy();env.update(PYTHONIOENCODING="utf-8",PYTHONUTF8="1")
 with subprocess.Popen([str(py),*args],cwd=str(cwd),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                       text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as p:
  for line in p.stdout:emit(line.rstrip())
  if p.wait():raise RuntimeError("步骤失败: "+str(args[0])+"；请查看安装日志。")
def ready(py,dir):
 try:
  run(py,["-B","-c","import tkinter,sherpa_onnx,pypinyin,sounddevice,numpy,sentencepiece,pywinauto,win32gui,vosk; assert hasattr(sherpa_onnx,'KeywordSpotter') and hasattr(sherpa_onnx,'text2token')"],dir,lambda x:None)
  return True
 except Exception:return False
def install_to(dir,links,emit):
 dir=dir.resolve();dir.mkdir(parents=True,exist_ok=True)
 py=cli_python()
 state=dir/"runtime.txt"
 if state.is_file():
  existing=Path(state.read_text(encoding="utf-8-sig").strip())
  if existing.is_file() and ready(existing,dir):py=existing
 for name in FILES:
  dst=dir/name
  if name=="config.json" and dst.exists():continue
  shutil.copy2(SOURCE/name,dst)
 emit("主程序文件已安装。正在检查 Python 依赖。")
 if ready(py,dir):emit("现有 Python 环境已经可用，跳过 pip 安装。")
 else:
  venv=dir/".venv"/"Scripts"/"python.exe"
  if not venv.is_file():
   emit("创建独立虚拟环境，不修改系统 Python。")
   run(py,["-m","venv",str(dir/".venv")],dir,emit)
  py=venv
  if not ready(py,dir):
   emit("联网补齐缺失库…")
   run(py,["-m","pip","install","--disable-pip-version-check","-r",str(dir/"requirements-gui.txt")],dir,emit)
 if not ready(py,dir):raise RuntimeError("Python 依赖自检失败。")
 emit("检查中文唤醒模型，仅下载缺失文件。")
 run(py,["-B",str(dir/"install_model.py")],dir,emit)
 state.write_text(str(py),encoding="utf-8")
 emit("验证图形界面、自定义词和模型，不使用麦克风。")
 run(py,["-B",str(dir/"wake_gui.py"),"--selftest"],dir,emit)
 if links:
  try:
   code = "import sys; from pathlib import Path; import win32com.client; shell=win32com.client.Dispatch('WScript.Shell'); target=Path(sys.argv[1]); exec(\"for folder in ('Desktop','Programs'):\\n path=Path(shell.SpecialFolders(folder))/'Dot Wake.lnk'; s=shell.CreateShortcut(str(path));s.TargetPath=str(target);s.WorkingDirectory=str(target.parent);s.IconLocation=str(target)+',0';s.Description='DotWake';s.Save()\")"
   run(py,["-B","-c",code,str(dir/"DotWake.exe")],dir,emit)
  except Exception as ex:emit("快捷方式创建失败，可直接打开 DotWake.exe："+str(ex))
 emit("安装完成。")
def main():
 root=tk.Tk()
 try:root.iconbitmap(str(SOURCE/"app.ico"))
 except tk.TclError:pass
 root.title("Dot Wake v3.3.0 轻量安装程序");root.geometry("700x520");root.minsize(600,420);root.configure(bg="#eef3f6")
 dest=tk.StringVar(value=str(Path(sys.argv[2]) if len(sys.argv)==3 and sys.argv[1]=="--target" else DEFAULT));links=tk.BooleanVar(value=True);state=tk.StringVar(value="准备安装");q=queue.Queue();busy=False;installed=None
 top=tk.Frame(root,bg="#142a42",padx=20,pady=16);top.pack(fill="x")
 tk.Label(top,text="安装 Dot Wake",font=("Microsoft YaHei UI",21,"bold"),fg="white",bg="#142a42").pack(anchor="w")
 tk.Label(top,text="轻量安装 · 复用已有 Python · 缺少的依赖才下载",font=("Microsoft YaHei UI",10),fg="#b7d5de",bg="#142a42").pack(anchor="w")
 card=ttk.Frame(root,padding=15);card.pack(fill="x")
 ttk.Label(card,text="安装位置").pack(anchor="w")
 row=ttk.Frame(card);row.pack(fill="x",pady=6)
 ttk.Entry(row,textvariable=dest).pack(side="left",fill="x",expand=True)
 ttk.Button(row,text="浏览…",command=lambda:dest.set(filedialog.askdirectory() or dest.get())).pack(side="left",padx=5)
 ttk.Checkbutton(card,text="创建桌面和开始菜单快捷方式",variable=links).pack(anchor="w")
 action=ttk.Frame(card);action.pack(fill="x",pady=7)
 def start():
  nonlocal busy
  if busy:return
  try:
   dir=Path(dest.get()).resolve()
   if dir==dir.parent:raise ValueError("请选择专用文件夹。")
   if dir.exists() and any(dir.iterdir()) and not (dir/"wake_gui.py").exists():
    if not messagebox.askyesno("确认","此文件夹非空，建议选择专用目录。仍要继续？"):return
  except Exception as e:messagebox.showerror("路径有误",str(e));return
  l=links.get();busy=True;startbutton.configure(state="disabled");openbutton.configure(state="disabled");bar.start(12);state.set("安装中")
  def task():
   try:install_to(dir,l,lambda m:q.put(("line",m)));q.put(("done",str(dir)))
   except Exception as ex:q.put(("error",str(ex)))
  threading.Thread(target=task,daemon=True).start()
 startbutton=ttk.Button(action,text="检测并安装 / 修复",command=start);startbutton.pack(side="left")
 openbutton=ttk.Button(action,text="打开 Dot Wake",command=lambda:os.startfile(str(installed/"DotWake.exe")),state="disabled");openbutton.pack(side="left",padx=8)
 ttk.Label(card,textvariable=state).pack(anchor="w");bar=ttk.Progressbar(card,mode="indeterminate");bar.pack(fill="x",pady=5)
 log=tk.Text(root,wrap="word",bg="white",font=("Consolas",10));log.pack(fill="both",expand=True,padx=15,pady=10);log.configure(state="disabled")
 def poll():
  nonlocal busy,installed
  try:
   while True:
    kind,msg=q.get_nowait();log.configure(state="normal");log.insert("end",msg+"\n");log.see("end");log.configure(state="disabled")
    if kind=="done":
     installed=Path(msg);state.set("安装完成");openbutton.configure(state="normal")
    if kind=="error":state.set("安装未完成，可以重试");messagebox.showerror("安装失败",msg)
    if kind in ("done","error"):busy=False;bar.stop();startbutton.configure(state="normal")
  except queue.Empty:pass
  root.after(150,poll)
 def closing():
  if busy:messagebox.showinfo("安装中","请等待当前步骤完成。")
  else:root.destroy()
 root.protocol("WM_DELETE_WINDOW",closing);root.after(150,poll);root.mainloop()
if __name__=="__main__":main()

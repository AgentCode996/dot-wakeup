using System;using System.IO;using System.Diagnostics;using System.Windows.Forms;
class Launcher{[STAThread]static void Main(){try{
string dir=AppDomain.CurrentDomain.BaseDirectory;
if(!File.Exists(Path.Combine(dir,"wake_gui.py")))dir=Directory.GetParent(dir.TrimEnd('\\')).FullName;
string script=Path.Combine(dir,"wake_gui.py");
if(!File.Exists(script))throw new Exception("找不到主程序，请运行 DotWakeSetup.exe 安装。");
string runtime=Path.Combine(dir,"runtime.txt"),py=File.Exists(runtime)?File.ReadAllText(runtime).Trim():Path.Combine(dir,".venv","Scripts","python.exe");
if(!File.Exists(py))throw new Exception("Python 环境未安装或已移动，请运行 DotWakeSetup.exe 修复。");
string pyw=Path.Combine(Path.GetDirectoryName(py),"pythonw.exe");if(File.Exists(pyw))py=pyw;
Process.Start(new ProcessStartInfo(py,"\""+script+"\""){WorkingDirectory=dir,UseShellExecute=false,CreateNoWindow=true});
}catch(Exception e){MessageBox.Show(e.Message,"Dot Wake",MessageBoxButtons.OK,MessageBoxIcon.Error);}}}
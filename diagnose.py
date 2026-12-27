import argparse, array, json, math, queue, sys, time
from pathlib import Path
import sounddevice as sd
from vosk import Model, KaldiRecognizer, SetLogLevel
BASE=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument("--device", type=int)
parser.add_argument("--list", action="store_true")
args=parser.parse_args()
if args.list:
    print(sd.query_devices()); sys.exit(0)
from dot_wake import config
c=config()
device=args.device if args.device is not None else c.get("microphone_device")
try:
    d=sd.query_devices(device,"input")
    rate=int(d["default_samplerate"])
    print("输入设备：",d["name"],"采样率：",rate,flush=True)
    model_dir=BASE/c.get("model_dir","vosk-model-small-cn-0.22")
    if not model_dir.is_dir():
        raise RuntimeError("未找到模型目录，请将本文件放在原 dot-wakeup 文件夹中。")
    SetLogLevel(-1)
    print("正在加载离线模型...",flush=True)
    rec=KaldiRecognizer(Model(str(model_dir)),rate)
    rec.SetWords(True)
    q=queue.Queue(maxsize=20)
    def cb(indata,frames,t,status):
        try: q.put_nowait(bytes(indata))
        except queue.Full: pass
    print("开始检测：请对电脑麦克风说“小爱同学”。仅在本屏显示；不记录、不上传。Ctrl+C停止。",flush=True)
    last=0; partial=""
    with sd.RawInputStream(samplerate=rate,device=device,channels=1,dtype="int16",blocksize=max(1,rate//4),callback=cb):
        while True:
            try: data=q.get(timeout=3)
            except queue.Empty:
                print("没有收到音频数据，请检查输入设备和麦克风权限。",flush=True)
                continue
            a=array.array("h",data)
            rms=math.sqrt(sum(v*v for v in a)/len(a)) if a else 0
            db=20*math.log10(max(1,rms)/32768)
            now=time.monotonic()
            if now-last>=1:
                print(f"麦克风音量: {db:.1f} dBFS",flush=True);last=now
            if rec.AcceptWaveform(data):
                r=json.loads(rec.Result())
                t=r.get("text","")
                if t:
                    conf=[w.get("conf",0) for w in r.get("result",[])]
                    print("最终识别:",t,"最低置信度:",round(min(conf),2) if conf else "无",flush=True)
                partial=""
            else:
                p=json.loads(rec.PartialResult()).get("partial","")
                if p and p!=partial:
                    print("识别中:",p,flush=True);partial=p
except KeyboardInterrupt:
    print("\n测试结束，麦克风已释放。",flush=True)
except Exception as e:
    print("诊断失败：",type(e).__name__,str(e),flush=True); sys.exit(1)

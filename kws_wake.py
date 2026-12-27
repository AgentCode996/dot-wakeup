"""Free local Mandarin wake-word upgrade for dot_wake.py."""
from __future__ import annotations
import os
import argparse, math, subprocess, sys, tarfile, time, urllib.request
from pathlib import Path
BASE=Path(os.environ.get("DOT_WAKE_HOME", str(Path(__file__).resolve().parent)))
MODEL="sherpa-onnx-kws-zipformer-wenetspeech-3.3M-2024-01-01"
MODEL_URL=f"https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/{MODEL}.tar.bz2"
MODEL_DIR=Path(os.environ.get("DOT_WAKE_MODEL_DIR", str(BASE/MODEL)))
PREFIX="epoch-12-avg-2-chunk-16-left-64.int8.onnx"
WAKE = ["\u5c0f\u7231\u540c\u5b66"]

def prepare_wake_word(phrase):
    """Generate only Mandarin wake tokens, validate before replacing files."""
    import re
    from sherpa_onnx import text2token
    phrase=phrase.strip()
    if not re.fullmatch(r"[\u3400-\u9fff]{2,12}", phrase):
        raise ValueError("Wake word must contain 2–12 Chinese characters.")
    table={line.split()[0] for line in (MODEL_DIR/"tokens.txt").read_text(encoding="utf-8").splitlines() if line.strip()}
    encoded=text2token([phrase],tokens=str(MODEL_DIR/"tokens.txt"),tokens_type="ppinyin",bpe_model=None,lexicon=None)
    if len(encoded)!=1 or not encoded[0] or any(token not in table for token in encoded[0]):
        raise ValueError("Wake word is not supported by the model's vocabulary.")
    BASE.mkdir(parents=True,exist_ok=True)
    dest=BASE/"kws_wake.txt"
    tmp=dest.with_suffix(".tmp")
    tmp.write_text(" ".join([*encoded[0],"@"+phrase])+"\n",encoding="utf-8")
    tmp.replace(dest)
    WAKE[:]=[phrase]
    return phrase

def setup():
    print("安装免费的本地唤醒引擎。网络只用于下载依赖和模型。",flush=True)
    import importlib.util
    packages = {"sherpa_onnx": "sherpa-onnx", "pypinyin": "pypinyin",
                "sounddevice": "sounddevice", "numpy": "numpy", "sentencepiece": "sentencepiece"}
    missing = [package for module, package in packages.items() if importlib.util.find_spec(module) is None]
    if missing:
        subprocess.run([sys.executable, "-m", "pip", "install", *missing], check=True)
    required=[MODEL_DIR/"tokens.txt"]+[MODEL_DIR/f"{part}-{PREFIX}" for part in ("encoder","decoder","joiner")]
    if not all(p.is_file() for p in required):
        archive=BASE/(MODEL+".tar.bz2")
        print("下载中文唤醒模型（GitHub 官方发布）...",flush=True)
        # Download to an incomplete temporary file, replace only after completion.
        partial=archive.with_suffix(".download")
        urllib.request.urlretrieve(MODEL_URL,partial)
        partial.replace(archive)
        with tarfile.open(archive,"r:bz2") as tf:
            tf.extractall(BASE,filter="data")
        archive.unlink()
    if not all(p.is_file() for p in required):
        raise RuntimeError("模型不完整，请再次运行安装。")
    prepare_wake_word(WAKE[0])
    print("安装成功。现在可以选择测试模式。",flush=True)

def make_spotter(name, threshold):
    import sherpa_onnx
    # Separate wake and stop vocabularies avoid prefix overlap in wake and stop phrases.
    return sherpa_onnx.KeywordSpotter(
        tokens=str(MODEL_DIR/"tokens.txt"),
        encoder=str(MODEL_DIR/f"encoder-{PREFIX}"),
        decoder=str(MODEL_DIR/f"decoder-{PREFIX}"),
        joiner=str(MODEL_DIR/f"joiner-{PREFIX}"),
        keywords_file=str(BASE/f"kws_{name}.txt"),
        num_threads=2, max_active_paths=4, keywords_score=1.5,
        keywords_threshold=threshold,num_trailing_blanks=2,provider="cpu")

def wait_for_idle(controller, launched=False, clock=time.monotonic, sleep=time.sleep):
    """No audio input is open here. Wait for call lifecycle to settle."""
    began=clock()
    saw_active=False
    idle_count=0
    last_notice=began
    while True:
        status=controller.call_status()
        if status=="active":
            if not saw_active:
                print("\u901a\u8bdd\u4e2d\uff1a\u5df2\u91ca\u653e\u672c\u5730\u9ea6\u514b\u98ce",flush=True)
            saw_active=True
            idle_count=0
        elif status in ("idle","closed"):
            idle_count+=1
            if idle_count>=2 and (saw_active or not launched or clock()-began>=15):
                return
        else:
            idle_count=0
        if clock()-last_notice>=20:
            print("\u7b49\u5f85\u901a\u8bdd\u7ed3\u675f\uff0c\u672c\u5730\u76d1\u542c\u6682\u505c",flush=True)
            last_notice=clock()
        sleep(1.0)

def await_activation(controller, launched, clock=time.monotonic, sleep=time.sleep):
    """Require affirmative UI evidence; retry only after definite idle/closed."""
    began=clock()
    stable_idle=0
    while True:
        status=controller.call_status()
        if status=="active":
            return "active"
        stable_idle=stable_idle+1 if status in ("idle","closed") else 0
        elapsed=clock()-began
        if stable_idle>=2 and elapsed>=(12 if launched else 2):
            return "failed"
        if elapsed>=20:
            return "unknown"
        sleep(1.0)

def start_and_confirm(controller, clock=time.monotonic, sleep=time.sleep):
    """At most two attempts. No microphone is open anywhere in this function."""
    for attempt in range(2):
        launched=controller.start()
        status=await_activation(controller,launched,clock,sleep)
        if status=="active":
            print("\u901a\u8bdd\u5df2\u6253\u5f00\uff0c\u9ea6\u514b\u98ce\u5df2\u91ca\u653e",flush=True)
            wait_for_idle(controller,launched=False,clock=clock,sleep=sleep)
            return True
        if status=="unknown":
            print("\u901a\u8bdd\u72b6\u6001\u672a\u660e\uff0c\u6682\u505c\u76d1\u542c\u4ee5\u907f\u514d\u91cd\u590d\u62e8\u53f7",flush=True)
            wait_for_idle(controller,launched=True,clock=clock,sleep=sleep)
            return False
        if attempt==0:
            print("\u672a\u786e\u8ba4\u5524\u9192\u6210\u529f\uff0c\u81ea\u52a8\u91cd\u8bd5\u4e00\u6b21",flush=True)
    print("\u4e24\u6b21\u5c1d\u8bd5\u90fd\u672a\u542f\u52a8\uff0c\u6062\u590d\u5524\u9192\u8bcd\u76d1\u542c",flush=True)
    return False

def listen(test,threshold):
    import sounddevice as sd
    from dot_wake import config, Controller
    c=config()
    d=c.get("microphone_device")
    device=sd.query_devices(d,"input")
    rate=int(device["default_samplerate"])
    wake=make_spotter("wake",threshold)
    print(f"KWS threshold: {threshold:.2f}",flush=True)
    ctl=Controller(c)
    print(f"\u9ea6\u514b\u98ce\uff1a{device['name']}\uff1b\u91c7\u6837\u7387\uff1a{rate}",flush=True)
    print("\u6a21\u5f0f\uff1a"+("\u53ea\u6d4b\u8bd5\u5524\u9192\u8bcd" if test else "\u4ec5\u542c\u5524\u9192\uff0c\u901a\u8bdd\u65f6\u91ca\u653e\u9ea6\u514b\u98ce"),flush=True)
    print("\u8bf4\u201c\u5c0f\u7231\u540c\u5b66\u201d\u5524\u9192\uff1b\u901a\u8bdd\u4e2d\u76f4\u63a5\u8bf4\u9000\u51fa\u3002Ctrl+C\u5b8c\u5168\u505c\u6b62\u3002",flush=True)
    if not test and ctl.call_status()=="active":
        wait_for_idle(ctl,launched=False)
    last_trigger=0.0
    while True:
        stream=wake.create_stream()
        triggered=False
        last_meter=0.0
        print("\u72b6\u6001\uff1a\u5f85\u673a\uff0c\u5c0f\u7231\u540c\u5b66\u76d1\u542c\u4e2d",flush=True)
        # Exit the audio context before clicking the call button.
        with sd.InputStream(device=d,channels=1,dtype="float32",samplerate=rate) as audio:
            while not triggered:
                samples,_=audio.read(max(1,rate//10))
                samples=samples.reshape(-1)
                now=time.monotonic()
                if now-last_meter>4:
                    rms=float((samples*samples).mean())**.5
                    print(f"\u72b6\u6001\uff1a\u5f85\u673a\uff5c\u9ea6\u514b\u98ce\uff1a{20*math.log10(max(rms,1e-6)):.0f} dBFS",flush=True)
                    last_meter=now
                stream.accept_waveform(rate,samples)
                while wake.is_ready(stream):
                    wake.decode_stream(stream)
                    result=wake.get_result(stream)
                    if not result: continue
                    wake.reset_stream(stream)
                    if result not in WAKE or now-last_trigger<2.0: break
                    last_trigger=now
                    print("\u68c0\u6d4b\u5230\u5173\u952e\u8bcd\uff1a",result,flush=True)
                    if test:
                        print("\u5524\u9192\u6d4b\u8bd5\u6210\u529f\uff0c\u7ee7\u7eed\u76d1\u542c",flush=True)
                    else:
                        triggered=True
                    break
        start_and_confirm(ctl)
        # The next loop creates a new stream: no buffered audio from the call.

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--setup",action="store_true")
    p.add_argument("--live",action="store_true",help="允许使用已配置的通话按钮；默认仅测试")
    p.add_argument("--threshold",type=float,default=.20)
    p.add_argument("--wake-word",default=WAKE[0])
    a=p.parse_args()
    if not 0<a.threshold<=1: p.error("threshold 必须在0和1之间")
    if a.setup:
        WAKE[:]=[a.wake_word]
        setup()
    else:
        prepare_wake_word(a.wake_word)
        listen(not a.live,a.threshold)
if __name__=="__main__":
    try: main()
    except KeyboardInterrupt: print("\n已停止监听。",flush=True)
    except Exception as e:
        print("\n运行失败:",type(e).__name__,str(e),flush=True);sys.exit(1)

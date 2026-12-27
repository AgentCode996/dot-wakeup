"""Second wake engine: Vosk Mandarin, only matches the configured phrase."""
import json, math, os, re, time
from pathlib import Path
MODEL_NAME="vosk-model-small-cn-0.22"
MODEL_DIR=Path(os.environ.get("DOT_WAKE_VOSK_MODEL_DIR",str(Path(__file__).resolve().parent/MODEL_NAME)))

def normalize(text):
    return re.sub(r"[\s，。！？、,.!?]+","",text)

def segment_word(model,word):
    """Use only words present in the model; prefer the longest valid segmentation."""
    paths={len(word):[]}
    for start in range(len(word)-1,-1,-1):
        for end in range(len(word),start,-1):
            if end in paths and model.vosk_model_find_word(word[start:end])>=0:
                paths[start]=[word[start:end]]+paths[end]
                break
    return paths.get(0)

def load_model():
    from vosk import Model,SetLogLevel
    SetLogLevel(-1)
    if not (MODEL_DIR/"conf"/"model.conf").is_file():
        raise FileNotFoundError("Vosk 中文模型未安装，请用安装器补齐。")
    return Model(str(MODEL_DIR))

def make_recognizer(model,rate,phrase):
    from vosk import KaldiRecognizer
    parts=segment_word(model,phrase)
    if parts:
        rec=KaldiRecognizer(model,rate,json.dumps([" ".join(parts),"[unk]"],ensure_ascii=False))
    else:
        rec=KaldiRecognizer(model,rate)
    rec.SetWords(True)
    try:rec.SetPartialWords(True)
    except AttributeError:pass
    return rec,parts

def matched(result,phrase,threshold,partial=False):
    key="partial" if partial else "text"
    words=result.get("partial_result" if partial else "result",[])
    if normalize(result.get(key,""))!=phrase or not words:return None
    values=[float(x.get("conf",0)) for x in words]
    confidence=min(values)
    return confidence if confidence>=threshold else None

def listen(test,threshold,phrase):
    import sounddevice as sd
    import numpy as np
    from dot_wake import Controller,config
    from kws_wake import start_and_confirm,wait_for_idle
    c=config();ctl=Controller(c);model=load_model()
    device=c.get("microphone_device")
    info=sd.query_devices(device,"input")
    rate=int(info["default_samplerate"])
    try:
        sd.check_input_settings(device=device,channels=1,dtype="int16",samplerate=16000)
        rate=16000
    except Exception:pass
    print("Vosk 中文模型；麦克风：",info["name"],"采样率：",rate,flush=True)
    print("唤醒词：",phrase,"置信度阈值：",f"{threshold:.6g}",flush=True)
    if not test and ctl.call_status()=="active":wait_for_idle(ctl,launched=False)
    last=0.0
    while True:
        rec,parts=make_recognizer(model,rate,phrase)
        print("状态：待机，Vosk 监听中（"+("限定唤醒词" if parts else "通用识别")+"）",flush=True)
        triggered=False;partial_count=0;last_meter=0.0
        with sd.RawInputStream(device=device,channels=1,dtype="int16",samplerate=rate) as audio:
            while not triggered:
                raw,_=audio.read(max(1,rate//10));data=bytes(raw);now=time.monotonic()
                if now-last_meter>=4:
                    pcm=np.frombuffer(data,dtype=np.int16).astype(np.float32)/32768.0
                    rms=float((pcm*pcm).mean())**.5 if pcm.size else 0.0
                    print(f"状态：待机｜麦克风：{20*math.log10(max(rms,1e-6)):.0f} dBFS",flush=True);last_meter=now
                if rec.AcceptWaveform(data):
                    score=matched(json.loads(rec.Result()),phrase,threshold);partial_count=0
                else:
                    score=matched(json.loads(rec.PartialResult()),phrase,threshold,partial=True)
                    partial_count=partial_count+1 if score is not None else 0
                    if partial_count<2:score=None
                if score is None or now-last<2:continue
                last=now
                print(f"检测到关键词：{phrase}，Vosk 置信度 {score:.3f}",flush=True)
                if test:
                    print("唤醒测试成功，继续监听",flush=True)
                    rec.Reset();partial_count=0
                else:triggered=True
        start_and_confirm(ctl)

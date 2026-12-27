from pathlib import Path
import hashlib, urllib.request,time
BASE=Path(__file__).resolve().parent
MODEL="sherpa-onnx-kws-zipformer-wenetspeech-3.3M-2024-01-01"
PREFIX="epoch-12-avg-2-chunk-16-left-64.int8.onnx"
FILES={"tokens.txt":(1627,"72316508d9119696145abc6f1f8cdc46287535c34e5ce7e595f845cb1499cf2e"),"encoder-"+PREFIX:(4807159,"017af32f2c0138f931d05fbc009ee864295e910aff304f77d2f563815fc834fb"),"decoder-"+PREFIX:(181025,"fe53b8d6a07bc5373d1770649025a5a985c8fb3dab70323386a1b73aacba0546"),"joiner-"+PREFIX:(65208,"431de10b554f134ef8af320feea2db337e641290449a3d3f6cb6e5f5fd2c9c3d")}
folder=BASE/MODEL;folder.mkdir(exist_ok=True)
for name,(size,digest) in FILES.items():
 dst=folder/name
 if dst.is_file() and dst.stat().st_size==size and hashlib.sha256(dst.read_bytes()).hexdigest()==digest:
  print(name,"verified; already installed",flush=True);continue
 for attempt in range(3):
  try:
   print("Downloading",name,flush=True)
   with urllib.request.urlopen("https://www.modelscope.cn/models/pkufool/"+MODEL+"/resolve/master/"+name,timeout=35) as response:data=response.read(size+1)
   if len(data)!=size or hashlib.sha256(data).hexdigest()!=digest:raise ValueError("Size or SHA256 mismatch")
   tmp=dst.with_suffix(dst.suffix+".partial");tmp.write_bytes(data);tmp.replace(dst)
   print(name,"verified",flush=True);break
  except Exception as exc:
   print("Download error",repr(exc),flush=True)
   if attempt==2:raise
   time.sleep(2)

# Vosk small Mandarin model, upstream archive pinned to the verified local copy.
import zipfile, shutil
vname="vosk-model-small-cn-0.22"
vdir=BASE/vname
if (vdir/"conf"/"model.conf").is_file() and (vdir/"am"/"final.mdl").is_file():
 print("Vosk model already installed; skip download.",flush=True)
else:
 archive=BASE/"vosk-cn-model.zip"
 expected="3af8b0e7e0f835ae9d414ce5df580237a3cfb08d586c9fbbb0f7ff29ad5b14ba"
 def good(f):
  return f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==expected
 if not good(archive):
  partial=archive.with_suffix(".partial")
  for retry in range(3):
   try:
    print("Downloading Vosk model from alphacephei.com",flush=True)
    with urllib.request.urlopen("https://alphacephei.com/vosk/models/"+vname+".zip",timeout=45) as src,partial.open("wb") as dst:
     shutil.copyfileobj(src,dst,1024*1024)
    if not good(partial):raise ValueError("Vosk archive SHA-256 mismatch")
    partial.replace(archive)
    break
   except Exception as exc:
    print("Vosk download error:",repr(exc),flush=True)
    if retry==2:raise
    time.sleep(2)
 with zipfile.ZipFile(archive) as z:
  if z.testzip():raise ValueError("Corrupt Vosk archive")
  for member in z.infolist():
   target=(BASE/member.filename).resolve()
   if not target.is_relative_to(vdir.resolve()):raise ValueError("Unexpected archive location")
  z.extractall(BASE)
 if not (vdir/"conf"/"model.conf").is_file():raise ValueError("Vosk model extraction incomplete")
 print("Vosk model verified and installed.",flush=True)

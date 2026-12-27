from pathlib import Path
import zipfile,sys
p=Path(__file__).resolve().parent
dest=p/(sys.argv[1] if len(sys.argv)>1 else "dist-full-v2")
src=dest/"DotWakeFull"
if not (src/"DotWakeFull.exe").is_file():raise SystemExit("Missing complete app build")
out=dest/"DotWakeFull.zip"
with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
 for f in src.rglob("*"):
  if f.is_file():z.write(f,f.relative_to(src).as_posix())
with zipfile.ZipFile(out) as z:
 err=z.testzip()
 if err:raise SystemExit("Corrupt archive entry: "+err)
 print("Archive verified:",len(z.namelist()),"files",out.stat().st_size,"bytes")

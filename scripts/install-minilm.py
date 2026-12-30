#!/usr/bin/env python3
"""Download or verify pinned public ONNX and tokenizer assets (no user content)."""
from pathlib import Path
import argparse
import hashlib
import os
import tempfile
import urllib.request

REV = "86741b4e3f5cb7765a600d3a3d55a0f6a6cb443d"
BASE = "https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/" + REV
FILES = (
    ("tokenizer.json","tokenizer.json",9081518,"2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8"),
    ("onnx/model_qint8_arm64.onnx","model.onnx",118412398,"783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672"),
)


def check(path,size,expected):
    if not path.is_file() or path.stat().st_size!=size: return False
    h=hashlib.sha256()
    with path.open("rb") as f:
        while chunk:=f.read(1024*1024): h.update(chunk)
    return h.hexdigest()==expected


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-dir",type=Path,default=Path(".models/minilm"))
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args()
    args.model_dir.mkdir(parents=True,exist_ok=True)
    for remote,local,size,digest in FILES:
        dest=args.model_dir/local
        if check(dest,size,digest):
            print("Verified",local);continue
        if args.verify_only: raise SystemExit("Missing or hash mismatch: "+local)
        if dest.exists(): raise SystemExit("Refusing to overwrite unverified file: "+local+"; choose a clean model directory.")
        print("Downloading public model asset",local,flush=True)
        with tempfile.NamedTemporaryFile(dir=args.model_dir,prefix=".download-",delete=False) as f:
            part=Path(f.name)
            try:
                # HTTP GET only, no API token or subtitle data.
                with urllib.request.urlopen(BASE+"/"+remote,timeout=60) as response:
                    if not response.geturl().startswith("https://"):
                        raise ValueError("Refusing insecure download.")
                    total=0
                    while chunk:=response.read(1024*1024):
                        total+=len(chunk)
                        if total>size: raise ValueError("Download exceeds expected size.")
                        f.write(chunk)
                f.flush()
                if not check(part,size,digest): raise ValueError("Downloaded file failed size/hash check.")
            except BaseException:
                part.unlink(missing_ok=True)
                raise
        if dest.exists():
            part.unlink(missing_ok=True);raise SystemExit("Destination appeared; refusing overwrite.")
        os.replace(part,dest)
        print("Verified",local)
    print("Pinned MiniLM assets ready (Apache-2.0; local CPU inference).")

if __name__=="__main__": main()

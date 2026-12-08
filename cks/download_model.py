"""Download the pinned embedding model (same files as Part 2) into models/minilm and check SHA-256.

    python download_model.py
"""
import hashlib
import os
import shutil

from huggingface_hub import hf_hub_download

REPO = "Xenova/all-MiniLM-L6-v2"
REVISION = "751bff37182d3f1213fa05d7196b954e230abad9"
FILES = {
    "onnx/model.onnx": "759c3cd2b7fe7e93933ad23c4c9181b7396442a2ed746ec7c1d46192c469c46e",
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
}
DEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "minilm")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


os.makedirs(DEST, exist_ok=True)
for name, expected in FILES.items():
    target = os.path.join(DEST, os.path.basename(name))
    if not (os.path.exists(target) and sha256(target) == expected):
        shutil.copyfile(hf_hub_download(REPO, name, revision=REVISION), target)
    got = sha256(target)
    print(("OK  " if got == expected else "BAD ") + os.path.basename(name) + "  " + got)
    if got != expected:
        raise SystemExit("checksum mismatch: delete models/minilm and run again")
print("model files in", DEST)

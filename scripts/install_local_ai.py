"""Install Sanchari's optional local model and Windows x64 Vulkan runtime."""
import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / ".cache" / "sanchari-ai"
NAME = "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
MODEL_URL = f"https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/{NAME}"
MODEL_HASH = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
MODEL_SIZE = 2497281120
RUNTIME_URL = "https://github.com/ggml-org/llama.cpp/releases/download/b12858/llama-b12858-bin-win-vulkan-x64.zip"
RUNTIME_HASH = "377280d58527a80449248cdacbdd556f4f92e735e3b0de375dc60adf7380f0ed"
CHUNK_SIZE = 8 * 1024 * 1024


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_part(i):
    start = i * CHUNK_SIZE
    end = min(start + CHUNK_SIZE, MODEL_SIZE) - 1
    path = ROOT / f"chunk-{i:04d}.part"
    if path.is_file() and path.stat().st_size == end - start + 1:
        return path
    url = f"{MODEL_URL}?range={start}-{end}"
    request = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                if response.headers.get("Content-Range") != f"bytes {start}-{end}/{MODEL_SIZE}":
                    raise OSError("Invalid model download range")
                with path.open("wb") as output:
                    shutil.copyfileobj(response, output)
            if path.stat().st_size != end - start + 1:
                raise OSError("Incomplete model download")
            return path
        except OSError:
            if attempt == 2:
                raise


def install():
    if sys.platform != "win32" or os.environ.get("PROCESSOR_ARCHITECTURE", "").upper() != "AMD64":
        raise SystemExit("This runtime is for Windows x64. Other platforms can use GROQ_API_KEY.")
    ROOT.mkdir(parents=True, exist_ok=True)
    archive = ROOT / "runtime.zip"
    if not archive.is_file() or checksum(archive) != RUNTIME_HASH:
        subprocess.run(["curl.exe", "-fL", "--retry", "3", "-o", str(archive), RUNTIME_URL], check=True)
    if checksum(archive) != RUNTIME_HASH:
        raise OSError("Runtime checksum mismatch")
    with zipfile.ZipFile(archive) as runtime:
        runtime.extractall(ROOT / "runtime")
    target = ROOT / NAME
    if not target.is_file() or checksum(target) != MODEL_HASH:
        count = (MODEL_SIZE + CHUNK_SIZE - 1) // CHUNK_SIZE
        with ThreadPoolExecutor(max_workers=8) as pool:
            parts = list(pool.map(download_part, range(count)))
        temporary = ROOT / "model.assembling"
        with temporary.open("wb") as output:
            for part in parts:
                with part.open("rb") as stream:
                    shutil.copyfileobj(stream, output)
        if checksum(temporary) != MODEL_HASH:
            temporary.unlink()
            for part in parts:
                part.unlink()
            raise OSError("Model checksum mismatch. Re-run the installer to download fresh parts.")
        temporary.replace(target)
        for part in parts:
            part.unlink()
    print("Local model ready. Restart the Sanchari backend to load it.")


if __name__ == "__main__":
    install()

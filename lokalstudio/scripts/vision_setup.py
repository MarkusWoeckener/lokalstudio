"""Install pinned, checksum-verified local vision inference (Windows x64)."""

from cli_help import ArgumentParser
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(os.environ.get("LOKALSTUDIO_VISION", Path.home() / ".cache" / "lokalstudio" / "bildpruefer-qwen"))
REV = "52d6c8ffea26cc873ac5ad116f8631268d7eb503"
MODEL = "Qwen3VL-2B-Instruct-Q4_K_M.gguf"
PROJECTOR = "mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf"
RELEASE = "https://github.com/ggml-org/llama.cpp/releases/download/b12847/"
HF = f"https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/resolve/{REV}/"
FILES = [
    (MODEL, HF + MODEL, "089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae"),
    (PROJECTOR, HF + PROJECTOR, "f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82"),
    (
        "llama.zip",
        RELEASE + "llama-b12847-bin-win-cpu-x64.zip",
        "46021d98ce4912079b9aadae88ab24b4980dda3df40d07797e0dc7c9818462c2",
    ),
]


def setup(dest):
    if sys.platform != "win32":
        raise ValueError("The bundled image reviewer setup runs only on Windows x64.")
    if dest.exists():
        raise ValueError(f"Destination already exists: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "installation"
        stage.mkdir()
        for name, url, expected in FILES:
            path = stage / name
            subprocess.run(
                [
                    "curl.exe",
                    "--fail",
                    "--location",
                    "--retry",
                    "3",
                    "--silent",
                    "--show-error",
                    url,
                    "-o",
                    str(path),
                ],
                check=True,
            )
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                    raise ValueError("Checksum mismatch: " + name)
        archive = stage / "llama.zip"
        with zipfile.ZipFile(archive) as z:
            z.extractall(stage / "llama")
        archive.unlink()
        if len(list(stage.rglob("llama-mtmd-cli.exe"))) != 1:
            raise ValueError("Vision executable is missing.")
        stage.rename(dest)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--destination", "--ziel", dest="ziel", type=Path, default=ROOT)
    try:
        setup(p.parse_args().ziel)
    except ValueError as error:
        p.error(str(error))

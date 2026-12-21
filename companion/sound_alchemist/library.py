"""Atomic sample files with durable originals, DAW-friendly names and no cloud."""
import datetime
import pathlib
import tempfile
import uuid
from .audio import wav_bytes, read_wav

class Library:
    def __init__(self, path):
        self.path = pathlib.Path(path).resolve()
        self.path.mkdir(parents=True, exist_ok=True)

    def save(self, samples, label):
        label = "".join(c for c in label.lower() if c.isascii() and (c.isalnum() or c in "-_"))[:32] or "sample"
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        name = f"{stamp}-{label}-{uuid.uuid4().hex[:8]}.wav"
        with tempfile.NamedTemporaryFile(dir=self.path, suffix=".tmp", delete=False) as f:
            tmp = pathlib.Path(f.name)
            try:
                f.write(wav_bytes(samples))
            except Exception:
                f.close()
                tmp.unlink(missing_ok=True)
                raise
        tmp.replace(self.path/name)
        return name

    def files(self):
        return sorted((p.name for p in self.path.glob("*.wav") if p.is_file() and not p.is_symlink()), reverse=True)

    def get(self, name):
        if name not in self.files():
            raise ValueError("Unknown sample")
        path = self.path/name
        if path.stat().st_size > 8_000_000:
            raise ValueError("WAV too large")
        return path.read_bytes()

    def load(self, name):
        return read_wav(self.get(name))

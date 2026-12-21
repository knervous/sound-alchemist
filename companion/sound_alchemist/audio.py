"""Small, offline DSP recipes. Float samples internally; PCM16 WAV on disk."""
import io
import wave
import numpy as np

RATE = 24000
MAX_SECONDS = 8
EFFECTS = ("reverse", "tape", "granular", "stutter", "ring", "drone")

def from_pcm(data):
    if not data or len(data) % 2 or len(data) > RATE * MAX_SECONDS * 2:
        raise ValueError("Expected 1–8 seconds (or shorter) of mono PCM16")
    return np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768

def to_pcm(samples):
    x = np.asarray(samples, dtype=np.float32)
    if x.ndim != 1 or not 0 < len(x) <= RATE * MAX_SECONDS or not np.isfinite(x).all():
        raise ValueError("Invalid mono audio")
    return (np.clip(x, -1, 32767/32768) * 32768).astype("<i2").tobytes()

def wav_bytes(samples):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        w.writeframes(to_pcm(samples))
    return out.getvalue()

def read_wav(data):
    with wave.open(io.BytesIO(data), "rb") as w:
        channels, width, rate, count = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        if width != 2 or channels not in (1, 2) or not 8000 <= rate <= 192000 or not 0 < count <= rate * MAX_SECONDS:
            raise ValueError("Use mono/stereo 16-bit PCM WAV, 8 seconds or less")
        raw = w.readframes(count)
    if len(raw) != count * channels * 2:
        raise ValueError("Truncated WAV")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32).reshape(-1, channels).mean(axis=1) / 32768
    n = min(RATE * MAX_SECONDS, max(1, round(len(x) * RATE / rate)))
    return np.interp(np.arange(n)*rate/RATE, np.arange(len(x)), x).astype(np.float32)

def fade(x, ms=8):
    n = min(len(x)//2, int(RATE*ms/1000))
    if n:
        ramp = np.linspace(0, 1, n)
        x[:n] *= ramp
        x[-n:] *= ramp[::-1]
    return x

def mutate(samples, effect, seed=0):
    x = np.asarray(samples, dtype=np.float32)
    if x.ndim != 1 or not 0 < len(x) <= RATE*MAX_SECONDS or not np.isfinite(x).all():
        raise ValueError("Invalid audio")
    rng = np.random.default_rng(seed)
    t = np.arange(len(x))/RATE
    if effect == "reverse":
        y = x[::-1].copy()
    elif effect == "tape":
        pos = np.arange(min(len(x)*2, RATE*MAX_SECONDS))*0.5
        pos += 12*np.sin(2*np.pi*1.6*pos/RATE)
        y = np.interp(pos, np.arange(len(x)), x)
    elif effect == "ring":
        y = x*np.sin(2*np.pi*73*t)
    elif effect == "stutter":
        n = min(len(x), RATE//8)
        y = np.concatenate([fade(x[(i*n)%len(x): (i*n)%len(x)+n].copy()) for i in rng.integers(0, max(1,len(x)//n), 24)])
    elif effect in ("granular", "drone"):
        n = min(len(x), RATE//10 if effect == "granular" else RATE//3)
        size = min(RATE*MAX_SECONDS, max(len(x), RATE*4))
        y = np.zeros(size)
        window = np.hanning(n) if n > 2 else np.ones(n)
        hop = max(1,n//3)
        for dest in range(0,size-n+1,hop):
            start = int(rng.integers(0,len(x)-n+1))
            grain = x[start:start+n]
            if rng.random() < 0.3:
                grain = grain[::-1]
            y[dest:dest+n] += grain*window
        if effect == "drone":
            delay = RATE//5
            y[delay:] += .45*y[:-delay].copy()
    else:
        raise ValueError("Unknown recipe")
    y = np.asarray(y[:RATE*MAX_SECONDS],dtype=np.float32)
    peak = float(np.max(np.abs(y)))
    if peak > 1e-6:
        y *= .8/peak
    return fade(y)

def demo():
    t = np.arange(RATE*2)/RATE
    rng = np.random.default_rng(42)
    y = .4*np.sin(2*np.pi*165*t)*np.exp(-3*t)
    for start in (.2,.6,1.15,1.6):
        idx = int(start*RATE)
        n = RATE//10
        y[idx:idx+n] += .35*rng.normal(size=n)*np.exp(-np.arange(n)/(RATE*.015))
    return np.clip(y,-.9,.9).astype(np.float32)

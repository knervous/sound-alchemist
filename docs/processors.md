# Creating your own processor

The built-in recipes are ordinary local DSP. You can connect practically any sample-processing system, including a locally installed model, a Python effects library such as [Pedalboard](https://spotify.github.io/pedalboard/), or your own generative script.

The companion calls one trusted Python function with a one-dimensional float32 array in [-1, 1], a sample rate of 24,000 Hz, and a random seed. Return a finite mono array of at most 192,000 samples (8 seconds). It saves a new PCM16 WAV; the original is untouched.

Create a file named `my_recipes.py` in the project root:

```python
import numpy as np

def transform(samples, sample_rate, seed):
    rng = np.random.default_rng(seed)
    t = np.arange(len(samples)) / sample_rate
    carrier = rng.choice([43, 61, 83, 107])
    mixed = samples * (0.25 + 0.75 * np.sin(2 * np.pi * carrier * t))
    return np.tanh(mixed * 3) * 0.7
```

Then run:

```powershell
.venv\Scripts\python.exe -m sound_alchemist.app --demo --processor my_recipes:transform
```

Choose **Custom** in the recipe list. To use the physical device, substitute `--port COM5` for `--demo`.

You can replace that function with any local audio-to-audio workflow. Resample model output back to 24 kHz, convert to mono and normalize or trim it as needed. Models with significant GPU requirements should remain on the PC. This is intentionally a small integration boundary rather than a dependency on a particular model or online provider.

For long-running models, consider writing their output to a separate project folder, and importing an excerpt using **Import WAV**. The browser request waits for the optional processor result; the default recipes are fast. Never enable a processor from an untrusted source; it runs with your computer account's permissions.

## DAW workflow without coding

Set the companion's `--library` to a sample folder used in your DAW. Generate a batch of variations, listen, and load the most interesting ones into your usual sampler. You can also feed the library into a separate offline pipeline that watches files or runs a batch; the original and each mutation have unique names. Files saved by the companion are atomically renamed into place so watchers do not see half-written WAVs.

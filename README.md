# Sound Alchemist

**Catch a sound. Change it into something strange. Make music with it.**

A pocket sampler and experimental sound-design laboratory for the Waveshare ESP32-S3 AI Smart Speaker Development Board. Capture the sound of a door, a pencil, a voice, a drum or a walk through the woods. Turn it into a new texture, and drag the original and the transformed sound into your music project.

No accounts, API keys, paid software, or internet service needed after installation. Nothing is recorded automatically and no audio leaves your computer.

## What you can do

- Capture four seconds of mono audio with a physical button or the computer's control panel.
- Preview a sample on the built-in speaker, even with no companion running.
- Play the original or reverse it directly on the device.
- Send the recording over USB to a local WAV sample library.
- Explore reverse, tape slow-down, granular synthesis, stutter, ring modulation and drone recipes.
- Import an existing WAV and use the exact same tools.
- Keep the original and each mutation as separate files; drop WAVs into any DAW.
- Connect your own Python processor, local model, effect chain or generative workflow.
- Try the entire PC experience without hardware using demo mode.

The firmware uses the board's ES7210 input ADC, ES8311 output DAC, TCA9555 I/O expander and seven RGB LEDs. It takes one microphone channel, not a stereo pair. USB is a serial packet transport rather than a system audio interface or MIDI device. The device does not need a Wi-Fi connection.

## 1. Try it on your PC first

You'll need Python 3.10 or later. Open PowerShell in a folder where you want the project.

```powershell
git clone https://github.com/knervous/sound-alchemist.git
cd sound-alchemist
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m sound_alchemist.app --demo
```

On macOS/Linux:

```sh
git clone https://github.com/knervous/sound-alchemist.git
cd sound-alchemist
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m sound_alchemist.app --demo
```

The browser opens at **http://127.0.0.1:8765**. If it doesn't, open that address manually.

1. Click **Create test sound** (or **Import WAV**).
2. Select a sound in the library and listen to it.
3. Pick **Granular**, **Stutter**, or another recipe; click **Mutate sample**.
4. Change the random seed for another variation. Your original stays intact.
5. Find the new WAVs in the `samples/` directory, or use **Save WAV**.

For imports, use mono/stereo 16-bit PCM WAVs of up to 8 seconds, at 8–192 kHz. The companion converts them to mono, 24 kHz. In demo mode **Record** creates a synthetic test sound, not a real recording. **Play on device** is a no-op; audition in the browser.

## 2. Flash the device

### Hardware

- **Waveshare ESP32-S3-AUDIO-Board**, SKU 32184 or 32185 (the round RGB smart speaker board): [manufacturer page](https://www.waveshare.com/esp32-s3-audio-board.htm), [board documentation](https://docs.waveshare.com/ESP32-S3-AUDIO-Board)
- USB-C cable **with data support**.
- A PC. No soldering, microSD card, extra display, camera or battery required.

The board is shipped with a different factory program. Flashing replaces it. If you want to restore the original later, download the official firmware and follow the [Waveshare flashing guide](https://docs.waveshare.com/ESP32-S3-AUDIO-Board/Firmware-Flashing) (or the firmware flashing section of the board documentation). Do not erase all flash unnecessarily.

### Quick flash (no SDK needed for prebuilt firmware)

When a successful **main** branch build publishes the firmware artifact, open [Actions](https://github.com/knervous/sound-alchemist/actions), select that build, and download the `sound-alchemist-esp32s3` artifact. Extract its `merged-binary.bin`. It includes the bootloader, partition table and app for this specific board.

Using the same Python environment from step 1 (PowerShell example):

```powershell
.venv\Scripts\python.exe -m pip install "esptool>=4.8,<5"
.venv\Scripts\python.exe -m esptool --chip esp32s3 --port COM5 write_flash 0x0 "C:\path\to\merged-binary.bin"
```

Replace the COM port and binary path. On Linux/macOS, substitute `.venv/bin/python` and your serial device. Reset the board when flashing finishes. This route replaces the factory firmware just like building from source; use the official recovery link above if needed. If the artifact isn't available, use the SDK method below.

### Build from source with ESP-IDF

Install **ESP-IDF 5.4.x** using the [official Espressif installation instructions](https://docs.espressif.com/projects/esp-idf/en/v5.4/esp32s3/get-started/index.html). Windows users can use the ESP-IDF Tools Installer; open the ESP-IDF command prompt after installing. Do not mix the Arduino IDE with these firmware instructions.

Plug the device into your PC. Find the port in Windows Device Manager under **Ports (COM & LPT)** or use the companion:

```powershell
.venv\Scripts\python.exe -m sound_alchemist.app --list-ports
```

From an ESP-IDF-enabled terminal:

```sh
cd firmware
idf.py set-target esp32s3
idf.py build
idf.py -p COM5 flash
```

Replace `COM5` with your actual port (for example `/dev/ttyACM0` on Linux or `/dev/cu.usbmodem...` on macOS). If flashing fails, follow the board's BOOT/RESET download-mode steps, then reset normally.

The build pulls Espressif's pinned codec and LED-strip components from the official component registry. The firmware expects 16 MB flash and 8 MB octal PSRAM.

## 3. Make some noise

Close any serial monitor before starting the companion. From the repository root:

```powershell
.venv\Scripts\python.exe -m sound_alchemist.app --port COM5
```

Or on Linux/macOS:

```sh
.venv/bin/python -m sound_alchemist.app --port /dev/ttyACM0
```

If your DAW has a specific sample folder, pass `--library "D:\Music\Sound Alchemist"` (replace with your own path) to save there directly.

| Button | Action |
| --- | --- |
| KEY1 or BOOT (after startup) | Capture four seconds |
| KEY2 | Play the last captured sound |
| KEY3 | Play the last captured sound backwards |
| RESET | Reboot; clears the temporary sample |

| LED color | Meaning |
| --- | --- |
| Blue | Idle / standalone |
| Green | Companion connected |
| Red | Recording |
| Purple | Sending sample |
| Amber | Preview playback |

Keep the companion open to receive samples. If it isn't running, the latest capture is kept in RAM until reset or replaced. PC transformations can be sent back by selecting the WAV and clicking **Play on device**. Speaker output is intentionally limited; this tiny speaker is a preview device, not a studio monitor.

## 4. Integrate with music production

The sample library is an ordinary folder of WAV files. Add it to the browser or file shortcuts in Ableton Live, FL Studio, REAPER, Bitwig, Cakewalk, or any DAW you use. Each new mutation is a distinct file that can be imported into a sampler or audio track.

Try these mini-projects:

| Experiment | Recipe |
| --- | --- |
| Found percussion | Tap glass, wood or a desk and use Stutter to make a glitch kit. |
| Alien radio | Hum a note and use Ring to generate metallic sidebands. |
| Atmospheres | Capture wind or paper rustling, then use Drone or Granular. |
| Tape machine | Slow down a captured note with Tape; reverse the result. |
| Sample chain | Apply a recipe, select its output and apply another. |

For local models and custom audio code, see [Creating your own processor](docs/processors.md), including a working example. Only trusted Python code that you explicitly choose is executed. No model or service is bundled.

## Architecture

```text
    ESP32-S3 / ES7210                      PC
  +-------------------+     USB       +------------------+
  | buttons + mic     | -- PCM16 ---> | companion        |
  | RGB + RAM samples |               | WAV library      |
  | codec + speaker   | <-- PCM16 --- | DSP / custom code|
  +-------------------+               +------------------+
                                          |         |
                                       browser      DAW
```

- `firmware/`: ESP-IDF application, including board pins, codec, RGB and USB framing.
- `companion/sound_alchemist/`: Python DSP, serial driver, local HTTP API and browser interface.
- `tests/`: host-side regression tests; no physical device required.
- [USB packet format](docs/protocol.md): implement a different client in whatever language you like.
- [Hardware validation checklist](docs/hardware.md): first power-on and board verification.

Run the PC tests from the project root (after installing):

```sh
python -m unittest discover -s tests -v
```

## Troubleshooting

- **No COM port:** use a data cable, try another USB port, and check Device Manager. If the stock firmware is not exposing a port, use the vendor's download-mode procedure.
- **Port busy:** exit the companion, IDF Monitor or other serial monitor before flashing; only one program may open the port.
- **No browser:** visit the URL printed in your terminal. It is local-only; never expose or forward this port on a network.
- **No samples:** wait until the status says Ready, then record. Check the RGB ring; red lasts about four seconds.
- **Silent microphone or speaker:** verify your board is the Audio-Board, not a similarly named LCD development board. Check the speaker plug if accessible without forcing the case. Refer to the hardware checklist and official pinout. Board revisions may differ.
- **Import rejected:** export a short 16-bit PCM WAV from your DAW (not compressed MP3, float WAV or 24-bit WAV); use the original in your DAW at its native quality.
- **Build mismatch:** use the pinned ESP-IDF 5.4 and remove only the generated `firmware/build/` directory if switching SDK versions.

## Status

This is a starter project, not a finished production instrument. The companion's host tests can run without hardware; the microphone channel, physical button mapping, USB communication, LED ring and speaker output must be verified on an actual 32184/32185 board before relying on them. See the hardware checklist.

Thanks to the Waveshare and Espressif documentation and component libraries for the hardware and codec interfaces.

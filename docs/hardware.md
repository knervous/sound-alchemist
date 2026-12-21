# Hardware validation checklist

This firmware targets the Waveshare ESP32-S3-AUDIO-Board (32184/32185), not the Atom or LCD boards. The settings are based on the manufacturer's [pin table](https://docs.waveshare.com/ESP32-S3-AUDIO-Board) and the [ESP Codec Device component](https://components.espressif.com/components/espressif/esp_codec_dev/versions/1.4.0).

Key board assignments: I2C SDA/SCL 11/10, I2S MCLK/BCLK/WS 12/13/14, microphone data into GPIO15, DAC data out GPIO16; expander 0x20, PA enable EXIO8, buttons EXIO9/10/11, WS2812 GPIO38, BOOT GPIO0. Flash is 16 MB, PSRAM 8 MB octal.

The first time you flash the board, verify these operations in order:

1. Build on ESP-IDF 5.4.x and flash; board boots, RGB lights blue, USB port enumerates.
2. Run companion with actual port; verify green ring and Ready status.
3. In a quiet space, press KEY1 (or BOOT after startup) and speak briefly; LED red about 4 seconds. Green returns. Check that the library receives a 4-second mono WAV at 24 kHz and the waveform is nonzero.
4. Press KEY2; original plays at conservative volume. Press KEY3; reversed version plays. If silent, stop and check the vendor schematic and codec configuration before changing volume or amplifier settings.
5. Select Granular on PC; confirm a new file, then send it back to the device.
6. Close companion, then capture/play standalone; no file is sent and the latest recording stays in RAM.
7. Reopen companion and record again. Unplug during a transfer and reconnect; the companion should reopen the port, and subsequent full captures should work.
8. Verify a fresh power cycle releases the microphone and speaker until requested, and check for different key mapping on your hardware revision.

The board's dual ADC microphones are not configured as a stereo recording pair in this starter. Input slot selection, sample level, TDM framing, amplifier routing and button labels are the most hardware-specific aspects to validate. No live hardware test is implied by a successful host test or firmware build.

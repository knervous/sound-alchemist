# Sound Alchemist USB protocol (v1)

The ESP32-S3 native USB Serial/JTAG port exposes a serial device. The host opens it at 115200 baud (USB CDC's nominal line coding, not a physical UART speed). Close any serial monitor first. No serial console is multiplexed onto this binary stream.

Each packet consists of a 12-byte header immediately followed by the payload:

| Offset | Size | Description |
| --- | --- | --- |
| 0 | 4 | ASCII `SA01` |
| 4 | 1 | Message type |
| 5 | 3 | Reserved (zero) |
| 8 | 4 | Payload byte count, unsigned little endian |

| Type | Direction | Payload |
| --- | --- | --- |
| 1 HELLO | Host → device | Empty; presence/keepalive |
| 2 RECORD | Host → device | Empty; request 4 seconds |
| 3 CAPTURE | Device → host | Mono PCM16 samples, little endian, 24 kHz |
| 4 PLAY | Host → device | Mono PCM16 samples, little endian, 24 kHz |
| 5 STATUS | Device → host | UTF-8 human-readable status |

Maximum payload: 384,000 bytes (8 seconds). Audio payloads must have positive even length. Firmware processes one capture/playback operation at a time; it does not support real-time full-duplex streaming. Physical recording is only uploaded if the host has sent a recent HELLO. Host sends a HELLO every 3 seconds. On disconnect/reconnect, reopen the serial port and send HELLO.

The stream is not a security boundary and has no authentication or checksum; it assumes a directly connected, trusted local host and USB's link integrity. The host decoder scans for the next magic sequence after invalid headers. The firmware drops an incomplete frame after 3 seconds without bytes. The device streams only button-requested captures.

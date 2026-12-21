"""USB wire format. See docs/protocol.md for the firmware contract."""
import struct

MAGIC = b"SA01"
HEADER = struct.Struct("<4sB3xI")
HELLO, RECORD, CAPTURE, PLAY, STATUS = range(1, 6)
MAX_BYTES = 24_000 * 2 * 8

def frame(kind, payload=b""):
    if kind not in range(1, 6) or len(payload) > MAX_BYTES:
        raise ValueError("Invalid packet")
    return HEADER.pack(MAGIC, kind, len(payload)) + payload

class Decoder:
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, data):
        self.buffer.extend(data)
        while True:
            start = self.buffer.find(MAGIC)
            if start == -1:
                del self.buffer[:-3]
                return
            del self.buffer[:start]
            if len(self.buffer) < HEADER.size:
                return
            _, kind, size = HEADER.unpack_from(self.buffer)
            if kind not in range(1, 6) or size > MAX_BYTES:
                del self.buffer[0]
                continue
            end = HEADER.size + size
            if len(self.buffer) < end:
                return
            payload = bytes(self.buffer[HEADER.size:end])
            del self.buffer[:end]
            yield kind, payload

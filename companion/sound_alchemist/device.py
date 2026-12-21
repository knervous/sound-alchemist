"""Background serial link. Only this worker owns the port."""
import queue
import threading
import time
from . import protocol as p
from .audio import from_pcm, demo

class Device:
    def __init__(self, port, on_capture, demo_mode=False):
        self.port = port
        self.on_capture = on_capture
        self.demo_mode = demo_mode
        self.status = "Demo mode" if demo_mode else "Not connected"
        self.connected = False
        self.commands = queue.Queue(maxsize=4)
        self.stop = threading.Event()
        if not demo_mode and port:
            threading.Thread(target=self._run, daemon=True).start()

    def send(self, kind, data=b""):
        if self.demo_mode:
            if kind == p.RECORD:
                self.on_capture(demo())
            elif kind == p.PLAY:
                self.status = "Demo: use browser to audition"
            return
        if not self.port or not self.connected:
            raise ValueError("Waiting for device handshake; check your port and firmware")
        try:
            self.commands.put_nowait((kind,data))
        except queue.Full:
            raise ValueError("Device busy; wait before trying again") from None

    def _run(self):
        import serial
        while not self.stop.is_set():
            try:
                self.connected = False
                self.status = "Connecting"
                with serial.Serial(self.port, 115200, timeout=.1, write_timeout=5) as link:
                    decoder = p.Decoder()
                    last_ping = 0
                    self.status = "Waiting for board"
                    while not self.stop.is_set():
                        now = time.monotonic()
                        if now-last_ping >= 3:
                            link.write(p.frame(p.HELLO))
                            last_ping = now
                        try:
                            kind, data = self.commands.get_nowait()
                            link.write(p.frame(kind,data))
                        except queue.Empty:
                            pass
                        for kind, data in decoder.feed(link.read(4096)):
                            if kind == p.CAPTURE:
                                try:
                                    name = self.on_capture(from_pcm(data))
                                    self.status = f"Saved {name}"
                                except (ValueError,OSError) as exc:
                                    self.status = f"Capture error: {exc}"
                            elif kind == p.STATUS:
                                self.status = data.decode("utf-8", errors="replace")[:200]
                                self.connected = True
            except (OSError, serial.SerialException) as exc:
                self.connected = False
                self.status = f"Disconnected; retrying: {exc}"
                while True:
                    try: self.commands.get_nowait()
                    except queue.Empty: break
                self.stop.wait(2)

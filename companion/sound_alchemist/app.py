"""Local desktop companion. The browser UI is served only on loopback."""
import argparse
import importlib
import json
import pathlib
import secrets
import sys
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import numpy as np
from . import audio, protocol
from .device import Device
from .library import Library

MAX_UPLOAD = 8_000_000

def custom_processor(spec):
    module, sep, attr = spec.partition(":")
    if not sep or not module or not attr:
        raise ValueError("Processor must be module:function")
    func = getattr(importlib.import_module(module), attr)
    if not callable(func):
        raise ValueError("Processor must be callable")
    return func

def make_handler(library, device, token, processor=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def send(self, body, content_type="application/json", status=200):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def json(self, obj, status=200):
            self.send(json.dumps(obj).encode(), status=status)

        def allowed_host(self):
            return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",
                                                f"localhost:{self.server.server_port}")

        def do_GET(self):
            if not self.allowed_host():
                return self.json({"error":"Invalid host"},403)
            url = urllib.parse.urlsplit(self.path)
            query = urllib.parse.parse_qs(url.query)
            try:
                if url.path == "/":
                    html = pathlib.Path(__file__).with_name("index.html").read_text(encoding="utf-8")
                    self.send(html.replace("__SESSION_TOKEN__",token).encode(),"text/html; charset=utf-8")
                elif url.path == "/api/state":
                    self.json({"files":library.files(),"status":device.status,
                               "effects":list(audio.EFFECTS)+(["custom"] if processor else []),
                               "demo":device.demo_mode})
                elif url.path == "/api/wav":
                    self.send(library.get(query["name"][0]),"audio/wav")
                elif url.path == "/api/peaks":
                    x = library.load(query["name"][0])
                    blocks = np.array_split(x,min(180,len(x)))
                    self.json({"peaks":[[float(b.min()),float(b.max())] for b in blocks],
                               "seconds":len(x)/audio.RATE})
                else:
                    self.json({"error":"Not found"},404)
            except (ValueError, KeyError, OSError, EOFError) as exc:
                self.json({"error":str(exc)},400)

        def do_POST(self):
            if not self.allowed_host() or not secrets.compare_digest(self.headers.get("X-Alchemist-Token",""),token):
                return self.json({"error":"Invalid session"},403)
            try:
                size = int(self.headers.get("Content-Length","0"))
                if not 0 <= size <= MAX_UPLOAD:
                    raise ValueError("Upload too large")
                self.connection.settimeout(15)
                body = self.rfile.read(size)
                if len(body) != size:
                    raise ValueError("Incomplete request")
                if self.path == "/api/import":
                    name = library.save(audio.read_wav(body),"import")
                    return self.json({"name":name})
                args = json.loads(body or b"{}")
                if not isinstance(args,dict):
                    raise ValueError("Expected object")
                if self.path == "/api/record":
                    device.send(protocol.RECORD)
                    self.json({"ok":True})
                elif self.path == "/api/demo":
                    self.json({"name":library.save(audio.demo(),"demo")})
                elif self.path == "/api/mutate":
                    x = library.load(args["name"])
                    effect = args["effect"]
                    seed = int(args.get("seed",0))
                    if not 0 <= seed <= 2**32-1:
                        raise ValueError("Seed must be an unsigned 32-bit integer")
                    y = processor(x,audio.RATE,seed) if effect == "custom" and processor else audio.mutate(x,effect,seed)
                    self.json({"name":library.save(y,effect)})
                elif self.path == "/api/play":
                    device.send(protocol.PLAY,audio.to_pcm(library.load(args["name"])))
                    self.json({"ok":True})
                else:
                    self.json({"error":"Not found"},404)
            except Exception as exc:
                # A local user-provided processor may fail; keep the server running.
                self.json({"error":str(exc) or type(exc).__name__},400)
    return Handler

def main():
    parser = argparse.ArgumentParser(description="Sound Alchemist companion")
    parser.add_argument("--port",help="Device serial port (e.g. COM5 or /dev/ttyACM0)")
    parser.add_argument("--list-ports",action="store_true")
    parser.add_argument("--demo",action="store_true",help="Use a synthetic sample instead of hardware")
    parser.add_argument("--library",default="samples",help="Folder for originals and transformations")
    parser.add_argument("--processor",help="Optional trusted local Python module:function")
    parser.add_argument("--http-port",type=int,default=8765)
    parser.add_argument("--no-browser",action="store_true")
    args = parser.parse_args()
    if args.list_ports:
        from serial.tools.list_ports import comports
        for port in comports():
            print(f"{port.device}: {port.description}")
        return
    if not args.demo and not args.port:
        parser.error("Use --port PORT, --list-ports, or --demo")
    processor = custom_processor(args.processor) if args.processor else None
    library = Library(args.library)
    device = Device(args.port,lambda x: library.save(x,"capture"),args.demo)
    server = ThreadingHTTPServer(("127.0.0.1",args.http_port),make_handler(library,device,secrets.token_hex(24),processor))
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"Sound Alchemist: {url}\nSample library: {library.path}",flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        device.stop.set()
        server.server_close()

if __name__ == "__main__":
    main()

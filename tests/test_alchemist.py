import http.client
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
import numpy as np
from sound_alchemist import audio, protocol
from sound_alchemist.library import Library
from sound_alchemist.device import Device
from sound_alchemist.app import make_handler

class AudioTests(unittest.TestCase):
    def test_wave_round_trip(self):
        x=audio.demo()
        y=audio.read_wav(audio.wav_bytes(x))
        self.assertEqual(len(x),len(y))
        np.testing.assert_allclose(x,y,atol=1/32768)

    def test_recipes_deterministic_bounded(self):
        for effect in audio.EFFECTS:
            with self.subTest(effect=effect):
                x=audio.demo()
                before=x.copy()
                a=audio.mutate(x,effect,13)
                b=audio.mutate(x,effect,13)
                np.testing.assert_array_equal(x,before)
                np.testing.assert_array_equal(a,b)
                self.assertGreater(len(a),0)
                self.assertLessEqual(len(a),audio.RATE*8)
                self.assertTrue(np.isfinite(a).all())
                self.assertLessEqual(float(np.abs(a).max()),.81)

    def test_short_and_silent(self):
        for effect in audio.EFFECTS:
            for n in (1,2,24,500):
                with self.subTest(effect=effect,n=n):
                    y=audio.mutate(np.zeros(n,dtype=np.float32),effect)
                    self.assertTrue(np.isfinite(y).all())

    def test_reject_invalid_clip(self):
        for data in (b"",b"\x00",b"\0"*(protocol.MAX_BYTES+2)):
            with self.assertRaises(ValueError):
                audio.from_pcm(data)
        with self.assertRaises(ValueError):
            audio.to_pcm([float("nan")])

class ProtocolTests(unittest.TestCase):
    def test_fragmentation_and_resync(self):
        stream=b"boot chatter"+protocol.frame(protocol.HELLO)+protocol.frame(protocol.CAPTURE,b"abcd")+protocol.frame(protocol.STATUS,b"ok")
        decoder=protocol.Decoder()
        result=[]
        for byte in stream:
            result.extend(decoder.feed(bytes([byte])))
        self.assertEqual(result,[(1,b""),(3,b"abcd"),(5,b"ok")])

    def test_invalid_length(self):
        decoder=protocol.Decoder()
        stream=protocol.HEADER.pack(protocol.MAGIC,3,protocol.MAX_BYTES+1)+protocol.frame(5,b"ok")
        self.assertEqual(list(decoder.feed(stream)),[(5,b"ok")])

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.library=Library(self.temp.name)
        self.device=Device(None,lambda x:self.library.save(x,"capture"),True)
        self.server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(self.library,self.device,"secret"))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def request(self,method,path,body=None,token="secret",host=None):
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port)
        headers={"X-Alchemist-Token":token}
        if host: headers["Host"]=host
        if isinstance(body,dict): body=json.dumps(body).encode()
        try:
            c.request(method,path,body,headers)
            res=c.getresponse()
            return res.status,res.read()
        finally:
            c.close()

    def test_demo_to_mutation_and_wav(self):
        status,_=self.request("POST","/api/record",{})
        self.assertEqual(status,200)
        original=self.library.files()[0]
        before=self.library.get(original)
        status,body=self.request("POST","/api/mutate",{"name":original,"effect":"granular","seed":12})
        self.assertEqual(status,200)
        output=json.loads(body)["name"]
        self.assertNotEqual(original,output)
        self.assertEqual(before,self.library.get(original))
        status,data=self.request("GET","/api/wav?name="+output)
        self.assertEqual(status,200)
        self.assertGreater(len(audio.read_wav(data)),0)
        self.assertEqual(self.request("POST","/api/play",{"name":output})[0],200)

    def test_browser_and_import(self):
        status,html=self.request("GET","/")
        self.assertEqual(status,200)
        self.assertIn(b"Sound Alchemist",html)
        self.assertNotIn(b"__SESSION_TOKEN__",html)
        status,body=self.request("POST","/api/import",audio.wav_bytes(audio.demo()))
        self.assertEqual(status,200)
        name=json.loads(body)["name"]
        status,body=self.request("GET","/api/peaks?name="+name)
        self.assertEqual(status,200)
        self.assertGreater(len(json.loads(body)["peaks"]),0)

    def test_security_and_invalid_requests(self):
        self.assertEqual(self.request("POST","/api/demo",{},token="wrong")[0],403)
        self.assertEqual(self.request("GET","/",host="evil.example")[0],403)
        self.assertEqual(self.request("GET","/api/wav?name=../secret")[0],400)
        self.assertEqual(self.request("POST","/api/import",b"not a wav")[0],400)

if __name__=="__main__":
    unittest.main()

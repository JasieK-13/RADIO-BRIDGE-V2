import struct
import pytest
from radio_bridge.audio.capture_bench import mono, capture, level, SAMPLES

def test_stereo_to_mono():
    data=struct.pack("<hh",1000,-200)*SAMPLES
    assert mono(data,2)==struct.pack("<h",400)*SAMPLES

def test_bad_block():
    with pytest.raises(ValueError):
        mono(b"short",2)

class FakeInput:
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def read(self,n): return struct.pack("<hh",1000,1000)*n,False

class FakeAudio:
    def query_devices(self,device): return {"name":"CABLE Output"}
    def check_input_settings(self,**kwargs): pass
    def RawInputStream(self,**kwargs): return FakeInput()

def test_bounded_capture():
    data,n=capture(FakeAudio(),1,seconds=1)
    assert n==50 and len(data)==96000
    assert level(data)[1]==1000

def test_duration_limit():
    with pytest.raises(ValueError):
        capture(FakeAudio(),1,seconds=6)

def test_reject_other_input():
    class Other(FakeAudio):
        def query_devices(self,device): return {"name":"Microphone"}
    with pytest.raises(ValueError):
        capture(Other(),1)

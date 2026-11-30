import sys
from radio_bridge.audio import mesh_voice

def test_sender_uses_loopback(monkeypatch):
    calls=[]
    monkeypatch.setattr(mesh_voice, "send", lambda *a: calls.append(a))
    monkeypatch.setattr(sys,"argv",["mesh_voice","send","--seconds","10"])
    mesh_voice.main()
    assert calls==[("127.0.0.1","127.0.0.1",18765,10)]

def test_receiver_uses_loopback(monkeypatch):
    calls=[]
    fake=object()
    monkeypatch.setitem(sys.modules,"sounddevice",fake)
    monkeypatch.setattr(mesh_voice,"receive",lambda *a,**kw:calls.append((a,kw)))
    monkeypatch.setattr(sys,"argv",["mesh_voice","receive","--output","35"])
    mesh_voice.main()
    assert calls[0][0]==(fake,"127.0.0.1","127.0.0.1",18765,35)
    assert "MeshCentral" in calls[0][1]["transport_label"]

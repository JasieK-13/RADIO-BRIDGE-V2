import base64
import time
from types import SimpleNamespace
from radio_bridge.net.voice import Voice, CAP, BLOCK, GAP, valid_voice
from radio_bridge.net.protocol import validate
from radio_bridge.net.link import Link

def frame(call="a"*32, **kw):
    return {"type":"VOICE","session":"session","seq":1,"kind":"data",
            "call":call,"pcm":base64.b64encode(bytes(BLOCK)).decode(),**kw}

class Peer:
    def __init__(self, pid, remote):
        self.peer_id=pid
        self.remote_id=remote
        self.remote_name=remote
        self.remote_caps=[CAP]
        self.remote_fingerprint=pid
        self.closed=False
        self.session="session"
        self.sent=[]
    def send_voice(self, m):
        self.sent.append(m)
        return True

def fixture():
    a,b=Peer("p1","A"),Peer("p2","B")
    m=SimpleNamespace(station_id="LOCAL",links={"p1":a,"p2":b},
       peers={"p1":{"verified":True,"fingerprint":"p1"},
              "p2":{"verified":True,"fingerprint":"p2"}},_via={})
    return Voice(m),a,b

def test_voice_schema():
    assert validate(frame()) is None
    assert valid_voice(frame(pcm="bad")) is not None
    assert valid_voice(frame(call="bad")) is not None
    assert validate(frame(kind="end",pcm="")) is None
    assert valid_voice(frame(kind="end")) is not None

def test_ptt_release_and_no_recording():
    v,a,b=fixture()
    v.select("p1",None)
    assert v.start_tx()
    v.feed(bytes(BLOCK))
    assert a.sent[-1]["kind"]=="data"
    v.stop_tx()
    assert a.sent[-1]["kind"]=="end"
    assert not v.status()["tx"]
    v.feed(bytes(BLOCK))
    assert len(a.sent)==2

def test_only_explicit_verified_rx_and_no_feedback():
    v,a,b=fixture()
    v.incoming(a,frame())
    assert not v.rx
    v.owner=object()
    v.select("p1",None)
    v.incoming(b,frame())
    assert not v.rx
    v.incoming(a,frame())
    assert v.status()["rx"] and len(v.audio)==1
    assert not v.start_tx()
    v.incoming(a,frame(kind="end",pcm=""))
    assert not v.rx and not v.audio
    v.incoming(a,frame())
    assert not v.rx

def test_timeout_and_trust_revocation():
    v,a,b=fixture()
    v.select("p1",None)
    assert v.start_tx()
    v.tx_last=time.monotonic()-GAP-1
    v.tick()
    assert not v.tx
    assert v.start_tx()
    v.manager.peers["p1"]["verified"]=False
    v.tick()
    assert not v.tx and not v.selected

def test_relay_opt_in_and_no_origin_spoof():
    v,a,b=fixture()
    v.incoming(a,frame(to="B"))
    assert not b.sent
    v.relay=True
    v.incoming(a,frame(to="B",origin="FAKE"))
    assert not b.sent
    v.incoming(a,frame(to="B"))
    assert b.sent[-1]["origin"]=="A"
    v.manager.peers["p2"]["verified"]=False
    v.incoming(a,frame(to="B"))
    assert len(b.sent)==1

def test_via_hub_requires_correct_route():
    v,a,b=fixture()
    v.owner=object()
    v.manager._via={"p1":[{"id":"C","name":"C"}]}
    v.select("p1","C")
    v.incoming(b,frame(to="LOCAL",origin="C"))
    assert not v.rx
    v.incoming(a,frame(to="LOCAL",origin="C"))
    assert v.rx

def test_voice_queue_bounded_and_end_flushes():
    l=Link(None,"p",None,None,False,None,"fp","A","A",2,[CAP])
    l.session="session"
    for _ in range(20):
        assert l.send_voice(frame())
    assert len(l._voice_queue)==4
    assert l._queue.empty()
    l.send_voice(frame(kind="end",pcm=""))
    assert len(l._voice_queue)==1
    assert l._voice_queue[0][1]["kind"]=="end"


def test_legacy_peer_never_receives_voice():
    l=Link(None,"legacy",None,None,False,None,"fp","A","A",2,["control_v1","peer_text"])
    l.session="session"
    assert not l.send_voice(frame())
    assert not l.send(frame())
    assert not l._voice_queue and l._queue.empty()
    assert l.send({"type":"PING","session":"session","t_ms":5})
    assert l._queue.qsize()==1

def test_voice_is_not_counted_as_control_traffic():
    import asyncio
    from radio_bridge.net.protocol import MAX_MESSAGES_PER_WINDOW, PROTOCOL_VERSION
    received=[]
    manager=SimpleNamespace(voice=SimpleNamespace(incoming=lambda link,m: received.append(m)))
    async def exercise():
        l=Link(manager,"p",None,None,False,None,"fp","A","A",PROTOCOL_VERSION,[CAP,"control_v1","peer_text"])
        l.session="session"
        for i in range(25):
            await l._handle(frame(seq=i))
        assert len(received)==25
        assert len(l._recv_times)==0
        await l._handle({"type":"PING","session":"session","seq":26,"t_ms":5})
        assert len(l._recv_times)==1 and l._queue.qsize()==1
        assert MAX_MESSAGES_PER_WINDOW==40
        await l._handle(frame(seq=27,session="other"))
        await l._handle(frame(seq=True))
        assert len(received)==25
        assert not l.closed
    asyncio.run(exercise())

def test_voice_invalid_outbound_frame_not_queued():
    l=Link(None,"p",None,None,False,None,"fp","A","A",2,[CAP])
    l.session="session"
    assert not l.send_voice(frame(session="other"))
    assert not l.send_voice(frame(pcm="invalid"))
    assert not l._voice_queue and l.sent_seq==0


def test_blocked_voice_routes_explain_reason_without_bypassing_trust():
    v,a,b=fixture()
    v.manager.peers["p1"]["verified"]=False
    b.remote_caps=["control_v1","peer_text"]
    assert not v.routes()
    blocked={p["peer"]:p["reason"] for p in v.status()["blocked"]}
    assert "Verify fingerprint" in blocked["p1"]
    assert "update" in blocked["p2"]
    v.select("p1",None)
    assert not v.start_tx()
    v.manager.peers["p1"]["verified"]=True
    assert [r["peer"] for r in v.routes()]==["p1"]
    assert [r["peer"] for r in v.status()["blocked"]]==["p2"]

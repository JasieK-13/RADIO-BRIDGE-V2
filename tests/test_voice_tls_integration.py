"""Loopback-only end-to-end voice over the existing TLS networking fixture.
No microphones, speakers, RF output or remote stations are required.
"""
import json
import time
from websockets.sync.client import connect
from radio_bridge.net.voice import BLOCK
from test_net_net1 import pair, wait_status, _connected, _peer

def until(ws, predicate, seconds=15):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        try:
            data=ws.recv(timeout=max(.05,deadline-time.monotonic()))
        except TimeoutError:
            continue  # slow host: keep waiting until the deadline
        item=json.loads(data) if isinstance(data,str) else data
        if predicate(item):
            return item
    raise AssertionError("Expected voice event not received")

def command(ws, action, **kw):
    ws.send(json.dumps({"action":action,**kw}))

def test_voice_both_directions_and_text_on_existing_tls(pair):
    a,b=pair
    pa=_peer(wait_status(a,_connected))["id"]
    pb=_peer(wait_status(b,_connected))["id"]
    a.action("verify_peer",{"peer_id":pa})
    b.action("verify_peer",{"peer_id":pb})
    with connect(a.base.replace("http:","ws:",1)+"/api/v1/voice",origin=a.base,open_timeout=15) as wa, connect(b.base.replace("http:","ws:",1)+"/api/v1/voice",origin=b.base,open_timeout=15) as wb:
        for ws,peer in ((wa,pa),(wb,pb)):
            until(ws,lambda s:isinstance(s,dict) and any(r["peer"]==peer and r["to"] is None for r in s.get("routes",[])))
            command(ws,"select",peer=peer,to=None)
            until(ws,lambda s:isinstance(s,dict) and s.get("selected")==[peer,None])
        for sender,receiver in ((wa,wb),(wb,wa)):
            command(sender,"start")
            until(sender,lambda s:isinstance(s,dict) and s.get("tx"))
            sample=bytes([7,0])*(BLOCK//2)
            sender.send(sample)
            until(receiver,lambda s:isinstance(s,dict) and s.get("rx"))
            assert until(receiver,lambda s:isinstance(s,bytes))==sample
            command(sender,"stop")
            until(sender,lambda s:isinstance(s,dict) and not s.get("tx"))
            until(receiver,lambda s:isinstance(s,dict) and not s.get("rx"))
        a.action("send_peer_message",{"peer_id":pa,"body":"text after voice"})
        wait_status(b,lambda s:any(m.get("text")=="text after voice" for m in s["messages"]))
        assert not a.status()["transmitter"]["enabled"]
        assert not b.status()["transmitter"]["enabled"]

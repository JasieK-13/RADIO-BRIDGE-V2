const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const mapModel = require("../src/radio_bridge/web/static/network-map-model.js");
const {project, preferences, matches, activityTracker, DEMO} = mapModel;
const browser = {RadioNetworkMap:mapModel};
const renderer = fs.readFileSync(path.join(__dirname,"../src/radio_bridge/web/static/network-map-renderers.js"),"utf8");
new Function("window",renderer)(browser);
const {scene, connectionPaint} = browser.RadioMapRenderers;

const now = Date.parse("2026-12-04T12:00:00Z");
const stamp = new Date(now).toISOString();
const peer = {id: "PR-one", remote_id: "LOCAL-peer", name: "Duplicated label",
  verified: true, enabled: true, status: "connected", link: "direct", since: "2026-12-04T11:59:00Z"};
const fixture = {
  station: {id: "LOCAL-home", name: "Home"},
  stations: [
    {id: "LOCAL-home", name: "Home", latitude: 1, longitude: 2},
    {id: "STN-test", name: "Duplicated label", latitude: 3, longitude: 4, source: "fake"},
    {id: "LOCAL-peer", name: "Merged copy", latitude: 5, longitude: 6, source: "shared"}
  ],
  network: {peers: [peer],
    shared_stations: [{id: "LOCAL-peer", latitude: 5, longitude: 6, accuracy_m: 10000, updated_at: stamp}],
    via: [{id: "LOCAL-remote", name: "Unobserved remote"}]},
  links: [{from: "LOCAL-home", to: "STN-test", path:[[1,2],[3,4]]},
    {from: "LOCAL-home", to: "LOCAL-peer",path:[[1,2],[3,4],[5,6]]}]
};
const at = state => project(state, {now});
const copy = () => structuredClone(fixture);
const connected = at(fixture);
assert.equal(connected.nodes.size, 3);
assert.equal(connected.nodes.get("LOCAL-peer").location.kind, "area");
assert.ok(connected.nodes.get("LOCAL-peer").location.bounds[0][0] < 5);
assert.deepEqual(connected.links.map(l => l.to), ["LOCAL-peer"]);
assert.deepEqual(connected.reference.map(l => l.to), ["STN-test"]);
assert.equal(connected.nodes.has("LOCAL-remote"), false);
assert.ok(matches(connected.nodes.get("STN-test"), "duplicated", "test"));
assert.ok(matches(connected.nodes.get("LOCAL-peer"), "local-peer", "connected"));

const offline = copy();
offline.network.peers[0].status = "offline";
offline.network.peers[0].link = null;
assert.equal(at(offline).nodes.get("LOCAL-peer").status, "offline");
assert.equal(at(offline).nodes.get("LOCAL-peer").location, null);
assert.equal(at(offline).links.length, 0);
const inconsistent = copy();
inconsistent.network.peers[0].status = "offline";
assert.equal(at(inconsistent).nodes.get("LOCAL-peer").status, "uncertain");
const duplicate = copy();
duplicate.network.peers.push({...peer, id: "PR-two"});
assert.equal(at(duplicate).nodes.get("LOCAL-peer").status, "uncertain");
assert.equal(at(duplicate).links.length, 0);
duplicate.network.peers[1].status = "offline";
duplicate.network.peers[1].link = null;
assert.equal(at(duplicate).links.length, 1);
assert.equal(at(duplicate).nodes.get("LOCAL-peer").location, null);
const unverified = copy();
unverified.network.peers[0].verified = false;
assert.equal(at(unverified).nodes.has("LOCAL-peer"), false);
const missing = copy();
missing.network.shared_stations = [];
assert.equal(at(missing).nodes.get("LOCAL-peer").location, null);
assert.equal(at(missing).links.length, 1);
const collision = copy();
collision.stations[2].source="manual";
const collisionView=at(collision);
assert.equal(collisionView.nodes.get("LOCAL-peer").kind,"peer");
assert.equal(collisionView.nodes.get("stored:LOCAL-peer").stationId,"LOCAL-peer");
assert.equal(collisionView.reference.at(-1).to,"stored:LOCAL-peer");
assert.equal(project(fixture,{now: now + 900000}).nodes.get("LOCAL-peer").location, null);
assert.equal(project(fixture,{now, fresh:false}).links.length, 0);
const relink = copy();
relink.network.peers[0].since = "2026-12-04T11:59:51Z";
relink.network.peers[0].last_seen_at = "2026-12-04T11:59:50Z";
relink.network.shared_stations[0].updated_at = "2026-12-04T11:59:45Z";
assert.equal(at(relink).nodes.get("LOCAL-peer").location, null);
assert.equal(at(relink).links.length, 1);
relink.network.shared_stations[0].updated_at = relink.network.peers[0].since;
assert.equal(at(relink).nodes.get("LOCAL-peer").location, null);
relink.network.shared_stations[0].updated_at = stamp;
assert.equal(at(relink).nodes.get("LOCAL-peer").location.kind, "area");
relink.network.peers[0].since = peer.since; // Cached session start cannot supersede the later disconnect.
assert.equal(at(relink).nodes.get("LOCAL-peer").location, null);
delete relink.network.peers[0].since;
assert.equal(at(relink).nodes.get("LOCAL-peer").location, null);
assert.deepEqual(DEMO, {rx:30000, tx:15000, estimate:7000});
assert.deepEqual(preferences({layers:{rx:false, invalid:true}, filter:"test"}),
  {layers:{...preferences().layers, rx:false}, filter:"test"});
assert.deepEqual(preferences(JSON.parse(JSON.stringify(preferences({filter:"unavailable",layers:{tx:true}})))),
  preferences({filter:"unavailable",layers:{tx:true}}));
const layers = {...preferences().layers,tx:true};
const drawing = scene(fixture,connected,layers,"","all");
assert.equal(drawing.features.find(f=>f.id==="LOCAL-peer").type,"area");
assert.equal(drawing.features.filter(f=>f.type==="station").length,2);
assert.equal(drawing.features.filter(f=>f.type==="range").length,6);
const plotted = drawing.links.find(l=>l.kind==="direct");
assert.deepEqual(plotted.path[0],[1,2]);
assert.notDeepEqual(plotted.path.at(-1),[5,6]);
assert.equal(plotted.path.at(-1)[0],connected.nodes.get("LOCAL-peer").location.bounds[0][0]);
assert.equal(drawing.links.filter(l=>l.kind==="reference").length,1);
assert.equal(scene(offline,at(offline),layers,"","all").links.some(l=>l.kind==="direct"),false);
assert.equal(scene(fixture,connected,layers,"local-peer","connected").features.filter(f=>f.type==="area").length,1);
assert.equal(scene(fixture,connected,{...layers,links:false},"","all").links.some(l=>l.kind==="direct"),false);
for(const dashArray of [null, "6 4", "2 4"]){
  const customPaint = {color:"#00aa33",weight:3,opacity:.8,dashArray};
  assert.deepEqual(connectionPaint(customPaint,"direct"),{...customPaint,dashArray:null});
  assert.deepEqual(connectionPaint(customPaint,"reference"),{...customPaint,dashArray:dashArray||"4 5",opacity:.48});
}

const tracker = activityTracker();
const initial = copy();
initial.messages = [{id:1, time:stamp, from:"Old", transport:"peer (test)"}];
assert.deepEqual(tracker.update(initial, at(initial), now), []);
const next = copy();
next.messages = [...initial.messages, {id:2, time:stamp, from_id:"LOCAL-peer", transport:"peer (test)", text:"private"}];
next.outbox = [{id:3,to:"PR-one",time:stamp,status:"Queued to peer link (test; no receipt)",text:"private"},
  {id:4,to:"LOCAL-peer",time:stamp,status:"Local draft — not sent"}];
const events = tracker.update(next, at(next), now + 10);
assert.equal(events.length, 2);
assert.ok(events.some(r => r.text.startsWith("Message received")));
assert.ok(events.some(r => r.text.startsWith("Message queued")));
assert.equal(JSON.stringify(events).includes("private"), false);
assert.equal(tracker.update(next, at(next), now + 20).length, 2);
offline.messages = next.messages;
offline.outbox = next.outbox;
assert.equal(tracker.update(offline, at(offline), now + 30)[0].kind, "connection");
assert.equal(tracker.update(next, at(next), now + 40)[0].text, "Duplicated label · connected");
tracker.update(next, project(next,{now,fresh:false}), now + 50);
next.messages.push({id:5,time:stamp,from:"During disconnect",transport:"peer (test)"});
assert.equal(tracker.update(next, at(next), now + 60).length, 4);
for(let n=6;n<150;n++){
  next.messages=[{id:n,time:stamp,from:"Burst",transport:"peer (test)"}];
  tracker.update(next, at(next), now + n + 100);
}
assert.equal(tracker.update(next, at(next), now + 250).length, 100);
assert.equal(tracker.update(next, at(next), now + 301000).length, 0);
const rapid = activityTracker();
rapid.update(fixture,connected,now);
const transient = copy();
transient.events = [{id:88,kind:"NETWORK",time:stamp,text:"Peer link lost: private-example"},
  {id:89,kind:"NETWORK",time:stamp,text:"Peer link established: private-example"},
  {id:90,kind:"SYSTEM",time:stamp,text:"Peer link established: demo"}];
const brief = rapid.update(transient,at(transient),now+10);
assert.deepEqual(brief.map(row=>row.text),["Local peer link established","Local peer link lost"]);
assert.equal(rapid.update(transient,at(transient),now+20).length,2);

const aliases = activityTracker();
aliases.update(fixture,connected,now);
const aliased = copy();
aliased.network.peers.push({...peer,id:"PR-adopted",verified:false,name:"Unverified alias",status:"offline",link:null});
aliased.messages = [
  {id:101,time:stamp,from_id:"LOCAL-peer",from:"  Saved operator label  ",transport:"peer (test)"},
  {id:102,time:stamp,from_id:"LOCAL-peer",transport:"peer (test)"},
  {id:103,time:stamp,from_id:"LOCAL-peer",from:"Relay origin",transport:"peer relay (test)"}
];
aliased.outbox = [
  {id:104,time:stamp,to:"PR-adopted",to_name:"Saved destination",status:"Queued to peer link (test; no receipt)"},
  {id:105,time:stamp,to:"PR-adopted",status:"Queued to peer link (test; no receipt)"}
];
const labels=aliases.update(aliased,at(aliased),now+10).map(row=>row.text);
assert.deepEqual(labels.sort(),[
  "Message received · LOCAL-peer",
  "Message received · Saved operator label",
  "Message queued · PR-adopted",
  "Message queued · Saved destination",
  "Relayed message received · Relay origin"
].sort());
console.log("Network map projection, consent, filtering and bounded activity assertions passed");

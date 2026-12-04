/* Local projection of the existing status API. No discovery or routing side effects. */
(function(root){
  "use strict";
  const LOCATION_TTL = 900000;
  const ACTIVITY_LIMIT = 100;
  const ACTIVITY_TTL = 300000;
  const DEMO = Object.freeze({rx: 30000, tx: 15000, estimate: 7000});
  const STATES = ["connected", "connecting", "offline", "disabled", "refused", "blocked", "uncertain"];
  const LAYERS = Object.freeze({
    stations: true, links: true, reference: true, rx: true, tx: false, estimate: true,
    gps: true, trail: true, activity: true
  });
  const validId = id => typeof id === "string" && id.length > 0 && id.length <= 64;
  const label = value => typeof value === "string" ? value.trim() : "";
  const position = entry => entry && Number.isFinite(entry.latitude) && Math.abs(entry.latitude) <= 90 &&
    Number.isFinite(entry.longitude) && Math.abs(entry.longitude) <= 180;
  const timestamp = value => typeof value === "string" ? Date.parse(value) : NaN;
  const bounds = (entry, metres) => {
    const dLat = metres / 111320;
    const dLon = dLat / Math.max(.05, Math.cos(entry.latitude * Math.PI / 180));
    return [[Math.max(-90, entry.latitude - dLat), entry.longitude - dLon],
            [Math.min(90, entry.latitude + dLat), entry.longitude + dLon]];
  };

  function peerStatus(rows, fresh){
    if(!fresh)return "stale";
    const direct = rows.filter(row => row.enabled !== false && row.link === "direct");
    if(direct.length === 1 && direct[0].status === "connected")return "connected";
    if(direct.length || rows.some(row => row.status === "connected"))return "uncertain";
    const states = new Set(rows.map(row => row.enabled === false ? "disabled" : row.status));
    const state = states.values().next().value;
    return states.size === 1 && STATES.includes(state) ? state : "uncertain";
  }

  function receivedOnCurrentLink(entry, peer){
    const since = timestamp(peer.since);
    // The API timestamps both events at second precision. Equal timestamps
    // cannot distinguish a cached fix from one received on this connection.
    return Number.isFinite(since) &&
      (peer.last_seen_at == null || since > timestamp(peer.last_seen_at)) &&
      timestamp(entry?.updated_at) > since;
  }

  function project(state, {fresh = true, now = Date.now()} = {}){
    const localId = state.station?.id;
    const peers = state.network?.peers || [];
    const groups = new Map(), shared = new Map(), nodes = new Map(), localEntries = new Map();
    for(const row of peers){
      if(!validId(row.remote_id) || row.remote_id === localId)continue;
      if(!groups.has(row.remote_id))groups.set(row.remote_id, []);
      groups.get(row.remote_id).push(row);
    }
    for(const entry of state.network?.shared_stations || []){
      const received = timestamp(entry.updated_at);
      if(!position(entry) || !(entry.accuracy_m > 0 && entry.accuracy_m <= 100000) ||
          !(received <= now && now - received < LOCATION_TTL))continue;
      if(!shared.has(entry.id) || timestamp(shared.get(entry.id).updated_at) < received)shared.set(entry.id, entry);
    }
    const verifiedIds = new Set([...groups].filter(([,rows])=>rows.some(row=>row.verified===true)).map(([id])=>id));
    for(const station of state.stations || []){
      if(!validId(station.id) || station.source === "shared" || localEntries.has(station.id))continue;
      const kind = station.id === localId ? "local" : station.source === "fake" ? "test" : "manual";
      let id = station.id;
      while(verifiedIds.has(id) || nodes.has(id))id="stored:"+id;
      localEntries.set(station.id,id);
      nodes.set(id, {...station,id,stationId:station.id,kind,status:kind === "local" ? (fresh ? "local" : "stale") : kind,
        location: position(station) ? {kind: "point", ...station} : null});
    }
    if(validId(localId) && !nodes.has(localId)){
      nodes.set(localId, {id: localId, name: state.station.name, kind: "local", status: fresh ? "local" : "stale", location: null});
    }
    const links = [];
    for(const [id, rows] of groups){
      const verified = rows.filter(row => row.verified === true);
      if(!verified.length)continue;
      const status = peerStatus(rows, fresh);
      const active = verified.find(row => row.enabled !== false && row.status === "connected" && row.link === "direct");
      const connected = status === "connected" && Boolean(active);
      const peer = active || verified[0];
      const cached = shared.get(id);
      // Shared locations carry a station ID but no local peer record ID.
      const entry = connected && rows.length === 1 && receivedOnCurrentLink(cached, peer) ? cached : null;
      const node = {id, name: peer.name || peer.remote_name || id, kind: "peer",
        status: status === "connected" && !active ? "uncertain" : status, since: peer.since,
        lastSeen: peer.last_seen_at, latency: connected ? peer.latency_ms : null,
        location: entry ? {...entry, kind: "area", bounds: bounds(entry, entry.accuracy_m),
          expiresAt: timestamp(entry.updated_at) + LOCATION_TTL} : null};
      nodes.set(id, node);
      if(connected && validId(localId))links.push({from: localId, to: id, kind: "direct", latency: node.latency});
    }
    const reference = (state.links || []).map(l=>({...l,to:localEntries.get(l.to)}))
      .filter(l => l.from === localId && nodes.get(l.from)?.location &&
        ["manual","test"].includes(nodes.get(l.to)?.kind) && nodes.get(l.to)?.location);
    return {nodes, links, reference, fresh};
  }

  function preferences(value){
    const layers = {...LAYERS};
    for(const key of Object.keys(layers))if(typeof value?.layers?.[key] === "boolean")layers[key] = value.layers[key];
    const filter = ["all","connected","unavailable","manual","test"].includes(value?.filter) ? value.filter : "all";
    return {layers, filter};
  }

  function matches(node, query, filter){
    if(query && ![node.name, node.stationId || node.id].some(value => String(value || "").toLowerCase().includes(query)))return false;
    if(filter === "all")return true;
    if(filter === "unavailable")return node.kind === "peer" && node.status !== "connected";
    return node.kind === filter || node.status === filter;
  }

  function messageActivity(state){
    const peers = new Map();
    for(const peer of state.network?.peers || []){
      if(!validId(peer.id))continue;
      const name = peer.verified === true ? label(peer.name) : "";
      peers.set(peer.id, peers.has(peer.id) ? "" : name);
    }
    const queued = (state.outbox || []).filter(r => r.id != null && r.status === "Queued to peer link (test; no receipt)")
      .map(r => ({id: "tx:" + r.id, kind: "message", time: r.time,
        text: "Message queued · " + (label(r.to_name) || peers.get(r.to) || (validId(r.to) ? r.to : "destination unknown"))}));
    const received = (state.messages || []).filter(r => r.id != null && ["peer (test)","peer relay (test)"].includes(r.transport))
      .map(r => ({id: "rx:" + r.id, kind: "message", time: r.time,
        text: (r.transport === "peer relay (test)" ? "Relayed message received · " : "Message received · ") +
          (label(r.from) || (validId(r.from_id) ? r.from_id : "sender unknown"))}));
    return [...queued, ...received];
  }

  function linkActivity(state){
    // Older diagnostics are human-readable. Retain only the event class, never
    // derive station identity or routes from the log text.
    return (state.events || []).flatMap(row=>{
      if(row.kind !== "NETWORK" || row.id == null || typeof row.text !== "string")return [];
      const established = row.text.startsWith("Peer link established:");
      const lost = row.text.startsWith("Peer link lost:");
      if(!established && !lost)return [];
      return [{id:"link:"+row.id,kind:"connection",time:row.time,connected:established,
        text:established ? "Local peer link established" : "Local peer link lost"}];
    });
  }

  function activityTracker(){
    let ready = false, previous = new Map(), seen = new Set(), records = [], sequence = 0;
    let stationId, newestRecord = 0;
    function update(state, model, now = Date.now()){
      const current = new Map([...model.nodes.values()].filter(n => n.kind === "peer").map(n => [n.id, n]));
      const incoming = [...messageActivity(state), ...linkActivity(state)];
      const recordId = Math.max(0, ...incoming.map(row => Number(row.id.split(":")[1]) || 0));
      if(stationId !== state.station?.id || (recordId && recordId < newestRecord)){
        ready = false;
        records = [];
      }
      stationId = state.station?.id;
      newestRecord = recordId;
      if(ready && model.fresh){
        const changes = [];
        for(const node of current.values()){
          const before = previous.get(node.id)?.status;
          if(before !== node.status && (before || node.status === "connected")){
            changes.push({kind: "connection", time: new Date(now).toISOString(), text: node.name + " · " + node.status,
              connected: node.status === "connected" ? true : before === "connected" ? false : null});
          }
        }
        for(const node of previous.values()){
          if(!current.has(node.id) && node.status === "connected"){
            changes.push({kind: "connection", time: new Date(now).toISOString(),
              text: node.name + " · no longer visible", connected: false});
          }
        }
        const transitions = new Set(changes.map(row => row.connected));
        for(const row of incoming){
          if(!seen.has(row.id) && (row.kind === "message" || !transitions.has(row.connected)))changes.push(row);
        }
        changes.sort((a,b) => (timestamp(a.time) || 0) - (timestamp(b.time) || 0));
        for(const row of changes)records.push({...row, id: ++sequence, expiresAt: now + ACTIVITY_TTL});
      }
      records = records.filter(r => now < r.expiresAt).slice(-ACTIVITY_LIMIT);
      previous = current;
      seen = new Set(incoming.map(row => row.id));
      ready = model.fresh;
      return records.slice().reverse();
    }
    return {update};
  }

  const api = {project, preferences, matches, activityTracker, DEMO, bounds};
  if(typeof module !== "undefined")module.exports = api;
  else root.RadioNetworkMap = api;
})(typeof window === "undefined" ? null : window);

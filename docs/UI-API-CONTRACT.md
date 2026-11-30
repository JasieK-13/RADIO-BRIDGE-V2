# UI adapter contract (draft)

The UI consumes a provider with asynchronous getState(), subscribe(listener) returning unsubscribe, and dispatch(action, payload). Simulation provider is the only implementation in the current prototype. Future provider translates requests into versioned API calls and WebSocket updates. No radio engine imports in frontend.

State snapshot: station {id,name}, mode ("simulation" or "live"), receiver {state,backend}, transmitter {state,enabled}, network {state,peers}, events [{id,kind,time,text}], settings {stationName}, messages [{from,text,time}], positions [{radio,latitude,longitude,time}]. Prototype uses fictional identifiers and synthetic coordinates.

Proposed HTTP: GET /api/v1/status, GET /api/v1/events, GET /api/v1/settings, PATCH /api/v1/settings, WS /api/v1/updates. Server-side validation, revisioning, authorization and safety checks required. Live PTT and RF configuration intentionally not part of this UI sprint. Simulation actions must never be routed to hardware. Future live mode separate explicit configuration and authorization. Exact live event schema subject to decoder verification.

UI receives immutable snapshots; backend owns truth. Browser reload or closing must not change radio state. No GPS/voice recording by default; no sensitive payloads in generic logs.

# UI adapter contract (draft)

The UI consumes a provider with asynchronous getState(), subscribe(listener) returning unsubscribe, and dispatch(action, payload). Simulation provider is the only implementation in the current prototype. Future provider translates requests into versioned API calls and WebSocket updates. No radio engine imports in frontend.

State snapshot: station {id,name}, mode ("simulation" or "live"), receiver {state,backend}, transmitter {state,enabled}, network {state,peers}, events [{id,kind,time,text}], settings {stationName, autoLocation {enabled, interval_minutes}}, messages [{from,text,time}], positions [{radio,latitude,longitude,time}], stations [{id,name,latitude,longitude,source,accuracy_m?,updated_at?}], links [{from,to,distance_km,bearing_deg,path}]. Prototype uses fictional identifiers and synthetic coordinates; device location is opt-in via browser permission and stored locally only.

Proposed HTTP: GET /api/v1/status, GET /api/v1/events, GET /api/v1/settings, PATCH /api/v1/settings, WS /api/v1/updates. Server-side validation, revisioning, authorization and safety checks required. Live PTT and RF configuration intentionally not part of this UI sprint. Simulation actions must never be routed to hardware. Future live mode separate explicit configuration and authorization. Exact live event schema subject to decoder verification.

UI receives immutable snapshots; backend owns truth. Browser reload or closing must not change radio state. No GPS/voice recording by default; no sensitive payloads in generic logs.

## 2026-11-30 — Messaging and toolbar refinement
Owner wants minimal demo labels, visible Tools / Messages / Commands / Settings and station message composition. Prominent toolbar and inbox/outbox with local mock compose now implemented; compact simulation status and illustrative-map label remain for clarity. IP text, FM spoken announcements and actual DMR SMS are separate transports; only the first two are intended for the existing analogue-output architecture, subject to implementation and RF authorization. Actual send controls disabled; no live delivery. See [messaging design](MESSAGING-DESIGN.md).
Mock state now includes outbox [{id,to,text,time,status}], with compose_message action saving only local test drafts. Live messaging endpoint and acknowledgment contract deferred until core network implementation.

## V0.1.0 implementation — 2026-11-30
Foundation code committed on develop: Python 3.11+ package, FastAPI local-only API, SQLite settings/station ID/synthetic history and test drafts, simulated RX/fault state, rotating application log, Windows/Linux setup and launch scripts, HTTP provider with polling/reconnect, initial automated tests and CI matrix. Approved UI retained. Use setup/start scripts rather than a static HTTP server. Actual API GET /api/v1/status and POST /api/v1/actions; one-second polling for now, WebSocket later. See [installation and acceptance tests](FOUNDATION-TEST.md). Tests written but no execution result confirmed from GitHub yet. Owner PC and actual browser testing pending. RF output disabled, no actual network messages, decoder or mapping backend. Main unchanged.

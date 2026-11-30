# Messaging and operator controls

Date: 2026-11-30. Approved direction: classic single-page workspace, permanent map, prominent Tools / Messages / Commands / Settings toolbar. Remove large redundant demo headings; retain compact simulation status and label fictional map data; live mode never displays demo indicators. RF safety status remains visible.

## Messaging design
- Inbox: received DMR SMS, station-to-station IP messages and command events, distinguished by origin and transport. Show sender, destination, time, transport and read status; no automatic broadcast or forwarding by default.
- Composer: choose trusted station, type text, choose delivery method. IP text goes to remote station inbox; optional explicitly selected FM spoken announcement uses remote station TTS after safety and authorization checks. No assumption of handheld delivery or acknowledgment over FM. Actual outgoing DMR SMS requires capable DMR TX and protocol support, out of scope with current FM-only TX.
- Outbox: local drafts, queued, sent to peer, acknowledged by peer, failed, expired. Acknowledgment of IP delivery is not evidence that a handheld heard FM or read SMS. No blind retry of stale RF announcements. Keep messaging independent from voice media.
- DMR received SMS goes from decoder event adapter into local message store and optional command engine. Forward to selected trusted peers only under explicit policy; no unrelated traffic or GPS sharing by default.
- Proposed backend message envelope: id, created_at, origin_station_id, recipient_station_id, optional authorized radio_id, transport, body, status, expires_at. Authenticate peers, validate payloads, deduplicate and limit queues, retain/delete according to user preferences. Messages and keys excluded from general debug logs by default.
- Current prototype: local test compose, two fictional recipients, inbox and local outbox with status "Local draft — not sent". All live-send controls disabled. No actual delivery, radio control, TTS, persistence or backend implemented.
- Future route: core voice first, then reliable IP messaging and DMR receive integration, then authorized FM TTS. DMR TX remains optional future upgrade.

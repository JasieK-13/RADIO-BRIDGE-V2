# Mobile stations and deployment

Status: owner requested 2026-11-30. Planned; no mobile hosting or remote API implemented. Keep approved classic single-page UI and £0 initial software budget.

## Node roles
- RF gateway: Windows/Linux host, local SDR/decoder, suitable authorized TX hardware, media and control plane.
- Virtual station: phone/tablet/PC browser with a unique authenticated station identity, microphone/speaker PTT, IP messaging/images, optional consented GPS/camera. Runs as a foreground endpoint and uses a trusted RF gateway for optional radio audio. Can join without SDR. Not an independent RF gateway.
- Remote operator: browser UI controlling an existing authorized gateway, permissions scoped by role; distinct from virtual station identity.
- Future physical mobile gateway: Android USB-host/OTG RTL-SDR and native audio/foreground service adapter feasibility; iPadOS USB/accessory and background constraints require separate native feasibility work. Do not assume Python desktop stack runs natively on either. No promise of unattended operation, app store distribution or free signing.

## Architecture
Keep core station/control schema OS-neutral. Local loopback API remains local-only; add separately authenticated remote HTTPS gateway with authorization, peer identity, origin checks and per-action capability. No public port forwarding of current API. Private overlay network candidate; browser audio WebRTC (DTLS-SRTP, microphone permission, jitter buffering); gateway RTP/Opus path remains independent with adapter. Secure origin required for microphone/camera/geolocation; verify mobile browser compatibility, connection reconnect, permission refusal and background suspension. PWA installability optional. Native mobile app only if needed for background PTT, USB host or OS services.

Use role/capability discovery: voice endpoint, map, GPS, camera, image decode, RF receiver/transmitter capability. Position opt-in, timestamped, with source/accuracy; phone location must not overwrite unrelated host gateway location. No real GPS by default. User-controlled sharing, expiry, revocation. Phone lock/background or connection loss must release logical PTT, discard stale audio and never leave RF keyed. RF transmission remains prohibited until suitable hardware, authorization and safety tests.

## Milestones
MOB1 responsive secure remote dashboard, read-only then scoped controls.
MOB2 independent virtual station, browser audio/messaging, reconnect and permissions.
MOB3 optional foreground GPS/camera/image sharing, home-screen installation.
MOB4 native Android USB SDR/audio prototype if needed; evaluate Apple native feasibility separately.
Core V0.1.0 verification and receiver/voice proof remain first. No new equipment purchases now.

References: https://developer.apple.com/documentation/Xcode/configuring-background-execution-modes ; https://f-droid.org/en/packages/marto.rtl_tcp_andro/ ; https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia ; https://github.com/bastibl/gnuradio-android

## Fixed and moving station deployment
Proposed topology: independently operating full gateways on Windows/Linux, fixed or mobile profile, and browser virtual stations attached to a selected trusted gateway service. Home PC is an optional always-on anchor for mobile browser sessions and shared history, not a mandatory relay for every full-gateway connection. Private overlay direct links or relayed fallback (Tailscale candidate); do not expose existing localhost API. Internet loss isolates remote voice; local receive and authorized local processing can continue, stale voice is dropped, bounded queued data retried with expiration and deduplication. Reconnect restores station identity and status, never resumes PTT automatically. Fixed profile uses configured position; mobile uses consented timestamped GPS from local receiver or deliberately paired phone/tablet, with stale/unknown indication. Wi-Fi-only iPads lack built-in GNSS; browser location accuracy/background availability not guaranteed. Position-based coverage moves with gateway and remains separate from virtual station position; preserve historic observations with location at observation time. A vehicle laptop can host full gateway with appropriate hardware and internet hotspot; iPad can be dashboard/virtual endpoint, not assumed direct SDR host. Secure hardware, safe power with ignition/battery protection, no unattended RF until authorization and fail-safe testing, no driver interaction while driving. Start with one PC and one phone endpoint, then two full gateways; no additional purchases before inventory. This remains proposed, not implemented.

# Imaging, SSTV and camera automation

Status: owner requested 2026-11-30. Planned; no decoder, capture, upload or RF image transmission implemented. Preserve classic map-first single-page UI. Add prominent Images toolbar entry and expandable image console/gallery; latest thumbnail optional, not crowding main map. Share photos only from own/consenting sources, explicit recipients and user-controlled retention.

## Independent paths
1. SSTV RX: authorized analog demodulated PCM before speech-only filters/Opus; detect supported SSTV formats, decode with established engine, display progress and completed image in local gallery. Keep image metadata (station, UTC, format, quality if measurable, source). Mark incomplete frames. Do not send SSTV through DMR speech vocoder or assume Opus voice processing preserves image tones. Bench test WAV fixtures, independent reference decoder.
2. Image over IP: upload selected image from browser/phone/host into station store, optionally share to authenticated peer inbox/gallery with size limits, MIME/actual image validation, dedupe, expiry, acknowledgments; retain original locally per user choice. No automatic public upload. Strip location metadata by default, explicit opt-in for sharing location.
3. SSTV TX: image -> established encoder -> local WAV/playback proof; possible future RF output via suitable authorized analogue TX with explicit selection and channel arbitration. No RF output in early phase; no unattended RF scheduling enabled. Confirm transmission permissions, equipment, duty cycle and fail-safe before enabling. Never assume image heard or decoded. Keep voice priority and do not interrupt active calls.
4. Camera capture: user explicitly selects own camera, preview and manual snapshot; PC/Linux host scheduler for unattended local/authorized private IP capture where appropriate; phone browser foreground capture only, background/locked not guaranteed. Camera permission, visible active indicator, start/stop, selectable interval, destination, duration, max count, storage cap, no hidden capture, no capture from third-party cameras without permission. Default off. No automatic RF transmissions; missed intervals not replayed in a burst. A separate reviewed future feature for RF image scheduling only where lawful and safe.
5. Optional upload adapter: private station gallery by default; user may explicitly configure Telegram/n8n or another authenticated destination later, off by default, avoid exposing private imagery or metadata. No dependency on external service.

## Candidate tools
Evaluate Open-SSTV, sstv-toolkit or other existing encoder/decoder libraries against fixtures; check licenses, Windows/Linux deployment, automatic VIS detection and supported modes; Robot 36, Martin M1, Scottie S1 and PD120 initial candidates. No irreversible library choice. Host camera adapter could use OpenCV after device/platform verification. Browser getUserMedia requires permission and secure origin; no background guarantee.

## Suggested modules (only create as needed)
imaging/models.py, sstv_decoder.py, sstv_encoder.py, camera.py, scheduler.py, gallery.py, transfer.py; storage image metadata and private file store; web/static/images.js. Share media/voice arbitration API and station capability model. No image processing in real-time voice path. File limits, safe generated names, never arbitrary URL/file read; no image content in generic logs.

## Delivery order
IMG1 local image gallery and private IP transfer; IMG2 decode known SSTV WAV and authorized analog PCM; IMG3 manual encode/playback with no RF; IMG4 manual camera and opt-in interval capture to local/private IP gallery; IMG5 reviewed lawful analogue TX integration, optional scheduled RF feature only after verification. Core foundation/receiver/voice first; imaging adapter may be developed in parallel on synthetic data.

References: https://github.com/bucknova/Open-SSTV ; https://github.com/milesburton/sstv-toolkit ; https://developer.mozilla.org/en-US/docs/Web/API/Media_Capture_and_Streams_API/Taking_still_photos

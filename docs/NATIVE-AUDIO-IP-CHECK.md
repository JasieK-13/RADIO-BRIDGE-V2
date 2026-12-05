# Manual native device-to-IP test

Use two isolated local development instances with separate temporary station data and unused ports. Leave the operational Radio Bridge instance alone. Keep RF and AUX/VOX equipment disconnected, and use only audio you are authorised to receive. This test has a 30-second manual window and sends only to the chosen verified direct peer.

## Start the isolated instances

In each checkout, use a dedicated Python environment with the normal Radio Bridge dependencies and the optional sounddevice package. The prior Windows bench used sounddevice 0.5.3. The Windows wheel supplies PortAudio; Linux may require the system PortAudio library. Raw streams have no NumPy requirement. [Dependency installation](https://python-sounddevice.readthedocs.io/en/0.5.3/installation.html)

For a same-PC Windows test, open two PowerShell windows in the local feature checkout. If using the existing disposable bench interpreter, the command prefix is:

```powershell
$py = "$env:TEMP\radio-bridge-native-device-check\Scripts\python.exe"
$env:PYTHONPATH = (Resolve-Path .\src).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
```

In the first window:

```powershell
$env:RADIO_BRIDGE_DATA_DIR = Join-Path $env:TEMP ('rb-native-send-' + [guid]::NewGuid())
& $py -X utf8 -m radio_bridge --port 18765 --net-port 18766 --net-bind 127.0.0.1 --no-upnp --no-stun --no-udp-path
```

In the second window:

```powershell
$env:RADIO_BRIDGE_DATA_DIR = Join-Path $env:TEMP ('rb-native-listen-' + [guid]::NewGuid())
& $py -X utf8 -m radio_bridge --port 18775 --net-port 18776 --net-bind 127.0.0.1 --no-upnp --no-stun --no-udp-path
```

Use unused ports if these are already occupied and check the actual control ports on both dashboards. For a two-PC test, use the existing trusted private networking setup on both hosts and do not expose either dashboard or enable UPnP. Add the listening station as a peer from the sending station only. Both operators verify the other station's displayed fingerprint independently.

## Configure and run

1. Keep **Browser PC voice** off. Open **Settings → Audio → Background radio gateway audio** on each test instance and select **Refresh devices and peers**.
2. On the sender, route SDR++ audio into the chosen virtual cable playback endpoint if using one. Select the corresponding recording endpoint, backend and tested format in Radio Bridge, then **Save capture**. On the receiving station select the intended physical speakers or headphones at low volume, then **Save playback**. Input and output may independently use 16 or 48 kHz and mono or stereo.
3. Click **Test saved devices** on each station. This attempts to start and then close the saved streams without reading or writing any samples. If a device fails, record its complete backend error. Leave latency on **Driver default** for the first attempt.
4. On the receiving station choose the sender and click **Listen for 30 s**. On the sender choose the receiver, click **Send IP audio for 30 s** and confirm. The owner lease runs server-side. Either dashboard can close, and sessions expire automatically. Use **Stop** on both stations when you finish.
5. Record the selected names/backends/formats, whether the audio was intelligible, signal levels, and captured/played/stale/drop/underrun/overrun counts. Test stop and a disconnect with RF equipment still disconnected. A lost lease requires explicit restart. Close only the two isolated processes afterward.

If a device is missing, renamed, duplicated or rejects the format, refresh and explicitly save an available endpoint. Host APIs can cache their device inventories; restart only the isolated test process if a device change is not visible. A capability check and simulated tests do not establish actual audibility or driver stability.

## Measure one-way audio latency

Use a recorder with two synchronised channels at 48 kHz. Feed a reference copy of a short synthetic marker to channel 1 at the cable input. Feed channel 2 from the receiver's headphone/line output via an appropriate line-level input, or use a microphone fixed near its speaker. Keep the test path isolated from RF and avoid creating an acoustic or electrical feedback loop. Both tracks must share one recorder clock. Independent workstation clocks, status-poll times, and a one-second diagnostics sample cannot establish one-way audio latency.

1. Fix the backend, negotiated formats, buffer settings and levels. Start the receiver's manual Listen window before the sender. Record the reference and returned markers together.
2. Use 20 short, low-level tone bursts or chirps at about one per second. Keep each marker easily distinguishable from background sound and silence. Repeat three runs. Report the first marker separately from steady-state markers so startup does not skew the distribution.
3. For each paired marker, mark the first arrival on both tracks, or cross-correlate the marker windows using the same detection rule throughout. Calculate `1000 * (receiver sample index - reference sample index) / 48000` milliseconds. Count missing markers separately. Report median, p95 and maximum of matched markers, together with loss and gateway counters. Note if measurement includes speaker and room delay.
4. Record a local reference pass with the IP path out of circuit if you need to estimate test-fixture delay. That difference is supplemental. The unadjusted end-to-end result is the audible-path metric.

Run the same procedure with both test browsers closed after manually starting the sessions, then repeat under longer steady operation in explicitly bounded sessions. Compare while the sender and receiver are both active. Do not infer per-packet loss from end-of-session totals.

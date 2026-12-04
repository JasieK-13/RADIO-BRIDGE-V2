# Two-second SDR++ cable check on Windows

Use the isolated `native-audio-checkout`. Leave the operational Radio Bridge instance running on develop. This check opens the two explicitly selected audio devices for a short local test. Keep RF and AUX/VOX equipment disconnected. Use audio you are authorised to receive and start with headphones or speakers at low volume.

## Prepare a disposable environment and select devices

From the `native-audio-checkout` directory in PowerShell:

```powershell
$bench = Join-Path $env:TEMP 'radio-bridge-native-device-check'
py -3.11 -m venv $bench
$python = Join-Path $bench 'Scripts\python.exe'
& $python -m pip install 'sounddevice==0.5.3'
$env:PYTHONPATH = (Resolve-Path .\src).Path
& $python .\tools\check_native_audio.py list
```

This uses the earlier optional dependency pin. The Windows pip package includes PortAudio. The raw streams do not require NumPy. [sounddevice installation](https://python-sounddevice.readthedocs.io/en/0.5.3/installation.html)

In SDR++, set the audio output for the active receiver to **CABLE Input**. In the device list choose **CABLE Output** as the recording device and **physical speakers or headphones** as the output. Prefer matching WASAPI entries when available and use indices from this session. The cable's playback endpoint feeds its recording endpoint. [VB-Audio Cable](https://vb-audio.com/Cable/)

## Run the checks

Set the values below using the actual indices from the list. Each check prompts for explicit confirmation.

```powershell
$Cable = Read-Host 'CABLE Output recording index'
$Speakers = Read-Host 'Physical speakers or headphones index'
& $python .\tools\check_native_audio.py tone --input $Cable --output $Speakers
& $python .\tools\check_native_audio.py cable --input $Cable --output $Speakers
```

First confirm that the tone is audible on the selected speakers. Then play authorised receive audio in SDR++ while starting the cable check. It captures two seconds into memory and plays the clip once, then closes both streams. No runtime data or recording file is written. If either endpoint is mono-only, add `--input-channels 1` or `--output-channels 1` to the applicable command.

The voice-mode check requests 16 kHz exactly. If it reports an unavailable format, record the selected device indices, host API, rate, channel setting and error. A 48 kHz-only endpoint requires an approved streaming resampler before entering the 16 kHz voice path. Do not treat an audible local clip as end-to-end IP device verification. The actual broker has passed synthetic two-station testing. Sustained live forwarding still needs a bounded worker handoff and measured capture age. Physical TX remains outside this test.

"""Regenerate the LAN download page from the artefacts in dist/lan.

Usage (repository root):
    python packaging/lan-download-page.py
    python packaging/lan-download-page.py --directory dist/lan

The page is written to index.html next to the artefacts and is not tracked in
git; only this generator is. Missing artefacts are skipped, so a partial build
still produces a usable page.
"""
import argparse
import hashlib
import io
import os
from pathlib import Path

FILES = [
    ("windows", "radio-bridge-windows.exe", "Windows exe"),
    ("appimage", "radio-bridge-0.1.0-x86_64.AppImage", "Linux AppImage"),
    ("deb", "radio-bridge_0.1.0_amd64.deb", "Linux .deb"),
    ("tarball", "radio-bridge-linux-x86_64.tar.gz", "Linux tarball"),
    ("binary", "radio-bridge", "Linux one-file binary"),
]

FIREWALL = (
    'Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile","-Command",'
    '"Get-NetFirewallRule | Where-Object DisplayName -like \'Radio Bridge*\' | '
    'Remove-NetFirewallRule; New-NetFirewallRule -DisplayName \'Radio Bridge control\' '
    '-Direction Inbound -Action Allow -Protocol TCP -LocalPort 8766 -Profile Any; '
    'New-NetFirewallRule -DisplayName \'Radio Bridge discovery\' -Direction Inbound '
    '-Action Allow -Protocol UDP -LocalPort 8767 -Profile Any; New-NetFirewallRule '
    '-DisplayName \'Radio Bridge download\' -Direction Inbound -Action Allow '
    '-Protocol TCP -LocalPort 5544 -Profile Any"'
)


def digest(path):
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def mb(size):
    return round(size / (1024 * 1024), 1)


def build(directory):
    info = {}
    for key, name, _ in FILES:
        path = directory / name
        if path.exists():
            info[key] = digest(path)

    def hash_block(key, label):
        if key not in info:
            return "<p><small>%s not built.</small></p>" % label
        sha, size = info[key]
        return ("<p><small>SHA-256: <code>%s</code> (%s MB)</small></p>" % (sha, mb(size)))

    def button(key, name, label):
        if key not in info:
            return ""
        return ('<p><a class="button" href="%s" download>Download %s (%s MB)</a></p>'
                % (name, label, mb(info[key][1])))

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Radio Bridge V2 - clients</title>
<style>
body{{font-family:'Segoe UI',Arial,sans-serif;max-width:720px;margin:40px auto;padding:0 16px;color:#222;background:#f5f4ef}}
h1{{font-size:21px}}h2{{font-size:15px;margin-top:26px}}h3{{font-size:13px;margin-top:18px}}
code,pre{{background:#e8e6df;padding:2px 6px;border-radius:3px;font-size:12.5px}}
pre{{padding:10px;overflow:auto}}
a.button{{display:inline-block;background:#315b89;color:#fff;padding:12px 20px;text-decoration:none;border-radius:3px;margin:8px 0;font-weight:bold}}
a.alt{{color:#315b89}}small{{color:#666}}
.badge{{background:#dbe7d5;border:1px solid #9fbe8f;color:#315b26;font-size:11px;padding:1px 6px;border-radius:3px}}
.disclaimer{{background:#fbe9e7;border:2px solid #c0392b;color:#7b241c;padding:12px 16px;border-radius:4px;font-size:13px;margin-bottom:18px}}
</style></head><body>
<div class="disclaimer">
<strong>TESTING BUILDS &mdash; NOT FOR PRODUCTION.</strong>
These binaries are for development and controlled testing only. RF output is disabled, the control
protocol and file layout may change without migration, there is no support or warranty, and nothing
here is a release. Do not use them for live, commercial, emergency or safety-critical work.
</div>
<h1>Radio Bridge V2 &mdash; client builds <span class="badge">STUN on startup</span></h1>
<p>Built 2026-12-03 from <code>develop</code> at <code>8241f0c</code>. Includes packet sync (#23):
durable peer presence with <code>link</code>/<code>hops</code>, pin-conflict refusal, opt-in
location and peer-list sharing for verified peers, and control-port auto-selection. Every build
performs a STUN lookup at startup when networking is enabled, so a client reports its public UDP
endpoint without extra flags. The browser PC-voice feature is included; the acoustic path is still
unverified.</p>

<h2>Windows &mdash; one file, no Python needed</h2>
{button('windows', 'radio-bridge-windows.exe', 'radio-bridge-windows.exe')}
{hash_block('windows', 'Windows exe')}
<pre>radio-bridge-windows.exe --port 8765 --net-port 8766 --net-bind 0.0.0.0</pre>
<p><small>Unsigned exe: SmartScreen may ask once. Console window stays open with the log.</small></p>

<h3>Allow it through Windows Firewall</h3>
<p>Paste this into a normal PowerShell and approve the UAC prompt (recreates the rules each run):</p>
<pre>{FIREWALL}</pre>
<p><small>Swap <code>-Profile Any</code> for <code>-Profile Private</code> to keep it to trusted networks.</small></p>

<h2>Linux &mdash; AppImage</h2>
{button('appimage', 'radio-bridge-0.1.0-x86_64.AppImage', 'AppImage')}
{hash_block('appimage', 'AppImage')}
<pre>chmod +x radio-bridge-0.1.0-x86_64.AppImage
mkdir -p ~/rb-data
RADIO_BRIDGE_DATA_DIR=~/rb-data ./radio-bridge-0.1.0-x86_64.AppImage \\
  --open-browser --port 8765 --net-port 8766 --net-bind 0.0.0.0</pre>

<h2>.deb installer &mdash; Ubuntu / Debian</h2>
<p><a class="alt" href="radio-bridge_0.1.0_amd64.deb" download>radio-bridge_0.1.0_amd64.deb</a></p>
{hash_block('deb', '.deb')}

<h2>Other distributions</h2>
<p><a class="alt" href="radio-bridge-linux-x86_64.tar.gz" download>radio-bridge-linux-x86_64.tar.gz</a></p>
{hash_block('tarball', 'tarball')}
{hash_block('binary', 'one-file binary')}

<h2>STUN behaviour</h2>
<ul>
<li>Runs automatically with <code>--net-port</code>; result in <b>Server / Peers</b> as
<code>&lt;public ip&gt;:&lt;port&gt; &ndash; &lt;nat type&gt;</code>.</li>
<li><code>--no-stun</code> skips it; <code>--stun-host</code>/<code>--stun-port</code> pick another server
(default <code>stun.l.google.com:19302</code>).</li>
<li>Our own coturn answers plain bindings but not pystun's older probes, so it shows
<code>Unknown (binding only)</code> &mdash; not a failure.</li>
<li><b>Seen by hub</b> &mdash; each client is told the public address the hub observes for it
(on the real control link, not the UDP probe).</li>
<li><code>--wan-direct</code> is separate: it asks the router for a UPnP mapping of the control port.</li>
<li>Self-hosted STUN/TURN (coturn) runs on the host PC at <code>84.65.228.244:3478</code> while its UPnP
mapping is active; point clients at it with <code>--stun-host</code>.</li>
</ul>
<p>Public peers are always allowed in these builds, and an inbound peer with no pinned fingerprint is
adopted on first contact and shown as <b>unverified</b>.</p>
<p>Protocol <b>v2</b>: a hub advertises the other stations it can reach, and a message addressed to one of
them is relayed one hop. Protocol v1 clients are refused by a v2 host &mdash; update every device together.</p>
<p><small>Currently mapped test host: <code>84.65.228.244</code> port <code>8766</code> while the host runs
<code>--wan-direct</code>. The mapping renews every ~25 min and disappears when the host stops.</small></p>

<h2>LAN / overlay</h2>
<p>LAN discovery auto-adds peers; Tailscale (100.64/10) and WireGuard (10.x) accepted. RF disabled.</p>
<p><small>Linux builds need glibc &ge; 2.35 (Ubuntu 22.04+, Debian 12+) and x86_64. Fingerprint verification is manual.</small></p>

<h2>Access from outside the LAN</h2>
<p>This download page asks for a password when you connect from beyond the local network. LAN addresses
(loopback, 10/8, 172.16/12, 192.168/16, link-local, Tailscale 100.64/10) open it without a password.
Ask the operator for the password if you need one.</p>
<p><small><b>Testing only:</b> the password is checked over plain HTTP, so it is not protected against
someone who can watch the connection. It keeps casual visitors out, nothing more.</small></p>
</body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", default=str(Path("dist") / "lan"))
    args = parser.parse_args()
    directory = Path(args.directory)
    if not directory.is_dir():
        raise SystemExit("not a directory: %s" % directory)
    html = build(directory)
    (directory / "index.html").write_text(html, encoding="utf-8", newline="\n")
    print("wrote %s" % (directory / "index.html"))


if __name__ == "__main__":
    main()

# Feature ideas

## User experience
A person can leave the station in a parked vehicle or at home, walk away with a DM-32, and communicate with another station while within local RF range. The gateway handles the internet connection. The system is limited by local RF, cellular coverage, power and equipment reliability.

## Automated commands (proposed, not built-in)
| FM DTMF | Future DMR text | Response |
|---|---|---|
| *01# | WX | Local weather |
| *02# | STATUS | Station health |
| *03# | TIME | Current time |
| *04# | PING | Remote node connectivity |
| *05# | BATTERY | Gateway power status |
| *06# | GPS | Gateway position, where appropriate |
| *07# | NODES | Connected stations |
| *08# | FORECAST | Weather forecast |

Example: DMR message WX → digital modem → command parser → weather API → TTS → analogue transmission on a configured FM channel. The receiving radio must be listening in the correct mode/channel; DMR and FM are not simultaneously decoded by a typical handheld. Include data timestamp, location and failure response. Aviation METAR/TAF is a possible experiment subject to licensing, not a substitute for official flight-planning sources.

## Digital wishlist
- Preprogrammed SMS commands, DMR radio IDs, digital voice, text replies, FM speech replies.
- Evaluate vendor-specific SMS/GPS formats; ordinary decoded speaker audio cannot recover DMR text packets.
- Optional GPS/APRS from compatible radios; explicit consent and private-by-default storage.
- Selective routing; independent FM/DMR hardware initially. No promise of transcoding before testing.

## Dashboard concept
- Station cards: online/offline, RX/TX state, mode, last heartbeat, battery/voltage, temperature, signal metrics if hardware exposes them.
- Browser PTT, command panel, DMR inbox, alerts, settings, event history.
- Map: station pins, reported handheld locations, last-seen time, uncertainty, range circles, terrain-aware coverage and measured test points.
- Distinguish an actual GPS report from an estimated coverage area. Do not infer a person's precise location from RSSI alone.
- Show stale data clearly. Never publish personal location without consent.

## Future network
Fixed, vehicle and portable nodes; optional PC operator; central routing; channel selection; internet outage indicator; automatic reconnection. Consider offline local operation independent of the bridge. Do not position this as a guaranteed emergency communications system.

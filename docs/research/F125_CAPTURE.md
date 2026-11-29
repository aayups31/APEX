# Controlled simulation capture readiness

The F1 25 receiver preserves raw UDP datagrams and decodes selected
player-car observations. It is tested with deliberately labelled protocol
fixtures. No genuine game recording, controlled stint or training result
has been collected: the project owner does not currently have F1 25.
Parser repositories do not supply the game or create an experimental corpus.
An additional [local UDP protocol-fixture smoke test](../verification/motorsport-f125-loopback-smoke.json)
exercises the real CLI receiver: six datagrams are retained, three valid
player telemetry packets decode, and three deliberately invalid packets
survive lossless replay. Its source is explicitly a test fixture.

## Capture

After installing the APEX package, enable UDP telemetry in an actual F1 25
session, select the 2025 packet format, and send to this PC on port 20777.
For a game running on this PC, the receiver defaults to loopback:

```powershell
python research/scripts/capture_game_udp.py --output .cache/game/session-001 --seconds 1800 --maximum-mb 512
```

For a console, configure the game's destination as this PC's LAN address
and use `--bind <PC-LAN-address>`. The receiver stops at the duration or byte
budget and refuses to overwrite a capture directory. No listener is started
automatically. Raw datagrams, arrival timestamps, decoded JSONL and a sealed
file-hash manifest remain outside Git in the selected cache directory.

Decoded packet groups are motion, session conditions, lap timing, car
telemetry, car status, damage/wear and tyre-set identity. Unknown packet
groups are preserved raw. Unsupported versions are retained raw and counted
as decode errors; they are not interpreted using a different year's layout.
Pressure retains native PSI and an unspecified pressure reference. Game
inner and surface temperature are separate fields. No absolute/gauge
pressure or physical tyre-state calibration is inferred.

Flashbacks create new sequence segments when the overall frame advances
but the session clock rewinds. Segment identity must remain in future lap
and stint adapters. Out-of-order packets, missing packet groups, pauses,
invalid laps, pit transitions and incomplete recordings must be qualified
before a recording is counted as a continuous training window.

## Evidence and remaining work

Tests independently construct documented byte offsets and verify player
selection, wheel order, units, sizes, version rejection, lossless replay,
flashback segmentation, corruption detection and capture budgets. Those
tests establish protocol handling, not compatibility with an observed live
game session. Captures are labelled `simulated_racing`; a UDP sender alone
does not establish that bytes came from the game. Capture manifests always
leave twelve-lap coverage unverified until a separate sequence audit exists.

Real recordings still need an intervention log (setup, fuel, tyre identity,
driver/controller, assists, weather, session settings and intended changes),
continuous lap/stint assembly, missingness and arrival-time checks, rights
records, and splits by independent collection session. Game tyre wear and
ERS values must never be represented as measured real-F1 states. They may
support a declared simulation-domain transfer study only after qualification.

## Primary references and reviewed tools

- [EA F1 25 telemetry specification, v3](https://forums.ea.com/t5/s/tghpe58374/attachments/tghpe58374/f1-games-game-info-hub-en/61/4/Data%20Output%20from%20F1%2025%20v3.pdf): the packed wire interface implemented here.
- [MacManley/f1-25-udp, reviewed revision](https://github.com/MacManley/f1-25-udp/tree/605770754b63908ed01d7253a54f283660fa9f65): alternative C++ receiver/parser, not a source of controlled stints.
- [gustavogasperetti/f1-25-telemetry, reviewed revision](https://github.com/gustavogasperetti/f1-25-telemetry/tree/c55fb427ed1c1a79f7e622444f0113d2bf23c684): recorder reference.
- [rdgonzaga/f1-game-telemetry, reviewed revision](https://github.com/rdgonzaga/f1-game-telemetry/tree/77204e2f1ab62b8e52df04e88ed110cd1776e1fc): Python parser reference.

The APEX decoder is implemented from EA's interface specification; third-party
parser code is not vendored. A parser's software licence does not grant rights
to unrelated game recordings or participant datasets.

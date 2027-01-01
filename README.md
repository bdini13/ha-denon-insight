# Denon Insight · Home Assistant

[![CI](https://github.com/bdini13/ha-denon-insight/actions/workflows/check.yml/badge.svg)](https://github.com/bdini13/ha-denon-insight/actions/workflows/check.yml)
![Stage](https://img.shields.io/badge/stage-preview-ffb454) ![Home Assistant](https://img.shields.io/badge/Home_Assistant-local_polling-18bcf2) ![S770H](https://img.shields.io/badge/AVR-S770H-067d68) ![X3700H](https://img.shields.io/badge/AVR-X3700H-067d68) ![Scope](https://img.shields.io/badge/controls-opt_in-7155c2)

See what a Denon receiver reports **without taking its Telnet connection**. Keep Home Assistant’s Denon AVR integration for controls and HEOS for music. Insight adds a separate diagnostic device. Independent community software; not affiliated with Denon, Dirac or Home Assistant.

[Feature comparison](docs/coverage.md) · [Report an issue](https://github.com/bdini13/ha-denon-insight/issues) · [Source](custom_components/denon_insight/client.py)

## What works

| Profile | Setup | Audio delay | Hardware check |
|---|---|---|---|
| AVR-S770H | HTTP 11080 | option 8 | Active HDMI and PCM readback |
| AVR-X3700H | HTTPS 10443 | audio 6 | Standby and active Atmos discovery |

Both profiles loaded and unloaded together in isolated Home Assistant Core 2026.12.4. Other models are rejected. **70 sensor slots per device: 65 web diagnostics, three audio discovery sensors and two native-player observations.** The S770H returned live HDMI fields matching the receiver XML. X3700H active HDMI and physical mode changes remain unverified. Polling never writes settings. Beta 6 adds optional controls, disabled by default.

| Group | Entities |
|---|---|
| Receiver | Main power, Zone 2 power, firmware, speaker preset, ECO, dimmer |
| Audio | Sound mode, input signal, crossover map, delay, TV delay, auto lip sync |
| Audio discovery | Input channels, active speakers, available sound modes for the current group |
| Audyssey | MultEQ, Dynamic EQ, Dynamic Volume, reference offset, LFC, containment |
| Volume | Limit, power-on level, mute level |
| Speakers | Selectable, grayed-out and unavailable setup sections; raw indexed distances and unit code |
| EQ | Speaker graphic EQ and headphone EQ settings |
| Port labels | HDMI, digital and analog port assignments from the receiver’s own selection lists |
| On-screen display | Volume, info, now playing, wide cinematic display and screen saver (raw codes) |
| Inputs | HDMI, digital and analog assignments, input mode, source visibility codes and raw source level |
| Audio settings | Restorer, subwoofer trims 1 and 2 (raw codes, not dB) |
| Power settings | ECO startup, ECO overlay, main and Zone 2 auto standby |
| HDMI settings | Audio output, pass-through, HDMI control, ARC, TV audio switching |
| HDMI | Resolution, HDR, color space, pixel depth, ALLM, QFT, QMS, FRL rate |

The speaker menu reports what the receiver offers **in its current state**. `Speaker available` lists selectable sections (3), `Speaker disabled` lists grayed-out sections (2), and `Speaker unavailable` lists sections marked unavailable (1). An empty category is unknown. Heading and undefined codes are ignored. A menu item alone cannot establish support or a way to enable it. Distance values are calibration codes, not measured room dimensions. EQ settings are decoded to On/Off; they do not indicate active processing.

Power is decoded to On or Standby. Other values are receiver text or **raw codes**, not normalized units or booleans. Crossover keys are speaker indices. A stored setting need not be active. Unknown means missing, hidden, unreadable or no signal. Standby suppresses live audio and HDMI signals, not stored HDMI settings. ARC is a configuration code, not proof of an active return channel. Without resolution, HDMI flags are also suppressed so a zero is not mistaken for negotiated status.

### Video menu availability (Beta 5)

Beta 5 increases polling from 20 to 21 reads per receiver every 90 seconds. The additional read groups video settings into selectable (`video_available`), grayed out (`video_disabled`) and unavailable (`video_unavailable`). Empty groups are unknown. These lists reflect the menu at polling time, not permanent hardware capabilities.

The S770H reported `FourKEightKSignalFormatPerInput` and `HDMIScaler` selectable. The X3700H instead reported `FourKEightKSignalFormat`, `PictureAdjust` and `OutputSettings` selectable. Both exposed `HDCPSetup`; this does not report the negotiated HDCP version or authentication status. No settings are changed.

### Input routing snapshots

Three decoded port maps translate each source index using the receiver’s own connector list. For example, a raw HDMI entry `2:3` can become `2:1` when code 3 means HDMI 1. `-` means unassigned. An `(8K)` suffix identifies a port label, not the live signal. Unrecognized labels are omitted, so compare the raw map if an entry is missing. No custom input names are retained. The port maps reuse the assignment response; OSD and screen saver add two reads.

Five raw maps report `source index:code` pairs sorted by numeric index. For example, `2:3` means source index 2 reported code 3, **not** necessarily HDMI port 3. Compare snapshots on the same receiver to detect routing changes. Visibility codes are not booleans. Custom source names are excluded. Source level is the single raw value returned by the receiver, not a per-input history or a dB measurement. Beta 4 adds these maps, connector labels, on-screen display diagnostics and HDMI comparisons. Upgrading from Beta 3 increases polling from 15 to 20 serial reads per receiver every 90 seconds.

### HDMI input versus output

Resolution, HDR, color space, pixel depth and FRL rate expose `signal_input`, `signal_output` and `signal_differs` when the AVR reports a complete `input -> output` pair. The original state is unchanged. A difference is a text comparison, not proof of a fault or a conversion. Missing pairs have no comparison attributes. No additional polling is needed.

```jinja
{{ state_attr('sensor.example_resolution', 'signal_differs') is true }}
```

Replace the example entity ID with your resolution sensor. The expression is false for both an unchanged signal and missing data; use `is none` to check for a missing comparison separately.

### Readable settings without breaking automations

Look for the `setting_label` attribute in Developer Tools → States. For example, `1` means **Heavy** for Dynamic Volume but **Off** for Restorer. The primary sensor state remains the original code. Unknown codes and empty values have no label. These are stored settings, not proof that processing is active in the current sound mode.

[Code mappings](custom_components/denon_insight/labels.py) cover speaker preset, MultEQ, Dynamic EQ, Dynamic Volume, LFC, reference offset, Restorer, mute level, ECO mode/startup/overlay, both standby timers and dimmer. Based on the [Advanced Audio select definitions](https://github.com/tadasburovas/Denon-Advanced-Audio/blob/4c8609d231cf937b89f768c532f28f91884045d2/custom_components/denon_advanced_audio/select.py) and switch conventions. Not every value has been exercised on hardware.

```jinja
{{ state_attr('sensor.example_dynamic_volume', 'setting_label') or 'Unknown' }}
```

## Installation options

[![GitHub prereleases](https://img.shields.io/github/v/release/bdini13/ha-denon-insight?include_prereleases&label=preview)](https://github.com/bdini13/ha-denon-insight/releases)

**Recommended for the beta:** use the manual instructions below. Choose one installation method; do not overwrite a managed installation. Back up Home Assistant first.

### HACS custom repository (experimental)

Starting with `v0.2.0b3`, Denon Insight includes source-install metadata for Home Assistant Core 2026.12.4 or newer. It has not been installed through a live HACS instance and is not in the default catalog. The original `v0.2.0b2` tag predates this metadata.

1. Open HACS → ⋮ → **Custom repositories**. Add `https://github.com/bdini13/ha-denon-insight` as **Integration**.
2. Search for **Denon Insight** and select **Download**. Choose `v0.2.0b7` or newer if offered. If the preview is not visible, use manual installation instead.
3. Restart when convenient, then follow the connection instructions below starting at step 3. HACS downloads the component directory, not the manually packaged ZIP or either optional script blueprint.

[HACS custom repository documentation](https://www.hacs.xyz/docs/faq/custom_repositories/)

## Install manually

Use the `denon-insight-<version>.zip` asset from [GitHub Releases](https://github.com/bdini13/ha-denon-insight/releases), not the automatically generated source archive. Extract it outside Home Assistant first. The optional `direct.yaml` and `dynamic_eq.yaml` downloads are separate; neither is needed for sensors. When upgrading manually, back up the previous component and use one complete version, not a mixture of files. Verify that both receivers reconnect after restarting.

1. Back up Home Assistant. Use a trusted LAN and a stable private IPv4 address. Enable network control in standby only if you want standby readings. Both profiles need HTTP 8080 for model identification and audio discovery while powered on, plus the port above. No inbound internet access is needed. Never forward these ports.
2. Copy only [denon_insight](custom_components/denon_insight) into the `custom_components` folder inside your HA configuration directory. Restart Home Assistant when convenient. No HACS listing or automatic updates are implied.
3. In **Settings → Devices & services → Add integration → Denon Insight**, enter the receiver address, without a port. For the S770H leave the fingerprint blank. For a self-signed X3700H, inspect the certificate in a trusted browser connection to `https://<receiver>:10443`, independently confirm its SHA-256 fingerprint and paste the 64 hexadecimal digits (colons allowed). Blank uses normal certificate validation. A changed certificate requires reverification. Identification and S770H telemetry use unauthenticated HTTP; TLS pinning applies only to X3700H telemetry.
4. Repeat per receiver. The address is the entry identity. For an address or pin change, verify the new details and recreate the entry. To stop polling, disable the entry. To uninstall, remove the entry before removing the component and restarting.

## Beta 11: audio discovery

These three read-only sensors use the shared 90-second snapshot, not real-time meters. Both profiles use a single additional HTTP POST on LAN port 8080 (`AppCommand0300.xml`, fixed queries only, no credentials or TLS pin sent). This endpoint is unencrypted even on the X3700H; its existing HTTPS web reads retain their verification. Use a trusted LAN. Standby skips this batch. Unsupported or missing data is unknown. No new controls or timers.

- **Input channels**: signal flags, e.g. FL, FR, C, LFE, SL, SR. This does not describe Atmos object positions.
- **Active speakers**: receiver output flags, e.g. TML and TMR for Top Middle. An indicated SW output does not prove a subwoofer is physically connected. Both sensors include a `channels` list.
- **Available sound modes**: selected label as state, current group’s choices in `available_modes`. Refresh after a source change before interpreting the list. These labels are not setter commands. The existing optional listening selector is unchanged.

See [upstream observations](docs/upstream-sound-modes.md) and [offline tests](test_discovery.py). Discovery verified during Atmos playback on both models. See [control acceptance](docs/control-acceptance.md) for separate write limits.

## Signal versus processing

Compare **Input signal** (the receiver’s input, such as PCM) with **Sound mode** (its processing mode, such as Multi Ch In). Both remain web snapshots. Two new sensors observe Home Assistant’s existing Denon AVR main-zone player, without extra receiver requests:

- **Reported sound mode** follows `sound_mode_raw` immediately, including brief changes.
- **Stable sound mode** holds the last confirmed mode until the report stays unchanged for three seconds on the same source. A source change, missing data or standby clears it. For example, a one-second Atmos report interrupts the raw history but leaves a confirmed Multi Ch In on the dashboard.

Neither field proves the source file’s codec or object metadata. Use the stable value for display only. Neither sensor participates in control decisions. Without a matching native player both read unknown; binding is checked locally every 30 seconds.

## Native audio selectors

**Beta 12 candidate, not a published build:** a timeout on an Audyssey read permits one additional passive read per phase, within the existing deadline. This never retries a setting command. A raw decoder change can invalidate the request even if its group did not change. See [hardware limits](docs/control-acceptance.md).

Beta 9 publishes confirmed Audyssey values to the selector and matching sensor without waiting for the full diagnostics scan. A missing command acknowledgement triggers readback, not another write. The command dispatch budget is 5 seconds inside a 20-second confirmation window. Allow additional time for Home Assistant service calls; an HTTP timeout alone does not establish whether the setting changed.

With any Audyssey selector enabled, an active, bound receiver outside Direct modes gets one shared read of the Audyssey page every 5 seconds for remote changes. This is in addition to normal diagnostics. Polls skip busy controls and standby; invalid readings can temporarily leave controls unavailable. Disabled selectors add no polling when all three are disabled. Fast synchronization covers Dynamic EQ, Dynamic Volume and MultEQ, not the listening mode or dialogue controls.

After a Dynamic EQ command, Insight can now confirm the setting across a switch between Multi Ch In and Dolby Atmos on the same input. It waits for Home Assistant and the native receiver connection to agree on the mode and checks the receiver’s web setting. This does not retry the command. Changing inputs, entering Direct or losing the binding still stops confirmation. If a command is unconfirmed, check the receiver before retrying: it may already have applied the change.

Beta 7 fixes a Beta 6 issue that left selectors unavailable when the native integration reported `Denon AVR-S770H` or `Denon AVR-X3700H`. Only the exact model, with or without the `Denon ` prefix, matches. Previously enabled selectors may become available after upgrading. Check any automations that target them first.

**Disabled by default. Selecting an option changes the main zone and may change perceived loudness.** Install the built-in Denon AVR integration at the same IPv4 address first. In Settings → Devices & services → Denon Insight → device → Entities, show disabled entities and enable only the selectors you need. No blueprint is required. Disabling a selector does not undo a previous change.

| Selector | Options | Requirements |
|---|---|---|
| Listening mode | DIRECT, PURE DIRECT, STEREO | Native player must advertise all three. Other modes appear as unknown here; see the sound mode sensor. |
| MultEQ | Reference, L/R Bypass, Flat, Off | Available Audyssey setting |
| Dynamic Volume | Heavy, Medium, Light, Off | Available Audyssey setting |
| Dynamic EQ | On, Off | Fresh, adjustable web setting required; cached native state is not used |
| Dialogue enhancer | Off, Low, Medium, High | Healthy native Telnet connection and recognized enhancement level; not dialogue level trim or DTS dialog control |

Before trying one, record the original input, mode and processing settings. Leave the input unchanged. Direct modes bypass processing; All Zone Stereo blocks these controls. Stereo is not a restore button. Restore the original settings manually. If confirmation fails, check the receiver before retrying. There is no automatic retry or rollback. The receiver can apply a command even if confirmation fails.

Selectors reuse the built-in integration’s existing denonavr runtime (API checked against 1.3.3), not a second Telnet connection. User calls require control permission on the bound main-zone player. System automations run with system privileges. This depends on Core internals and may break on updates. Audyssey controls check the web setting before and after changes; mode and dialogue rely on native state. The UI can lag until the next coordinator refresh. A reported dialogue level is not proof of support on every input. Validation used simulated receivers in isolated HA, not live switching. Leave controls disabled if the model, host or capabilities cannot be confirmed.

## Optional Dynamic EQ control

[Dynamic EQ script blueprint](blueprints/dynamic_eq.yaml) · Uses the built-in Denon AVR integration, not an Insight sensor. The script works independently of the optional selectors. This separate script **changes audio processing** on the current input when run. It requires Audyssey calibration and an available Dynamic EQ setting. Tested in the HA script engine with synthetic state only; physical switching is not verified.

1. Copy the YAML to `blueprints/script/denon_insight/dynamic_eq.yaml` under the HA configuration directory. Reload scripts when convenient. Create a script from the blueprint for the desired on/off value and select your **main-zone** receiver.
2. Record the current input, listening mode and Dynamic EQ setting. Run manually when a sound change is acceptable. Avoid changing sources during the operation.
3. The script skips Direct/Pure Direct and inactive receivers. It requests an Audyssey refresh, checks the input and mode again, and sends at most one change if the reported value is a boolean and differs. A skipped run is not proof of a change.
4. Following a write, it requests another refresh and waits up to 20 seconds for HA to report the requested value on the original input and mode. This checks HA state, not an independent hardware measurement. There is no retry or automatic rollback. Check the AVR after a timeout; restore the previous setting on the same input if needed.

## Optional listening-mode script

[Home Assistant script blueprint](blueprints/direct.yaml) · **Separate from the integration.** Uses the built-in Denon AVR media player; Insight sensors are not required. Tested in the Home Assistant script engine with synthetic state and a recording service, not by switching hardware.

1. Copy `blueprints/direct.yaml` to `blueprints/script/denon_insight/direct.yaml` under the HA configuration directory. Reload scripts when safe, then create a script from the blueprint.
2. Select the main-zone Denon AVR entity for your S770H or X3700H (not a HEOS player). Create one script per desired mode: Direct, Pure Direct or Stereo.
3. Note the current mode. Run manually only when it is safe to change the sound. If the device is off, unavailable, already in that mode or does not list it, the script skips the command. Otherwise it requests the mode once and waits up to 20 seconds for HA confirmation. A timeout is not a rollback. Check the AVR before retrying.

No power, volume or source commands are sent. Stereo is a separate selection, **not** a restore function. Use the native player to restore the original mode. Script instances are independent; do not run competing selections together.

## Direct is not Dirac

Both manuals describe **Direct** and **Pure Direct**. To select a mode, use the existing Denon AVR media player, not an Insight sensor. Check its `sound_mode_list` and current source first. The following optional HA action changes playback processing; it is never run by Insight:

```yaml
action: media_player.select_sound_mode
target:
  entity_id: media_player.example_receiver
data:
  sound_mode: DIRECT
```

Use `PURE DIRECT` for the other mode. Record the previous mode and restore it after testing. Processing options such as Dynamic EQ may become unavailable. [S770H manual](https://manuals.denon.com/AVRS770h/NA/EN/DRDZSYyrtgycpw.php) · [X3700H manual](https://manuals.denon.com/AVRX3700H/NA/EN/DRDZSYyrtgycpw.php). Neither is listed for [Dirac Live](https://www.dirac.com/brands/denon). Shared menu labels are not licenses or hardware support.

## Design and troubleshooting

`config_flow` identifies the model → `Receiver` selects the profile → 21 serial web reads plus one optional audio batch when on → one coordinator per entry → sensor entities. Poll interval: 90 seconds. No account, cloud service, new Telnet session or firmware operation. The two mode sensors subscribe to local HA state changes. A timeout on either critical web read (power or information) gets one read-only retry after 0.5 seconds, up to two extra requests per scan. No setting is resent. Optional request failures clear only the affected group; power or information errors fail the refresh. Redirects are refused. Wrong model? Check the address and port 8080. No signal? Compare with the on-screen Information page during playback. Missing delay? Check the profile before assuming both devices use the same API.

## Roadmap

- **Completed:** [Beta 9](https://github.com/bdini13/ha-denon-insight/releases/tag/v0.2.0b9) — faster Audyssey readback.
- **Completed:** [Beta 11](https://github.com/bdini13/ha-denon-insight/releases/tag/v0.2.0b11) — channel and mode discovery.
- **Now:** Beta 12 development — [control reliability and acceptance tests](test_control_acceptance.py).
- **Next:** Confirm selector restoration under supervision. Prioritize passive additions from the [Beta 13 feature audit](docs/feature-audit.md).
- **Later:** Further controls depend on hardware validation.

## Development

Use Python 3.14 in a virtual environment. `python -m pip install -r requirements-dev.txt`, then `python -m unittest`, `ruff check .` and `ruff format --check .`. CI uses offline test cases after dependency installation. Extend `PROFILES` for transport differences, `routes` for vetted reads and `FIELDS` for entity paths. Test hidden, blank, zero, standby and unavailable states. Keep behavior scoped to these two models. Never post live XML, addresses, certificate pins, serials, account data or room names. Submit sanitized minimal examples with model and signal type. No proprietary web assets are bundled.
# Beta 13 feature audit — AVR-S770H and AVR-X3700H

This is an inventory, **not a Beta 13 implementation**. Baseline: [Beta 11](https://github.com/bdini13/ha-denon-insight/tree/52e22d610e782559d7a733bbc66e9c6a4aaf06a5) plus the Beta 12 branch’s guarded reads and offline tests. Compare [control evidence](control-acceptance.md) before enabling anything. The most useful next addition is sample rate: both profiles have returned it on the existing Information page. Do not start with a new control transport.

## Evidence and scope

- [App](https://play.google.com/store/apps/details?id=com.dmholdings.DenonAVRRemote&hl=en): published Denon AVR Remote Android feature list and model compatibility, not an installed-app walkthrough or packet capture.
- [S](https://manuals.denon.com/AVRS770H/NA/en/GFNFSYghukzrll.php) and [X](https://manuals.denon.com/AVRX3700H/NA/EN/GFNFSYghukzrll.php): North American setup menu maps. A menu is not proof of remote availability. S and X indicate which maps were used, not that an omitted model lacks a feature.
- [Web](https://manuals.denon.com/AVRX3700H/NA/EN/RQIFSYzprtydut.php): built-in interface, [observed profile differences](../README.md#video-menu-availability-beta-5), [fixed routes](../custom_components/denon_insight/client.py) and [read-only discovery](upstream-sound-modes.md). No route enumeration, settings writes or firmware actions.
- [Core](https://github.com/home-assistant/core/tree/c2769effeeb8d0d233e6d4f685846ccf1d61228b/homeassistant/components/denonavr): [native integration](https://www.home-assistant.io/integrations/denonavr/), media player, manifest and services. The inspected manifest pins denonavr 1.3.3. Dedicated actions: get_command, set_dynamic_eq and update_audyssey. Generic HTTP command access is not typed feature support.
- [SDK](https://github.com/ol-iver/denonavr/tree/a8209c44f036661b2ec3e908510464f7904263a2/denonavr): inspected denonavr, audyssey and soundmode modules at the linked revision. SDK head and the Core dependency pin are separate evidence. An SDK method alone is not a verified receiver capability.
- [Advanced](https://github.com/tadasburovas/Denon-Advanced-Audio/tree/4c8609d231cf937b89f768c532f28f91884045d2): Denon Advanced Audio entity and transport tables. [CLI](https://github.com/tiffany98101/denon-avr-controller/tree/8392719d28aaa7179cf3e637da2725ba2d2a5cb9): standalone controller. [Bridge](https://github.com/alsak0de/marantz-denon-mqtt/tree/3318c05e1ab32f35193bd4f89c18942419ddefe5): Telnet and HEOS MQTT split. These are documented comparisons, not installations. Community model claims are not our hardware passes.

## Workflow decisions

Each row is a workflow or closely related settings family, not an entity count. **covered** = specified read exists; **partial** = missing write, decoding or validation; **gap** = missing dedicated capability to investigate; **delegate** = another layer owns the workflow; **exclude** = intentionally not targeted. No parity percentage. Cross-reference codes identify comparison surfaces, not universal support for each action.

66 rows: 6 delegate, 10 exclude, 6 covered, 17 gap, 27 partial.

| ID | Workflow | Evidence | Decision | Limit or next check |
|---|---|---|---|---|
| D01 | Power, volume, mute, input | App Core SDK | delegate | Use native main-zone player; no second volume control. |
| D02 | Zone 2 source, volume, mute, power | S X CLI Core | delegate | Power snapshot only here. Check optional zone enablement; no assumption of zones 3/4. |
| D03 | Source names, artwork, radio and transport | Core SDK CLI | delegate | Do not duplicate metadata in polling. |
| D04 | Music queues, groups, browse, favorites, streaming | App CLI Bridge | delegate | HEOS integration, not a second AVR connection. |
| D05 | App language and manual access | App S X | exclude | Client UX, not receiver telemetry. |
| D06 | Raw and stable decoder labels | Core SDK | covered | Both models; display filter is not a write guard. |
| D07 | Active group options and selected label | Advanced Web | covered | Both on Atmos; S also PCM. Group-specific, not all choices. |
| D08 | Movie, Music, Game, Pure group selection | Advanced App | gap | B: need current group plus supervised restoration. Never cycle to discover. |
| D09 | Individual source-dependent mode selection | Advanced SDK | partial | B: only Direct, Pure Direct, Stereo opt-in; cannot promise restoration to Atmos. No verified live selector cycle. |
| D10 | Input channel flags | Web SDK | covered | Both on Atmos. Not source-file metadata. |
| D11 | Active output flags | Web Advanced | covered | Both on Atmos. Prefer actual indications to estimated counts; not levels. |
| D12 | Input signal and decoded mode | Web Advanced | covered | Separate receiver values; do not infer lossless transport. |
| D13 | Audio sample rate | Advanced Web | gap | A: parse Information audio sample rate on both, no new request. Reject absent or malformed rates. |
| D14 | Signal category | Advanced | gap | A: normalize only known receiver values; preserve original, unknown not PCM. |
| D15 | Audio offset | Web | gap | A: retain units and raw sign; distinguish from Audyssey reference offset. |
| D16 | Audio output destination and input mode | Web | gap | A: verify GetAudioInfo fields per model before expanding fixed batch. |
| D17 | MultEQ | Advanced SDK | partial | B: Reference/Flat cycle on X only. Do not assume identical calibration tiers. |
| D18 | Dynamic EQ | Advanced Core SDK | partial | B: X cycle observed, S read only. Native action also exists. |
| D19 | Dynamic Volume | Advanced SDK | partial | B: X Light applied, Off failed via selector; alternate recovery does not pass. S read only. |
| D20 | Dialogue Enhancer | SDK | partial | B: selector requires live Telnet level; neither profile physically verified. Not center trim. |
| D21 | Reference offset | Advanced SDK | partial | B: read only; check Dynamic EQ dependency before enabling writes. |
| D22 | Low frequency containment | Advanced SDK | partial | B: read only if returned; gate on model and calibration. |
| D23 | Containment amount | Advanced SDK | partial | B: read only; verify LFC enabled, range and units. |
| D24 | Speaker preset | Advanced SDK Web | partial | B: read only; switching can invalidate multiple settings. |
| D25 | Subwoofer trims | S X Advanced | partial | B: raw read only. Confirm scale, count and enabled outputs. |
| D26 | Center level adjustment | X | gap | A: X manual entry, not established for S. Distinguish from dialogue processing. |
| D27 | Tone enable, bass, treble | App SDK Web | gap | A: verify live values and Direct/Audyssey dependencies before any setters. |
| D28 | Channel levels | App SDK Web | gap | A: index-to-channel and dB mapping needed; no test tones. |
| D29 | Restorer | S X Advanced | partial | B: read only; verify input restrictions. |
| D30 | Auto lip sync | Advanced SDK | partial | B: read only. Confirm HDMI dependence. |
| D31 | Audio delay and TV delay | Advanced SDK Web | partial | B: different profile routes, verify units/ranges; TV delay optional. |
| D32 | Speaker distances and crossovers | S X Web | partial | A: raw indices and unit code; need model-specific channel labels and units. |
| D33 | Speaker layout, amp assignment, bass routing | S X Web | gap | A: separate configured from active. S layout observed, verify X first. |
| D34 | EQ enable and headphone EQ | S X SDK | partial | A: enable states only; no graphic EQ bands. |
| D35 | Calibration, EQ-band edits and test routines | S X | exclude | Use receiver setup. No tone generation or calibration writes. |
| D36 | Cinema EQ, loudness, center spread, DRC | SDK S X | gap | A: verify availability per signal; not implied by SDK methods. |
| D37 | Virtualizer, dialogue control, Neural:X and effect speaker selection | SDK | gap | A: separate from Dialogue Enhancer; gate on decoded format. |
| D38 | IMAX modes, filters and output policies | SDK | exclude | No verified two-profile contract. Library presence is not model evidence. |
| D39 | Volume scale | Advanced | gap | A: validate absolute vs relative independently of actual volume. |
| D40 | Volume limit, startup and mute policies | Advanced S X | partial | B: raw settings only; no automated loudness changes. |
| D41 | Sleep timer | App CLI SDK | gap | A: prefer SDK status. B: expiry and cancellation need distinct tests. |
| D42 | Quick Select recall and labels | App S X CLI | gap | A: labels/options first. B: recall changes multiple settings; no overwrite. |
| D43 | Front display dimmer | Advanced SDK | partial | B: read only; verify absolute selection, no toggles. |
| D44 | ECO mode, startup and overlay | App Advanced Web | partial | B: read only; map choices separately from general OSD. |
| D45 | Main and Zone 2 auto standby | S X Advanced | partial | B: raw reads, independently verify units and disabled values. |
| D46 | Input assignment, modes, hide and levels | S X Web | partial | A: indexed readbacks, not edits; validate source names against Core. |
| D47 | Source and zone renaming | S X | delegate | Native names or receiver setup; no renaming endpoint. |
| D48 | HDMI resolution, HDR, depth, color, FRL | Web Advanced | partial | A: paired fields where present; verify X active, clear on standby. |
| D49 | ALLM, QFT, QMS | Web | partial | A: reported flags only, not proof of end-to-end operation. |
| D50 | Video scaling classification | Advanced | gap | A: derive only from two unambiguous dimensions. No video is not passthrough. |
| D51 | HDMI output, audio out, passthrough, CEC, ARC, TV switching | Web SDK S X | partial | A: existing subset; verify monitor routing and eARC separately. No HDMI changes. |
| D52 | Picture adjust, output processing, scaler, TV format | S X Web SDK | partial | A: availability only. S upscaler versus X picture/output menus. |
| D53 | 4K/8K format and HDCP configuration | S X Web | partial | A: menu visibility, not negotiated HDCP. S per-input versus X global menu observed. |
| D54 | OSD settings and screensaver | S X Web | partial | B: read only; preserve distinct volume, info and playback fields. |
| D55 | Bluetooth transmitter and output mode | S X SDK | gap | A: read only if supported, never connect headphones automatically. |
| D56 | Trigger output | X SDK | gap | A: X menu; output can energize equipment. No writes. |
| D57 | Menu navigation, remote keys and setup assistant | SDK S X | exclude | Stateful interaction, not deterministic setting control. |
| D58 | Network addresses, identifiers, connection and diagnostics | Advanced S X | exclude | No personal identifiers or active tests. Local coordinator health is distinct. |
| D59 | AirPlay, network control and wireless configuration | Advanced S X | exclude | Can break connectivity. Leave setup to receiver. |
| D60 | Spotify, Roon, TIDAL, Qobuz access switches | S | exclude | S menu entries, not playback transport. No access-policy changes. |
| D61 | Language, usage data, accounts, setup lock | S X | exclude | Privacy or administrative functions. |
| D62 | Firmware version | Web | covered | Version field only, not an update indicator. |
| D63 | Firmware check/install, restart, reset, save/load | S X SDK | exclude | No lifecycle or destructive commands. |
| D64 | Tactile transducer, XLR, Dirac | SDK Web | exclude | Shared surfaces do not prove model support. |
| D65 | Receiver availability and recovery | Core Web | partial | A: expose sanitized last failure stage and last success locally; no new receiver polling. |
| D66 | Terminal dashboards, MQTT and events | CLI Bridge | delegate | Keep existing HA native connection; no second Telnet owner. Dashboard deferred. |

## Implementation order and exit checks

- **A — passive first.** In `client.py`, `labels.py` and `sensor.py` begin with D13–D16. Test missing, malformed, unsupported, standby and source transitions before adding fields. Compare stable active snapshots with direct model-specific responses. Reuse existing reads; measure any added batch size. D27–D28, D32–D34 and D48–D53 require per-model mappings. No estimated outputs in place of actual flags.
- **B — optional controls.** In `select.py` and control tests require live applicability, bound main zone and caller permission. Reject hidden, gray, ambiguous and changed contexts. Require one dispatch, independent fresh readback, external sync and exact restoration per model. Leave a control disabled if an original setting cannot be restored. Never use output events to infer acoustic quality.
- **C — presentation later.** Use Core for transport and HEOS for music. Display availability, data age and evidence type independently. Do not turn the immediate or smoothed label into control authorization.

## Upstream opportunities, not submissions

1. **SDK first, D07–D09:** add a non-breaking current-group getter alongside categories. Preserve group, slot, selected flag and label; refresh on signal change. [#186](https://github.com/ol-iver/denonavr/issues/186) and [#298](https://github.com/ol-iver/denonavr/issues/298) are closed context, not open assignments. Test PCM versus Atmos with the same slot, multiple selections and HTTP 200 error payloads. Do not alter selection based on an unverified setter.
2. **SDK first, D10–D13:** coordinate with [open #363](https://github.com/ol-iver/denonavr/issues/363) on signal data and separate channel collections. Test absent, inactive and highlighted flags; do not infer a codec from speaker outputs. See [reproduction and constraints](upstream-sound-modes.md).
3. **Core after SDK:** expose optional diagnostics without changing `sound_mode`, `sound_mode_raw` or existing automations. Exercise unsupported receiver fallback and local event updates. Coordinate no-op behavior with [#416](https://github.com/ol-iver/denonavr/issues/416), not a duplicate PR.
4. **Keep local:** display stabilization, web snapshot policy and recovery diagnostics. The SDK can dispatch Dynamic Volume via Telnet or AppCommand; the prior failure does not identify which path ran. Do not file an upstream defect without a minimal reproduction.

## Existing read inventory

These are registered keys, not a promise of populated values. For field-level decoding see [coverage](coverage.md). No new polling or entities are introduced by this audit.

- **InputAssign**: `hdmi_ports`, `analog_ports`, `digital_ports`, `hdmi_assignment_codes`, `digital_assignment_codes`, `analog_assignment_codes`, `input_mode_codes`
- **HideSources**: `source_visibility_codes`
- **SourceLevels**: `source_level_raw`
- **listSetupMenu**: `speaker_available`, `speaker_disabled`, `speaker_unavailable`
- **VideoMenu**: `video_available`, `video_disabled`, `video_unavailable`
- **GraphicEQ**: `graphic_eq`, `headphone_eq`
- **Distances**: `distance_map_raw`, `distance_unit_code`
- **Information**: `firmware`, `sound_mode`, `input_signal`, `resolution`, `hdr`, `colorspace`, `pixeldepth`, `allm`, `qft`, `qms`, `frlrate`
- **listGlobals**: `main_power`, `zone_2_power`
- **AudioDelay**: `delay`, `auto_lip_sync`, `tv_delay`
- **SpeakerPreset**: `speaker_preset`
- **Audyssey**: `mult_eq`, `dynamic_eq`, `dynamic_volume`, `reference_offset`, `lfc`, `containment`
- **Crossovers**: `crossover_map`
- **Volume**: `volume_limit`, `power_on_level`, `mute_level`
- **FrontDisplay**: `dimmer`
- **ECO**: `eco`, `eco_startup`, `eco_overlay`, `auto_standby`, `zone_2_auto_standby`
- **Restorer**: `restorer`
- **SubwooferLevelAdjust**: `subwoofer_1_raw`, `subwoofer_2_raw`
- **OnScreenDisplay**: `osd_volume`, `osd_info`, `osd_now_playing`, `osd_wide`
- **ScreenSaver**: `screen_saver`
- **HDMISetup**: `hdmi_audio_out`, `hdmi_passthrough`, `hdmi_control`, `arc`, `tv_audio_switching`
- **Discovery**: `input_channels`, `active_speakers`, `available_sound_modes`
- **Core events**: `reported_sound_mode`, `stable_sound_mode`

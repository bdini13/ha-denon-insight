# Receiver capability map

This is a functional comparison, not a promise of command parity. A read does not establish that a write works. Project references describe their own scope; not all features apply to both devices.

- **Core** — [HA Denon AVR](https://www.home-assistant.io/integrations/denonavr/) and [denonavr](https://github.com/ol-iver/denonavr) for receiver control and events.
- **Advanced** — [Denon Advanced Audio 0.4.0](https://github.com/tadasburovas/Denon-Advanced-Audio/tree/4c8609d231cf937b89f768c532f28f91884045d2), including its HTTP getters and Telnet signal queries.
- **CLI** — [Denon AVR Controller](https://github.com/tiffany98101/denon-avr-controller), including its optional dashboard and HEOS tools.
- **HEOS** — [HA HEOS](https://www.home-assistant.io/integrations/heos/) and [protocol](https://rn.dmglobal.com/usmodel/HEOS_CLI_ProtocolSpecification-Version-1.24.pdf).
- **Web** — [X3700H interface notes](https://blog.abbey1.org.uk/index.php/technology/reverse-engineering-the-denon-amplifier-web-api) and receiver UI readbacks.

| Capability | Existing coverage | Insight preview / decision |
|---|---|---|
| Discovery, friendly names, source lists, renamed inputs, artwork | Core | Manual address, automatic model check; retain Core for source selection |
| Main and secondary power, volume, mute, input, sleep, Quick Select | Core, CLI; Advanced zone power and names | Power readback only; delegate actions |
| Listening modes including Direct, Pure Direct and surround categories | Core, Advanced, CLI | Actual reported mode; selection via Core |
| Speaker presets, subwoofer trims, Restorer | Advanced | Preset, raw trims and Restorer readback |
| MultEQ, L/R bypass, Dynamic EQ, reference offset, Dynamic Volume, LFC, containment | Advanced | Beta 9 shared 5-second readback for active receivers with enabled Audyssey controls; opt-in MultEQ, Dynamic EQ and Dynamic Volume selectors; raw settings with labels where known; optional [Dynamic EQ script](../blueprints/dynamic_eq.yaml) via Core; no separate bypass entity |
| Dialogue enhancer | Core library | Opt-in only with a reported level and healthy Telnet; hardware unverified |
| Lip sync, manual delay | Advanced | Different per-model reads plus TV delay when present |
| Volume scale, limit, startup and mute behavior | Advanced | All except scale; raw values |
| ECO mode, default, overlay, auto standby, front display | Advanced | Mode, startup, overlay, standby and dimmer readback |
| Network control, names, DHCP, addresses, connectivity checks, AirPlay | Advanced | Exclude identifying data and active tests |
| Audio codec, sample rate, input signal, resolution | Advanced, CLI | Signal and resolution from web snapshots; reported and three-second stable processing modes from native HA events (Beta 10); no codec inference or sample rate |
| Power, source and state events; terminal status, watch, JSON and keyboard controls | Core, CLI | Web polling plus local Home Assistant state events for reported and stable sound modes; no second Telnet client |
| Metadata, Spotify, play/pause, skip, repeat, shuffle, queues, groups, favorites, search, playlists, browse, URLs, streams and physical inputs | HEOS, CLI | Delegate music to HEOS |
| HDMI format, HDR, depth, link flags, color space | Web | S770H active XML checked; split input/output attributes for complete pairs. X3700H active validation pending |
| Speaker distances, crossover, EQ, surround parameters | Web | Indexed crossovers, raw distances, speaker menu availability and graphic EQ enable states; no band edits or test tones |
| Input assignment, source trims, hidden inputs, HDMI setup, OSD, HDCP | Web | Raw assignments and decoded connector maps, visibility codes, input mode, source level, HDMI setup, OSD and screen saver exposed; video menu visibility including HDCP Setup; HDCP status not measured |
| Firmware, version and update state | Web | Version only, no check or install |
| Channel levels, tone, Quick Select options | Web | S770H XML observed; no controls yet |
| Dirac, tactile transducer, XLR, installer test routines | Shared UI references | Unconfirmed or unsupported; no entities or tests |

See the [model and workflow gap inventory](feature-audit.md) for decisions and upstream candidates.

## Validation backlog

1. Compare active HDMI and source transitions with each on-screen display. Check stale data after standby.
2. Decode settings against model manuals and user-visible labels. Preserve raw zero, distinguish disabled from active and handle per-channel units.
3. Add read-only configuration diffs. Any future control needs model-specific availability, explicit opt-in, bounds and readback. Keep playback and grouping in their existing integrations where possible.
### Beta 11 — optional AppCommand discovery

One fixed read-only POST per active snapshot for input channels, receiver-indicated outputs and current-group mode labels. Both models verified during Atmos playback. See [control acceptance](control-acceptance.md). No sound-mode writes or level metering. See [SDK and Core contribution notes](upstream-sound-modes.md).

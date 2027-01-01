# Denon AVR: explicit upmixer selection and mode reporting

Local contribution notes, not filed. HA Core 2026.12.4, denonavr 1.3.3, main zone AVR-S770H firmware F100-1030-D071-9331. No claim about other models. No raw receiver dumps required.

## Reproduction and hardware evidence

1. During steady HDMI multichannel PCM (48 kHz), confirm the receiver's Information → Audio shows Multi Ch In. Inspect the native HA player’s sound_mode_list, sound_mode and sound_mode_raw. Do not substitute HEOS. Exact Multi In + Dolby Surround is absent.
2. In a supervised test, media_player.select_sound_mode with DOLBY DIGITAL returned without an error. Receiver Audio/SoundMode and HA raw remained Multi Ch In at approximately 2 and 6 seconds. This is a group request, not an explicit request for the upmixer. No wire capture of HA's transport.
3. In a separate supervised session bypassing HA for dispatch, one HTTP GET to port 8080 `/goform/formiPhoneAppDirect.xml?MSDOLBY%20DIGITAL` returned 200. This is a **mutating** route. No retries. Read the separate web Information endpoint `/ajax/general/get_config?type=12` on port 11080. Before: Multi Ch In / PCM; first sample (~1 s): Multi Ch In / Dolby Atmos; last (~6 s): Multi Ch In / PCM. HA raw MULTI CH IN throughout sampled points; stable MULTI CH IN at end. Volume and input unchanged within each trial. Not a synchronized comparison of identical programme material. No observed upmix; HTTP status proves neither application nor rejection. The transient was InputSignal, not SoundMode. No causal inference or speaker activity claim.
4. Offline: `uv run --no-project --with denonavr==1.3.3 python docs/denon-mode-repro.py` from project root. The HTTP transport is mocked. Three precise labels are rejected before dispatch; the group generates the same command as the direct trial. No network receiver needed.

## Candidate SDK contribution — distinguish mode families from selectable modes

[SDK mapping](https://github.com/ol-iver/denonavr/blob/a8209c44f036661b2ec3e908510464f7904263a2/denonavr/const.py) · [setter](https://github.com/ol-iver/denonavr/blob/a8209c44f036661b2ec3e908510464f7904263a2/denonavr/soundmode.py). sound_mode_list returns mapping keys, not a live input-specific option list. MULTI CH IN maps to DTS SURROUND; DOLBY ATMOS and M CH IN+DSUR both map to DOLBY DIGITAL. These families are not codecs. [#298](https://github.com/ol-iver/denonavr/issues/298) and [#300](https://github.com/ol-iver/denonavr/pull/300) concern recognition, not dispatch. Review [#416](https://github.com/ol-iver/denonavr/pull/416) for overlapping guards; [#363](https://github.com/ol-iver/denonavr/issues/363) already covers signal telemetry.

Propose tests and documentation separating group requests from observed decoder labels. Preserve existing keys. Add precise selection only with a proven source/model command, a capability check, and independent confirmation. Test PCM with and without upmix, native Atmos, unsupported and ambiguous options, no-op replies, unchanged source, All Zone Stereo protection and no automatic retry. Never add a response string as a setter based only on matching text.

## Candidate Home Assistant contribution — explain what the mode selector means

[Core player](https://github.com/home-assistant/core/blob/99652864927f48c0ac5c5bf11d078816e2f3618e/homeassistant/components/denonavr/media_player.py) forwards library options and selection. [Manifest](https://github.com/home-assistant/core/blob/99652864927f48c0ac5c5bf11d078816e2f3618e/homeassistant/components/denonavr/manifest.json). Documentation target: [denonavr](https://www.home-assistant.io/integrations/denonavr/). Suggested text:

> Some choices are sound mode families. For example, a receiver reporting `MULTI CH IN` can appear as `DTS SURROUND` even with PCM input. Check `sound_mode_raw` for the receiver-reported mode. Choosing `DOLBY DIGITAL` does not guarantee Dolby Surround upmixing. Available processing depends on the receiver, input and speaker layout.

Only propose a Core code change if an SDK release requires one. Test existing automations and raw attributes before and after any bump. Do not duplicate SDK parsing in Core or treat a successful service return as confirmed physical switching.

## Live option discovery — revised conclusion

[Published Denon 2016 AVR Remote 3.2.0 capture](https://github.com/ol-iver/denonavr/blob/a8209c44f036661b2ec3e908510464f7904263a2/doc/XML_data_dump.txt) (X1500H, not a capture of the current app) and [SDK #186](https://github.com/ol-iver/denonavr/issues/186) identify AppCommand0300.xml. The capture uses SetSoundMode with genre and SetSoundModeList with listno. Neither setter was attempted here. Never assume listno 2 means Dolby.

Reproduce with `python docs/denon-live-options.py <private-receiver-ip>` on an active S770H. Two read-only XML queries (id 3, text/xml, newline-delimited envelope) returned GetSoundMode movie=1, other groups=0; GetSoundModeList genrelist=1: 1 Stereo, 2 Multi Ch In (selected), 3 Multi Ch Stereo. Repeated during PCM playback; web Audio/SoundMode agreed. No Dolby upmixer offered. This does not prove which constraint applies or that other groups, inputs or layouts behave identically. The earlier no-op is not evidence of a Core dispatch bug.

Prioritize a backward-compatible SDK getter for the current group, labels, selected flags and slots. Test empty/error replies including HTTP 200, duplicate slots, missing selection, unsupported models and changed input/group. Invalidate stale options. Never hardcode slots or replace the existing group API. Verify the positive case on another signal and confirm current list and source before considering any setter.

## Positive Atmos comparison on the same S770H

During confirmed playback of an English E-AC-3 5.1 + Atmos track via Infuse, GetAudioInfo signal and sound both reported Dolby Atmos at 48 kHz. Web, native raw and stable reports agreed. Movie slots were Stereo / Dolby Atmos (selected) / Multi Ch Stereo. Slot 2 changed with the signal, not a setter. Under both PCM and Atmos, GetInputSignal flagged FL C FR SL SR LFE and GetActiveSpeaker flagged FL FR TML TMR SW (control=2). These are channel indications, not amplitude, object positions or confirmation of physical connections. A nominal stereo video also arrived as 5.1 PCM; true stereo remains untested. No layout causality established.

## Evidence still needed

[Model manual](https://manuals.denon.com/AVRS770H/NA/EN/download.php?filename=%2FAVRS770H%2FNA%2FEN%2Fpdf%2FAVRS770H_NA_EN.pdf) lists Multi In + Dolby Surround for multichannel PCM. The inspected built-in setup UI exposed information and preset fields, not a verified discrete setter. The [FY23 protocol reference](https://github.com/jkbco/denonipcontrol) lists MSM CH IN+DSUR as a response, not a command; it is not model-specific proof. Next: record receiver and native raw values when selected via MOVIE on this model. Obtain a documented command or observe the official app's local selection request with permission; reproduce once under supervision before exposing any control. No second Telnet client or blind cycling. Keep Insight-only issues (Audyssey readback and display smoothing) separate.
## Beta 11 contribution plan — input and output indicators

Build on [SDK #363](https://github.com/ol-iver/denonavr/issues/363) rather than filing a duplicate. The S770H accepted a single id=3 batch: GetInputSignal/inputsigall, GetActiveSpeaker/activespall and GetSoundModeList/genrelist. Keep separate ordered collections for input and output; control=2 indicates a highlighted channel in these two responses only. Unknown, malformed or absent replies must not imply a silent receiver. Verify on other models before standardizing. Preserve the existing Core group API and raw mode. Consider separate read-only diagnostics after SDK support; no evidence warrants relabeling all PCM as Atmos or changing the existing setter. See test_discovery.py for synthetic regression cases.

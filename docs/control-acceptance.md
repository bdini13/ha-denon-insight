# Control acceptance — Beta 12 development

Beta 11 is the hardware baseline. Receiver settings, not subjective listening, establish control behavior. Do not equate an HTTP reply with application or a successful alternate recovery with selector restoration.

| Workflow | AVR-S770H | AVR-X3700H |
| --- | --- | --- |
| Input channels, active speakers, current group options | Matched | Matched |
| Dynamic EQ | Read matched; write pending | Off → On → Off confirmed |
| Dynamic Volume | Read matched; write pending | Off → Light confirmed; selector restore failed; native recovery confirmed |
| MultEQ | Read matched; write pending | Reference → Flat → Reference confirmed |
| Listening mode selector | Write pending | Write pending |
| Dialogue enhancer | Capability and write pending | Capability and write pending |

External sync: X3700H Dynamic Volume selector and sensor returned to Off after a separate native command. Other settings require independent changes before claiming synchronization. Neither hardware result for a single pair of options covers every selectable value.

## Reproduce without changing the receiver

Run `python -m unittest test_control_acceptance` in the development environment. Both model names exercise the shared dispatcher using simulated SDK callbacks and XML, not actual hardware. Each option is requested twice and restored; the second identical request must not dispatch. Timeout injection distinguishes the initial read, missing acknowledgement and final confirmation. The candidate retries only passive Audyssey timeout reads once per phase within the existing overall deadline, checking receiver and decoder identity. No retry of the setting command. A changed raw decoder within the same mode group now blocks stale confirmation.

For a one-shot live comparison, use `python acceptance.py --help` from the project root. Set HASS_TOKEN privately in the environment and AVR_PIN to the independently verified certificate fingerprint for self-signed HTTPS. Arguments are the trusted HA private IPv4 (HTTP 8123), receiver private IPv4, exact model, and sensor prefix including `sensor.` and trailing underscore. Use only a trusted LAN: the HA token and some receiver queries travel over HTTP. Verify which receiver the prefix belongs to. Run during stable playback after a normal polling interval. Exit zero requires all six readings and associated attributes to match. NO DATA or DIFF is inconclusive during a transition. This compares a fresh receiver query to cached HA states using the same parser, not an independent parser or proof of physical output.

## Failure evidence and remaining gate

On X3700H native mode history showed Dolby Atmos throughout the failed restore. The AVR remained on Light. Beta 11's generic unconfirmed error does not establish whether the failure was before, during or after dispatch. A later coordinator outage recovered with a read-only refresh; it is not evidence of the original cause. Do not file an SDK defect on this basis. Before release, capture the failing stage and exception class without endpoints or credentials. Require supervised write and restore, fresh receiver readback and HA agreement for each supported control. Do not switch modes if the original state cannot be restored. No automatic fallback writes or background acceptance jobs.

## Communication investigation

Both models showed temporary unavailable main-power sensors during otherwise active periods. A separate short interval coincided with selector registration changes. Do not treat every unavailable interval as a failed receiver command. The S770H recovered on a later snapshot; the X3700H recovered after a passive refresh. Neither receiver was power-cycled. The failures did not establish a network or firmware cause.

An offline probe of Core’s pinned `denonavr==1.3.3` intercepted dispatch with socket connection blocked. Calling `async_set_dynamicvol` with Light then Off yielded `PSDYNVOL LIT` then `PSDYNVOL OFF` when Telnet was marked available, and `dynamicvol` parameters `1` then `0` on the AppCommand path. Both mappings are distinct from the web status codes `3` and `4`. This rules out a missing Off mapping in the tested library, not delivery failure or stale telemetry. No hardware command was sent.

A separate no-network test ran the same library's actual Telnet send loop with a mock protocol and no acknowledgement. With the confirmation interval shortened from two seconds to 10 ms, the call returned normally after one mock write; the confirmation event was still unset. The [SDK transport](https://github.com/ol-iver/denonavr/blob/a8209c44f036661b2ec3e908510464f7904263a2/denonavr/api.py) logs the timeout at debug level. A normal return is not a positive acknowledgement. This is why Insight requires a matching receiver read and must not automatically resend the command.

The coordinator discards a snapshot on failure of Information or listGlobals even after the existing critical-timeout retry. Optional failures instead clear only their fields. The enabled-selector sync skips unhealthy coordinators and in-progress control changes. Polling and a separate control preflight can still overlap; contention is a hypothesis, not a diagnosis. The earlier generic log cannot distinguish transport, HTTP status, parsing or receiver rejection.

In isolated Core 2026.12.4 both profiles registered 75 entities each, including five disabled controls. Injecting a snapshot timeout made main power unavailable, and a successful next refresh restored it for each profile. Brief native mode changes were filtered; both entries unloaded. This exercises coordinator recovery, not a real network interruption. Offline tests separately cover critical page retry, delayed native state, late snapshots, binding loss, external EQ sync, dropped acknowledgements and unchanged repeated targets. No increase to scheduled polling. Keep the previous release for rollback and preserve the entry registry; no in-place schema migration required.

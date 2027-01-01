"""Offline: uv run --no-project --with denonavr==1.3.3 python docs/denon-mode-repro.py"""

import asyncio
from unittest.mock import patch

from denonavr import DenonAVR
from denonavr.exceptions import AvrCommandError


async def main():
    mode = DenonAVR("127.0.0.1").soundmode
    assert not mode._device.telnet_available
    for raw in ("DOLBY ATMOS", "M CH IN+DSUR", "MULTI CH IN"):
        mode._sound_mode_raw = raw
        print(raw, "=>", mode.match_sound_mode())
    with patch.object(
        type(mode._device.api), "async_get_command", autospec=True
    ) as send:
        for label in ("DOLBY SURROUND", "MULTI IN + DOLBY SURROUND", "M CH IN+DSUR"):
            assert label not in mode.sound_mode_list
            try:
                await mode.async_set_sound_mode(label)
            except AvrCommandError:
                print("Rejected:", label)
            else:
                raise AssertionError(label)
        send.assert_not_called()
        await mode.async_set_sound_mode("DOLBY DIGITAL")
        send.assert_awaited_once()
        path = send.await_args.args[-1]
        assert path == "/goform/formiPhoneAppDirect.xml?MSDOLBY DIGITAL"
        print("Mock HTTP dispatch:", path)


if __name__ == "__main__":
    asyncio.run(main())

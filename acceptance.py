"""One-shot read-only hardware comparison; no HA services, writes or retries."""

import argparse
import asyncio
import ipaddress
import os
import re
import sys
from xml.etree.ElementTree import ParseError

import aiohttp

from custom_components.denon_insight.client import PROFILES, Receiver, decode, parse
from custom_components.denon_insight.discovery import decode_discovery
from custom_components.denon_insight.labels import LABELS

AUDYSSEY = ("dynamic_volume", "dynamic_eq", "mult_eq")


def compare(states, prefix, expected):
    results = {}
    for key, value in expected.items():
        state = states.get(prefix + key, {})
        attrs = state.get("attributes", {})
        if (
            value is None
            or attrs.get("restored")
            or state.get("state") in (None, "unknown", "unavailable")
        ):
            results[key] = "NO DATA"
            continue
        extra = {}
        if key in AUDYSSEY:
            if value not in LABELS[key]:
                results[key] = "NO DATA"
                continue
            extra = {"setting_label": LABELS[key][value]}
        elif key == "available_sound_modes":
            value, choices = value
            extra = {"available_modes": list(choices)}
        elif key in ("active_speakers", "input_channels"):
            extra = {"channels": list(value)}
            value = ", ".join(value)
        results[key] = (
            "MATCH"
            if state["state"] == value
            and all(attrs.get(k) == v for k, v in extra.items())
            else "DIFF"
        )
    return results


async def main(args):
    try:
        return await check(args)
    except (aiohttp.ClientError, OSError, ParseError, ValueError, TypeError, KeyError):
        print(
            "Acceptance failed: check configuration and receiver/HA responses.",
            file=sys.stderr,
        )
        return 2


async def check(args):
    if not re.fullmatch(r"sensor\.[a-z0-9_]+_", args.prefix):
        raise ValueError("Expected sensor prefix ending with underscore")
    for host in [args.host, args.ha]:
        if not any(
            ipaddress.IPv4Address(host) in ipaddress.ip_network(net)
            for net in ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]
        ):
            raise ValueError("Private IPv4 required")
    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=8), trust_env=False
    ) as session:
        receiver = Receiver(session, args.host, os.environ.get("AVR_PIN", ""))
        if await receiver.identify() != args.model:
            raise ValueError("Model mismatch")
        scheme, port, _ = PROFILES[args.model]

        async def get(root, route):
            return decode(
                root,
                await receiver._read(f"{scheme}://{args.host}:{port}/ajax/{route}"),
            )

        power = await get("listGlobals", "globals/get_config?type=4")
        if power.get("main_power") != "On":
            raise ValueError("Main zone not active")
        expected = decode_discovery(parse(await receiver._discovery()))
        audio = await get("Audyssey", "audio/get_config?type=9")
        expected.update({k: audio.get(k) for k in AUDYSSEY})
        async with session.get(
            f"http://{args.ha}:8123/api/states",
            headers={"Authorization": "Bearer " + os.environ["HASS_TOKEN"]},
            allow_redirects=False,
        ) as reply:
            if reply.status != 200:
                raise ValueError("HA read failed")
            rows = await reply.json()
            if not isinstance(rows, list):
                raise TypeError("Invalid HA response")
            states = {}
            for row in rows:
                if not isinstance(row, dict) or not isinstance(
                    row.get("entity_id"), str
                ):
                    raise TypeError("Invalid HA entity")
                if row["entity_id"].startswith(args.prefix):
                    if not isinstance(row.get("state"), str) or not isinstance(
                        row.get("attributes"), dict
                    ):
                        raise TypeError("Invalid HA state")
                    states[row["entity_id"]] = row
        results = compare(states, args.prefix, expected)
        print(args.model, results)
        return int(any(v != "MATCH" for v in results.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ha")
    parser.add_argument("host")
    parser.add_argument("model", choices=PROFILES)
    parser.add_argument("prefix")
    raise SystemExit(asyncio.run(main(parser.parse_args())))

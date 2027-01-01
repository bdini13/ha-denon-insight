"""Denon web control: fixed read operations, no generic command passthrough."""

import asyncio
from ipaddress import IPv4Address, IPv4Network
from xml.etree import ElementTree as ET

import aiohttp

from .discovery import KEYS, REQUEST, decode_discovery
from .inputs import MAPS, PORTS, indexed_codes
from .speakers import MENU, VIDEO_MENU, VIDEO_SECTIONS, menu_summary

PROFILES = {
    "AVR-S770H": ("http", 11080, ("option", 8)),
    "AVR-X3700H": ("https", 10443, ("audio", 6)),
}
HDMI = {
    key.lower(): "Video/HDMISignalInfo/" + key
    for key in (
        "Resolution",
        "HDR",
        "ColorSpace",
        "PixelDepth",
        "ALLM",
        "QFT",
        "QMS",
        "FRLRate",
    )
}
FIELDS = {
    **MAPS,
    "SourceLevels": {"source_level_raw": "SourceLevel"},
    "listSetupMenu": MENU,
    "VideoMenu": VIDEO_MENU,
    "GraphicEQ": {"graphic_eq": "Enable", "headphone_eq": "Headphone/Enable"},
    "Distances": {"distance_map_raw": "List", "distance_unit_code": "Unit"},
    "Information": {
        "firmware": "Firmware/Version",
        "sound_mode": "Audio/SoundMode",
        "input_signal": "Audio/InputSignal",
        **HDMI,
    },
    "listGlobals": {"main_power": "MainZone/Power", "zone_2_power": "Zone2/Power"},
    "AudioDelay": {
        "delay": "Adjust",
        "auto_lip_sync": "AutoLipSync",
        "tv_delay": "TvDelay",
    },
    "SpeakerPreset": {"speaker_preset": "."},
    "Audyssey": {
        "mult_eq": "MultEQ",
        "dynamic_eq": "DynamicEQ",
        "dynamic_volume": "DynamicVolume",
        "reference_offset": "ReferenceLevelOffset",
        "lfc": "AudysseyLFC",
        "containment": "Containmentamount",
    },
    "Crossovers": {"crossover_map": "List"},
    "Volume": {
        "volume_limit": "Limit",
        "power_on_level": "PowerOnLevel",
        "mute_level": "MuteLevel",
    },
    "FrontDisplay": {"dimmer": "Dimmer"},
    "ECO": {
        "eco": "Mode",
        "eco_startup": "PowerOnDefault",
        "eco_overlay": "OnScreenDisplay",
        "auto_standby": "AutoStandby/MainZone",
        "zone_2_auto_standby": "AutoStandby/Zone2",
    },
    "Restorer": {"restorer": "."},
    "SubwooferLevelAdjust": {
        "subwoofer_1_raw": "SubwooferLevel1",
        "subwoofer_2_raw": "SubwooferLevel2",
    },
    "OnScreenDisplay": {
        "osd_volume": "Volume",
        "osd_info": "Info",
        "osd_now_playing": "NowPlaying",
        "osd_wide": "WideCinematicDisplay",
    },
    "ScreenSaver": {"screen_saver": "."},
    "HDMISetup": {
        "hdmi_audio_out": "HDMIAudioOut",
        "hdmi_passthrough": "HDMIPassThrough",
        "hdmi_control": "HDMIControl",
        "arc": "ARC",
        "tv_audio_switching": "TVAudioSwitching",
    },
}
POWER = {"1": "On", "3": "Standby"}


def routes(model):
    if model not in PROFILES:
        raise ValueError("Unsupported receiver")
    return {
        "listGlobals": ("globals", 4),
        "Information": ("general", 12),
        "SpeakerPreset": ("speakers", 11),
        "AudioDelay": PROFILES[model][2],
        "Audyssey": ("audio", 9),
        "Crossovers": ("speakers", 6),
        "listSetupMenu": ("speakers", 1),
        "VideoMenu": ("video", 1),
        "InputAssign": ("inputs", 2),
        "HideSources": ("inputs", 4),
        "SourceLevels": ("inputs", 5),
        "Distances": ("speakers", 4),
        "GraphicEQ": ("audio", 10),
        "Volume": ("audio", 7),
        "FrontDisplay": ("general", 10),
        "ECO": ("general", 3),
        "Restorer": ("audio", 5),
        "SubwooferLevelAdjust": ("audio", 3),
        "HDMISetup": ("video", 3),
        "OnScreenDisplay": ("video", 7),
        "ScreenSaver": ("video", 12),
    }


def validate(host):
    ip = IPv4Address(host)
    if not any(
        ip in IPv4Network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    ):
        raise ValueError("Use a private IPv4 address")
    return str(ip)


def parse(body):
    text = body.decode("utf8")
    if "<!" in text:
        raise ValueError("Unexpected declaration")
    return ET.fromstring(text)


def decode(root, body):
    xml = parse(body)
    if xml.tag != ("listSetupMenu" if root == "VideoMenu" else root):
        raise ValueError("Unexpected response")
    if root == "listSetupMenu":
        return menu_summary(xml)
    if root == "VideoMenu":
        return menu_summary(xml, VIDEO_SECTIONS, VIDEO_MENU)
    if root in MAPS:
        return {
            key: indexed_codes(xml, field, translate=key in PORTS)
            for key, field in MAPS[root].items()
        }
    data = {}
    for key, path in FIELDS[root].items():
        x = xml.find(path)
        v = None
        if x is not None and x.get("display") != "1":
            v = (x.text or "").strip()
            if key in ("crossover_map", "distance_map_raw"):
                v = ", ".join(
                    f"{s.get('index')}: {s.text}"
                    for s in x.findall("Speaker")
                    if s.text and s.get("display") != "1"
                )
            if not v or "---" in v or v.lower() == "unknown" or len(v) > 255:
                v = None
            if key.endswith("_power"):
                v = POWER.get(v)
            if root == "GraphicEQ":
                v = {"1": "On", "2": "Off"}.get(v)
        data[key] = v
    if root == "Information" and not data["resolution"]:
        data.update(dict.fromkeys(HDMI))
    return data


class Receiver:
    def __init__(self, session, host, pin=""):
        self.session = session
        self.host = validate(host)
        self.pin = aiohttp.Fingerprint(bytes.fromhex(pin)) if pin else True

    async def _read(self, url):
        return await self._bounded(self.session.get, url)

    async def _discovery(self):
        return await self._bounded(
            self.session.post,
            f"http://{self.host}:8080/goform/AppCommand0300.xml",
            data=REQUEST,
            headers={"Content-Type": "text/xml; charset=utf-8"},
        )

    async def _bounded(self, request, url, **kwargs):
        async with request(
            url,
            **kwargs,
            allow_redirects=False,
            timeout=aiohttp.ClientTimeout(total=4),
            ssl=self.pin if url.startswith("https:") else True,
        ) as response:
            if response.status != 200:
                raise ValueError("Receiver rejected request")
            body = bytearray()
            async for block in response.content.iter_chunked(16384):
                body.extend(block)
                if len(body) > 524288:
                    raise ValueError("Oversized reply")
            return body

    async def identify(self):
        model = parse(
            await self._read(f"http://{self.host}:8080/goform/Deviceinfo.xml")
        ).findtext(".//ModelName")
        if model not in PROFILES:
            raise ValueError("Unsupported receiver")
        return model

    async def snapshot(self, model):
        scheme, port, _ = PROFILES[model]
        data = {}
        for root, (area, num) in routes(model).items():
            try:
                url = f"{scheme}://{self.host}:{port}/ajax/{area}/get_config?type={num}"
                try:
                    body = await self._read(url)
                except TimeoutError:
                    # Only passive reads whose failure would drop the entire snapshot.
                    if root not in ("Information", "listGlobals"):
                        raise
                    await asyncio.sleep(0.5)
                    body = await self._read(url)
                data.update(decode(root, body))
            except (aiohttp.ClientError, TimeoutError, ValueError, ET.ParseError):
                if root in ("Information", "listGlobals"):
                    raise
                data.update(dict.fromkeys(FIELDS[root]))
            await asyncio.sleep(0.15)
        data.update(dict.fromkeys(KEYS))
        if data["main_power"] == "On" and self.session is not None:
            try:
                data.update(decode_discovery(parse(await self._discovery())))
            except (aiohttp.ClientError, TimeoutError, ValueError, ET.ParseError):
                pass
        if data["main_power"] != "On":
            data.update(dict.fromkeys([*HDMI, "sound_mode", "input_signal"]))
        return data

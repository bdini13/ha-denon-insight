"""Read-only S770H mode discovery. Run locally with Python 3 and a private IPv4."""

import ipaddress
import sys
import time
import xml.etree.ElementTree as ET
from http.client import HTTPConnection


def read(host, port, path, body=None):
    conn = HTTPConnection(host, port, timeout=4)
    try:
        headers = {"Content-Type": "text/xml; charset=utf-8"} if body else {}
        conn.request("POST" if body else "GET", path, body, headers)
        response = conn.getresponse()
        data = response.read(131073)
        if response.status != 200 or len(data) > 131072 or b"<!" in data:
            raise ValueError("Unexpected response")
        return ET.fromstring(data)
    finally:
        conn.close()
        time.sleep(0.3)


def query(host, name):
    keys = {
        "GetSoundMode": ("movie", "music", "game", "pure"),
        "GetSoundModeList": ("genrelist",),
        "GetInputSignal": ("inputsigall",),
        "GetActiveSpeaker": ("activespall",),
        "GetAudioInfo": ("inputmode", "output", "signal", "sound", "fs"),
    }[name]
    params = "".join(f'<param name="{k}"></param>' for k in keys)
    body = (
        f'<?xml version="1.0" encoding="utf-8"?>\n<tx>\n<cmd id="3"><name>{name}</name><list>{params}</list></cmd>\n</tx>\n'
    ).encode()
    root = read(host, 8080, "/goform/AppCommand0300.xml", body)
    if root.tag != "rx" or len(root) != 1 or root.findtext("cmd/name") != name:
        raise ValueError("No valid mode response")
    return root.find("cmd/list")


def main(host):
    ip = ipaddress.IPv4Address(host)
    if not any(
        ip in ipaddress.ip_network(n)
        for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    ):
        raise ValueError("Expected LAN IP")
    if (
        read(host, 8080, "/goform/Deviceinfo.xml").findtext(".//ModelName")
        != "AVR-S770H"
    ):
        raise ValueError("Unexpected receiver")
    if (
        read(host, 11080, "/ajax/globals/get_config?type=4").findtext("MainZone/Power")
        != "1"
    ):
        raise ValueError("Not active")
    for key in ("GetInputSignal", "GetActiveSpeaker", "GetAudioInfo"):
        values = query(host, key).findall("param")
        print(
            key,
            [
                (p.get("name"), p.text.strip())
                for p in values
                if p.text and (key == "GetAudioInfo" or p.get("control") == "2")
            ],
        )
    groups = query(host, "GetSoundMode")
    print(
        "Active group:",
        [p.get("name") for p in groups.findall("param") if p.text == "1"],
    )
    modes = query(host, "GetSoundModeList")
    rows = [
        (p.findtext("listno"), p.findtext("dispname"), p.findtext("selected"))
        for p in modes.findall("list/value")
    ]
    if sum(flag == "1" for _, _, flag in rows) != 1 or len(
        {k for k, _, _ in rows}
    ) != len(rows):
        raise ValueError("Ambiguous list")
    for slot, label, flag in rows:
        print(slot, label, "selected" if flag == "1" else "")
    info = read(host, 11080, "/ajax/general/get_config?type=12")
    print("Web:", info.findtext("Audio/SoundMode"), info.findtext("Audio/InputSignal"))


if __name__ == "__main__":
    main(sys.argv[1])

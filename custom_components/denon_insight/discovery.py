"""Read-only main-zone AppCommand0300 indicators, not level meters."""

import re

KEYS = ("input_channels", "active_speakers", "available_sound_modes")
QUERIES = {
    "GetInputSignal": "inputsigall",
    "GetActiveSpeaker": "activespall",
    "GetSoundModeList": "genrelist",
}
REQUEST = (
    '<?xml version="1.0" encoding="utf-8"?>\n<tx>\n'
    + "".join(
        f'<cmd id="3"><name>{name}</name><list><param name="{field}"></param></list></cmd>\n'
        for name, field in QUERIES.items()
    )
    + "</tx>\n"
).encode()


def channels(group, prefix):
    result = []
    seen = set()
    for node in group:
        key = node.get("name", "")
        flag = node.get("control")
        if (
            node.tag != "param"
            or len(node)
            or not re.fullmatch(prefix + r"[a-z][0-9]+", key)
            or key in seen
            or flag not in ("0", "1", "2")
        ):
            return None
        seen.add(key)
        if flag == "2":
            label = (node.text or "").strip()
            if (
                not re.fullmatch("[A-Z0-9]{1,10}", label)
                or label in result
                or len(result) >= 20
            ):
                return None
            result.append(label)
    return tuple(result) or None


def modes(group):
    labels = []
    slots = set()
    selected = None
    genre = group.find("param[@name='genrelist']")
    if (
        len(group) != 2
        or len(group.findall("list")) != 1
        or genre is None
        or len(genre)
        or (genre.text or "").strip() not in {"1", "2", "3", "4"}
    ):
        return None
    for row in group.find("list"):
        if (
            row.tag != "value"
            or sorted(x.tag for x in row) != ["dispname", "listno", "selected"]
            or any(len(x) for x in row)
        ):
            return None
        slot = row.findtext("listno", "").strip()
        label = row.findtext("dispname", "").strip()
        flag = row.findtext("selected", "").strip()
        if (
            not re.fullmatch("[1-9][0-9]?", slot)
            or slot in slots
            or not label.isprintable()
            or not 1 <= len(label) <= 100
            or label in labels
            or flag not in ("0", "1")
            or len(labels) >= 32
        ):
            return None
        if flag == "1":
            if selected is not None:
                return None
            selected = label
        slots.add(slot)
        labels.append(label)
    return (selected, tuple(labels)) if selected else None


def decode_discovery(root):
    result = dict.fromkeys(KEYS)
    if root.tag != "rx":
        return result
    for name, key in zip(QUERIES, KEYS, strict=True):
        matches = [cmd for cmd in root.findall("cmd") if cmd.findtext("name") == name]
        if (
            len(matches) != 1
            or len(matches[0].findall("name")) != 1
            or len(matches[0].findall("list")) != 1
            or matches[0].find("error") is not None
        ):
            continue
        group = matches[0].find("list")
        result[key] = (
            modes(group)
            if name == "GetSoundModeList"
            else channels(group, QUERIES[name][:-3])
        )
    return result

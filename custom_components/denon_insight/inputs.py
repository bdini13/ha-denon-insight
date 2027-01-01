"""Receiver routing codes only. Do not retain user-assigned input names."""

import re

MAPS = {
    "InputAssign": {
        "hdmi_assignment_codes": "HDMI",
        "digital_assignment_codes": "Digital",
        "analog_assignment_codes": "Analog",
        "input_mode_codes": "InputMode",
    },
    "HideSources": {"source_visibility_codes": "Hide"},
}


def indexed_codes(xml, field):
    items = {}
    for source in xml.findall("Source"):
        index = source.get("index", "")
        node = source.find(field)
        if node is None or "1" in (source.get("display"), node.get("display")):
            continue
        value = (node.text or "").strip()
        if not re.fullmatch("[0-9]{1,3}", index) or not re.fullmatch(
            "[0-9]{1,3}", value
        ):
            continue
        if int(index) in items:
            return None
        items[int(index)] = value
    result = ", ".join(f"{i}:{v}" for i, v in sorted(items.items()))
    return result if 0 < len(result) <= 255 else None

"""Receiver routing codes and port labels. Do not retain user-assigned input names."""

import re

PORTS = {"hdmi_ports": "HDMI", "analog_ports": "Analog", "digital_ports": "Digital"}
PATTERNS = {
    "HDMI": r"-|[1-9][0-9]?(?:\(8K\))?",
    "Analog": r"-|[1-9][0-9]?",
    "Digital": r"-|(?:COAX|OPT)[0-9]?",
}


def port_choices(xml, field):
    """Only accept connector labels from this receiver's primary selection list."""
    labels = {}
    for item in xml.findall(f"SelectionList/{field}/List/Item"):
        code = item.get("index", "")
        label = (item.text or "").strip()
        if code in labels:
            return {}
        if not re.fullmatch(PATTERNS[field], label):
            continue
        labels[code] = label
    return labels


MAPS = {
    "InputAssign": {
        **PORTS,
        "hdmi_assignment_codes": "HDMI",
        "digital_assignment_codes": "Digital",
        "analog_assignment_codes": "Analog",
        "input_mode_codes": "InputMode",
    },
    "HideSources": {"source_visibility_codes": "Hide"},
}


def indexed_codes(xml, field, *, translate=False):
    labels = port_choices(xml, field) if translate else None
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
        if labels is not None:
            if value not in labels:
                continue
            value = labels[value]
        items[int(index)] = value
    result = ", ".join(f"{i}:{v}" for i, v in sorted(items.items()))
    return result if 0 < len(result) <= 255 else None

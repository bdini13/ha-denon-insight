"""Decode reported signal paths without assuming conversion or link failure."""

PAIR_FIELDS = frozenset(("resolution", "hdr", "pixeldepth", "colorspace", "frlrate"))


def signal_path(value: str | None) -> dict[str, str | bool] | None:
    if not value or value.count("->") != 1:
        return None
    source, output = (part.strip() for part in value.split("->"))
    if any(
        part.casefold() in {"", "unknown", "unavailable", "n/a"} or "---" in part
        for part in (source, output)
    ):
        return None
    return {
        "signal_input": source,
        "signal_output": output,
        "signal_differs": source != output,
    }

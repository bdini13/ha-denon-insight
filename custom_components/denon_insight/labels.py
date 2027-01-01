"""Field-specific Denon setting codes. No fallback across fields."""


def numbered(*labels):
    return {str(index): label for index, label in enumerate(labels, 1)}


LABELS = {
    "speaker_preset": numbered("Preset 1", "Preset 2"),
    "mult_eq": numbered("Reference", "L/R Bypass", "Flat", "Off"),
    "dynamic_eq": numbered("On", "Off"),
    "lfc": numbered("On", "Off"),
    "dynamic_volume": numbered("Heavy", "Medium", "Light", "Off"),
    "reference_offset": {str(db): f"{db} dB" for db in (0, 5, 10, 15)},
    "restorer": numbered("Off", "Low", "Medium", "High"),
    "mute_level": numbered("Full", "-40 dB", "-20 dB"),
    "eco": numbered("On", "Auto", "Off"),
    "eco_startup": numbered("Last", "Auto", "On", "Off"),
    "eco_overlay": numbered("Always On", "Auto", "Off"),
    "auto_standby": numbered("60 min", "30 min", "15 min", "Off"),
    "zone_2_auto_standby": numbered("8 hours", "4 hours", "2 hours", "Off"),
    "dimmer": numbered("Bright", "Dim", "Dark", "Off"),
}

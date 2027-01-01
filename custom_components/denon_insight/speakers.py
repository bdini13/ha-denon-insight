"""Menu visibility is not a hardware or licensing claim."""

MENU = {"speaker_available": "3", "speaker_disabled": "2", "speaker_unavailable": "1"}
SECTIONS = (
    "AmpAssign",
    "SpeakerConfig",
    "Subwoofer",
    "Distances",
    "Levels",
    "Crossovers",
    "Bass",
    "XLROutputAssign",
    "FrontSpeaker",
    "TwoChPlayback",
    "TactileTransducer",
    "SpeakerPreset",
    "DiracLiveSetup",
    "DiracLiveSetupRC",
    "SpeakerLayout",
    "SubwooferOutput",
    "LPFforLFE",
    "LFEDistribution",
    "WirelessSpeakerSetup",
)


def menu_summary(xml):
    """Ignore headings, undefined entries and unknown vendor extensions."""
    return {
        key: ", ".join(name for name in SECTIONS if xml.findtext(name) == code) or None
        for key, code in MENU.items()
    }

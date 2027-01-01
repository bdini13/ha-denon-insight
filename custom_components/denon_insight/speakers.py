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


VIDEO_MENU = {"video_available": "3", "video_disabled": "2", "video_unavailable": "1"}
VIDEO_SECTIONS = (
    "PictureAdjust",
    "HDMISetup",
    "OutputSettings",
    "ComponentVideo",
    "AnalogVideoOut",
    "HDMIScaler",
    "OnScreenDisplay",
    "ScreenSaver",
    "FourKSignalFormat",
    "FourKEightKSignalFormat",
    "FourKEightKSignalFormatPerInput",
    "HDCPSetup",
    "TVFormat",
)


def menu_summary(xml, sections=SECTIONS, groups=MENU):
    """Ignore headings, undefined entries and unknown vendor extensions."""
    return {
        key: ", ".join(name for name in sections if xml.findtext(name) == code) or None
        for key, code in groups.items()
    }

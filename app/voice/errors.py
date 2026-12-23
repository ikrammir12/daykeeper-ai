"""Custom errors for the voice components."""


class VoiceInputError(Exception):
    """The microphone could not capture usable audio."""


class SpeechRecognitionError(Exception):
    """Audio could not be converted into text."""


class SpeechOutputError(Exception):
    """The computer could not speak the response."""

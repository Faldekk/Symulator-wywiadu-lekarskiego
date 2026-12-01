import wave
from functools import lru_cache
from io import BytesIO
from backend.main.config import PIPER_MODEL_PATH


@lru_cache(maxsize=1)
def voice():
    from piper import PiperVoice

    return PiperVoice.load(PIPER_MODEL_PATH)


def synthesize(text: str) -> bytes:
    audio = BytesIO()
    with wave.open(audio, "wb") as output:
        voice().synthesize_wav(text, output)
    return audio.getvalue()


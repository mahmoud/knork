from litellm import transcription


def transcribe(model: str, audio, key: str) -> str:
    return transcription(model=model, file=audio, api_key=key, timeout=30).text

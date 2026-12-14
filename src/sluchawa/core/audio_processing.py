import re
import tomllib
from pathlib import Path

from faster_whisper import WhisperModel
from loguru import logger


class AudioProcessing:
    def __init__(self,
                 model_size: str = "small",
                 device: str = "cuda",
                 language: str = "pl",
                 ) -> None:
        self._language = language
        self._model = WhisperModel(
            model_size,
            device=device
        )

    def load_transcribe_config(self, config_path: Path = Path("config/transcribe.toml")) -> dict[str, str]:
        defaults = {
            "model_size": "medium",
            "device": "cuda",
            "language": "pl"
        }

        if not config_path.is_file():
            return defaults

        with config_path.open("rb") as f:
            data = tomllib.load(f)

        section = data.get("transcribe", {})
        if not isinstance(section, dict):
            return defaults

        return {
            "model_size": str(section.get("model_size", defaults["model_size"])),
            "device": str(section.get("device", defaults["device"])),
            "language": str(section.get("language", defaults["language"]))
        }

    def _get_first_name(self, path: Path) -> str:
        parts = [p for p in re.split(r"[_\s]+", path.stem.strip()) if p]
        if not parts:
            return "unknown"
        return parts[0].capitalize()

    def _transcribe_file(self, path: Path) -> str:
        segments, _info = self._model.transcribe(
            str(path),
            language=self._language
        )
        return " ".join(
            segment.text.strip() for segment in segments if segment.text.strip()
        )

    def transcribe(self, audio_paths: list[Path]) -> str:
        trancripts_by_name: dict[str, str] = {}

        for path in audio_paths:
            speaker_name = self._get_first_name(path)
            try:
                text = self._transcribe_file(path)
            except Exception: # noqa BLE001
                logger.exception("Failed to trancribe audio file: {}", path)
                continue

            if not text:
                logger.warning("Empty transcript for file: {}", path)
                continue

            if speaker_name in trancripts_by_name:
                trancripts_by_name[speaker_name] = (f"{trancripts_by_name[speaker_name]} {text}")
            else:
                trancripts_by_name[speaker_name] = text

        return "\n".join(f"{name}: {text}" for name, text in trancripts_by_name.items())
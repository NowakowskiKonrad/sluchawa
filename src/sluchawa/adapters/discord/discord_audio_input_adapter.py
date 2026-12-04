import re
import uuid
from pathlib import Path

from loguru import logger

import discord
from discord.voice import VoiceClient
from sluchawa.ports.audio_input_port import AudioInputPort

"""
That's where discord bot actually interacts with domain code.

After collecting all the audio required and getting stop command it should add paths to audio file to queue.
"""



class DiscordAudioInputAdapter:
    def __init__(self, domain_port: AudioInputPort, voice_client: VoiceClient):
        self._domain_port = domain_port
        self._voice_client = voice_client
        self.session_id: str | None = None
        self._output_dir: Path | None = None
        self._sink: discord.sinks.OGGSink | None = None

    def start_recording(self) -> None:
        self.session_id = str(uuid.uuid4())
        self._output_dir = Path(f"./recordings") / self.session_id
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._sink = discord.sinks.OGGSink()
        self._voice_client.start_recording(
            self._sink,
            self.add_audio_to_queue
        )

    def stop_recording(self) -> None:
        self._voice_client.stop_recording()

    async def add_audio_to_queue(self,
                           sink: discord.sinks.OGGSink | None = None,
                           *args: object,
                           error: Exception | None = None) -> None:
        if error is not None:
            logger.error(f"There was an error while recording: {error}")

        active_sink = sink or self._sink
        if not self._output_dir or active_sink is None:
            return

        saved_paths: list[Path] = []

        for user, audio in active_sink.audio_data.items():
            raw_username = getattr(user, "name", str(user))
            username = re.sub(r'[<>:"/\\|?*\s]+', "_", raw_username.strip()).strip("._") or "unknown_user"

            audio.file.seek(0)
            file_path = self._output_dir / f"{username}.ogg"
            with open(file_path, "wb") as f:
                f.write(audio.file.read())

            saved_paths.append(file_path)

        self._domain_port.submit_audio(saved_paths)

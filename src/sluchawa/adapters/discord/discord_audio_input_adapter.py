import re
import uuid
from pathlib import Path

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
        self._output_dir = Path("./recordings") / self.session_id
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._sink = discord.sinks.OGGSink()
        self._voice_client.start_recording( # type: ignore
            self._sink, # type: ignore
            self.add_audio_to_queue # type: ignore
        ) # type: ignore

    def stop_recording(self) -> None:
        self._voice_client.stop_recording()

    async def add_audio_to_queue(self, sink: discord.sinks.OGGSink) -> None:
        active_sink = sink or self._sink
        if not self._output_dir or active_sink is None:
            return

        saved_paths: list[Path] = []

        for user, audio in active_sink.audio_data.items():
            raw_username = self._resolve_server_username(user)
            username = re.sub(r'[<>:"/\\|?*\s]+', "_", raw_username.strip()).strip("._") or "unknown_user"

            audio.file.seek(0)
            file_path = self._output_dir / f"{username}.ogg"
            with open(file_path, "wb") as f: # noqa: ASYNC230
                f.write(audio.file.read())

            saved_paths.append(file_path)

        self._domain_port.submit_audio(saved_paths)

    def _resolve_server_username(self, user: object) -> str:
        member = user
        guild = getattr(self._voice_client, "guild", None)
        user_id = getattr(user, "id", None)

        if guild is not None and user_id is not None:
            member = guild.get_member(user_id) or user

        nick = getattr(member, "nick", None)
        if nick:
            return str(nick)

        display_name = getattr(member, "display_name", None)
        if display_name:
            return str(display_name)

        name = getattr(member, "name", None)
        if name:
            return str(name)

        return str(user)

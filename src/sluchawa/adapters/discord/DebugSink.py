import io
import wave
from pathlib import Path

import discord
from loguru import logger

class DiagnosticPCMSink(discord.sinks.Sink):
    """Własny sink zbierający surowe ramki PCM i logujący ich zawartość w locie."""

    def __init__(self, filters=None) -> None:
        super().__init__(filters=filters)
        self.packet_count: dict[int, int] = {}
        self.nonzero_packet_count: dict[int, int] = {}
        self.total_bytes: dict[int, int] = {}
        self.nonzero_bytes: dict[int, int] = {}

    def format_audio(self, audio: discord.sinks.AudioData) -> None:
        """Nie dopisujemy własnego nagłówka w format_audio — zapiszemy PCM / WAV sami."""
        audio.file.seek(0)

    @discord.sinks.Filters.container
    def write(self, data: bytes, user: int) -> None:
        if user not in self.audio_data:
            self.audio_data[user] = discord.sinks.AudioData(io.BytesIO())

        self.audio_data[user].file.write(data)

        nz = sum(1 for b in data if b != 0)
        self.packet_count[user] = self.packet_count.get(user, 0) + 1
        self.total_bytes[user] = self.total_bytes.get(user, 0) + len(data)
        self.nonzero_bytes[user] = self.nonzero_bytes.get(user, 0) + nz
        if nz > 0:
            self.nonzero_packet_count[user] = self.nonzero_packet_count.get(user, 0) + 1

    def save_raw_and_wav(self, out_dir: Path) -> None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for user_id, audio in self.audio_data.items():
            audio.file.seek(0)
            pcm_data = audio.file.read()

            raw_path = out_dir / f"{user_id}.pcm"
            raw_path.write_bytes(pcm_data)

            wav_path = out_dir / f"{user_id}.wav"
            with wave.open(str(wav_path), "wb") as wf:
                # Typowy format PCM z dekodera Opus w Discordzie: 48 kHz, stereo, 16-bit (2 bajty/próbkę)
                wf.setnchannels(2)
                wf.setsampwidth(2)
                wf.setframerate(48000)
                wf.writeframes(pcm_data)

            logger.info(
                f"User {user_id}: packets={self.packet_count.get(user_id, 0)} "
                f"(nonzero_packets={self.nonzero_packet_count.get(user_id, 0)}), "
                f"bytes={len(pcm_data)} (nonzero_bytes={self.nonzero_bytes.get(user_id, 0)}) "
                f"-> {raw_path.name}, {wav_path.name}"
            )

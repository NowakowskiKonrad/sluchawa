import os

from loguru import logger

import discord
from discord.ext import commands
from sluchawa.adapters.discord.discord_audio_input_adapter import (
    DiscordAudioInputAdapter,
)
from sluchawa.ports.audio_input_port import AudioInputPort


class SluchawaBot(commands.Bot):
    def __init__(self, domain_port: AudioInputPort, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._domain_port = domain_port
        self._active_adapter: DiscordAudioInputAdapter | None = None

    async def on_ready(self) -> None:
        logger.info(
            "Bot logged in as {} (id={})",
            self.user,
            self.user.id if self.user else "unknown",
        )

    async def close(self) -> None:
        if self._active_adapter is not None:
            try:
                self._active_adapter.stop_recording()
            except Exception:  # noqa: BLE001
                logger.exception("Failed to stop active recording during bot shutdown")
            self._active_adapter = None

        for voice in list(self.voice_clients):
            await voice.disconnect(force=True)

        await super().close()


def create_bot(domain_port: AudioInputPort) -> SluchawaBot:
    intents = discord.Intents.default()
    intents.voice_states = True

    bot = SluchawaBot(domain_port=domain_port, intents=intents)

    @bot.slash_command(
        name="record_start", description="Join voice channel and start recording"
    )
    async def record_start(ctx: discord.ApplicationContext) -> None:
        if bot._active_adapter is not None:
            await ctx.respond("Recording is running already.", ephemeral=True)
            return

        voice_state = getattr(ctx.user, "voice", None)

        if not voice_state or not voice_state.channel:
            await ctx.respond("Join voice channel firstly.", ephemeral=True)
            return

        await ctx.defer()
        channel = voice_state.channel

        voice_client = ctx.voice_client
        if voice_client is None:
            voice_client = await channel.connect()
        elif voice_client.channel != channel:
            await voice_client.move_to(channel)

        adapter = DiscordAudioInputAdapter(
            domain_port=bot._domain_port, voice_client=voice_client
        )

        member = ctx.guild.me # type: ignore
        await member.edit(nick="🔴 RECORDING")

        adapter.start_recording()
        bot._active_adapter = adapter

        await ctx.followup.send(f"Recording at channel {channel.name} started.")

    @bot.slash_command(
        name="record_stop", description="Stop recording and leave voice channel"
    )
    async def record_stop(ctx: discord.ApplicationContext) -> None:
        if bot._active_adapter is None:
            await ctx.respond("None of recordings are active now.", ephemeral=True)
            return

        await ctx.defer()
        adapter = bot._active_adapter

        member = ctx.guild.me # type: ignore
        await member.edit(nick="Słuchawa")

        bot._active_adapter = None
        adapter.stop_recording()

        if ctx.voice_client is not None:
            await ctx.voice_client.disconnect()

        await ctx.followup.send("The recording stopped")

    return bot


def run_bot(domain_port: AudioInputPort, token: str | None = None) -> None:
    bot_token = token or os.getenv("DISCORD_BOT_TOKEN")
    if not bot_token:
        raise RuntimeError("Missing DISCORD_BOT_TOKEN environment variable")

    bot = create_bot(domain_port=domain_port)
    bot.run(bot_token)

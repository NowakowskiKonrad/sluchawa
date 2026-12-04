import davey
from discord.opus import OpusError, PacketDecoder
from loguru import logger


def apply_dave_receive_path() -> None:
    if getattr(PacketDecoder._decode_packet, "_dave_patched", False):
        return

    def _patched_decode_packet(self, packet):
        assert self._decoder is not None
        assert self.sink.client

        user_id: int | None = self._cached_id
        if user_id is None:
            ssrc_map = getattr(self.sink.client, "ssrc_map", None) or getattr(
                getattr(self.sink.client, "ws", None), "ssrc_map", {}
            )
            entry = ssrc_map.get(packet.ssrc)
            if isinstance(entry, dict):
                user_id = entry.get("user_id")
            elif isinstance(entry, int):
                user_id = entry

        dave: davey.DaveSession | None = self.sink.client._connection.dave_session
        decrypted_data = packet.decrypted_data

        if dave is not None and decrypted_data:
            if user_id is None:
                logger.warning(f"DAVE active, but user_id is None for ssrc={packet.ssrc}")
                return packet, b""
            try:
                decrypted_data = dave.decrypt(user_id, davey.MediaType.audio, decrypted_data)
            except ValueError as e:
                if "UnencryptedWhenPassthroughDisabled" in str(e):
                    logger.debug(
                        f"DAVE passthrough frame for user={user_id} ssrc={packet.ssrc} seq={packet.sequence}"
                    )
                else:
                    logger.warning(
                        f"DAVE decrypt failed for user={user_id} ssrc={packet.ssrc} "
                        f"seq={packet.sequence} len={len(decrypted_data)}: {type(e).__name__}: {e}"
                    )
                    return packet, b""
            except Exception as e:
                logger.warning(
                    f"DAVE decrypt failed for user={user_id} ssrc={packet.ssrc} "
                    f"seq={packet.sequence} len={len(decrypted_data)}: {type(e).__name__}: {e}"
                )
                return packet, b""
        else:
            logger.warning(
                f"Bypassing DAVE: dave={dave is not None}, has_data={bool(decrypted_data)}, user={user_id}"
            )

        try:
            pcm = self._decoder.decode(decrypted_data, fec=False)
        except OpusError:
            logger.warning(f"OPUS decode failed for packet seq={packet.sequence}, using PLC")
            pcm = self._decoder.decode(None, fec=False)

        return packet, pcm

    _patched_decode_packet._dave_patched = True  # type: ignore[attr-defined]
    PacketDecoder._decode_packet = _patched_decode_packet  # type: ignore[method-assign]
    logger.info("Applied DAVE receive decryption patch to PacketDecoder.")
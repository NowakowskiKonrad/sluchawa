from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, call

import pytest

from sluchawa.adapters.discord.discord_audio_input_adapter import (
    DiscordAudioInputAdapter,
    _sanitize_folder_name,
)

MODULE_PATH = "sluchawa.adapters.discord.discord_audio_input_adapter"


@pytest.fixture
def mock_domain_port():
    return MagicMock()


@pytest.fixture
def mock_voice_client():
    return MagicMock()


@pytest.fixture
def adapter(mock_domain_port, mock_voice_client) -> DiscordAudioInputAdapter:
    return DiscordAudioInputAdapter(
        domain_port=mock_domain_port,
        voice_client=mock_voice_client,
    )


# --- Testy funkcji pomocniczej _sanitize_folder_name ---


@pytest.mark.parametrize(
    ("raw_name", "expected"),
    [
        ("xMurphy", "xMurphy"),
        ("Jan Kowalski", "Jan_Kowalski"),
        ('<>:"/\\|?*user', "user"),
        ("...user...", "user"),
        ("___", "unknown_user"),
        ("   ...   ", "unknown_user"),
        ("", "unknown_user"),
    ],
)
def test_sanitize_folder_name(raw_name: str, expected: str):
    # Given / When
    result = _sanitize_folder_name(raw_name)

    # Then
    assert result == expected


# --- Testy start_recording / stop_recording ---


def test_start_recording_initializes_output_dir_and_starts_sink(
    adapter: DiscordAudioInputAdapter, mock_voice_client, mocker
):
    # Given
    fixed_now = datetime(2026, 12, 4, 19, 30, 0)
    mock_datetime = mocker.patch(f"{MODULE_PATH}.datetime")
    mock_datetime.now.return_value = fixed_now

    mock_mkdir = mocker.patch(f"{MODULE_PATH}.Path.mkdir")
    mock_sink_instance = MagicMock()
    mocker.patch(f"{MODULE_PATH}.discord.sinks.OGGSink", return_value=mock_sink_instance)

    # When
    adapter.start_recording()

    # Then
    assert adapter._output_dir == Path("./tmp/sluchawa_records/2026-12-04_19-30-00")
    assert adapter._sink is mock_sink_instance
    mock_mkdir.assert_called_once_with(parents=True, exist_ok=True)
    mock_voice_client.start_recording.assert_called_once_with(
        mock_sink_instance,
        adapter.add_audio_to_queue,
    )


def test_stop_recording_calls_voice_client(adapter: DiscordAudioInputAdapter, mock_voice_client):
    # Given / When
    adapter.stop_recording()

    # Then
    mock_voice_client.stop_recording.assert_called_once()


# --- Testy add_audio_to_queue i przypadków brzegowych ---


def test_add_audio_to_queue_logs_error_and_aborts_when_error_passed(
    adapter: DiscordAudioInputAdapter, mock_domain_port, mocker
):
    # Given
    adapter._output_dir = Path("./tmp/sluchawa_records/2026-12-04_19-30-00")
    adapter._sink = MagicMock()
    mock_logger_error = mocker.patch(f"{MODULE_PATH}.logger.error")
    test_error = RuntimeError("Discord voice connection dropped")

    # When
    adapter.add_audio_to_queue(error=test_error)

    # Then
    mock_logger_error.assert_called_once_with(
        "There was an error while recording: Discord voice connection dropped"
    )
    adapter._sink.cleanup.assert_not_called()
    mock_domain_port.submit_audio.assert_not_called()


def test_add_audio_to_queue_returns_early_when_output_dir_not_initialized(
    adapter: DiscordAudioInputAdapter, mock_domain_port
):
    # Given
    adapter._output_dir = None
    mock_sink = MagicMock()

    # When
    adapter.add_audio_to_queue(sink=mock_sink)

    # Then
    mock_sink.cleanup.assert_not_called()
    mock_domain_port.submit_audio.assert_not_called()


def test_add_audio_to_queue_returns_early_when_sink_is_missing(
    adapter: DiscordAudioInputAdapter, mock_domain_port
):
    # Given
    adapter._output_dir = Path("./tmp/sluchawa_records/2026-12-04_19-30-00")
    adapter._sink = None

    # When
    adapter.add_audio_to_queue(sink=None)

    # Then
    mock_domain_port.submit_audio.assert_not_called()


def test_add_audio_to_queue_saves_files_for_discord_member_objects(
    adapter: DiscordAudioInputAdapter, mock_domain_port, mocker
):
    # Given
    base_dir = Path("./tmp/sluchawa_records/2026-12-04_19-30-00")
    adapter._output_dir = base_dir
    mocker.patch(f"{MODULE_PATH}.Path.mkdir")

    member_1 = MagicMock(id=531561246839930890, display_name="xMurphy")
    member_2 = MagicMock(id=123456789012345678, display_name="Jan: Kowalski|PL")

    audio_1 = MagicMock()
    audio_1.file.read.return_value = b"ogg_bytes_1"
    audio_2 = MagicMock()
    audio_2.file.read.return_value = b"ogg_bytes_2"

    passed_sink = MagicMock()
    passed_sink.audio_data = {
        member_1: audio_1,
        member_2: audio_2,
    }

    mock_open = mocker.patch("builtins.open", mocker.mock_open())

    # When
    adapter.add_audio_to_queue(sink=passed_sink)

    # Then
    passed_sink.cleanup.assert_called_once()
    audio_1.file.seek.assert_called_once_with(0)
    audio_2.file.seek.assert_called_once_with(0)

    expected_path_1 = base_dir / "xMurphy" / "531561246839930890.ogg"
    expected_path_2 = base_dir / "Jan_Kowalski_PL" / "123456789012345678.ogg"

    mock_open.assert_has_calls(
        [
            call(expected_path_1, "wb"),
            call(expected_path_2, "wb"),
        ],
        any_order=True,
    )
    mock_domain_port.submit_audio.assert_called_once_with([expected_path_1, expected_path_2])


def test_add_audio_to_queue_resolves_raw_user_ids_via_guild_and_fallback(
    adapter: DiscordAudioInputAdapter, mock_voice_client, mock_domain_port, mocker
):
    # Given
    base_dir = Path("./tmp/sluchawa_records/2026-12-04_19-30-00")
    adapter._output_dir = base_dir
    mocker.patch(f"{MODULE_PATH}.Path.mkdir")

    resolved_member = MagicMock(display_name="Konrad")
    mock_voice_client.guild.get_member.side_effect = (
        lambda uid: resolved_member if uid == 111 else None
    )

    audio_known = MagicMock()
    audio_known.file.read.return_value = b"audio_known"
    audio_unknown = MagicMock()
    audio_unknown.file.read.return_value = b"audio_unknown"
    audio_non_digit = MagicMock()
    audio_non_digit.file.read.return_value = b"audio_str"

    sink = MagicMock()
    sink.audio_data = {
        111: audio_known,
        222: audio_unknown,
        "guest_user": audio_non_digit,
    }
    adapter._sink = sink

    mocker.patch("builtins.open", mocker.mock_open())

    # When
    adapter.add_audio_to_queue()

    # Then
    expected_paths = [
        base_dir / "Konrad" / "111.ogg",
        base_dir / "222" / "222.ogg",
        base_dir / "guest_user" / "guest_user.ogg",
    ]
    mock_domain_port.submit_audio.assert_called_once_with(expected_paths)


def test_add_audio_to_queue_handles_missing_guild_on_voice_client(
    adapter: DiscordAudioInputAdapter, mock_voice_client, mock_domain_port, mocker
):
    # Given
    base_dir = Path("./tmp/sluchawa_records/2026-12-04_19-30-00")
    adapter._output_dir = base_dir
    mocker.patch(f"{MODULE_PATH}.Path.mkdir")
    mock_voice_client.guild = None

    audio = MagicMock()
    audio.file.read.return_value = b"audio_data"
    sink = MagicMock()
    sink.audio_data = {999: audio}

    mocker.patch("builtins.open", mocker.mock_open())

    # When
    adapter.add_audio_to_queue(sink=sink)

    # Then
    expected_path = base_dir
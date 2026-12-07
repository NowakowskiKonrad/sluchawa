import queue
from pathlib import Path

from sluchawa.core.audio_dispatcher import AudioDispatcher


def test_submit_audio_dispatches_valid_ogg_batch(tmp_path: Path) -> None:
    audio_queue: queue.Queue[list[Path]] = queue.Queue(maxsize=10)
    dispatcher = AudioDispatcher(audio_queue=audio_queue)

    file_1 = tmp_path / "user1.ogg"
    file_2 = tmp_path / "user2.OGG"
    file_1.write_bytes(b"ogg-audio-data-1")
    file_2.write_bytes(b"ogg-audio-data-2")

    dispatcher.submit_audio([file_1, file_2])

    assert audio_queue.qsize() == 1
    assert audio_queue.get_nowait() == [file_1, file_2]


def test_submit_audio_filters_out_invalid_files_from_batch(tmp_path: Path) -> None:
    audio_queue: queue.Queue[list[Path]] = queue.Queue(maxsize=10)
    dispatcher = AudioDispatcher(audio_queue=audio_queue)

    valid_file = tmp_path / "valid.ogg"
    valid_file.write_bytes(b"ogg-audio-data")

    missing_file = tmp_path / "missing.ogg"

    wrong_extension = tmp_path / "recording.mp3"
    wrong_extension.write_bytes(b"mp3-audio-data")

    empty_file = tmp_path / "empty.ogg"
    empty_file.touch()

    directory_as_ogg = tmp_path / "fake_dir.ogg"
    directory_as_ogg.mkdir()

    dispatcher.submit_audio(
        [valid_file, missing_file, wrong_extension, empty_file, directory_as_ogg]
    )

    assert audio_queue.qsize() == 1
    assert audio_queue.get_nowait() == [valid_file]


def test_submit_audio_does_not_dispatch_when_no_valid_files(tmp_path: Path) -> None:
    audio_queue: queue.Queue[list[Path]] = queue.Queue(maxsize=10)
    dispatcher = AudioDispatcher(audio_queue=audio_queue)

    empty_file = tmp_path / "empty.ogg"
    empty_file.touch()

    wrong_ext = tmp_path / "notes.wav"
    wrong_ext.write_bytes(b"wav-data")

    dispatcher.submit_audio([empty_file, wrong_ext])

    assert audio_queue.empty()


def test_submit_audio_does_not_dispatch_empty_list() -> None:
    audio_queue: queue.Queue[list[Path]] = queue.Queue(maxsize=10)
    dispatcher = AudioDispatcher(audio_queue=audio_queue)

    dispatcher.submit_audio([])

    assert audio_queue.empty()


def test_submit_audio_handles_full_queue_gracefully(tmp_path: Path) -> None:
    audio_queue: queue.Queue[list[Path]] = queue.Queue(maxsize=1)
    dispatcher = AudioDispatcher(audio_queue=audio_queue)

    first_batch_file = tmp_path / "first.ogg"
    first_batch_file.write_bytes(b"first-data")

    second_batch_file = tmp_path / "second.ogg"
    second_batch_file.write_bytes(b"second-data")

    dispatcher.submit_audio([first_batch_file])
    dispatcher.submit_audio([second_batch_file])

    assert audio_queue.qsize() == 1
    assert audio_queue.get_nowait() == [first_batch_file]
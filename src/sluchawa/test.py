import queue
import os
from pathlib import Path

env_path = Path("D:/GitHub/sluchawa/.env")
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

from sluchawa.adapters.discord.discord_bot import run_bot

class DummyAudioPort:
    def __init__(self, q: queue.Queue[list[Path]]) -> None:
        self._queue = q

    def submit_audio(self, paths: list[Path]) -> None:
        self._queue.put(paths)
        print("Submitted paths:", paths)


if __name__ == "__main__":
    q: queue.Queue[list[Path]] = queue.Queue()
    run_bot(domain_port=DummyAudioPort(q))
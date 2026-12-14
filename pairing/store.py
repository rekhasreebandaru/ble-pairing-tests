import json
import os
from pathlib import Path
from typing import Optional


class Store:
    """Phone-side storage. Holds paired watches and a small 'pairing in
    progress' marker, so a pairing interrupted by an app kill can be cleaned up
    on the next launch. Writes are atomic (temp file, then rename)."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def _read(self) -> dict:
        if not self.path.exists():
            return {"devices": {}, "pending": None}
        return json.loads(self.path.read_text())

    def _write(self, data: dict) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        os.replace(tmp, self.path)

    def devices(self) -> dict[str, str]:
        return self._read()["devices"]

    def add_device(self, device_id: str, name: str) -> None:
        data = self._read()
        data["devices"][device_id] = name
        self._write(data)

    def begin_pairing(self, device_id: str) -> None:
        data = self._read()
        data["pending"] = device_id
        self._write(data)

    def end_pairing(self) -> None:
        data = self._read()
        data["pending"] = None
        self._write(data)

    def pending(self) -> Optional[str]:
        return self._read()["pending"]

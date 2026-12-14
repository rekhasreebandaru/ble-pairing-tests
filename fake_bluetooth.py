from typing import Callable, Optional

from .bluetooth import BondResult, Device
from .errors import ErrorCode, PairingError


class FakeBluetooth:
    """A controllable stand-in for the phone's Bluetooth stack plus the watch."""

    def __init__(self, valid_code: str = "123456") -> None:
        self.permission = True
        self.enabled = True
        self.valid_code = valid_code
        self.visible: dict[str, str] = {}        # watches currently in range
        self._appears_after: dict[str, int] = {}  # id -> scans before it shows up
        self.paired_elsewhere: set[str] = set()   # watches bonded to another phone
        self.pairing_mode: set[str] = set()       # watches currently waiting to pair
        self.bonded: set[str] = set()
        self.scan_calls = 0
        # Called before every Bluetooth step ("scan", "connect", "bond").
        # Tests use it to inject problems mid-pairing.
        self.hook: Optional[Callable[[str], None]] = None

    def add_watch(self, device_id: str, name: str = "Noise Watch",
                  appears_after_scans: int = 0) -> None:
        self.visible[device_id] = name
        self._appears_after[device_id] = appears_after_scans

    def _step(self, step: str) -> None:
        if self.hook:
            self.hook(step)
        if not self.enabled:
            raise PairingError(ErrorCode.BLUETOOTH_OFF)

    def has_permission(self) -> bool:
        return self.permission

    def is_enabled(self) -> bool:
        return self.enabled

    def scan(self) -> list[Device]:
        self._step("scan")
        self.scan_calls += 1
        return [Device(i, n) for i, n in self.visible.items()
                if self.scan_calls > self._appears_after[i]]

    def connect(self, device_id: str) -> None:
        self._step("connect")
        if device_id not in self.visible:
            raise PairingError(ErrorCode.CONNECTION_LOST)
        if device_id not in self.bonded:
            self.pairing_mode.add(device_id)

    def bond(self, device_id: str, code: str) -> BondResult:
        self._step("bond")
        if device_id not in self.visible:
            raise PairingError(ErrorCode.CONNECTION_LOST)
        if device_id in self.paired_elsewhere:
            return BondResult.PAIRED_ELSEWHERE
        if code != self.valid_code:
            return BondResult.WRONG_CODE
        self.bonded.add(device_id)
        self.pairing_mode.discard(device_id)
        return BondResult.OK

    def cancel(self, device_id: str) -> None:
        self.pairing_mode.discard(device_id)

    def cancel_all(self) -> None:
        self.pairing_mode.clear()

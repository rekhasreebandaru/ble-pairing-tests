from dataclasses import dataclass
from enum import Enum
from typing import Protocol


@dataclass(frozen=True)
class Device:
    id: str
    name: str


class BondResult(Enum):
    OK = "ok"
    WRONG_CODE = "wrong_code"
    PAIRED_ELSEWHERE = "paired_elsewhere"


class Bluetooth(Protocol):
    """What the pairing logic needs from the phone's Bluetooth stack.

    The real app would implement this on top of Android/iOS Bluetooth APIs.
    The tests use FakeBluetooth, so every failure can be triggered on demand.
    Calls raise PairingError(BLUETOOTH_OFF / CONNECTION_LOST) when they fail.
    """

    def has_permission(self) -> bool: ...
    def is_enabled(self) -> bool: ...
    def scan(self) -> list[Device]: ...
    def connect(self, device_id: str) -> None: ...
    def bond(self, device_id: str, code: str) -> BondResult: ...
    def cancel(self, device_id: str) -> None: ...
    def cancel_all(self) -> None: ...

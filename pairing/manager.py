from dataclasses import dataclass
from typing import Callable, Optional

from .bluetooth import Bluetooth, BondResult, Device
from .errors import ErrorCode, PairingError, State
from .store import Store

USER_MESSAGES = {
    ErrorCode.BLUETOOTH_OFF: "Bluetooth is off. Turn it on to pair your watch.",
    ErrorCode.PERMISSION_DENIED: "Bluetooth permission is needed to find your watch. Open settings to allow it.",
    ErrorCode.DEVICE_NOT_FOUND: "We couldn't find your watch. Move it closer and try again.",
    ErrorCode.TOO_MANY_WRONG_CODES: "Too many wrong codes. Restart pairing on your watch and try again.",
    ErrorCode.CONNECTION_LOST: "The connection to your watch was lost. Try pairing again.",
    ErrorCode.PAIRED_ELSEWHERE: "This watch is paired with another phone. Reset it first, then try again.",
}


@dataclass
class PairingResult:
    success: bool
    error: Optional[ErrorCode]
    message: str


class PairingManager:
    def __init__(self, bt: Bluetooth, store: Store, clock,
                 scan_timeout: float = 10.0, scan_interval: float = 1.0) -> None:
        self.bt = bt
        self.store = store
        self.clock = clock
        self.scan_timeout = scan_timeout
        self.scan_interval = scan_interval
        self.state = State.IDLE
        self.history: list[State] = []

    def _set(self, state: State) -> None:
        self.state = state
        self.history.append(state)

    def recover(self) -> bool:
        """Call on app launch. Cleans up a pairing that was cut off by an app kill."""
        if self.store.pending() is None:
            return False
        self.bt.cancel_all()
        self.store.end_pairing()
        return True

    def pair(self, device_id: str, get_code: Callable[[], str],
             max_attempts: int = 3) -> PairingResult:
        self.history = []
        if device_id in self.store.devices():
            self._set(State.PAIRED)
            return PairingResult(True, None, "Watch is already paired.")
        try:
            self._preflight()
            self.store.begin_pairing(device_id)
            device = self._find(device_id)
            self._set(State.CONNECTING)
            self.bt.connect(device_id)
            self._set(State.BONDING)
            self._bond(device_id, get_code, max_attempts)
            self.store.add_device(device.id, device.name)
            self.store.end_pairing()
            self._set(State.PAIRED)
            return PairingResult(True, None, "Watch paired.")
        except PairingError as err:
            self._set(State.FAILED)
            try:
                self.bt.cancel(device_id)
            except PairingError:
                pass
            self.store.end_pairing()
            return PairingResult(False, err.code, USER_MESSAGES[err.code])

    def reconnect_known(self) -> list[str]:
        """After a restart, reconnect saved watches without pairing again."""
        connected = []
        for device_id in self.store.devices():
            try:
                self.bt.connect(device_id)
                connected.append(device_id)
            except PairingError:
                pass  # out of range for now; stays saved
        return connected

    def _preflight(self) -> None:
        if not self.bt.has_permission():
            raise PairingError(ErrorCode.PERMISSION_DENIED)
        if not self.bt.is_enabled():
            raise PairingError(ErrorCode.BLUETOOTH_OFF)

    def _find(self, device_id: str) -> Device:
        self._set(State.SCANNING)
        deadline = self.clock.now() + self.scan_timeout
        while True:
            for device in self.bt.scan():
                if device.id == device_id:
                    return device
            if self.clock.now() >= deadline:
                raise PairingError(ErrorCode.DEVICE_NOT_FOUND)
            self.clock.sleep(self.scan_interval)

    def _bond(self, device_id: str, get_code: Callable[[], str], max_attempts: int) -> None:
        for _ in range(max_attempts):
            result = self.bt.bond(device_id, get_code())
            if result == BondResult.OK:
                return
            if result == BondResult.PAIRED_ELSEWHERE:
                raise PairingError(ErrorCode.PAIRED_ELSEWHERE)
        raise PairingError(ErrorCode.TOO_MANY_WRONG_CODES)

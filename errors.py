from enum import Enum


class State(Enum):
    IDLE = "idle"
    SCANNING = "scanning"
    CONNECTING = "connecting"
    BONDING = "bonding"
    PAIRED = "paired"
    FAILED = "failed"


class ErrorCode(Enum):
    BLUETOOTH_OFF = "bluetooth_off"
    PERMISSION_DENIED = "permission_denied"
    DEVICE_NOT_FOUND = "device_not_found"
    TOO_MANY_WRONG_CODES = "too_many_wrong_codes"
    CONNECTION_LOST = "connection_lost"
    PAIRED_ELSEWHERE = "paired_elsewhere"


class PairingError(Exception):
    def __init__(self, code: ErrorCode):
        super().__init__(code.value)
        self.code = code

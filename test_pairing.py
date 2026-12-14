import time

import pytest

from pairing import (ErrorCode, FakeBluetooth, PairingManager, State, Store)
from pairing.manager import USER_MESSAGES
from conftest import CODE, WATCH, AppKilled, at_step


def code():
    return CODE


def assert_clean_failure(bt, store, watch=WATCH):
    """After any failed pairing: nothing saved, nothing left half-done."""
    assert store.devices() == {}
    assert store.pending() is None
    assert watch not in bt.pairing_mode


# ---------- happy path ----------

def test_happy_path_pairs_and_saves_watch(manager, store):
    result = manager.pair(WATCH, code)
    assert result.success and result.error is None
    assert store.devices() == {WATCH: "Noise Watch"}
    assert manager.history == [State.SCANNING, State.CONNECTING, State.BONDING, State.PAIRED]
    assert store.pending() is None


def test_watch_that_shows_up_late_is_still_found(bt, manager):
    bt.add_watch("late-watch", appears_after_scans=3)
    assert manager.pair("late-watch", code).success
    assert bt.scan_calls == 4


# ---------- Bluetooth off / permissions ----------

def test_bluetooth_off_at_start(bt, manager, store):
    bt.enabled = False
    result = manager.pair(WATCH, code)
    assert result.error == ErrorCode.BLUETOOTH_OFF
    assert bt.scan_calls == 0                      # never tried to scan
    assert_clean_failure(bt, store)


@pytest.mark.parametrize("step", ["scan", "connect", "bond"])
def test_bluetooth_turned_off_mid_pairing(bt, manager, store, step):
    bt.hook = at_step(step, lambda: setattr(bt, "enabled", False))
    result = manager.pair(WATCH, code)
    assert result.error == ErrorCode.BLUETOOTH_OFF
    assert manager.state == State.FAILED
    assert_clean_failure(bt, store)


def test_permission_denied(bt, manager, store):
    bt.permission = False
    result = manager.pair(WATCH, code)
    assert result.error == ErrorCode.PERMISSION_DENIED
    assert bt.scan_calls == 0
    assert_clean_failure(bt, store)


# ---------- out of range ----------

def test_watch_never_found_times_out_without_real_waiting(bt, manager, store, clock):
    bt.visible.clear()
    started = time.monotonic()
    result = manager.pair(WATCH, code)
    assert result.error == ErrorCode.DEVICE_NOT_FOUND
    assert manager.scan_timeout <= clock.now() <= manager.scan_timeout + manager.scan_interval
    assert time.monotonic() - started < 1          # fake clock: instant
    assert_clean_failure(bt, store)


@pytest.mark.parametrize("step", ["connect", "bond"])
def test_watch_leaves_range_mid_pairing(bt, manager, store, step):
    bt.hook = at_step(step, lambda: bt.visible.pop(WATCH))
    result = manager.pair(WATCH, code)
    assert result.error == ErrorCode.CONNECTION_LOST
    assert_clean_failure(bt, store)


# ---------- app killed mid-pairing ----------

def _kill():
    raise AppKilled()


@pytest.mark.parametrize("step", ["scan", "connect", "bond"])
def test_app_killed_mid_pairing_then_recovers(bt, store, clock, step):
    bt.hook = at_step(step, _kill)
    first_run = PairingManager(bt, store, clock)
    with pytest.raises(AppKilled):
        first_run.pair(WATCH, code)

    # Right after the kill: no ghost device, but the interrupted pairing is recorded.
    assert store.devices() == {}
    assert store.pending() == WATCH

    # App relaunches (new manager, same saved state on disk).
    second_run = PairingManager(bt, Store(store.path), clock)
    assert second_run.recover() is True
    assert store.pending() is None
    assert WATCH not in bt.pairing_mode            # watch is not stuck in pairing mode
    assert second_run.pair(WATCH, code).success    # and pairing works again


def test_recover_does_nothing_when_nothing_was_interrupted(manager):
    assert manager.recover() is False


# ---------- wrong code / other phone ----------

def test_wrong_code_then_right_code_succeeds(manager, store):
    codes = iter(["000000", CODE])
    assert manager.pair(WATCH, lambda: next(codes)).success
    assert WATCH in store.devices()


def test_too_many_wrong_codes_fails_and_cleans_up(bt, manager, store):
    result = manager.pair(WATCH, lambda: "000000", max_attempts=3)
    assert result.error == ErrorCode.TOO_MANY_WRONG_CODES
    assert_clean_failure(bt, store)


def test_wrong_code_attempts_are_limited(bt, manager):
    attempts = []
    manager.pair(WATCH, lambda: attempts.append(1) or "000000", max_attempts=3)
    assert len(attempts) == 3


def test_watch_paired_to_another_phone(bt, manager, store):
    bt.paired_elsewhere.add(WATCH)
    result = manager.pair(WATCH, code)
    assert result.error == ErrorCode.PAIRED_ELSEWHERE
    assert_clean_failure(bt, store)


# ---------- duplicates / repeats ----------

def test_pairing_same_watch_twice_saves_it_once(bt, manager, store):
    manager.pair(WATCH, code)
    scans = bt.scan_calls
    assert manager.pair(WATCH, code).success
    assert len(store.devices()) == 1
    assert bt.scan_calls == scans                  # did not start a new pairing


def test_two_watches_with_same_name_pairs_only_the_chosen_one(bt, manager, store):
    bt.add_watch("watch-2", "Noise Watch")
    assert manager.pair("watch-2", code).success
    assert list(store.devices()) == ["watch-2"]


# ---------- restart / reconnect ----------

def test_reconnects_after_restart_without_pairing_again(bt, store, clock):
    PairingManager(bt, store, clock).pair(WATCH, code)
    restarted = PairingManager(bt, Store(store.path), clock)
    assert restarted.reconnect_known() == [WATCH]
    assert WATCH not in bt.pairing_mode


def test_saved_watch_stays_saved_when_out_of_range(bt, store, clock):
    PairingManager(bt, store, clock).pair(WATCH, code)
    bt.visible.pop(WATCH)
    restarted = PairingManager(bt, Store(store.path), clock)
    assert restarted.reconnect_known() == []
    assert WATCH in store.devices()


# ---------- user-facing text ----------

@pytest.mark.parametrize("error", list(ErrorCode))
def test_every_error_has_a_user_message(error):
    assert len(USER_MESSAGES[error]) > 10

import pytest

from pairing import FakeBluetooth, FakeClock, PairingManager, Store

WATCH = "watch-1"
CODE = "123456"


class AppKilled(BaseException):
    """Simulates the OS killing the app. BaseException so no cleanup code
    (except/finally) in the app gets a chance to run, like a real kill."""


@pytest.fixture
def bt():
    fake = FakeBluetooth(valid_code=CODE)
    fake.add_watch(WATCH)
    return fake


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "app_state.json")


@pytest.fixture
def manager(bt, store, clock):
    return PairingManager(bt, store, clock)


def at_step(step, action):
    """Run `action` once, the first time the given Bluetooth step happens."""
    done = {"v": False}

    def hook(current):
        if current == step and not done["v"]:
            done["v"] = True
            action()

    return hook

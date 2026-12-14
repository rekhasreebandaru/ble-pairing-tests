# BLE Watch Pairing: Automated Test Suite

An automated test suite for the feature **"pair a smart watch with the phone app over Bluetooth"**,
built in Python with pytest and GitHub Actions.

Real Bluetooth can't run in CI, so the pairing logic talks to a Bluetooth *interface*
and the tests plug in a **fake Bluetooth layer + fake clock**. Any failure (Bluetooth off,
watch out of range, app killed, wrong code) can be triggered exactly, on demand, in milliseconds.

> This is a simulation of the pairing logic and its tests. It does not talk to real watches.
> In a real app the same test cases would be run through Espresso / XCUITest / Appium on
> real devices (see "Next steps").

## Cases covered

| Case | Test |
|---|---|
| Happy path (scan, connect, bond, saved) | `test_happy_path_pairs_and_saves_watch` |
| Watch appears late during scanning | `test_watch_that_shows_up_late_is_still_found` |
| Bluetooth off before pairing | `test_bluetooth_off_at_start` |
| Bluetooth turned off mid-pairing (scan / connect / bond) | `test_bluetooth_turned_off_mid_pairing` |
| Permission denied | `test_permission_denied` |
| Watch never found (timeout) | `test_watch_never_found_times_out_without_real_waiting` |
| Watch leaves range mid-pairing | `test_watch_leaves_range_mid_pairing` |
| App killed mid-pairing (at each step), then relaunch and retry | `test_app_killed_mid_pairing_then_recovers` |
| Wrong code, then right code | `test_wrong_code_then_right_code_succeeds` |
| Too many wrong codes | `test_too_many_wrong_codes_fails_and_cleans_up` |
| Watch paired to another phone | `test_watch_paired_to_another_phone` |
| Pairing the same watch twice | `test_pairing_same_watch_twice_saves_it_once` |
| Two watches with the same name | `test_two_watches_with_same_name_pairs_only_the_chosen_one` |
| Reconnect after restart (in range / out of range) | `test_reconnects_after_restart_*`, `test_saved_watch_stays_saved_*` |
| Every error has a user-facing message | `test_every_error_has_a_user_message` |

After every failure, a shared check (`assert_clean_failure`) confirms nothing was saved,
no "pairing in progress" marker is left behind, and the watch isn't stuck in pairing mode.

## Run it

```bash
pip install -r requirements-dev.txt
pytest                                   # run all tests (random order)
pytest --cov=pairing                     # with coverage
pytest --count=20 -q                     # run the suite 20 times to spot flaky tests
python scripts/mutation_check.py         # break the code on purpose; tests must catch it
```

## CI (GitHub Actions: `.github/workflows/ci.yml`)

- **On every push / pull request:** full suite on Python 3.10, 3.11, 3.12, in random order,
  with a 90% coverage gate and a JUnit report saved as an artifact.
- **Flaky check:** the whole suite runs 20 times; any single failure fails the build.
- **Mutation check:** deliberately breaks the pairing code in 7 ways; the build fails if any
  break goes unnoticed by the tests.
- **Nightly run** on a schedule.

## Design decisions

- **Fake clock:** timeout tests never really wait, so they're fast and can't be made flaky by a slow CI machine.
- **Hook for mid-pairing problems:** `FakeBluetooth.hook` runs before each step, so a test can turn Bluetooth off, move the watch away, or kill the app at an exact moment.
- **App kill = `BaseException`:** no cleanup code runs, like a real kill. The app records "pairing in progress" on disk and `recover()` cleans up on next launch.
- **Tests check outcomes, not just "no crash":** saved state, watch state, user message, and elapsed (simulated) time.

## How AI was used

I used an AI assistant (Claude) to draft the code and tests from my case list, then reviewed
every test myself. To check the tests really test something, `scripts/mutation_check.py`
breaks the code on purpose and confirms that the tests fail.

## Next steps

- Run the same cases as UI tests on real Android (Espresso/UI Automator) and iOS (XCUITest) against a simulated BLE peripheral.
- Add real-device smoke tests with a physical watch before release.

"""Golden-only serial allowances must not hide unrelated firmware errors."""

import pytest

from tools.verify_model import check_serial_errors


def test_only_known_empty_nvs_error_is_allowed():
    known = "[  3326][E][Preferences.cpp:50] begin(): nvs_open failed: NOT_FOUND"
    check_serial_errors(known)
    for line in [
        known.replace("NOT_FOUND", "NO_FREE_PAGES"),
        known.replace(":50", ":51"),
        "Guru Meditation Error: Core 0 panic'ed",
        "Error writing data to module 32, error code: 2",
        "Error writing data to module 32, error code: 4",
    ]:
        with pytest.raises(RuntimeError, match="unexpected firmware serial error"):
            check_serial_errors(line)

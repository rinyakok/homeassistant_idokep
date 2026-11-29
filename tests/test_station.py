"""Tests for Időkép station response parsing."""

from __future__ import annotations

import pytest

from custom_components.idokep.station import _latest_measurements


@pytest.mark.parametrize(
    ("timestamp", "expected"),
    [
        (1795707025, 1795707025),
        ("1795707025", 1795707025),
        (" 1795707025 ", 1795707025),
    ],
)
def test_latest_measurements_accepts_integer_timestamps(timestamp, expected) -> None:
    """Unix timestamps may arrive as integers or decimal strings."""
    assert _latest_measurements({"data": [{"timestamp": timestamp}]}) == (
        expected,
        {},
    )


@pytest.mark.parametrize(
    "timestamp",
    [
        None,
        True,
        1795707025.75,
        "1795707025.75",
        "inf",
        -1,
        10**100,
    ],
)
def test_latest_measurements_skips_invalid_timestamps(timestamp) -> None:
    """Invalid, fractional and out-of-range timestamps are not truncated."""
    assert _latest_measurements({"data": [{"timestamp": timestamp}]}) == (
        None,
        {},
    )


def test_latest_measurements_skips_bad_timestamp_and_keeps_valid_record() -> None:
    """A bad later timestamp does not replace the newest valid measurement."""
    assert _latest_measurements(
        {
            "data": [
                {"timestamp": 1795707025, "hom": 12},
                {"timestamp": 10**100, "hom": 99},
            ]
        }
    ) == (1795707025, {"hom": 12.0})

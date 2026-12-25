from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
import respx

from porter_sandbox import Porter
from porter_sandbox.volume import _parse_timestamp

UTC = timezone.utc


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-12-17T07:34:16Z", datetime(2026, 12, 17, 7, 34, 16, tzinfo=UTC)),
        ("2026-12-17T07:34:16.5Z", datetime(2026, 12, 17, 7, 34, 16, 500000, tzinfo=UTC)),
        ("2026-12-17T07:34:16.123Z", datetime(2026, 12, 17, 7, 34, 16, 123000, tzinfo=UTC)),
        ("2026-12-17T07:34:16.12345Z", datetime(2026, 12, 17, 7, 34, 16, 123450, tzinfo=UTC)),
        ("2026-12-17T07:34:16.123456Z", datetime(2026, 12, 17, 7, 34, 16, 123456, tzinfo=UTC)),
        # Go's time.RFC3339Nano: nanoseconds, cut to microseconds like Python 3.11+.
        ("2026-12-17T07:34:16.123456789Z", datetime(2026, 12, 17, 7, 34, 16, 123456, tzinfo=UTC)),
        (
            "2026-12-17T13:04:16.123456789+05:30",
            datetime(
                2026, 12, 17, 13, 4, 16, 123456, tzinfo=timezone(timedelta(hours=5, minutes=30))
            ),
        ),
        (None, None),
        ("", None),
    ],
)
def test_parse_timestamp_accepts_any_rfc3339_fraction(
    value: str | None, expected: datetime | None
) -> None:
    assert _parse_timestamp(value) == expected


def test_listdir_and_created_at_with_nanosecond_timestamps() -> None:
    ts = "2026-12-17T07:34:16.123456789Z"
    with respx.mock(base_url="https://sandbox.example") as mock:
        mock.get("/v1/volume/lookup").respond(200, json={"id": "vol_1"})
        mock.get("/v1/volume/vol_1").respond(
            200,
            json={
                "id": "vol_1",
                "name": "my-data",
                "type": "disk",
                "path": "vol_1",
                "phase": "ready",
                "attached_to": [],
                "created_at": ts,
            },
        )
        mock.get("/v1/volume/vol_1/files").respond(
            200,
            json={
                "path": "/",
                "truncated": False,
                "entries": [
                    {"name": "config.json", "type": "file", "size_bytes": 2, "modified_at": ts}
                ],
            },
        )
        with Porter(api_key="test", base_url="https://sandbox.example") as porter:
            volume = porter.volumes.get("my-data")
            expected = datetime(2026, 12, 17, 7, 34, 16, 123456, tzinfo=UTC)
            assert volume.created_at == expected
            [entry] = volume.listdir("/")
            assert entry.path == "/config.json"
            assert entry.modified_at == expected

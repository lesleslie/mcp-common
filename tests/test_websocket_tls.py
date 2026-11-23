"""Tests for mcp_common.websocket.tls certificate validation.

``validate_certificate`` had no test that exercised it: the websocket
server tests only ever MOCK it, so a defect in it was invisible to the
suite. The function compared an aware ``datetime.now(UTC)`` with
cryptography's *naive* ``not_valid_after``, which raised TypeError --
and the handler swallowed it into "Failed to validate certificate", so
every certificate was reported invalid.

These tests drive the real thing with a real certificate.

# req: REQ-GREENBASE-001 — every test failing on a repo's committed main
# state passes, with no test weakened to achieve it. This file adds the
# coverage that was missing, rather than relaxing an assertion.
# req: REQ-GREENBASE-005 — easily-resolvable warning classes are
# eliminated across the fleet; the cryptography naive-datetime
# deprecation is removed at its source.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from mcp_common.websocket.tls import (
    generate_self_signed_cert,
    validate_certificate,
)


@pytest.fixture
def make_cert() -> Iterator[Callable[[int], str]]:
    """Generate a self-signed certificate; remove its files afterwards.

    ``generate_self_signed_cert`` writes to its own temporary files
    (``delete=False``), so the fixture has to clean them up itself.
    """
    created: list[str] = []

    def make(valid_days: int = 365) -> str:
        cert_path, key_path = generate_self_signed_cert(
            common_name="localhost",
            valid_days=valid_days,
        )
        created.extend((cert_path, key_path))
        return cert_path

    yield make

    for path in created:
        Path(path).unlink(missing_ok=True)


def test_validate_certificate_accepts_a_current_certificate(
    make_cert: Callable[[int], str],
) -> None:
    """A certificate that has not expired validates as valid.

    This is the case the old aware-vs-naive comparison broke: it raised
    TypeError, the handler turned that into an error string, and the
    result came back with ``valid`` False for a perfectly good
    certificate.
    """
    cert_path = make_cert(valid_days=365)

    result = validate_certificate(cert_path, check_expiry=True, min_days_remaining=30)

    assert result["valid"] is True, result["error"]
    assert result["expired"] is False
    assert result["expiring_soon"] is False
    assert result["error"] is None
    assert result["days_remaining"] is not None
    assert result["days_remaining"] >= 300
    assert result["subject"]
    assert result["issuer"]
    assert result["not_valid_before"]
    assert result["not_valid_after"]


def test_validate_certificate_rejects_an_expired_certificate(
    make_cert: Callable[[int], str],
) -> None:
    """A certificate whose not_valid_after has passed is expired."""
    cert_path = make_cert(valid_days=0)

    result = validate_certificate(cert_path, check_expiry=True)

    assert result["valid"] is False
    assert result["expired"] is True
    assert result["error"] == "Certificate has expired"


def test_validate_certificate_flags_an_expiring_certificate(
    make_cert: Callable[[int], str],
) -> None:
    """A valid certificate inside the warning window is flagged, not rejected."""
    cert_path = make_cert(valid_days=10)

    result = validate_certificate(cert_path, check_expiry=True, min_days_remaining=30)

    assert result["expiring_soon"] is True
    assert result["valid"] is False
    assert "expires in" in (result["error"] or "")
    assert result["days_remaining"] is not None
    assert 0 <= result["days_remaining"] <= 10


def test_validate_certificate_reports_a_missing_file(tmp_path: Path) -> None:
    """A missing file is reported in the result, not raised."""
    result = validate_certificate(tmp_path / "does-not-exist.pem")

    assert result["valid"] is False
    assert "not found" in (result["error"] or "")

import base64
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from yl_video_assistant.licensing import (
    LicenseError,
    LicenseManager,
    TRIAL_SECONDS,
    canonical_payload,
)


def _write_license(path, private_key, tier="trial"):
    payload = {
        "schema": 1,
        "license_id": "test-license",
        "tier": tier,
        "issued_at": "2026-01-01T00:00:00+00:00",
        "expires_at": None,
    }
    document = {
        "payload": payload,
        "signature": base64.b64encode(
            private_key.sign(canonical_payload(payload))
        ).decode("ascii"),
    }
    path.write_text(json.dumps(document), encoding="utf-8")
    return payload


def _manager(state_path, private_key, clock=lambda: 1_800_000_000.0):
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return LicenseManager(state_path, public_key, clock)


def test_trial_starts_once_and_expires_after_three_minutes(tmp_path, monkeypatch):
    private_key = Ed25519PrivateKey.generate()
    license_path = tmp_path / "license.json"
    state_path = tmp_path / "state.json"
    now = [1_800_000_000.0]
    _write_license(license_path, private_key)
    monkeypatch.setattr("yl_video_assistant.licensing.time.monotonic", lambda: now[0])

    manager = _manager(state_path, private_key, lambda: now[0])
    assert manager.activate(license_path) == TRIAL_SECONDS

    now[0] += 45
    assert manager.remaining_seconds() == TRIAL_SECONDS - 45

    restarted = _manager(state_path, private_key, lambda: now[0])
    assert restarted.activate(license_path) == TRIAL_SECONDS - 45

    now[0] += TRIAL_SECONDS
    expired = _manager(state_path, private_key, lambda: now[0])
    with pytest.raises(LicenseError, match="试用期已结束"):
        expired.activate(license_path)


def test_rejects_modified_license_signature(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    license_path = tmp_path / "license.json"
    payload = _write_license(license_path, private_key)
    payload["tier"] = "perpetual"
    license_path.write_text(
        json.dumps(
            {
                "payload": payload,
                "signature": base64.b64encode(b"invalid").decode("ascii"),
            }
        ),
        encoding="utf-8",
    )

    manager = _manager(tmp_path / "state.json", private_key)
    with pytest.raises(LicenseError, match="签名无效"):
        manager.activate(license_path)


def test_perpetual_license_has_no_runtime_limit(tmp_path, monkeypatch):
    private_key = Ed25519PrivateKey.generate()
    license_path = tmp_path / "license.json"
    _write_license(license_path, private_key, tier="perpetual")
    manager = _manager(tmp_path / "state.json", private_key)
    monkeypatch.setattr("yl_video_assistant.licensing.time.monotonic", lambda: 10.0)

    assert manager.activate(license_path) is None
    assert manager.remaining_seconds() is None

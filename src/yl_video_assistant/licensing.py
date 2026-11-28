from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any, Callable

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

TRIAL_SECONDS = 180


class LicenseError(Exception):
    """Raised when a license is invalid, missing, or expired."""


@dataclass(frozen=True)
class LicenseGrant:
    license_id: str
    tier: str


def canonical_payload(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def bundled_public_key() -> bytes:
    return files("yl_video_assistant").joinpath("license-public.pem").read_bytes()


class LicenseManager:
    def __init__(
        self,
        state_path: Path,
        public_key_pem: bytes | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._state_path = state_path
        self._clock = clock
        pem = public_key_pem if public_key_pem is not None else bundled_public_key()
        try:
            key = serialization.load_pem_public_key(pem)
        except (ValueError, TypeError) as error:
            raise LicenseError("应用内许可证公钥无效。") from error
        if not isinstance(key, Ed25519PublicKey):
            raise LicenseError("许可证公钥必须使用 Ed25519。")
        self._public_key = key
        self._grant: LicenseGrant | None = None
        self._deadline: float | None = None

    def activate(self, license_path: Path) -> int | None:
        grant = self._read_and_verify(license_path)
        if grant.tier == "perpetual":
            self._grant = grant
            self._deadline = None
            return None

        now = self._clock()
        state = self._read_trial_state(grant.license_id)
        if state is None:
            activated_at = now
            self._write_trial_state(grant.license_id, activated_at, now)
        else:
            activated_at, last_seen_at = state
            if now < last_seen_at - 60:
                raise LicenseError("检测到系统时间回拨，请校准系统时间后重试。")
            if now < activated_at:
                raise LicenseError("系统时间早于试用激活时间。")
            self._write_trial_state(grant.license_id, activated_at, now)

        remaining = max(0, TRIAL_SECONDS - int(now - activated_at))
        if remaining == 0:
            raise LicenseError("3 分钟试用期已结束。")
        self._grant = grant
        self._deadline = time.monotonic() + remaining
        return remaining

    def remaining_seconds(self) -> int | None:
        if self._grant is None:
            raise LicenseError("尚未激活许可证。")
        if self._grant.tier == "perpetual":
            return None
        assert self._deadline is not None
        remaining = max(0, int(self._deadline - time.monotonic()))
        if remaining == 0:
            raise LicenseError("3 分钟试用期已结束。")
        return remaining

    def _read_and_verify(self, license_path: Path) -> LicenseGrant:
        try:
            document = json.loads(license_path.read_text(encoding="utf-8"))
            payload = document["payload"]
            signature = base64.b64decode(document["signature"], validate=True)
        except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise LicenseError("许可证文件无法读取或格式无效。") from error

        if not isinstance(payload, dict) or payload.get("schema") != 1:
            raise LicenseError("许可证文件版本不受支持。")
        license_id = payload.get("license_id")
        tier = payload.get("tier")
        if (
            not isinstance(license_id, str)
            or not license_id
            or not isinstance(tier, str)
            or tier not in {"trial", "perpetual"}
        ):
            raise LicenseError("许可证内容无效。")
        if tier == "perpetual" and payload.get("expires_at") is not None:
            raise LicenseError("永久许可证包含无效的到期字段。")
        try:
            self._public_key.verify(signature, canonical_payload(payload))
        except InvalidSignature as error:
            raise LicenseError("许可证签名无效。") from error
        return LicenseGrant(license_id=license_id, tier=tier)

    def _read_trial_state(self, license_id: str) -> tuple[float, float] | None:
        try:
            state = json.loads(self._state_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise LicenseError("试用状态文件损坏，无法验证试用期限。") from error
        if not isinstance(state, dict) or state.get("license_id") != license_id:
            raise LicenseError("该设备上的试用许可证已使用。")
        try:
            return float(state["activated_at"]), float(state["last_seen_at"])
        except (KeyError, TypeError, ValueError) as error:
            raise LicenseError("试用状态文件格式无效。") from error

    def _write_trial_state(
        self,
        license_id: str,
        activated_at: float,
        last_seen_at: float,
    ) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self._state_path.with_suffix(".tmp")
        temporary_path.write_text(
            json.dumps(
                {
                    "license_id": license_id,
                    "activated_at": activated_at,
                    "last_seen_at": last_seen_at,
                }
            ),
            encoding="utf-8",
        )
        os.replace(temporary_path, self._state_path)

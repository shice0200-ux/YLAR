from __future__ import annotations

import argparse
import base64
import getpass
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from yl_video_assistant.licensing import canonical_payload


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _generate_keypair(args: argparse.Namespace) -> None:
    password = getpass.getpass("为签名私钥设置密码（至少 12 个字符）: ")
    if len(password) < 12:
        raise SystemExit("私钥密码至少需要 12 个字符。")
    key = Ed25519PrivateKey.generate()
    private_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(password.encode()),
    )
    public_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    args.private_key.parent.mkdir(parents=True, exist_ok=True)
    args.public_key.parent.mkdir(parents=True, exist_ok=True)
    args.private_key.write_bytes(private_pem)
    args.public_key.write_bytes(public_pem)
    try:
        args.private_key.chmod(0o600)
    except OSError:
        pass
    print(f"私钥已保存：{args.private_key}（请离线备份，绝不要随应用分发）")
    print(f"公钥已保存：{args.public_key}（构建应用时嵌入）")


def _issue_license(args: argparse.Namespace) -> None:
    password = getpass.getpass("签名私钥密码: ")
    try:
        private_key = serialization.load_pem_private_key(
            args.private_key.read_bytes(),
            password=password.encode(),
        )
    except (OSError, ValueError, TypeError) as error:
        raise SystemExit(f"无法读取私钥或密码不正确：{error}") from error
    if not isinstance(private_key, Ed25519PrivateKey):
        raise SystemExit("许可证仅支持 Ed25519 私钥。")

    payload = {
        "schema": 1,
        "license_id": str(uuid.uuid4()),
        "tier": args.tier,
        "issued_at": _utc_now(),
        "expires_at": None,
    }
    document = {
        "payload": payload,
        "signature": base64.b64encode(
            private_key.sign(canonical_payload(payload))
        ).decode("ascii"),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(document, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"{args.tier} 许可证已生成：{args.output}")
    if args.tier == "trial":
        print("该试用许可证在首次激活后有效 3 分钟。")


def main() -> None:
    parser = argparse.ArgumentParser(prog="yl-license-tool")
    commands = parser.add_subparsers(dest="command", required=True)

    keygen = commands.add_parser("keygen", help="生成发行方 Ed25519 密钥对")
    keygen.add_argument("--private-key", type=Path, required=True)
    keygen.add_argument("--public-key", type=Path, required=True)
    keygen.set_defaults(run=_generate_keypair)

    issue = commands.add_parser("issue", help="签发试用或永久许可证")
    issue.add_argument("--private-key", type=Path, required=True)
    issue.add_argument("--tier", choices=("trial", "perpetual"), required=True)
    issue.add_argument("--output", type=Path, required=True)
    issue.set_defaults(run=_issue_license)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()

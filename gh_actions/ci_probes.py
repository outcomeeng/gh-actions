"""CI hardened-container fallback probe runner and signed trial-manifest emitter.

Delegates sandbox launch validation/execution to ``plugin_build.sandbox`` and
Ed25519 manifest signing + cumulative attempt accounting to
``plugin_build.manifest_signing``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git_tree_sha(repo_root: Path, subtree: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", f"HEAD:{subtree}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    head = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return head.stdout.strip()


def run_probe_command(args: argparse.Namespace) -> int:
    from plugin_build.sandbox import (
        HardenedContainerBackend,
        SandboxLaunchSpec,
        SandboxMount,
        validate_image_digest,
        validate_launch_spec,
    )

    validate_image_digest(args.image)
    workspace = Path(args.workspace).resolve()
    output_path = Path(args.output).resolve()
    proxy_socket = Path(args.proxy_socket).resolve() if args.proxy_socket else None

    mounts = (
        SandboxMount(
            source=workspace,
            target=PurePosixPath("/probe/work"),
            read_only=True,
        ),
    )
    probe_cmd = tuple(args.probe_command) if args.probe_command else ("true",)
    spec = SandboxLaunchSpec(
        image=args.image,
        command=probe_cmd,
        mounts=mounts,
        proxy_socket=proxy_socket,
        network_mode="none",
        read_only_rootfs=True,
        drop_all_caps=True,
        no_new_privileges=True,
        timeout_sec=float(args.timeout_sec),
    )
    validate_launch_spec(spec)

    backend = HardenedContainerBackend()
    result = backend.run(spec)

    atif_digest = _sha256_bytes((result.stdout + result.stderr).encode("utf-8"))
    policy_digest = _sha256_bytes(
        json.dumps(
            {
                "backend": result.backend,
                "network_mode": spec.network_mode,
                "read_only_rootfs": spec.read_only_rootfs,
                "drop_all_caps": spec.drop_all_caps,
                "no_new_privileges": spec.no_new_privileges,
                "harness_uid": spec.harness_uid,
                "tool_uid": spec.tool_uid,
            },
            sort_keys=True,
        ).encode("utf-8")
    )
    canary_digest = _sha256_bytes(f"{args.commit}:{args.image}".encode("utf-8"))
    skill_tree_sha = _git_tree_sha(workspace, args.skill_subtree) if args.skill_subtree else args.commit
    harness_sha = _sha256_file(Path(sys.executable)) if Path(sys.executable).is_file() else _sha256_bytes(b"ci-harness")

    trial_status = "PASS" if result.exit_code == 0 else "FAIL"
    payload: dict[str, Any] = {
        "backend": result.backend,
        "exit_code": result.exit_code,
        "commit_sha": args.commit,
        "skill_subtree_tree_sha": skill_tree_sha,
        "sandbox_image_digest": args.image,
        "harness_binary_sha256s": {"ci-runner": harness_sha},
        "proxy_policy_sha256": policy_digest,
        "grader_commit_sha": args.grader_commit,
        "canary_bundle_digest": canary_digest,
        "atif_sha256s": {"probe-stdout": atif_digest},
        "full_batch_trial_ledger": [
            {
                "slice": "hardened-container-probe",
                "status": trial_status,
                "exit_code": result.exit_code,
            }
        ],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if result.exit_code != 0:
        sys.stderr.write(
            f"::error::Hardened container probe exited with code {result.exit_code}; failing closed.\n"
        )
        return result.exit_code
    return 0


def sign_manifest_command(args: argparse.Namespace) -> int:
    from plugin_build.manifest_signing import (
        AttemptKey,
        CumulativeAttemptLedger,
        TrustedKeyring,
        TrialManifestCompositeTuple,
        emit_signed_trial_manifest,
        generate_ed25519_keypair,
        verify_trial_manifest,
        write_trial_manifest,
    )

    raw_seed = os.environ.get("SPX_MANIFEST_SIGNING_KEY", "").strip()
    if len(raw_seed) != 64:
        sys.stderr.write(
            "::error::SPX_MANIFEST_SIGNING_KEY must be a 64-character lowercase hex Ed25519 seed.\n"
        )
        return 1
    try:
        seed_bytes = bytes.fromhex(raw_seed)
    except ValueError:
        sys.stderr.write(
            "::error::SPX_MANIFEST_SIGNING_KEY is not valid hexadecimal.\n"
        )
        return 1

    probe_data = json.loads(Path(args.probe_result).read_text(encoding="utf-8"))
    composite = TrialManifestCompositeTuple(
        commit_sha=str(probe_data["commit_sha"]),
        skill_subtree_tree_sha=str(probe_data["skill_subtree_tree_sha"]),
        sandbox_image_digest=str(probe_data["sandbox_image_digest"]),
        harness_binary_sha256s=dict(probe_data["harness_binary_sha256s"]),
        proxy_policy_sha256=str(probe_data["proxy_policy_sha256"]),
        grader_commit_sha=str(probe_data["grader_commit_sha"]),
        canary_bundle_digest=str(probe_data["canary_bundle_digest"]),
        full_batch_trial_ledger=tuple(probe_data["full_batch_trial_ledger"]),
        atif_sha256s=dict(probe_data["atif_sha256s"]),
    )
    keypair = generate_ed25519_keypair(args.key_id, seed=seed_bytes)
    manifest = emit_signed_trial_manifest(
        composite,
        keypair,
        runner_trust="trusted_runner",
    )
    manifest_path = Path(args.manifest_out).resolve()
    write_trial_manifest(manifest_path, manifest)

    keyring = TrustedKeyring({keypair.key_id: keypair.public_key})
    verify_trial_manifest(manifest.to_dict(), keyring=keyring)

    ledger = CumulativeAttemptLedger(Path(args.ledger_path).resolve())
    attempt_key = AttemptKey(repo=args.repo, pr=int(args.pr), head_sha=args.head_sha)
    trial_entries = probe_data["full_batch_trial_ledger"]
    failed_slices = sum(1 for item in trial_entries if item.get("status") != "PASS")
    status = "FAIL" if (failed_slices > 0 or int(probe_data.get("exit_code", 1)) != 0) else "PASS"
    failure_reason = None if status == "PASS" else f"probe_exit_{probe_data.get('exit_code', 1)}"
    ledger.append_attempt(
        attempt_key,
        output_dir=str(manifest_path.parent),
        status=status,
        slice_count=len(trial_entries),
        failed_slices=failed_slices,
        failure_reason=failure_reason,
    )
    records = ledger.verify_integrity()
    matching = [
        r for r in records if r.repo == attempt_key.repo and r.pr == attempt_key.pr and r.head_sha == attempt_key.head_sha
    ]
    summary = {
        "driveMode": "spx",
        "manifestPath": str(manifest_path),
        "manifestSha256": _sha256_file(manifest_path),
        "keyId": keypair.key_id,
        "repo": attempt_key.repo,
        "pr": attempt_key.pr,
        "headSha": attempt_key.head_sha,
        "totalAttempts": len(matching),
        "passedAttempts": sum(1 for r in matching if r.status == "PASS"),
        "failedAttempts": sum(1 for r in matching if r.status == "FAIL"),
    }
    sys.stdout.write(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gh_actions.ci_probes")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run-probe")
    p_run.add_argument("--image", required=True)
    p_run.add_argument("--workspace", required=True)
    p_run.add_argument("--commit", required=True)
    p_run.add_argument("--grader-commit", required=True)
    p_run.add_argument("--output", required=True)
    p_run.add_argument("--skill-subtree", default="")
    p_run.add_argument("--proxy-socket", default="")
    p_run.add_argument("--timeout-sec", default="300")
    p_run.add_argument("--probe-command", nargs="*", default=[])

    p_sign = sub.add_parser("sign-manifest")
    p_sign.add_argument("--probe-result", required=True)
    p_sign.add_argument("--manifest-out", required=True)
    p_sign.add_argument("--ledger-path", required=True)
    p_sign.add_argument("--repo", required=True)
    p_sign.add_argument("--pr", required=True, type=int)
    p_sign.add_argument("--head-sha", required=True)
    p_sign.add_argument("--key-id", default="ci-trusted-runner")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run-probe":
        return run_probe_command(args)
    if args.command == "sign-manifest":
        return sign_manifest_command(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""
Derives action_ref (action-ref-v1: JCS RFC 8785 + SHA-256) for a declared
OKX Agent Payments Protocol settlement (accepts-based x402, any scheme),
plus the additive params_digest/result_digest envelope.

Does NOT call OKX's API and does NOT sign or dispatch any payment. Takes
the 402 challenge entry and settlement result JSON the caller already has
(from its own `payment pay` call) and derives a recomputable identifier
for them.

Usage:
    python3 produce.py '<challenge_json>' '<result_json>' [--agent-id ID] [--timestamp TS]

<challenge_json> — the accepts[] entry actually used (scheme, network,
                    asset, payTo, amount, at minimum — per
                    skills/okx-agent-payments-protocol/SKILL.md Step A3
                    and references/accepts-schemes.md).
<result_json>    — the settlement result actually returned by
                    `payment pay --payment-id --yes` (status, scheme,
                    txHash, amount, payer per the scheme's read rules in
                    references/accepts-schemes.md's "Interpreting the
                    settlement result" table).
--agent-id       — caller-declared identity for the preimage. Defaults to
                    "unspecified-agent" if omitted (still produces a
                    valid, recomputable action_ref — the caller is
                    responsible for supplying a meaningful agent_id for
                    real use).
--timestamp      — RFC 3339 UTC, ms precision (e.g.
                    2026-08-20T21:30:00.000Z). Defaults to current UTC
                    time if omitted.

Prints the envelope JSON to stdout. Nothing is written to disk and nothing
is anchored — anchoring is a separate, explicit step (see the worked
example at giskard09/okx-agent-payments-action-ref-anchor for how, and
its PROVENANCE.md for what "anchored" does and does not mean).
"""
import argparse
import datetime
import hashlib
import json
import sys


def jcs(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, ensure_ascii=False)


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("challenge_json", help="accepts[] entry actually used, as a JSON string")
    ap.add_argument("result_json", help="settlement result actually returned, as a JSON string")
    ap.add_argument("--agent-id", default="unspecified-agent")
    ap.add_argument("--timestamp", default=None, help="RFC 3339 UTC ms precision; defaults to now")
    args = ap.parse_args()

    try:
        params = json.loads(args.challenge_json)
    except json.JSONDecodeError as e:
        sys.exit(f"challenge_json is not valid JSON: {e}")
    try:
        result = json.loads(args.result_json)
    except json.JSONDecodeError as e:
        sys.exit(f"result_json is not valid JSON: {e}")

    if "scheme" not in params:
        sys.exit("challenge_json must include scheme (per accepts-schemes.md)")

    timestamp = args.timestamp or datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%S.") + f"{datetime.datetime.now(datetime.timezone.utc).microsecond // 1000:03d}Z"

    # scope carries the scheme + network the settlement targets, when
    # declared — falls back to "unspecified" if either is missing.
    scheme = params.get("scheme", "unspecified")
    network = params.get("network", "unspecified")
    preimage = {
        "agent_id": args.agent_id,
        "action_type": "okx.agent_payments_protocol.payment.pay",
        "scope": f"okx:agent-payments-protocol:x402:{scheme}:network:{network}",
        "timestamp": timestamp,
    }
    jcs_payload = jcs(preimage)
    action_ref = sha256_hex(jcs_payload)

    params_digest = sha256_hex(jcs(params))
    result_digest = sha256_hex(jcs(result))

    envelope = {
        "packet_version": "1.0",
        "action_ref": action_ref,
        "hash_algo": "sha256",
        "preimage_format": "jcs-rfc8785-v1",
        "preimage": preimage,
        "capability": f"agent-payments-protocol.payment.pay.{scheme}",
        "params_digest": params_digest,
        "result_digest": result_digest,
        "anchor_ref_bytes32": "0x" + action_ref,
        "generated_at_utc": timestamp,
    }

    print(json.dumps(envelope, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

---
name: okx-agent-payments-action-ref-verify
description: |
  Derives and independently verifies action_ref — a deterministic,
  content-addressed identifier (SHA-256 of RFC 8785 JCS canonicalization,
  action-ref-v1 spec) — for a declared OKX Agent Payments Protocol
  payment request/result pair, and checks it against an on-chain anchor
  (AnchorRegistry, permissionless anchor(bytes32)) if one exists.
  Read-only, no signing, no payment dispatch. Use when an agent or a
  downstream party needs an externally checkable record of what a
  payment dispatch declared and reportedly settled, independent of the
  CLI/facilitator's own account — e.g. "give me a recomputable reference
  for this payment I just made" or "verify this action_ref against the
  anchor."
metadata:
  version: "0.1.0"
  author: giskard09
license: MIT
---

# OKX Agent Payments action_ref Verify

Derives `action_ref` for an OKX Agent Payments Protocol payment
request/result pair per [`action-ref-v1`](https://github.com/giskard09/argentum-core/blob/master/docs/spec/action-ref.md)
(SHA-256 of the RFC 8785 JCS canonicalization of 4 fields: `agent_id`,
`action_type`, `scope`, `timestamp`), and optionally verifies a claimed
anchor against `AnchorRegistry` — a permissionless `anchor(bytes32)`
contract deployed at the same CREATE2 address on Base, Arbitrum One, and
Ink (`0x49fEcA52bC634a9Ab773226D16619deC547794aa`).

## Why this exists

`references/accepts-schemes.md`'s own Security section draws a clear
architectural line: the TEE/local-key signing step "only **signs** —
settlement happens on-chain when the recipient / facilitator redeems the
authorization." On the primary success path, `payment pay --payment-id
--yes` reports `status: success` and `txHash` straight to the calling
agent — that report is the CLI/facilitator's own account of what
happened. This skill does not close that boundary either — it answers a
narrower, adjacent question: given a declared request (the `accepts[]`
challenge entry actually used) and its result (the settlement outcome
actually returned), can any third party — not just the facilitator, not
just OKX — recompute a content-addressed identifier for that exact pair
and confirm an independent, operator-external timestamp of when (if
ever) it was anchored on a public chain? That's orthogonal to whether the
settlement was accurately reported, and this skill makes no claim to
close that gap — only the separate one of externally-checkable
record-keeping for a single payment dispatch.

## Use Cases

### 1. Derive a recomputable reference after a payment dispatch

**When to use**: after `payment pay --payment-id --yes` (see
[`skills/okx-agent-payments-protocol/SKILL.md`](../okx-agent-payments-protocol/SKILL.md))
returns a settled receipt, derive an `action_ref` from the declared
challenge/result so any third party can independently confirm what was
requested and what came back.

### 2. Verify a claimed anchor

**When to use**: given an `action_ref` and a claimed anchor tx, confirm
the `Anchored(bytes32,address,uint256)` event exists on-chain for that
exact ref — without trusting the party that claims it.

## How it works

1. Build the 4-field preimage: `agent_id` (caller-declared), `action_type`
   (`okx.agent_payments_protocol.payment.pay`), `scope` (scheme +
   network), `timestamp` (RFC 3339 UTC, ms precision).
2. `action_ref = SHA256(JCS(preimage))`.
3. Also hash the full declared challenge (`params` — the `accepts[]`
   entry actually used: scheme, network, asset, payTo, amount) and
   result (`result` — the settlement outcome per
   `references/accepts-schemes.md`'s "Interpreting the settlement
   result" table: status, scheme, txHash, amount, payer) as an additive
   envelope (`params_digest`, `result_digest`) — these do not enter
   `action_ref` itself, they travel alongside it as independently
   recomputable context.
4. If an anchor is claimed, query `eth_getLogs` on the target chain for
   `AnchorRegistry`'s `Anchored` event with `topics[1] == action_ref`.

```bash
# 1. derive action_ref + envelope from a challenge/result you actually have
python3 scripts/produce.py '<challenge_json>' '<result_json>' \
  --agent-id "<your-agent-id>" --timestamp "<RFC3339-UTC-ms>"

# 2. check a claimed anchor against the chain (a block hint is required —
#    public RPC rejects an unbounded eth_getLogs scan)
python3 scripts/verify_anchor.py <action_ref> --chain base --near-block <N>
```

Both scripts are read-only, stdlib-only Python, and neither calls OKX's
API — `produce.py` takes JSON you already have; `verify_anchor.py`
queries public chain RPC directly.

## Worked example

A full, independently-reproducible instance — derivation, envelope, and a
real on-chain anchor on Base mainnet — is published at
[`giskard09/okx-agent-payments-action-ref-anchor`](https://github.com/giskard09/okx-agent-payments-action-ref-anchor).
It is explicitly a **synthetic** worked example (see that repo's
`PROVENANCE.md`): no real OKX-hosted 402 resource, no real facilitator,
no real on-chain settlement. Read it before using this skill against a
real payment.

## Scope and limits

- Read-only. No signing, no payment dispatch, no wallet interaction.
- Does not evaluate whether a payment's parameters are safe, favorable,
  or advisable — only whether a declared request/result pair is
  recomputable and (optionally) anchored.
- Does not require any change to OKX's Agent Payments Protocol API or
  OKX's participation. The anchor is written by whoever chooses to
  anchor it — the facilitator, the agent's operator, or a third party —
  using the permissionless `AnchorRegistry` contract.

## License

MIT.

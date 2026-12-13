"""
Experiment E3/B5 - ledger storage per notarisation, derived from the transaction format.

The on-disk growth of a Besu node measured during the benchmark is dominated by RocksDB
compaction and empty blocks (E3_besu_qbft.json, B5_storage), so the manuscript reports storage
from the exact size of the notarisation transaction instead. This script reproduces those numbers
without a running network:

  * call data  : Solidity ABI encoding of
                 recordBatch(string reactorId, uint64 startTime, uint64 endTime, bytes32 dataHash, uint32 rows)
                 with reactorId = "SMR-001" (as in bench.mjs and the backend);
  * transaction: RLP encoding of the signed legacy (type-0) transaction sent by bench.mjs
                 (gasPrice 0, gasLimit 300000, chainId 1337 -> EIP-155 v = 2709), with 32-byte r and s
                 (the maximum; a leading zero byte shortens a signature by one byte in ~1/128 of cases);
  * state      : storage slots written by TelemetryNotary.recordBatch (struct Batch packs into 4 slots:
                 hash | startTime+endTime+rows | signer | reactorId as a short string).

Output: results/E3_storage_estimate.json
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "results"
SECONDS_PER_YEAR = 365 * 24 * 3600


def abi_calldata_len(reactor_id: str) -> int:
    selector = 4
    head = 5 * 32                                   # offset(string), uint64, uint64, bytes32, uint32
    s = len(reactor_id.encode())
    tail = 32 + 32 * ((s + 31) // 32)               # string length word + padded content
    return selector + head + tail


def rlp_len_bytes(payload_len: int) -> int:
    """Length of an RLP string item with the given payload length (payload > 1 byte or >= 0x80)."""
    if payload_len <= 55:
        return 1 + payload_len
    n = (payload_len.bit_length() + 7) // 8
    return 1 + n + payload_len


def rlp_int_len(x: int) -> int:
    if x == 0:
        return 1                                    # 0x80
    b = (x.bit_length() + 7) // 8
    return 1 if (b == 1 and x < 0x80) else 1 + b


def signed_legacy_tx_len(calldata_len: int, nonce: int, gas_limit=300_000, gas_price=0, chain_id=1337,
                         r_len=32, s_len=32) -> int:
    v = chain_id * 2 + 35 + 1                        # EIP-155, worst case parity
    items = (rlp_int_len(nonce) + rlp_int_len(gas_price) + rlp_int_len(gas_limit)
             + rlp_len_bytes(20)                    # to
             + rlp_int_len(0)                       # value
             + rlp_len_bytes(calldata_len)
             + rlp_int_len(v) + rlp_len_bytes(r_len) + rlp_len_bytes(s_len))
    return rlp_len_bytes(items)                     # list header has the same length rule


def main():
    reactor_id = "SMR-001"
    cd = abi_calldata_len(reactor_id)
    # nonce range of a long-running notariser: 1 byte (<128), 2-3 bytes thereafter
    tx_sizes = {f"nonce_{n}": signed_legacy_tx_len(cd, n) for n in (1, 200, 70_000, 20_000_000)}
    tx_typ = signed_legacy_tx_len(cd, 70_000)
    state_slots = 4
    state_bytes = 32 * state_slots
    per_year = {}
    for window in (1, 10, 60, 600, 3600):
        n = SECONDS_PER_YEAR / window
        per_year[f"window_{window}s"] = dict(batches_per_year=n, tx_GB=n * tx_typ / 1e9, state_GB=n * state_bytes / 1e9)
    res = dict(reactor_id=reactor_id, calldata_bytes=cd, signed_tx_bytes_typical=tx_typ, signed_tx_bytes_by_nonce=tx_sizes,
               state_slots_per_batch=state_slots, state_bytes_per_batch=state_bytes, per_module_year=per_year,
               note="Excludes block headers, receipts, logs and indices; legacy tx as sent by bench.mjs.")
    (OUT / "E3_storage_estimate.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()

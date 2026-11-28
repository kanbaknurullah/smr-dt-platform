# SMR Digital Twin Platform

Governance-oriented digital twin for small modular reactors (SMRs). It combines:

- a lumped-parameter (0D) primary-system model,
- hybrid anomaly detection and Bayesian structural time-series (BSTS) early warning,
- notarisation of telemetry batches and risk events on a permissioned blockchain.

This repository accompanies the manuscript *"A governance-oriented digital twin for small modular reactors: calibrated probabilistic early warning with blockchain-anchored telemetry provenance"*.

> The code of the first submission (older analysis scripts and datasets) is kept on the
> [`first-attempt`](../../tree/first-attempt) branch for reference. It is superseded by `experiments_v2/` and should not be used to reproduce results.

## Repository layout

| Folder | Content |
|---|---|
| `experiments_v2/` | **Reproducible evaluation for the manuscript**: 0D model and scenarios, early-warning and anomaly-detection experiments, Hyperledger Besu QBFT benchmark, figures and result files. See [`experiments_v2/README.md`](experiments_v2/README.md). |
| `simulation/` | Live digital-twin simulator (same 0D energy balance) streaming 1 Hz telemetry over WebSocket |
| `backend/` | Node/TypeScript service: telemetry ingest, monitoring, 10 s batching, SHA-256 digests and on-chain notarisation |
| `blockchain/` | Solidity smart contracts (TelemetryNotary, AnomalyGuardian, ComplianceRegistry, IdentityRegistry, Supplier/Part/Waste registries) and Hardhat deployment scripts |
| `frontend/` | React dashboard (telemetry, AI, blockchain, compliance, supply-chain and waste views) |

## Reproducing the manuscript results

```bash
cd experiments_v2
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cd src && python run_prognostics.py && python run_anomaly.py && python make_figures.py && python make_diagrams.py
```

The ledger benchmark (Docker) is described in [`experiments_v2/README.md`](experiments_v2/README.md).

## Running the platform locally (demo)

Prerequisites: Node 20+, Python 3.10+. Each step runs in its own terminal.

```bash
# 1. local chain (Hardhat, chain id 31337) and contracts
cd blockchain && npm ci
npx hardhat node                                          # keep running
npx hardhat run scripts/deploy.ts --network localhost     # in a second terminal, on a fresh node

# 2. backend on :8080 — needs an account to send transactions.
#    For the local demo use Hardhat's public test account #0 (printed by `hardhat node`).
cd backend && npm ci
CHAIN_RPC=http://127.0.0.1:8545 NOTARY_ADDRESS=0x5FbDB2315678afecb367f032d93F642f64180aa3 \
PRIVATE_KEY=<hardhat account #0 key> npm run dev

# 3. simulator (connects to ws://localhost:8080/ingest; override with BACKEND_WS).
#    Optional short demo cycle: 2 min nominal, 10 min loss-of-flow ramp, 20 min cycle.
cd simulation && pip install -r requirements.txt
SIM_CYCLE_S=1200 SIM_ONSET_S=120 SIM_RAMP_S=600 python main.py

# 4. dashboard on :5173 (targets http://localhost:8080 unless VITE_BACKEND_URL is set)
cd frontend && npm ci && npm run dev
```

The backend expects the contracts at the addresses a fresh Hardhat node assigns when
`scripts/deploy.ts` is the first deployment, as listed in `backend/src/chain.ts`.

What the dashboard covers:
- live telemetry and an anomaly monitor (alert after 5 s above score 4);
- 10 s telemetry batches notarised on-chain, each verifiable against the on-chain digest;
- compliance rules run on the latest batch, with outcomes recorded on-chain;
- supplier approval, part registration and installation (specification hash check);
- waste custody (create → store → transit → process → dispose, forward-only);
- grid set-point proposal and finalisation.

`.env` files are not tracked. Never commit private keys; the Hardhat test keys are public and must only be used on a local chain.

Public-testnet transactions of the deployed prototype:
[Sepolia, TelemetryNotary `0xa65Dbf8C76FeADDD299C2389370C90068282177D`](https://sepolia.etherscan.io/address/0xa65Dbf8C76FeADDD299C2389370C90068282177D).

## License

MIT, see [`LICENSE`](LICENSE).

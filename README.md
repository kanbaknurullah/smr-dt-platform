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

## Running the platform locally

Prerequisites: Node 20+, Python 3.10+.

```bash
# 1. contracts (optional: local Hardhat network)
cd blockchain && npm install && npx hardhat compile

# 2. backend (listens on PORT, default 8080; set CHAIN_RPC, NOTARY_ADDRESS, PRIVATE_KEY in backend/.env to notarise)
cd backend && npm install && npm run dev

# 3. simulator (connects to ws://localhost:8080/ingest; override with BACKEND_WS)
cd simulation && pip install -r requirements.txt && python main.py

# 4. dashboard (set VITE_BACKEND_URL=http://localhost:8080 in frontend/.env)
cd frontend && npm install && npm run dev
```

`.env` files are not tracked. Never commit private keys.

Public-testnet transactions of the deployed prototype:
[Sepolia, TelemetryNotary `0xa65Dbf8C76FeADDD299C2389370C90068282177D`](https://sepolia.etherscan.io/address/0xa65Dbf8C76FeADDD299C2389370C90068282177D).

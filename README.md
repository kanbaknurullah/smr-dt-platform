# SMR Digital Twin Platform (Free-Tier MVP)

End-to-end MVP that matches a 5-layer architecture:
1) Digital Twin & Simulation
2) Data & AI
3) Blockchain (notarization)
4) Cybersecurity (signatures + audit trails — simplified for MVP)
5) Interfaces (Web UI + Auditor views)

## Quick start (local, everything)

Prereqs: Node 18+, pnpm or npm, Python 3.10+, Git.

### Backend
```bash
cd backend
pnpm i   # or: npm i
pnpm dev # or: npm run dev
# runs on http://localhost:4000 (HTTP) and Socket.IO on the same port

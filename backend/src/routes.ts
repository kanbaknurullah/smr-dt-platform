import { Router, Request, Response } from "express";
import crypto from "crypto";
import { batches, telemetryRing } from "./storage.js";
import { recomputeHash } from "./notarizer.js";
import { ethers } from "ethers";
import { getContracts, signer, provider } from "./chain.js";
import { blockchainMetrics } from "./metricsStore.js";

const r = Router();

// ---------------------------------------------------------------------------
// helpers
// ---------------------------------------------------------------------------

/** Human-readable id -> bytes32. Short names are stored readably (and can be
 *  decoded back for display); longer ones are hashed. A 0x-prefixed 32-byte
 *  hex value is used as is. */
function toId(input: unknown): string {
  const s = String(input ?? "").trim();
  if (!s) throw new HttpError(400, "an identifier is required");
  if (/^0x[0-9a-fA-F]{64}$/.test(s)) return s;
  if (ethers.toUtf8Bytes(s).length <= 31) return ethers.encodeBytes32String(s);
  return ethers.id(s);
}

function fromId(b32: string): string {
  try {
    return ethers.decodeBytes32String(b32);
  } catch {
    return b32;
  }
}

class HttpError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** Revert reason or a short message from an ethers error. */
function reason(err: any): string {
  return (
    err?.reason ||
    err?.info?.error?.message ||
    err?.shortMessage ||
    err?.message ||
    "transaction failed"
  );
}

/** Wrap an async handler: JSON errors with a useful message, never an unhandled rejection. */
const handle =
  (fn: (req: Request, res: Response) => Promise<any>) =>
  async (req: Request, res: Response) => {
    try {
      await fn(req, res);
    } catch (err: any) {
      const status = err instanceof HttpError ? err.status : err?.code === "CALL_EXCEPTION" ? 400 : 500;
      console.error(`${req.method} ${req.path}:`, reason(err));
      res.status(status).json({ ok: false, error: reason(err) });
    }
  };

/** Send a contract transaction and wait for it to be mined. */
async function sendTx(p: Promise<ethers.ContractTransactionResponse>) {
  const tx = await p;
  const rc = await tx.wait();
  return { tx: tx.hash, block: rc?.blockNumber };
}

const operatorAddress = () => signer.getAddress();

// ---------------------------------------------------------------------------
// telemetry batches and verification
// ---------------------------------------------------------------------------

r.get("/blockchain", (_req, res) => {
  res.json(blockchainMetrics);
});

r.get("/batches", (_req, res) => {
  res.json(batches.slice(-50).reverse());
});

/** Recompute a batch digest from the archive and compare it with the local
 *  record and with the digest stored on-chain. */
r.get(
  "/verify",
  handle(async (req, res) => {
    const start = Number(req.query.start);
    const end = Number(req.query.end);
    if (!start || !end) throw new HttpError(400, "start/end required (epoch seconds)");
    const b = batches.find((x) => x.start === start && x.end === end);
    if (!b) throw new HttpError(404, "batch not found");
    const computed = recomputeHash(b.firstTs ?? start, b.lastTs ?? end);
    const { notary } = getContracts();
    const key = ethers.solidityPackedKeccak256(["string", "uint64", "uint64"], ["SMR-001", start, end]);
    const onchain = await notary.batches(key);
    const onchainHash = String(onchain.hash).replace(/^0x/, "");
    res.json({
      computed,
      stored: b.hash,
      onchain: onchainHash,
      match: computed === b.hash && computed === onchainHash,
      txId: b.txId,
    });
  })
);

r.get(
  "/accounts",
  handle(async (_req, res) => {
    res.json({ operator: await operatorAddress() });
  })
);

r.post(
  "/identity/grant",
  handle(async (req, res) => {
    const { address, role } = req.body; // role 1..4
    if (!ethers.isAddress(address)) throw new HttpError(400, "invalid address");
    const { id } = getContracts();
    res.json({ ok: true, ...(await sendTx(id.grant(address, Number(role)))) });
  })
);

r.post(
  "/startup",
  handle(async (_req, res) => {
    const bootHash = "0x" + crypto.createHash("sha256").update(Date.now().toString()).digest("hex");
    const { start } = getContracts();
    res.json({ ok: true, bootHash, ...(await sendTx(start.record(bootHash))) });
  })
);

// ---------------------------------------------------------------------------
// compliance: rules evaluated on the records of a notarised batch
// ---------------------------------------------------------------------------

const LIMITS = { tripTempC: 320, maxPressureMPa: 15.5, minFlowKgS: 0.85 * 770 };

r.post(
  "/compliance/run",
  handle(async (req, res) => {
    const b = req.body?.batchKey
      ? batches.find((x) => x.key === req.body.batchKey)
      : batches.filter((x) => x.txId).slice(-1)[0];
    if (!b) throw new HttpError(404, "no notarised batch yet; wait a few seconds");
    const rows = telemetryRing.filter((t) => t.ts >= (b.firstTs ?? b.start) && t.ts <= (b.lastTs ?? b.end));
    if (!rows.length) throw new HttpError(409, "batch records are no longer in the archive");
    const maxT = Math.max(...rows.map((t) => t.signals.core_outlet_temp_C));
    const maxP = Math.max(...rows.map((t) => t.signals.primary_pressure_MPa));
    const minF = Math.min(...rows.map((t) => t.signals.primary_flow_kg_s));
    const rules = [
      { rule: "TEMP_BELOW_TRIP", pass: maxT < LIMITS.tripTempC, note: `max outlet temp ${maxT.toFixed(2)} C (limit ${LIMITS.tripTempC})` },
      { rule: "PRESSURE_IN_BAND", pass: maxP <= LIMITS.maxPressureMPa, note: `max pressure ${maxP.toFixed(3)} MPa (limit ${LIMITS.maxPressureMPa})` },
      { rule: "FLOW_ABOVE_MIN", pass: minF >= LIMITS.minFlowKgS, note: `min flow ${minF.toFixed(1)} kg/s (limit ${LIMITS.minFlowKgS.toFixed(1)})` },
    ];
    const key = "0x" + b.hash;
    const { comp } = getContracts();
    const results = [];
    for (const rr of rules) {
      results.push({ ...rr, ...(await sendTx(comp.record(key, rr.rule, rr.pass, rr.note))) });
    }
    res.json({ ok: true, batch: { key: b.key, hash: b.hash, rows: rows.length, tx: b.txId }, results });
  })
);

r.get(
  "/compliance/:hash",
  handle(async (req, res) => {
    const { comp } = getContracts();
    const h = String(req.params.hash);
    const findings = await comp.getFindings(h.startsWith("0x") ? h : "0x" + h);
    res.json(findings.map((f: any) => ({ ts: Number(f.ts), rule: f.rule, pass: f.pass, note: f.note })));
  })
);

// ---------------------------------------------------------------------------
// grid coordination: propose -> finalize
// ---------------------------------------------------------------------------

r.post(
  "/grid/propose",
  handle(async (req, res) => {
    const { plantId, mw } = req.body;
    const { grid } = getContracts();
    res.json({ ok: true, ...(await sendTx(grid.propose(toId(plantId), Math.round(Number(mw))))) });
  })
);

r.post(
  "/grid/finalize",
  handle(async (req, res) => {
    const { plantId, mw } = req.body;
    const { grid } = getContracts();
    res.json({ ok: true, ...(await sendTx(grid.finalize(toId(plantId), Math.round(Number(mw))))) });
  })
);

r.get(
  "/grid/:plantId",
  handle(async (req, res) => {
    const { grid } = getContracts();
    const id = toId(req.params.plantId);
    const [proposal, open, final] = await Promise.all([
      grid.latestProposal(id),
      grid.hasOpenProposal(id),
      grid.finalSetpoints(id),
    ]);
    res.json({ plantId: req.params.plantId, openProposal: open ? Number(proposal) : null, finalSetpoint: Number(final) });
  })
);

// ---------------------------------------------------------------------------
// supply chain: approve supplier -> register part -> install part
// ---------------------------------------------------------------------------

r.post(
  "/supplier/approve",
  handle(async (req, res) => {
    const supplier = req.body?.supplier || (await operatorAddress());
    if (!ethers.isAddress(supplier)) throw new HttpError(400, "invalid supplier address");
    const ok = req.body?.ok !== false;
    const { sup } = getContracts();
    res.json({ ok: true, supplier, approved: ok, ...(await sendTx(sup.setSupplier(supplier, ok))) });
  })
);

r.get(
  "/supplier/:address",
  handle(async (req, res) => {
    if (!ethers.isAddress(req.params.address)) throw new HttpError(400, "invalid address");
    const { sup } = getContracts();
    res.json({ supplier: req.params.address, approved: await sup.approved(req.params.address) });
  })
);

// Parts are registered by the backend's account, which acts as the supplier in
// this single-account demo; it must therefore be approved first.
r.post(
  "/part/register",
  handle(async (req, res) => {
    const { partId, spec } = req.body;
    if (!spec) throw new HttpError(400, "a specification is required");
    const { part } = getContracts();
    res.json({ ok: true, ...(await sendTx(part.register(toId(partId), ethers.id(String(spec))))) });
  })
);

r.post(
  "/part/install",
  handle(async (req, res) => {
    const { partId, assetId, spec } = req.body;
    if (!spec) throw new HttpError(400, "the specification to check against is required");
    const { part } = getContracts();
    res.json({ ok: true, ...(await sendTx(part.install(toId(partId), toId(assetId), ethers.id(String(spec))))) });
  })
);

r.get(
  "/parts",
  handle(async (_req, res) => {
    const { part } = getContracts();
    const regs = await part.queryFilter(part.filters.PartRegistered(), 0);
    const inst = await part.queryFilter(part.filters.PartInstalled(), 0);
    const installedAt = new Map(inst.map((e: any) => [e.args.partId, fromId(e.args.atAsset)]));
    res.json(
      regs.map((e: any) => ({
        partId: fromId(e.args.partId),
        supplier: e.args.supplier,
        installed: installedAt.has(e.args.partId),
        asset: installedAt.get(e.args.partId) ?? null,
      }))
    );
  })
);

// ---------------------------------------------------------------------------
// radioactive-waste custody
// ---------------------------------------------------------------------------

const WASTE_STATES = ["Created", "Stored", "InTransit", "AtProcessor", "Disposed"];

r.post(
  "/waste/create",
  handle(async (req, res) => {
    const { id, meta } = req.body;
    const { waste } = getContracts();
    res.json({ ok: true, ...(await sendTx(waste.create(toId(id), String(meta ?? "")))) });
  })
);

r.post(
  "/waste/state",
  handle(async (req, res) => {
    const { id, state } = req.body; // 1..4
    const st = Number(state);
    if (!(st >= 0 && st < WASTE_STATES.length)) throw new HttpError(400, "invalid state");
    const { waste } = getContracts();
    res.json({ ok: true, state: WASTE_STATES[st], ...(await sendTx(waste.setState(toId(id), st))) });
  })
);

r.get(
  "/waste",
  handle(async (_req, res) => {
    const { waste } = getContracts();
    const n = Number(await waste.count());
    const out = [];
    for (let i = 0; i < n; i++) {
      const id = await waste.ids(i);
      const w = await waste.wastes(id);
      out.push({ id: fromId(id), meta: w.meta, state: WASTE_STATES[Number(w.state)], stateIndex: Number(w.state) });
    }
    res.json(out);
  })
);

// ---------------------------------------------------------------------------
// on-chain envelope breaches (AnomalyGuardian)
// ---------------------------------------------------------------------------

r.get(
  "/guardian/breaches",
  handle(async (_req, res) => {
    const { guard } = getContracts();
    const latest = await provider.getBlockNumber();
    const ev = await guard.queryFilter(guard.filters.ThresholdBreached(), Math.max(0, latest - 5000));
    res.json(
      ev.slice(-20).reverse().map((e: any) => ({ metric: e.args.metric, value: Number(e.args.value), ts: Number(e.args.ts), block: e.blockNumber }))
    );
  })
);

export default r;

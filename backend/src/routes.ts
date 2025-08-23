import { Router } from "express";
import { batches } from "./storage";
import { recomputeHash } from "./notarizer";

const r = Router();

// List batches
r.get("/batches", (_req, res) => {
  res.json(batches.slice(-50).reverse());
});

// Verify a batch
r.get("/verify", (req, res) => {
  const start = Number(req.query.start);
  const end = Number(req.query.end);
  if (!start || !end) return res.status(400).json({ error: "start/end required (epoch seconds)" });
  const h = recomputeHash(start, end);
  const b = batches.find(b => b.start === start && b.end === end);
  if (!b) return res.status(404).json({ error: "batch not found" });
  res.json({ computed: h, stored: b.hash, match: h === b.hash, txId: b.txId });
});

export default r;

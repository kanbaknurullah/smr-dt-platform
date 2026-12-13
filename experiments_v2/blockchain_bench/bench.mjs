// Experiment E3 - telemetry notarisation on a local permissioned Hyperledger Besu QBFT network
// (4 validators, Docker). Uses the same TelemetryNotary contract and the same SHA-256 batch
// digest as the deployed backend (backend/src/notarizer.ts).
//
//   node bench.mjs              (network must be running: docker compose up -d)
//
// Confirmation time is measured with a 50 ms block watcher (time at which the transaction is
// first seen in an imported block on the RPC node), not with ethers' default 4 s polling.
import fs from "fs";
import path from "path";
import crypto from "crypto";
import { execSync } from "child_process";
import { createRequire } from "module";

const require = createRequire(path.resolve("../../backend/package.json"));
const { ethers } = require("ethers");

const RPC = process.env.RPC || "http://127.0.0.1:8545";
const OUT = path.resolve("../results");
const bench = JSON.parse(fs.readFileSync("bench_account.json"));
const artifact = JSON.parse(fs.readFileSync(
  "../../blockchain/artifacts/contracts/TelemetryNotary.sol/TelemetryNotary.json"));

const provider = new ethers.JsonRpcProvider(RPC, undefined, { staticNetwork: true, batchMaxCount: 1 });
const wallet = new ethers.Wallet(bench.privateKey, provider);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const now = () => performance.now();

// ---------------------------------------------------------------- block watcher
const seen = new Map();          // txHash -> {t, block}
let lastBlock = -1;
let watching = true;
async function watcher() {
  lastBlock = await provider.getBlockNumber();
  while (watching) {
    try {
      const bn = await provider.getBlockNumber();
      for (let b = lastBlock + 1; b <= bn; b++) {
        const blk = await provider.getBlock(b);
        const t = now();
        for (const h of blk.transactions) if (!seen.has(h)) seen.set(h, { t, block: b, ts: blk.timestamp });
        lastBlock = b;
      }
    } catch (e) { /* node may be down during fault test */ }
    await sleep(50);
  }
}
async function waitSeen(hash, timeoutMs = 120000) {
  const t0 = now();
  while (!seen.has(hash)) {
    if (now() - t0 > timeoutMs) return null;
    await sleep(10);
  }
  return seen.get(hash);
}

// ---------------------------------------------------------------- telemetry + hashing
let simT = 1_700_000_000;
function telemetryRows(n) {
  const rows = [];
  for (let i = 0; i < n; i++) {
    simT += 1;
    rows.push({ ts: simT, reactor_id: "SMR-001", signals: {
      core_outlet_temp_C: +(305 + Math.random() - 0.5).toFixed(2),
      primary_pressure_MPa: +(15 + (Math.random() - 0.5) * 0.04).toFixed(3),
      primary_flow_kg_s: +(770 + (Math.random() - 0.5) * 15).toFixed(2),
      neutron_flux_proxy: +(0.8 + (Math.random() - 0.5) * 0.02).toFixed(3),
      power_MWth: +(160 + (Math.random() - 0.5)).toFixed(2) }, anomaly_score: 0 });
  }
  return rows;
}
const sha256Hex = (obj) => crypto.createHash("sha256").update(JSON.stringify(obj)).digest("hex");

// ---------------------------------------------------------------- tx helpers
let contract, iface, nonce, chainId;
async function sendBatch(rows) {
  const start = rows[0].ts, end = rows[rows.length - 1].ts;
  const hash = "0x" + sha256Hex(rows);
  const data = iface.encodeFunctionData("recordBatch", ["SMR-001", start, end, hash, rows.length]);
  const tx = { to: contract.target, data, nonce: nonce++, gasLimit: 300000, gasPrice: 0, chainId, type: 0 };
  const t0 = now();
  const signed = await wallet.signTransaction(tx);
  const txHash = await provider.send("eth_sendRawTransaction", [signed]);
  const t1 = now();
  return { txHash, t0, t1, start, end, hash, rows };
}

function stats(a) {
  const s = [...a].sort((x, y) => x - y);
  // standard sample quantile with linear interpolation (Hyndman-Fan type 7, NumPy default). Results
  // published with release v1.0.1 used the nearest-rank rule; for B1 both give 2.06 s / 2.13 s.
  const q = (p) => { const h = p * (s.length - 1), lo = Math.floor(h), hi = Math.min(s.length - 1, lo + 1);
    return s[lo] + (h - lo) * (s[hi] - s[lo]); };
  const mean = s.reduce((x, y) => x + y, 0) / s.length;
  const sd = Math.sqrt(s.reduce((x, y) => x + (y - mean) ** 2, 0) / Math.max(1, s.length - 1));
  return { n: s.length, mean, sd, min: s[0], p50: q(0.5), p95: q(0.95), p99: q(0.99), max: s[s.length - 1] };
}
const du = (p) => Number(execSync(`du -sk ${p}`).toString().split(/\s/)[0]) * 1024;

// ---------------------------------------------------------------- experiments
async function sequential(n, label, rowsPerBatch = 10) {
  const rec = [];
  for (let i = 0; i < n; i++) {
    const s = await sendBatch(telemetryRows(rowsPerBatch));
    const obs = await waitSeen(s.txHash, 60000);
    if (!obs) { rec.push({ label, ok: false }); continue; }
    const rc = await provider.getTransactionReceipt(s.txHash);
    rec.push({ label, ok: rc.status === 1, submit_ms: s.t1 - s.t0, confirm_ms: obs.t - s.t1,
               total_ms: obs.t - s.t0, gas: Number(rc.gasUsed), block: obs.block, rows: rowsPerBatch,
               key: ethers.solidityPackedKeccak256(["string", "uint64", "uint64"], ["SMR-001", s.start, s.end]),
               dataHash: s.hash, rowsData: s.rows });
  }
  return rec;
}

async function loadTest(rate, seconds) {
  const sent = [];
  const tStart = now();
  const total = Math.round(rate * seconds);
  for (let i = 0; i < total; i++) {
    const target = tStart + (i * 1000) / rate;
    const d = target - now();
    if (d > 0) await sleep(d);
    sendBatch(telemetryRows(10)).then((s) => sent.push(s)).catch((e) => sent.push({ err: String(e) }));
  }
  while (sent.length < total) await sleep(20);
  const ok = sent.filter((s) => !s.err);
  const obs = await Promise.all(ok.map((s) => waitSeen(s.txHash, 180000)));
  const lat = [], conf = [];
  ok.forEach((s, i) => { if (obs[i]) { lat.push(obs[i].t - s.t0); conf.push(obs[i].t); } });
  const span = (Math.max(...conf) - tStart) / 1000;
  return { offered_tps: rate, sent: total, send_errors: sent.length - ok.length, confirmed: lat.length,
           achieved_tps: lat.length / span, latency_ms: stats(lat) };
}

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  chainId = (await provider.getNetwork()).chainId;
  watcher();
  // deploy
  const factory = new ethers.ContractFactory(artifact.abi, artifact.bytecode, wallet);
  const c = await factory.deploy({ gasPrice: 0 });
  await c.waitForDeployment();
  contract = c; iface = c.interface;
  nonce = await provider.getTransactionCount(wallet.address, "pending");
  const info = { rpc: RPC, contract: c.target, validators: 4, consensus: "QBFT", block_period_s: 2,
                 besu: "24.10.0", host: execSync("sysctl -n machdep.cpu.brand_string").toString().trim() };
  console.log("deployed", info);

  // B1 sequential latency, all validators up (same one-in-flight protocol as the Sepolia runs)
  const storage0 = du("data/node1");
  const b1 = await sequential(200, "4/4 validators");
  const b1ok = b1.filter((r) => r.ok);
  const res = { info, B1_sequential: {
    submit_ms: stats(b1ok.map((r) => r.submit_ms)), confirm_ms: stats(b1ok.map((r) => r.confirm_ms)),
    total_ms: stats(b1ok.map((r) => r.total_ms)), gas: stats(b1ok.map((r) => r.gas)), success: b1ok.length / b1.length } };
  console.log("B1", JSON.stringify(res.B1_sequential.total_ms));

  // B6 integrity: read back on-chain digest, verify untouched and single-field-tampered batches
  let match = 0, detected = 0, checked = 0;
  for (const r of b1ok.slice(0, 100)) {
    const onchain = await c.batches(r.key);
    const h0 = "0x" + sha256Hex(r.rowsData);
    if (h0 === onchain.hash) match++;
    const tampered = structuredClone(r.rowsData);
    const j = Math.floor(Math.random() * tampered.length);
    tampered[j].signals.core_outlet_temp_C = +(tampered[j].signals.core_outlet_temp_C + 0.01).toFixed(2);
    if ("0x" + sha256Hex(tampered) !== onchain.hash) detected++;
    checked++;
  }
  res.B6_integrity = { checked, untouched_verified: match, tampered_detected: detected,
                       tamper: "+0.01 degC on one temperature reading in one row" };
  console.log("B6", res.B6_integrity);

  // B3 batch-size sweep: off-chain digest cost and on-chain cost per telemetry row
  res.B3_batch = [];
  for (const rows of [1, 10, 60, 300, 600, 3600]) {
    const data = telemetryRows(rows);
    const reps = rows >= 600 ? 50 : 500;
    const t0 = now(); for (let i = 0; i < reps; i++) sha256Hex(data); const hashMs = (now() - t0) / reps;
    const r = await sequential(5, `rows=${rows}`, rows);
    const ok = r.filter((x) => x.ok);
    const gas = stats(ok.map((x) => x.gas)).mean;
    res.B3_batch.push({ rows_per_batch: rows, batch_window_s_at_1Hz: rows, digest_ms: hashMs,
                        payload_bytes: Buffer.byteLength(JSON.stringify(data)), gas_per_tx: gas,
                        gas_per_row: gas / rows, confirm_ms_mean: stats(ok.map((x) => x.confirm_ms)).mean,
                        worst_case_data_to_anchor_s: rows + stats(ok.map((x) => x.total_ms)).max / 1000 });
  }
  console.log("B3 done");

  // B2 throughput under load
  res.B2_load = [];
  for (const rate of [1, 5, 10, 25, 50, 100, 200]) {
    const r = await loadTest(rate, 30);
    res.B2_load.push(r);
    console.log("B2", rate, r.achieved_tps.toFixed(1), r.latency_ms.p50.toFixed(0), r.latency_ms.p95.toFixed(0));
    await sleep(4000);
  }
  const storage1 = du("data/node1");
  const txTotal = nonce;
  res.B5_storage = { node1_bytes_before: storage0, node1_bytes_after: storage1, tx_count: txTotal,
                     approx_bytes_per_tx: (storage1 - storage0) / Math.max(1, txTotal),
                     note: "RocksDB on-disk size incl. empty blocks and compaction; indicative only" };

  // B4 fault tolerance: stop 1 validator (f=1 tolerated), then 2 (liveness lost), then recover
  res.B4_faults = {};
  execSync("docker stop qbft-node4");
  await sleep(3000);
  const f1 = (await sequential(50, "3/4 validators")).filter((r) => r.ok);
  res.B4_faults.one_down = { confirmed: f1.length, total_ms: stats(f1.map((r) => r.total_ms)) };
  console.log("B4 one down", JSON.stringify(res.B4_faults.one_down.total_ms));
  execSync("docker stop qbft-node3");
  await sleep(3000);
  const s2 = await sendBatch(telemetryRows(10));
  const o2 = await waitSeen(s2.txHash, 30000);
  res.B4_faults.two_down = { confirmed_within_30s: !!o2 };
  execSync("docker start qbft-node3 qbft-node4");
  const tR = now();
  const o3 = await waitSeen(s2.txHash, 300000);
  res.B4_faults.recovery = { pending_tx_confirmed_after_restart: !!o3,
                             seconds_from_restart_to_confirmation: o3 ? (o3.t - tR) / 1000 : null };
  console.log("B4", res.B4_faults);

  watching = false;
  fs.writeFileSync(path.join(OUT, "E3_besu_qbft.json"), JSON.stringify(res, null, 2));
  const csv = ["label,ok,submit_ms,confirm_ms,total_ms,gas,block,rows",
    ...b1.map((r) => [r.label, r.ok, r.submit_ms, r.confirm_ms, r.total_ms, r.gas, r.block, r.rows].join(","))];
  fs.writeFileSync(path.join(OUT, "E3_besu_sequential.csv"), csv.join("\n"));
  console.log("saved", path.join(OUT, "E3_besu_qbft.json"));
  process.exit(0);
}
main().catch((e) => { console.error(e); process.exit(1); });

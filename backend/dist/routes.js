import { Router } from "express";
import crypto from "crypto";
import { batches } from "./storage.js";
import { recomputeHash } from "./notarizer.js";
import { ethers } from "ethers";
import { getContracts, signer } from "./chain.js";
import { sendWithQueue, sendWithQueueCompliance } from "./txQueue.js";
const r = Router();
function toBytes32(input) {
    // 1. Ensure it has 0x prefix
    let hex = input.startsWith("0x") ? input : "0x" + input;
    // 2. Verify it's valid hex
    if (!ethers.isHexString(hex)) {
        throw new Error(`Invalid hex string: ${input}`);
    }
    // 3. Zero-pad / trim to 32 bytes
    return ethers.zeroPadValue(hex, 32);
}
// List batches
r.get("/batches", (_req, res) => {
    res.json(batches.slice(-50).reverse());
});
// Verify a batch
r.get("/verify", (req, res) => {
    const start = Number(req.query.start);
    const end = Number(req.query.end);
    if (!start || !end)
        return res
            .status(400)
            .json({ error: "start/end required (epoch seconds)" });
    const h = recomputeHash(start, end);
    const b = batches.find((b) => b.start === start && b.end === end);
    if (!b)
        return res.status(404).json({ error: "batch not found" });
    res.json({ computed: h, stored: b.hash, match: h === b.hash, txId: b.txId });
});
r.post("/identity/grant", async (req, res) => {
    const { address, role } = req.body; // 1..4
    const { id } = getContracts();
    const tx = await id.grant(address, role);
    await tx.wait();
    res.json({ ok: true, tx: tx.hash });
});
r.post("/startup", async (_req, res) => {
    // simple boot hash = last 100 log lines (or anything deterministic)
    const bootHash = crypto
        .createHash("sha256")
        .update(Date.now().toString())
        .digest("hex");
    const { start } = getContracts();
    const tx = await start.record("0x" + bootHash);
    await tx.wait();
    res.json({ ok: true, bootHash: "0x" + bootHash, tx: tx.hash });
});
// consensus gate (mock): require M-of-N local signatures before “control” allowed
let approvals = {};
r.post("/consensus/approve", (req, res) => {
    const { action, approver } = req.body;
    if (!approvals[action])
        approvals[action] = new Set();
    approvals[action].add(approver);
    res.json({ ok: true, approvals: Array.from(approvals[action]) });
});
r.get("/consensus/ready", (req, res) => {
    const { action, m } = req.query;
    const count = approvals[action]?.size || 0;
    res.json({ ok: count >= Number(m || 2), count });
});
r.post("/compliance/run", async (req, res) => {
    const { batchHash, stats } = req.body; // stats computed server-side or sent by UI
    const { comp } = getContracts();
    let nonce = await signer.getNonce("pending");
    let key;
    try {
        key = toBytes32(batchHash);
    }
    catch (e) {
        return res.status(400).json({ error: e.message });
    }
    // rule examples (toy):
    const rules = [
        {
            rule: "ISO19443:temp_within_limits",
            pass: stats.maxTempC <= 600,
            note: `max ${stats.maxTempC}`,
        },
        {
            rule: "NQA1:pressure_within_limits",
            pass: stats.maxPressureMPa <= 16,
            note: `max ${stats.maxPressureMPa}`,
        },
    ];
    const txHashes = [];
    function slowEach(array, interval, callback) {
        if (!array.length)
            return;
        var i = 0;
        next();
        function next() {
            if (callback(array[i], i) !== false) {
                if (++i < array.length) {
                    setTimeout(next, interval);
                }
            }
        }
    }
    try {
        // 🚀 Use populateTransaction + sendWithQueue for each rule
        slowEach(rules, 1000, async function (element) {
            const unsignedTx = await comp.record.populateTransaction(key, element.rule, element.pass, element.note);
            const tx = await sendWithQueueCompliance(unsignedTx); // assign fresh nonce each time
            await tx.wait();
            txHashes.push(tx.hash);
        });
        // for (const rr of rules) {
        //   const unsignedTx = await comp.record.populateTransaction(
        //     key,
        //     rr.rule,
        //     rr.pass,
        //     rr.note
        //   );
        //   const tx = await sendWithQueueCompliance(unsignedTx); // assign fresh nonce each time
        //   await tx.wait();
        //   txHashes.push(tx.hash);
        // }
        res.json({ ok: true, txHashes, rules });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: err.shortMessage || err.message });
    }
    // for (const rr of rules) {
    //   const tx = await comp.record(key, rr.rule, rr.pass, rr.note);
    //   await tx.wait();
    //   txHashes.push(tx.hash);
    //   nonce++;
    // }
    // res.json({ ok: true, txHashes, rules });
});
r.post("/grid/propose", async (req, res) => {
    const { plantId, mw } = req.body; // plantId hex32, mw int
    const { grid } = getContracts();
    try {
        const data = grid.interface.encodeFunctionData("propose", [
            toBytes32(plantId),
            mw,
        ]);
        const tx = await sendWithQueue({
            to: grid.target,
            data,
        });
        await tx.wait();
        res.json({ ok: true, tx: tx.hash });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: err.shortMessage || err.message });
    }
    // let key: string;
    // try {
    //   key = toBytes32(plantId);
    // } catch (e: any) {
    //   return res.status(400).json({ error: e.message });
    // }
    // const tx = await grid.propose(key, mw);
    // await tx.wait();
    // res.json({ ok: true, tx: tx.hash });
});
r.post("/grid/finalize", async (req, res) => {
    const { plantId, mw } = req.body;
    const { grid } = getContracts();
    try {
        // encode function call manually
        const data = grid.interface.encodeFunctionData("finalize", [
            toBytes32(plantId),
            mw,
        ]);
        const tx = await sendWithQueue({
            to: grid.target, // or grid.address if using ethers v5
            data,
        });
        await tx.wait();
        res.json({ ok: true, tx: tx.hash });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: err.shortMessage || err.message });
    }
    // let key: string;
    // try {
    //   key = toBytes32(plantId);
    // } catch (e: any) {
    //   return res.status(400).json({ error: e.message });
    // }
    // const tx = await grid.finalize(key, mw);
    // await tx.wait();
    // res.json({ ok: true, tx: tx.hash });
});
r.post("/supplier/approve", async (req, res) => {
    const { supplier, ok } = req.body;
    const { sup } = getContracts();
    try {
        // encode function call manually
        const data = sup.interface.encodeFunctionData("approve", [
            toBytes32(supplier),
            ok,
        ]);
        const tx = await sendWithQueue({
            to: sup.target, // or grid.address if using ethers v5
            data,
        });
        await tx.wait();
        res.json({ ok: true, tx: tx.hash });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: err.shortMessage || err.message });
    }
    // const tx = await sup.setSupplier(supplier, ok);
    // await tx.wait();
    // res.json({ ok: true, tx: tx.hash });
});
r.post("/part/register", async (req, res) => {
    const { partIdHex, specHashHex } = req.body; // 0x...
    const { part } = getContracts();
    try {
        // encode function call manually
        const data = part.interface.encodeFunctionData("register", [
            toBytes32(partIdHex),
            specHashHex,
        ]);
        const tx = await sendWithQueue({
            to: part.target, // or grid.address if using ethers v5
            data,
        });
        await tx.wait();
        res.json({ ok: true, tx: tx.hash });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: err.shortMessage || err.message });
    }
    // let key: string;
    // try {
    //   key = toBytes32(partIdHex);
    // } catch (e: any) {
    //   return res.status(400).json({ error: e.message });
    // }
    // const tx = await part.register(key, toBytes32(specHashHex));
    // await tx.wait();
    // res.json({ ok: true, tx: tx.hash });
});
r.post("/part/install", async (req, res) => {
    const { partIdHex, assetIdHex, providedSpecHashHex } = req.body;
    const { part } = getContracts();
    try {
        // encode function call manually
        const data = part.interface.encodeFunctionData("install", [
            toBytes32(partIdHex),
            assetIdHex,
        ]);
        const tx = await sendWithQueue({
            to: part.target, // or grid.address if using ethers v5
            data,
        });
        await tx.wait();
        res.json({ ok: true, tx: tx.hash });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: err.shortMessage || err.message });
    }
    // let key: string;
    // try {
    //   key = toBytes32(partIdHex);
    // } catch (e: any) {
    //   return res.status(400).json({ error: e.message });
    // }
    // const tx = await part.install(
    //   key,
    //   toBytes32(assetIdHex),
    //   toBytes32(providedSpecHashHex)
    // );
    // await tx.wait();
    // res.json({ ok: true, tx: tx.hash });
});
r.post("/waste/create", async (req, res) => {
    const { idHex, meta } = req.body;
    const { waste } = getContracts();
    try {
        // encode function call manually
        const data = waste.interface.encodeFunctionData("install", [
            toBytes32(idHex),
            meta,
        ]);
        const tx = await sendWithQueue({
            to: waste.target, // or grid.address if using ethers v5
            data,
        });
        await tx.wait();
        res.json({ ok: true, tx: tx.hash });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: err.shortMessage || err.message });
    }
    // try {
    //   const nonce = await signer.getNonce("pending"); // fetch fresh
    //   const tx = await waste.create(toBytes32(idHex), meta, { nonce });
    //   await tx.wait();
    //   res.json({ ok: true, tx: tx.hash });
    // } catch (err: any) {
    //   console.error(err);
    //   res.status(500).json({ error: err.shortMessage || err.message });
    // }
    // const tx = await waste.create(toBytes32(idHex), meta);
    // await tx.wait();
    // res.json({ ok: true, tx: tx.hash });
});
r.post("/waste/state", async (req, res) => {
    const { idHex, state } = req.body; // 0..4
    const { waste } = getContracts();
    try {
        // encode function call manually
        const data = waste.interface.encodeFunctionData("install", [
            toBytes32(idHex),
            state,
        ]);
        const tx = await sendWithQueue({
            to: waste.target, // or grid.address if using ethers v5
            data,
        });
        await tx.wait();
        res.json({ ok: true, tx: tx.hash });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: err.shortMessage || err.message });
    }
    // const tx = await waste.setState(toBytes32(idHex), state);
    // await tx.wait();
    // res.json({ ok: true, tx: tx.hash });
});
export default r;

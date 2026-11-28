import React, { useEffect, useState } from "react";
import { apiGet, apiPost, ApiResult } from "../lib/api";
import ActionStatus from "../components/ActionStatus";

type Part = { partId: string; supplier: string; installed: boolean; asset: string | null };

export default function Supply() {
  const [operator, setOperator] = useState("");
  const [supplier, setSupplier] = useState("");
  const [approved, setApproved] = useState<boolean | null>(null);
  const [partId, setPartId] = useState("pump-A1");
  const [spec, setSpec] = useState("RCP impeller rev.3");
  const [asset, setAsset] = useState("reactor-1");
  const [installSpec, setInstallSpec] = useState("RCP impeller rev.3");
  const [parts, setParts] = useState<Part[]>([]);
  const [result, setResult] = useState<{ label: string; r: ApiResult } | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = async (who = supplier) => {
    const p = await apiGet("/api/parts");
    if (p.ok) setParts(p.data);
    if (who) {
      const s = await apiGet(`/api/supplier/${who}`);
      setApproved(s.ok ? s.approved : null);
    }
  };

  useEffect(() => {
    apiGet("/api/accounts").then((a) => {
      if (a.ok) {
        setOperator(a.operator);
        setSupplier(a.operator);
        refresh(a.operator);
      }
    });
  }, []);

  const act = async (label: string, path: string, body: unknown) => {
    setBusy(true);
    const r = await apiPost(path, body);
    setBusy(false);
    setResult({ label, r });
    refresh();
  };

  return (
    <div className="space-y-3">
      <div className="bg-white border rounded p-3">
        <p className="font-semibold">1. Approve supplier</p>
        <p className="text-xs text-slate-600 mb-2">
          In this single-account demo the backend account ({operator ? `${operator.slice(0, 10)}…` : "…"}) acts as the
          supplier that registers parts, so approve that address before registering.
        </p>
        <input className="border px-2 py-1 w-full font-mono text-sm" value={supplier} onChange={(e) => setSupplier(e.target.value)} />
        <div className="flex items-center gap-3 mt-2">
          <button className="bg-slate-900 text-white px-3 py-1 rounded disabled:opacity-50" disabled={busy}
            onClick={() => act("Supplier approved", "/api/supplier/approve", { supplier, ok: true })}>Approve supplier</button>
          <button className="border px-3 py-1 rounded disabled:opacity-50" disabled={busy}
            onClick={() => act("Supplier approval revoked", "/api/supplier/approve", { supplier, ok: false })}>Revoke</button>
          <span className="text-sm">Status: <b>{approved === null ? "–" : approved ? "approved" : "not approved"}</b></span>
        </div>
      </div>

      <div className="bg-white border rounded p-3">
        <p className="font-semibold">2. Register part</p>
        <div className="grid grid-cols-2 gap-2">
          <label className="text-xs">Part ID<input className="border px-2 py-1 w-full text-sm" value={partId} onChange={(e) => setPartId(e.target.value)} /></label>
          <label className="text-xs">Specification (hashed on-chain)<input className="border px-2 py-1 w-full text-sm" value={spec} onChange={(e) => setSpec(e.target.value)} /></label>
        </div>
        <button className="bg-blue-600 text-white px-3 py-1 rounded mt-2 disabled:opacity-50" disabled={busy}
          onClick={() => act(`Part ${partId} registered`, "/api/part/register", { partId, spec })}>Register part</button>
      </div>

      <div className="bg-white border rounded p-3">
        <p className="font-semibold">3. Install part</p>
        <div className="grid grid-cols-2 gap-2">
          <label className="text-xs">Install at asset<input className="border px-2 py-1 w-full text-sm" value={asset} onChange={(e) => setAsset(e.target.value)} /></label>
          <label className="text-xs">Specification on delivery note (must match)<input className="border px-2 py-1 w-full text-sm" value={installSpec} onChange={(e) => setInstallSpec(e.target.value)} /></label>
        </div>
        <button className="bg-green-600 text-white px-3 py-1 rounded mt-2 disabled:opacity-50" disabled={busy}
          onClick={() => act(`Part ${partId} installed at ${asset}`, "/api/part/install", { partId, assetId: asset, spec: installSpec })}>Install part</button>
      </div>

      <ActionStatus label={result?.label} result={result?.r ?? null} busy={busy} />

      <div className="bg-white border rounded p-3">
        <p className="font-semibold mb-2">Parts on the ledger</p>
        <table className="text-sm w-full">
          <thead><tr className="text-left"><th>Part</th><th>Supplier</th><th>Status</th></tr></thead>
          <tbody>
            {parts.map((p) => (
              <tr key={p.partId} className="border-t">
                <td className="pr-3">{p.partId}</td>
                <td className="pr-3 font-mono text-xs">{p.supplier.slice(0, 10)}…</td>
                <td>{p.installed ? `installed at ${p.asset}` : "registered"}</td>
              </tr>
            ))}
            {parts.length === 0 && <tr><td colSpan={3} className="text-slate-500">No parts registered yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}

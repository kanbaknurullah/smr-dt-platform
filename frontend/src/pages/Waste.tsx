import React, { useEffect, useState } from "react";
import { apiGet, apiPost, ApiResult } from "../lib/api";
import ActionStatus from "../components/ActionStatus";

const STATES = ["Created", "Stored", "InTransit", "AtProcessor", "Disposed"];
const ACTIONS = ["", "Store", "Transit", "Process", "Dispose"]; // action that moves INTO state i
type Package = { id: string; meta: string; state: string; stateIndex: number };

export default function Waste() {
  const [id, setId] = useState("waste-drum-001");
  const [meta, setMeta] = useState("spent resin, 200 kg, ILW");
  const [packages, setPackages] = useState<Package[]>([]);
  const [result, setResult] = useState<{ label: string; r: ApiResult } | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = async () => {
    const r = await apiGet("/api/waste");
    if (r.ok) setPackages(r.data);
  };
  useEffect(() => { refresh(); }, []);

  const act = async (label: string, path: string, body: unknown) => {
    setBusy(true);
    const r = await apiPost(path, body);
    setBusy(false);
    setResult({ label, r });
    refresh();
  };

  return (
    <div className="space-y-3">
      <div className="bg-white border rounded p-3 space-y-2">
        <p className="font-semibold">Create waste package</p>
        <label className="text-xs block">Package ID<input className="border px-2 py-1 w-full text-sm" value={id} onChange={(e) => setId(e.target.value)} /></label>
        <label className="text-xs block">Description<input className="border px-2 py-1 w-full text-sm" value={meta} onChange={(e) => setMeta(e.target.value)} /></label>
        <button className="bg-slate-900 text-white px-3 py-1 rounded disabled:opacity-50" disabled={busy}
          onClick={() => act(`Package ${id} created`, "/api/waste/create", { id, meta })}>Create</button>
        <p className="text-xs text-slate-600">Custody can only move forward: Created → Stored → InTransit → AtProcessor → Disposed.</p>
      </div>

      <ActionStatus label={result?.label} result={result?.r ?? null} busy={busy} />

      <div className="bg-white border rounded p-3">
        <p className="font-semibold mb-2">Packages on the ledger</p>
        <table className="text-sm w-full">
          <thead><tr className="text-left"><th>Package</th><th>Description</th><th>State</th><th>Next step</th></tr></thead>
          <tbody>
            {packages.map((p) => (
              <tr key={p.id} className="border-t">
                <td className="pr-3">{p.id}</td>
                <td className="pr-3">{p.meta}</td>
                <td className="pr-3"><b>{p.state}</b></td>
                <td className="py-1">
                  {p.stateIndex < STATES.length - 1 ? (
                    <button className="bg-blue-600 text-white px-2 py-0.5 rounded text-xs disabled:opacity-50" disabled={busy}
                      onClick={() => act(`${p.id} → ${STATES[p.stateIndex + 1]}`, "/api/waste/state", { id: p.id, state: p.stateIndex + 1 })}>
                      {ACTIONS[p.stateIndex + 1]}
                    </button>
                  ) : (
                    <span className="text-slate-500 text-xs">final</span>
                  )}
                </td>
              </tr>
            ))}
            {packages.length === 0 && <tr><td colSpan={4} className="text-slate-500">No packages yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}

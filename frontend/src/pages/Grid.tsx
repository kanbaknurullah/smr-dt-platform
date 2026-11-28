import React, { useEffect, useState } from "react";
import { apiGet, apiPost, ApiResult } from "../lib/api";
import ActionStatus from "../components/ActionStatus";

export default function Grid() {
  const [plantId, setPlantId] = useState("SMR-001");
  const [mw, setMw] = useState("150");
  const [status, setStatus] = useState<{ openProposal: number | null; finalSetpoint: number } | null>(null);
  const [result, setResult] = useState<{ label: string; r: ApiResult } | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = async (id = plantId) => {
    const r = await apiGet(`/api/grid/${encodeURIComponent(id)}`);
    setStatus(r.ok ? { openProposal: r.openProposal, finalSetpoint: r.finalSetpoint } : null);
  };
  useEffect(() => { refresh(); }, []);

  const act = async (label: string, path: string) => {
    setBusy(true);
    const r = await apiPost(path, { plantId, mw: Number(mw) });
    setBusy(false);
    setResult({ label, r });
    refresh();
  };

  return (
    <div className="space-y-3">
      <div className="bg-white border rounded p-3 space-y-2">
        <p className="font-semibold">Grid coordinator — power set-point</p>
        <div className="grid grid-cols-2 gap-2">
          <label className="text-xs">Plant<input className="border px-2 py-1 w-full text-sm" value={plantId}
            onChange={(e) => setPlantId(e.target.value)} onBlur={() => refresh()} /></label>
          <label className="text-xs">Set-point (MWe)<input className="border px-2 py-1 w-full text-sm" type="number" min={0} value={mw}
            onChange={(e) => setMw(e.target.value)} /></label>
        </div>
        <div className="flex gap-2">
          <button className="bg-blue-600 text-white px-3 py-1 rounded disabled:opacity-50" disabled={busy}
            onClick={() => act(`Proposed ${mw} MWe for ${plantId}`, "/api/grid/propose")}>Propose</button>
          <button className="bg-green-600 text-white px-3 py-1 rounded disabled:opacity-50" disabled={busy}
            onClick={() => act(`Finalised ${mw} MWe for ${plantId}`, "/api/grid/finalize")}>Finalize</button>
        </div>
        <p className="text-xs text-slate-600">A set-point must be proposed before the same value can be finalised.</p>
        <ActionStatus label={result?.label} result={result?.r ?? null} busy={busy} />
      </div>
      <div className="bg-white border rounded p-3 text-sm">
        <p className="font-semibold mb-1">On-chain state for {plantId}</p>
        <p>Open proposal: <b>{status?.openProposal ?? "none"}{status?.openProposal != null ? " MWe" : ""}</b></p>
        <p>Final set-point: <b>{status ? `${status.finalSetpoint} MWe` : "–"}</b></p>
      </div>
    </div>
  );
}

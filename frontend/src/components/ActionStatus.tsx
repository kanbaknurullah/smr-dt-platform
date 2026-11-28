import React from "react";
import type { ApiResult } from "../lib/api";

/** One-line result of the last action: success with transaction hash, or the error. */
export default function ActionStatus({ label, result, busy }: { label?: string; result: ApiResult | null; busy?: boolean }) {
  if (busy) return <p className="text-sm text-slate-600 mt-2">Sending transaction…</p>;
  if (!result) return null;
  if (!result.ok)
    return (
      <p className="text-sm mt-2 text-red-700" role="alert">
        ✖ {label ? `${label}: ` : ""}{result.error}
      </p>
    );
  return (
    <p className="text-sm mt-2 text-green-700">
      ✔ {label ?? "Done"}
      {result.tx && (
        <>
          {" "}— tx <span className="font-mono text-xs">{String(result.tx).slice(0, 14)}…</span>
          {result.block !== undefined && <> in block {result.block}</>}
        </>
      )}
    </p>
  );
}

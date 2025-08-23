import React from "react";
import LiveChart from "../components/LiveChart";

export default function AI({ history, alerts }:{ history:any[], alerts:{ts:number,type:string,score:number}[] }) {
  const fmt = (t:number)=>new Date(t*1000).toLocaleTimeString();
  const anomalySeries = history.map(d=>({x:fmt(d.ts), y:d.anomaly_score}));

  return (
    <div className="space-y-4">
      <div className="bg-white p-3 rounded border">
        <LiveChart label="Anomaly Score (z-score proxy)" values={anomalySeries} />
      </div>
      <div className="bg-white p-3 rounded border">
        <p className="font-semibold mb-2">Recent Alerts</p>
        <ul className="list-disc pl-6 text-sm">
          {alerts.slice(-20).reverse().map((a,i)=>(
            <li key={i}>{new Date(a.ts*1000).toLocaleTimeString()} — {a.type} (score {a.score.toFixed(2)})</li>
          ))}
          {alerts.length === 0 && <li>No alerts yet.</li>}
        </ul>
      </div>
      <div className="text-sm text-slate-600">
        Replace this baseline with IsolationForest/LSTM later; store model/version + training data hash for auditability.
      </div>
    </div>
  );
}

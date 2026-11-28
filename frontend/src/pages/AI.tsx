import React, { useEffect, useState } from "react";
import { apiGet } from "../lib/api";
import LiveChart from "../components/LiveChart";

export default function AI({ history, alerts }:{ history:any[], alerts:{ts:number,type:string,score:number}[] }) {
  const fmt = (t:number)=>new Date(t*1000).toLocaleTimeString();
  const anomalySeries = history.map(d=>({x:fmt(d.ts), y:d.anomaly_score}));
  const [breaches, setBreaches] = useState<{metric:string,value:number,ts:number,block:number}[]>([]);
  useEffect(()=>{
    const tick = async()=>{ const r = await apiGet("/api/guardian/breaches"); if (r.ok) setBreaches(r.data); };
    tick(); const t = setInterval(tick, 5000); return ()=>clearInterval(t);
  }, []);

  return (
    <div className="space-y-4">
      <div className="bg-white p-3 rounded border">
        <LiveChart label="Anomaly score (max |z|, 10 s mean vs lagged 10 min baseline)" values={anomalySeries} />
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
      <div className="bg-white p-3 rounded border">
        <p className="font-semibold mb-2">On-chain envelope breaches (AnomalyGuardian, trip 320 °C)</p>
        <ul className="list-disc pl-6 text-sm">
          {breaches.map((b,i)=>(
            <li key={i}>{new Date(b.ts*1000).toLocaleTimeString()} — {b.metric} = {b.value} (block {b.block})</li>
          ))}
          {breaches.length === 0 && <li>No breaches recorded.</li>}
        </ul>
      </div>
      <div className="text-sm text-slate-600">
        Live monitor: an alert is raised when the anomaly score stays above 4 for 5 s. The OC-SVM and BSTS models evaluated in
        the paper run in the offline pipeline (experiments_v2).
      </div>
    </div>
  );
}

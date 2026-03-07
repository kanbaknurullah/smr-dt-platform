import React, { useEffect, useState } from "react";

export default function Compliance(){
  const base = import.meta.env.VITE_BACKEND_URL || "http://localhost:4000";
  // const base = "https://smr-dt-backend-78914853431.us-central1.run.app";
  const [latest, setLatest] = useState<any>(null);
  const [resu, setResu] = useState<any>(null);

  useEffect(()=>{
    const t = setInterval(async ()=>{
      const r = await fetch(`${base}/api/batches`);
      const j = await r.json();
      setLatest(j[0] || null);
    }, 3000);
    return ()=>clearInterval(t);
  }, []);

  const run = async()=>{
    if (!latest) return;
    // ask backend to compute stats for that batch window; or send simple demo stats
    const r = await fetch(`${base}/api/compliance/run`,{
      method:"POST", headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ batchHash: latest.hash, stats: latest.stats || { maxTempC: 580, maxPressureMPa: 15.8 } })
    });
    setResu(await r.json());
  };

  return (
    <div className="space-y-3">
      <div className="bg-white border rounded p-3">
        <p className="font-semibold">Compliance Runner (ISO 19443 / NQA-1 demo)</p>
        <button className="bg-slate-900 text-white px-3 py-1 rounded mt-2" onClick={run}
          disabled={!latest}>Run on Latest Batch</button>
        <p className="text-xs mt-2">Batch: {latest?.hash || "-"}</p>
      </div>
      {resu && <pre className="text-xs bg-white border rounded p-3">{JSON.stringify(resu,null,2)}</pre>}
    </div>
  );
}

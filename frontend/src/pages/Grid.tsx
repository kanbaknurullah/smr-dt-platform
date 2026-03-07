import React, { useState } from "react";
export default function Grid(){
  const base = import.meta.env.VITE_BACKEND_URL || "http://localhost:4000";
  // const base = "https://smr-dt-backend-78914853431.us-central1.run.app";
  const [plantId, setPlantId] = useState("0x" + "736d72".padEnd(64,"0")); // "smr" demo id
  const [mw, setMw] = useState("150");

  const call = (p:string, body:any)=>fetch(`${base}${p}`,{
    method:"POST", headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
  }).then(r=>r.json());

  return (
    <div className="bg-white border rounded p-3 space-y-2">
      <p className="font-semibold">Grid Coordinator</p>
      <input className="border px-2 py-1 w-full" value={plantId} onChange={e=>setPlantId(e.target.value)} />
      <input className="border px-2 py-1 w-full" value={mw} onChange={e=>setMw(e.target.value)} />
      <div className="flex gap-2">
        <button className="bg-blue-600 text-white px-3 py-1 rounded"
          onClick={()=>call("/api/grid/propose",{ plantId, mw: Number(mw) })}>Propose</button>
        <button className="bg-green-600 text-white px-3 py-1 rounded"
          onClick={()=>call("/api/grid/finalize",{ plantId, mw: Number(mw) })}>Finalize</button>
      </div>
    </div>
  );
}

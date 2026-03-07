import React, { useState } from "react";
import { Buffer } from "buffer";
const hex = (s:string)=>"0x"+Buffer.from(s).toString("hex").padEnd(64,"0");

export default function Waste(){
  const base = import.meta.env.VITE_BACKEND_URL || "http://localhost:4000";
  // const base = "https://smr-dt-backend-78914853431.us-central1.run.app";
  const [id, setId] = useState("waste-drum-001");
  const [meta, setMeta] = useState("UOX, 200kg");
  const [state, setState] = useState(0);
  const [out, setOut] = useState<any>(null);

  const post = (p:string, body:any)=>fetch(`${base}${p}`,{
    method:"POST", headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
  }).then(r=>r.json()).then(setOut);

  return (
    <div className="bg-white border rounded p-3 space-y-2">
      <p className="font-semibold">Waste Tracking</p>
      <input className="border px-2 py-1 w-full" value={id} onChange={e=>setId(e.target.value)} />
      <input className="border px-2 py-1 w-full" value={meta} onChange={e=>setMeta(e.target.value)} />
      <div className="flex gap-2">
        <button className="bg-slate-900 text-white px-3 py-1 rounded"
          onClick={()=>post("/api/waste/create",{ idHex: hex(id), meta })}>Create</button>
      </div>
      <select className="border px-2 py-1" value={state} onChange={e=>setState(Number(e.target.value))}>
        <option value={0}>Created</option><option value={1}>Stored</option><option value={2}>InTransit</option><option value={3}>AtProcessor</option><option value={4}>Disposed</option>
      </select>
      <button className="bg-blue-600 text-white px-3 py-1 rounded"
        onClick={()=>post("/api/waste/state",{ idHex: hex(id), state })}>Set State</button>

      {out && <pre className="text-xs">{JSON.stringify(out,null,2)}</pre>}
    </div>
  );
}

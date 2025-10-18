import React, { useState } from "react";
import { Buffer } from "buffer";
const hex = (s:string)=>"0x"+Buffer.from(s).toString("hex").padEnd(64,"0");

export default function Supply(){
  // const base = import.meta.env.VITE_BACKEND_URL || "http://localhost:4000";
  const base = "https://smr-dt-backend-78914853431.us-central1.run.app";
  const [supplier, setSupplier] = useState("");
  const [partId, setPartId] = useState("pump-A1");
  const [spec, setSpec] = useState("SPECv1");
  const [asset, setAsset] = useState("reactor-1");
  const [out, setOut] = useState<any>(null);

  const post = (p:string, body:any)=>fetch(`${base}${p}`,{
    method:"POST", headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
  }).then(r=>r.json()).then(setOut);

  return (
    <div className="space-y-3">
      <div className="bg-white border rounded p-3">
        <p className="font-semibold">Supplier Approval</p>
        <input className="border px-2 py-1 w-full" placeholder="0xSupplierAddress" value={supplier} onChange={e=>setSupplier(e.target.value)} />
        <button className="bg-slate-900 text-white px-3 py-1 rounded mt-2"
          onClick={()=>post("/api/supplier/approve",{ supplier, ok:true })}>Approve Supplier</button>
      </div>
      <div className="bg-white border rounded p-3">
        <p className="font-semibold">Register + Install Part</p>
        <div className="grid grid-cols-2 gap-2">
          <input className="border px-2 py-1" value={partId} onChange={e=>setPartId(e.target.value)} />
          <input className="border px-2 py-1" value={spec} onChange={e=>setSpec(e.target.value)} />
        </div>
        <button className="bg-blue-600 text-white px-3 py-1 rounded mt-2"
          onClick={()=>post("/api/part/register",{ partIdHex: hex(partId), specHashHex: hex(spec) })}>Register</button>
        <div className="grid grid-cols-2 gap-2 mt-2">
          <input className="border px-2 py-1" value={asset} onChange={e=>setAsset(e.target.value)} />
        </div>
        <button className="bg-green-600 text-white px-3 py-1 rounded mt-2"
          onClick={()=>post("/api/part/install",{ partIdHex: hex(partId), assetIdHex: hex(asset), providedSpecHashHex: hex(spec) })}>Install</button>
      </div>
      {out && <pre className="text-xs bg-white border rounded p-3">{JSON.stringify(out,null,2)}</pre>}
    </div>
  );
}

import React from "react";

export function Tabs({ tabs, active, onChange }:{
  tabs: string[];
  active: string;
  onChange: (t:string)=>void;
}) {
  return (
    <div className="flex flex-wrap gap-2 mb-4">
      {tabs.map(t => (
        <button key={t}
          onClick={()=>onChange(t)}
          className={`px-3 py-2 rounded ${active===t? 'bg-slate-900 text-white' : 'bg-white border'}`}>
          {t}
        </button>
      ))}
    </div>
  );
}

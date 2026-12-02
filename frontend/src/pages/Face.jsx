import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Face() {
  const [cells, setCells] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/盘面").then(setCells).catch((e) => setErr(e.message));
  }, []);

  return (
    <section className="sheet">
      <h2>盘面</h2>
      {err && <p className="err">{err}</p>}
      <div className="grid">
        {cells.map((c) => (
          <div key={c.phys_no} className={`cell kind-${c.kind}`}>
            <b>物{c.phys_no}</b>
            <div>{c.kind}</div>
            <div>{c.lba === null ? "无映射" : `逻${c.lba}`}</div>
            <div>磨{c.wear} · 软{c.soft_hits}</div>
            <div>{c.payload || "空"}</div>
          </div>
        ))}
      </div>
    </section>
  );
}

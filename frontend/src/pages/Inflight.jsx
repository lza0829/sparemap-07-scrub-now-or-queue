import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Inflight() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/在途").then(setRows).catch((e) => setErr(e.message));
  }, []);

  return (
    <section className="sheet">
      <h2>在途</h2>
      {err && <p className="err">{err}</p>}
      {rows.length === 0 && <p>现在没有错位的映射。</p>}
      <table>
        <thead><tr><th>逻辑号</th><th>物理号</th><th>代次</th><th>对齐</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.lba}><td>{r.lba}</td><td>{r.phys_no}</td><td>{r.generation}</td><td>{r.align}</td></tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

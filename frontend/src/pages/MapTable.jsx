import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function MapTable() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/映射").then(setRows).catch((e) => setErr(e.message));
  }, []);

  return (
    <section className="sheet">
      <h2>映射</h2>
      {err && <p className="err">{err}</p>}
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

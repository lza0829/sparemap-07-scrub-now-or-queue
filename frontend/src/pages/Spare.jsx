import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Spare() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/备块").then(setRows).catch((e) => setErr(e.message));
  }, []);

  return (
    <section className="sheet">
      <h2>备块</h2>
      {err && <p className="err">{err}</p>}
      <table>
        <thead><tr><th>物理号</th><th>状态</th><th>块上数据</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.phys_no}><td>{r.phys_no}</td><td>{r.kind}</td><td>{r.payload || "空"}</td></tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

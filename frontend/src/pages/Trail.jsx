import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Trail() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/迁迹").then(setRows).catch((e) => setErr(e.message));
  }, []);

  return (
    <section className="sheet">
      <h2>迁迹</h2>
      {err && <p className="err">{err}</p>}
      <table>
        <thead><tr><th>种类</th><th>逻辑号</th><th>从</th><th>到</th><th>说明</th><th>时间</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{r.kind}</td><td>{r.lba ?? ""}</td><td>{r.from_phys ?? ""}</td>
              <td>{r.to_phys ?? ""}</td><td>{r.detail}</td><td>{r.at}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

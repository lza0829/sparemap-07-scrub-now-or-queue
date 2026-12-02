import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Wear() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/磨损").then(setRows).catch((e) => setErr(e.message));
  }, []);

  return (
    <section className="sheet">
      <h2>磨损</h2>
      {err && <p className="err">{err}</p>}
      <table>
        <thead><tr><th>物理号</th><th>状态</th><th>磨损</th><th>阈值</th><th>软错</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.phys_no}>
              <td>{r.phys_no}</td><td>{r.kind}</td><td>{r.wear}</td><td>{r.wear_limit}</td><td>{r.soft_hits}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

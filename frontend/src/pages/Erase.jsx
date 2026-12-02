import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Erase() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  const load = () => api("/擦除").then(setRows).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  const run = async (jobId) => {
    setErr("");
    try {
      await api("/擦除/执行", { method: "POST", body: JSON.stringify({ job_id: jobId }) });
      await load();
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <section className="sheet">
      <h2>擦除</h2>
      {err && <p className="err">{err}</p>}
      <table>
        <thead><tr><th>编号</th><th>物理号</th><th>状态</th><th>时间</th><th>动作</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{r.id}</td><td>{r.phys_no}</td><td>{r.state}</td><td>{r.at}</td>
              <td>{r.state === "待擦" ? <button onClick={() => run(r.id)}>执行</button> : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

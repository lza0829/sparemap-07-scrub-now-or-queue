import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Verify() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  const load = () => api("/核读").then(setRows).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  const refresh = async () => {
    setErr("");
    try {
      const data = await api("/核读/刷新", { method: "POST", body: "{}" });
      setRows(data);
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <section className="sheet">
      <h2>核读</h2>
      <div className="form-line">
        <button onClick={refresh}>刷新投影</button>
      </div>
      {err && <p className="err">{err}</p>}
      <table>
        <thead><tr><th>种类</th><th>引用</th><th>投影</th><th>时间</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}><td>{r.kind}</td><td>{r.ref_id}</td><td>{r.projection}</td><td>{r.at}</td></tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

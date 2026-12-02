import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Bad() {
  const [rows, setRows] = useState([]);
  const [phys, setPhys] = useState(4);
  const [err, setErr] = useState("");

  const load = () => api("/坏块").then(setRows).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  const act = async (path) => {
    setErr("");
    try {
      await api(path, { method: "POST", body: JSON.stringify({ phys_no: Number(phys) }) });
      await load();
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <section className="sheet">
      <h2>坏块</h2>
      <div className="form-line">
        <input type="number" min="0" value={phys} onChange={(e) => setPhys(e.target.value)} />
        <button onClick={() => act("/坏块/标记")}>标成已坏</button>
        <button className="ghost" onClick={() => act("/坏块/软错清零")}>软错清零</button>
      </div>
      {err && <p className="err">{err}</p>}
      <table>
        <thead><tr><th>物理号</th><th>软错</th><th>块上数据</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.phys_no}><td>{r.phys_no}</td><td>{r.soft_hits}</td><td>{r.payload || "空"}</td></tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

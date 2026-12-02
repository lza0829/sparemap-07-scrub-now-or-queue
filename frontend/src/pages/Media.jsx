import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Media() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  const load = () => api("/介质").then(setRows).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  const act = async (path, body) => {
    setErr("");
    try {
      await api(path, { method: "POST", body: JSON.stringify(body) });
      await load();
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <section className="sheet">
      <h2>介质</h2>
      {err && <p className="err">{err}</p>}
      <table>
        <thead>
          <tr><th>名称</th><th>数据块</th><th>备块</th><th>当前</th><th>冻结</th><th>动作</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{r.name}</td>
              <td>{r.data_count}</td>
              <td>{r.spare_count}</td>
              <td>{r.active}</td>
              <td>{r.frozen}</td>
              <td>
                <button className="ghost" onClick={() => act("/介质/切换", { media_id: r.id })}>切到这张</button>
                <button className="ghost" onClick={() => act("/介质/冻结", { frozen: r.frozen !== "是" })}>
                  {r.frozen === "是" ? "解冻" : "冻结"}
                </button>
                <button className="ghost" onClick={() => act("/介质/撤卡", { media_id: r.id })}>撤卡</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

import React, { useState } from "react";
import { api } from "../api";

export default function Io() {
  const [lba, setLba] = useState(2);
  const [payload, setPayload] = useState("新字节");
  const [last, setLast] = useState(null);
  const [err, setErr] = useState("");

  const run = async (path, body) => {
    setErr("");
    try {
      const row = await api(path, { method: "POST", body: JSON.stringify(body) });
      setLast(row);
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <section className="sheet">
      <h2>读写</h2>
      <div className="form-line">
        <input type="number" min="0" value={lba} onChange={(e) => setLba(e.target.value)} />
        <input value={payload} onChange={(e) => setPayload(e.target.value)} />
        <button onClick={() => run("/读写/写入", { lba: Number(lba), payload })}>写入</button>
        <button className="ghost" onClick={() => run("/读写/半截", { lba: Number(lba), payload })}>写到一半</button>
        <button className="ghost" onClick={() => run("/读写/读出", { lba: Number(lba) })}>读出</button>
        <button className="ghost" onClick={() => run("/读写/读出", { lba: Number(lba), soft: true })}>软错读</button>
        <button className="ghost" onClick={() => run("/读写/读回", { lba: Number(lba) })}>读回校验</button>
      </div>
      {err && <p className="err">{err}</p>}
      {last && (
        <p>
          逻{last.lba} → 物{last.phys_no} · 第{last.generation}代 · {last.kind} · {last.align}
          <span className="tag">{last.payload || "空"}</span>
          {last.verify && <span className="tag">{last.verify}</span>}
          {last.result && <span className="tag">{last.result}</span>}
        </p>
      )}
    </section>
  );
}

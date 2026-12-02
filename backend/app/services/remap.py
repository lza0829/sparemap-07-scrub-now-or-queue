from __future__ import annotations
from fastapi import HTTPException
from app.services.common import now_iso, row_dict


def rules_one(conn):
    row = conn.execute("SELECT * FROM block_rules ORDER BY id LIMIT 1").fetchone()
    if row is None:
        raise HTTPException(500, "块规未初始化")
    return row


def media_one(conn):
    row = conn.execute("SELECT * FROM media WHERE active='是' ORDER BY id LIMIT 1").fetchone()
    if row is None:
        row = conn.execute("SELECT * FROM media ORDER BY id LIMIT 1").fetchone()
    if row is None:
        raise HTTPException(404, "还没有介质")
    return row


def list_media(conn) -> list[dict]:
    return [row_dict(r) for r in conn.execute("SELECT * FROM media ORDER BY id").fetchall()]


def set_active(conn, media_id: int) -> dict:
    row = conn.execute("SELECT * FROM media WHERE id=?", (media_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "介质不在")
    conn.execute("UPDATE media SET active='否'")
    conn.execute("UPDATE media SET active='是' WHERE id=?", (media_id,))
    return row_dict(conn.execute("SELECT * FROM media WHERE id=?", (media_id,)).fetchone())


def retire_media(conn, media_id: int) -> dict:
    row = conn.execute("SELECT * FROM media WHERE id=?", (media_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "介质不在")
    inflight = conn.execute(
        "SELECT COUNT(*) AS n FROM map_rows WHERE media_id=? AND align='错位'",
        (media_id,),
    ).fetchone()["n"]
    residual = conn.execute(
        "SELECT COUNT(*) AS n FROM blocks WHERE media_id=? AND kind='残留'",
        (media_id,),
    ).fetchone()["n"]
    if inflight or residual:
        raise HTTPException(409, "还有错位或残留，不能撤卡")
    if row["active"] == "是":
        other = conn.execute(
            "SELECT id FROM media WHERE id<>? ORDER BY id LIMIT 1",
            (media_id,),
        ).fetchone()
        if other is None:
            raise HTTPException(409, "最后一张卡不能撤")
        conn.execute("UPDATE media SET active='否' WHERE id=?", (media_id,))
        conn.execute("UPDATE media SET active='是' WHERE id=?", (other["id"],))
    conn.execute("DELETE FROM verify_proj WHERE media_id=?", (media_id,))
    conn.execute("DELETE FROM erase_jobs WHERE media_id=?", (media_id,))
    conn.execute("DELETE FROM trail_events WHERE media_id=?", (media_id,))
    conn.execute("DELETE FROM io_log WHERE media_id=?", (media_id,))
    conn.execute("DELETE FROM map_rows WHERE media_id=?", (media_id,))
    conn.execute("DELETE FROM blocks WHERE media_id=?", (media_id,))
    conn.execute("DELETE FROM media WHERE id=?", (media_id,))
    return {"id": media_id, "result": "已撤"}


def map_of(conn, media_id: int, lba: int):
    return conn.execute(
        "SELECT * FROM map_rows WHERE media_id=? AND lba=?",
        (media_id, lba),
    ).fetchone()


def block_at(conn, media_id: int, phys_no: int):
    return conn.execute(
        "SELECT * FROM blocks WHERE media_id=? AND phys_no=?",
        (media_id, phys_no),
    ).fetchone()


def pick_spare(conn, media_id: int):
    rules = rules_one(conn)
    order = "ASC" if rules["pick"] == "最小空闲号" else "DESC"
    return conn.execute(
        f"SELECT * FROM blocks WHERE media_id=? AND kind='备用' ORDER BY phys_no {order} LIMIT 1",
        (media_id,),
    ).fetchone()


def _log(conn, media_id: int, op: str, lba: int, phys_no, payload: str, result: str) -> None:
    conn.execute(
        "INSERT INTO io_log(media_id, op, lba, phys_no, payload, result, at) VALUES (?,?,?,?,?,?,?)",
        (media_id, op, lba, phys_no, payload, result, now_iso()),
    )


def _trail(conn, media_id: int, kind: str, lba, from_phys, to_phys, detail: str) -> None:
    conn.execute(
        "INSERT INTO trail_events(media_id, kind, lba, from_phys, to_phys, detail, at) VALUES (?,?,?,?,?,?,?)",
        (media_id, kind, lba, from_phys, to_phys, detail, now_iso()),
    )


def _proj(conn, media_id: int, kind: str, ref_id, projection: str) -> None:
    conn.execute(
        "INSERT INTO verify_proj(media_id, kind, ref_id, projection, at) VALUES (?,?,?,?,?)",
        (media_id, kind, ref_id, projection, now_iso()),
    )


def _queue_erase(conn, media_id: int, phys_no: int) -> None:
    rules = rules_one(conn)
    if rules["scrub"] == "立刻擦":
        conn.execute(
            "UPDATE blocks SET kind='备用', payload='', soft_hits=0, wear=wear+1 WHERE media_id=? AND phys_no=?",
            (media_id, phys_no),
        )
        conn.execute(
            "INSERT INTO erase_jobs(media_id, phys_no, state, at) VALUES (?,?,?,?)",
            (media_id, phys_no, "已擦", now_iso()),
        )
        _trail(conn, media_id, "擦除", None, phys_no, phys_no, "立刻擦")
    else:
        conn.execute(
            "INSERT INTO erase_jobs(media_id, phys_no, state, at) VALUES (?,?,?,?)",
            (media_id, phys_no, "待擦", now_iso()),
        )
        _trail(conn, media_id, "擦除", None, phys_no, None, "入队")


def read_view(conn, lba: int) -> dict:
    media = media_one(conn)
    mapped = map_of(conn, media["id"], lba)
    block = block_at(conn, media["id"], mapped["phys_no"])
    return {
        "media_id": media["id"],
        "lba": lba,
        "phys_no": mapped["phys_no"],
        "generation": mapped["generation"],
        "align": mapped["align"],
        "kind": block["kind"],
        "payload": block["payload"],
        "wear": block["wear"],
        "soft_hits": block["soft_hits"],
    }


def read_lba(conn, lba: int, soft: bool = False) -> dict:
    media = media_one(conn)
    mapped = map_of(conn, media["id"], lba)
    if mapped is None:
        raise HTTPException(404, "逻辑号不在盘上")
    block = block_at(conn, media["id"], mapped["phys_no"])
    if soft and block is not None and block["kind"] != "已坏":
        soft_hits = block["soft_hits"] + 1
        conn.execute("UPDATE blocks SET soft_hits=? WHERE id=?", (soft_hits, block["id"]))
        limit = rules_one(conn)["soft_limit"]
        if soft_hits >= limit:
            conn.execute("UPDATE blocks SET kind='已坏' WHERE id=?", (block["id"],))
            _trail(conn, media["id"], "软错转硬", lba, block["phys_no"], None, f"累计{soft_hits}")
            _log(conn, media["id"], "读", lba, block["phys_no"], block["payload"], "软错转硬")
            return read_view(conn, lba)
        _log(conn, media["id"], "读", lba, block["phys_no"], block["payload"], f"软错{soft_hits}")
        return {**read_view(conn, lba), "soft_hits": soft_hits, "result": "软错"}
    _log(conn, media["id"], "读", lba, mapped["phys_no"], block["payload"] if block else "", "读出")
    return read_view(conn, lba)


def write_lba(conn, lba: int, payload: str, cut: bool) -> dict:
    media = media_one(conn)
    if media["frozen"] == "是" and not cut:
        mapped = map_of(conn, media["id"], lba)
        block = block_at(conn, media["id"], mapped["phys_no"]) if mapped else None
        if block and block["kind"] == "已坏":
            raise HTTPException(409, "映射已冻结，拒迁")
    mapped = map_of(conn, media["id"], lba)
    if mapped is None:
        raise HTTPException(404, "逻辑号不在盘上")
    block = block_at(conn, media["id"], mapped["phys_no"])
    if block is None:
        raise HTTPException(404, "映射指向的物理块不在")
    rules = rules_one(conn)
    wear_force = block["wear"] >= rules["wear_limit"] and block["kind"] == "在用"
    need_move = cut or block["kind"] == "已坏" or wear_force
    if need_move:
        spare = pick_spare(conn, media["id"])
        if spare is None:
            if rules["exhausted"] == "挤掉最大逻辑号" and not cut:
                victim = conn.execute(
                    "SELECT * FROM map_rows WHERE media_id=? ORDER BY lba DESC LIMIT 1",
                    (media["id"],),
                ).fetchone()
                if victim and victim["lba"] != lba:
                    vblock = block_at(conn, media["id"], victim["phys_no"])
                    conn.execute(
                        "UPDATE blocks SET kind='备用', payload='', soft_hits=0 WHERE id=?",
                        (vblock["id"],),
                    )
                    conn.execute("DELETE FROM map_rows WHERE id=?", (victim["id"],))
                    _trail(conn, media["id"], "挤号", victim["lba"], victim["phys_no"], None, "耗尽挤号")
                    spare = pick_spare(conn, media["id"])
            if spare is None:
                _log(conn, media["id"], "写", lba, block["phys_no"], payload, "备块已尽")
                raise HTTPException(409, "备块已尽，映射未改")
        old_phys = block["phys_no"]
        if cut:
            conn.execute("UPDATE blocks SET payload=? WHERE id=?", (payload, block["id"]))
            if block["kind"] == "在用":
                conn.execute("UPDATE blocks SET kind='残留' WHERE id=?", (block["id"],))
            conn.execute(
                "UPDATE blocks SET kind='落空', payload='' WHERE id=?",
                (spare["id"],),
            )
            conn.execute(
                "UPDATE map_rows SET phys_no=?, generation=generation+1, align='错位' WHERE id=?",
                (spare["phys_no"], mapped["id"]),
            )
            _log(conn, media["id"], "写", lba, spare["phys_no"], payload, "半截")
            _trail(conn, media["id"], "半截", lba, old_phys, spare["phys_no"], "映射指空")
            _proj(conn, media["id"], "半截", lba, f"物{old_phys}有字节·物{spare['phys_no']}空")
            if block["kind"] in ("在用", "残留", "已坏"):
                _queue_erase(conn, media["id"], old_phys)
        else:
            conn.execute(
                "UPDATE blocks SET kind='在用', payload=?, wear=wear+1, soft_hits=0 WHERE id=?",
                (payload, spare["id"]),
            )
            if block["kind"] == "在用":
                conn.execute("UPDATE blocks SET kind='残留' WHERE id=?", (block["id"],))
                _queue_erase(conn, media["id"], old_phys)
            elif block["kind"] == "已坏":
                pass
            conn.execute(
                "UPDATE map_rows SET phys_no=?, generation=generation+1, align='对齐' WHERE id=?",
                (spare["phys_no"], mapped["id"]),
            )
            why = "磨损先迁" if wear_force and block["kind"] != "已坏" else "迁写"
            _log(conn, media["id"], "写", lba, spare["phys_no"], payload, why)
            _trail(conn, media["id"], why, lba, old_phys, spare["phys_no"], payload)
            _proj(conn, media["id"], "映射", lba, f"逻{lba}→物{spare['phys_no']}")
    else:
        conn.execute(
            "UPDATE blocks SET kind='在用', payload=?, wear=wear+1 WHERE id=?",
            (payload, block["id"]),
        )
        conn.execute("UPDATE map_rows SET align='对齐' WHERE id=?", (mapped["id"],))
        _log(conn, media["id"], "写", lba, block["phys_no"], payload, "直写")
    return read_view(conn, lba)


def verify_readback(conn, lba: int) -> dict:
    view = read_lba(conn, lba, soft=False)
    media = media_one(conn)
    ok = view["align"] == "对齐" and view["payload"] != ""
    _proj(conn, media["id"], "读回", lba, "通过" if ok else "失败")
    if not ok and view["align"] == "错位":
        return {**view, "verify": "失败"}
    return {**view, "verify": "通过" if ok else "失败"}


def mark_bad(conn, phys_no: int) -> dict:
    media = media_one(conn)
    block = block_at(conn, media["id"], phys_no)
    if block is None:
        raise HTTPException(404, "物理块不在")
    if block["kind"] == "已坏":
        raise HTTPException(409, "这块已经是坏块")
    conn.execute("UPDATE blocks SET kind='已坏' WHERE id=?", (block["id"],))
    _trail(conn, media["id"], "标坏", None, phys_no, None, f"软错{block['soft_hits']}")
    return row_dict(block_at(conn, media["id"], phys_no))


def clear_soft(conn, phys_no: int) -> dict:
    media = media_one(conn)
    block = block_at(conn, media["id"], phys_no)
    if block is None:
        raise HTTPException(404, "物理块不在")
    conn.execute("UPDATE blocks SET soft_hits=0 WHERE id=?", (block["id"],))
    _trail(conn, media["id"], "软错清零", None, phys_no, None, "")
    return row_dict(block_at(conn, media["id"], phys_no))


def set_frozen(conn, frozen: bool) -> dict:
    media = media_one(conn)
    conn.execute(
        "UPDATE media SET frozen=? WHERE id=?",
        ("是" if frozen else "否", media["id"]),
    )
    return row_dict(conn.execute("SELECT * FROM media WHERE id=?", (media["id"],)).fetchone())


def face(conn) -> list[dict]:
    media = media_one(conn)
    blocks = conn.execute(
        "SELECT * FROM blocks WHERE media_id=? ORDER BY phys_no",
        (media["id"],),
    ).fetchall()
    maps = conn.execute(
        "SELECT lba, phys_no, align, generation FROM map_rows WHERE media_id=?",
        (media["id"],),
    ).fetchall()
    by_phys = {m["phys_no"]: m for m in maps}
    out = []
    for block in blocks:
        pointed = by_phys.get(block["phys_no"])
        out.append({
            "phys_no": block["phys_no"],
            "kind": block["kind"],
            "payload": block["payload"],
            "wear": block["wear"],
            "soft_hits": block["soft_hits"],
            "lba": pointed["lba"] if pointed else None,
            "align": pointed["align"] if pointed else "",
            "generation": pointed["generation"] if pointed else None,
        })
    return out


def list_bad(conn) -> list[dict]:
    media = media_one(conn)
    rows = conn.execute(
        "SELECT * FROM blocks WHERE media_id=? AND kind='已坏' ORDER BY phys_no",
        (media["id"],),
    ).fetchall()
    return [row_dict(r) for r in rows]


def list_spare(conn) -> list[dict]:
    media = media_one(conn)
    rows = conn.execute(
        "SELECT * FROM blocks WHERE media_id=? AND kind IN ('备用','落空') ORDER BY phys_no",
        (media["id"],),
    ).fetchall()
    return [row_dict(r) for r in rows]


def list_map(conn) -> list[dict]:
    media = media_one(conn)
    rows = conn.execute(
        "SELECT * FROM map_rows WHERE media_id=? ORDER BY lba",
        (media["id"],),
    ).fetchall()
    return [row_dict(r) for r in rows]


def list_inflight(conn) -> list[dict]:
    media = media_one(conn)
    rows = conn.execute(
        "SELECT * FROM map_rows WHERE media_id=? AND align='错位' ORDER BY lba",
        (media["id"],),
    ).fetchall()
    return [row_dict(r) for r in rows]


def list_wear(conn) -> list[dict]:
    media = media_one(conn)
    rows = conn.execute(
        "SELECT phys_no, kind, wear, soft_hits, payload FROM blocks WHERE media_id=? ORDER BY wear DESC, phys_no",
        (media["id"],),
    ).fetchall()
    limit = rules_one(conn)["wear_limit"]
    return [{**row_dict(r), "wear_limit": limit} for r in rows]


def list_erase(conn) -> list[dict]:
    media = media_one(conn)
    rows = conn.execute(
        "SELECT * FROM erase_jobs WHERE media_id=? ORDER BY id DESC LIMIT 80",
        (media["id"],),
    ).fetchall()
    return [row_dict(r) for r in rows]


def run_erase(conn, job_id: int) -> dict:
    media = media_one(conn)
    job = conn.execute(
        "SELECT * FROM erase_jobs WHERE id=? AND media_id=?",
        (job_id, media["id"]),
    ).fetchone()
    if job is None:
        raise HTTPException(404, "擦除行不在")
    if job["state"] != "待擦":
        raise HTTPException(409, "不是待擦")
    conn.execute(
        "UPDATE blocks SET kind='备用', payload='', soft_hits=0, wear=wear+1 WHERE media_id=? AND phys_no=?",
        (media["id"], job["phys_no"]),
    )
    conn.execute("UPDATE erase_jobs SET state='已擦', at=? WHERE id=?", (now_iso(), job_id))
    _trail(conn, media["id"], "擦除", None, job["phys_no"], job["phys_no"], "出队擦完")
    return row_dict(conn.execute("SELECT * FROM erase_jobs WHERE id=?", (job_id,)).fetchone())


def list_trail(conn) -> list[dict]:
    media = media_one(conn)
    rows = conn.execute(
        "SELECT * FROM trail_events WHERE media_id=? ORDER BY id DESC LIMIT 80",
        (media["id"],),
    ).fetchall()
    return [row_dict(r) for r in rows]


def list_verify(conn) -> list[dict]:
    media = media_one(conn)
    rows = conn.execute(
        "SELECT * FROM verify_proj WHERE media_id=? ORDER BY id DESC LIMIT 80",
        (media["id"],),
    ).fetchall()
    return [row_dict(r) for r in rows]


def refresh_verify(conn) -> list[dict]:
    media = media_one(conn)
    maps = list_map(conn)
    for row in maps:
        block = block_at(conn, media["id"], row["phys_no"])
        payload = block["payload"] if block else ""
        note = f"物{row['phys_no']}·{row['align']}·{payload or '空'}"
        _proj(conn, media["id"], "册面", row["lba"], note)
    return list_verify(conn)

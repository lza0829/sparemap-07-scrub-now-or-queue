"""迁后旧块收口——共享测试夹具。

每个用例使用独立临时 SQLite 文件，互不污染；直接驱动服务层
（app.services.remap），与生产共用同一份事务/收口逻辑。
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import app.config as cfg  # noqa: E402
import app.db as dbm  # noqa: E402
from app.db import connect, init_schema  # noqa: E402
from app.seed import _fill_media  # noqa: E402

MAIN = 1   # 主存卡（seed 顺序：主存卡先插）
SUB = 2    # 副卡
SEEDED_BAD_LBA = 2  # 种子里的旧坏逻辑号（phys 2 已坏，映射到首个备块 12）


@pytest.fixture
def make_db(tmp_path, monkeypatch):
    """返回一个按指定擦除听法初始化好的连接工厂。"""
    def _make(scrub: str = "入队擦", *, main_data=12, main_spare=4):
        db_file = tmp_path / f"db_{scrub}_{len(list(tmp_path.glob('db_*')))}.db"
        monkeypatch.setattr(cfg, "DB_PATH", db_file)
        monkeypatch.setattr(dbm, "DB_PATH", db_file)
        conn = connect()
        init_schema(conn)
        _fill_media(conn, "主存卡", main_data, main_spare, "是", SEEDED_BAD_LBA)
        _fill_media(conn, "副卡", 8, 3, "否", None)
        conn.execute(
            "INSERT INTO block_rules(pick,exhausted,soft_limit,scrub,wear_limit)"
            " VALUES (?,?,?,?,?)",
            ("最小空闲号", "拒写", 3, scrub, 5),
        )
        conn.commit()
        return conn

    return _make


# ---- 读数小帮手：全部按物理号/介质号检索，不按行序猜 ----

def block(conn, media_id, phys_no):
    row = conn.execute(
        "SELECT * FROM blocks WHERE media_id=? AND phys_no=?",
        (media_id, phys_no),
    ).fetchone()
    return dict(row) if row is not None else None


def erase_job(conn, media_id, phys_no):
    row = conn.execute(
        "SELECT * FROM erase_jobs WHERE media_id=? AND phys_no=? ORDER BY id DESC LIMIT 1",
        (media_id, phys_no),
    ).fetchone()
    return dict(row) if row is not None else None


def erase_rows(conn, media_id):
    return [
        dict(r)
        for r in conn.execute(
            "SELECT phys_no,state FROM erase_jobs WHERE media_id=? ORDER BY id",
            (media_id,),
        ).fetchall()
    ]


def spare_count(conn, media_id=MAIN):
    return conn.execute(
        "SELECT COUNT(*) AS n FROM blocks WHERE media_id=? AND kind='备用'",
        (media_id,),
    ).fetchone()["n"]


def map_row(conn, media_id, lba):
    row = conn.execute(
        "SELECT * FROM map_rows WHERE media_id=? AND lba=?", (media_id, lba)
    ).fetchone()
    return dict(row) if row is not None else None


def force_wear_move(conn, lba):
    """把某在用逻辑号对应物理块的磨损顶到阈值，使下一次普通写入走磨损先迁。"""
    m = map_row(conn, MAIN, lba)
    conn.execute(
        "UPDATE blocks SET wear=(SELECT wear_limit FROM block_rules) "
        "WHERE media_id=? AND phys_no=?",
        (MAIN, m["phys_no"]),
    )
    conn.commit()
    return m["phys_no"]

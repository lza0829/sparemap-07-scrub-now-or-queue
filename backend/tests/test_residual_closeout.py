"""迁后旧块收口——一次只听一种：立刻擦 / 入队擦。

口径（错账判定）：
- 听立刻擦：迁写成功返回时，旧物理块已是「备用」且字节空，擦除页对应行「已擦」，
  备块计数立刻加回。
- 听入队擦：迁写成功返回时，旧物理块仍是「残留」，擦除页多一条「待擦」，
  备块计数先不加回；直到点「执行擦除」才回收为备用并加回。
- 同一实现一次只允许符合其中一种，禁止旧块既已回备用又在盘面挂残留。
"""
from __future__ import annotations

import pytest

from app.db import connect
from app.services import remap
from conftest import MAIN, SUB, SEEDED_BAD_LBA, block, erase_job, erase_rows, force_wear_move, map_row, spare_count


# ---------------------------------------------------------------------------
# 听法 A：入队擦（seed 默认）
# ---------------------------------------------------------------------------

class TestQueueScrub:
    def test_迁写回执同一秒_旧块残留且待擦立即可读_备块先不加(self, make_db):
        conn = make_db("入队擦")
        old_phys = force_wear_move(conn, 0)          # 写前把旧物理号抄格
        before = spare_count(conn)

        view = remap.write_lba(conn, 0, "新字节", cut=False)

        # 迁后立刻切盘面：旧物理号仍是残留，脏数据仍在盘面
        old = block(conn, MAIN, old_phys)
        assert old["kind"] == "残留"
        assert old["payload"] != ""                  # 残留仍挂旧字节，未被说成空
        # 擦除页按物理号检索：同一秒内必须立刻读到「待擦」，不靠多次刷新
        job = erase_job(conn, MAIN, old_phys)
        assert job is not None and job["state"] == "待擦"
        # 备块计数先不加回（新块占一个、旧块未回收）
        assert spare_count(conn) == before - 1
        # 映射已指新块且对齐
        assert view["phys_no"] != old_phys and view["align"] == "对齐"
        assert map_row(conn, MAIN, 0)["phys_no"] == view["phys_no"]

    def test_入队臂_再点一次执行擦除才回收备用并加回_盘面空字节(self, make_db):
        conn = make_db("入队擦")
        old_phys = force_wear_move(conn, 0)
        remap.write_lba(conn, 0, "新字节", cut=False)
        mid = spare_count(conn)
        job = erase_job(conn, MAIN, old_phys)
        assert job["state"] == "待擦"

        done = remap.run_erase(conn, job["id"])

        assert done["state"] == "已擦"
        old = block(conn, MAIN, old_phys)
        assert old["kind"] == "备用" and old["payload"] == ""   # 执行后盘面备用空字节可读
        assert spare_count(conn) == mid + 1                     # 此刻才加回备块
        assert erase_job(conn, MAIN, old_phys)["state"] == "已擦"

    def test_未执行擦除前_备块不得提前加回(self, make_db):
        conn = make_db("入队擦")
        old_phys = force_wear_move(conn, 0)
        before = spare_count(conn)
        remap.write_lba(conn, 0, "x", cut=False)
        # 没有任何「执行擦除」动作，计数不得自行回弹
        assert spare_count(conn) == before - 1
        assert block(conn, MAIN, old_phys)["kind"] == "残留"


# ---------------------------------------------------------------------------
# 听法 B：立刻擦
# ---------------------------------------------------------------------------

class TestImmediateScrub:
    def test_迁写返回时旧块已备用字节空_行已擦_备块立刻加回(self, make_db):
        conn = make_db("立刻擦")
        old_phys = force_wear_move(conn, 0)
        before = spare_count(conn)

        view = remap.write_lba(conn, 0, "新字节", cut=False)

        old = block(conn, MAIN, old_phys)
        assert old["kind"] == "备用" and old["payload"] == ""   # 回执落地即备用且空
        job = erase_job(conn, MAIN, old_phys)
        assert job is not None and job["state"] == "已擦"        # 同一秒行已擦，非待擦
        assert spare_count(conn) == before                       # 备块计数立刻加回（占一补一）
        assert view["phys_no"] != old_phys

    def test_立刻擦臂_不存在待擦行_无需再点执行(self, make_db):
        conn = make_db("立刻擦")
        old_phys = force_wear_move(conn, 0)
        remap.write_lba(conn, 0, "x", cut=False)
        rows = erase_rows(conn, MAIN)
        assert all(r["state"] == "已擦" for r in rows)           # 不得出现待擦
        # 已擦行不能再执行
        job = erase_job(conn, MAIN, old_phys)
        with pytest.raises(Exception):
            remap.run_erase(conn, job["id"])


# ---------------------------------------------------------------------------
# 一次只听一种：禁止错账
# ---------------------------------------------------------------------------

class TestNoDoubleBook:
    def test_入队擦_旧块不得既残留又被算成备用(self, make_db):
        conn = make_db("入队擦")
        old_phys = force_wear_move(conn, 0)
        remap.write_lba(conn, 0, "x", cut=False)
        kind = block(conn, MAIN, old_phys)["kind"]
        state = erase_job(conn, MAIN, old_phys)["state"]
        # 入队擦：残留 + 待擦 必须同侧成立，绝不能是 备用/已擦
        assert (kind, state) == ("残留", "待擦")

    def test_立刻擦_回执不得宣称已擦而页仍待擦(self, make_db):
        conn = make_db("立刻擦")
        old_phys = force_wear_move(conn, 0)
        remap.write_lba(conn, 0, "x", cut=False)
        kind = block(conn, MAIN, old_phys)["kind"]
        state = erase_job(conn, MAIN, old_phys)["state"]
        # 回执口径=立刻擦，则必须 备用+已擦；若页仍是待擦即错账，不得用稍后刷新原谅
        assert (kind, state) == ("备用", "已擦")


# ---------------------------------------------------------------------------
# 半截（cut）迁写后的收口
# ---------------------------------------------------------------------------

class TestCutScrub:
    def test_入队擦_半截后旧块残留_新块落空空字节_映射错位_待擦(self, make_db):
        conn = make_db("入队擦")
        old_phys = map_row(conn, MAIN, 1)["phys_no"]
        before = spare_count(conn)

        view = remap.write_lba(conn, 1, "半截字节", cut=True)

        assert view["align"] == "错位"
        old = block(conn, MAIN, old_phys)
        assert old["kind"] == "残留" and old["payload"] == "半截字节"
        new = block(conn, MAIN, view["phys_no"])
        assert new["kind"] == "落空" and new["payload"] == ""     # 映射指空，新块空字节
        assert map_row(conn, MAIN, 1)["align"] == "错位"
        assert erase_job(conn, MAIN, old_phys)["state"] == "待擦"
        assert spare_count(conn) == before - 1

    def test_半截待擦_执行一次后变备用空字节并加回(self, make_db):
        conn = make_db("入队擦")
        old_phys = map_row(conn, MAIN, 1)["phys_no"]
        remap.write_lba(conn, 1, "半截字节", cut=True)
        job = erase_job(conn, MAIN, old_phys)
        remap.run_erase(conn, job["id"])
        old = block(conn, MAIN, old_phys)
        assert old["kind"] == "备用" and old["payload"] == ""

    def test_立刻擦_半截返回即回收旧块(self, make_db):
        conn = make_db("立刻擦")
        old_phys = map_row(conn, MAIN, 1)["phys_no"]
        remap.write_lba(conn, 1, "半截字节", cut=True)
        assert block(conn, MAIN, old_phys)["kind"] == "备用"
        assert erase_job(conn, MAIN, old_phys)["state"] == "已擦"


# ---------------------------------------------------------------------------
# 擦除执行半截失败回退：不得既已擦又仍待擦
# ---------------------------------------------------------------------------

class TestEraseRollback:
    def test_水位擦除半7失败_事务回滚_残留块保持残留且行单态待擦(self, make_db, monkeypatch):
        conn = make_db("入队擦")
        old_phys = force_wear_move(conn, 0)
        remap.write_lba(conn, 0, "x", cut=False)
        job_id = erase_job(conn, MAIN, old_phys)["id"]
        conn.commit()

        # 在 run_erase 内部：块 UPDATE 已发出、擦除行 UPDATE 调 now_iso 时注入失败
        class HalfSevenFail(Exception):
            pass

        def boom():
            raise HalfSevenFail("水位擦除半7失败")

        monkeypatch.setattr(remap, "now_iso", boom)
        with pytest.raises(HalfSevenFail):
            # 走生产的 db() 事务上下文，异常须整体回滚
            from app.db import db
            with db() as cx:
                remap.run_erase(cx, job_id)

        old = block(conn, MAIN, old_phys)
        assert old["kind"] == "残留" and old["payload"] != ""     # 没被改成备用
        states = {r["state"] for r in erase_rows(conn, MAIN) if r["phys_no"] == old_phys}
        assert states == {"待擦"}                                  # 单态，绝不既已擦又待擦

    def test_回退后再执行_可正常收口(self, make_db):
        conn = make_db("入队擦")
        old_phys = force_wear_move(conn, 0)
        remap.write_lba(conn, 0, "x", cut=False)
        job_id = erase_job(conn, MAIN, old_phys)["id"]
        conn.commit()
        # 回退之后那条待擦仍可被正常执行
        done = remap.run_erase(conn, job_id)
        assert done["state"] == "已擦"
        assert block(conn, MAIN, old_phys)["kind"] == "备用"


# ---------------------------------------------------------------------------
# 连续两笔迁写：收口听法必须相同
# ---------------------------------------------------------------------------

class TestTwoMovesSamePolicy:
    def test_入队擦_连续两笔旧块都残留待擦_均未提前加回(self, make_db):
        conn = make_db("入队擦")
        before = spare_count(conn)
        seen = []
        for lba in (4, 5):
            old_phys = force_wear_move(conn, lba)
            remap.write_lba(conn, lba, f"W{lba}", cut=False)
            # 每笔写完当下核对该笔旧块收口态（入队擦：残留+待擦）
            seen.append((
                old_phys,
                block(conn, MAIN, old_phys)["kind"],
                erase_job(conn, MAIN, old_phys)["state"],
            ))
        assert seen == [(4, "残留", "待擦"), (5, "残留", "待擦")]   # 两笔听法相同
        assert spare_count(conn) == before - 2                      # 两笔都没提前加回

    def test_立刻擦_连续两笔旧块写完当下都备用已擦_计数逐笔加回(self, make_db):
        conn = make_db("立刻擦")
        before = spare_count(conn)
        seen = []
        for lba in (4, 5):
            old_phys = force_wear_move(conn, lba)
            remap.write_lba(conn, lba, f"W{lba}", cut=False)
            # 每笔写完当下核对该笔旧块：立刻擦即备用+已擦
            seen.append((
                old_phys,
                block(conn, MAIN, old_phys)["kind"],
                erase_job(conn, MAIN, old_phys)["state"],
            ))
            # 立刻擦逐笔加回，每笔净额都不改变备块数（占一补一）
            assert spare_count(conn) == before
        assert seen == [(4, "备用", "已擦"), (5, "备用", "已擦")]   # 两笔听法相同
        # 注：块规取最小空闲号，第二笔可能复用第一笔刚回收的物理块，
        # 因此不在循环外对旧物理号做终态断言；收口态以“每笔写完当下”为准。


# ---------------------------------------------------------------------------
# 隔离：副卡擦除队不被主卡迁写带出；旧坏逻辑号不被误擦
# ---------------------------------------------------------------------------

class TestIsolation:
    def test_主卡迁写_副卡擦除队不凭空多行(self, make_db):
        conn = make_db("入队擦")
        before_sub = len(erase_rows(conn, SUB))
        force_wear_move(conn, 0)
        remap.write_lba(conn, 0, "x", cut=False)
        assert len(erase_rows(conn, SUB)) == before_sub           # 副卡行数前后相等

    def test_逻辑号2旧坏块_不因本次迁写被擦_保持已坏且无擦除行(self, make_db):
        conn = make_db("入队擦")
        bad_phys = map_row(conn, MAIN, SEEDED_BAD_LBA)["phys_no"]  # 种子：映射已指到备块12
        seeded_bad_block = 2                                        # 原物理块 2 是旧坏块
        # 对另一个在用块做一次迁写，制造擦除活动
        force_wear_move(conn, 0)
        remap.write_lba(conn, 0, "x", cut=False)
        bad = block(conn, MAIN, seeded_bad_block)
        assert bad["kind"] == "已坏" and bad["payload"] == "旧样2"
        assert erase_job(conn, MAIN, seeded_bad_block) is None     # 旧坏块没有擦除行
        # 逻辑号2 的映射不被这次迁写带动
        assert map_row(conn, MAIN, SEEDED_BAD_LBA)["phys_no"] == bad_phys

    def test_对已坏逻辑号写入迁走_旧坏块不进擦除队(self, make_db):
        conn = make_db("入队擦")
        # 把 lba0 当前物理块标坏，再对其写入触发迁走
        cur = map_row(conn, MAIN, 0)["phys_no"]
        conn.execute("UPDATE blocks SET kind='已坏' WHERE media_id=? AND phys_no=?", (MAIN, cur))
        conn.commit()
        remap.write_lba(conn, 0, "救回", cut=False)
        assert block(conn, MAIN, cur)["kind"] == "已坏"            # 旧坏块原样保留
        assert erase_job(conn, MAIN, cur) is None                  # 不产生待擦/已擦


# ---------------------------------------------------------------------------
# 核读：不得把残留画成有效对齐；拉起后擦除队与盘面一致
# ---------------------------------------------------------------------------

class TestVerifyAndPersistence:
    def test_核读_残留不得被画成有效字节对齐(self, make_db):
        conn = make_db("入队擦")
        old_phys = force_wear_move(conn, 0)
        remap.write_lba(conn, 0, "新字节", cut=False)
        # 读回看的是映射当前指向（新块、对齐、有字节）=> 通过，不会读到残留旧块
        rb = remap.verify_readback(conn, 0)
        assert rb["verify"] == "通过" and rb["phys_no"] != old_phys
        # 半截错位 => 读回失败，不得判通过
        remap.write_lba(conn, 1, "c", cut=True)
        assert remap.verify_readback(conn, 1)["verify"] == "失败"
        # 盘面/核读视图里，残留块仍挂旧字节，但没有任何对齐映射指向它
        remap.refresh_verify(conn)
        face_row = next(r for r in remap.face(conn) if r["phys_no"] == old_phys)
        assert face_row["kind"] == "残留"
        assert face_row["payload"] != ""        # 旧字节还在盘面
        assert face_row["align"] == ""          # 但不被画成“对齐”的有效数据
        assert face_row["lba"] is None

    def test_重新拉起_擦除队与盘面残留一致(self, make_db):
        conn = make_db("入队擦")
        old_phys = force_wear_move(conn, 6)
        remap.write_lba(conn, 6, "P6", cut=False)
        conn.commit()
        conn.close()
        # 模拟服务重启：新连接读同一数据文件
        conn2 = connect()
        face = block(conn2, MAIN, old_phys)
        job = erase_job(conn2, MAIN, old_phys)
        assert face["kind"] == "残留" and face["payload"] != ""
        assert job["state"] == "待擦"
        conn2.close()


# ---------------------------------------------------------------------------
# 块规擦除时机只作旁证：返回当前 scrub 听法，不替代上面的分叉断言
# ---------------------------------------------------------------------------

class TestRulesAsSideEvidence:
    def test_块规记录当前擦除听法(self, make_db):
        conn = make_db("入队擦")
        rules = conn.execute("SELECT scrub FROM block_rules ORDER BY id LIMIT 1").fetchone()
        assert dict(rules)["scrub"] == "入队擦"   # 旁证存档：分叉以盘面/擦除页实测为准

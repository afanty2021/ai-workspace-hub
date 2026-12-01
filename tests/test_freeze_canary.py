"""冻结插件金丝雀（2026-11-30 max 评审 B 席 E4/E5 实验口诀入仓；④ A-I4/A-M14 修根）。

与业务测试无关的独立口诀，逐 API 验证 system/scripts/_freeze_date_plugin.py 的
替身是否生效。只在冻结巡检下运行（FREEZE_ISO 存在；freeze_date_sweep.py 每档
`-p _freeze_date_plugin` 跑 tests/ 时自动带上），普通套件无 FREEZE_ISO → 整体
skip。周检红项含本文件 = 插件自身故障（替身走样/伤到测试），先修插件再谈炸弹；
`--control` 今天对照档同样靠它自证。tests/test_freeze_date_sweep.py 另在普通套件
里用子进程把本文件分别在「冻结」「冻结+跨午夜步进」两种模式下跑一遍锁全绿。

读数约定（FREEZE_ISO 为本地时区 naive ISO）：
- a~e：各时钟 API 的冻结值应恰等于 FREEZE_ISO（任何一条红=该 API 的替身失效/走样）；
- f：白名单外模块（_freeze_canary_helper，from-import 绑定）的 date.today() 也须
  冻结（全局一致版 vs 白名单版）。只读一次钟：读两次在 FLIP_AFTER=2 下第 2 次必翻，
  是口诀自身的假红——B 席 E4 的「f 红」即此，非插件盲区；
- g：盲区自证——date.fromtimestamp(time.time()) 不在替身集合内，仍走真钟（绿=盲区
  存在）。A-M14：原 FakeDate.fromtimestamp 在 3.11 下调用即 TypeError，本条当时红；
- h：isinstance 语义——算术结果（真类实例）对被替换的 datetime/date 名字仍判 True；
- i/j：逐用例计数归零（i 读 2 次钟，j 读 1 次并断言仍是 t0；FLIP_AFTER=2 下 j 红=归零失效）；
- k：跨午夜步进（FLIP_AFTER=2 时第 2 次读应翻到 FLIP_TO；未配 FLIP 时恒绿）。
"""
from __future__ import annotations

import os
import time as _t
from datetime import date, datetime, timedelta  # 运行期名字（插件打补丁后=假类）
from datetime import datetime as _RealCls       # 收集期真类：属性名不在替换面内
from datetime import timezone as _RealTZ        # 同上
from zoneinfo import ZoneInfo

import pytest

import _freeze_canary_helper as canary_helper

pytestmark = pytest.mark.skipif(
    not os.environ.get("FREEZE_ISO"),
    reason="仅冻结巡检下运行（freeze_date_sweep.py -p _freeze_date_plugin）")


def _exp():
    return _RealCls.fromisoformat(os.environ["FREEZE_ISO"])


def test_a_date_today_frozen():
    assert date.today() == _exp().date(), f"date.today()={date.today()} 期望 {_exp().date()}"


def test_b_datetime_now_frozen():
    assert datetime.now() == _exp(), f"datetime.now()={datetime.now()}"


def test_c_datetime_today_midnight():
    want = _exp().replace(hour=0, minute=0, second=0, microsecond=0)
    assert datetime.today() == want, f"datetime.today()={datetime.today()}"


def test_d_utcnow_is_frozen_local_as_utc():
    want = _exp().astimezone(_RealTZ.utc).replace(tzinfo=None)
    assert datetime.utcnow() == want, f"datetime.utcnow()={datetime.utcnow()} 期望 {want}"


def test_e_now_with_tz_converted():
    dt = datetime.now(ZoneInfo("Asia/Shanghai"))
    assert dt.utcoffset() == timedelta(hours=8), f"utcoffset={dt.utcoffset()}"
    want = _exp().astimezone(ZoneInfo("Asia/Shanghai")).replace(tzinfo=None)
    assert dt.replace(tzinfo=None) == want, f"{dt} 期望墙钟 {want}"


def test_f_helper_module_clock_frozen():
    got = canary_helper.today()
    assert got == _exp().date(), (
        f"白名单外模块 date.today()={got}（全局不一致：该模块绑定未被替换）")


def test_g_blindspot_fromtimestamp_time_time_not_frozen():
    # 盲区自证：本条绿 = time.time()/fromtimestamp 口径未被冻结（扫描对这类时钟是盲区）
    via_ts = date.fromtimestamp(_t.time())
    assert via_ts == _RealCls.now().date(), f"fromtimestamp(time.time())={via_ts} 被冻结了？"
    # 带 tz 的换算同样可用（A-M14：原实现在 3.11 下调用即 TypeError）
    assert date.fromtimestamp(0, tz=_RealTZ.utc).isoformat() == "1970-01-01"


def test_h_type_identity_semantics():
    x = datetime.now() + timedelta(days=1)
    assert isinstance(x, datetime) and isinstance(x, date), type(x)
    y = date.today() + timedelta(days=1)
    assert isinstance(y, date), type(y)
    z = _RealCls.now()
    assert isinstance(z, datetime) and isinstance(z, date), "真类实例对假名的 isinstance 应为 True"


def test_i_reset_reads_two():
    date.today()
    date.today()


def test_j_reset_reads_one_expect_t0():
    assert date.today() == _exp().date(), f"逐用例计数未归零：第 1 次读已翻到 {date.today()}"


def test_k_flip_second_read():
    d1 = date.today()
    d2 = date.today()
    if os.environ.get("FREEZE_FLIP_TO") and os.environ.get("FREEZE_FLIP_AFTER") == "2":
        assert d1 != d2, f"FLIP_AFTER=2 下第 2 次读未翻转：{d1} {d2}"
    else:
        assert d1 == d2

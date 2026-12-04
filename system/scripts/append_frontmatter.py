#!/usr/bin/env python3
"""向 Markdown frontmatter 的列表/映射字段安全追加项——替代手工 Edit。

修根背景（2026-11-13，EXP-20261108-01 同日两案）：手工 Edit frontmatter
列表时缩进不一致，PyYAML 把缩进错位项静默折叠成单字符串（'A - B - C'），
parse 不报错、项数变少。本工具三点保证：

1. 只重写目标字段块，其余字节不动；
2. 新项缩进继承本块既有首项（列首 0 缩进与 2 缩进两种仓库风格都兼容，
   新建列表统一列首 0 缩进，与 yaml.safe_dump 默认一致）；
3. 写出后跑 check_list_integrity + 项数复验（追加后列表项数必须恰好 +N），
   任何异常响亮失败，不落半成品。

用法：
    # 列表追加（--item 可重复）
    python system/scripts/append_frontmatter.py wiki/explorations/X.md \
        --list ticker --item 002714.SZ --item 02714.HK

    # 嵌套映射追加（如 entity_salience，--entry 可重复）
    python system/scripts/append_frontmatter.py wiki/explorations/X.md \
        --map entity_salience --entry 002714.SZ=core --entry 02714.HK=core

    # 预览不落盘
    ... --dry-run

字段选择器契约：**一次调用只配一个 --list 或 --map，多字段分多次调用**。
2026-11-15 第 1 案（伊利落卡）、2026-12-02 第 2 案（迈威落卡）坐实：重复
--list/--map 或两者混用时 argparse 末值生效，所有 --item/--entry 静默错归
最后一个字段——项数校验拦不住（总数对、归属错）。第 2 案修根（硬规则
「第 2 次禁止再打补丁」触发）：_StoreOnce action 在 parse 阶段对「同一选择
器重复」「--list 与 --map 混用」响亮报错（exit 2），不落盘。

参数配对契约（2026-12-02 晚场 max 评审 A-M3 修根）：--list 只配 --item、--map
只配 --entry。跨模式冗余参数（--list+--entry / --map+--item）、选择器空串
（--list ""）、选择器缺值参数（--list 无 --item / --map 无 --entry）一律 parse
阶段 exit 2 不落盘；Python API append_to_file() 在动文件之前执行同一份契约
（list_field 与 map_field 互斥 / 空选择器 / 缺值参数），不依赖 CLI 层检查。

幂等：待加项已存在则跳过并提示，不产生重复项。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import yaml  # noqa: E402

from frontmatter_parse import check_list_integrity  # noqa: E402

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.DOTALL)
_TOP_KEY_RE = re.compile(r"^[A-Za-z_][\w-]*:")


def _list_items(payload: dict, field: str) -> list:
    value = payload.get(field)
    if isinstance(value, list):
        return [item for item in value]
    return []


def _dump_scalar(value: str) -> str:
    """safe_dump 出单行标量：剥掉文档级裸标量后附的显式结束符 `...` 与换行。"""
    dumped = yaml.safe_dump(value, allow_unicode=True, default_flow_style=False)
    return dumped.strip().removesuffix("...").rstrip("\n")


def _render_scalar(value: str) -> str:
    """把列表项渲染为 YAML 标量行（带 `- ` 前缀）。

    裸拼 `- {it}` 对含 `: `、`[x]`、`*ref`、`#` 等特殊字符的项会被解析成
    dict/list/注释/别名，且项数复验（只比 len）与折叠指纹检查（只查 str 项）
    都拦不住——round-trip 不等时改为 safe_dump 加引号。探测用标量上下文
    （safe_load(value)），不要把候选拼成 `- value` 再解析（那是序列，永不相等）。
    """
    if _parses_as_same_str(value):
        return f"- {value}"
    return f"- {_dump_scalar(value)}"


def _render_map_scalar(value: str) -> str:
    """同 _render_scalar，用于映射的 key/value（无 `- ` 前缀）。"""
    if _parses_as_same_str(value):
        return value
    return _dump_scalar(value)


def _parses_as_same_str(value: str) -> bool:
    try:
        parsed = yaml.safe_load(value)
    except yaml.YAMLError:
        return False
    return isinstance(parsed, str) and parsed == value


def _split_inline_list(inner: str) -> list[str]:
    """切分内联列表 `key: [a, b, 'c, d']` 的内容：引号内的逗号不切。"""
    pieces: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    for ch in inner:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
            buf.append(ch)
        elif ch == ",":
            pieces.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if buf:
        pieces.append("".join(buf).strip())
    # 剥外层成对引号：内容值交给 _render_scalar 按需重新安全加引号
    out = []
    for p in pieces:
        if len(p) >= 2 and p[0] == p[-1] and p[0] in "'\"":
            p = p[1:-1]
        out.append(p)
    return [p for p in out if p]


def append_to_file(
    path: Path,
    *,
    list_field: str | None = None,
    items: list[str] | None = None,
    map_field: str | None = None,
    entries: list[tuple[str, str]] | None = None,
    dry_run: bool = False,
) -> dict:
    # 参数契约在动文件之前裁决，CLI 与 Python API 共用同一份（2026-12-02 晚场 max
    # 评审 A-M3 修根）：①一次只配一个字段——list_field 与 map_field 互斥（API 层
    # 此前无互斥，两者并传会先后各写一段）；②选择器空串等同非法——`--list ""`
    # 此前靠 truthy 混用检查的假值绕过，与 --map 并传后拼出非法空键 `:`，只靠
    # YAML 复验兜底；③值参数配对——list 无 items / map 无 entries 此前是静默
    # 空转（返回 written=False、exit 0），与「错归写盘」同属静默失败家族。
    if list_field is not None and map_field is not None:
        raise SystemExit("ERROR: list_field 与 map_field 不能同时指定（一次只配一个字段）")
    if list_field is not None and not list_field.strip():
        raise SystemExit("ERROR: list_field 不能为空")
    if map_field is not None and not map_field.strip():
        raise SystemExit("ERROR: map_field 不能为空")
    if list_field is not None and not items:
        raise SystemExit("ERROR: --list 需要 --item")
    if map_field is not None and not entries:
        raise SystemExit("ERROR: --map 需要 --entry KEY=VALUE")
    # ④ 值空值家族（2026-12-03 max 评审 C-M2 修根，覆盖 4 形态+API）：空串/纯空白 item、
    # 空键/空值 entry 一律非法——此前 `not args.item` 对 [""] 为假值放行、`=` 检查只验
    # 分隔符不验两侧，空值写进 frontmatter 属「错归写盘」家族，靠 YAML 复验兜底=静默失败。
    for value in items or ():
        if not isinstance(value, str):
            # Python API 传非字符串（如 [3]）：同样在动文件前裁决，不等到 .strip() 抛 AttributeError
            raise SystemExit(f"ERROR: --item 须为字符串（收到 {type(value).__name__}：{value!r}）")
        if not value.strip():
            raise SystemExit(f"ERROR: --item 不能为空串或纯空白（收到 {value!r}）")
    for entry in entries or ():
        if not isinstance(entry, (tuple, list)) or len(entry) != 2:
            raise SystemExit(f"ERROR: --entry 须为（键, 值）二元组（收到 {entry!r}）")
        key, value = entry
        if not isinstance(key, str) or not isinstance(value, str):
            raise SystemExit(f"ERROR: --entry 的键与值须为字符串（收到 {key!r}={value!r}）")
        if not key.strip():
            raise SystemExit(f"ERROR: --entry 的键不能为空（收到 {key!r}={value!r}）")
        if not value.strip():
            raise SystemExit(f"ERROR: --entry 的值不能为空串或纯空白（收到 {key!r}={value!r}）")

    # 保留 BOM 与换行风格（读侧 utf-8-sig + universal newlines 会剥掉二者，写出前还原）
    raw_bytes = path.read_bytes()
    has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
    text = raw_bytes.decode("utf-8-sig")
    has_crlf = "\r\n" in text
    text = text.replace("\r\n", "\n")
    match = _FRONTMATTER_RE.match(text)
    if not match:
        raise SystemExit(f"ERROR: {path.name} 无 frontmatter")
    raw = match.group(1)
    body = text[match.end() :]
    try:
        payload = yaml.safe_load(raw) or {}
    except yaml.YAMLError as exc:
        raise SystemExit(f"ERROR: frontmatter 不是合法 YAML：{exc}")

    lines = raw.split("\n")
    applied: list[str] = []
    skipped: list[str] = []

    def field_block_range(field: str) -> tuple[int, int] | None:
        """返回字段块 [起始行号, 结束行号(不含下一顶层 key)]；None=字段不存在。"""
        start = None
        for idx, line in enumerate(lines):
            if _TOP_KEY_RE.match(line) and line.split(":", 1)[0] == field:
                start = idx
                break
        if start is None:
            return None
        end = len(lines)
        for idx in range(start + 1, len(lines)):
            if _TOP_KEY_RE.match(lines[idx]):
                end = idx
                break
        return start, end

    # ── 列表追加 ─────────────────────────────────────────────
    if list_field is not None:
        existing = [str(v) for v in _list_items(payload, list_field)]
        current_value = payload.get(list_field)
        if current_value is not None and not isinstance(current_value, list):
            raise SystemExit(
                f"ERROR: 字段 {list_field} 是标量（{current_value!r}），"
                "手工转列表后再用本工具"
            )
        new_items = [it for it in (items or []) if it not in existing]
        skipped = [it for it in (items or []) if it in existing]
        if new_items:
            block = field_block_range(list_field)
            if block is None:
                # 新建字段：追加到 frontmatter 末尾，列首 0 缩进
                insert_at = len(lines)
                while insert_at > 0 and not lines[insert_at - 1].strip():
                    insert_at -= 1
                addition = [f"{list_field}:"] + [_render_scalar(it) for it in new_items]
                lines[insert_at:insert_at] = addition
            else:
                start, end = block
                block_lines = lines[start:end]
                item_lines = [ln for ln in block_lines[1:] if re.match(r"^\s*-\s", ln)]
                inline = re.match(r"^[A-Za-z_][\w-]*:\s*\[(.*)\]\s*$", block_lines[0])
                if inline is not None:
                    # 内联列表转块式（保序）
                    inner = inline.group(1).strip()
                    rendered = [f"{list_field}:"]
                    if inner:
                        rendered += [_render_scalar(piece) for piece in _split_inline_list(inner)]
                    rendered += [_render_scalar(it) for it in new_items]
                    lines[start:end] = rendered
                else:
                    indent = (
                        re.match(r"^(\s*)-", item_lines[0]).group(1)  # type: ignore[union-attr]
                        if item_lines
                        else ""
                    )
                    insert_at = end
                    while insert_at > start + 1 and not lines[insert_at - 1].strip():
                        insert_at -= 1
                    addition = [f"{indent}{_render_scalar(it)}" for it in new_items]
                    lines[insert_at:insert_at] = addition
            applied += [f"{list_field}: {it}" for it in new_items]

    # ── 嵌套映射追加（--entry 可重复）─────────────────────────
    if map_field is not None:
        for key, value in entries:
            current = payload.get(map_field)
            if current is not None and not isinstance(current, dict):
                raise SystemExit(f"ERROR: 字段 {map_field} 不是映射")
            if isinstance(current, dict) and key in current:
                skipped.append(f"{map_field}.{key}（已存在={current[key]}）")
                continue
            block = field_block_range(map_field)
            if block is None:
                insert_at = len(lines)
                while insert_at > 0 and not lines[insert_at - 1].strip():
                    insert_at -= 1
                lines[insert_at:insert_at] = [f"{map_field}:", f"  {_render_map_scalar(key)}: {_render_map_scalar(value)}"]
            else:
                start, end = block
                insert_at = end
                while insert_at > start + 1 and not lines[insert_at - 1].strip():
                    insert_at -= 1
                lines[insert_at:insert_at] = [f"  {_render_map_scalar(key)}: {_render_map_scalar(value)}"]
            applied.append(f"{map_field}.{key}={value}")

    if not applied:
        return {"path": str(path), "applied": [], "skipped": skipped, "written": False}

    new_raw = "\n".join(lines)
    new_text = f"---\n{new_raw}\n---\n{body}"
    if has_crlf:
        new_text = new_text.replace("\n", "\r\n")
    if has_bom:
        new_text = "\ufeff" + new_text

    # 写出前三重复验：解析成功 + 目标项数 + 无折叠
    try:
        new_payload = yaml.safe_load(new_raw) or {}
    except yaml.YAMLError as exc:
        raise SystemExit(f"ERROR: 拟写入内容不是合法 YAML（未落盘）：{exc}")
    if list_field is not None:
        expect = len(_list_items(payload, list_field)) + len(
            [a for a in applied if a.startswith(f"{list_field}: ")]
        )
        actual = len(_list_items(new_payload, list_field))
        if actual != expect:
            raise SystemExit(
                f"ERROR: 复验失败（未落盘）：{list_field} 期望 {expect} 项，"
                f"解析得 {actual} 项——疑似折叠"
            )
    tmp = path.with_suffix(path.suffix + ".tmp-append")
    tmp.write_bytes(new_text.encode("utf-8"))
    violations = check_list_integrity(tmp)
    if violations:
        tmp.unlink(missing_ok=True)
        raise SystemExit(
            "ERROR: 写出内容列表校验失败（未落盘）：" + "；".join(violations)
        )
    tmp.unlink(missing_ok=True)

    if dry_run:
        return {"path": str(path), "applied": applied, "skipped": skipped, "written": False, "dry_run": True}
    path.write_bytes(new_text.encode("utf-8"))
    return {"path": str(path), "applied": applied, "skipped": skipped, "written": True}


class _StoreOnce(argparse.Action):
    """字段选择器旗标只许出现一次，重复即在 parse 阶段响亮失败。

    背景（friction-log 2026-11-15 第 1 案 / 2026-12-02 第 2 案）：--list/--map
    默认 store 行为下重复传参末值生效，前面字段的 --item/--entry 全部静默
    错归最后一个字段，且「项数恰好 +N」校验拦不住（总数对、归属错）。本
    action 把违反「一次只配一个字段」契约的调用变成 parse 错误（exit 2），
    而不是写坏 frontmatter。
    """

    def __call__(self, parser: argparse.ArgumentParser, namespace: argparse.Namespace, values: object, option_string: str | None = None) -> None:
        seen: set[str] = getattr(namespace, "used_selectors", set())
        if self.dest in seen:
            parser.error(
                f"{option_string} 在一次调用里只能出现一次；"
                "要改多个字段请分多次调用（一次只配一个 --list 或 --map）"
            )
        namespace.used_selectors = seen | {self.dest}
        setattr(namespace, self.dest, values)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--list", dest="list_field", action=_StoreOnce, help="列表字段名（如 ticker/based_on）；一次调用只能配一个字段")
    parser.add_argument("--item", action="append", default=[], help="待追加项（可重复）")
    parser.add_argument("--map", dest="map_field", action=_StoreOnce, help="嵌套映射字段名（如 entity_salience）；一次调用只能配一个字段")
    parser.add_argument("--entry", action="append", default=[], help="KEY=VALUE（配合 --map，可重复）")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    # 选择器一律按 `is not None` 判定（2026-12-02 晚场 max 评审 A-M3）：原 truthy 写法
    # 让 `--list ""` 以空串假值绕过混用检查；空串本身也是非法字段名，单独报错。
    if args.list_field is not None and args.map_field is not None:
        parser.error("--list 与 --map 不能在同一次调用混用；分两次跑（一次只配一个字段）")
    if args.list_field is not None and not args.list_field.strip():
        parser.error("--list 字段名不能为空")
    if args.map_field is not None and not args.map_field.strip():
        parser.error("--map 字段名不能为空")
    if args.list_field is None and args.map_field is None:
        parser.error("需要 --list 或 --map")
    if args.list_field is not None and not args.item:
        parser.error("--list 需要 --item")
    if args.map_field is not None and not args.entry:
        parser.error("--map 需要 --entry KEY=VALUE")
    # 跨模式冗余参数报错而非静默忽略（同上 A-M3）：--list 模式下的 --entry、--map 模式
    # 下的 --item 此前被丢弃，调用者以为写进去了。
    if args.list_field is not None and args.entry:
        parser.error("--entry 只配合 --map 使用；--list 模式请用 --item")
    if args.map_field is not None and args.item:
        parser.error("--item 只配合 --list 使用；--map 模式请用 --entry")
    entries = []
    for e in args.entry:
        if "=" not in e:
            parser.error("--entry 格式须为 KEY=VALUE")
        key, value = e.split("=", 1)
        # 值空值家族 CLI 前置（2026-12-03 max 评审 C-M2；API 层共用契约同款兜底）
        if not key.strip() or not value.strip():
            parser.error(f"--entry 的键与值不能为空串或纯空白（收到 {e!r}）")
        entries.append((key, value))
    for value in args.item:
        if not value.strip():
            parser.error(f"--item 不能为空串或纯空白（收到 {value!r}）")
    result = append_to_file(
        args.file,
        list_field=args.list_field,
        items=args.item,
        map_field=args.map_field,
        entries=entries,
        dry_run=args.dry_run,
    )
    import json

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

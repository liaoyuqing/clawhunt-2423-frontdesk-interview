# -*- coding: utf-8 -*-
"""提纲结构与数量校验器：逐条断言 AC1–AC4，并生成机读日志。

用法：
    python tools/check_interview.py --outline     # AC1 结构与时长
    python tools/check_interview.py --quant       # AC2 量化题
    python tools/check_interview.py --incidents   # AC3 关键事件题
    python tools/check_interview.py --materials   # AC4 材料索取清单
    python tools/check_interview.py --all         # 四组全跑
    python tools/check_interview.py --reverse     # 反向对照：故意破坏结构，断言检查会变红
    python tools/check_interview.py --artifacts   # 校验产物文件（md/docx/csv）是否齐全且与数据一致

退出码：0 全部通过；1 存在失败项；2 用法错误。
日志写到 docs/checks/，每行固定五个字段：AC编号｜状态项｜期望值｜实测值｜证据文件。
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "outline.json"
CHECKS = ROOT / "docs" / "checks"
RESEARCH = ROOT / "docs" / "research"

PART_NAMES = [
    "岗位概况", "访客接待与登记", "会员进出与门禁", "会议室与公共区域",
    "报修与咨询", "快递与物品", "工具与协作",
]
KIND_QUANT = "quant"
KIND_CRITICAL = "critical"
MIN_Q, MAX_Q = 25, 35
ROW_FIELDS = "AC编号｜状态项｜期望值｜实测值｜证据文件"


class Recorder:
    def __init__(self, ac: str, log_name: str) -> None:
        self.ac = ac
        self.log_name = log_name
        self.rows: list[tuple[str, str, str, str, str]] = []

    def add(self, item: str, expected: str, actual: str, ok: bool, evidence: str) -> bool:
        self.rows.append((item, expected, actual, "PASS" if ok else "FAIL", evidence))
        return ok

    def failures(self) -> list[tuple[str, str, str, str, str]]:
        return [r for r in self.rows if r[3] == "FAIL"]

    def text(self) -> str:
        lines = [f"# {self.ac} 校验日志", f"# 字段：{ROW_FIELDS}"]
        for item, exp, act, st, ev in self.rows:
            lines.append(f"{self.ac}｜{item}｜{exp}｜{act}｜{ev}")
        fails = self.failures()
        lines.append(f"# SUMMARY {self.ac} ｜总检查项｜{len(self.rows)}｜"
                     f"PASS {len(self.rows) - len(fails)} / FAIL {len(fails)}｜{self.log_name}")
        lines.append(f"# RESULT {self.ac} = " + ("PASS" if not fails else "FAIL"))
        return "\n".join(lines) + "\n"

    def flush(self) -> None:
        CHECKS.mkdir(parents=True, exist_ok=True)
        (CHECKS / self.log_name).write_text(self.text(), encoding="utf-8")


def load() -> dict:
    with DATA.open(encoding="utf-8") as fh:
        return json.load(fh)


def questions(o: dict) -> list[dict]:
    return [q for p in o["parts"] for q in p["qs"]]


def part_of(o: dict, qid: str) -> dict:
    for p in o["parts"]:
        if any(q["id"] == qid for q in p["qs"]):
            return p
    raise KeyError(qid)


def parse_range(text: str) -> tuple[float, float] | None:
    """把「6–10 分钟」「11 分钟以上」「1 小时以内」解析成闭区间。"""
    t = text.replace("分钟", "").replace("小时", "").replace("人", "").strip()
    t = t.replace("张", "").replace("件", "").replace("次", "").strip()
    m = re.match(r"^(\d+)\s*[–\-~]\s*(\d+)", t)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.match(r"^(\d+)\s*(以上)$", t)
    if m:
        return float(m.group(1)), float("inf")
    m = re.match(r"^(\d+)\s*(以内|以下)$", t)
    if m:
        return 0.0, float(m.group(1))
    return None


# ---------------------------------------------------------------- AC1
def check_outline(o: dict) -> Recorder:
    rec = Recorder("AC1", "ac1-outline.log")
    qs = questions(o)
    n = len(qs)
    rec.add("题目总数", f"{MIN_Q}–{MAX_Q}", str(n), MIN_Q <= n <= MAX_Q, "docs/checks/ac1-outline.log")

    parts = o["parts"]
    rec.add("部分数量", "7", str(len(parts)), len(parts) == 7, "data/outline.json")

    names = [p["name"] for p in parts]
    matched = sum(1 for i, n in enumerate(names) if i < len(PART_NAMES) and n == PART_NAMES[i])
    rec.add("部分名称逐字（顺序一致）", "｜".join(PART_NAMES), f"{matched}/7 逐字匹配",
            names == PART_NAMES, "data/outline.json")

    thin = [f"{p['code']}={len(p['qs'])}" for p in parts if len(p["qs"]) < 3]
    rec.add("每部分题目数下限", "每部分≥3", "最少=" + str(min(len(p["qs"]) for p in parts)) +
            ("；不足：" + ",".join(thin) if thin else ""), not thin, "data/outline.json")

    missing_purpose = [q["id"] for q in qs if not q.get("purpose", "").strip()]
    rec.add("标注·提问目的", f"{n}/{n} 非空", f"缺 {len(missing_purpose)} 处", not missing_purpose, "data/outline.json")

    procs = {p["code"] for p in o["processes"]}
    bad_proc = [q["id"] for q in qs if q.get("process") not in procs]
    rec.add("标注·对应业务流程在白名单内", f"{n}/{n} 命中 {len(procs)} 个流程编码",
            f"越界 {len(bad_proc)} 处" + ("：" + ",".join(bad_proc) if bad_proc else ""),
            not bad_proc, "data/outline.json")

    missing_probe = [q["id"] for q in qs if not q.get("probe", "").strip()]
    rec.add("标注·追问提示", f"{n}/{n} 非空", f"缺 {len(missing_probe)} 处", not missing_probe, "data/outline.json")

    bad_id = [q["id"] for p in parts for q in p["qs"] if not q["id"].startswith(f"Q{p['no']}-")]
    rec.add("题号前缀与部分序号一致", "Q{部分号}-{序号}", f"不一致 {len(bad_id)} 处",
            not bad_id, "data/outline.json")

    dup = {q["id"] for q in qs if [x["id"] for x in qs].count(q["id"]) > 1}
    rec.add("题号唯一", "无重复", "重复 " + str(len(dup)) + " 个" + (":" + ",".join(sorted(dup)) if dup else ""),
            not dup, "data/outline.json")

    q_sum = sum(q["minutes"] for q in qs)
    p_sum = sum(p["minutes"] for p in parts)
    total = o["session"]["duration_minutes"]
    head = o["session"]["opening"]["minutes"] + o["session"]["closing"]["minutes"]
    rec.add("各题时长之和等于各部分时长之和", f"{q_sum} 分钟", f"{p_sum} 分钟", q_sum == p_sum, "data/outline.json")
    rec.add("部分时长合计", f"=45−开场−收尾={total - head}", str(p_sum), p_sum == total - head, "data/outline.json")
    rec.add("总时长", "45", str(total), total == 45, "data/outline.json")

    missing_ask = [q["id"] for q in qs if not q.get("ask", "").strip()]
    rec.add("题干文本非空", f"{n}/{n}", f"缺 {len(missing_ask)} 处", not missing_ask, "data/outline.json")
    return rec


# ---------------------------------------------------------------- AC2
def check_quant(o: dict) -> Recorder:
    rec = Recorder("AC2", "ac2-quant.log")
    qs = questions(o)
    quant = [q for q in qs if q["kind"] == KIND_QUANT]
    rec.add("量化题数量", "≥5", str(len(quant)), len(quant) >= 5, "data/outline.json")

    few = [q["id"] for q in quant if len(q["quant"]["options"]) < 3]
    rec.add("每题区间选项数量", "每题≥3 个区间", "最少=" + str(min(len(q["quant"]["options"]) for q in quant)),
            not few, "data/outline.json")

    no_unit = [q["id"] for q in quant if not q["quant"].get("unit", "").strip()]
    rec.add("每题标注单位", f"{len(quant)}/{len(quant)} 标注单位", f"缺 {len(no_unit)} 处", not no_unit, "data/outline.json")

    bad_parse: list[str] = []
    overlap: list[str] = []
    unsorted: list[str] = []
    for q in quant:
        rs = []
        for opt in q["quant"]["options"]:
            r = parse_range(opt)
            if r is None:
                bad_parse.append(f"{q['id']}:{opt}")
            else:
                rs.append(r)
        if len(rs) != len(q["quant"]["options"]):
            continue
        for i in range(len(rs) - 1):
            gap = rs[i + 1][0] - rs[i][1]
            if gap < 0:
                overlap.append(f"{q['id']}({q['quant']['options'][i]}×{q['quant']['options'][i+1]})")
            elif gap > 1:  # 计数型分档允许相邻整数档（上界 5、下界 6 视为相接）
                unsorted.append(f"{q['id']}(缺口 {rs[i][1]}-{rs[i+1][0]})")
    rec.add("区间可解析", "全部解析为闭区间", f"不可解析 {len(bad_parse)} 个", not bad_parse, "data/outline.json")
    rec.add("区间不重叠", "下一档下界≥上一档上界", f"重叠 {len(overlap)} 处", not overlap, "data/outline.json")
    rec.add("区间连续无跳档", "下一档下界−上一档上界∈{0,1}", f"跳档 {len(unsorted)} 处", not unsorted,
            "data/outline.json")

    asks_text = " ".join(q["quant"]["asks"] for q in quant)
    rec.add("点名题·每日访客数", "含「访客数」量化题", "是" if "访客数" in asks_text else "否", "访客数" in asks_text, "data/outline.json")
    rec.add("点名题·交接班耗时", "含「交接班耗时」量化题", "是" if "交接班耗时" in asks_text else "否",
            "交接班耗时" in asks_text, "data/outline.json")

    spread = {part_of(o, q["id"])["no"] for q in quant}
    rec.add("量化题散布部分数", "≥3", str(len(spread)) + "（" + ",".join(map(str, sorted(spread))) + "）",
            len(spread) >= 3, "data/outline.json")
    return rec


# ---------------------------------------------------------------- AC3
def check_incidents(o: dict) -> Recorder:
    rec = Recorder("AC3", "ac3-incidents.log")
    qs = questions(o)
    crit = [q for q in qs if q["kind"] == KIND_CRITICAL]
    rec.add("关键事件题数量", "≥3", str(len(crit)), len(crit) >= 3, "data/outline.json")

    cn = "最近一次"
    no_recent = [q["id"] for q in crit if cn not in q.get("ask", "")]
    rec.add(f"题干含「{cn}」逐字", f"{len(crit)}/{len(crit)}", f"缺 {len(no_recent)} 处", not no_recent, "data/outline.json")

    weak = [q["id"] for q in crit if "当时怎么处理" not in q["probe"]]
    rec.add("追问方向·当时怎么处理", f"{len(crit)}/{len(crit)}", f"缺 {len(weak)} 处", not weak, "data/outline.json")
    res = [q["id"] for q in crit if "结果如何" not in q["probe"]]
    rec.add("追问方向·最后结果如何", f"{len(crit)}/{len(crit)}", f"缺 {len(res)} 处", not res, "data/outline.json")

    parts = {part_of(o, q["id"])["no"] for q in crit}
    rec.add("分属部分数", "≥3 个不同部分", f"{len(parts)}（" + ",".join(map(str, sorted(parts))) + "）",
            len(parts) >= 3, "data/outline.json")

    unlabeled = [q["id"] for q in crit if "关键事件" not in q["types"]]
    rec.add("题型标注「关键事件」", f"{len(crit)}/{len(crit)}", f"缺 {len(unlabeled)} 处", not unlabeled, "data/outline.json")

    topics = {
        "访客": {"BP-FD-03", "BP-FD-05", "BP-FD-06", "BP-FD-02", "BP-FD-04"},
        "门禁": {"BP-FD-07", "BP-FD-08", "BP-FD-09", "BP-FD-10"},
        "报修": {"BP-FD-14", "BP-FD-15"},
    }
    hit = {k for k, codes in topics.items() if any(q["process"] in codes for q in crit)}
    rec.add("覆盖场景类别", "访客/门禁/报修中≥2 类", "覆盖=" + "、".join(sorted(hit)) + f"（{len(hit)} 类）",
            len(hit) >= 2, "data/outline.json")
    return rec


# ---------------------------------------------------------------- AC4
def check_materials(o: dict) -> Recorder:
    rec = Recorder("AC4", "ac4-materials.log")
    items = o["materials"]["items"]
    rec.add("清单项数", "≥5", str(len(items)), len(items) >= 5, "docs/research/frontdesk-materials.md")

    no_mask = [m["id"] for m in items if "脱敏" not in m.get("mask", "")]
    rec.add("每项注明脱敏要求", f"{len(items)}/{len(items)} 含「脱敏」", f"缺 {len(no_mask)} 处", not no_mask,
            "docs/research/frontdesk-materials.md")

    names = {m["name"] for m in items}
    need = ["访客登记表", "交接班记录", "报修登记表"]
    miss = [x for x in need if not any(x in n for n in names)]
    rec.add("必含三张样表", "｜".join(need), "缺：" + ("、".join(miss) if miss else "无"),
            not miss, "docs/research/frontdesk-materials.md")

    no_purpose = [m["id"] for m in items if not m.get("purpose", "").strip()]
    rec.add("每项写用途", f"{len(items)}/{len(items)}", f"缺 {len(no_purpose)} 处", not no_purpose,
            "docs/research/frontdesk-materials.md")

    no_how = [m["id"] for m in items if m.get("how") not in ("现场", "会后邮件")]
    rec.add("每项标获取方式", f"{len(items)}/{len(items)} ∈ {{现场, 会后邮件}}", f"缺 {len(no_how)} 处",
            not no_how, "docs/research/frontdesk-materials.md")

    stmt = o["materials"]["statement"]
    rec.add("清单声明", "含「提供前须去除姓名与电话」", "是" if "提供前须去除姓名与电话" in stmt else "否",
            "提供前须去除姓名与电话" in stmt, "docs/research/frontdesk-materials.md")

    md = RESEARCH / "frontdesk-materials.md"
    if md.exists():
        text = md.read_text(encoding="utf-8")
        rec.add("清单文件条目数", f"≥{len(items)} 个条目标题", str(len(re.findall(r"^### M\d+ ", text, re.M))),
                len(re.findall(r"^### M\d+ ", text, re.M)) >= len(items), "docs/research/frontdesk-materials.md")
    else:
        rec.add("清单文件存在", "frontdesk-materials.md", "缺失", False, "docs/research/frontdesk-materials.md")
    return rec


# ---------------------------------------------------------------- 反向对照
def mutate_cases(o: dict) -> list[tuple[str, str, object]]:
    """返回 (用例名, 期望检查函数, 被破坏后的数据)，用于证明检查器会变红。"""
    cases: list[tuple[str, str, object]] = []

    m1 = copy.deepcopy(o)
    m1["parts"][0]["qs"][0]["probe"] = ""
    cases.append(("A1 删除某题追问提示", "outline", m1))

    m2 = copy.deepcopy(o)
    m2["parts"].append({"code": "P8", "no": 8, "name": "多余部分", "minutes": 0, "intro": "", "qs": []})
    cases.append(("A2 追加第 8 个空部分", "outline", m2))

    m3 = copy.deepcopy(o)
    m3["parts"][1]["qs"] = m3["parts"][1]["qs"][:2]
    cases.append(("A3 某部分只剩 2 题", "outline", m3))

    q0 = None
    for p in o["parts"]:
        for q in p["qs"]:
            if q["kind"] == KIND_QUANT:
                q0 = q["id"]
                break
        if q0:
            break
    m4 = copy.deepcopy(o)
    for p in m4["parts"]:
        for q in p["qs"]:
            if q["id"] == q0:
                q["quant"]["options"] = ["10 分钟", "30 分钟", "60 分钟"]
    cases.append((f"A4 把 {q0} 的区间改成单值", "quant", m4))

    m5 = copy.deepcopy(o)
    for p in m5["parts"]:
        for q in p["qs"]:
            if q["kind"] == KIND_CRITICAL:
                q["ask"] = q["ask"].replace("最近一次", "通常")
    cases.append(("A5 关键事件题去掉「最近一次」", "incidents", m5))

    m6 = copy.deepcopy(o)
    m6["materials"]["items"][0]["mask"] = "提供电子件即可。"
    cases.append(("A6 清单首项删掉脱敏要求", "materials", m6))

    m7 = copy.deepcopy(o)
    m7["materials"]["items"] = m7["materials"]["items"][:4]
    cases.append(("A7 清单删到只剩 4 项", "materials", m7))

    return cases


CHECKERS = {
    "outline": check_outline,
    "quant": check_quant,
    "incidents": check_incidents,
    "materials": check_materials,
}


def run_reverse(o: dict) -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    lines = ["# 反向对照日志", f"# 字段：{ROW_FIELDS}"]
    all_ok = True
    for name, ac, data in mutate_cases(o):
        rec = CHECKERS[ac](data)
        fails = rec.failures()
        ok = bool(fails)
        all_ok = all_ok and ok
        first = fails[0] if fails else ("(无失败项)", "", "", "")
        lines.append(f"REV｜{name}｜期望 {rec.ac} 至少 1 项 FAIL｜实际 FAIL {len(fails)} 项"
                     f"（首个：{first[0]}｜期望 {first[1]}｜实测 {first[2]}）｜docs/checks/reverse.log")
    lines.append(f"# RESULT REVERSE = " + ("PASS" if all_ok else "FAIL"))
    (CHECKS / "reverse.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if all_ok else 1


# ---------------------------------------------------------------- 产物核对
def check_artifacts(o: dict) -> int:
    lines = ["# 产物核对日志", f"# 字段：{ROW_FIELDS}"]
    ok_all = True
    qs = questions(o)
    files = {
        "docs/research/frontdesk-interview.md": "AC1",
        "docs/research/frontdesk-interview.docx": "AC1",
        "docs/research/frontdesk-materials.md": "AC4",
        "docs/research/frontdesk-mapping.csv": "AC1",
        "docs/research/frontdesk-record-sheet.md": "AC1",
    }
    for rel, ac in files.items():
        p = ROOT / rel
        size = p.stat().st_size if p.exists() else 0
        ok = p.exists() and size > 0
        ok_all = ok_all and ok
        lines.append(f"{ac}｜产物存在且非空｜{rel}｜{'存在 '+str(size)+' 字节' if ok else '缺失'}｜{rel}")

    md = (RESEARCH / "frontdesk-interview.md").read_text(encoding="utf-8")
    for p in o["parts"]:
        name = f"## {p['no']} {p['name']}"
        ok = name in md
        ok_all = ok_all and ok
        lines.append(f"AC1｜Markdown 含部分标题｜{name}｜{'是' if ok else '否'}｜docs/research/frontdesk-interview.md")

    md_q = len(re.findall(r"^### Q\d+-\d+ ", md, re.M))
    ok = md_q == len(qs)
    ok_all = ok_all and ok
    lines.append(f"AC1｜Markdown 题目块数｜{len(qs)}｜{md_q}｜docs/research/frontdesk-interview.md")

    n_ask = md.count("**提问**：")
    n_purpose = md.count("- 提问目的：")
    n_proc = md.count("- 对应业务流程：")
    n_probe = md.count("- 追问提示：")
    for label, got in [("提问文本", n_ask), ("提问目的", n_purpose), ("对应业务流程", n_proc), ("追问提示", n_probe)]:
        ok = got == len(qs)
        ok_all = ok_all and ok
        lines.append(f"AC1｜Markdown {label}行数｜{len(qs)}｜{got}｜docs/research/frontdesk-interview.md")

    csv_path = RESEARCH / "frontdesk-mapping.csv"
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    ok = len(rows) - 1 == len(qs)
    ok_all = ok_all and ok
    lines.append(f"AC1｜映射表数据行数｜{len(qs)}｜{len(rows) - 1}｜docs/research/frontdesk-mapping.csv")

    proc_codes = {p["code"] for p in o["processes"]}
    bad = [r[0] for r in rows[1:] if r[5] not in proc_codes]
    ok = not bad
    ok_all = ok_all and ok
    lines.append(f"AC1｜映射表流程编码全部命中｜0 个越界｜{len(bad)} 个越界｜docs/research/frontdesk-mapping.csv")

    from docx import Document
    doc = Document(RESEARCH / "frontdesk-interview.docx")
    heads = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    expect_parts = [f"{p['no']} {p['name']}" for p in o["parts"]]
    hit = [h for h in expect_parts if any(h in x for x in heads)]
    ok = len(hit) == 7
    ok_all = ok_all and ok
    lines.append(f"AC1｜Word 含 7 个部分标题｜7｜{len(hit)}｜docs/research/frontdesk-interview.docx")

    q_heads = [h for h in heads if re.match(r"^Q\d+-\d+ ", h)]
    ok = len(q_heads) == len(qs)
    ok_all = ok_all and ok
    lines.append(f"AC1｜Word 题目标题数｜{len(qs)}｜{len(q_heads)}｜docs/research/frontdesk-interview.docx")

    sheet = (RESEARCH / "frontdesk-record-sheet.md").read_text(encoding="utf-8")
    n_sheet = len(re.findall(r"^\| Q\d+-\d+ \|", sheet, re.M))
    n_expect = len(qs) + len([q for q in qs if q["kind"] == "quant"]) + \
        len([q for q in qs if q["kind"] == "critical"])
    ok = n_sheet == n_expect
    ok_all = ok_all and ok
    lines.append(f"AC1｜记录表题号行数（逐题+量化+关键事件）｜{n_expect}｜{n_sheet}｜docs/research/frontdesk-record-sheet.md")

    mat_md = (RESEARCH / "frontdesk-materials.md").read_text(encoding="utf-8")
    n_mat = len(re.findall(r"\| M\d+ \|", mat_md))
    ok = n_mat >= len(o["materials"]["items"])
    ok_all = ok_all and ok
    lines.append(f"AC4｜清单表格行数｜≥{len(o['materials']['items'])}｜{n_mat}｜docs/research/frontdesk-materials.md")

    n_doc_tables = len(doc.tables)
    ok = n_doc_tables >= 3
    ok_all = ok_all and ok
    lines.append(f"AC1｜Word 表格数量｜≥3（时间分配/映射/材料）｜{n_doc_tables}｜docs/research/frontdesk-interview.docx")

    lines.append(f"# RESULT ARTIFACTS = " + ("PASS" if ok_all else "FAIL"))
    (CHECKS / "artifacts.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if ok_all else 1


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass
    ap = argparse.ArgumentParser(description="提纲结构与数量校验器")
    ap.add_argument("--outline", action="store_true")
    ap.add_argument("--quant", action="store_true")
    ap.add_argument("--incidents", action="store_true")
    ap.add_argument("--materials", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--reverse", action="store_true")
    ap.add_argument("--artifacts", action="store_true")
    args = ap.parse_args(argv)
    if not any(vars(args).values()):
        ap.print_help()
        return 2

    o = load()
    CHECKS.mkdir(parents=True, exist_ok=True)
    rc = 0
    if args.reverse:
        rc = max(rc, run_reverse(o))
    if args.artifacts:
        rc = max(rc, check_artifacts(o))
    selected = []
    if args.all:
        selected = ["outline", "quant", "incidents", "materials"]
    else:
        for k in ("outline", "quant", "incidents", "materials"):
            if getattr(args, k):
                selected.append(k)
    for k in selected:
        rec = CHECKERS[k](o)
        rec.flush()
        print(rec.text())
        if rec.failures():
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

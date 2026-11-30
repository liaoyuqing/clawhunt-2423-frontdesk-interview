# -*- coding: utf-8 -*-
"""从 data/outline.json 生成交付物：Markdown 提纲、Word 提纲、材料索取清单、题目与流程映射表。

用法：
    python tools/build.py              # 生成全部交付物并打印统计
    python tools/build.py --check-only # 只打印统计，不写文件
"""
from __future__ import annotations

import csv
import datetime
import json
import sys
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "outline.json"
RESEARCH = ROOT / "docs" / "research"

KIND_LABEL = {"routine": "常规题", "quant": "量化题", "critical": "关键事件题"}


def load() -> dict:
    with DATA.open(encoding="utf-8") as fh:
        return json.load(fh)


def stats(o: dict) -> dict:
    qs = [q for p in o["parts"] for q in p["qs"]]
    return {
        "parts": len(o["parts"]),
        "questions": len(qs),
        "quant": len([q for q in qs if q["kind"] == "quant"]),
        "critical": len([q for q in qs if q["kind"] == "critical"]),
        "materials": len(o["materials"]["items"]),
        "processes": len(o["processes"]),
        "minutes": sum(p["minutes"] for p in o["parts"]),
        "probe_count": len([q for q in qs if q.get("probe")]),
    }


def process_map(o: dict) -> dict:
    return {p["code"]: p for p in o["processes"]}


def render_markdown(o: dict) -> str:
    st = stats(o)
    procs = process_map(o)
    out: list[str] = []
    a = out.append
    a(f"# {o['meta']['title']}")
    a("")
    a(f"> 访谈时长：{o['session']['duration_minutes']} 分钟｜题目：{st['questions']} 题｜部分：{st['parts']} 个｜"
      f"量化题：{st['quant']} 道｜关键事件题：{st['critical']} 道｜材料索取：{st['materials']} 项")
    a(f"> 适用岗位：{o['meta']['role']}｜版本：v1.0")
    a(f"> {o['meta']['note']}")
    a("")
    a("本提纲为 45 分钟半结构化访谈脚本，分 7 个部分。每题标注提问目的、对应业务流程与追问提示；"
      "量化题给出封闭区间选项便于跨人汇总；关键事件题要求受访者讲述最近一次具体经历。")
    a("")
    a("## 0 使用说明")
    a("")
    a("### 0.1 访谈前准备")
    a("")
    a("- 与受访者预约完整的 45 分钟，避开每日高峰与交接班时段；若只能拆段，按第 1、2 部分与第 3–7 部分拆成两段。")
    a("- 准备空白记录表：一题一区块，区块内留「原话」「卡点」「单据编号」三栏，避免边听边归纳。")
    a("- 打印本提纲的附录 A 映射表，访谈中在题号旁标注实际用时，便于会后调整。")
    a("- 材料索取清单（附录 B）提前发给受访者，说明一律脱敏后提供，可先给空白样表。")
    a("")
    a("### 0.2 45 分钟时间分配")
    a("")
    a("| 环节 | 时长 | 说明 |")
    a("| --- | --- | --- |")
    a(f"| {o['session']['opening']['title']} | {o['session']['opening']['minutes']} 分钟 | 用途、范围、记录授权 |")
    for p in o["parts"]:
        a(f"| {p['no']}. {p['name']} | {p['minutes']} 分钟 | {len(p['qs'])} 题 |")
    a(f"| {o['session']['closing']['title']} | {o['session']['closing']['minutes']} 分钟 | 复述卡点、确认材料 |")
    a(f"| 合计 | {o['session']['duration_minutes']} 分钟 | 各段时间之和等于总时长 |")
    a("")
    a("### 0.3 提问与追问原则")
    a("")
    a("- 先问「上一次怎么做的」，再问「一般怎么做的」：前者拿到真实做法，后者拿到规范表述。")
    a("- 每个流程至少问三件事：入口在哪、谁做、做完留下什么记录。")
    a("- 受访者说「大概」「挺多的」时，立即切换到该部分的量化题区间，让受访者选档而不是估数。")
    a("- 不打断、不替受访者归纳；记录原话关键词，会后统一归类到业务流程编码。")
    a("")
    a("### 0.4 题型说明")
    a("")
    a("- **常规题**：还原流程与角色分工，开放式提问。")
    a("- **量化题**：给出封闭区间选项并标注单位，用于估算规模与耗时，禁止开放式追问数量。")
    a("- **关键事件题**：要求受访者讲述最近一次具体经历，按「当时怎么处理—最后结果如何」追问，用于验证流程在真实场景下的断点。")
    a("")
    for p in o["parts"]:
        a(f"## {p['no']} {p['name']}（{p['minutes']} 分钟 · {len(p['qs'])} 题）")
        a("")
        a(f"> {p['intro']}")
        a("")
        for q in p["qs"]:
            a(f"### {q['id']} {q['title']}（{q['minutes']} 分钟｜{KIND_LABEL[q['kind']]}）")
            a("")
            a(f"**提问**：{q['ask']}")
            a("")
            a(f"- 提问目的：{q['purpose']}")
            proc = procs[q["process"]]
            a(f"- 对应业务流程：{proc['code']} {proc['name']} —— {proc['desc']}")
            a(f"- 追问提示：{q['probe']}")
            if q["kind"] == "quant":
                qq = q["quant"]
                a(f"- 量化选项：单位={qq['unit']}；" + "｜".join(qq["options"]))
                a(f"- 选项说明：本题问「{qq['asks']}」，请受访者选一个区间；若落在区间边缘，追问「最忙的一周是多少」。")
            a("")
    a("## 附录 A 题目与业务流程映射表")
    a("")
    a("| 题号 | 题目 | 所属部分 | 题型 | 业务流程 | 环节说明 | 时长 |")
    a("| --- | --- | --- | --- | --- | --- | --- |")
    for p in o["parts"]:
        for q in p["qs"]:
            proc = procs[q["process"]]
            a(f"| {q['id']} | {q['title']} | {p['name']} | {KIND_LABEL[q['kind']]} | "
              f"{proc['code']} {proc['name']} | {proc['desc']} | {q['minutes']} 分钟 |")
    a("")
    a("## 附录 B 材料索取清单")
    a("")
    a(o["materials"]["statement"])
    a("")
    a("| 编号 | 材料 | 样本范围 | 获取方式 | 对应流程 | 用途 |")
    a("| --- | --- | --- | --- | --- | --- |")
    for m in o["materials"]["items"]:
        a(f"| {m['id']} | {m['name']} | {m['sample']} | {m['how']} | {m['process']} | {m['purpose']} |")
    a("")
    a("每项的脱敏要求：")
    a("")
    for m in o["materials"]["items"]:
        a(f"- {m['id']} {m['name']}：{m['mask'].replace('脱敏要求：', '')}")
    a("")
    a("## 附录 C 访谈记录要点模板")
    a("")
    a("| 题号 | 受访者原话关键词 | 涉及的卡点 | 提到的单据/系统 | 待补材料 |")
    a("| --- | --- | --- | --- | --- |")
    for p in o["parts"]:
        for q in p["qs"]:
            a(f"| {q['id']} |  |  |  |  |")
    a("")
    return "\n".join(out) + "\n"


def render_materials(o: dict) -> str:
    out: list[str] = []
    a = out.append
    a("# 前台访谈 · 材料索取清单（需脱敏后提供）")
    a("")
    a(o["materials"]["statement"])
    a("")
    a("## 一、清单总表")
    a("")
    a("| 编号 | 材料名称 | 样本范围 | 获取方式 | 对应流程 | 用途 |")
    a("| --- | --- | --- | --- | --- | --- |")
    for m in o["materials"]["items"]:
        a(f"| {m['id']} | {m['name']} | {m['sample']} | {m['how']} | {m['process']} | {m['purpose']} |")
    a("")
    a("## 二、逐项脱敏要求")
    a("")
    for m in o["materials"]["items"]:
        a(f"### {m['id']} {m['name']}")
        a("")
        a(f"- 样本范围：{m['sample']}")
        a(f"- 用途：{m['purpose']}")
        a(f"- 获取方式：{m['how']}")
        a(f"- {m['mask']}")
        a(f"- 交付形式：脱敏后提供电子件；无法脱敏的页面只给字段结构或空白样表。")
        a("")
    a("## 三、汇总要求")
    a("")
    a("- 上述材料请受访者在提供前须去除姓名与电话，企业名称统一替换为企业代号。")
    a("- 所有材料只用于本次流程梳理，不进入任何对外文档，不用于考核。")
    a("- 材料到手后 3 个工作日内完成字段级记录，原件由访谈方按约定销毁或留存于内部目录。")
    a("")
    return "\n".join(out) + "\n"


def render_record_sheet(o: dict) -> str:
    """现场记录表：与提纲同源，量化选项直接从 data/outline.json 取，避免口径漂移。"""
    qs = [q for p in o["parts"] for q in p["qs"]]
    out: list[str] = []
    a = out.append
    a("# 现场记录表（虚构样表）")
    a("")
    a("> 本文件是访谈过程中使用的空白记录表样表，所有示例值均为虚构，不含任何真实个人信息或企业信息。")
    a("> 由 tools/build.py 依据 data/outline.json 生成，字段与提纲附录 C 一致，可打印后手填。")
    a("")
    a("## 一、场次信息")
    a("")
    a("| 字段 | 填写内容 |")
    a("| --- | --- |")
    a("| 访谈日期 | （示例）2026-01-15 |")
    a("| 时段 | （示例）14:00–14:45 |")
    a("| 受访岗位 | 前台 |")
    a("| 班次 | （示例）早班 / 晚班 |")
    a("| 记录人 | （示例）记录员 A |")
    a("| 记录方式 | 纸笔 + 会后 1 小时内录入 |")
    a("")
    a("## 二、逐题记录表")
    a("")
    a("填写口径：只记受访者原话关键词，不做归纳；单据/系统一栏写受访者提到的纸质单据名或系统名；待补材料一栏写材料清单编号。")
    a("")
    a("| 题号 | 受访者原话关键词 | 涉及的卡点 | 提到的单据/系统 | 待补材料 |")
    a("| --- | --- | --- | --- | --- |")
    mats = {m["process"]: m["id"] for m in o["materials"]["items"]}
    for q in qs:
        a(f"| {q['id']} |  |  |  | {mats.get(q['process'], '')} |")
    a("")
    a("## 三、量化题记录（只填档位，不填估数）")
    a("")
    a("| 题号 | 问的是 | 单位 | 受访者选档（勾选） |")
    a("| --- | --- | --- | --- |")
    for q in qs:
        if q["kind"] != "quant":
            continue
        opts = "　".join("□ " + x.replace("分钟", "").replace("小时", "").strip() for x in q["quant"]["options"])
        a(f"| {q['id']} | {q['quant']['asks']} | {q['quant']['unit']} | {opts} |")
    a("")
    a("## 四、关键事件记录（只记具体经过）")
    a("")
    a("| 题号 | 事件发生时间 | 涉及环节 | 当时怎么处理 | 最后结果如何 | 事后有没有改流程 |")
    a("| --- | --- | --- | --- | --- | --- |")
    for q in qs:
        if q["kind"] != "critical":
            continue
        a(f"| {q['id']} |  |  |  |  |  |")
    a("")
    a("## 五、会后 30 分钟内的三件事")
    a("")
    a("1. 把逐题记录归类到业务流程编码（BP-FD 系列），冲突的记在备注里，不强行归类。")
    a("2. 列出仍未拿到答案的问题，标注为二次确认项。")
    a("3. 按材料清单勾选本次已承诺的材料与获取方式（现场带走 / 会后邮件），当天发出邮件确认。")
    a("")
    return "\n".join(out) + "\n"


def write_mapping_csv(o: dict) -> Path:
    procs = process_map(o)
    path = RESEARCH / "frontdesk-mapping.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["题目编号", "题目", "所属部分", "部分序号", "题型", "业务流程编码",
                    "业务流程名称", "流程环节说明", "预计时长分钟", "提问目的"])
        for p in o["parts"]:
            for q in p["qs"]:
                proc = procs[q["process"]]
                w.writerow([q["id"], q["title"], p["name"], p["no"], KIND_LABEL[q["kind"]],
                            proc["code"], proc["name"], proc["desc"], q["minutes"], q["purpose"]])
    return path


def _set_font(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = "Microsoft YaHei"
    style.font.size = Pt(10.5)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def write_docx(o: dict) -> Path:
    st = stats(o)
    procs = process_map(o)
    doc = Document()
    _set_font(doc)
    title = doc.add_heading(o["meta"]["title"], level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph(f"访谈时长：{o['session']['duration_minutes']} 分钟｜题目：{st['questions']} 题｜部分：{st['parts']} 个｜"
                      f"量化题：{st['quant']} 道｜关键事件题：{st['critical']} 道｜材料索取：{st['materials']} 项")
    doc.add_paragraph(f"适用岗位：{o['meta']['role']}　版本：v1.0")
    doc.add_paragraph(o["meta"]["note"])
    doc.add_paragraph("本提纲为 45 分钟半结构化访谈脚本，分 7 个部分。每题标注提问目的、对应业务流程与追问提示；"
                      "量化题给出封闭区间选项便于跨人汇总；关键事件题要求受访者讲述最近一次具体经历。")

    doc.add_heading("0 使用说明", level=1)
    doc.add_heading("0.1 45 分钟时间分配", level=2)
    rows = [("环节", "时长", "说明"), (o["session"]["opening"]["title"], f"{o['session']['opening']['minutes']} 分钟", "用途、范围、记录授权")]
    for p in o["parts"]:
        rows.append((f"{p['no']}. {p['name']}", f"{p['minutes']} 分钟", f"{len(p['qs'])} 题"))
    rows.append((o["session"]["closing"]["title"], f"{o['session']['closing']['minutes']} 分钟", "复述卡点、确认材料"))
    rows.append(("合计", f"{o['session']['duration_minutes']} 分钟", "各段时间之和等于总时长"))
    table = doc.add_table(rows=0, cols=3)
    table.style = "Table Grid"
    for r in rows:
        cells = table.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = str(v)
    doc.add_heading("0.2 提问与追问原则", level=2)
    for t in ["先问「上一次怎么做的」，再问「一般怎么做的」：前者拿到真实做法，后者拿到规范表述。",
              "每个流程至少问三件事：入口在哪、谁做、做完留下什么记录。",
              "受访者说「大概」「挺多的」时，立即切换到该部分的量化题区间，让受访者选档而不是估数。",
              "不打断、不替受访者归纳；记录原话关键词，会后统一归类到业务流程编码。"]:
        doc.add_paragraph(t, style="List Bullet")
    doc.add_heading("0.3 题型说明", level=2)
    for t in ["常规题：还原流程与角色分工，开放式提问。",
              "量化题：给出封闭区间选项并标注单位，用于估算规模与耗时。",
              "关键事件题：要求受访者讲述最近一次具体经历，按「当时怎么处理—最后结果如何」追问。"]:
        doc.add_paragraph(t, style="List Bullet")

    for p in o["parts"]:
        doc.add_heading(f"{p['no']} {p['name']}（{p['minutes']} 分钟 · {len(p['qs'])} 题）", level=1)
        doc.add_paragraph(p["intro"])
        for q in p["qs"]:
            doc.add_heading(f"{q['id']} {q['title']}（{q['minutes']} 分钟｜{KIND_LABEL[q['kind']]}）", level=2)
            proc = procs[q["process"]]
            doc.add_paragraph(f"提问：{q['ask']}")
            doc.add_paragraph(f"提问目的：{q['purpose']}", style="List Bullet")
            doc.add_paragraph(f"对应业务流程：{proc['code']} {proc['name']} —— {proc['desc']}", style="List Bullet")
            doc.add_paragraph(f"追问提示：{q['probe']}", style="List Bullet")
            if q["kind"] == "quant":
                qq = q["quant"]
                doc.add_paragraph(f"量化选项：单位={qq['unit']}；" + "｜".join(qq["options"]), style="List Bullet")

    doc.add_heading("附录 A 题目与业务流程映射表", level=1)
    t2 = doc.add_table(rows=0, cols=6)
    t2.style = "Table Grid"
    for r in [("题号", "题目", "所属部分", "题型", "业务流程", "时长")]:
        cells = t2.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = v
    for p in o["parts"]:
        for q in p["qs"]:
            proc = procs[q["process"]]
            cells = t2.add_row().cells
            for i, v in enumerate([q["id"], q["title"], p["name"], KIND_LABEL[q["kind"]],
                                   f"{proc['code']} {proc['name']}", f"{q['minutes']} 分钟"]):
                cells[i].text = str(v)

    doc.add_heading("附录 B 材料索取清单（需脱敏后提供）", level=1)
    doc.add_paragraph(o["materials"]["statement"])
    t3 = doc.add_table(rows=0, cols=5)
    t3.style = "Table Grid"
    for r in [("编号", "材料名称", "样本范围", "获取方式", "脱敏要求")]:
        cells = t3.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = v
    for m in o["materials"]["items"]:
        cells = t3.add_row().cells
        for i, v in enumerate([m["id"], m["name"], m["sample"], m["how"], m["mask"]]):
            cells[i].text = v

    # 固定文档元数据，使重复生成的 docx 字节一致（否则每次构建都会带新的时间戳）
    cp = doc.core_properties
    fixed = datetime.datetime(2026, 1, 15, 9, 0, 0)
    cp.created = fixed
    cp.modified = fixed
    cp.last_modified_by = "build.py"
    cp.revision = 1
    cp.title = o["meta"]["title"]
    cp.comments = "由 tools/build.py 依据 data/outline.json 生成"

    path = RESEARCH / "frontdesk-interview.docx"
    doc.save(path)
    _normalize_zip(path)
    return path


def _normalize_zip(path: Path) -> None:
    """把 docx 内部各 zip 条目的时间戳固定下来，使同一份数据重复构建得到相同字节。"""
    with zipfile.ZipFile(path) as src:
        entries = [(i, src.read(i.filename)) for i in src.infolist()]
    tmp = path.with_suffix(".docx.tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
        for info, data in entries:
            fresh = zipfile.ZipInfo(info.filename, date_time=(2026, 1, 15, 9, 0, 0))
            fresh.compress_type = zipfile.ZIP_DEFLATED
            fresh.external_attr = info.external_attr
            dst.writestr(fresh, data)
    tmp.replace(path)


def main(argv: list[str]) -> int:
    o = load()
    st = stats(o)
    RESEARCH.mkdir(parents=True, exist_ok=True)
    md = render_markdown(o)
    mat = render_materials(o)
    sheet = render_record_sheet(o)
    if "--check-only" not in argv:
        (RESEARCH / "frontdesk-interview.md").write_text(md, encoding="utf-8")
        (RESEARCH / "frontdesk-materials.md").write_text(mat, encoding="utf-8")
        (RESEARCH / "frontdesk-record-sheet.md").write_text(sheet, encoding="utf-8")
        write_mapping_csv(o)
        write_docx(o)
    print(f"PARTS: {st['parts']}")
    print(f"QUESTIONS: {st['questions']}")
    print(f"QUANT: {st['quant']}")
    print(f"CRITICAL: {st['critical']}")
    print(f"MATERIALS: {st['materials']}")
    print(f"PROCESSES: {st['processes']}")
    print(f"PART_MINUTES: {st['minutes']}")
    print(f"TOTAL_MINUTES: {o['session']['duration_minutes']}")
    print(f"MARKDOWN_CHARS: {len(md)}")
    print(f"MATERIALS_CHARS: {len(mat)}")
    print(f"RECORD_SHEET_CHARS: {len(sheet)}")
    print("BUILD: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

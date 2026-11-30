# 前台岗位访谈提纲 · 接待、访客与现场事务

面向商务会员空间「前台」岗位的 45 分钟半结构化访谈提纲，产出 7 个部分共 31 道题（含 9 道量化题、4 道关键事件题）、一份 7 项的材料索取清单和一张题目与业务流程映射表。

本项目是纯文档类交付：数据源是一份 JSON，交付物由生成脚本渲染，结构与数量由校验脚本逐条断言。不涉及后端服务、数据库与外部账号。

## 交付物

| 文件 | 说明 |
| --- | --- |
| `docs/research/frontdesk-interview.md` | 访谈提纲全文（Markdown），含使用说明、7 个部分、附录 A 映射表、附录 B 材料清单、附录 C 记录模板 |
| `docs/research/frontdesk-interview.docx` | 同一份提纲的 Word 版本，含时间分配表、题目、映射表与材料清单表 |
| `docs/research/frontdesk-materials.md` | 材料索取清单（7 项，逐项注明脱敏要求、用途与获取方式） |
| `docs/research/frontdesk-mapping.csv` | 题目与业务流程映射表（UTF-8 BOM，可直接用 Excel 打开） |
| `docs/research/frontdesk-record-sheet.md` | 访谈现场记录表（空白样表），量化选项与提纲同源生成 |
| `data/outline.json` | 提纲数据源：7 个部分、31 道题、22 个业务流程、7 项材料 |
| `tools/build.py` | 由 `data/outline.json` 渲染上述五份交付物 |
| `tools/run_all.py` | 一键跑完整条链路，把每个命令的原始输出与退出码写入 `docs/checks/` |
| `tools/check_interview.py` | 结构、数量、时长与产物校验器，按 AC1–AC4 分组断言 |
| `tools/test_check_interview.py` | 校验器单元测试（22 个用例，含反向用例） |
| `docs/checks/` | 机读校验日志，每行固定五字段「AC编号｜状态项｜期望值｜实测值｜证据文件」；`ac-states.log` 是汇总 |

## 环境与依赖

- Python 3.11+（实测 3.11.9）
- `python-docx` 1.2.0（唯一第三方依赖，仅用于生成 Word）
- 无网络、无数据库、无外部账号、无 API Key

```powershell
python -m pip install -r requirements.txt
```

## 运行

```powershell
# 0) 一键跑完整条链路（生成 → 四组 AC 校验 → 反向对照 → 产物核对 → 单元测试 → 可重放性）
python tools/run_all.py

# 1) 生成五份交付物（写入 docs/research/）
python tools/build.py

# 2) 按 AC 分组校验，日志写入 docs/checks/
python tools/check_interview.py --all

# 3) 反向对照：故意破坏结构，确认检查会变红
python tools/check_interview.py --reverse

# 4) 产物核对：文件存在性、Markdown/Word/CSV 条目数与数据一致
python tools/check_interview.py --artifacts

# 5) 单元测试
python -m unittest discover -s tools -p "test_*.py" -v
```

预期输出（节选，实测值）：

```text
PARTS: 7
QUESTIONS: 31
QUANT: 9
CRITICAL: 4
MATERIALS: 7
PROCESSES: 22
PART_MINUTES: 40
TOTAL_MINUTES: 45
BUILD: OK
```

```text
# RESULT AC1 = PASS
# RESULT AC2 = PASS
# RESULT AC3 = PASS
# RESULT AC4 = PASS
# RESULT REVERSE = PASS
# RESULT ARTIFACTS = PASS
Ran 22 tests in <耗时>s
OK
```

单元测试耗时随机器波动（本机实测 0.01–0.02 秒），因此日志正文里的耗时写成占位符 `<elapsed>`，真实耗时打印在控制台；这样同一份代码重复跑，`docs/checks/` 下的日志保持逐字节一致。

四个检查入口的退出码均为 0 表示通过，1 表示存在失败项，2 为用法错误。

`tools/run_all.py` 还会在生成后重跑一次 `tools/build.py`，比对五份交付物的字节哈希，确认同一份数据重复构建得到完全相同的文件（Word 内部 zip 时间戳已固定）。

## 提纲结构

时间预算：开场 3 分钟 + 7 个部分 40 分钟 + 收尾 2 分钟 = 45 分钟，题目时长之和与部分时长之和严格相等（40 = 40）。

| 部分 | 名称 | 题数 | 时长 | 量化题 | 关键事件题 |
| --- | --- | --- | --- | --- | --- |
| 1 | 岗位概况 | 4 | 4 分钟 | Q1-2、Q1-3 | Q1-4 |
| 2 | 访客接待与登记 | 6 | 7 分钟 | Q2-4、Q2-5 | Q2-6 |
| 3 | 会员进出与门禁 | 4 | 6 分钟 | Q3-3 | Q3-4 |
| 4 | 会议室与公共区域 | 4 | 5 分钟 | Q4-3 | — |
| 5 | 报修与咨询 | 6 | 7 分钟 | Q5-4 | Q5-6 |
| 6 | 快递与物品 | 3 | 4 分钟 | Q6-2 | — |
| 7 | 工具与协作 | 4 | 7 分钟 | Q7-1 | — |

每题固定三标注：提问目的、对应业务流程（取自 22 个 `BP-FD-xx` 编码的白名单）、追问提示；题干另有一句可直接照读的提问文本。

量化题一律给 4 个封闭档位并标注单位（人/分钟/次/张/件/小时），相邻档位相接不重叠，避免开放式回答无法汇总。

关键事件题 4 道，题干逐字含「最近一次」，追问方向固定包含「当时怎么处理」与「最后结果如何」，分属第 1、2、3、5 四个部分，覆盖访客、门禁、报修三类场景。

## 验收标准对照

| AC | 要求 | 实现 | 证据 |
| --- | --- | --- | --- |
| AC1 | 25–35 题、7 个部分、每题标注提问目的/业务流程/追问提示 | 31 题、7 部分逐字命名、三标注 31/31、题号前缀与部分序号一致、时长求和 45 | `docs/checks/ac1-outline.log` |
| AC2 | ≥5 道量化题且给区间选项 | 9 道量化题，每题 4 个区间，单位齐全，包含「每日访客数」与「交接班耗时」 | `docs/checks/ac2-quant.log` |
| AC3 | ≥3 道关键事件题，要求讲最近一次具体经历 | 4 道，逐字「最近一次」，「当时怎么处理/最后结果如何」双追问，覆盖三类场景 | `docs/checks/ac3-incidents.log` |
| AC4 | ≥5 项材料清单，每项注明脱敏后提供 | 7 项，每项含脱敏要求、用途、获取方式，含访客登记表/交接班记录/报修登记表 | `docs/checks/ac4-materials.log` |

反向对照见 `docs/checks/reverse.log`：删掉追问提示、追加第 8 个部分、某部分只剩 2 题、把区间改成单值、去掉「最近一次」、删掉某项脱敏要求、清单删到 4 项，共 7 个反向用例，全部被检查器判红。

## 数据与保密

- 提纲、示例与数据全部为虚构：无真实企业名、真实人名、手机号、工号或证件号。
- 材料索取清单对每一项都写明脱敏要求：去除姓名与电话、企业名称替换为代号、卡号仅保留后四位或改为顺序号、运单号仅保留末两位。
- 交付物中不出现客户名称；本单信息仅用于完成本单。

## 已知边界

- 只产出访谈提纲、材料清单与映射表，不执行访谈、不做录音整理、不做系统设计。
- 题目与业务流程映射基于 `data/outline.json` 中的 22 个流程编码；正式访谈前若客户补充流程，改 JSON 后重跑 `tools/build.py` 与校验即可同步全部交付物。
- 无外部依赖与接口桩：本单不依赖其他工单接口，无 mock 需求。

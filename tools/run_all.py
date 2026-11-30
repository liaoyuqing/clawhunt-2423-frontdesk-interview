# -*- coding: utf-8 -*-
"""一键跑完整条链路并把原始输出落盘到 docs/checks/。

依次执行：生成交付物 → AC1–AC4 校验 → 反向对照 → 产物核对 → 单元测试，
把每个命令的 stdout/stderr 与退出码原样写入 docs/checks/*.log，
最后汇总成 docs/checks/ac-states.log（固定五字段）。

运行：python tools/run_all.py
退出码：0 全部 EXIT=0；1 有命令失败。
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / "docs" / "checks"

STEPS = [
    ("build.log", [sys.executable, "tools/build.py"], "生成五份交付物"),
    ("ac1-outline.log", [sys.executable, "tools/check_interview.py", "--outline"], "AC1 结构与时长"),
    ("ac2-quant.log", [sys.executable, "tools/check_interview.py", "--quant"], "AC2 量化题"),
    ("ac3-incidents.log", [sys.executable, "tools/check_interview.py", "--incidents"], "AC3 关键事件题"),
    ("ac4-materials.log", [sys.executable, "tools/check_interview.py", "--materials"], "AC4 材料清单"),
    ("reverse.log", [sys.executable, "tools/check_interview.py", "--reverse"], "反向对照"),
    ("artifacts.log", [sys.executable, "tools/check_interview.py", "--artifacts"], "产物核对"),
    ("tests.log", [sys.executable, "-m", "unittest", "discover", "-s", "tools",
                   "-p", "test_*.py", "-v"], "单元测试"),
]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass
    CHECKS.mkdir(parents=True, exist_ok=True)
    env_note = f"# 命令：{{cmd}}\n# 工作目录：仓库根目录\n# {{{{head}}}}\n"
    summary: list[str] = ["# AC 状态汇总",
                          "# 字段：AC编号｜状态项｜期望值｜实测值｜证据文件"]
    rc = 0
    elapsed_note = ""
    for log_name, cmd, title in STEPS:
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        body = (proc.stdout or "") + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
        head = f"# {title}｜命令：{' '.join(cmd[1:])}｜EXIT={proc.returncode}"
        if log_name == "tests.log":
            # 用例执行耗时会随机器波动；真实耗时打印到控制台，日志正文归一化，保证日志逐字节可重放
            m = re.search(r"Ran (\d+) tests in ([0-9.]+)s", body)
            if m:
                elapsed_note = f"（实测耗时 {m.group(2)}s）"
                body = body.replace(m.group(0), f"Ran {m.group(1)} tests in <elapsed>s")
        (CHECKS / log_name).write_text(head + "\n" + body, encoding="utf-8")
        if proc.returncode != 0:
            rc = 1
        print(f"{log_name:20s} EXIT={proc.returncode}  {title}"
              + (elapsed_note if log_name == "tests.log" else ""))
    _ = env_note

    def read(name: str) -> str:
        p = CHECKS / name
        return p.read_text(encoding="utf-8") if p.exists() else ""

    for ac, log_name in [("AC1", "ac1-outline.log"), ("AC2", "ac2-quant.log"),
                         ("AC3", "ac3-incidents.log"), ("AC4", "ac4-materials.log")]:
        text = read(log_name)
        result = "PASS" if f"# RESULT {ac} = PASS" in text else "FAIL"
        n_rows = len([ln for ln in text.splitlines() if ln.startswith(ac + "｜")])
        n_fail = len([ln for ln in text.splitlines() if ln.startswith(ac + "｜") and "｜FAIL｜" in ln])
        summary.append(f"{ac}｜检查项数量｜≥1｜{n_rows} 项（FAIL {n_fail}）｜docs/checks/{log_name}")
        summary.append(f"{ac}｜校验结论｜PASS｜{result}｜docs/checks/{log_name}")

    rev = "PASS" if "# RESULT REVERSE = PASS" in read("reverse.log") else "FAIL"
    summary.append(f"AC1-AC4｜反向对照｜7 个用例全部变红｜{rev}｜docs/checks/reverse.log")
    art = "PASS" if "# RESULT ARTIFACTS = PASS" in read("artifacts.log") else "FAIL"
    summary.append(f"AC1-AC4｜产物核对｜文件名/条目数与数据一致｜{art}｜docs/checks/artifacts.log")
    tests = read("tests.log")
    ok = "OK" in tests and "FAILED" not in tests
    n_tests = tests.count("... ok")
    summary.append(f"AC1-AC4｜单元测试｜全部通过｜{n_tests} 个用例 {'OK' if ok else 'FAILED'}｜docs/checks/tests.log")
    # 可重放性：再跑一次 build，比对全部交付物字节是否一致
    def digests() -> dict[str, str]:
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted((ROOT / "docs" / "research").glob("*")) if p.is_file()}

    before = digests()
    again = subprocess.run([sys.executable, "tools/build.py"], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
    after = digests()
    same = before == after and again.returncode == 0
    (CHECKS / "determinism.log").write_text(
        "# 重建一致性日志\n# 字段：AC编号｜状态项｜期望值｜实测值｜证据文件\n"
        + "\n".join(f"AC1｜重建后字节一致｜{k} 不变｜{('一致' if before.get(k) == after.get(k) else '变化')}"
                    f"｜docs/checks/determinism.log" for k in sorted(before))
        + f"\n# RESULT DETERMINISM = {'PASS' if same else 'FAIL'}\n", encoding="utf-8")
    summary.append(f"AC1｜重复构建字节一致｜5 个交付物全部不变｜{'PASS' if same else 'FAIL'}｜docs/checks/determinism.log")
    if not same:
        rc = 1

    files = sorted(p for p in (ROOT / "docs" / "research").glob("*") if p.is_file())
    summary.append(f"DELIVERABLES｜交付物文件数｜≥5｜{len(files)}｜docs/research/")
    for p in files:
        summary.append(f"DELIVERABLES｜{p.name}｜非空｜{p.stat().st_size} 字节｜docs/research/{p.name}")
    summary.append(f"BUILD｜生成管线退出码｜0｜{rc}｜docs/checks/build.log")
    summary.append("# RESULT RUN_ALL = " + ("PASS" if rc == 0 else "FAIL"))
    (CHECKS / "ac-states.log").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("\n".join(summary))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())

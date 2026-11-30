# -*- coding: utf-8 -*-
"""校验器单元测试：区间解析、四组 AC 检查的正反用例。

运行：python -m unittest discover -s tools -p "test_*.py" -v
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_interview as ci  # noqa: E402


def load_outline() -> dict:
    with ci.DATA.open(encoding="utf-8") as fh:
        return json.load(fh)


class TestParseRange(unittest.TestCase):
    def test_closed_range(self) -> None:
        self.assertEqual(ci.parse_range("6–10 分钟"), (6.0, 10.0))
        self.assertEqual(ci.parse_range("11–30 人"), (11.0, 30.0))

    def test_open_ended(self) -> None:
        lo, hi = ci.parse_range("21 分钟以上")
        self.assertEqual(lo, 21.0)
        self.assertEqual(hi, float("inf"))
        self.assertEqual(ci.parse_range("1 小时以内"), (0.0, 1.0))

    def test_unit_stripped(self) -> None:
        self.assertEqual(ci.parse_range("0–5 张"), (0.0, 5.0))
        self.assertEqual(ci.parse_range("0–5 件"), (0.0, 5.0))

    def test_single_value_is_not_range(self) -> None:
        self.assertIsNone(ci.parse_range("10 分钟"))


class TestAc1(unittest.TestCase):
    def test_baseline_passes(self) -> None:
        rec = ci.check_outline(load_outline())
        self.assertEqual(rec.failures(), [])

    def test_question_count_bounds(self) -> None:
        o = load_outline()
        o["parts"][1]["qs"] = o["parts"][1]["qs"] * 2
        rec = ci.check_outline(o)
        self.assertTrue(rec.failures())

    def test_missing_probe_fails(self) -> None:
        o = load_outline()
        o["parts"][0]["qs"][0]["probe"] = ""
        names = [f[0] for f in ci.check_outline(o).failures()]
        self.assertIn("标注·追问提示", names)

    def test_part_names_must_match(self) -> None:
        o = load_outline()
        o["parts"][2]["name"] = "门禁"
        names = [f[0] for f in ci.check_outline(o).failures()]
        self.assertIn("部分名称逐字（顺序一致）", names)

    def test_minutes_must_sum(self) -> None:
        o = load_outline()
        o["parts"][0]["minutes"] += 3
        names = [f[0] for f in ci.check_outline(o).failures()]
        self.assertIn("各题时长之和等于各部分时长之和", names)


class TestAc2(unittest.TestCase):
    def test_baseline_passes(self) -> None:
        rec = ci.check_quant(load_outline())
        self.assertEqual(rec.failures(), [])

    def test_single_value_option_fails(self) -> None:
        o = load_outline()
        for p in o["parts"]:
            for q in p["qs"]:
                if q["kind"] == "quant":
                    q["quant"]["options"] = ["10 分钟", "30 分钟", "60 分钟"]
                    break
            else:
                continue
            break
        names = [f[0] for f in ci.check_quant(o).failures()]
        self.assertIn("区间可解析", names)

    def test_overlapping_options_fail(self) -> None:
        o = load_outline()
        for p in o["parts"]:
            for q in p["qs"]:
                if q["kind"] == "quant":
                    q["quant"]["options"] = ["0–10 人", "5–20 人", "21 人以上"]
                    break
            else:
                continue
            break
        names = [f[0] for f in ci.check_quant(o).failures()]
        self.assertIn("区间不重叠", names)

    def test_missing_named_question_fails(self) -> None:
        o = load_outline()
        for p in o["parts"]:
            for q in p["qs"]:
                if q["kind"] == "quant":
                    q["quant"]["asks"] = q["quant"]["asks"].replace("访客数", "来访量")
        names = [f[0] for f in ci.check_quant(o).failures()]
        self.assertIn("点名题·每日访客数", names)


class TestAc3(unittest.TestCase):
    def test_baseline_passes(self) -> None:
        rec = ci.check_incidents(load_outline())
        self.assertEqual(rec.failures(), [])

    def test_drop_recent_words_fails(self) -> None:
        o = load_outline()
        for p in o["parts"]:
            for q in p["qs"]:
                if q["kind"] == "critical":
                    q["ask"] = q["ask"].replace("最近一次", "通常")
        names = [f[0] for f in ci.check_incidents(o).failures()]
        self.assertIn("题干含「最近一次」逐字", names)

    def test_drop_followup_fails(self) -> None:
        o = load_outline()
        for p in o["parts"]:
            for q in p["qs"]:
                if q["kind"] == "critical":
                    q["probe"] = "还有其他要补充的吗？"
        names = [f[0] for f in ci.check_incidents(o).failures()]
        self.assertIn("追问方向·当时怎么处理", names)
        self.assertIn("追问方向·最后结果如何", names)

    def test_too_few_fails(self) -> None:
        o = load_outline()
        for p in o["parts"]:
            for q in p["qs"]:
                if q["kind"] == "critical":
                    q["kind"] = "routine"
        names = [f[0] for f in ci.check_incidents(o).failures()]
        self.assertIn("关键事件题数量", names)


class TestAc4(unittest.TestCase):
    def test_baseline_passes(self) -> None:
        rec = ci.check_materials(load_outline())
        self.assertEqual(rec.failures(), [])

    def test_missing_mask_fails(self) -> None:
        o = load_outline()
        o["materials"]["items"][0]["mask"] = "提供电子件即可。"
        names = [f[0] for f in ci.check_materials(o).failures()]
        self.assertIn("每项注明脱敏要求", names)

    def test_too_few_items_fails(self) -> None:
        o = load_outline()
        o["materials"]["items"] = o["materials"]["items"][:4]
        names = [f[0] for f in ci.check_materials(o).failures()]
        self.assertIn("清单项数", names)

    def test_missing_named_sheet_fails(self) -> None:
        o = load_outline()
        for item in o["materials"]["items"]:
            if item["name"] == "访客登记表":
                item["name"] = "来访记录"
        names = [f[0] for f in ci.check_materials(o).failures()]
        self.assertIn("必含三张样表", names)


class TestReverseCases(unittest.TestCase):
    def test_every_reverse_case_turns_red(self) -> None:
        o = load_outline()
        for name, ac, data in ci.mutate_cases(copy.deepcopy(o)):
            rec = ci.CHECKERS[ac](data)
            self.assertTrue(rec.failures(), f"反向用例未变红：{name}")


if __name__ == "__main__":
    unittest.main(verbosity=2)

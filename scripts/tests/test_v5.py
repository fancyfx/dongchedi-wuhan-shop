"""Run with python -m pytest scripts/tests or python scripts/tests/test_v5.py."""

import json
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from daily_ingest import apply_catalog_update
from display_gate import numeric_score
from filters import admission_reason
from ranking_v2.evidence import REPORT_FLAGS
from ranking_v2.live_specs import _build_tree_features
from ranking_v2.score import score_listing, space_score, equipment, condition_points

NOW = date(2026, 12, 26)


def sample():
    return dict(
        title="大众 2023款 DSG",
        sku="1",
        shop_id="118608",
        brand="大众",
        sale_status="on_sale",
        product_status=1,
        listed=True,
        is_pre_sale=False,
        plate_date="2023-01-01",
        plate_year=2023,
        mileage_wan=2,
        is_self_trade_car=True,
        price=5,
        cash_price_wan=5,
        landed_extra_yuan=500,
        specs={"transmission": "7挡湿式双离合"},
        evidence=dict(
            sku="1",
            shop_id="118608",
            direct=True,
            source_type=2,
            can_order=True,
            total_yuan=50500,
            cash_yuan=50000,
            registered=1672502400,
            mileage=2,
            report_id="test",
            conclusion=dict.fromkeys(REPORT_FLAGS, 0),
            scores=dict(skeleton=95, power=95, chassis=96),
            defects=[],
        ),
    )


def test_store_status_and_fee():
    item = sample()
    assert score_listing(item, NOW)["recommendation_gate"] == "PASS"
    for patch in (
        dict(is_pre_sale=True),
        dict(sale_status="reserved"),
        dict(listed=False),
        dict(source_type_name="寄售车"),
        dict(shop_id="999"),
    ):
        assert score_listing({**item, **patch}, NOW)["recommendation_gate"] != "PASS"
    for yuan in (59500, 59501):
        item.update(price=yuan / 10000, cash_price_wan=yuan / 10000)
        item["evidence"].update(cash_yuan=yuan, total_yuan=yuan + 500)
        assert bool(admission_reason(item, today=NOW)) == (yuan > 59500)
        assert (score_listing(item, NOW)["recommendation_gate"] == "PASS") == (yuan == 59500)


def test_safety_gate():
    x = sample()
    e = x["evidence"]
    for defect in ("右前门槛内部空腔水渍", "左后制动盘拉伤", "左A柱外板变形", "天窗漏水"):
        e["defects"] = [defect]
        assert score_listing(x, NOW)["recommendation_gate"] == "REVIEW"
    e["defects"] = []
    e["scores"]["skeleton"] = 65
    assert score_listing(x, NOW)["recommendation_gate"] == "REVIEW"
    e["conclusion"]["is_soaked"] = 1
    assert score_listing(x, NOW)["recommendation_gate"] == "VETO"
    assert numeric_score(dict(x, total_score=90, recommendation_gate="REVIEW")) is None


def test_claims_and_condition():
    e = sample()["evidence"]
    unknown = condition_points(e, 3, 2)
    assert unknown["history"] < condition_points(dict(e, claims=0), 3, 2)["history"]
    e["scores"]["skeleton"] = 79
    assert condition_points(e, 3, 2)["structure"] < unknown["structure"]


def test_optional_is_not_standard():
    f = _build_tree_features(
        {
            "主/副驾驶座电动调节": "主● / 副-",
            "巡航系统": "● 定速巡航 / ○ 全速自适应巡航",
            "驾驶辅助影像": "● 倒车影像 / ○ 360度全景影像",
        }
    )
    assert f["power_driver_seat"] and not f["power_passenger_seat"]
    assert not f["acc"] and f["cruise"] == "定速巡航" and not f["camera_360"]
    assert equipment({"features": {"aeb": True}}) > equipment({"features": {"power_tailgate": True}})


def test_space_has_no_body_bonus():
    sp = dict(wheelbase_mm=2700, width_mm=1800, height_mm=1600, cargo_l=410)
    assert space_score(dict(sp, body_type="中型SUV")) == space_score(dict(sp, body_type="紧凑型车"))
    assert space_score(dict(sp, rear_fold=True)) > space_score(sp)


def test_battery_and_brand():
    x = sample()
    a = score_listing(x, NOW)
    assert a["scores"]["powertrain"] > score_listing(dict(x, brand="DS"), NOW)["scores"]["powertrain"]
    x["specs"]["powertrain"] = "phev"
    assert score_listing(x, NOW)["recommendation_gate"] == "REVIEW"
    x.update(
        battery_soh=90, battery_report_verified=True, battery_case_checked=True, warranty_checked=True
    )
    assert score_listing(x, NOW)["recommendation_gate"] == "PASS"


def test_same_price_new_evidence():
    old = dict(
        sample(),
        total_score=80,
        score_eligible=True,
        recommendation_gate="PASS",
        value_rank=3,
        holiday_rank=1,
    )
    new = dict(old, total_score=None, recommendation_gate="REVIEW", condition_gate="MANUAL_REVIEW")
    result = apply_catalog_update([old], [old], [new], [], now=NOW.isoformat())
    assert not result["ranked"] and "ranked_value" not in result
    assert not {"value_rank", "holiday_rank"} & result["inventory"][0].keys()


def test_public_catalog():
    board = json.loads((ROOT / "data/listings-ranked.json").read_text())
    assert board == json.loads((ROOT / "dashboard/public/data/listings-ranked.json").read_text())
    assert len(board) <= 30 and len({x["sku"] for x in board}) == len(board)
    for i, x in enumerate(board, 1):
        assert x["rank"] == i and x["recommendation_gate"] == "PASS"
        assert x["effective_price_wan"] == x["evidence"]["total_yuan"] / 10000 <= 6
        assert x["total_score"] == round(sum(x["sort_scores"]["contributions"].values()), 1)
        assert not any(k.startswith(("value_", "holiday_", "wuhan_")) for k in x)
    assert not list((ROOT / "dashboard/public/data").glob("listings-ranked-*.json"))


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("PASS", name)

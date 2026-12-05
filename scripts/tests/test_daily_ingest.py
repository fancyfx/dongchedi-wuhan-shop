#!/usr/bin/env python3
"""Daily ingest rules: Wuhan-only shop enforcement, dual-board split, snapshots."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from daily_ingest import apply_catalog_update, price_of, run  # noqa: E402
from dcd_fetch import (  # noqa: E402
    FixtureClient,
    build_detail_url,
    build_list_url,
    card_sku,
    fetch_shop_batch,
    normalize_card,
    parse_cash_price,
    parse_sale_status,
)
from display_gate import ranked_threshold  # noqa: E402
from filters import admission_reason, is_zhiying, keep_listing  # noqa: E402
from shops import compute_landed_costs, parse_shop_list_arg  # noqa: E402

TODAY = date(2026, 11, 3)


def _base(**overrides):
    item = {
        "sku": "100",
        "title": "探界者 2022款 535T 驭界版",
        "shop_id": "118608",
        "city": "武汉",
        "is_local_wuhan": True,
        "price": 4.5,
        "cash_price_wan": 4.5,
        "mileage_wan": 3.2,
        "plate_year": 2022,
        "model_year": 2022,
        "badges": ["直营"],
        "is_self_trade_car": True,
        "source_type_name": "自营-个人",
    }
    item.update(overrides)
    return item


def _scored(sku, hol_score, val_score=None, price=4.0, **overrides):
    v_sc = hol_score if val_score is None else val_score
    item = _base(
        sku=sku,
        price=price,
        cash_price_wan=price,
        total_score=hol_score,
        value_total_score=v_sc,
        score_eligible=True,
        condition_gate="PASS",
        recommendation_gate="PASS" if hol_score >= 0 else "VETO",
        value_recommendation_gate="PASS" if v_sc >= 0 else "VETO",
        effective_price_wan=price,
        sort_scores={"price_score": price, "powertrain_score": 90},
        value_sort_scores={"price_score": price, "powertrain_score": 90},
    )
    item.update(overrides)
    return item


def test_zhiying_maps_self_trade_and_rejects_marketing_copy():
    assert is_zhiying({"badges": ["官方保", "直营"], "title": "速腾"})
    assert is_zhiying({"is_self_trade_car": "true", "source_type_name": "自营-个人", "badges": []})
    assert not is_zhiying({"is_self_trade_car": "false", "source_type_name": "第三方", "badges": []})
    assert not is_zhiying({"badges": ["非直营"], "title": "速腾"})
    assert admission_reason(_base(badges=[], is_self_trade_car=False, source_type_name="车商"), today=TODAY) == (
        "not_zhiying_or_self_trade"
    )


def test_wuhan_only_hard_filters_reject_all_non_wuhan_shops():
    assert parse_shop_list_arg("plan_a") == ["118608"]
    assert parse_shop_list_arg("64909,225430") == ["118608"]
    assert keep_listing(_base(), today=TODAY)
    assert admission_reason(_base(cash_price_wan=6.2, price=5.5), today=TODAY).startswith("price_")
    assert keep_listing(_base(price=6.5, cash_price_wan=5.9), today=TODAY)
    assert admission_reason(_base(mileage_wan=10.01), today=TODAY).startswith("mileage_")
    assert "older_than" in admission_reason(_base(plate_year=2015, model_year=2015), today=TODAY)
    # Non-Wuhan direct shops (Hefei 64909, Chongqing 225430, Zhengzhou 175870) MUST be rejected now!
    for remote_sid, remote_city in [("64909", "合肥"), ("225430", "重庆"), ("175870", "郑州"), ("227854", "外店")]:
        r = admission_reason(_base(shop_id=remote_sid, city=remote_city, is_local_wuhan=False), today=TODAY)
        assert r is not None and "not_wuhan_118608" in r
    assert "micro_city" in admission_reason(
        _base(title="宏光MINIEV 2022款", plate_year=2022, badges=["直营"]),
        today=TODAY,
    )


def test_existing_library_is_strictly_wuhan_and_passes_hard_filter():
    path = ROOT / "data" / "listings-filtered.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    assert len(rows) > 0
    assert all(str(r.get("shop_id")) == "118608" for r in rows)
    kept = [row for row in rows if keep_listing(row, today=TODAY)]
    assert len(kept) == len(rows)


def test_catalog_update_purges_non_wuhan_and_builds_dual_boards():
    inventory = [
        _scored("remote_cq", 95.0, 95.0, price=4.5, shop_id="225430", city="重庆", is_local_wuhan=False),
        _scored("wh_suv", 89.0, 81.0, price=5.2, title="探界者 2022款"),
        _scored("wh_sedan", 76.0, 85.0, price=5.9, title="昂克赛拉 2021款"),
        _scored("wh_dmi", -1.0, 82.0, price=4.2, title="秦PLUS DM-i", recommendation_gate="VETO", value_recommendation_gate="PASS"),
        _scored("wh_res", 92.0, 90.0, price=4.0, sale_status="reserved"),
    ]
    res = apply_catalog_update(
        inventory,
        [],
        incoming=[],
        rejected_hard=[],
        display_limit=2,
        now="2026-12-05T10:00:00+08:00",
    )
    inv_skus = {x["sku"] for x in res["inventory"]}
    # Non-Wuhan car purged from inventory!
    assert "remote_cq" not in inv_skus
    # Holiday board top-2: wh_suv (#1), wh_sedan (#2); wh_dmi vetoed on holiday board, wh_res hidden
    assert [x["sku"] for x in res["ranked_holiday"]] == ["wh_suv", "wh_sedan"]
    # Value board top-2: wh_sedan (#1, 85.0), wh_dmi (#2, 82.0)!
    assert [x["sku"] for x in res["ranked_value"]] == ["wh_sedan", "wh_dmi"]
    assert res["ranked_value"][0]["rank"] == 1
    assert res["ranked_value"][0]["holiday_rank"] == 2
    assert res["ranked_value"][1]["rank"] == 2
    assert res["ranked_value"][1]["holiday_rank"] is None


def test_threshold_is_runtime_not_a_constant():
    rows = [_scored(str(i), 100 - i) for i in range(5)]
    assert ranked_threshold(rows, limit=3) == 98
    assert ranked_threshold(rows, limit=100) is None


def test_search_id_paging_shop_filter_and_cash_price():
    def page(skus, search_id, has_more, shops=None):
        cards = []
        for index, sku in enumerate(skus):
            shop = (shops or ["118608"] * len(skus))[index]
            cards.append(
                {
                    "product": {
                        "event_info": {
                            "sku_id": sku,
                            "shop_id": shop,
                            "mileage": "3.20",
                            "year": "2020",
                            "first_registration_time": "1609459200",
                            "is_self_trade_car": "true",
                            "source_type_name": "自营-个人",
                            "series_name": "探界者",
                            "brand_name": "雪佛兰",
                        },
                        "product_desc": {"title": f"探界者 2020款 {sku}", "sub_title": "2020年/3.2万公里"},
                        "product_price": {"text": "5.99", "unit": "万"},
                        "product_tag_list": [],
                    }
                }
            )
        return {
            "status": 0,
            "data": {
                "card_list": cards,
                "event_info": {"search_id": search_id},
                "page": {"has_more": has_more, "offset": 2 if has_more else 0},
            },
        }

    def detail(sku, fen):
        return {
            "status": 0,
            "data": {
                "product": {
                    "product_shop": {"shop_id": "118608"},
                    "sku_list": [
                        {"sku_id": sku, "sku_price": {"price": fen, "price_str": f"{fen / 1_000_000:.2f}", "price_unit": "万"}}
                    ],
                }
            },
        }

    pages = [
        page(["1", "2"], "SID-1", True),
        page(["3", "9"], "SID-2", False, shops=["118608", "64909"]),
    ]
    details = {"1": detail("1", 5890000), "2": detail("2", 3990000), "3": detail("3", 4500000)}
    client = FixtureClient(pages, details)
    batch = fetch_shop_batch(client, page_size=2)
    assert [card_sku(card) for card in batch.cards] == ["1", "2", "3"]
    assert "search_id" in build_list_url(10, 10, "SID-1")
    assert "product_id=1" in build_detail_url("1")
    cash = parse_cash_price(details["1"])
    assert cash["cash_price_wan"] == 5.89
    normalized = normalize_card(pages[0]["data"]["card_list"][0], details["1"])
    assert normalized["is_local_wuhan"] is True
    assert keep_listing(normalized, today=TODAY)

    c_wuhan = compute_landed_costs("118608", city="武汉", api_logistics_yuan=0, api_plate_fee_yuan=500)
    assert c_wuhan["is_local_wuhan"] is True and c_wuhan["landed_extra_yuan"] == 0


def test_pipeline_snapshots_and_dry_run_do_not_touch_catalog():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        catalog = root / "catalog"
        catalog.mkdir()
        existing = _scored("900001", 88, price=5.0, title="探界者 2022款 900001")
        (catalog / "listings-ranked.json").write_text(json.dumps([existing], ensure_ascii=False), encoding="utf-8")
        (catalog / "listings-filtered.json").write_text(json.dumps([existing], ensure_ascii=False), encoding="utf-8")
        before = hashlib.sha256((catalog / "listings-ranked.json").read_bytes()).hexdigest()
        fixtures = root / "fixtures"
        fixtures.mkdir()

        def card(sku, title, self_trade=True, source="自营-个人", shop="118608"):
            return {
                "product": {
                    "event_info": {
                        "sku_id": sku,
                        "shop_id": shop,
                        "mileage": "3.20",
                        "year": "2022",
                        "first_registration_time": "1654041600",
                        "is_self_trade_car": "true" if self_trade else "false",
                        "source_type_name": source,
                    },
                    "product_desc": {"title": title, "sub_title": "2022年/3.2万公里"},
                    "product_price": {"text": "4.00", "unit": "万"},
                    "product_tag_list": [],
                }
            }

        def detail(sku, fen, shop="118608"):
            return {
                "status": 0,
                "data": {
                    "product": {
                        "product_shop": {"shop_id": shop},
                        "sku_list": [{"sku_id": sku, "sku_price": {"price": fen, "price_str": f"{fen / 1_000_000:.2f}", "price_unit": "万"}}],
                    }
                },
            }

        page = {
            "status": 0,
            "data": {
                "card_list": [
                    card("900001", "探界者 2022款 900001"),
                    card("900002", "第三方车 2022款", self_trade=False, source="第三方"),
                    card("900003", "超预算车 2022款"),
                ],
                "event_info": {"search_id": "SNAP"},
                "page": {"has_more": False, "offset": 3},
            },
        }
        (fixtures / "list-page1.json").write_text(json.dumps(page), encoding="utf-8")
        (fixtures / "detail-900001.json").write_text(json.dumps(detail("900001", 5000000)), encoding="utf-8")
        (fixtures / "detail-900002.json").write_text(json.dumps(detail("900002", 3000000)), encoding="utf-8")
        (fixtures / "detail-900003.json").write_text(json.dumps(detail("900003", 6500000)), encoding="utf-8")
        snap = root / "snap"
        summary = run(
            [
                "--fixtures",
                str(fixtures),
                "--catalog-dir",
                str(catalog),
                "--snapshot-dir",
                str(snap),
                "--dry-run",
                "--skip-live-fetch",
                "--display-limit",
                "1",
                "--date",
                "20261103",
            ]
        )
        assert summary["dry_run"] is True
        assert summary["catalog_written"] is False
        assert summary["shops"] == ["118608"]
        assert hashlib.sha256((catalog / "listings-ranked.json").read_bytes()).hexdigest() == before


def test_parse_sale_status():
    sold_payload = {"status": 0, "data": {"product": {"product_status": 0, "sku_list": []}}}
    reserved_payload = {"status": 0, "data": {"product": {"product_status": 5, "sku_list": []}}}
    onsale_payload = {"status": 0, "data": {"product": {"product_status": 1, "sku_list": []}}}
    assert parse_sale_status(sold_payload)["sale_status"] == "sold"
    assert parse_sale_status(reserved_payload)["sale_status"] == "reserved"
    assert parse_sale_status(onsale_payload)["sale_status"] == "on_sale"


def main() -> None:
    tests = [
        test_zhiying_maps_self_trade_and_rejects_marketing_copy,
        test_wuhan_only_hard_filters_reject_all_non_wuhan_shops,
        test_existing_library_is_strictly_wuhan_and_passes_hard_filter,
        test_catalog_update_purges_non_wuhan_and_builds_dual_boards,
        test_threshold_is_runtime_not_a_constant,
        test_search_id_paging_shop_filter_and_cash_price,
        test_pipeline_snapshots_and_dry_run_do_not_touch_catalog,
        test_parse_sale_status,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("ok", fn.__name__)
        except Exception as exc:
            failed += 1
            print("FAIL", fn.__name__, type(exc).__name__, exc)
    if failed:
        raise SystemExit(f"{failed} failed")
    print(f"passed {len(tests)}")


if __name__ == "__main__":
    main()

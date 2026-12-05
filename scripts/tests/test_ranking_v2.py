#!/usr/bin/env python3
"""V4 Wuhan-only dual-angle ranking regression tests."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from filters import admission_reason, keep_listing  # noqa: E402
from ranking_v2.apply_verified import apply_verified_to_listings, effective_price_fields  # noqa: E402
from ranking_v2.data_quality import assess_score_eligibility  # noqa: E402
from ranking_v2.energy import energy_cost_yuan_100km, resolve_ranking_energy  # noqa: E402
from ranking_v2.mileage_score import mileage_score  # noqa: E402
from ranking_v2.score import score_listing  # noqa: E402
from shops import parse_shop_list_arg  # noqa: E402


def _fixture_trim() -> dict:
    return {
        "trim_id": "trim_ah_fixture",
        "canonical_title": "长安CS75 PLUS 2022款 1.5T 自动尊贵版",
        "core_specs": {
            "powertrain": "ice",
            "body_type": "紧凑型SUV",
            "seats": 5,
            "engine": "1.5T 178马力 L4",
            "transmission": "6挡手自一体变速箱(AT)",
            "length_mm": 4690,
            "width_mm": 1865,
            "height_mm": 1710,
            "wheelbase_mm": 2710,
            "fuel_grade": "92",
            "ranking_energy": {"type": "real_world_fuel", "value": 7.5, "unit": "L/100km"},
            "real_world_fuel_l_100km": 7.5,
            "real_world_sample_n": 50,
        },
        "features": {
            "passive_safety": {
                "front_airbags": True,
                "front_side_airbags": True,
                "curtain_airbags": True,
                "tpms_display": True,
            },
            "active_safety": {
                "aeb": True,
                "fcw": True,
                "ldw": True,
                "lka": True,
                "lane_centering": False,
                "bsd": False,
                "dow": False,
            },
            "parking_adas": {
                "front_parking_radar": True,
                "rear_parking_radar": True,
                "surround_360": True,
                "transparent_chassis_540": False,
                "cruise": "adaptive",
                "auto_park": False,
                "remote_park": False,
            },
            "comfort": {
                "sunroof": "全景天窗",
                "power_tailgate": True,
                "keyless_entry": True,
                "remote_start": False,
                "hud": False,
                "wireless_phone_charging": False,
                "driver_power_seat": True,
                "passenger_power_seat": True,
                "front_seat_heating": True,
                "front_seat_ventilation": False,
                "rear_air_vents": True,
                "climate_control": "automatic_dual_zone",
                "leather_seats": False,
            },
            "infotainment": {
                "center_screen_inches": 12.3,
                "carplay": True,
                "carlife": False,
                "phone_link": True,
                "ota": True,
                "full_lcd_cluster": True,
                "chip_8155": False,
            },
        },
        "data_quality": {
            "core_confidence": 0.99,
            "feature_confidence": "high",
            "known_issues": [],
        },
        "sources": [{"source_type": "autohome_exact_trim"}],
    }


def test_new_configuration_store_has_no_legacy_shards():
    index = json.loads((ROOT / "data" / "vehicle-specs-verified.json").read_text(encoding="utf-8"))
    assert index.get("trim_files") == ["specs/exact-trims-auto.json"]
    assert all(str(v).startswith("trim_ah_") for v in (index.get("sku_to_trim") or {}).values())
    for i in range(1, 5):
        assert not (ROOT / "data" / "specs" / f"exact-trims-{i}.json").exists()


def test_wuhan_only_policy_enforced_across_shops_and_catalog():
    assert parse_shop_list_arg(None) == ["118608"]
    assert parse_shop_list_arg("plan_a") == ["118608"]
    assert parse_shop_list_arg("64909,225430,118608") == ["118608"]
    assert parse_shop_list_arg("64909,225430") == ["118608"]

    remote_car = {
        "sku": "r1",
        "title": "测试车 2022款",
        "shop_id": "64909",
        "city": "合肥",
        "is_local_wuhan": False,
        "price": 4.5,
        "cash_price_wan": 4.5,
        "mileage_wan": 3.0,
        "plate_year": 2022,
        "badges": ["直营"],
        "is_self_trade_car": True,
    }
    assert not keep_listing(remote_car)
    assert "not_wuhan_118608" in (admission_reason(remote_car) or "")

    for fname in ("listings-filtered.json", "listings-ranked-holiday.json", "listings-ranked-value.json"):
        p = ROOT / "data" / fname
        if p.exists():
            rows = json.loads(p.read_text(encoding="utf-8"))
            assert all(str(r.get("shop_id") or "") == "118608" for r in rows), fname


def test_exact_trim_replaces_legacy_claims_and_unknown_is_erased():
    verified = {"fixture": {"trim": _fixture_trim()}}
    poisoned = {
        "sku": "fixture",
        "shop_id": "118608",
        "price": 5.0,
        "price_type": "标价",
        "mileage_wan": 3.0,
        "plate_year": 2022,
        "specs": {
            "match_level": "series_year_tier",
            "features": {"aeb": False, "camera_360": False, "seat_ventilation": True},
        },
    }
    patched = apply_verified_to_listings([poisoned], verified)[0]
    specs = patched["specs"]
    feats = specs["features"]
    assert specs["match_level"] == "exact_trim"
    assert specs["configuration_source"] == "exact_trim_v3"
    assert feats["aeb"] is True
    assert feats["camera_360"] is True
    assert feats["seat_ventilation"] is False

    unknown = {
        "sku": "not-verified",
        "shop_id": "118608",
        "price": 4.0,
        "price_type": "标价",
        "mileage_wan": 3.0,
        "plate_year": 2022,
        "specs": {
            "match_level": "series_year_tier",
            "wheelbase_mm": 2700,
            "features": {"aeb": True, "seat_ventilation": True},
            "aeb": True,
        },
    }
    cleaned = apply_verified_to_listings([unknown], verified)[0]
    assert cleaned["specs"]["features"] == {}
    assert cleaned["specs"]["match_level"] == "unverified_config"
    gate = assess_score_eligibility(cleaned)
    assert gate["eligible"] is False


def test_same_trim_cheaper_lower_mileage_wins():
    verified = {"a": {"trim": _fixture_trim()}, "b": {"trim": _fixture_trim()}}
    base = {"shop_id": "118608", "title": "长安CS75 PLUS 2022款", "price_type": "标价", "plate_year": 2022, "specs": {}}
    a = {**base, "sku": "a", "price": 4.8, "mileage_wan": 2.0}
    b = {**base, "sku": "b", "price": 5.4, "mileage_wan": 6.0}
    a2, b2 = apply_verified_to_listings([a, b], verified)
    assert score_listing(a2, mode="holiday")["total_score"] > score_listing(b2, mode="holiday")["total_score"]
    assert score_listing(a2, mode="value")["total_score"] > score_listing(b2, mode="value")["total_score"]


def test_mileage_score_low_beats_high():
    assert mileage_score(2.49) > mileage_score(7.0)


def test_phev_does_not_use_combined_for_cross_powertrain():
    specs = {
        "powertrain": "phev",
        "powertrain_type": "phev",
        "fuel_l_100km": 1.8,
        "official_fuel_l_100km": 1.8,
        "official_standard": "WLTC综合（不可用于跨动力排名）",
        "fuel_grade": "92",
    }
    resolved = resolve_ranking_energy(specs)
    assert resolved["value"] is None

    specs2 = {
        "powertrain": "phev",
        "low_soc_fuel_l_100km": 5.3,
        "fuel_l_100km": 2.87,
        "fuel_grade": "92",
    }
    r2 = resolve_ranking_energy(specs2)
    assert abs(r2["value"] - 5.3) < 0.01


def test_95_costs_more_than_92():
    specs92 = {
        "powertrain": "ice",
        "ranking_energy": {"type": "real_world_fuel", "value": 8.3, "unit": "L/100km"},
        "fuel_grade": "92",
        "real_world_sample_n": 50,
    }
    specs95 = {
        "powertrain": "ice",
        "ranking_energy": {"type": "real_world_fuel", "value": 8.3, "unit": "L/100km", "fuel_grade": "95"},
        "fuel_grade": "95",
        "real_world_sample_n": 50,
    }
    assert energy_cost_yuan_100km(specs95)["energy_cost_yuan_100km"] > energy_cost_yuan_100km(specs92)["energy_cost_yuan_100km"]


def test_finance_reserve():
    ep = effective_price_fields(4.99, "分期")
    assert ep["needs_cash_quote"] is True
    assert abs(ep["effective_price_wan"] - 5.49) < 0.01


def test_dual_angle_veto_and_board_divergence():
    suv_at = _fixture_trim()
    dct_niche = _fixture_trim()
    dct_niche["core_specs"]["transmission"] = "7挡湿式双离合变速箱(DCT)"

    dmi_trim = _fixture_trim()
    dmi_trim["core_specs"]["powertrain"] = "phev"
    dmi_trim["core_specs"]["body_type"] = "紧凑型车"
    dmi_trim["core_specs"]["engine"] = "1.5L 110马力 L4"
    dmi_trim["core_specs"]["transmission"] = "电子无级变速箱(E-CVT)"
    dmi_trim["core_specs"]["low_soc_fuel_l_100km"] = 4.2

    sedan_mazda = _fixture_trim()
    sedan_mazda["core_specs"]["body_type"] = "紧凑型车"
    sedan_mazda["core_specs"]["height_mm"] = 1445
    sedan_mazda["core_specs"]["engine"] = "2.0L 158马力 L4 自然吸气"
    sedan_mazda["core_specs"]["transmission"] = "6挡手自一体变速箱(AT)"

    lux_trim = _fixture_trim()

    verified = {
        "suv_at": {"trim": suv_at},
        "niche": {"trim": dct_niche},
        "dmi": {"trim": dmi_trim},
        "mazda": {"trim": sedan_mazda},
        "lux": {"trim": lux_trim},
    }
    rows = apply_verified_to_listings(
        [
            {"sku": "suv_at", "shop_id": "118608", "title": "长安CS75 PLUS 2022款 1.5T 自动豪华型", "price": 4.99, "price_type": "现金价", "mileage_wan": 3.3, "plate_year": 2022, "model_year": 2022},
            {"sku": "niche", "shop_id": "118608", "title": "风行T5 EVO 2021款 1.5TD DCT星耀版", "price": 4.99, "price_type": "现金价", "mileage_wan": 3.3, "plate_year": 2022, "model_year": 2021},
            {"sku": "dmi", "shop_id": "118608", "title": "秦PLUS DM 2022款 DM-i 55KM 旗舰型", "price": 4.2, "price_type": "现金价", "mileage_wan": 4.0, "plate_year": 2022, "model_year": 2022},
            {"sku": "mazda", "shop_id": "118608", "title": "马自达3 昂克赛拉 2021款 2.0L 自动质雅版", "price": 5.5, "price_type": "现金价", "mileage_wan": 3.1, "plate_year": 2022, "model_year": 2021},
            {"sku": "lux", "shop_id": "118608", "title": "凯迪拉克XT4 2018款 28T 两驱豪华型", "price": 5.6, "price_type": "现金价", "mileage_wan": 8.0, "plate_year": 2019, "model_year": 2018},
        ],
        verified,
    )
    hol = {r["sku"]: score_listing(r, mode="holiday") for r in rows}
    val = {r["sku"]: score_listing(r, mode="value") for r in rows}

    # 1. Luxury high repair-cost car is vetoed on BOTH boards
    assert hol["lux"]["recommendation_gate"] == "VETO"
    assert val["lux"]["recommendation_gate"] == "VETO"

    # 2. PHEV is vetoed on Holiday board (long-term parking risk), admitted on Value board
    assert hol["dmi"]["recommendation_gate"] == "VETO"
    assert val["dmi"]["recommendation_gate"] == "PASS"

    # 3. Mainstream AT SUV crushes cold-brand DCT SUV on Holiday board
    assert hol["suv_at"]["total_score"] - hol["niche"]["total_score"] >= 8.0

    # 4. Hard-currency Mazda3 sedan scores higher on Value board than on SUV-focused Holiday board
    assert val["mazda"]["total_score"] > hol["mazda"]["total_score"]


def main():
    tests = [
        test_new_configuration_store_has_no_legacy_shards,
        test_wuhan_only_policy_enforced_across_shops_and_catalog,
        test_exact_trim_replaces_legacy_claims_and_unknown_is_erased,
        test_same_trim_cheaper_lower_mileage_wins,
        test_mileage_score_low_beats_high,
        test_phev_does_not_use_combined_for_cross_powertrain,
        test_95_costs_more_than_92,
        test_finance_reserve,
        test_dual_angle_veto_and_board_divergence,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
    if failed:
        raise SystemExit(f"{failed} tests failed")
    print(f"ALL {len(tests)} PASSED")


if __name__ == "__main__":
    main()

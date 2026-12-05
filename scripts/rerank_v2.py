#!/usr/bin/env python3
"""V4 Wuhan-only dual-angle re-rank engine.

Strictly filters to Dongchedi Wuhan store (shop_id=118608) and produces two distinct
advisor boards:
1. Holiday Board (`listings-ranked-holiday.json` & `listings-ranked.json`):
   节假日长停 · 大空间高配省心榜（大空间 + 高配置 + 维修省心 + 耐低频长停，禁插混/纯电）
2. Value Board (`listings-ranked-value.json` & `listings-ranked-wuhan.json`):
   日常通勤 · 保值省心硬通货榜（三大件零故障 + 油耗经济 + 高流通残值，轿/SUV同权）
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from display_gate import (  # noqa: E402
    DISPLAY_LIMIT,
    apply_display_flags,
    build_value_board,
    display_sort_key,
    is_local_wuhan,
    numeric_value_score,
)
from filters import FILTER_META, filter_listings  # noqa: E402
from ranking_v2.apply_verified import apply_verified_to_listings, load_verified_by_sku  # noqa: E402
from ranking_v2.config import ENERGY, FINANCE, SCORE_VERSION, WEIGHTS_HOLIDAY, WEIGHTS_VALUE  # noqa: E402
from ranking_v2.data_quality import assess_score_eligibility  # noqa: E402
from ranking_v2.score import score_listing  # noqa: E402
from rerank_composite import map_manufacturer, series_key  # noqa: E402
from shops import BUYER_CITY, DIRECT_SHOPS, WUHAN_ONLY_SHOP_IDS, WUHAN_SHOP_ID  # noqa: E402


def dump_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def build_evaluation(item: dict, result: dict) -> str:
    if result.get("recommendation_gate") == "VETO":
        reasons = result.get("veto_reasons") or ["不符合选车风控铁律"]
        return "一票否决：" + "；".join(reasons) + "。"
    profile = result.get("v3_profile") or {}
    if profile.get("recommend_reason"):
        text = str(profile["recommend_reason"])
        if item.get("needs_cash_quote"):
            text += " 分期价需询现金价。"
        return text
    bits = list(result.get("reasons") or [])[:3]
    warns = result.get("warnings") or []
    text = "；".join(bits)
    if warns:
        text += "。提示：" + "；".join(str(w) for w in warns[:2])
    return text + ("。" if text and not text.endswith("。") else "")


def issue_evaluation(issues: list[dict]) -> str:
    messages = [str(x.get("message") or x.get("code")) for x in issues]
    if not messages:
        messages = ["数据不足"]
    return "；".join(messages[:4]) + "，不参与评分。"


def _pack_sort_scores(item: dict, result: dict, old_ss: dict, weights: dict, mode_note: str) -> dict:
    profile = result["v3_profile"] or {}
    return {
        **old_ss,
        "score_version": SCORE_VERSION,
        "mode": result.get("mode"),
        "total_score": result["total_score"],
        "powertrain_score": result["scores"]["powertrain"],
        "config_score": result["scores"]["config"],
        "value_price_score": result["scores"]["value_price"],
        "condition_score": result["scores"]["condition"],
        "space_score": result["scores"]["space"],
        "price_score": result["scores"]["value_price"],
        "operating_cost_score": result["scores"]["operating_cost"],
        "age_score": result["scores"]["age"],
        "mileage_score": result["scores"]["mileage"],
        "body_preference_score": result["scores"]["body_preference"],
        "data_quality_score": result["scores"]["data_quality"],
        "config_norm": result["scores"]["config"],
        "space_norm": result["scores"]["space"],
        "fuel_norm": result["scores"]["operating_cost"],
        "suv_score": result["scores"]["body_preference"],
        "config_proxy": result["scores"]["config"],
        "space_proxy": result["scores"]["space"],
        "fuel_proxy": result["scores"]["operating_cost"],
        "is_suv": result["is_suv"],
        "price": item.get("price"),
        "effective_price_wan": result["effective_price_wan"],
        "msrp_wan": profile.get("msrp_wan"),
        "discount_fold": profile.get("discount_fold"),
        "weights": dict(weights),
        "energy": result["energy"],
        "confidence": result["confidence"],
        "reasons": result["reasons"],
        "warnings": result["warnings"],
        "condition_gate": result["condition_gate"],
        "recommendation_gate": result["recommendation_gate"],
        "note": mode_note,
    }


def score_one(item: dict, reviews_by_series: dict | None = None) -> dict:
    """Score one Wuhan listing under both `holiday` (primary) and `value` (hard-currency) modes."""
    brand, manu, inferred = map_manufacturer(item["title"])
    item["brand"] = brand
    item["manufacturer"] = manu
    item["manufacturer_inferred"] = inferred
    item["series"] = series_key(item["title"])
    if reviews_by_series and item["series"] in reviews_by_series:
        item["owner_reviews"] = reviews_by_series[item["series"]]
    else:
        item.setdefault("owner_reviews", {"summary": "", "sources": [], "found": False})
    item.setdefault("sale_status", "on_sale")

    old_total = item.get("total_score")
    old_ss = dict(item.get("sort_scores") or {})
    quality = assess_score_eligibility(item)
    item["score_eligible"] = bool(quality["eligible"])
    item["data_issues"] = quality["issues"]
    item["config_coverage"] = round(float(quality["config_coverage"]), 4)
    item["energy_confidence"] = round(float(quality["energy_confidence"]), 3)

    if not quality["eligible"]:
        item["score_version"] = SCORE_VERSION
        item["score_v1"] = old_total
        item["total_score"] = None
        item["value_total_score"] = None
        item["rank"] = None
        item["condition_gate"] = "DATA_ISSUE"
        item["recommendation_gate"] = "DATA_ISSUE"
        item["value_recommendation_gate"] = "DATA_ISSUE"
        item["veto_reasons"] = []
        item["value_veto_reasons"] = []
        item["v3_profile"] = None
        item["value_profile"] = None
        item["evaluation"] = issue_evaluation(quality["issues"])
        item["value_evaluation"] = item["evaluation"]
        item["score_reasons"] = []
        item["score_warnings"] = [x["message"] for x in quality["issues"]]
        item["sort_scores"] = {
            "score_version": SCORE_VERSION,
            "total_score": None,
            "config_score": None,
            "config_norm": None,
            "config_proxy": None,
            "is_suv": "suv" in str((item.get("specs") or {}).get("body_type") or "").lower(),
            "price": item.get("price"),
            "effective_price_wan": item.get("effective_price_wan"),
            "condition_gate": "DATA_ISSUE",
            "note": "详细配置数据不足，不参与评分",
        }
        item["value_sort_scores"] = dict(item["sort_scores"])
        return item

    res_hol = score_listing(item, mode="holiday")
    if res_hol["condition_gate"] == "REJECT" or res_hol["recommendation_gate"] == "VETO":
        res_hol["total_score"] = -1.0

    res_val = score_listing(item, mode="value")
    if res_val["condition_gate"] == "REJECT" or res_val["recommendation_gate"] == "VETO":
        res_val["total_score"] = -1.0

    item["score_version"] = SCORE_VERSION
    item["score_v1"] = old_total
    item["total_score"] = res_hol["total_score"]
    item["condition_gate"] = res_hol["condition_gate"]
    item["recommendation_gate"] = res_hol["recommendation_gate"]
    item["veto_reasons"] = res_hol["veto_reasons"]
    item["v3_profile"] = res_hol["v3_profile"]
    item["evaluation"] = build_evaluation(item, res_hol)
    item["score_reasons"] = res_hol["reasons"]
    item["score_warnings"] = res_hol["warnings"]
    item["confidence"] = res_hol["confidence"]
    item["sort_scores"] = _pack_sort_scores(
        item,
        res_hol,
        old_ss,
        WEIGHTS_HOLIDAY,
        f"V4 Holiday Tourer (大空间+高配+维修省心+耐长停) score_version={SCORE_VERSION}; weights={WEIGHTS_HOLIDAY}",
    )

    # Secondary perspective: Daily Hard-Currency & Resale Value
    item["value_total_score"] = res_val["total_score"]
    item["value_recommendation_gate"] = res_val["recommendation_gate"]
    item["value_veto_reasons"] = res_val["veto_reasons"]
    item["value_profile"] = res_val["v3_profile"]
    item["value_evaluation"] = build_evaluation(item, res_val)
    item["value_reasons"] = res_val["reasons"]
    item["value_warnings"] = res_val["warnings"]
    item["value_sort_scores"] = _pack_sort_scores(
        item,
        res_val,
        {},
        WEIGHTS_VALUE,
        f"V4 Daily Hard-Currency (保值硬通货+省心低耗+轿SUV同权) score_version={SCORE_VERSION}; weights={WEIGHTS_VALUE}",
    )
    return item


def _veto_breakdown(items: list[dict], gate_key: str = "recommendation_gate", reason_key: str = "veto_reasons") -> dict[str, int]:
    counts = {"ev_phev": 0, "bev": 0, "phev": 0, "three_cyl": 0, "dry_dct": 0, "luxury_or_rare": 0, "small_or_mt": 0}
    for x in items:
        if x.get(gate_key) != "VETO":
            continue
        blob = " ".join(x.get(reason_key) or [])
        if "纯电" in blob:
            counts["bev"] += 1
            counts["ev_phev"] += 1
        elif "插混" in blob:
            counts["phev"] += 1
            counts["ev_phev"] += 1
        if "三缸" in blob:
            counts["three_cyl"] += 1
        if "干式双离合" in blob:
            counts["dry_dct"] += 1
        if "豪华" in blob or "退市" in blob or "双涡流" in blob:
            counts["luxury_or_rare"] += 1
        if "小型" in blob or "手动" in blob:
            counts["small_or_mt"] += 1
    return counts


def main() -> None:
    verified_path = ROOT / "data" / "vehicle-specs-verified.json"
    reviews_path = ROOT / "data" / "owner-reviews-by-series.json"
    reviews_by_series = json.loads(reviews_path.read_text(encoding="utf-8")) if reviews_path.exists() else {}
    src = None
    for candidate in (
        ROOT / "data" / "listings-filtered.json",
        ROOT / "listings-filtered.json",
        ROOT / "data" / "listings-ranked.json",
        ROOT / "listings-ranked.json",
    ):
        if candidate.exists():
            src = candidate
            break
    if not src:
        raise SystemExit("no listings source")

    raw = json.loads(src.read_text(encoding="utf-8"))
    # Strict Wuhan-only hard filter: drops all non-118608 listings immediately
    listings, excluded = filter_listings(raw)
    listings = [x for x in listings if is_local_wuhan(x)]
    n_before = len(raw)

    verified = load_verified_by_sku(verified_path) if verified_path.exists() else {}
    listings = apply_verified_to_listings(listings, verified)

    holiday_eligible: list[dict] = []
    below_extra: list[dict] = []
    data_issues: list[dict] = []

    for item in listings:
        score_one(item, reviews_by_series=reviews_by_series)
        if not item.get("score_eligible"):
            data_issues.append(item)
        elif item.get("sale_status") in {"sold", "reserved"} or item.get("recommendation_gate") == "VETO":
            item["display"] = False
            item["holiday_display"] = False
            item["rank"] = None
            item["holiday_rank"] = None
            below_extra.append(item)
        else:
            holiday_eligible.append(item)

    holiday_eligible.sort(key=display_sort_key)
    holiday_display, scored_below = apply_display_flags(holiday_eligible, DISPLAY_LIMIT)

    all_scored_pool = holiday_eligible + below_extra
    value_display = build_value_board(all_scored_pool, DISPLAY_LIMIT)

    # Sync cross-board `value_rank` back onto holiday_display items
    for item in holiday_display:
        item["holiday_rank"] = item["rank"]

    below = scored_below + below_extra
    ranked = holiday_eligible + below_extra

    data_issues.sort(
        key=lambda x: (
            0 if any(i.get("code") == "detailed_config_insufficient" for i in x.get("data_issues") or []) else 1,
            float(x.get("price") or 99),
            str(x.get("title") or ""),
        )
    )
    for item in data_issues:
        item["display"] = False
        item["holiday_display"] = False
        item["rank"] = None
        item["holiday_rank"] = None
        item["value_library_rank"] = None
        item["value_display"] = False
        item["value_rank"] = None
        item["wuhan_library_rank"] = None
        item["wuhan_display"] = False
        item["wuhan_rank"] = None

    tz = timezone(timedelta(hours=8))
    now = datetime.now(tz).isoformat(timespec="seconds")
    shortlist = holiday_display[:30]
    cheapest = sorted(
        holiday_display,
        key=lambda x: (
            float(x.get("effective_price_wan") or x["price"]),
            -float(x.get("total_score") or 0),
        ),
    )[:30]

    reserved_count = sum(1 for x in listings if x.get("sale_status") == "reserved")
    on_sale_count = sum(1 for x in listings if x.get("sale_status") != "reserved")
    hol_vetoed_count = sum(1 for x in listings if x.get("recommendation_gate") == "VETO")
    val_vetoed_count = sum(1 for x in listings if x.get("value_recommendation_gate") == "VETO")
    val_eligible_count = sum(1 for x in all_scored_pool if numeric_value_score(x) is not None)
    hol_veto_bd = _veto_breakdown(listings, "recommendation_gate", "veto_reasons")

    meta_path = ROOT / "data" / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    filters = dict(meta.get("filters") or {})
    filters.update({"price": "<=6万", "mileage": "<=10万公里", "vehicle_age": "<=10年", **FILTER_META})
    meta["filters"] = filters
    meta["shop_id"] = WUHAN_SHOP_ID
    meta["shop_name"] = "懂车帝汽车商城·武汉店"
    meta["buyer_city"] = BUYER_CITY
    meta["shop_scope"] = "wuhan_local_only"
    meta["score_version"] = SCORE_VERSION
    meta["sort_preference"] = "v4_0_wuhan_only_dual_angle_boards"
    meta["sort_method"] = "ranking_v4_holiday_tourer_and_daily_hard_currency"
    meta["sort_weights"] = WEIGHTS_HOLIDAY
    meta["sort_weights_value"] = WEIGHTS_VALUE
    meta["sort_formula"] = (
        "仅限武汉本店现车（剔除一切异地店）；"
        "榜单A[节假日长停·大空间高配榜] = 0.28*大空间 + 0.28*耐静置好修三大件 + 0.24*长途智驾舒适配置 + 0.12*车况 + 0.08*全款折旧值（禁纯电/插混/三缸/干式双离合/老豪车/微型小车）；"
        "榜单B[日常通勤·保值硬通货榜] = 0.35*三大件与保值流通率 + 0.22*车况里程 + 0.18*全款与油耗经济性 + 0.15*实用安全配置 + 0.10*均衡空间（轿SUV同权）"
    )
    meta["energy_prices"] = {
        "gas_92_yuan_l": ENERGY["gas_92_yuan_l"],
        "gas_95_yuan_l": ENERGY["gas_95_yuan_l"],
        "home_electricity_yuan_kwh": ENERGY["home_electricity_yuan_kwh"],
        "public_electricity_yuan_kwh": ENERGY["public_electricity_yuan_kwh"],
        "wltc_fallback_multiplier": ENERGY["wltc_fallback_multiplier"],
        "nedc_fallback_multiplier": ENERGY["nedc_fallback_multiplier"],
    }
    meta["energy_scenario"] = ENERGY["default_scenario"]
    meta["finance_reserve_wan"] = FINANCE["unknown_all_in_reserve_wan"]
    meta["verified_specs_file"] = "data/vehicle-specs-verified.json"
    meta["verified_sku_count"] = len(verified)
    meta["ranked_at"] = now
    meta["ranked_count"] = len(holiday_display)
    meta["library_scored_count"] = len(holiday_eligible)
    meta["below_display_count"] = len(below)
    meta["display_limit"] = DISPLAY_LIMIT
    meta["display_score_floor"] = holiday_display[-1]["total_score"] if holiday_display else None
    meta["data_issue_count"] = len(data_issues)
    meta["filtered_count"] = len(listings)
    meta["on_sale_count"] = on_sale_count
    meta["reserved_count"] = reserved_count
    meta["vetoed_count"] = hol_vetoed_count
    meta["veto_breakdown"] = hol_veto_bd
    excluded_bev = [x for x in excluded if str(x.get("reason") or "").startswith(("pure_bev", "micro_city"))]
    meta["excluded_short_range_bev_count"] = len(excluded_bev)
    meta["excluded_short_range_bev"] = excluded_bev
    meta["excluded_non_wuhan_count"] = sum(1 for x in excluded if "wuhan" in str(x.get("reason") or "") or "shop_id" in str(x.get("reason") or ""))
    meta["bev_filter"] = FILTER_META.get("exclude_short_range_bev_desc")
    meta["data_quality_policy"] = {
        "exact_trim_only": True,
        "min_config_coverage": 0.60,
        "unscored_message": "详细配置数据不足",
        "issues_file": "data/data-issues.json",
    }

    shops_summary = []
    for sid in WUHAN_ONLY_SHOP_IDS:
        reg = DIRECT_SHOPS.get(sid) or {}
        shops_summary.append({
            "shop_id": sid,
            "name": reg.get("name") or sid,
            "short_name": reg.get("short_name") or sid,
            "city": reg.get("city") or "武汉",
            "kind": reg.get("kind") or "直营大店",
            "is_local": True,
            "logistics_fee_yuan": 0,
            "inventory_count": len(listings),
            "top_count": len(holiday_display),
        })
    meta["shops"] = shops_summary
    meta["boards"] = {
        "holiday": {
            "key": "holiday",
            "label": "节假日大空间高配榜",
            "subtitle": "大空间 · 高配智驾 · 耐静置好修（纯油严选）",
            "data_file": "listings-ranked-holiday.json",
            "inventory_count": len(listings),
            "on_sale_count": on_sale_count,
            "reserved_count": reserved_count,
            "vetoed_count": hol_vetoed_count,
            "eligible_count": len(holiday_eligible),
            "ranked_count": len(holiday_display),
            "display_limit": DISPLAY_LIMIT,
            "display_score_floor": holiday_display[-1]["total_score"] if holiday_display else None,
        },
        "value": {
            "key": "value",
            "label": "日常保值硬通货榜",
            "subtitle": "三大件稳 · 低耗省心 · 二手高残值（轿SUV同权）",
            "data_file": "listings-ranked-value.json",
            "inventory_count": len(listings),
            "on_sale_count": on_sale_count,
            "reserved_count": reserved_count,
            "vetoed_count": val_vetoed_count,
            "eligible_count": val_eligible_count,
            "ranked_count": len(value_display),
            "display_limit": DISPLAY_LIMIT,
            "display_score_floor": value_display[-1]["total_score"] if value_display else None,
        },
    }
    meta["value_ranked_count"] = len(value_display)
    meta["value_eligible_count"] = val_eligible_count
    meta["value_display_score_floor"] = value_display[-1]["total_score"] if value_display else None
    meta["wuhan_ranked_count"] = len(value_display)
    meta["wuhan_eligible_count"] = val_eligible_count
    meta["wuhan_display_score_floor"] = value_display[-1]["total_score"] if value_display else None
    meta["pricing_policy"] = "仅限懂车帝武汉店（shop_id=118608）本地现车，按全款现金价 ≤ 6.0 万直提核算（0 异地物流费）"
    meta["notes"] = (
        f"算法版本 {SCORE_VERSION}（仅限武汉本店现车 · 双视角严选榜单）。"
        f"武汉本店在库 {len(listings)} 台（在售 {on_sale_count} / 锁单隐藏 {reserved_count} / 参配待补 {len(data_issues)}），"
        f"已彻底剔除异地门店车源。"
        f"【节假日大空间高配榜】合格 {len(holiday_eligible)} 台，展示 Top {len(holiday_display)}；"
        f"【日常保值硬通货榜】合格 {val_eligible_count} 台，展示 Top {len(value_display)}。"
    )
    meta["filter_pipeline"] = (
        f"仅限武汉本店(118608) → 全款现金价≤6.0万 → 锁单隐藏({reserved_count}) → "
        f"双视角独立风控与评分 → 假日大空间榜 Top {len(holiday_display)} & 保值硬通货榜 Top {len(value_display)}；"
        f"source={n_before} wuhan_kept={len(listings)} data_issues={len(data_issues)}"
    )

    all_filtered = ranked + data_issues
    for p in (
        ROOT / "listings-ranked-holiday.json",
        ROOT / "data" / "listings-ranked-holiday.json",
        ROOT / "listings-ranked.json",
        ROOT / "data" / "listings-ranked.json",
    ):
        dump_json(p, holiday_display)
    for p in (
        ROOT / "listings-ranked-value.json",
        ROOT / "data" / "listings-ranked-value.json",
        ROOT / "listings-ranked-wuhan.json",
        ROOT / "data" / "listings-ranked-wuhan.json",
    ):
        dump_json(p, value_display)
    dump_json(ROOT / "data" / "listings-below-display.json", below)
    for p in (ROOT / "listings-filtered.json", ROOT / "data" / "listings-filtered.json"):
        dump_json(p, all_filtered)
    for p in (ROOT / "shortlist-ranked.json", ROOT / "data" / "shortlist-ranked.json"):
        dump_json(p, shortlist)
    for p in (ROOT / "shortlist-cheapest.json", ROOT / "data" / "shortlist-cheapest.json"):
        dump_json(p, cheapest)
    dump_json(ROOT / "data" / "data-issues.json", data_issues)
    dump_json(ROOT / "data" / "excluded-short-range-bev.json", excluded_bev)
    dump_json(meta_path, meta)

    dash = ROOT / "dashboard" / "public" / "data"
    if dash.exists():
        for name in (
            "listings-ranked-holiday.json",
            "listings-ranked-value.json",
            "listings-ranked.json",
            "listings-ranked-wuhan.json",
            "listings-filtered.json",
            "shortlist-ranked.json",
            "shortlist-cheapest.json",
            "data-issues.json",
            "meta.json",
            "vehicle-specs-verified.json",
        ):
            srcp = ROOT / "data" / name
            if srcp.exists():
                dump_json(dash / name, json.loads(srcp.read_text(encoding="utf-8")))

    print(f"SRC {src} (raw={n_before} -> wuhan_only={len(listings)})")
    print(
        f"SCORE_VERSION {SCORE_VERSION} WUHAN_FILTERED {len(listings)} ON_SALE {on_sale_count} "
        f"RESERVED {reserved_count} HOLIDAY_ELIGIBLE {len(holiday_eligible)} VALUE_ELIGIBLE {val_eligible_count} "
        f"HOLIDAY_TOP {len(holiday_display)} VALUE_TOP {len(value_display)} DATA_ISSUES {len(data_issues)}"
    )
    print("\n=== BOARD A: 节假日长停 · 大空间高配省心榜 TOP 15 ===")
    for x in holiday_display[:15]:
        prof = x.get("v3_profile") or {}
        print(
            f"{x['rank']:2} | {x['total_score']:5.1f} | {x.get('effective_price_wan'):4.2f}w "
            f"({prof.get('discount_fold') or '-'}折) | {x.get('plate_year')}年/{x.get('mileage_wan')}万km | "
            f"{prof.get('gearbox_label') or ''} | {x['title'][:30]} | sku={x['sku']}"
        )
    print("\n=== BOARD B: 日常通勤 · 保值省心硬通货榜 TOP 15 ===")
    for x in value_display[:15]:
        prof = x.get("v3_profile") or {}
        print(
            f"{x['rank']:2} | {x['total_score']:5.1f} | {x.get('effective_price_wan'):4.2f}w "
            f"({prof.get('discount_fold') or '-'}折) | {x.get('plate_year')}年/{x.get('mileage_wan')}万km | "
            f"{prof.get('gearbox_label') or ''} | {x['title'][:30]} | sku={x['sku']}"
        )


if __name__ == "__main__":
    main()

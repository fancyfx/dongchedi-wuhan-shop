#!/usr/bin/env python3
"""Offline rerank of the last Wuhan inventory with the same engine as daily ingest."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from filters import filter_listings
from ranking_v2.apply_verified import apply_verified_to_listings, load_verified_by_sku
from ranking_v2.config import SCORE_VERSION, WEIGHTS
from ranking_v2.data_quality import assess_score_eligibility
from ranking_v2.score import score_listing
from rerank_composite import map_manufacturer, series_key


def build_evaluation(item: dict, result: dict) -> str:
    if result.get("recommendation_gate") == "REVIEW":
        return "待复检：" + "、".join(result["veto_reasons"])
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


def _pack_sort_scores(item: dict, result: dict, weights: dict, mode_note: str) -> dict:
    profile = result["v3_profile"] or {}
    return {
        "condition_points": result["condition_points"],
        "contributions": result["contributions"],
        "score_version": SCORE_VERSION,
        "total_score": item.get("total_score"),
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
    """Score one Wuhan listing for holiday use."""
    brand, manu, inferred = map_manufacturer(item["title"])
    item["brand"] = (item.get("evidence") or {}).get("brand") or brand
    item["manufacturer"] = manu
    item["manufacturer_inferred"] = inferred
    item["series"] = series_key(item["title"])
    if reviews_by_series and item["series"] in reviews_by_series:
        item["owner_reviews"] = reviews_by_series[item["series"]]
    else:
        item.setdefault("owner_reviews", {"summary": "", "sources": [], "found": False})
    item.setdefault("sale_status", "unknown")
    item["library_rank"] = None

    quality = assess_score_eligibility(item)
    item["score_eligible"] = bool(quality["eligible"])
    item["data_issues"] = quality["issues"]
    item["config_coverage"] = round(float(quality["config_coverage"]), 4)
    item["energy_confidence"] = round(float(quality["energy_confidence"]), 3)

    if not quality["eligible"]:
        item["score_version"] = SCORE_VERSION
        item["total_score"] = None
        item["rank"] = None
        item["condition_gate"] = "DATA_ISSUE"
        item["recommendation_gate"] = "DATA_ISSUE"
        item["veto_reasons"] = []
        item["v3_profile"] = None
        item["evaluation"] = issue_evaluation(quality["issues"])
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
        return item

    result = score_listing(item)
    item["score_version"] = SCORE_VERSION
    item["total_score"] = result["total_score"] if result["recommendation_gate"] == "PASS" else None
    item["condition_gate"] = result["condition_gate"]
    item["recommendation_gate"] = result["recommendation_gate"]
    item["veto_reasons"] = result["veto_reasons"]
    item["v3_profile"] = result["v3_profile"]
    item["evaluation"] = build_evaluation(item, result)
    item["score_reasons"] = result["reasons"]
    item["score_warnings"] = result["warnings"]
    item["confidence"] = result["confidence"]
    item["sort_scores"] = _pack_sort_scores(
        item,
        result,
        WEIGHTS,
        f"V5 节假日家庭出游 score_version={SCORE_VERSION}; weights={WEIGHTS}",
    )

    return item


def main():
    from daily_ingest import apply_catalog_update, now_iso, write_catalog

    catalog = ROOT / "data"
    raw = json.loads((catalog / "listings-filtered.json").read_text())
    kept, excluded = filter_listings(raw)
    verified = load_verified_by_sku(catalog / "vehicle-specs-verified.json")
    reviews = json.loads((catalog / "owner-reviews-by-series.json").read_text())
    rows = [score_one(x, reviews) for x in apply_verified_to_listings(kept, verified)]
    now = now_iso()
    result = apply_catalog_update(rows, [], [], [], now=now)
    write_catalog(catalog, result, now=now, threshold=None)
    print(SCORE_VERSION, "库存", len(rows), "硬筛排除", len(excluded), "配置待补", len(result["issues"]))
    for x in result["ranked"][:10]:
        print(x["rank"], x["total_score"], x["effective_price_wan"], x["title"], x["sku"])


if __name__ == "__main__":
    main()

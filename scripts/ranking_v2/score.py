"""Compose V4 dual-angle total scores for Wuhan local used-car selection.

Supports two professional advisor modes on Wuhan local inventory:
- `mode="holiday"` (Primary / Second-edition logic): 大空间 + 高配置 + 维修省心 + 只在节假日开（长停耐放）
- `mode="value"` (Hard-Currency logic): 日常通勤 + 极致可靠 + 低耗保值硬通货（轿/SUV同权）
"""
from __future__ import annotations

from typing import Any

from .age_score import age_years_from_plate
from .anchors import interpolate
from .condition_gate import condition_gate
from .config import (
    SCORE_VERSION,
    V3_AGE_POINTS_YEARS,
    V3_HEIGHT_POINTS,
    V3_MILEAGE_POINTS,
    V3_WHEELBASE_POINTS,
    V3_WIDTH_POINTS,
    VALUE_DISCOUNT_POINTS,
    VALUE_PRICE_POINTS,
    WEIGHTS_HOLIDAY,
    WEIGHTS_VALUE,
)
from .config_score import config_score
from .live_specs import extract_live_profile, resolve_spec_id
from .operating_cost import operating_cost_score
from .powertrain_score import (
    build_v3_profile,
    evaluate_veto,
    score_powertrain_reliability,
)
from .space_score import space_score

SCORE_VERSION = SCORE_VERSION  # re-export


def _is_suv(item: dict, specs: dict) -> bool:
    bt = str(specs.get("body_type") or "")
    if "SUV" in bt.upper() or "跨界" in bt:
        return True
    if "轿" in bt or "型车" in bt:
        return False
    ss = item.get("sort_scores") or {}
    return bool(ss.get("is_suv"))


def _v4_config_score(specs: dict[str, Any], live: dict[str, Any] | None, mode: str = "holiday") -> dict[str, Any]:
    live = live or {}
    base = config_score(specs)
    feats = specs.get("features") or {}
    if not feats:
        return {
            "config_score": 15.0,
            "raw_points": 0.0,
            "coverage": base.get("coverage", 0.0),
            "sub_buckets": {"safety": 0.0, "adas": 0.0, "comfort": 0.0},
        }

    ab = int(feats.get("airbags") or specs.get("airbags") or 0)
    knee = bool(live.get("knee_airbag") or specs.get("knee_airbag"))
    has_rev_cam = bool(live.get("has_reverse_camera") or specs.get("has_reverse_camera"))
    has_fix_cruise = bool(live.get("has_fixed_cruise") or specs.get("has_fixed_cruise"))
    has_l2 = bool(feats.get("acc")) and bool(feats.get("aeb")) and (
        bool(feats.get("lka")) or bool(feats.get("lane_centering"))
    )
    scr = feats.get("screen_inch") if feats.get("screen_inch") is not None else specs.get("screen_inch")
    try:
        scr_val = float(scr) if scr is not None else 0.0
    except (TypeError, ValueError):
        scr_val = 0.0

    if mode == "holiday":
        # Holiday long-trip & scenic-area practical high-spec scoring
        s_safe = 6.0
        if ab >= 6:
            s_safe += 12.0
        elif ab >= 4:
            s_safe += 5.0
        if knee:
            s_safe += 2.0
        if feats.get("aeb"):
            s_safe += 5.0
        if feats.get("bsd") or feats.get("dow"):
            s_safe += 4.0

        s_adas = 4.0
        if has_l2:
            s_adas += 17.0
        elif feats.get("acc"):
            s_adas += 10.0
        elif has_fix_cruise or feats.get("cruise"):
            s_adas += 4.0
        if feats.get("camera_360"):
            s_adas += 13.0
        elif has_rev_cam or feats.get("rear_radar"):
            s_adas += 5.0
        if feats.get("front_radar") and feats.get("rear_radar"):
            s_adas += 2.5

        s_comf = 2.0
        if feats.get("power_tailgate"):
            s_comf += 9.0
        if feats.get("power_driver_seat"):
            s_comf += 6.0
        if feats.get("power_passenger_seat"):
            s_comf += 5.0
        if feats.get("seat_heating"):
            s_comf += 7.0
        if feats.get("seat_ventilation"):
            s_comf += 4.0
        if feats.get("panoramic_sunroof"):
            s_comf += 5.0
        if scr_val >= 12.0:
            s_comf += 4.5
        elif scr_val >= 10.0:
            s_comf += 2.0
        if feats.get("full_lcd_cluster"):
            s_comf += 3.5
        if feats.get("carplay"):
            s_comf += 5.5
        elif feats.get("phone_link") or feats.get("carlife"):
            s_comf += 3.0
        if feats.get("wireless_charge"):
            s_comf += 3.5
        if feats.get("dual_zone_climate"):
            s_comf += 3.0
        if feats.get("rear_ac_vents"):
            s_comf += 3.5
        if feats.get("keyless_entry"):
            s_comf += 2.5
    else:
        # Daily commuter practical safety & convenience scoring
        s_safe = 10.0
        if ab >= 6:
            s_safe += 14.0
        elif ab >= 4:
            s_safe += 9.0
        if knee:
            s_safe += 2.0
        if feats.get("aeb"):
            s_safe += 9.0

        s_adas = 6.0
        if feats.get("acc"):
            s_adas += 9.0
        elif has_fix_cruise or feats.get("cruise"):
            s_adas += 4.0
        if feats.get("camera_360"):
            s_adas += 8.0
        elif has_rev_cam or feats.get("rear_radar"):
            s_adas += 6.0
        if feats.get("front_radar") and feats.get("rear_radar"):
            s_adas += 4.0

        s_comf = 6.0
        if feats.get("carplay"):
            s_comf += 11.0
        elif feats.get("phone_link") or feats.get("carlife"):
            s_comf += 5.0
        if feats.get("keyless_entry"):
            s_comf += 6.0
        if feats.get("dual_zone_climate") or feats.get("rear_ac_vents"):
            s_comf += 6.0
        if feats.get("seat_heating"):
            s_comf += 5.0
        if feats.get("power_driver_seat"):
            s_comf += 4.0
        if feats.get("leather_seats"):
            s_comf += 4.0

    raw_pts = s_safe + s_adas + s_comf
    final_s = min(100.0, round(raw_pts, 2))
    return {
        "config_score": final_s,
        "raw_points": round(raw_pts, 2),
        "coverage": base.get("coverage", 0.0),
        "sub_buckets": {
            "safety": round(s_safe, 1),
            "adas": round(s_adas, 1),
            "comfort": round(s_comf, 1),
        },
    }


def _v4_value_price_score(
    eff_price: float,
    msrp_wan: float | None,
    op_cost_score: float,
    mode: str = "holiday",
) -> dict[str, Any]:
    abs_s = interpolate(eff_price, VALUE_PRICE_POINTS)
    if msrp_wan and msrp_wan > 0:
        ratio = eff_price / msrp_wan
        disc_s = interpolate(ratio, VALUE_DISCOUNT_POINTS)
    else:
        ratio = None
        disc_s = abs_s

    if mode == "holiday":
        # Holiday low-mileage scenario: fuel economy de-emphasized, focus on cash price & depreciation cushion
        val_s = 0.50 * abs_s + 0.50 * disc_s
    else:
        # Daily commuter scenario: blends cash price, depreciation cushion, and real fuel/energy cost
        capped_op = min(88.0, float(op_cost_score or 58.0))
        val_s = 0.42 * abs_s + 0.30 * disc_s + 0.28 * capped_op

    return {
        "value_price_score": round(val_s, 2),
        "abs_price_score": round(abs_s, 2),
        "discount_score": round(disc_s, 2) if ratio is not None else None,
        "discount_ratio": round(ratio, 4) if ratio is not None else None,
    }


def _v4_condition_score(
    mileage_wan: Any,
    age_years: float | None,
    model_year: Any = None,
) -> dict[str, Any]:
    mile = float(mileage_wan) if mileage_wan is not None else 6.0
    mile_s = interpolate(mile, V3_MILEAGE_POINTS)
    age_s = interpolate(float(age_years), V3_AGE_POINTS_YEARS) if age_years is not None else 50.0
    try:
        if model_year is not None and int(model_year) <= 2018:
            age_s = max(0.0, age_s - 6.0)
    except (TypeError, ValueError):
        pass

    cond_s = 0.60 * mile_s + 0.40 * age_s
    eff_age = max(float(age_years) if age_years is not None else 3.0, 0.8)
    annual_wan = mile / eff_age
    intensity_penalty = 0.0
    if annual_wan > 2.0:
        intensity_penalty = min(15.0, (annual_wan - 2.0) * 22.0)
        cond_s = max(0.0, cond_s - intensity_penalty)

    return {
        "condition_score": round(cond_s, 2),
        "mileage_score": round(mile_s, 2),
        "age_score": round(age_s, 2),
        "annual_mileage_wan": round(annual_wan, 2),
        "intensity_penalty": round(intensity_penalty, 2),
    }


def _v4_space_score(specs: dict[str, Any], sp_fallback: dict[str, Any], is_suv_flag: bool, mode: str = "holiday") -> tuple[float, float]:
    bt = str(specs.get("body_type") or "")
    wb = float(specs.get("wheelbase_mm") or 2650)
    width = float(specs.get("width_mm") or 1800)
    height = float(specs.get("height_mm") or (1650 if is_suv_flag else 1470))
    length = float(specs.get("length_mm") or 4600)

    wb_s = interpolate(wb, V3_WHEELBASE_POINTS) if specs.get("wheelbase_mm") is not None else float(sp_fallback.get("space_score") or 55.0)
    w_s = interpolate(width, V3_WIDTH_POINTS) if specs.get("width_mm") is not None else wb_s
    h_s = interpolate(height, V3_HEIGHT_POINTS)

    if mode == "holiday":
        if "中型SUV" in bt or "中大型SUV" in bt:
            body_s = 100.0
        elif "紧凑型SUV" in bt or is_suv_flag:
            if height < 1580:
                body_s = 78.0
            else:
                body_s = 97.0 if (length >= 4620 or wb >= 2700) else 85.0
        elif "MPV" in bt.upper():
            body_s = 96.0
        elif "中型车" in bt or "中大型车" in bt:
            body_s = 82.0
        else:
            body_s = 58.0 if (length >= 4720 and height >= 1450) else 42.0
        dim_s = 0.45 * wb_s + 0.30 * w_s + 0.25 * h_s
        combined = 0.52 * body_s + 0.48 * dim_s
    else:
        # Balanced body score for Daily Hard-Currency board (sedans & SUVs compete on equal footing)
        if "中型车" in bt or "中型SUV" in bt or "中大型" in bt:
            body_s = 94.0
        elif "紧凑型SUV" in bt or "紧凑型车" in bt or "MPV" in bt.upper():
            body_s = 88.0
        else:
            body_s = 74.0
        dim_s = 0.55 * wb_s + 0.45 * w_s
        combined = 0.60 * body_s + 0.40 * dim_s

    return round(combined, 2), round(body_s, 1)


def score_listing(item: dict[str, Any], today=None, mode: str = "holiday") -> dict[str, Any]:
    """Score one Wuhan listing under `mode='holiday'` or `mode='value'`."""
    weights = WEIGHTS_HOLIDAY if mode == "holiday" else WEIGHTS_VALUE
    specs = item.get("specs") or {}
    spec_id = specs.get("live_spec_id") or resolve_spec_id(
        item, allow_title_match=specs.get("configuration_unverified") is not True
    )
    live = extract_live_profile(str(spec_id)) if spec_id else None

    eff = float(item.get("effective_price_wan") or item.get("price") or 0)
    msrp_wan = (live or {}).get("msrp_wan") or specs.get("msrp_wan")
    age_y, age_conf = age_years_from_plate(
        item.get("plate_year") or item.get("model_year"),
        item.get("plate_date"),
        today=today,
    )
    item["_age_years"] = age_y

    is_suv = _is_suv(item, specs)
    veto = evaluate_veto(item, specs, live, age_years=age_y, mode=mode)
    pt_info = score_powertrain_reliability(item, specs, live, mode=mode)
    cfg = _v4_config_score(specs, live, mode=mode)
    op = operating_cost_score(specs)
    val = _v4_value_price_score(eff, msrp_wan, op.get("operating_cost_score") or 58.0, mode=mode)
    cond = _v4_condition_score(item.get("mileage_wan"), age_y, model_year=item.get("model_year"))
    sp_meta = space_score(specs)
    sp_s, body_s = _v4_space_score(specs, sp_meta, is_suv, mode=mode)

    scores = {
        "powertrain": pt_info["powertrain_score"],
        "config": cfg["config_score"],
        "value_price": val["value_price_score"],
        "condition": cond["condition_score"],
        "space": sp_s,
    }
    raw_total = sum(scores[k] * weights[k] for k in weights)

    # Short-board penalties: prevent worn-out or unreliable/cold-brand cars from gaming high config scores
    if cond["condition_score"] < 58.0:
        raw_total -= (58.0 - cond["condition_score"]) * 0.22
    if pt_info["powertrain_score"] < 78.0:
        raw_total -= (78.0 - pt_info["powertrain_score"]) * 0.30

    total = round(raw_total, 1)
    if veto["vetoed"]:
        total = -1.0

    gate = condition_gate(item)
    v3_profile = build_v3_profile(item, specs, live, pt_info, scores, mode=mode)

    reasons: list[str] = []
    warnings = list(gate.get("warnings") or [])
    if veto["vetoed"]:
        reasons.extend(veto["reasons"])
        warnings.extend(veto["reasons"])
    else:
        if msrp_wan:
            reasons.append(f"武汉店全款现金价 {eff:.2f} 万（原指导价 {msrp_wan:.2f} 万）")
        else:
            reasons.append(f"武汉店全款现金价 {eff:.2f} 万")
        reasons.append(f"三大件：{v3_profile['powertrain_summary']}")
        if v3_profile["feature_highlights"]:
            reasons.append("核心配置：" + " / ".join(v3_profile["feature_highlights"][:5]))
        mile = item.get("mileage_wan")
        if mile is not None and float(mile) <= 3.5:
            reasons.append(f"实表里程仅 {float(mile):.2f} 万公里，车况占优")
        if cond.get("intensity_penalty", 0) > 0:
            warnings.append(
                f"年均里程约{cond['annual_mileage_wan']:.1f}万km偏高，重点排查高频使用磨损与非营运性质"
            )
        for note in pt_info["notes"][:2]:
            if any(w in note for w in ("偏高", "偏弱", "暗电流", "隐藏式", "日产", "95", "过户", "停产", "小众", "退市")):
                warnings.append(note)

    if item.get("needs_cash_quote"):
        warnings.append("needs_cash_quote")
    for issue in (specs.get("verification_issues") or [])[:2]:
        warnings.append(str(issue))

    confidence = {
        "price": item.get("price_confidence", 0.9),
        "config": round(cfg["coverage"], 3),
        "energy": op.get("confidence", 0),
        "core_specs": specs.get("core_confidence") or (0.9 if specs.get("specs_found") else 0.3),
        "age": age_conf,
        "space": sp_meta.get("confidence"),
    }

    return {
        "score_version": SCORE_VERSION,
        "mode": mode,
        "total_score": total,
        "scores": {
            **scores,
            "price": val["abs_price_score"],
            "age": cond["age_score"],
            "mileage": cond["mileage_score"],
            "operating_cost": op["operating_cost_score"],
            "body_preference": body_s,
            "data_quality": 95.0 if specs.get("verified") else 50.0,
        },
        "weights": dict(weights),
        "confidence": confidence,
        "reasons": reasons[:6],
        "warnings": list(dict.fromkeys(warnings)),
        "condition_gate": gate["condition_gate"],
        "recommendation_gate": "VETO" if veto["vetoed"] else "PASS",
        "veto_reasons": veto["reasons"],
        "v3_profile": v3_profile,
        "gate_flags": gate.get("flags") or [],
        "effective_price_wan": eff,
        "energy": {
            "cost_yuan_100km": op.get("energy_cost_yuan_100km"),
            "type": op.get("type"),
            "value": op.get("value"),
            "unit": op.get("unit"),
            "fuel_grade": op.get("fuel_grade"),
            "scenario": op.get("scenario"),
        },
        "config_meta": {
            "raw": cfg["raw_points"],
            "coverage": cfg["coverage"],
            "sub_buckets": cfg["sub_buckets"],
        },
        "space_meta": sp_meta,
        "is_suv": is_suv,
        "age_years": age_y,
    }

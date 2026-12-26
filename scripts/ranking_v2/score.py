"""V5 evidence-first ranking. The five scores are comparable on a 0–100 scale."""

from datetime import datetime

from .age_score import age_score, age_years_from_plate
from .config import SCORE_VERSION, WEIGHTS
from .evidence import CN, assess
from .live_specs import extract_live_profile
from .mileage_score import mileage_score
from .operating_cost import operating_cost_score
from .powertrain_score import build_v3_profile, electrified, score_powertrain_reliability


def scale(value, low, high, missing=40):
    if value is None:
        return missing
    return min(100, max(0, (value - low) * 100 / (high - low)))


def condition_points(e, age, miles):
    """Contributions out of 30. Record count indicates coverage, not quality."""
    s = e.get("scores", {})
    claims = e.get("claims")
    transfers = e.get("transfer_count")
    records = e.get("records")
    mods = sum("改装" in x for x in e.get("defects", []))
    rust = sum("锈蚀" in x for x in e.get("defects", []))
    return {
        "structure": round(0.09 * scale(s.get("skeleton"), 65, 100), 3),
        "mechanical": round(0.035 * sum(scale(s.get(k), 80, 100) for k in ("power", "chassis")), 3),
        "records": min(4, 1 + records * 0.75) if records else 1,
        "history": max(0, (2 if claims is None else 4 - claims) - min(2, rust * 0.5 + mods * 0.25)),
        "age_miles": round(0.015 * (age_score(age) + mileage_score(miles)), 3),
        "wear": round(
            (1 if transfers is None else max(0, 2 - 0.5 * transfers))
            + scale(s.get("interior"), 60, 100) / 100,
            3,
        ),
    }


def space_score(sp):
    # Dimensions proxy for seating. Prefer real cargo and fold data over a body label.
    return round(
        0.32 * scale(sp.get("wheelbase_mm"), 2430, 2820)
        + 0.24 * scale(sp.get("width_mm"), 1640, 1900)
        + 0.10 * scale(sp.get("height_mm"), 1360, 1710)
        + 0.24 * scale(sp.get("cargo_l"), 180, 580, 45)
        + (10 if sp.get("rear_fold") else 0),
        2,
    )


def equipment(sp):
    f = sp.get("features") or {}
    weights = {
        "esp": 10,
        "aeb": 13,
        "tpms": 4,
        "bsd": 4,
        "front_radar": 2,
        "rear_radar": 3,
        "led": 4,
        "rear_ac_vents": 6,
        "auto_ac": 4,
        "power_driver_seat": 3,
        "power_passenger_seat": 1,
        "seat_heating": 2,
        "seat_ventilation": 2,
        "power_tailgate": 2,
        "phone_link": 2,
    }
    pts = sum(w for key, w in weights.items() if f.get(key) is True)
    pts += min(12, 2 * (f.get("airbags") or 0))
    pts += 9 if f.get("acc") else 4 if sp.get("has_fixed_cruise") else 0
    pts += 8 if f.get("camera_360") else 4 if sp.get("has_reverse_camera") else 0
    pts += 5 if f.get("lka") or f.get("lane_centering") else 0
    return min(100, pts)


def score_listing(item, today=None):
    today = today or datetime.now(CN).date()
    weights = WEIGHTS
    sp = item.get("specs") or {}
    live = extract_live_profile(str(sp["live_spec_id"])) if sp.get("live_spec_id") else {}
    e = item.get("evidence") or {}
    reject, review, warnings = assess(item, today)
    if electrified(item, sp):
        soh = item.get("battery_soh")
        if (
            not isinstance(soh, (int, float))
            or not 80 <= soh <= 100
            or not all(
                item.get(k) is True
                for k in ("battery_report_verified", "battery_case_checked", "warranty_checked")
            )
        ):
            review.append("待核动力电池健康报告、底部碰撞及过户质保")
    if "微型" in str(sp.get("body_type")) or (sp.get("seats") or 5) < 5:
        reject.append("不满足家庭出行座位或载物需求")
    if not sp.get("cargo_l"):
        warnings.append("行李厢容积待实测")
    if any("影像异常" in t or "空调功能异常" in t for t in e.get("defects", [])):
        review.append("需复测异常功能，确认整备完成")
    age, age_conf = age_years_from_plate(item.get("plate_year"), item.get("plate_date"), today)
    miles = item.get("mileage_wan")
    if age and miles is not None and miles / max(0.5, age) < 0.3:
        warnings.append("年均里程偏低，核历次里程和停放状态")
    parts = condition_points(e, age, miles)
    cond = round(sum(parts.values()) / 0.30, 2)
    pt = score_powertrain_reliability(item, sp, age)
    op = operating_cost_score(sp)
    eff = (
        e.get("total_yuan") / 10000
        if isinstance(e.get("total_yuan"), int)
        else float(item.get("effective_price_wan") or item.get("price") or 0)
    )
    price = scale(eff, 6.5, 2.5)
    fuel_weight = 0.12
    value = round((1 - fuel_weight) * price + fuel_weight * op["operating_cost_score"], 2)
    scores = dict(
        condition=cond,
        powertrain=pt["powertrain_score"],
        space=space_score(sp),
        config=equipment(sp),
        value_price=value,
        price=price,
        operating_cost=op["operating_cost_score"],
        age=age_score(age),
        mileage=mileage_score(miles),
        body_preference=None,
        data_quality=item.get("config_coverage", 0) * 100,
    )
    points = {key: round(scores[key] * w, 4) for key, w in weights.items()}
    total = round(sum(points.values()), 1)
    gate = "VETO" if reject else "REVIEW" if review else "PASS"
    profile = build_v3_profile(item, sp, live, pt)
    profile["inspection_checklist"] = list(
        dict.fromkeys(review + warnings + profile["inspection_checklist"])
    )
    reasons = [
        f"骨架 {e.get('scores', {}).get('skeleton', '待核')}，车况 {cond:.1f} 分",
        f"轴距 {sp.get('wheelbase_mm', '待核')} mm，含费 {eff:g} 万元",
    ]
    return dict(
        score_version=SCORE_VERSION,
        total_score=total,
        scores=scores,
        weights=weights,
        condition_points=parts,
        contributions=points,
        confidence={"age": age_conf, "config": item.get("config_coverage")},
        reasons=reasons,
        warnings=reject + review + warnings,
        veto_reasons=reject + review,
        condition_gate="REJECT" if reject else "MANUAL_REVIEW" if review else "PASS",
        recommendation_gate=gate,
        v3_profile=profile,
        effective_price_wan=eff,
        energy=op,
        is_suv="SUV" in str(sp.get("body_type")),
    )

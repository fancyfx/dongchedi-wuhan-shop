"""V5 maintenance and serviceability heuristics. No predicted failure rates."""

from __future__ import annotations

import re
from typing import Any

LUXURY_HIGH_COST_BRANDS = (
    "奔驰",
    "宝马",
    "奥迪",
    "林肯",
    "凯迪拉克",
    "沃尔沃",
    "捷豹",
    "路虎",
    "英菲尼迪",
    "讴歌",
    "DS",
    "MINI",
    "Jeep",
    "自由侠",
)
DEFUNCT_OR_RARE_BRANDS = (
    "猎豹",
    "众泰",
    "力帆",
    "汉腾",
    "宝沃",
    "海马",
    "观致",
    "纳智捷",
    "雷诺",
    "卡缤",
    "铃木",
    "东南",
    "瑞风",
    "领界",
)
DISCONTINUED_LINES = (
    "哈弗F7",
    "哈弗F5",
    "魏牌 VV5",
    "魏牌 VV6",
    "魏牌 VV7",
    "VV5",
    "VV6",
    "VV7",
    "长安CS85",
    "蓝鸟",
    "C-TREK蔚领",
    "高尔夫·嘉旅",
    "名图",
    "荣威RX8",
)
NICHE_SECOND_TIER_BRANDS = (
    "风行",
    "东风风神",
    "奕炫",
    "启辰",
    "思皓",
    "奔腾",
    "五菱星辰",
    "长安欧尚",
    "荣威RX",
    "MG",
    "名爵",
    "缤瑞",
    "远景",
)
NATIONWIDE_EASY_REPAIR_MODELS = (
    "探界者",
    "迈锐宝XL",
    "君威",
    "长安CS75 PLUS",
    "哈弗H6",
    "传祺GS4",
    "传祺M6",
    "捷达VS5",
    "伊兰特",
    "卡罗拉",
    "雷凌",
    "马自达3 昂克赛拉",
)


def _is_phev_or_reev(item: dict[str, Any], specs: dict[str, Any], live: dict[str, Any]) -> bool:
    energy = str(live.get("energy_type") or specs.get("energy_type") or "")
    pt = str(specs.get("powertrain") or specs.get("powertrain_type") or "").lower()
    fuel_form = str(item.get("fuel_form") or "").strip().lower()
    title = str(item.get("title") or "")
    return (
        any(k in energy for k in ("插电", "增程"))
        or pt in ("phev", "reev", "插混", "增程")
        or fuel_form in ("6", "phev", "reev")
        or bool(re.search(r"\bDM(?:-i|-p)?\b", title, re.IGNORECASE))
    )


def build_v3_profile(
    item: dict[str, Any],
    specs: dict[str, Any],
    live: dict[str, Any] | None,
    pt_info: dict[str, Any],
) -> dict[str, Any]:
    """Assemble structured advisor metadata for dashboard cards and inspection drawers."""
    live = live or {}
    feats = specs.get("features") or {}
    eff_price = float(item.get("effective_price_wan") or item.get("price") or 0)
    msrp = live.get("msrp_wan") or specs.get("msrp_wan")
    discount_fold = round(eff_price / msrp * 10, 1) if (msrp and msrp > 0) else None
    saved_wan = round(msrp - eff_price, 2) if (msrp and msrp > eff_price) else None

    ab = feats.get("airbags") or specs.get("airbags") or 0
    knee = bool(live.get("knee_airbag") or specs.get("knee_airbag"))
    has_l2 = (
        bool(feats.get("acc"))
        and bool(feats.get("aeb"))
        and (bool(feats.get("lka")) or bool(feats.get("lane_centering")))
    )

    highlights: list[str] = []
    if ab >= 6:
        highlights.append(f"{int(ab) + (1 if knee else 0)}气囊" if knee else f"{int(ab)}气囊")
    if has_l2:
        highlights.append("ACC与车道辅助")
    else:
        if feats.get("acc"):
            highlights.append("自适应巡航")
        if feats.get("aeb"):
            highlights.append("AEB主动刹车")
    if feats.get("camera_360"):
        highlights.append("360全景")
    elif live.get("has_reverse_camera") or specs.get("has_reverse_camera"):
        highlights.append("倒车影像")
    if feats.get("power_tailgate"):
        highlights.append("电动尾门")
    if feats.get("seat_heating"):
        highlights.append("座椅加热")
    if feats.get("seat_ventilation"):
        highlights.append("座椅通风")
    if feats.get("carplay"):
        highlights.append("CarPlay")
    elif feats.get("phone_link"):
        highlights.append("手机互联")
    if feats.get("wireless_charge"):
        highlights.append("无线充电")
    if feats.get("panoramic_sunroof"):
        highlights.append("全景天窗")
    if feats.get("power_driver_seat") and feats.get("power_passenger_seat"):
        highlights.append("双电动座椅")
    elif feats.get("power_driver_seat"):
        highlights.append("主驾电调")

    mile = float(item.get("mileage_wan") or 0)
    bt = str(specs.get("body_type") or "")
    archetype = "家庭出游"
    checklist = list(pt_info["notes"]) + [
        "核原始维保记录，冷启动、热车试驾并上架查底盘",
        "检测12V电瓶启动能力、静态电流和轮胎生产日期",
    ]
    bits: list[str] = []
    if bt:
        bits.append(bt)
    bits.append(f"{pt_info['gearbox_label']}" + (f"+{pt_info['intake']}" if pt_info["intake"] else ""))
    if pt_info["rear_suspension_short"]:
        bits.append(pt_info["rear_suspension_short"])
    if has_l2 and feats.get("camera_360"):
        bits.append("ACC与车道辅助+360全景")
    elif has_l2:
        bits.append("配齐ACC与车道辅助")
    elif highlights:
        bits.append("配" + "/".join(highlights[:3]))
    if mile <= 3.5:
        bits.append(f"表显{mile:.2f}万km")
    recommend_reason = "，".join(bits) + "。"

    pt_summary_parts = [
        pt_info["engine_summary"],
        pt_info["gearbox_label"],
        pt_info["rear_suspension_short"],
        pt_info["drive_short"],
        pt_info["fuel_grade"],
    ]
    powertrain_summary = " · ".join(p for p in pt_summary_parts if p)

    return {
        "archetype_badge": archetype,
        "msrp_wan": msrp,
        "discount_fold": discount_fold,
        "saved_wan": saved_wan,
        "powertrain_summary": powertrain_summary,
        "gearbox_tier": pt_info["gearbox_tier"],
        "gearbox_label": pt_info["gearbox_label"],
        "engine_summary": pt_info["engine_summary"],
        "intake": pt_info["intake"],
        "fuel_injection": pt_info["fuel_injection"],
        "rear_suspension": pt_info["rear_suspension"],
        "rear_suspension_short": pt_info["rear_suspension_short"],
        "drive_type": pt_info["drive_type"],
        "drive_short": pt_info["drive_short"],
        "fuel_grade": pt_info["fuel_grade"],
        "feature_highlights": highlights[:8],
        "recommend_reason": recommend_reason,
        "inspection_checklist": checklist[:5],
        "maintenance_estimate": pt_info["maintenance_estimate"],
        "reliability_notes": pt_info["notes"],
    }


def electrified(item, sp):
    return (
        _is_phev_or_reev(item, sp, {})
        or sp.get("powertrain") == "bev"
        or "纯电" in str(sp.get("energy_type"))
    )


def score_powertrain_reliability(item, sp, age):
    """Service access and mechanical complexity, separate from the inspection."""
    title = item.get("title", "")
    brand = item.get("brand") or title.split()[0]
    label = str(sp.get("transmission_short") or sp.get("transmission") or "")
    tt = label + str(sp.get("transmission_type") or "")
    notes = []
    if electrified(item, sp):
        tier, score = "E_CVT" if _is_phev_or_reev(item, sp, {}) else "EV", 78
        notes.append("核电池健康报告、底护板、过户质保、充电条件与保险报价")
    elif "干式" in tt:
        tier, score = "DRY_DCT", 58
    elif "湿式" in tt:
        tier, score = "WET_DCT", 80
    elif "CVT" in tt.upper():
        tier, score = "CVT", 79
    elif "手自一体" in tt or "AT" in tt.upper():
        tier, score = "AT", 88
    elif "手动" in tt:
        tier, score = "MT", 84
    else:
        tier, score = "OTHER", 68
    if tier in ("WET_DCT", "DRY_DCT", "CVT"):
        notes.append("核对变速箱保养记录，热车低速跟车查抖动与打滑")
    if sp.get("cylinders") == 3:
        score -= 5
        notes.append("冷车及挂挡检查抖动与机脚状态")
    if sp.get("intake") == "自然吸气":
        score += 4
    # Ageing seals, suspension and accessories can need service even on low mileage cars.
    score -= min(18, max(0, (age or 0) - 3) * 3)
    if "四驱" in str(sp.get("drive_type")):
        score -= 5
        notes.append("检查四驱传动、分动机构及油液记录")
    if "95" in str(sp.get("fuel_grade")):
        notes.append("按手册确认燃油标号及出游补给")
    if brand in LUXURY_HIGH_COST_BRANDS or brand in DEFUNCT_OR_RARE_BRANDS:
        score -= 20
        notes.append("先询本地常用配件价格及供货周期")
    elif title.startswith(DISCONTINUED_LINES + NICHE_SECOND_TIER_BRANDS):
        score -= 9
        notes.append("核实本地维修渠道与车型专用件库存")
    elif title.startswith(NATIONWIDE_EASY_REPAIR_MODELS):
        score += 4
    rear = sp.get("rear_suspension") or ""
    return dict(
        powertrain_score=round(max(0, min(100, score)), 2),
        gearbox_tier=tier,
        gearbox_label=label,
        engine_summary=sp.get("engine"),
        intake=sp.get("intake"),
        fuel_injection=sp.get("fuel_injection"),
        fuel_grade=sp.get("fuel_grade"),
        drive_type=sp.get("drive_type"),
        drive_short=sp.get("drive_type"),
        rear_suspension=rear,
        rear_suspension_short=rear,
        maintenance_estimate="按车龄、保养手册与本地报价核算",
        notes=notes,
    )

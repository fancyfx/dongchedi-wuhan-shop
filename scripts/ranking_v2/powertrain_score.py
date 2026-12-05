"""V4 powertrain reliability, dual-angle iron-law vetoes, and advisor profile builder."""
from __future__ import annotations

import re
from typing import Any

LUXURY_HIGH_COST_BRANDS = (
    "奔驰", "宝马", "奥迪", "林肯", "凯迪拉克", "沃尔沃",
    "捷豹", "路虎", "英菲尼迪", "讴歌", "DS", "MINI", "Jeep", "自由侠",
)
DEFUNCT_OR_RARE_BRANDS = (
    "猎豹", "众泰", "力帆", "汉腾", "宝沃", "海马", "观致", "纳智捷",
    "雷诺", "卡缤", "铃木", "东南", "瑞风", "领界",
)
DISCONTINUED_LINES = (
    "哈弗F7", "哈弗F5", "魏牌 VV5", "魏牌 VV6", "魏牌 VV7", "VV5", "VV6", "VV7",
    "长安CS85", "蓝鸟", "C-TREK蔚领", "高尔夫·嘉旅", "名图", "荣威RX8",
)
NICHE_SECOND_TIER_BRANDS = (
    "风行", "东风风神", "奕炫", "启辰", "思皓", "奔腾",
    "五菱星辰", "长安欧尚", "荣威RX", "MG", "名爵", "缤瑞", "远景",
)
HIGH_DARK_CURRENT_MODELS = ("星瑞", "领克03", "领克02", "领克06")
HIDDEN_HANDLE_MODELS = ("逸达", "UNI-T", "UNI-V")
GM_ENTRY_GF6_MODELS = ("英朗", "科鲁泽")
NISSAN_CVT_MODELS = ("轩逸", "逍客", "奇骏", "蓝鸟", "天籁", "骐达")
TOYOTA_CVT_MODELS = ("丰田", "奕泽", "C-HR", "卡罗拉", "雷凌", "致炫", "威驰", "凌尚")
HONDA_CVT_MODELS = ("本田", "思域", "飞度", "XR-V", "缤智", "雅阁", "凌派", "型格")
MAINSTREAM_WET_DCT_MODELS = (
    "哈弗H6", "哈弗初恋", "哈弗赤兔", "哈弗大狗", "锐程", "长安CS75",
    "星瑞", "领克", "博越", "瑞虎", "逸达", "逸动", "UNI-", "迈腾", "帕萨特", "途岳", "探岳", "柯迪亚克",
)

NATIONWIDE_EASY_REPAIR_MODELS = (
    "探界者", "迈锐宝XL", "君威", "长安CS75 PLUS", "哈弗H6",
    "传祺GS4", "传祺M6", "捷达VS5", "伊兰特", "卡罗拉", "雷凌", "马自达3 昂克赛拉",
)

HARD_CURRENCY_TIER1 = (
    "马自达3 昂克赛拉", "卡罗拉", "雷凌", "奕泽", "丰田C-HR",
    "思域", "飞度", "雅阁", "捷达VS5",
)
HARD_CURRENCY_TIER2 = (
    "迈锐宝XL", "君威", "探界者", "长安CS75 PLUS", "哈弗H6",
    "传祺GS4", "伊兰特", "宝来", "速腾", "途铠", "Polo", "标致408", "马自达CX-",
)


def _infer_model_year(item: dict[str, Any], specs: dict[str, Any]) -> int | None:
    for raw in (item.get("model_year"), specs.get("model_year")):
        if isinstance(raw, (int, float)) and 2005 <= int(raw) <= 2030:
            return int(raw)
    m = re.search(r"(20\d{2})款", str(item.get("title") or specs.get("canonical_title") or ""))
    return int(m.group(1)) if m else None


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


def evaluate_veto(
    item: dict[str, Any],
    specs: dict[str, Any],
    live: dict[str, Any] | None = None,
    age_years: float | None = None,
    mode: str = "holiday",
) -> dict[str, Any]:
    """Apply hard elimination rules tailored to `holiday` (节假日长停大空间) vs `value` (日常保值硬通货)."""
    live = live or {}
    reasons: list[str] = []
    title = str(item.get("title") or "")
    bt = str(specs.get("body_type") or live.get("body_type") or "")
    energy = str(live.get("energy_type") or specs.get("energy_type") or "")
    pt = str(specs.get("powertrain") or specs.get("powertrain_type") or "").lower()
    fuel_form = str(item.get("fuel_form") or "").strip().lower()
    tt = str(live.get("transmission_type") or specs.get("transmission") or "")
    ts = str(live.get("transmission_short") or "")

    is_bev = (
        "纯电动" in energy
        or pt in ("bev", "纯电")
        or fuel_form in ("4", "bev")
    )
    if is_bev:
        reasons.append("纯电车型（长期静置存在亏电伤电芯风险，无固定家充补能不便）")
    elif _is_phev_or_reev(item, specs, live):
        if mode == "holiday":
            reasons.append("插混/增程车型（节假日低频长停易发小电瓶与动力电池亏电，且低里程省不出绿牌商险差价）")
        else:
            my = _infer_model_year(item, specs)
            mile = float(item.get("mileage_wan") if item.get("mileage_wan") is not None else 0.0)
            eff_age = float(age_years) if age_years is not None else (
                max(0.8, 2026.9 - float(item.get("plate_year") or my or 2021))
            )
            annual_wan = mile / max(eff_age, 0.8)
            if "双离合" in tt or "DCT" in tt.upper() or "双离合" in ts or (my is not None and my < 2021):
                reasons.append("早期老架构/双离合插混（亏电油耗高且老三元锂过保维修风险大）")
            elif eff_age > 5.5 or mile > 7.5:
                reasons.append("高龄或高里程插混（二手过户无终身质保，临近8年/15万km法定三电质保边界）")
            elif annual_wan > 2.5:
                reasons.append(f"高频里程插混（年均{annual_wan:.1f}万km，疑似营运或高强度损耗）")

    cylinders = live.get("cylinders")
    if cylinders is None:
        cylinders = specs.get("cylinders")
    engine_text = str(live.get("engine_text") or specs.get("engine") or "")
    if cylinders == 3 or "L3" in engine_text:
        reasons.append("三缸发动机（抖动与长期维保残值顾虑）")

    if "干式" in tt or "干式" in ts or "DQ200" in title.upper():
        reasons.append("干式双离合（地库潮湿久停粘连与拥堵过热风险）")

    if "手动" in tt or tt.strip().upper() == "MT" or "手动" in ts:
        reasons.append("手动挡车型（不适配自动挡省心家用及高速跟车需求）")

    if any(b in title for b in LUXURY_HIGH_COST_BRANDS):
        reasons.append("高零整比老款豪华/个性品牌（过保后配件与单次维修昂贵，违背维修省心原则）")

    if any(b in title for b in DEFUNCT_OR_RARE_BRANDS):
        reasons.append("退市或极冷门车系（售后网点萎缩，外地维修配件难寻）")

    my_check = _infer_model_year(item, specs)
    if "锐界" in title and (my_check is None or my_check <= 2019):
        reasons.append("早期双涡流2.0T批次（存在缸体防冻液渗漏进缸通病隐患）")

    if mode == "holiday" and any(k in bt for k in ("微型", "小型车", "小型SUV")):
        reasons.append("小型/微型局促车身（不满足节假日全家满载与大件行李空间刚需）")

    return {"vetoed": bool(reasons), "reasons": reasons}


def score_powertrain_reliability(
    item: dict[str, Any],
    specs: dict[str, Any],
    live: dict[str, Any] | None = None,
    mode: str = "holiday",
) -> dict[str, Any]:
    """Score mechanical durability, low-frequency parking resilience, and resale liquidity."""
    live = live or {}
    title = str(item.get("title") or "")
    tt = str(live.get("transmission_type") or specs.get("transmission") or "")
    ts = str(live.get("transmission_short") or tt or "")
    intake = str(live.get("intake") or specs.get("intake") or "")
    fuel_inj = str(live.get("fuel_injection") or specs.get("fuel_injection") or "")
    fuel_grade = str(live.get("fuel_grade") or specs.get("fuel_grade") or "92")
    rear_susp = str(live.get("rear_suspension") or specs.get("rear_suspension") or "")
    drive = str(live.get("drive_type") or specs.get("drive_type") or "")
    engine_text = str(live.get("engine_text") or specs.get("engine") or "")
    is_phev = _is_phev_or_reev(item, specs, live)
    notes: list[str] = []

    if "E-CVT" in tt.upper() or "E-CVT" in ts.upper() or "DHT" in tt.upper() or "DHT" in ts.upper() or is_phev:
        gearbox_tier = "E_CVT"
        score = 86.0
        gearbox_label = "E-CVT电混" if ("E-CVT" in tt.upper() or "E-CVT" in ts.upper() or "DM" in title.upper()) else (ts or "DHT混动")
        if is_phev:
            notes.append("E-CVT市区平顺省油，但二手过户仅享8年/15万km法定三电质保且绿牌商险偏高")
    elif "手自一体" in tt or "自动变速箱(AT)" in tt or re.search(r"\bAT\b", tt):
        gearbox_tier = "AT"
        if "4挡" in ts:
            score = 66.0
        elif any(m in title for m in GM_ENTRY_GF6_MODELS):
            score = 84.0
        elif any(g in ts for g in ("8挡", "9挡", "10挡")):
            score = 93.0
        else:
            score = 92.0
        gearbox_label = ts or "AT手自一体"
    elif "CVT" in tt or "无级" in tt:
        gearbox_tier = "CVT"
        if any(b in title for b in TOYOTA_CVT_MODELS):
            score = 91.0
            gearbox_label = "丰田CVT"
            notes.append("丰田系成熟CVT，带机械齿轮起步/高可靠性")
        elif any(b in title for b in HONDA_CVT_MODELS):
            score = 88.0
            gearbox_label = "本田CVT"
        elif any(b in title for b in NISSAN_CVT_MODELS):
            score = 66.0
            gearbox_label = "日产CVT"
            notes.append("日产系CVT需重点排查阀体故障码与急加速钢带打滑")
        elif "欧蓝德" in title:
            score = 74.0
            gearbox_label = "成熟CVT"
            notes.append("合资主体已退市，机械件成熟但外观覆盖件等件周期偏长")
        else:
            score = 84.0
            gearbox_label = "成熟CVT"
    elif "湿式" in tt or "湿式" in ts or "双离合" in tt or "DCT" in tt:
        gearbox_tier = "WET_DCT"
        if mode == "holiday":
            score = 81.0 if any(b in title for b in MAINSTREAM_WET_DCT_MODELS) else 72.0
        else:
            score = 73.0 if any(b in title for b in MAINSTREAM_WET_DCT_MODELS) else 66.0
        gearbox_label = ts or "湿式双离合"
    elif "手动" in tt or "MT" in tt:
        gearbox_tier = "MT"
        score = 45.0
        gearbox_label = ts or "手动挡"
    else:
        gearbox_tier = "OTHER"
        score = 65.0
        gearbox_label = ts or "自动"

    if not is_phev:
        if "多点电喷" in fuel_inj or "混合喷射" in fuel_inj:
            score += 4.5
            notes.append(f"{fuel_inj}抗积碳，耐长期低频停放")
        elif "自然吸气" in intake:
            score += 4.0
            notes.append("自然吸气四缸结构简单，维保极低")
        elif "涡轮" in intake:
            score += 1.5

    if "独立悬架" in rear_susp and "非独立" not in rear_susp:
        score += 2.5

    if mode == "holiday":
        if any(m in title for m in NATIONWIDE_EASY_REPAIR_MODELS):
            score += 5.0
        if any(m in title for m in DISCONTINUED_LINES):
            score -= 18.0
            notes.append("已停产车系，外地突发维修调件与二手残值弱于现售主力车系")
        if any(b in title for b in NICHE_SECOND_TIER_BRANDS):
            score -= 18.0
            notes.append("二三线低保有量车系，专修网点密度与再出手保值率偏弱")
        if any(m in title for m in HIGH_DARK_CURRENT_MODELS):
            score -= 12.0
            notes.append("CMA架构静置暗电流偏大，长停超两周需防12V电瓶亏电")
        if any(m in title for m in HIDDEN_HANDLE_MODELS):
            score -= 8.0
            notes.append("隐藏式门把手在长期停放亏电时存在开启不便隐患")
        if "95" in fuel_grade:
            score -= 5.0
            notes.append("需加注95号汽油")
        if "国V" in title:
            score -= 6.0
    else:
        if any(m in title for m in HARD_CURRENCY_TIER1):
            score += 7.5
            notes.append("二手车市场一线流通硬通货，三年残值保护极佳")
        elif any(m in title for m in HARD_CURRENCY_TIER2):
            score += 3.5
        if any(m in title for m in DISCONTINUED_LINES):
            score -= 15.0
            notes.append("停产车系，后期折旧斜率偏陡")
        if any(b in title for b in NICHE_SECOND_TIER_BRANDS):
            score -= 15.0
            notes.append("小众车系二手车商收车压价明显，流通周期较长")
        if any(m in title for m in HIGH_DARK_CURRENT_MODELS):
            score -= 4.0
            notes.append("CMA架构静置暗电流偏大，建议常备搭电宝")
        if "95" in fuel_grade:
            score -= 2.0
            notes.append("需加注95号汽油")
        if "国V" in title:
            score -= 6.0

    score = round(max(0.0, min(100.0, score)), 2)

    if is_phev:
        maint = "保养约 400-550 元/年（绿牌商险略高）"
    elif "95" in fuel_grade:
        maint = "约 550-750 元/年"
    elif "自然吸气" in intake:
        maint = "约 300-450 元/年"
    else:
        maint = "约 400-550 元/年"

    susp_short = "独立后悬" if ("独立悬架" in rear_susp and "非独立" not in rear_susp) else ("扭力梁后悬" if rear_susp else "")
    drive_short = "四驱" if "四驱" in drive else ("两驱" if drive else "")

    return {
        "powertrain_score": score,
        "gearbox_tier": gearbox_tier,
        "gearbox_label": gearbox_label,
        "engine_summary": engine_text or str(specs.get("engine") or ""),
        "intake": intake,
        "fuel_injection": fuel_inj,
        "fuel_grade": "95#" if "95" in fuel_grade else "92#",
        "rear_suspension": rear_susp,
        "rear_suspension_short": susp_short,
        "drive_type": drive,
        "drive_short": drive_short,
        "maintenance_estimate": maint,
        "notes": notes,
    }


def build_v3_profile(
    item: dict[str, Any],
    specs: dict[str, Any],
    live: dict[str, Any] | None,
    pt_info: dict[str, Any],
    scores: dict[str, float],
    mode: str = "holiday",
) -> dict[str, Any]:
    """Assemble structured advisor metadata for dashboard cards and inspection drawers."""
    live = live or {}
    feats = specs.get("features") or {}
    title = str(item.get("title") or "")
    eff_price = float(item.get("effective_price_wan") or item.get("price") or 0)
    msrp = live.get("msrp_wan") or specs.get("msrp_wan")
    discount_fold = round(eff_price / msrp * 10, 1) if (msrp and msrp > 0) else None
    saved_wan = round(msrp - eff_price, 2) if (msrp and msrp > eff_price) else None

    ab = feats.get("airbags") or specs.get("airbags") or 0
    knee = bool(live.get("knee_airbag") or specs.get("knee_airbag"))
    has_l2 = bool(feats.get("acc")) and bool(feats.get("aeb")) and (
        bool(feats.get("lka")) or bool(feats.get("lane_centering"))
    )

    highlights: list[str] = []
    if ab >= 6:
        highlights.append(f"{int(ab) + (1 if knee else 0)}气囊" if knee else f"{int(ab)}气囊")
    if has_l2:
        highlights.append("L2辅助驾驶")
    else:
        if feats.get("acc"):
            highlights.append("全速ACC")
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

    mile = float(item.get("mileage_wan") if item.get("mileage_wan") is not None else 99)
    bt = str(specs.get("body_type") or live.get("body_type") or "")
    is_suv_bt = "SUV" in bt.upper()
    is_phev = _is_phev_or_reev(item, specs, live)
    cfg_s = scores.get("config", 0)

    if mode == "value":
        if any(m in title for m in HARD_CURRENCY_TIER1):
            archetype = "保值硬通货"
        elif "中型车" in bt and pt_info["gearbox_tier"] == "AT":
            archetype = "越级B级车"
        elif pt_info["gearbox_tier"] == "E_CVT":
            archetype = "通勤省油电混"
        elif is_suv_bt and pt_info["gearbox_tier"] == "AT":
            archetype = "省心AT家用SUV"
        else:
            archetype = "高性价严选"
    else:
        if "中型SUV" in bt and pt_info["gearbox_tier"] == "AT":
            archetype = "合资大五座AT"
        elif is_suv_bt and pt_info["gearbox_tier"] == "AT" and cfg_s >= 72:
            archetype = "AT高配大SUV"
        elif is_suv_bt and has_l2:
            archetype = "L2智驾大SUV"
        elif "MPV" in bt.upper():
            archetype = "多座自驾MPV"
        elif "中型车" in bt and pt_info["gearbox_tier"] == "AT":
            archetype = "高速巡航B级"
        elif is_suv_bt:
            archetype = "大空间严选SUV"
        else:
            archetype = "长途舒适备选"

    checklist: list[str] = []
    if is_phev:
        checklist.extend([
            "插混过户必核：确认行驶证非营运性质，核实8年/15万km法定三电质保剩余额度及底盘电池护板无托底",
            "停放提醒：超一周不开前用强制保电将动力电池维持在50%–60% SOC，防馈电损伤",
        ])
    elif any(k in title for k in ("迈锐宝", "君威")):
        checklist.extend([
            "冷车测试一枪着火（排查高压油泵延迟）",
            "挂P挡熄火确认仪表秒断电无提示（排查换挡微动开关老化）",
            "检查高位刹车灯灯罩有无老化开裂渗水",
        ])
    elif "探界者" in title:
        checklist.append("反复开关全景天窗及遮阳帘确认卷帘轴卡扣完好，测试电动尾门升降顺畅度")
    elif "捷达VS5" in title:
        checklist.append("近6万km节点核查爱信6AT变速箱油与火花塞更换记录，举升检查水泵周边有无防冻液水渍")
    elif "伊兰特" in title:
        checklist.append("直线微调方向盘测试转向柱阻尼与回正顺滑度")
    elif "传祺GS4" in title:
        checklist.append("举升检查底盘边角防锈，现场测试360全景影像拼接清晰度")
    elif any(k in title for k in ("领克03", "星瑞")) and "2.0T" in title:
        checklist.append("CMA平台静置暗电流偏大，提车建议配150元锂电应急搭电宝")
    elif pt_info["gearbox_tier"] == "WET_DCT":
        checklist.append("低速1-2挡跟车测试换挡平顺度，近6万km核查变速箱油更换记录及油底壳有无渗油")
    elif pt_info["gearbox_tier"] == "AT":
        checklist.append("热车切换R/D挡感受结合平顺度，急加速测试降挡响应")

    if feats.get("panoramic_sunroof") and not any("天窗" in x for x in checklist):
        checklist.append("泼水测试全景天窗排水孔，确认遮阳帘开合无异响")

    if not is_phev:
        checklist.append("武汉店现场必测：用蓄电池仪测12V电瓶健康度SOH（低于65%谈免费换新），排查有无私接24h常电记录仪")

    bits: list[str] = []
    if bt:
        bits.append(bt)
    bits.append(f"{pt_info['gearbox_label']}" + (f"+{pt_info['intake']}" if pt_info["intake"] else ""))
    if pt_info["rear_suspension_short"]:
        bits.append(pt_info["rear_suspension_short"])
    if has_l2 and feats.get("camera_360"):
        bits.append("配齐L2智驾+360全景")
    elif has_l2:
        bits.append("配齐L2辅助驾驶")
    elif highlights:
        bits.append("配" + "/".join(highlights[:3]))
    if mile <= 3.5:
        bits.append(f"实表仅{mile:.2f}万km")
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

"""Small, auditable subset of a Wuhan listing. Never parse marketing summaries."""

from datetime import datetime, timedelta, timezone
import re

CN = timezone(timedelta(hours=8))
REPORT_FLAGS = ("is_accident", "is_burned", "is_changed_mileage", "is_soaked")


def attach_detail(item, detail, *, listed=True):
    from dcd_fetch import parse_cash_price, parse_sale_status

    data = detail.get("data") or {}
    components = data.get("component_list") or {}
    doc = components.get("document") or {}
    source = doc.get("car_source_attr") or {}
    base = doc.get("car_base_attr") or {}
    maintenance = components.get("maintenance") or {}
    report = maintenance.get("report_info") or {}
    repair = maintenance.get("repair_info") or {}
    plans = (components.get("purchase_plan") or {}).get("paytype_detail_list") or []
    cash_plan = next((p for p in plans if p.get("paytype") == 1), {})
    costs = {p.get("price_desc"): p.get("price") for p in cash_plan.get("price_item_list") or []}
    cash = parse_cash_price(detail)
    sale = parse_sale_status(detail)
    reg = source.get("first_register_time")
    if isinstance(reg, int) and 0 < reg < 4102444800:
        item["plate_date"] = datetime.fromtimestamp(reg, CN).date().isoformat()
        item["plate_year"] = int(item["plate_date"][:4])
    if source.get("mileage") is not None:
        item["mileage_wan"] = source["mileage"]
    item.update(
        detail_shop_id=cash["shop_id"],
        sale_status=sale["sale_status"],
        product_status=sale["product_status"],
        listed=listed,
        is_pre_sale=source.get("is_pre_sale"),
    )
    if cash["cash_price_wan"] is not None:
        item.update(
            price=cash["cash_price_wan"],
            cash_price_wan=cash["cash_price_wan"],
            cash_price_fen=cash["cash_price_fen"],
            cash_price_str=cash["cash_price_str"],
        )
    total = costs.get("落地价")
    if isinstance(total, int) and cash["cash_price_wan"]:
        extra = total - round(cash["cash_price_wan"] * 10000)
        item.update(
            landed_extra_yuan=extra,
            landed_extra_wan=extra / 10000,
            landed_price_wan=total / 10000,
            effective_price_wan=total / 10000,
        )
    positions = [im.get("image_position") or {} for im in report.get("image_list") or []]
    item["evidence"] = {
        "sku": str(cash["sku_id"] or ""),
        "shop_id": cash["shop_id"],
        "brand": base.get("brand_name"),
        "source_type": source.get("source_type"),
        "direct": source.get("is_dcd_shop"),
        "can_order": "立即订购" in sale["bottom_bar_texts"],
        "total_yuan": total,
        "cash_yuan": costs.get("车辆优惠后价格"),
        "wheelbase": base.get("wheelbase"),
        "registered": reg,
        "mileage": source.get("mileage"),
        "overall": source.get("car_condition_score"),
        "transfer_count": source.get("transfer_cnt"),
        "claims": (maintenance.get("claim_info") or {}).get("accident_count"),
        "records": repair.get("repair_count"),
        "record_years": repair.get("recent_years"),
        "report_id": report.get("inspection_report_id"),
        "inspection_time": report.get("inspection_time"),
        "scores": report.get("score_map") or {},
        "conclusion": report.get("conclusion") or {},
        "defects": [f"{p.get('name', '')}{p.get('desc', '')}" for p in positions if p.get("name")],
    }
    return item


def assess(item, today):
    e = item.get("evidence") or {}
    reject, review, warnings = [], [], []
    if item.get("sale_status") in ("sold", "reserved") or item.get("is_pre_sale"):
        reject.append("已售、锁单或预售")
    if str(item.get("shop_id")) != "118608" or str(e.get("shop_id")) != "118608":
        reject.append("未确认武汉店")
    if (
        "寄售" in str(item.get("source_type_name"))
        or str(item.get("source_type")) == "4"
        or e.get("source_type") not in (2, 8)
        or not e.get("direct")
        or item.get("is_self_trade_car") is not True
    ):
        reject.append("非自营或自营来源冲突")
    if (
        item.get("listed") is not True
        or item.get("sale_status") != "on_sale"
        or item.get("product_status") != 1
        or not e.get("can_order")
        or item.get("is_pre_sale") is not False
    ):
        review.append("需重查列表与可订状态")
    if not e.get("sku") or e["sku"] != str(item.get("sku")):
        review.append("详情与车源编号不一致")
    total, cash = e.get("total_yuan"), e.get("cash_yuan")
    if (
        not isinstance(total, int)
        or not isinstance(cash, int)
        or cash <= 0
        or total < cash
        or cash != round((item.get("cash_price_wan") or 0) * 10000)
    ):
        review.append("全款方案缺失或报价不一致")
    elif total > 60000:
        reject.append("含服务费超过6万元")
    if not e.get("registered") or not item.get("plate_date") or e.get("mileage") is None:
        review.append("首登日期或表显里程缺失")
    elif (
        item["plate_date"] < f"{today.year - 10}{today.isoformat()[4:10]}"
        or item["plate_date"] > today.isoformat()[:10]
    ):
        reject.append("首登日期超出十年范围")
    if e.get("mileage") is not None and not 0 <= e["mileage"] <= 10:
        reject.append("里程超出范围")
    sp = item.get("specs") or {}
    if e.get("wheelbase") and sp.get("wheelbase_mm") and e["wheelbase"] != sp["wheelbase_mm"]:
        review.append("详情与参数表轴距冲突")
    if "第二代" in item.get("title", "") and "国潮版" in str(sp.get("catalog_title")):
        review.append("第二代与国潮版配置冲突")
    result = e.get("conclusion", {})
    if any(result.get(k) in (1, "1") for k in REPORT_FLAGS):
        reject.append("平台重大事故、火烧、调表或泡水标志异常")
    if any(result.get(k) not in (0, "0", 1, "1") for k in REPORT_FLAGS):
        review.append("检测结论缺失")
    scores = e.get("scores", {})
    for k, name, floor in (("skeleton", "骨架", 75), ("power", "动力", 85), ("chassis", "底盘", 85)):
        val = scores.get(k)
        if not isinstance(val, (int, float)) or not floor <= val <= 100:
            review.append(name + "分缺失或偏低")
    for label in e.get("defects", []):
        if (
            re.search(r"(纵梁|边梁|[ABCD]柱外板|轮旋|后围板|减震器座).*(切割|焊接|变形|更换|撕裂)", label)
            or re.search(r"制动盘.*(拉伤|开裂)|漏水|油底壳变形|行李舱底板变形|制动液泄漏", label)
            or re.search(r"(线束|门槛|底板|地毯).*(水渍|积水|泥沙)|安全带改装|制动踏板改装", label)
        ):
            review.append(label)
        elif re.search(r"锈蚀|渗油|漏油|开裂|底板|梁|柱外板|改装|水雾|击伤|异常|破损|拉伤|变形", label):
            warnings.append(label)
    if not e.get("report_id"):
        review.append("缺检测报告编号")
    if e.get("claims") is None:
        warnings.append("出险次数未知，索取理赔清单")
    if e.get("records") is None:
        warnings.append("维保记录缺失")
    if e.get("claims", 0) and e["claims"] >= 4:
        review.append("多次出险，核实损伤及维修金额")
    return reject, review, warnings

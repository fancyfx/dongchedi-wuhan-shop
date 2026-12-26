#!/usr/bin/env python3
"""Hard filters for Dongchedi Wuhan shop (shop_id=118608) local listings only.

硬筛规则：仅限懂车帝汽车商城·武汉店（shop_id=118608，剔除一切异地仓/外地门店）、
全款现金价≤6万、里程≤10万公里、车龄≤10年（上牌年≥当年-10）、直营或自营信号，以及排除短续航纯电。
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable

from shops import (
    ALLOWED_SHOP_IDS,
    BUYER_CITY,
    WUHAN_ONLY_SHOP_IDS,
    WUHAN_SHOP_ID,
    compute_landed_costs,
    compute_landed_price_wan,
)

MAX_BEV_RANGE_KM = 300
MAX_PRICE_WAN = 6.0
MAX_MILEAGE_WAN = 10.0
MAX_AGE_YEARS = 10
SHANGHAI = timezone(timedelta(hours=8))

BEV_FUEL_FORMS = {"4", "bev", "ev", "纯电", "电动"}
HYBRID_FUEL_FORMS = {"6", "phev", "reev", "hev", "插混", "增程", "混动"}

HYBRID_MARKERS = (
    "DM-i",
    "DM‑i",
    "DM-I",
    "DMi",
    "dmi",
    "插混",
    "混动",
    "增程",
    "PHEV",
    "HEV",
    "iDD",
)

MICRO_BEV_SERIES = (
    "宏光MINIEV",
    "宏光 MINIEV",
    "MINIEV",
    "MINI EV",
    "奔奔E-Star",
    "奔奔E星",
    "奔奔 E-Star",
    "奔奔E",
    "奇瑞eQ",
    "eQ1",
    "长安Lumin",
    "Lumin",
    "熊猫",
    "五菱之光EV",
    "之光EV",
    "Air ev",
    "Air EV",
    "Air ev晴空",
    "KiWi",
    "宝骏E",
    "Baojun E",
    "BaojunE",
)

PURE_BEV_MARKERS = (
    "纯电",
    "磷酸铁锂",
    "磷酸铁锂电池",
)

RANGE_PATTERNS = (
    re.compile(r"(\d{2,4})\s*(?:km|KM|Km|公里)", re.I),
    re.compile(r"续航\s*(\d{2,4})", re.I),
)

DM_POWERTRAIN_RE = re.compile(r"(?<![A-Za-z])DM(?![A-Za-z])", re.I)
EV_TOKEN_RE = re.compile(r"(?<![A-Za-z])EV(?![A-Za-z])", re.I)


def _blob(item: dict[str, Any] | str) -> str:
    if isinstance(item, str):
        return item
    parts = [
        str(item.get("title") or ""),
        str(item.get("series") or ""),
        " ".join(str(t) for t in (item.get("tags") or [])),
        str(item.get("year") or ""),
        str(item.get("extra") or ""),
        " ".join(str(t) for t in (item.get("extras") or [])),
        str(item.get("banner") or ""),
    ]
    return " ".join(parts)


def is_hybrid_powertrain(text: str) -> bool:
    if any(m in text for m in HYBRID_MARKERS):
        return True
    if DM_POWERTRAIN_RE.search(text):
        return True
    return False


def is_micro_bev_series(text: str) -> bool:
    return any(k in text for k in MICRO_BEV_SERIES)


def _fuel_form(item: dict[str, Any] | str) -> str:
    if not isinstance(item, dict):
        return ""
    return str(item.get("fuel_form") or "").strip().lower()


def is_pure_bev(item: dict[str, Any] | str) -> bool:
    text = _blob(item)
    fuel = _fuel_form(item)
    if fuel in HYBRID_FUEL_FORMS or is_hybrid_powertrain(text):
        return False
    if fuel in BEV_FUEL_FORMS:
        return True
    if is_micro_bev_series(text):
        return True
    if any(m in text for m in PURE_BEV_MARKERS):
        return True
    if EV_TOKEN_RE.search(text):
        return True
    if re.search(r"(?<![A-Za-z0-9])(\d{2,4})\s*km\b", text, re.I):
        return True
    return False


def parse_bev_range_km(item: dict[str, Any] | str) -> int | None:
    text = _blob(item)
    found: list[int] = []
    for pat in RANGE_PATTERNS:
        for m in pat.finditer(text):
            for g in m.groups():
                if g:
                    found.append(int(g))
    if not found:
        return None
    return max(found)


def short_range_bev_reason(item: dict[str, Any] | str) -> str | None:
    if not is_pure_bev(item):
        return None
    text = _blob(item)
    rng = parse_bev_range_km(item)
    if rng is not None and rng <= MAX_BEV_RANGE_KM:
        return f"pure_bev_range_{rng}km_le_{MAX_BEV_RANGE_KM}"
    if rng is None and is_micro_bev_series(text):
        return "micro_city_bev_series_no_parsed_range"
    return None


def is_short_range_bev(item: dict[str, Any] | str) -> bool:
    return short_range_bev_reason(item) is not None


def badge_blob(item: dict[str, Any] | str) -> str:
    if isinstance(item, str):
        return item
    return " ".join(str(b) for b in (item.get("badges") or []))


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value or "").strip().lower() in {"1", "true", "yes", "y"}


def _badge_is_zhiying(badge: Any) -> bool:
    text = str(badge or "").strip()
    if not text or "非直营" in text:
        return False
    return "直营" in text


def is_self_trade(item: dict[str, Any] | str) -> bool:
    if not isinstance(item, dict):
        return str(item or "").strip().startswith("自营")
    if _truthy(item.get("is_self_trade_car")):
        return True
    return str(item.get("source_type_name") or "").strip().startswith("自营")


def is_zhiying(item: dict[str, Any] | str) -> bool:
    if not isinstance(item, dict):
        text = str(item or "").strip()
        return text.startswith("自营") or text == "直营" or (
            text.startswith("直营") and "直营车" not in text
        )
    if any(_badge_is_zhiying(badge) for badge in (item.get("badges") or [])):
        return True
    if item.get("zhiying") is True:
        return True
    return is_self_trade(item)


def non_zhiying_reason(item: dict[str, Any] | str) -> str | None:
    if isinstance(item, dict) and ("寄售" in str(item.get("source_type_name")) or str(item.get("source_type")) == "4"):
        return "consignment_conflict"
    if is_zhiying(item):
        return None
    return "not_zhiying_or_self_trade"


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def listing_price_wan(item: dict[str, Any]) -> float | None:
    if item.get("cash_price_wan") not in (None, ""):
        return _as_float(item.get("cash_price_wan"))
    return _as_float(item.get("price"))


def plate_year_of(item: dict[str, Any], today: date | None = None) -> int | None:
    today = today or date.today()
    for key in ("plate_year", "model_year"):
        raw = item.get(key)
        if raw in (None, ""):
            continue
        try:
            year = int(str(raw)[:4])
        except (TypeError, ValueError):
            continue
        if 1980 <= year <= today.year + 1:
            return year
    reg = item.get("first_registration_time") or item.get("plate_date")
    if isinstance(reg, str) and reg.isdigit():
        reg = int(reg)
    if isinstance(reg, (int, float)) and reg > 1_000_000_000:
        try:
            return datetime.fromtimestamp(int(reg), SHANGHAI).year
        except (OverflowError, OSError, ValueError):
            return None
    return None


def landed_extra_yuan_of(item: dict[str, Any]) -> int:
    raw = item.get("landed_extra_yuan")
    if raw not in (None, "") and not isinstance(raw, bool):
        try:
            return max(0, int(round(float(raw))))
        except (TypeError, ValueError):
            pass
    costs = compute_landed_costs(
        str(item.get("shop_id") or "").strip(),
        city=item.get("city"),
        api_logistics_yuan=item.get("logistics_fee_yuan"),
        api_plate_fee_yuan=item.get("plate_service_fee_yuan"),
    )
    return int(costs["landed_extra_yuan"])


def landed_price_wan_of(item: dict[str, Any]) -> float | None:
    base = listing_price_wan(item)
    if base is None or base <= 0:
        return None
    return compute_landed_price_wan(base, landed_extra_yuan_of(item))


def shop_reason(item: dict[str, Any], allowed_shop_ids: Iterable[str] | None = None) -> str | None:
    """Strictly admit Wuhan store (shop_id=118608) local vehicles only."""
    shop = str(item.get("shop_id") or "").strip()
    if not shop:
        return "missing_shop_id"
    allowed = frozenset(str(s).strip() for s in allowed_shop_ids) if allowed_shop_ids else ALLOWED_SHOP_IDS
    if shop not in allowed:
        return f"shop_id_{shop}_not_wuhan_118608"
    if item.get("is_local_wuhan") is False:
        return f"non_wuhan_local_flag_{shop}"
    city = str(item.get("city") or "").strip()
    if city and city != BUYER_CITY:
        return f"city_{city}_not_wuhan"
    return None


def price_reason(item: dict[str, Any]) -> str | None:
    base = listing_price_wan(item)
    if base is None or base <= 0:
        return "missing_cash_or_price"
    landed = landed_price_wan_of(item)
    if landed is None or landed <= 0:
        return "missing_cash_or_price"
    if landed > MAX_PRICE_WAN + 1e-9:
        return f"price_{landed:g}_gt_{MAX_PRICE_WAN:g}"
    return None


def mileage_reason(item: dict[str, Any]) -> str | None:
    mile = _as_float(item.get("mileage_wan"))
    if mile is None or mile < 0:
        return "missing_mileage"
    if mile > MAX_MILEAGE_WAN + 1e-9:
        return f"mileage_{mile:g}_gt_{MAX_MILEAGE_WAN:g}"
    return None


def age_reason(item: dict[str, Any], today: date | None = None) -> str | None:
    today = today or date.today()
    year = plate_year_of(item, today)
    if year is None:
        return "missing_plate_year"
    if year < today.year - MAX_AGE_YEARS:
        return f"plate_year_{year}_older_than_{MAX_AGE_YEARS}y"
    return None


def admission_reason(item: dict[str, Any], today: date | None = None) -> str | None:
    """全部硬筛。非武汉本店车源一律不入库、不参与排名。"""
    return (
        shop_reason(item)
        or non_zhiying_reason(item)
        or price_reason(item)
        or mileage_reason(item)
        or age_reason(item, today)
        or short_range_bev_reason(item)
    )


def keep_listing(item: dict[str, Any], today: date | None = None) -> bool:
    return admission_reason(item, today=today) is None


def filter_listings(
    listings: list[dict[str, Any]],
    today: date | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    kept: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for item in listings:
        reason = admission_reason(item, today=today)
        if reason:
            excluded.append(
                {
                    "sku": item.get("sku"),
                    "title": item.get("title"),
                    "price": listing_price_wan(item),
                    "series": item.get("series"),
                    "badges": item.get("badges"),
                    "shop_id": item.get("shop_id"),
                    "city": item.get("city"),
                    "reason": reason,
                    "parsed_range_km": parse_bev_range_km(item),
                }
            )
        else:
            kept.append(item)
    return kept, excluded


FILTER_META = {
    "shop_id": WUHAN_SHOP_ID,
    "shop_ids": list(WUHAN_ONLY_SHOP_IDS),
    "shop_scope": "wuhan_local_only",
    "buyer_city": BUYER_CITY,
    "price_max_wan": MAX_PRICE_WAN,
    "budget_basis": "武汉店本地含服务费全款 ≤ 6.0 万（仅限武汉本店现车，免异地物流费）",
    "mileage_max_wan": MAX_MILEAGE_WAN,
    "age_max_years": MAX_AGE_YEARS,
    "require_zhiying": True,
    "require_zhiying_desc": (
        "仅限懂车帝汽车商城·武汉店（shop_id=118608）本地自营车源；"
        "排除一切异地门店/仓及第三方加盟车源。"
    ),
    "exclude_short_range_bev": True,
    "max_bev_range_km": MAX_BEV_RANGE_KM,
    "exclude_short_range_bev_desc": (
        f"排除续航≤{MAX_BEV_RANGE_KM}km 的纯电，以及无法解析续航的微型/城市代步纯电"
        "（宏光MINIEV/Lumin/熊猫/之光EV/Air ev 等）"
    ),
}

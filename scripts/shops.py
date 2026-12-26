#!/usr/bin/env python3
"""Direct-operated Dongchedi Wuhan shop registry (Wuhan-only local stock policy)."""
from __future__ import annotations

from typing import Any

BUYER_CITY = "武汉"
BUYER_CITY_CODE = 420100
WUHAN_SHOP_ID = "118608"

LOCAL_PLATE_FEE_YUAN = 500
REMOTE_PLATE_FEE_DEFAULT_YUAN = 1000
DEFAULT_REMOTE_LOGISTICS_YUAN = 1000

DIRECT_SHOPS: dict[str, dict[str, Any]] = {
    "118608": {
        "shop_id": "118608",
        "name": "懂车帝汽车商城•武汉店",
        "short_name": "武汉店",
        "city": "武汉",
        "kind": "直营大店",
        "is_local": True,
        "fallback_logistics_yuan": 0,
    },
}

WUHAN_ONLY_SHOP_IDS: tuple[str, ...] = (WUHAN_SHOP_ID,)
# Backward-compatible alias: strictly locked to Wuhan store 118608
PLAN_A_SHOP_IDS: tuple[str, ...] = WUHAN_ONLY_SHOP_IDS
ALLOWED_SHOP_IDS: frozenset[str] = frozenset(WUHAN_ONLY_SHOP_IDS)


def shop_meta(shop_id: str | None) -> dict[str, Any] | None:
    if not shop_id:
        return None
    return DIRECT_SHOPS.get(str(shop_id).strip())


def parse_shop_list_arg(raw: str | None) -> list[str]:
    """Parse --shops CLI argument. Enforces Wuhan-only policy (shop_id=118608)."""
    text = str(raw or "").strip()
    if not text or text.lower() in {"wuhan", "local", "plan_a", "all"}:
        return [WUHAN_SHOP_ID]
    out: list[str] = []
    for part in text.split(","):
        sid = part.strip()
        if sid in ALLOWED_SHOP_IDS and sid not in out:
            out.append(sid)
    return out or [WUHAN_SHOP_ID]


def _to_int_yuan(val: Any) -> int | None:
    if val is None or isinstance(val, bool) or val == "":
        return None
    try:
        num = float(str(val).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return int(round(num))


def compute_landed_costs(
    shop_id: str | None,
    *,
    city: str | None = None,
    api_logistics_yuan: int | float | None = None,
    api_plate_fee_yuan: int | float | None = None,
) -> dict[str, Any]:
    """Compute local Wuhan direct-pickup cost metadata (remote cars flagged is_local_wuhan=False)."""
    sid = str(shop_id or "").strip()
    meta = shop_meta(sid)
    shop_city = str((meta or {}).get("city") or city or "").strip() or BUYER_CITY
    shop_short_name = str((meta or {}).get("short_name") or (f"{shop_city}直营" if shop_city else "直营店"))
    is_local = (sid == WUHAN_SHOP_ID) or (not sid and shop_city == BUYER_CITY)

    api_logi = _to_int_yuan(api_logistics_yuan)
    api_plate = _to_int_yuan(api_plate_fee_yuan)

    if is_local:
        logistics_fee_yuan = 0
        logistics_fee_source = "local_wuhan"
        plate_service_fee_yuan = api_plate if (api_plate is not None and api_plate >= 0) else LOCAL_PLATE_FEE_YUAN
        plate_fee_diff_yuan = 0
    else:
        logistics_fee_yuan = api_logi if (api_logi is not None and api_logi > 0) else DEFAULT_REMOTE_LOGISTICS_YUAN
        logistics_fee_source = "api" if (api_logi is not None and api_logi > 0) else "default_1000"
        plate_service_fee_yuan = (
            api_plate if (api_plate is not None and api_plate > 0) else REMOTE_PLATE_FEE_DEFAULT_YUAN
        )
        plate_fee_diff_yuan = max(0, plate_service_fee_yuan - LOCAL_PLATE_FEE_YUAN)

    landed_extra_yuan = logistics_fee_yuan + plate_service_fee_yuan
    return {
        "is_local_wuhan": is_local,
        "shop_short_name": shop_short_name,
        "shop_city": shop_city,
        "logistics_fee_yuan": logistics_fee_yuan,
        "logistics_fee_source": logistics_fee_source,
        "plate_service_fee_yuan": plate_service_fee_yuan,
        "plate_fee_diff_yuan": plate_fee_diff_yuan,
        "landed_extra_yuan": landed_extra_yuan,
        "landed_extra_wan": round(landed_extra_yuan / 10000.0, 4),
    }


def compute_landed_price_wan(base_price_wan: float, landed_extra_yuan: int | float) -> float:
    return round(float(base_price_wan) + float(landed_extra_yuan or 0) / 10000.0, 4)

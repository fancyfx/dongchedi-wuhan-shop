"""Top-30 display gates for Wuhan-only holiday travel."""
from __future__ import annotations

from typing import Any

DISPLAY_LIMIT = 30
WUHAN_SHOP_ID = "118608"
WUHAN_CITY = "武汉"


def is_local_wuhan(item: dict[str, Any] | None) -> bool:
    if not item:
        return False
    sid = str(item.get("shop_id") or "").strip()
    if sid and sid != WUHAN_SHOP_ID:
        return False
    flag = item.get("is_local_wuhan")
    if flag is False:
        return False
    city = str(item.get("city") or "").strip()
    if city and city != WUHAN_CITY:
        return False
    return sid == WUHAN_SHOP_ID


def numeric_score(item: dict[str, Any] | None) -> float | None:
    if not item or not is_local_wuhan(item):
        return None
    if item.get("sale_status", "on_sale") != "on_sale" or item.get("is_pre_sale") or item.get("listed") is False:
        return None
    if item.get("recommendation_gate", "PASS") != "PASS":
        return None
    if item.get("score_eligible") is False:
        return None
    if item.get("condition_gate") in {"REJECT", "MANUAL_REVIEW", "DATA_ISSUE"}:
        return None
    score = item.get("total_score")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return None
    if score < 0:
        return None
    return float(score)


def display_sort_key(item: dict[str, Any]) -> tuple:
    """Best-first key for primary Holiday Tourer board."""
    return (
        0 if item.get("condition_gate") != "REJECT" and item.get("recommendation_gate") != "VETO" else 1,
        -(numeric_score(item) if numeric_score(item) is not None else float(item.get("total_score") or -1)),
        -float((item.get("sort_scores") or {}).get("powertrain_score") or (item.get("sort_scores") or {}).get("price_score") or 0),
        float(item.get("effective_price_wan") or item.get("price") or 99),
        float(item.get("mileage_wan") or 99),
        str(item.get("sku") or ""),
    )


def ranked_threshold(items: list[dict[str, Any]], limit: int = DISPLAY_LIMIT) -> float | None:
    scored = [item for item in items if numeric_score(item) is not None]
    scored.sort(key=display_sort_key)
    if limit <= 0 or len(scored) < limit:
        return None
    return float(scored[limit - 1]["total_score"])


def apply_display_flags(
    scored_sorted: list[dict[str, Any]],
    limit: int = DISPLAY_LIMIT,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Mark primary Holiday Tourer board flags on Wuhan local items."""
    for index, item in enumerate(scored_sorted, 1):
        shown = index <= limit and numeric_score(item) is not None
        item["library_rank"] = index
        item["display"] = shown
        item["rank"] = index if shown else None
    display = [item for item in scored_sorted if item.get("display")]
    below = [item for item in scored_sorted if not item.get("display")]
    return display, below


def clear_legacy_ranks(item):
    """Remove obsolete V4 projections when reading a pre-migration inventory."""
    for key in list(item):
        if key.startswith(("value_", "holiday_", "wuhan_")) or key in ("national_rank", "board_scope", "score_v1"):
            del item[key]

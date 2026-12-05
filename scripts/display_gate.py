"""Top-30 display gates for Wuhan-only dual-angle boards (Holiday Tourer & Daily Hard-Currency)."""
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
    return sid == WUHAN_SHOP_ID or city == WUHAN_CITY or flag is True


def numeric_score(item: dict[str, Any] | None) -> float | None:
    if not item or not is_local_wuhan(item):
        return None
    if item.get("sale_status") in {"sold", "reserved"}:
        return None
    if item.get("recommendation_gate") == "VETO":
        return None
    if item.get("score_eligible") is False:
        return None
    if item.get("condition_gate") in {"REJECT", "DATA_ISSUE"}:
        return None
    score = item.get("total_score")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return None
    if score < 0:
        return None
    return float(score)


def numeric_value_score(item: dict[str, Any] | None) -> float | None:
    """Numeric score under Board B (`value`: 日常通勤·保值省心硬通货榜)."""
    if not item or not is_local_wuhan(item):
        return None
    if item.get("sale_status") in {"sold", "reserved"}:
        return None
    if item.get("score_eligible") is False:
        return None
    if item.get("condition_gate") in {"REJECT", "DATA_ISSUE"}:
        return None
    gate = item.get("value_recommendation_gate")
    if gate is None:
        return numeric_score(item)
    if gate == "VETO":
        return None
    score = item.get("value_total_score")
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


def value_sort_key(item: dict[str, Any]) -> tuple:
    """Best-first key for Board B (Daily Hard-Currency board)."""
    v_ss = item.get("value_sort_scores") or item.get("sort_scores") or {}
    return (
        0 if numeric_value_score(item) is not None else 1,
        -(numeric_value_score(item) if numeric_value_score(item) is not None else -1.0),
        -float(v_ss.get("powertrain_score") or v_ss.get("price_score") or 0),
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
        item["holiday_library_rank"] = index
        item["display"] = shown
        item["holiday_display"] = shown
        item["rank"] = index if shown else None
        item["holiday_rank"] = index if shown else None
        item["board_scope"] = "holiday"
    display = [item for item in scored_sorted if item.get("display")]
    below = [item for item in scored_sorted if not item.get("display")]
    return display, below


def build_value_board(
    all_wuhan_items: list[dict[str, Any]],
    limit: int = DISPLAY_LIMIT,
) -> list[dict[str, Any]]:
    """Build Board B (`value`: 日常代步·保值硬通货榜) from Wuhan local items.

    Hydrates each returned board card's top-level `total_score`, `sort_scores`,
    `v3_profile`, `evaluation`, and `rank` with its `value` perspective fields,
    and cross-links `holiday_rank` and `value_rank` across both boards.
    """
    candidates = [item for item in all_wuhan_items if numeric_value_score(item) is not None]
    candidates.sort(key=value_sort_key)

    for item in all_wuhan_items:
        item["value_library_rank"] = None
        item["value_display"] = False
        item["value_rank"] = None
        item["wuhan_library_rank"] = None
        item["wuhan_display"] = False
        item["wuhan_rank"] = None

    value_board: list[dict[str, Any]] = []
    for idx, item in enumerate(candidates, 1):
        shown = idx <= limit
        item["value_library_rank"] = idx
        item["value_display"] = shown
        item["value_rank"] = idx if shown else None
        # Backward-compat aliases
        item["wuhan_library_rank"] = idx
        item["wuhan_display"] = shown
        item["wuhan_rank"] = idx if shown else None
        if shown:
            row = dict(item)
            row["holiday_rank"] = item.get("holiday_rank") or item.get("rank")
            row["national_rank"] = row["holiday_rank"]
            row["value_rank"] = idx
            row["wuhan_rank"] = idx
            row["rank"] = idx
            row["display"] = True
            row["board_scope"] = "value"
            if item.get("value_total_score") is not None:
                row["total_score"] = item["value_total_score"]
            if item.get("value_sort_scores"):
                row["sort_scores"] = item["value_sort_scores"]
            if item.get("value_profile"):
                row["v3_profile"] = item["value_profile"]
            if item.get("value_evaluation"):
                row["evaluation"] = item["value_evaluation"]
            if item.get("value_reasons") is not None:
                row["score_reasons"] = item["value_reasons"]
            if item.get("value_warnings") is not None:
                row["score_warnings"] = item["value_warnings"]
            row["recommendation_gate"] = item.get("value_recommendation_gate", "PASS")
            value_board.append(row)
    return value_board


# Backward-compatible alias used by legacy callers
build_wuhan_board = build_value_board

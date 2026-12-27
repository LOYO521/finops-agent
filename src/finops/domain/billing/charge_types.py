"""计费方式归一化与展示文案（postpaid 按量付费 / prepaid 包年包月 / spot 抢占式）。"""

from __future__ import annotations

CHARGE_TYPES = ("postpaid", "prepaid", "spot")
CHARGE_TYPE_LABELS: dict[str, str] = {
    "postpaid": "按量付费",
    "prepaid": "包年包月",
    "spot": "抢占式",
}


def normalize_charge_type(raw: object) -> str:
    """把云上/外部计费方式文本归一化为 postpaid|prepaid|spot。"""
    text = str(raw or "").strip().lower().replace("-", "").replace("_", "")
    if not text:
        return "postpaid"
    if "spot" in text or "抢占" in text or "preempt" in text:
        return "spot"
    if "prepaid" in text or "subscription" in text or "包年" in text or "包月" in text:
        return "prepaid"
    return "postpaid"


def charge_type_label(charge_type: str) -> str:
    return CHARGE_TYPE_LABELS.get(charge_type, CHARGE_TYPE_LABELS["postpaid"])


__all__ = ["CHARGE_TYPES", "CHARGE_TYPE_LABELS", "charge_type_label", "normalize_charge_type"]

#!/usr/bin/env python3
"""Normalize sourced product offers into a reproducible TWD quote."""

import argparse
import datetime as dt
import ipaddress
import json
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit


VERIFIED_EVIDENCE = {"direct", "manual"}
REFERENCE_EVIDENCE = {"search-snippet"}
MATCH_LEVELS = {"exact": 0, "similar": 1, "category": 2}
COMMON_SECOND_LEVEL_SUFFIXES = {
    "com.tw", "net.tw", "org.tw", "edu.tw", "gov.tw",
    "co.jp", "ne.jp", "or.jp", "co.kr", "co.uk", "org.uk", "com.au", "com.cn",
}


def _decimal(value, field: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a number") from error
    if not number.is_finite():
        raise ValueError(f"{field} must be finite")
    return number


def _json_number(value: Decimal):
    integral = value.to_integral_value()
    return int(integral) if value == integral else float(value)


def _reference_increment(value: Decimal) -> Decimal:
    if value <= 100:
        return Decimal("1")
    if value <= 1000:
        return Decimal("10")
    return Decimal("100")


def _rounded_reference(value: Decimal) -> Decimal:
    increment = _reference_increment(value)
    return (value / increment).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * increment


def _source_key(source: str, url: str) -> str:
    host = urlsplit(url).hostname or ""
    host = host.casefold().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host:
        return source.casefold()
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass
    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in COMMON_SECOND_LEVEL_SUFFIXES:
        return ".".join(parts[-3:])
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return host


def _normalize_offer(offer: dict, match_level: str) -> dict:
    if not isinstance(offer, dict):
        raise ValueError("offer must be an object")
    source = str(offer.get("source", "")).strip()
    url = str(offer.get("url", "")).strip()
    if not source or not url:
        raise ValueError("source and url are required")
    observed_at = str(offer.get("observedAt", "")).strip()
    if not observed_at:
        raise ValueError("observedAt is required")
    try:
        observed_time = dt.datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("observedAt must be ISO 8601") from error
    if observed_time.tzinfo is None:
        raise ValueError("observedAt must include a timezone")
    currency = str(offer.get("currency", "TWD")).upper()
    rate = Decimal("1") if currency == "TWD" else _decimal(
        offer.get("exchangeRateToTWD"), "exchangeRateToTWD"
    )
    price = _decimal(offer.get("price"), "price")
    shipping = _decimal(offer.get("shipping", 0), "shipping")
    fees = _decimal(offer.get("fees", 0), "fees")
    pack_quantity = _decimal(offer.get("packQuantity", 1), "packQuantity")
    if price <= 0 or rate <= 0 or pack_quantity <= 0:
        raise ValueError("price, exchangeRateToTWD, and packQuantity must be positive")
    if shipping < 0 or fees < 0:
        raise ValueError("shipping and fees must be non-negative")
    unit_price = ((price + shipping + fees) * rate) / pack_quantity
    return {
        "source": source,
        "sourceKey": _source_key(source, url),
        "url": url,
        "currency": currency,
        "sourcePrice": _json_number(price),
        "shipping": _json_number(shipping),
        "fees": _json_number(fees),
        "packQuantity": _json_number(pack_quantity),
        "unitPriceTWD": _json_number(unit_price),
        "evidence": str(offer.get("evidence", "direct")).strip().casefold(),
        "matchLevel": match_level,
        "observedAt": observed_at,
        "_unitPrice": unit_price,
    }


def build_quote(offers: list[dict], max_match_level: str = "exact") -> dict:
    max_match_level = str(max_match_level).strip().casefold()
    if max_match_level not in MATCH_LEVELS:
        raise ValueError("max_match_level must be exact, similar, or category")
    max_match_rank = MATCH_LEVELS[max_match_level]
    verified, references, excluded, errors = [], [], [], []
    for index, offer in enumerate(offers):
        source = str(offer.get("source", "")) if isinstance(offer, dict) else ""
        try:
            explicit_match_level = str(offer.get("matchLevel", "")).strip().casefold()
            if explicit_match_level:
                if explicit_match_level not in MATCH_LEVELS:
                    raise ValueError("matchLevel must be exact, similar, or category")
                match_level = explicit_match_level
            else:
                match_level = "exact" if offer.get("exactMatch", True) else "mismatch"
            in_stock = offer.get("inStock", True)
            condition = str(offer.get("condition", "new")).strip().casefold()
            member_only = bool(offer.get("memberOnly", False))
            coupon_required = bool(offer.get("couponRequired", False))
            if match_level == "mismatch":
                excluded.append({"index": index, "source": source, "reason": "variant mismatch"})
                continue
            if MATCH_LEVELS[match_level] > max_match_rank:
                excluded.append({
                    "index": index, "source": source,
                    "reason": f"match level {match_level} exceeds {max_match_level}",
                })
                continue
            if not in_stock:
                excluded.append({"index": index, "source": source, "reason": "out of stock"})
                continue
            if condition != "new":
                excluded.append({"index": index, "source": source, "reason": "condition is not new"})
                continue
            if member_only or coupon_required:
                excluded.append({"index": index, "source": source, "reason": "conditional price"})
                continue
            normalized = _normalize_offer(offer, match_level)
            if normalized["evidence"] in VERIFIED_EVIDENCE:
                verified.append(normalized)
            elif normalized["evidence"] in REFERENCE_EVIDENCE:
                references.append(normalized)
            else:
                excluded.append({"index": index, "source": source, "reason": "unsupported evidence"})
        except Exception as error:
            errors.append({"index": index, "source": source, "error": str(error)})

    prices = sorted(item["_unitPrice"] for item in verified)
    source_count = len({item["sourceKey"] for item in verified})
    comparison_level_used = (
        max((item["matchLevel"] for item in verified), key=MATCH_LEVELS.get)
        if verified else None
    )
    for item in verified + references:
        item.pop("_unitPrice", None)
    result = {
        "status": "verified" if source_count >= 2 else (
            "provisional" if source_count == 1 else "insufficient"
        ),
        "verifiedSourceCount": source_count,
        "maxMatchLevel": max_match_level,
        "comparisonLevelUsed": comparison_level_used,
        "approximate": comparison_level_used in {"similar", "category"},
        "offers": verified,
        "referenceOffers": references,
        "excluded": excluded,
        "errors": errors,
    }
    if not prices:
        return result
    middle = Decimal(str(median(prices)))
    review_thresholds = {
        "exact": Decimal("1.5"),
        "similar": Decimal("1.75"),
        "category": Decimal("2"),
    }
    review_threshold = review_thresholds[comparison_level_used]
    needs_review = prices[-1] / prices[0] >= review_threshold
    if needs_review:
        spread_percent = int((review_threshold - 1) * 100)
        review_reason = f"{comparison_level_used} price spread is at least {spread_percent}%"
        if comparison_level_used == "exact":
            review_reason = "verified price spread is at least 50%"
    else:
        review_reason = ""
    result.update({
        "lowUnitPriceTWD": _json_number(prices[0]),
        "medianUnitPriceTWD": _json_number(middle),
        "highUnitPriceTWD": _json_number(prices[-1]),
        "referencePriceTWD": _json_number(_rounded_reference(middle)),
        "needsReview": needs_review,
        "reviewReason": review_reason,
    })
    return result


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="quote manifest JSON path, or - for stdin")
    parser.add_argument("--pretty", action="store_true")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        if args.input == "-":
            payload = json.load(sys.stdin)
        else:
            with Path(args.input).expanduser().open(encoding="utf-8") as handle:
                payload = json.load(handle)
        if not isinstance(payload, dict):
            raise ValueError("manifest must be an object")
        product = payload.get("product", {})
        offers = payload.get("offers")
        if not isinstance(product, dict):
            raise ValueError("product must be an object")
        if not isinstance(offers, list):
            raise ValueError("offers must be a list")
        max_match_level = payload.get("maxMatchLevel", "exact")
        result = build_quote(offers, max_match_level=max_match_level)
        result["product"] = product
        print(json.dumps(
            result, ensure_ascii=False,
            indent=2 if args.pretty else None,
            sort_keys=True,
        ))
        return 0 if result["status"] == "verified" else 2
    except Exception as error:
        print(json.dumps({"status": "error", "error": str(error)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

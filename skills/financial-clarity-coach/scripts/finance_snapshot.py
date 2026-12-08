#!/usr/bin/env python3
"""Create a deterministic, read-only financial clarity snapshot from JSON.

Python 3.9+, standard library only. The script never connects to a network and
never modifies the input profile. Amounts are calculated with Decimal.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


FORMAT = "financial-clarity-profile-v1"
ZERO = Decimal("0")
ONE = Decimal("1")
CENT = Decimal("0.01")
ARRAY_FIELDS = (
    "cash_accounts",
    "monthly_income",
    "monthly_expenses",
    "annual_expenses",
    "credit_cards",
    "debts",
    "earmarked_funds",
    "upcoming_obligations",
    "assets",
    "goals",
)


class ProfileError(ValueError):
    """Raised for invalid or internally inconsistent profile data."""


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a local financial clarity snapshot from a v1 JSON profile."
    )
    parser.add_argument("profile", help="Path to financial-clarity-profile-v1 JSON")
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        dest="output_format",
        help="Output format (default: markdown)",
    )
    parser.add_argument("--output", help="Optional output path; input is never modified")
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate the profile without calculating a snapshot",
    )
    return parser.parse_args(argv)


def parse_date(value: Any, path: str, *, required: bool = False) -> Optional[date]:
    if value is None or value == "":
        if required:
            raise ProfileError(f"{path} is required")
        return None
    if not isinstance(value, str):
        raise ProfileError(f"{path} must be YYYY-MM-DD or null")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ProfileError(f"{path} must be a valid YYYY-MM-DD date") from exc


def parse_money(
    value: Any,
    path: str,
    *,
    required: bool = False,
    allow_zero: bool = True,
) -> Optional[Decimal]:
    if value is None or value == "":
        if required:
            raise ProfileError(f"{path} is required; use null only for unknown values")
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ProfileError(f"{path} must be a non-negative decimal amount or null")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ProfileError(
            f"{path} must not contain a currency symbol, comma, formula, NaN or infinity"
        ) from exc
    if not amount.is_finite():
        raise ProfileError(f"{path} must be finite")
    if amount < ZERO or (not allow_zero and amount == ZERO):
        comparator = "positive" if not allow_zero else "non-negative"
        raise ProfileError(f"{path} must be {comparator}")
    return amount


def require_object(value: Any, path: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise ProfileError(f"{path} must be an object")
    return value


def require_list(value: Any, path: str) -> List[Dict[str, Any]]:
    if not isinstance(value, list):
        raise ProfileError(f"{path} must be an array")
    rows: List[Dict[str, Any]] = []
    for index, row in enumerate(value):
        if not isinstance(row, dict):
            raise ProfileError(f"{path}[{index}] must be an object")
        rows.append(row)
    return rows


def is_active(row: Dict[str, Any]) -> bool:
    return row.get("status", "active") not in ("inactive", "paid", "cancelled")


def label(row: Dict[str, Any], fallback: str) -> str:
    value = row.get("name") or row.get("id") or fallback
    return str(value)


def money_text(value: Optional[Decimal]) -> Optional[str]:
    if value is None:
        return None
    rounded = value.quantize(CENT, rounding=ROUND_HALF_UP)
    if rounded == ZERO:
        return "0"
    rendered = format(rounded, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


def ratio_text(value: Optional[Decimal]) -> Optional[str]:
    if value is None:
        return None
    return f"{(value * Decimal('100')).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}%"


def sum_known(values: Iterable[Optional[Decimal]]) -> Decimal:
    return sum((value for value in values if value is not None), ZERO)


def month_slots(as_of: date, due: date) -> int:
    """Calendar-month allocations including the current and due month."""
    if due < as_of:
        return 1
    return max(1, (due.year - as_of.year) * 12 + due.month - as_of.month + 1)


def load_profile(path: Path) -> Dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ProfileError(f"cannot read profile: {exc}") from exc
    try:
        value = json.loads(text, parse_float=Decimal, parse_int=Decimal)
    except json.JSONDecodeError as exc:
        raise ProfileError(f"invalid JSON at line {exc.lineno}, column {exc.colno}") from exc
    return require_object(value, "profile")


def validate_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    if profile.get("format") != FORMAT:
        raise ProfileError(f"format must be {FORMAT}")
    as_of = parse_date(profile.get("as_of"), "as_of", required=True)
    assert as_of is not None
    for key in ("currency", "time_zone"):
        if not isinstance(profile.get(key), str) or not profile[key].strip():
            raise ProfileError(f"{key} must be a non-empty string")
    if profile.get("scope", "individual") not in ("individual", "household"):
        raise ProfileError("scope must be individual or household")

    arrays: Dict[str, List[Dict[str, Any]]] = {}
    for field in ARRAY_FIELDS:
        arrays[field] = require_list(profile.get(field, []), field)

    completeness = require_object(profile.get("completeness", {}), "completeness")
    for key, value in completeness.items():
        if not isinstance(value, bool):
            raise ProfileError(f"completeness.{key} must be true or false")

    next_income = require_object(profile.get("next_income", {}), "next_income")
    next_income_date = parse_date(next_income.get("date"), "next_income.date")
    parse_money(next_income.get("amount"), "next_income.amount")
    dependable = next_income.get("dependable")
    if dependable is not None and not isinstance(dependable, bool):
        raise ProfileError("next_income.dependable must be true, false or null")
    parse_money(
        profile.get("living_cost_until_next_income"),
        "living_cost_until_next_income",
    )

    ids: set[str] = set()
    for field, rows in arrays.items():
        for index, row in enumerate(rows):
            row_id = row.get("id")
            if row_id is not None:
                if not isinstance(row_id, str) or not row_id.strip():
                    raise ProfileError(f"{field}[{index}].id must be a non-empty string")
                if row_id in ids:
                    raise ProfileError(f"duplicate id: {row_id}")
                ids.add(row_id)

    money_fields = {
        "cash_accounts": ("balance",),
        "monthly_income": ("amount", "low_amount", "mid_amount", "high_amount"),
        "monthly_expenses": ("amount",),
        "annual_expenses": ("amount", "funded_amount", "monthly_provision"),
        "credit_cards": (
            "unpaid_balance",
            "minimum_payment",
            "credit_balance",
            "statement_balance",
            "unbilled_balance",
            "pending_balance",
        ),
        "debts": (
            "balance",
            "minimum_payment",
            "past_due_amount",
            "fees",
        ),
        "earmarked_funds": ("balance",),
        "upcoming_obligations": ("amount", "paid_amount", "covered_amount"),
        "assets": (
            "value",
            "estimated_exit_cost",
            "recurring_net_monthly_income",
        ),
        "goals": ("target_amount", "funded_amount"),
    }
    date_fields = {
        "annual_expenses": ("due_date",),
        "credit_cards": ("due_date",),
        "debts": ("due_date", "promo_end_date", "maturity_date"),
        "upcoming_obligations": ("due_date",),
        "assets": ("valuation_date",),
        "goals": ("target_date",),
    }
    for field, rows in arrays.items():
        for index, row in enumerate(rows):
            for key in money_fields.get(field, ()):
                if key in row:
                    parse_money(row.get(key), f"{field}[{index}].{key}")
            for key in date_fields.get(field, ()):
                if key in row:
                    parse_date(row.get(key), f"{field}[{index}].{key}")

    for index, row in enumerate(arrays["debts"]):
        if "interest_rate_apr" in row and row["interest_rate_apr"] is not None:
            rate = parse_money(row["interest_rate_apr"], f"debts[{index}].interest_rate_apr")
            if rate is not None and rate > ONE:
                raise ProfileError(
                    f"debts[{index}].interest_rate_apr must be a decimal rate, e.g. 0.045"
                )
    for index, row in enumerate(arrays["annual_expenses"]):
        if "cycle_months" in row and row["cycle_months"] is not None:
            cycle = parse_money(
                row["cycle_months"], f"annual_expenses[{index}].cycle_months", allow_zero=False
            )
            if cycle is None or cycle != cycle.to_integral_value():
                raise ProfileError(f"annual_expenses[{index}].cycle_months must be an integer")

    emergency = require_object(profile.get("emergency_fund", {}), "emergency_fund")
    parse_money(emergency.get("current_balance"), "emergency_fund.current_balance")
    parse_money(emergency.get("target_months"), "emergency_fund.target_months")
    parse_money(emergency.get("target_amount"), "emergency_fund.target_amount")

    freedom = require_object(profile.get("financial_freedom", {}), "financial_freedom")
    for key in (
        "monthly_expense_target",
        "sustainable_asset_income",
        "reliable_non_investment_income",
        "investable_assets",
    ):
        parse_money(freedom.get(key), f"financial_freedom.{key}")
    withdrawal = parse_money(
        freedom.get("assumed_withdrawal_rate"),
        "financial_freedom.assumed_withdrawal_rate",
    )
    if withdrawal is not None and not (ZERO < withdrawal < ONE):
        raise ProfileError("financial_freedom.assumed_withdrawal_rate must be between 0 and 1")

    return {
        "as_of": as_of,
        "next_income_date": next_income_date,
        "arrays": arrays,
        "completeness": completeness,
        "next_income": next_income,
        "emergency": emergency,
        "freedom": freedom,
    }


def completeness_ok(completeness: Dict[str, bool], *keys: str) -> bool:
    return all(completeness.get(key) is True for key in keys)


def calculate_snapshot(profile: Dict[str, Any], validated: Dict[str, Any]) -> Dict[str, Any]:
    as_of: date = validated["as_of"]
    next_income_date: Optional[date] = validated["next_income_date"]
    arrays: Dict[str, List[Dict[str, Any]]] = validated["arrays"]
    completeness: Dict[str, bool] = validated["completeness"]
    next_income: Dict[str, Any] = validated["next_income"]
    emergency: Dict[str, Any] = validated["emergency"]
    freedom: Dict[str, Any] = validated["freedom"]
    currency = profile["currency"]
    warnings: List[str] = []
    blockers: List[str] = []
    trace: List[str] = []

    missing_domains = sorted(key for key, value in completeness.items() if value is not True)
    if missing_domains:
        warnings.append("尚未完整盤點：" + "、".join(missing_domains))

    cash_available = ZERO
    cash_for_net_worth = ZERO
    unknown_cash = False
    for index, row in enumerate(arrays["cash_accounts"]):
        if not is_active(row):
            continue
        amount = parse_money(row.get("balance"), f"cash_accounts[{index}].balance")
        if amount is None:
            unknown_cash = True
            warnings.append(f"現金帳戶「{label(row, str(index + 1))}」餘額未知，已跳過")
            continue
        cash_for_net_worth += amount
        if row.get("liquid", True) is not False and row.get("restricted", False) is not True:
            cash_available += amount

    card_debt = ZERO
    unknown_cards = False
    card_ids = {row.get("id") for row in arrays["credit_cards"] if row.get("id")}
    card_minimums = ZERO
    for index, row in enumerate(arrays["credit_cards"]):
        if not is_active(row):
            continue
        balance = parse_money(row.get("unpaid_balance"), f"credit_cards[{index}].unpaid_balance")
        if balance is None:
            unknown_cards = True
            warnings.append(f"卡片「{label(row, str(index + 1))}」未付餘額未知，已跳過")
        else:
            card_debt += balance
        minimum = parse_money(row.get("minimum_payment"), f"credit_cards[{index}].minimum_payment")
        if minimum is not None:
            card_minimums += minimum

    earmarked = ZERO
    unknown_earmarks = False
    for index, row in enumerate(arrays["earmarked_funds"]):
        if not is_active(row):
            continue
        amount = parse_money(row.get("balance"), f"earmarked_funds[{index}].balance")
        if amount is None:
            unknown_earmarks = True
            warnings.append(f"專款「{label(row, str(index + 1))}」餘額未知，已跳過")
        else:
            earmarked += amount
    if earmarked > cash_available:
        blockers.append("專款合計大於可立即使用現金，資料需先對帳")

    dependable_next = next_income.get("dependable") is True and next_income_date is not None
    uncovered_obligations = ZERO
    unknown_obligations = False
    for index, row in enumerate(arrays["upcoming_obligations"]):
        if row.get("status", "planned") in ("paid", "cancelled", "inactive"):
            continue
        source_id = row.get("source_id") or row.get("credit_card_id")
        kind = str(row.get("kind", row.get("type", ""))).lower()
        if source_id in card_ids or row.get("credit_card_id") or "credit_card" in kind or kind == "card":
            blockers.append(f"近期義務「{label(row, str(index + 1))}」疑似重列信用卡卡債")
            continue
        due = parse_date(row.get("due_date"), f"upcoming_obligations[{index}].due_date")
        if dependable_next and due is not None and due > next_income_date:
            continue
        if due is None:
            warnings.append(f"近期義務「{label(row, str(index + 1))}」到期日未知，保守納入")
        amount = parse_money(row.get("amount"), f"upcoming_obligations[{index}].amount")
        if amount is None:
            unknown_obligations = True
            warnings.append(f"近期義務「{label(row, str(index + 1))}」金額未知，已跳過")
            continue
        paid = parse_money(row.get("paid_amount", ZERO), f"upcoming_obligations[{index}].paid_amount")
        covered = parse_money(
            row.get("covered_amount", ZERO), f"upcoming_obligations[{index}].covered_amount"
        )
        assert paid is not None and covered is not None
        uncovered_obligations += max(amount - paid - covered, ZERO)

    living_cost = parse_money(
        profile.get("living_cost_until_next_income"), "living_cost_until_next_income"
    )
    true_requirements = (
        "cash",
        "credit_cards",
        "earmarked_funds",
        "upcoming_obligations",
        "living_cost",
        "next_income",
    )
    true_available = (
        completeness_ok(completeness, *true_requirements)
        and dependable_next
        and living_cost is not None
        and not unknown_cash
        and not unknown_cards
        and not unknown_earmarks
        and not unknown_obligations
        and not blockers
    )
    raw_spendable: Optional[Decimal] = None
    spendable: Optional[Decimal] = None
    funding_gap: Optional[Decimal] = None
    if true_available:
        raw_spendable = (
            cash_available - card_debt - earmarked - uncovered_obligations - living_cost
        )
        spendable = max(raw_spendable, ZERO)
        funding_gap = max(-raw_spendable, ZERO)
        trace.append(
            "真正可花原值 = 可用現金 − 卡債 − 專款 − 收入前未覆蓋義務 − 收入前必要生活費"
        )
    else:
        warnings.append("真正可花無法精確計算：必要資料未完整、存在未知值或去重／對帳阻斷")

    dependable_income = ZERO
    variable_income = ZERO
    unknown_income = False
    for index, row in enumerate(arrays["monthly_income"]):
        if not is_active(row):
            continue
        amount = parse_money(row.get("amount"), f"monthly_income[{index}].amount")
        if amount is None:
            unknown_income = True
            warnings.append(f"月收入「{label(row, str(index + 1))}」金額未知，已跳過")
        elif row.get("dependable") is True:
            dependable_income += amount
        else:
            variable_income += amount

    monthly_expenses = ZERO
    essential_monthly = ZERO
    unknown_monthly_expenses = False
    for index, row in enumerate(arrays["monthly_expenses"]):
        if not is_active(row):
            continue
        amount = parse_money(row.get("amount"), f"monthly_expenses[{index}].amount")
        if amount is None:
            unknown_monthly_expenses = True
            warnings.append(f"月支出「{label(row, str(index + 1))}」金額未知，已跳過")
            continue
        monthly_expenses += amount
        if row.get("essential") is True:
            essential_monthly += amount

    debt_minimums = card_minimums
    debt_balance = ZERO
    unknown_debts = False
    for index, row in enumerate(arrays["debts"]):
        if not is_active(row):
            continue
        balance = parse_money(row.get("balance"), f"debts[{index}].balance")
        if balance is None:
            unknown_debts = True
            warnings.append(f"債務「{label(row, str(index + 1))}」餘額未知，已跳過")
        else:
            debt_balance += balance
        minimum = parse_money(row.get("minimum_payment"), f"debts[{index}].minimum_payment")
        if minimum is None:
            unknown_debts = True
            warnings.append(f"債務「{label(row, str(index + 1))}」最低月付未知，已跳過")
        else:
            debt_minimums += minimum

    annual_normalized = ZERO
    annual_provision = ZERO
    essential_annual_normalized = ZERO
    annual_rows: List[Dict[str, Any]] = []
    unknown_annual = False
    total_annual_funded = ZERO
    for index, row in enumerate(arrays["annual_expenses"]):
        if not is_active(row):
            continue
        amount = parse_money(row.get("amount"), f"annual_expenses[{index}].amount")
        if amount is None:
            unknown_annual = True
            warnings.append(f"年度費用「{label(row, str(index + 1))}」金額未知，已跳過")
            continue
        funded = parse_money(row.get("funded_amount", ZERO), f"annual_expenses[{index}].funded_amount")
        assert funded is not None
        total_annual_funded += funded
        cycle_value = parse_money(row.get("cycle_months", Decimal("12")), f"annual_expenses[{index}].cycle_months", allow_zero=False)
        assert cycle_value is not None
        normalized = amount / cycle_value
        remaining = max(amount - funded, ZERO)
        explicit = parse_money(row.get("monthly_provision"), f"annual_expenses[{index}].monthly_provision")
        due = parse_date(row.get("due_date"), f"annual_expenses[{index}].due_date")
        assumption: Optional[str] = None
        if explicit is not None:
            provision = explicit
            assumption = "使用者指定月提列"
        elif due is None:
            provision = remaining / cycle_value
            assumption = "到期日未知，暫以周期月均提列"
            warnings.append(f"年度費用「{label(row, str(index + 1))}」到期日未知")
        elif due < as_of:
            provision = remaining
            assumption = "已逾期，剩餘金額視為立即需求"
            if remaining > ZERO:
                warnings.append(f"年度費用「{label(row, str(index + 1))}」已逾期且尚缺款")
        else:
            slots = month_slots(as_of, due)
            provision = remaining / Decimal(slots)
            assumption = f"按剩餘 {slots} 個日曆月提列"
        annual_normalized += normalized
        annual_provision += provision
        if row.get("essential") is True:
            essential_annual_normalized += normalized
        annual_rows.append(
            {
                "name": label(row, str(index + 1)),
                "amount": money_text(amount),
                "funded": money_text(funded),
                "normalized_monthly": money_text(normalized),
                "due_directed_monthly": money_text(provision),
                "due_date": due.isoformat() if due else None,
                "assumption": assumption,
            }
        )
    if total_annual_funded > earmarked:
        warnings.append("年度費用已存金額大於專款合計；請確認 funded_amount 是否真的仍在現金內")

    monthly_requirements = (
        "monthly_income",
        "monthly_expenses",
        "annual_expenses",
        "debts",
        "credit_cards",
    )
    monthly_available = (
        completeness_ok(completeness, *monthly_requirements)
        and not unknown_income
        and not unknown_monthly_expenses
        and not unknown_annual
        and not unknown_debts
        and not unknown_cards
    )
    monthly_surplus: Optional[Decimal] = None
    if monthly_available:
        monthly_surplus = dependable_income - monthly_expenses - debt_minimums - annual_provision
        trace.append(
            "正常月可配置餘額 = 可依賴稅後收入 − 月支出 − 債務最低還款 − 到期導向年度提列"
        )
    else:
        warnings.append("正常月可配置餘額只能顯示已知小計，因收入／支出／年度費用／債務尚未完整")

    necessary_monthly = essential_monthly + debt_minimums + essential_annual_normalized
    necessary_available = completeness_ok(
        completeness, "monthly_expenses", "annual_expenses", "debts", "credit_cards"
    ) and not any((unknown_monthly_expenses, unknown_annual, unknown_debts, unknown_cards))

    noncash_assets = ZERO
    liquid_non_cash = ZERO
    unknown_assets = False
    recurring_asset_income = ZERO
    for index, row in enumerate(arrays["assets"]):
        if not is_active(row):
            continue
        value = parse_money(row.get("value"), f"assets[{index}].value")
        if value is None:
            unknown_assets = True
            warnings.append(f"資產「{label(row, str(index + 1))}」估值未知，已跳過")
            continue
        exit_cost = parse_money(row.get("estimated_exit_cost", ZERO), f"assets[{index}].estimated_exit_cost")
        assert exit_cost is not None
        net_value = max(value - exit_cost, ZERO)
        noncash_assets += net_value
        if row.get("liquidity") in ("immediate", "within_7_days"):
            liquid_non_cash += net_value
        recurring = parse_money(
            row.get("recurring_net_monthly_income"),
            f"assets[{index}].recurring_net_monthly_income",
        )
        if recurring is not None:
            recurring_asset_income += recurring

    total_liabilities = card_debt + debt_balance
    net_worth_available = completeness_ok(
        completeness, "cash", "credit_cards", "debts", "assets"
    ) and not any((unknown_cash, unknown_cards, unknown_debts, unknown_assets))
    net_worth = cash_for_net_worth + noncash_assets - total_liabilities if net_worth_available else None
    liquid_net_worth = cash_available + liquid_non_cash - total_liabilities if net_worth_available else None
    if net_worth_available:
        trace.append("淨值 = 現金 + 非現金資產淨估值 − 卡債 − 其他債務")

    emergency_current = parse_money(emergency.get("current_balance"), "emergency_fund.current_balance")
    emergency_target = parse_money(emergency.get("target_amount"), "emergency_fund.target_amount")
    emergency_months = parse_money(emergency.get("target_months"), "emergency_fund.target_months")
    emergency_basis = None
    if emergency_target is not None:
        emergency_basis = "使用者指定目標"
    elif emergency_months is not None and necessary_available:
        emergency_target = necessary_monthly * emergency_months
        emergency_basis = "必要月支出 × 目標月數"
    emergency_gap = (
        max(emergency_target - emergency_current, ZERO)
        if emergency_target is not None and emergency_current is not None
        else None
    )

    freedom_target = parse_money(
        freedom.get("monthly_expense_target"), "financial_freedom.monthly_expense_target"
    )
    sustainable_income = parse_money(
        freedom.get("sustainable_asset_income"), "financial_freedom.sustainable_asset_income"
    )
    if sustainable_income is None and completeness.get("assets") is True and not unknown_assets:
        sustainable_income = recurring_asset_income
    reliable_noninvestment = parse_money(
        freedom.get("reliable_non_investment_income"),
        "financial_freedom.reliable_non_investment_income",
    )
    investable_assets = parse_money(
        freedom.get("investable_assets"), "financial_freedom.investable_assets"
    )
    withdrawal_rate = parse_money(
        freedom.get("assumed_withdrawal_rate"),
        "financial_freedom.assumed_withdrawal_rate",
    )
    fi_rate = (
        sustainable_income / freedom_target
        if sustainable_income is not None and freedom_target is not None and freedom_target > ZERO
        else None
    )
    total_coverage = (
        (sustainable_income or ZERO) + (reliable_noninvestment or ZERO)
    ) / freedom_target if freedom_target is not None and freedom_target > ZERO and (
        sustainable_income is not None or reliable_noninvestment is not None
    ) else None
    scenario_target_assets = None
    scenario_progress = None
    if freedom_target is not None and withdrawal_rate is not None:
        monthly_gap = max(freedom_target - (reliable_noninvestment or ZERO), ZERO)
        scenario_target_assets = (monthly_gap * Decimal("12")) / withdrawal_rate
        if investable_assets is not None and scenario_target_assets > ZERO:
            scenario_progress = investable_assets / scenario_target_assets
        warnings.append("財務自由目標資產是使用者提領率假設下的情境，不是保證退休日期")

    confidence = "high"
    if blockers:
        confidence = "blocked"
    elif missing_domains or warnings:
        confidence = "preliminary"

    return {
        "profile": {
            "format": FORMAT,
            "as_of": as_of.isoformat(),
            "period": (
                f"截至 {next_income_date.isoformat()} 確定收入前"
                if dependable_next
                else "安全期間尚未確認"
            ),
            "currency": currency,
            "time_zone": profile["time_zone"],
            "jurisdiction": profile.get("jurisdiction", ""),
            "scope": profile.get("scope", "individual"),
        },
        "data_quality": {
            "confidence": confidence,
            "missing_domains": missing_domains,
            "warnings": warnings,
            "blockers": blockers,
        },
        "true_spendable": {
            "available": true_available,
            "cash_available": money_text(cash_available) if not unknown_cash else None,
            "credit_card_debt": money_text(card_debt) if not unknown_cards else None,
            "earmarked_funds": money_text(earmarked) if not unknown_earmarks else None,
            "uncovered_obligations": (
                money_text(uncovered_obligations) if not unknown_obligations else None
            ),
            "living_cost_until_next_income": money_text(living_cost),
            "raw": money_text(raw_spendable),
            "spendable": money_text(spendable),
            "funding_gap": money_text(funding_gap),
        },
        "monthly_cash_flow": {
            "available": monthly_available,
            "dependable_net_income": money_text(dependable_income) if not unknown_income else None,
            "variable_income_scenario": money_text(variable_income) if not unknown_income else None,
            "recurring_expenses": (
                money_text(monthly_expenses) if not unknown_monthly_expenses else None
            ),
            "debt_minimums": (
                money_text(debt_minimums)
                if not unknown_debts and not unknown_cards
                else None
            ),
            "annual_due_directed_provision": (
                money_text(annual_provision) if not unknown_annual else None
            ),
            "surplus_or_gap": money_text(monthly_surplus),
        },
        "annual_expenses": {
            "normalized_monthly_total": (
                money_text(annual_normalized) if not unknown_annual else None
            ),
            "due_directed_monthly_total": (
                money_text(annual_provision) if not unknown_annual else None
            ),
            "items": annual_rows,
        },
        "safety_base": {
            "available": necessary_available,
            "essential_monthly_need": money_text(necessary_monthly) if necessary_available else None,
            "emergency_current": money_text(emergency_current),
            "emergency_target": money_text(emergency_target),
            "emergency_target_basis": emergency_basis,
            "emergency_gap": money_text(emergency_gap),
        },
        "net_worth": {
            "available": net_worth_available,
            "total_assets_known": money_text(cash_for_net_worth + noncash_assets),
            "total_liabilities_known": money_text(total_liabilities),
            "net_worth": money_text(net_worth),
            "liquid_net_worth": money_text(liquid_net_worth),
        },
        "financial_freedom": {
            "monthly_expense_target": money_text(freedom_target),
            "sustainable_asset_income": money_text(sustainable_income),
            "asset_cash_flow_coverage_rate": ratio_text(fi_rate),
            "total_reliable_coverage_rate": ratio_text(total_coverage),
            "scenario_target_assets": money_text(scenario_target_assets),
            "investable_assets": money_text(investable_assets),
            "scenario_progress": ratio_text(scenario_progress),
        },
        "calculation_trace": trace,
    }


def md_money(currency: str, value: Optional[str]) -> str:
    return "無法計算" if value is None else f"{currency} {value}"


def render_markdown(snapshot: Dict[str, Any]) -> str:
    profile = snapshot["profile"]
    quality = snapshot["data_quality"]
    currency = profile["currency"]
    true_spendable = snapshot["true_spendable"]
    monthly = snapshot["monthly_cash_flow"]
    annual = snapshot["annual_expenses"]
    safety = snapshot["safety_base"]
    worth = snapshot["net_worth"]
    freedom = snapshot["financial_freedom"]
    lines = [
        "# 財務清晰快照",
        "",
        f"- 基準日：{profile['as_of']}",
        f"- 期間：{profile['period']}",
        f"- 幣別：{currency}",
        f"- 時區：{profile['time_zone']}",
        f"- 範圍：{profile['scope']}",
        f"- 信心：{quality['confidence']}",
        "",
        "## 下次收入前",
        "",
        f"- 可立即使用現金：{md_money(currency, true_spendable['cash_available'])}",
        f"- 全部卡債：{md_money(currency, true_spendable['credit_card_debt'])}",
        f"- 專款：{md_money(currency, true_spendable['earmarked_funds'])}",
        f"- 未覆蓋近期義務：{md_money(currency, true_spendable['uncovered_obligations'])}",
        f"- 必要生活費：{md_money(currency, true_spendable['living_cost_until_next_income'])}",
        f"- 真正可花原值：{md_money(currency, true_spendable['raw'])}",
        f"- 真正可花：{md_money(currency, true_spendable['spendable'])}",
        f"- 資金缺口：{md_money(currency, true_spendable['funding_gap'])}",
        "",
        "## 正常月現金流",
        "",
        f"- 可依賴稅後收入：{md_money(currency, monthly['dependable_net_income'])}",
        f"- 變動收入情境（不先支撐必要開銷）：{md_money(currency, monthly['variable_income_scenario'])}",
        f"- 每月經常支出：{md_money(currency, monthly['recurring_expenses'])}",
        f"- 債務最低還款：{md_money(currency, monthly['debt_minimums'])}",
        f"- 年度費用到期導向月提列：{md_money(currency, monthly['annual_due_directed_provision'])}",
        f"- 正常月可配置餘額：{md_money(currency, monthly['surplus_or_gap'])}",
        "",
        "## 年度與不定期費用",
        "",
        f"- 正常化月成本：{md_money(currency, annual['normalized_monthly_total'])}",
        f"- 到期導向月提列：{md_money(currency, annual['due_directed_monthly_total'])}",
    ]
    for item in annual["items"]:
        lines.append(
            f"- {item['name']}：月均 {md_money(currency, item['normalized_monthly'])}；"
            f"目前應提 {md_money(currency, item['due_directed_monthly'])}；{item['assumption']}"
        )
    lines.extend(
        [
            "",
            "## 安全底座與淨值",
            "",
            f"- 必要月需求：{md_money(currency, safety['essential_monthly_need'])}",
            f"- 合格預備金：{md_money(currency, safety['emergency_current'])}",
            f"- 預備金目標：{md_money(currency, safety['emergency_target'])}",
            f"- 預備金缺口：{md_money(currency, safety['emergency_gap'])}",
            f"- 淨值：{md_money(currency, worth['net_worth'])}",
            f"- 流動淨值：{md_money(currency, worth['liquid_net_worth'])}",
            "",
            "## 財務自由情境",
            "",
            f"- 目標月支出：{md_money(currency, freedom['monthly_expense_target'])}",
            f"- 可持續資產月現金流：{md_money(currency, freedom['sustainable_asset_income'])}",
            f"- 資產現金流覆蓋率：{freedom['asset_cash_flow_coverage_rate'] or '無法計算'}",
            f"- 假設下目標資產：{md_money(currency, freedom['scenario_target_assets'])}",
            "",
            "## 資料品質與警示",
            "",
        ]
    )
    if quality["blockers"]:
        lines.extend(f"- 阻斷：{item}" for item in quality["blockers"])
    if quality["warnings"]:
        lines.extend(f"- 警示：{item}" for item in quality["warnings"])
    if not quality["blockers"] and not quality["warnings"]:
        lines.append("- 未發現資料完整性警示。")
    lines.extend(["", "## 計算軌跡", ""])
    if snapshot["calculation_trace"]:
        lines.extend(f"- {item}" for item in snapshot["calculation_trace"])
    else:
        lines.append("- 尚無足夠資料產生完整算式。")
    lines.extend(
        [
            "",
            "> 此報告是教育性、唯讀的情境試算。法律、稅務、催收或金融產品規則請依所在地當期官方資料與合格專業意見確認。",
            "",
        ]
    )
    return "\n".join(lines)


def render_json(snapshot: Dict[str, Any]) -> str:
    return json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    profile_path = Path(args.profile).expanduser()
    try:
        profile = load_profile(profile_path)
        validated = validate_profile(profile)
        if args.validate_only:
            output = f"Profile is valid: {FORMAT}\n"
        else:
            snapshot = calculate_snapshot(profile, validated)
            output = render_json(snapshot) if args.output_format == "json" else render_markdown(snapshot)
        if args.output:
            Path(args.output).expanduser().write_text(output, encoding="utf-8")
        else:
            sys.stdout.write(output)
        return 0
    except (ProfileError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

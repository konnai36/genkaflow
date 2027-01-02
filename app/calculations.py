"""Management-accounting calculations in integer yen; no floating currency inputs."""

from decimal import Decimal, ROUND_HALF_UP

COST_FIELDS = ("material", "packaging", "labor", "overhead", "outsourcing")


def rate(amount, base):
    if not base:
        return None
    return round(float(Decimal(amount) / Decimal(base) * 100), 2)


def profit_totals(total, fixed_sga, interest):
    """Apply the same management P&L rules to actuals and hypothetical scenarios."""
    total.update(fixed_sga=fixed_sga, interest=interest)
    total["operating_profit"] = total["contribution"] - fixed_sga
    total["pretax_estimate"] = total["operating_profit"] - interest
    total["contribution_rate"] = rate(total["contribution"], total["sales"])
    total["profit_rate"] = rate(total["pretax_estimate"], total["sales"])
    total["break_even"] = None
    if total["sales"] > 0 and total["contribution"] > 0:
        total["break_even"] = int(
            (Decimal(fixed_sga) * total["sales"] / total["contribution"]).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
    return total


def change(value, percent):
    """Percentage changes use whole units/yen with half-up rounding."""
    return int(
        (Decimal(value) * (100 + percent) / 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )


def simulate_report(
    report,
    code="",
    price_change=0,
    quantity_change=0,
    cost_change=0,
    variable_change=0,
    fixed_change=0,
    interest_change=0,
):
    """No database writes. Product changes only affect the selected product; period costs affect the company."""
    scenario_rows = []
    for r in report["rows"]:
        applies = not code or r["code"] == code
        qty = change(r["sold"], quantity_change) if applies else r["sold"]
        price = change(r["price"], price_change) if applies else r["price"]
        unit = change(r["unit_cost"], cost_change) if applies else r["unit_cost"]
        var_unit = (
            change(r["variable_sales"], variable_change)
            if applies
            else r["variable_sales"]
        )
        sales, cost, var_cost = qty * price, qty * unit, qty * var_unit
        contribution = sales - cost - var_cost
        scenario_rows.append(
            {
                "code": r["code"],
                "name": r["name"],
                "sold": qty,
                "price": price,
                "unit_cost": unit,
                "variable_sales": var_unit,
                "sales": sales,
                "cost": cost,
                "variable_sales_total": var_cost,
                "contribution": contribution,
                "base_contribution": r["contribution"],
                "contribution_rate": rate(contribution, sales),
                "segment": r.get("segment"),
                "segment_name": r.get("segment_name"),
                "contribution_delta": contribution - r["contribution"],
                "supply_shortfall": max(0, qty - r["opening_qty"] - r["produced"] - r.get("adjustment", 0)),
            }
        )
    total = {
        k: sum(r[k] for r in scenario_rows)
        for k in ("sold", "sales", "cost", "variable_sales_total", "contribution")
    }
    base = report["totals"]
    profit_totals(
        total,
        change(base["fixed_sga"], fixed_change),
        change(base["interest"], interest_change),
    )
    return simulation_result(report["period"], code, scenario_rows, base, total)


def simulate_year(reports, year, **conditions):
    monthly = [simulate_report(report, **conditions) for report in reports]
    fields = ("sold", "sales", "cost", "variable_sales_total", "contribution", "fixed_sga", "interest")
    totals = []
    for key in ("base", "scenario"):
        total = {field: sum(result[key][field] for result in monthly) for field in fields}
        totals.append(profit_totals(total, total["fixed_sga"], total["interest"]))

    source_rows = [row for result in monthly for row in result["rows"]]
    products = {}
    for row in source_rows:
        product = products.setdefault(row["code"], {"code": row["code"], "name": row["name"]})
        for key in ("sold", "sales", "contribution", "base_contribution", "supply_shortfall"):
            product[key] = product.get(key, 0) + row[key]
    for product in products.values():
        product["contribution_rate"] = rate(product["contribution"], product["sales"])
        product["contribution_delta"] = product["contribution"] - product["base_contribution"]

    return {
        **simulation_result(str(year), conditions.get("code", ""), list(products.values()),
                            *totals, segment_rows=source_rows),
        "included_months": [report["period"] for report in reports],
    }


def simulation_result(period, code, scenario_rows, base, total, segment_rows=None):
    keys = (
        "sold",
        "sales",
        "cost",
        "variable_sales_total",
        "contribution",
        "fixed_sga",
        "interest",
        "operating_profit",
        "pretax_estimate",
        "contribution_rate",
        "profit_rate",
        "break_even",
    )
    deltas = {
        k: None if total[k] is None or base[k] is None else round(total[k] - base[k], 2)
        for k in keys
    }
    groups = {}
    for row in scenario_rows if segment_rows is None else segment_rows:
        segment = row["segment"]
        group = groups.setdefault(segment, {
            "code": segment,
            "name": row["segment_name"] or segment,
            "contribution": 0,
            "base_contribution": 0,
        })
        group["contribution"] += row["contribution"]
        group["base_contribution"] += row["base_contribution"]
    for grouping in (scenario_rows, groups.values()):
        positive_total = sum(max(0, row["contribution"]) for row in grouping)
        for row in grouping:
            amount = row["contribution"]
            row["positive_share"] = rate(amount, positive_total) if amount >= 0 else None
    cost_breakdown = [
        {"key": key, "amount": total[key]}
        for key in ("cost", "variable_sales_total", "fixed_sga", "interest")
    ]
    cost_total = sum(item["amount"] for item in cost_breakdown)
    for item in cost_breakdown:
        item["share"] = rate(item["amount"], cost_total)
    return {
        "segments": list(groups.values()),
        "cost_breakdown": cost_breakdown,
        "sales_percent": {key: rate(total[key], total["sales"]) for key in keys
                          if key not in {"sold", "contribution_rate", "profit_rate"} and total[key] is not None},
        "period": period,
        "code": code,
        "base": {k: base[k] for k in keys},
        "scenario": total,
        "delta": deltas,
        "rows": scenario_rows,
    }


def period_sequence(period, months):
    year, month = map(int, period.split("-"))
    end = year * 12 + month - 1
    return [f"{n // 12:04d}-{n % 12 + 1:02d}" for n in range(end - months + 1, end + 1)]


def trend_report(products, entries, expenses, periods):
    """Unknown activity and unentered expenses remain null, not zero."""
    expense_map = {e["period"]: e for e in expenses}
    out = []
    for p in periods:
        report = calculate(products, entries, expense_map.get(p), p)
        t = report["totals"]
        has_activity = bool(report["rows"])
        complete = has_activity and report["expense_entered"]
        row = {
            "period": p,
            "has_activity": has_activity,
            "expense_entered": report["expense_entered"],
        }
        for k in (
            "sales",
            "cost",
            "variable_sales_total",
            "contribution",
            "sold",
            "produced",
            "contribution_rate",
        ):
            row[k] = t[k] if has_activity else None
        for k in ("fixed_sga", "interest"):
            row[k] = t[k] if report["expense_entered"] else None
        for k in ("operating_profit", "pretax_estimate", "profit_rate", "break_even"):
            row[k] = t[k] if complete else None
        out.append(row)
    return out


def calculate(products, entries, expense, period, adjustments=()):
    """Cost records are monthly management standard rates, not inventory book values."""
    by_code = {p["code"]: p for p in products}
    previous = {p["code"]: p["opening_qty"] for p in products}
    current = {}
    for r in sorted(entries, key=lambda r: (r["period"], r["code"])):
        if r["period"] < period:
            previous[r["code"]] += r["produced"] - r["sold"]
        elif r["period"] == period:
            current[r["code"]] = r
    month_adjustments = {}
    for entry in adjustments:
        if entry["period"] < period:
            previous[entry["code"]] += entry["delta"]
        elif entry["period"] == period:
            month_adjustments[entry["code"]] = entry["delta"]
    rows = []
    for code, p in by_code.items():
        r = current.get(code)
        if not r:
            continue
        unit_cost = sum(r[f] for f in COST_FIELDS)
        sales = r["sold"] * r["price"]
        cost = r["sold"] * unit_cost
        sale_cost = r["sold"] * r["variable_sales"]
        contribution = sales - cost - sale_cost
        rows.append(
            {
                **r,
                "name": p["name"],
                "opening_qty": previous[code],
                "adjustment": month_adjustments.get(code, 0),
                "closing_qty": previous[code] + r["produced"] - r["sold"]
                + month_adjustments.get(code, 0),
                "unit_cost": unit_cost,
                "sales": sales,
                "cost": cost,
                "manufacturing_cost": r["produced"] * unit_cost,
                "variable_sales_total": sale_cost,
                "contribution": contribution,
                "contribution_rate": rate(contribution, sales),
            }
        )
    total = {
        key: sum(r[key] for r in rows)
        for key in [
            "sales",
            "cost",
            "manufacturing_cost",
            "variable_sales_total",
            "contribution",
            "produced",
            "sold",
        ]
    }
    expense = expense or {"fixed_sga": 0, "interest": 0}
    profit_totals(total, expense["fixed_sga"], expense["interest"])
    # Fixed overhead allocation is only a secondary view, not a discontinuation criterion.
    allocated = 0
    burden = total["fixed_sga"] + total["interest"]
    for idx, r in enumerate(rows):
        if total["sold"] > 0:
            # Cumulative integer allocation reconciles exactly to company expense.
            cumulative_qty = sum(x["sold"] for x in rows[: idx + 1])
            cumulative_alloc = int(Decimal(burden) * cumulative_qty / total["sold"])
            r["allocated_fixed"] = cumulative_alloc - allocated
            allocated = cumulative_alloc
            r["allocated_profit"] = r["contribution"] - r["allocated_fixed"]
            r["allocated_profit_rate"] = rate(r["allocated_profit"], r["sales"])
        else:
            r.update(
                allocated_fixed=None, allocated_profit=None, allocated_profit_rate=None
            )
    total["unallocated_fixed"] = burden - allocated
    inventory = [
        {
            "code": p["code"],
            "name": p["name"],
            "opening_qty": previous[p["code"]],
            "adjustment": month_adjustments.get(p["code"], 0),
            "closing_qty": previous[p["code"]]
            + current.get(p["code"], {}).get("produced", 0)
            - current.get(p["code"], {}).get("sold", 0)
            + month_adjustments.get(p["code"], 0),
        }
        for p in products
    ]
    return {
        "period": period,
        "rows": rows,
        "totals": total,
        "inventory": inventory,
        "expense_entered": expense.get("period") is not None,
    }


def inventory_check(db, code):
    p = db.one("SELECT * FROM products WHERE code=?", (code,))
    if not p:
        return None
    qty = p["opening_qty"]
    movements = db.all(
        """SELECT period, SUM(delta) AS delta FROM (
            SELECT period, produced - sold AS delta FROM monthly WHERE code=?
            UNION ALL SELECT period, delta FROM inventory_adjustments WHERE code=?
        ) AS movements GROUP BY period ORDER BY period""",
        (code, code),
    )
    for r in movements:
        qty += r["delta"]
        if qty < 0:
            return r["period"]
    return None


def fiscal(period, closing):
    year, month = map(int, period.split("-"))
    return year + int(month > closing), (month - closing - 1) % 12 // 3 + 1


def history(monthly, actuals, closing, warning):
    from collections import defaultdict

    groups = defaultdict(list)
    for row in monthly:
        t = groups[row["period"]]
        t.append(row)
    facts = []
    for period, rows in groups.items():
        sales = sum(r["sold"] * r["price"] for r in rows)
        variable = sum(
            r["sold"] * (sum(r[k] for k in COST_FIELDS) + r["variable_sales"])
            for r in rows
        )
        facts.append(
            dict(
                period=period,
                months=1,
                sales=sales,
                variable=variable,
                fixed=rows[0]["fixed_sga"],
                source="商品月次",
            )
        )
    facts.extend(actuals)
    buckets = defaultdict(list)
    for r in facts:
        year, q = fiscal(r["period"], closing)
        buckets[(year, 0)].append(r)
        if r["months"] <= 3:
            buckets[(year, q)].append(r)

    def summary(rows, n):
        count = sum(r["months"] for r in rows)
        result = dict(
            coverage=count, expected=n, sources=sorted({r["source"] for r in rows})
        )
        if count != n:
            return result
        sales = sum(r["sales"] for r in rows)
        variable = sum(r["variable"] for r in rows)
        margin = sales - variable
        result.update(
            sales=sales,
            variable=variable,
            contribution=margin,
            contribution_rate=rate(margin, sales),
        )
        if all(r["fixed"] is not None for r in rows):
            fixed = sum(r["fixed"] for r in rows)
            total = profit_totals(dict(sales=sales, contribution=margin), fixed, 0)
            bep = total["break_even"]
            result.update(
                fixed=fixed,
                operating_profit=margin - fixed,
                break_even=bep,
                safety=rate(sales - bep, sales) if bep is not None else None,
            )
        return result

    out = []
    if buckets:
        for y in range(min(buckets)[0], max(buckets)[0] + 1):
            for q in range(5):
                out.append(
                    dict(year=y, quarter=q, **summary(buckets[y, q], 3 if q else 12))
                )
    months = []
    previous = None
    for r in sorted(facts, key=lambda r: r["period"]):
        if r["months"] != 1:
            continue
        delta = None
        if previous and previous["period"] == period_sequence(r["period"], 2)[0]:
            delta = rate(r["sales"] - previous["sales"], previous["sales"])
        metrics = summary([r], 1)
        alerts = []
        if delta is not None and abs(delta) >= warning:
            alerts.append("売上減少" if delta < 0 else "売上増加")
        if metrics.get("safety") is not None and metrics["safety"] <= warning:
            alerts.append("分岐点注意")
        if metrics["contribution"] <= 0:
            alerts.append("限界利益非正")
        if delta is not None and months:
            current = metrics["contribution_rate"]
            last = months[-1]["contribution_rate"]
            if current is not None and last is not None and last - current >= warning:
                alerts.append("限界利益率低下")
        months.append(
            dict(
                period=r["period"],
                change=delta,
                warning=bool(alerts),
                alerts=alerts,
                **metrics,
            )
        )
        previous = r
    return dict(series=out, monthly=months)


def allocation(rows, fixed, direct, basis):
    """Direct costs are a subset of fixed. Distribute remaining yen cumulatively."""
    totals = {}
    for r in rows:
        key = r["segment"] or "未分類"
        t = totals.setdefault(key, dict(segment=key, sales=0, sold=0, margin=0))
        t["sold"] += r["sold"]
        t["sales"] += r["sold"] * r["price"]
        t["margin"] += r["sold"] * (
            r["price"] - sum(r[k] for k in COST_FIELDS) - r["variable_sales"]
        )
    if set(direct) - totals.keys() or sum(direct.values()) > fixed:
        raise ValueError("固有費は対象事業に限り、固定費総額以内で設定してください")
    common = fixed - sum(direct.values())
    weight = sum(t[basis] for t in totals.values())
    if common and not weight:
        raise ValueError("配賦基準の合計がゼロです")
    running = allocated = 0
    for key, t in sorted(totals.items()):
        running += t[basis]
        target = common * running // (weight or 1)
        before = t["margin"] - direct.get(key, 0)
        t.update(
            before=before, common=target - allocated, after=before - target + allocated
        )
        allocated = target
    return list(totals.values())


def forecast(a):
    scenarios = {}
    for label, uplift in [
        ("見送り", None),
        ("悲観", a.low),
        ("標準", a.base),
        ("楽観", a.high),
    ]:
        invest = uplift is not None
        initial = a.capital if invest else 0
        cash = a.cash - initial
        minimum = cash
        payback = None
        years = []
        quantity = a.quantity
        for y in range(1, a.years + 1):
            if y > 1:
                quantity = change(quantity, a.growth)
            volume = change(quantity, uplift) if invest and y >= a.launch else quantity
            sales = volume * a.price
            research = a.research if invest and y <= a.duration else 0
            profit = (
                sales
                - volume * a.material
                - a.payroll
                - a.maintenance
                - a.other
                - research
            )
            cash += profit - a.repayment
            minimum = min(minimum, cash)
            difference = (
                cash - scenarios["見送り"]["years"][y - 1]["cash"] if invest else 0
            )
            if (
                invest
                and payback is None
                and difference >= 0
                and (initial or a.research)
                and y >= a.duration
            ):
                payback = y
            years.append(
                dict(
                    year=a.start + y - 1,
                    sales=sales,
                    profit=profit,
                    cash=cash,
                    short=cash < a.reserve,
                    difference=difference,
                )
            )
        scenarios[label] = dict(
            years=years,
            payback=payback,
            minimum=minimum,
            short=minimum < a.reserve,
            over=initial + (a.research * a.duration if invest else 0) > a.budget,
            available=max(
                0,
                min(
                    a.budget - (a.research * a.duration if invest else 0),
                    minimum + initial - a.reserve,
                ),
            ),
        )
    return scenarios


def factors(rows):
    """Exact quantity/price/unit-cost bridge for adjacent observations only."""
    result = []
    previous = {}
    for r in rows:
        old = previous.get(r["code"])
        previous[r["code"]] = r
        if not old or old["period"] != period_sequence(r["period"], 2)[0]:
            continue

        def unit(row):
            return sum(row[k] for k in COST_FIELDS) + row["variable_sales"]

        price = (r["price"] - old["price"]) * r["sold"]
        volume = (r["sold"] - old["sold"]) * old["price"]
        cost = old["sold"] * unit(old) - r["sold"] * unit(r)
        comparable = bool(old["mapped"] and old["mapped"] == r["mapped"])
        result.append(
            dict(
                period=r["period"],
                code=r["code"],
                segment=r["name"],
                mapped=r["mapped"] if comparable else None,
                price=price,
                volume=volume,
                cost=cost,
                sales=price + volume,
                margin=price + volume + cost,
            )
        )
    return result

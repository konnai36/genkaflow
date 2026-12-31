"""Management-accounting calculations in integer yen; no floating currency inputs."""
from decimal import Decimal, ROUND_HALF_UP

COST_FIELDS = ("material", "packaging", "labor", "overhead", "outsourcing")

def rate(amount, base):
    if not base:
        return None
    return round(float(Decimal(amount) / Decimal(base) * 100), 2)

def calculate(products, entries, expense, period):
    """Cost records are monthly management standard rates, not inventory book values."""
    by_code = {p["code"]: p for p in products}
    previous = {p["code"]: p["opening_qty"] for p in products}
    current = {}
    for r in sorted(entries, key=lambda r: (r["period"], r["code"])):
        if r["period"] < period:
            previous[r["code"]] += r["produced"] - r["sold"]
        elif r["period"] == period:
            current[r["code"]] = r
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
        rows.append({
            **r, "name": p["name"], "opening_qty": previous[code],
            "closing_qty": previous[code] + r["produced"] - r["sold"],
            "unit_cost": unit_cost, "sales": sales, "cost": cost, "manufacturing_cost": r["produced"] * unit_cost,
            "variable_sales_total": sale_cost, "contribution": contribution,
            "contribution_rate": rate(contribution, sales),
        })
    total = {key: sum(r[key] for r in rows) for key in [
        "sales","cost","manufacturing_cost","variable_sales_total","contribution","produced","sold"]}
    expense = expense or {"fixed_sga": 0, "interest": 0}
    total.update(fixed_sga=expense["fixed_sga"], interest=expense["interest"])
    total["operating_profit"] = total["contribution"] - total["fixed_sga"]
    total["pretax_estimate"] = total["operating_profit"] - total["interest"]
    total["contribution_rate"] = rate(total["contribution"], total["sales"])
    total["profit_rate"] = rate(total["pretax_estimate"], total["sales"])
    total["break_even"] = None
    if total["sales"] > 0 and total["contribution"] > 0:
        total["break_even"] = int((Decimal(total["fixed_sga"]) * total["sales"] / total["contribution"]).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    # Fixed overhead allocation is only a secondary view, not a discontinuation criterion.
    allocated = 0
    burden = total["fixed_sga"] + total["interest"]
    for idx, r in enumerate(rows):
        if total["sold"] > 0:
            # Cumulative integer allocation reconciles exactly to company expense.
            cumulative_qty = sum(x["sold"] for x in rows[:idx+1])
            cumulative_alloc = int(Decimal(burden)*cumulative_qty/total["sold"])
            r["allocated_fixed"] = cumulative_alloc-allocated
            allocated = cumulative_alloc
            r["allocated_profit"] = r["contribution"]-r["allocated_fixed"]
            r["allocated_profit_rate"] = rate(r["allocated_profit"], r["sales"])
        else:
            r.update(allocated_fixed=None, allocated_profit=None, allocated_profit_rate=None)
    total["unallocated_fixed"] = burden-allocated
    inventory = [{"code":p["code"],"name":p["name"],"opening_qty":previous[p["code"]],
                  "closing_qty":previous[p["code"]]+current.get(p["code"],{}).get("produced",0)-current.get(p["code"],{}).get("sold",0)}
                 for p in products]
    return {"period":period, "rows":rows, "totals":total, "inventory":inventory,
            "expense_entered":expense.get("period") is not None}

def inventory_check(db, code):
    p = db.one("SELECT * FROM products WHERE code=?", (code,))
    if not p: return None
    qty = p["opening_qty"]
    for r in db.all("SELECT * FROM monthly WHERE code=? ORDER BY period", (code,)):
        qty += r["produced"]-r["sold"]
        if qty < 0:
            return r["period"]
    return None

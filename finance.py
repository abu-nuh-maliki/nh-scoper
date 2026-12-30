"""Scenario economics in AED. Values exclude recoverable taxes."""
from decimal import Decimal as D, ROUND_CEILING
VOLUMES = [50,100,250,500,1000,2500]
def money(x):
    v = D(str(x))
    if not v.is_finite() or v < 0:
        raise ValueError("Expected non-negative finite amount")
    return v

def finance(s, target):
    def total(keys):
        return sum(money(s[k]) for k in keys.split())
    if type(s["order"]) is not int or s["order"]<=0:
        raise ValueError("Positive integer order required")
    price = money(s["price"])
    if not price:
        raise ValueError("Zero revenue")
    landed = total("factory packaging freight duty tax")
    margin = price-landed
    contribution = margin-total("storage delivery commission payment acquisition returns")
    fixed = money(s["fixed"])
    launch = total("setup registration working") + landed*money(s["order"])
    def needed(amount):
        if contribution>0:
            return int(((fixed+amount)/contribution).to_integral_value(rounding=ROUND_CEILING))
    rows = []
    for n in VOLUMES:
        profit = contribution*n-fixed
        rows.append(dict(units=n,revenue=n*price,profit=profit,
                         payback_months=round(launch/profit,2) if profit>0 else None))
    return dict(landed=landed,gross_pct=round(100*margin/price,2),contribution=contribution,
                contribution_pct=round(100*contribution/price,2),capital=launch,
                break_even=needed(0),target_units=needed(money(target)) if target is not None else None,rows=rows)

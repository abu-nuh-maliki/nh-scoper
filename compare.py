from finance import money

UNITS={"l":("ml",1000),"ml":("ml",1),"kg":("g",1000),"g":("g",1),"each":("each",1),"use":("use",1)}

def normalise(o):
    unit,factor=UNITS[o["unit"].lower()]
    qty=money(o["quantity"])*factor
    rate=1 if o["currency"].upper()=="AED" else money(o["aed_rate"])
    if not rate or not qty: raise ValueError("Missing conversion")
    price=money(o["price"])*rate
    return dict(o,aed=round(price,2),base_unit=unit,aed_per_unit=round(price/qty,6))

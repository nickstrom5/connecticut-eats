"""Tests for the license that stands for a place (official.standing): a bakery license never hides the same business's liquor permit, and
a neighbor's permit is never borrowed.
Run: ../.venv/bin/python test_licenses.py   (exits 1 on any failure)

DCP's bakery license (BAK) and liquor permits often carry one trade name at one address. A listing gets one license, and between equal
names the name match took either: in the November 2026 build 42 places that hold both, breweries among them, showed "Bakery".
The trade names and addresses are DCP's public records; the license numbers are made up.
"""
import itertools, json, os, re, sys

import pandas as pd

import official
from common import GENERIC, _stems, norm_name
from official import KIND, STANDS, same_trade_name, standing, street_key

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
fails, ran = [], 0


def check(name, got, want):
    global ran
    ran += 1
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


def telling_in(places):
    """What connecticut.py's distinct() leaves of a name, given the towns and villages: no food word, no place name, no casino or mall word."""
    words = set("MOHEGAN SUN FOXWOODS CASINO RISTORANTE RESTAURANTE CUCINA BISTRO CANTINA TRAVEL PLAZA MALL CENTER COMMONS VILLAGE MILL MARKETPLACE".split())
    words |= {w for t in places for w in norm_name(t).split()}
    words |= {w[:-1] for w in words if len(w) > 3 and w.endswith("S")}
    return lambda k: {w for w in _stems(k) - GENERIC - words if len(w) >= 3}


telling = telling_in("Simsbury Manchester Westport Plainville Prospect Stamford Guilford".split())

# ---- one business or two tenants of one address
SAME = [("NEW PARK BREWING", "New Park Brewing"), ("SILVER SANDS APIZZA", "SILVER SANDS PIZZA"), ("BARNDOOR RESTAURANT", "BARN DOOR"),
        ("VILLAGE PIZZA", "VILLAGE PIZZA & GRILLE"), ("GLENVILLE PIZZA RESTAURANT, LLC", "GLENVILLE PIZZERIA"), ("LEOS LLC", "LEO'S RESTAURANT"),
        ("ILLIANO'S RISTORANTE & PIZZERIA", "ILLIANO'S"), ("PIZZA MIA RESTAURANT", "PIZZA MIA OF MANCHESTER"), ("ANTONIOS RESTAURANT", "ANTONIO RESTAURANT"),
        ("FIRST & LAST TAVERN", "FIRST & LAST TAVERN OF PLAINVILLE"), ("COMMUNITY TABLE RESTAURANT AN BAR", "COMMUNITY TABLE RESTAURANT"),
        ("Pizza Dough LLC/Angelinas Trattoria", "ANGELINA'S"), ("Tony’s pizza", "TONYS PIZZA"), ("Duchess Diner", "DUCHESS DINER (THE)"),
        ("Frank Pepe's", "Frank Pepe Pizzeria Napoletana"), ("FRANK PEPE'S OF WESTPORT", "Frank Pepe Pizzeria Napoletana")]
TWO = [("GIOVANNIS COUNTRY MARKET & MEAT MARKET", "LAROCCA'S COUNTRY MARKET"), ("Lyfe Cafe", "PIZZA LYFE"), ("SIMSBURY BAKERY", "SIMSBURY PIZZA"),
       ("MAIN STREET CAFE", "MAIN STREET PIZZA"), ("AUNTIE ANNES WESTFARMS", "NORDSTROM WESTFARMS"), ("STARBUCKS HILTON STAMFORD", "HILTON STAMFORD"),
       ("HILTON STAMFORD", "MORTON'S HILTON STAMFORD"), ("KRISPY KREME MOHEGAN SUN", "MOHEGAN SUN"), ("JOE'S BAR / GRILL", "SAM'S BAR / GRILL"),
       ("GRILL", "SAM'S GRILL"), ("", "SAM'S GRILL"), (None, "SAM'S GRILL"), ("LLC", "INC")]
for a, b in SAME:
    check(f"one business: {a} | {b}", (same_trade_name(a, b, telling), same_trade_name(b, a, telling)), (True, True))
for a, b in TWO:
    check(f"two tenants: {a} | {b}", (same_trade_name(a, b, telling), same_trade_name(b, a, telling)), (False, False))


# ---- which license stands
def table(*rows):
    """(license, trade name[, number and street[, more]]) -> a license table as official.load() makes it."""
    out = []
    for lic, name, *rest in rows:
        num, st = street_key(rest[0] if rest else "485 New Park Ave")
        more = rest[1] if len(rest) > 1 else {}
        out.append({"jur": "dcp", "lic": lic, "name": name, "kind": KIND.get(lic.split(".")[0], "food"), "active": True, "town": "West Hartford",
                    "num": num, "street": st, "since": "2024-01-15", **more})
    return pd.DataFrame(out)


def stands(rows, listing, matched=0, next_door=None):
    F = table(*rows)
    j = standing(F, [matched], [listing], telling, {0: next_door} if next_door else None)[0]
    return F.lic.iat[int(j)] if j == j else None


NP = "NEW PARK BREWING"
brewery = [("BAK.1", NP), ("LIR.2", NP), ("LMB.3", NP), ("LMW.4", NP)]
for order in itertools.permutations(brewery):   # whatever order the records come in, and whichever of them the name match took
    for m in range(4):
        check(f"a brewery with a restaurant permit, {[r[0] for r in order]} matched to {order[m][0]}", stands(order, "New Park Brewing", m), "LIR.2")
check("a bakery license alone stays", stands([("BAK.1", "TWO FAT CATS")], "Two Fat Cats"), "BAK.1")
check("the permit next to it under another name isn't borrowed",
      stands([("BAK.1", "GIOVANNIS COUNTRY MARKET & MEAT MARKET"), ("LCT.2", "LAROCCA'S COUNTRY MARKET")], "Giovanni's Country Market"), "BAK.1")
check("a restaurant with the bakery license of a brewery's name keeps only its own", stands([("BAK.1", "THE BAGEL PLACE"), *brewery[1:]], "The Bagel Place"), "BAK.1")
check("the listing's own name settles two spellings",
      stands([("BAK.1", "BISHOPS ORCHARDS DBA"), ("LCR.2", "BISHOP'S ORCHARDS WINERY")], "Bishop's Orchards Winery"), "LCR.2")
check("the two licenses' shared name settles it when the listing goes by another",
      stands([("BAK.1", "FAMILIA BLEECKER STREET PIZZA"), ("LIR.2", "FAMILIA BLEECKER STREET PIZZA")], "Lions Bleecker Street Pizza"), "LIR.2")
check("the same name at another address isn't this place", stands([("BAK.1", NP), ("LIR.2", NP, "12 Main St")], "New Park Brewing"), "BAK.1")
check("the same address in another town isn't this place", stands([("BAK.1", NP), ("LIR.2", NP, "485 New Park Ave", {"town": "Newington"})], "New Park Brewing"), "BAK.1")
check("a lapsed permit doesn't stand", stands([("BAK.1", NP), ("LIR.2", NP, "485 New Park Ave", {"active": False})], "New Park Brewing"), "BAK.1")
check("a casino's umbrella permit never stands", stands([("BAK.1", "MOHEGAN SUN"), ("LCN.2", "MOHEGAN SUN")], "Mohegan Sun"), "BAK.1")
check("of two permits of one kind, the newest", stands([("BAK.1", NP), ("LIR.2", NP), ("LIR.3", NP, "485 New Park Ave", {"since": "2025-06-01"})], "New Park Brewing"), "LIR.3")
check("to serve on the premises before to cater", stands([("BAK.1", NP), ("LCT.2", NP), ("LRC.3", NP), ("LCA.4", NP)], "New Park Brewing", 1), "LCA.4")
check("no bakery license, nothing to settle here", stands([("LMB.1", NP), ("LIR.2", NP)], "New Park Brewing"), "LMB.1")
check("Hartford's food license stays", stands([("HFD-1", NP, "485 New Park Ave", {"jur": "hfd"}), ("BAK.2", NP), ("LIR.3", NP)], "New Park Brewing"), "HFD-1")
check("a place without a license stays without", stands(brewery, "New Park Brewing", float("nan")), None)
diner = [("BAK.1", "DUCHESS DINER OF STRATFOR", "1000 Stratford Ave"), ("LRW.2", "DUCHESS DINER (THE)", "960 Stratford Ave")]
check("a second license under the next street number", stands(diner, "Duchess Diner", 0, [1]), "LRW.2")
check("... only when the match found it", stands(diner, "Duchess Diner"), "BAK.1")
check("a neighbor's permit next door", stands([("BAK.1", "LYFE CAFE", "793 Post Rd E"), ("LIR.2", "PIZZA LYFE", "833 Post Rd E")], "Lyfe Cafe", 0, [1]), "BAK.1")
check("every kind of liquor permit has its place in STANDS", sorted(set(KIND) - set(STANDS)), ["BAK", "LCN"])
check("no kind twice", len(STANDS), len(set(STANDS)))

# ---- the builder uses it: once every license row has joined the listings, before anything reads the license
src = open(f"{HERE}/connecticut.py").read()
spots = [src.find(s) for s in ("same_lic.add(ai); second.setdefault(j, []).append(int(r.off))", "o = pd.concat([o, A], ignore_index=True)",
                               'o["off"] = official.standing(F, o.off, o.name, distinct, second)', "lic_cred = o.off.map(", 'o["lic_kind"] = o.off.map(')]
check("connecticut.py calls official.standing in its place", -1 not in spots and spots == sorted(spots), True)


# ---- the data it built, held against DCP's own file: no place is told by a bakery license while the same business has a liquor permit
def holding_both(d, lic):
    """The places on the state's list whose business has a bakery license and a liquor permit in force on the data's date, by DCP's file:
    [(place, the permit's trade name, its kind)]. Looked for on the same street, in the same town or zip code (DCP's file has typos in
    both): at the same number under the listing's name or the bakery license's, or within 50 numbers under the listing's name."""
    tell = telling_in([*d["cities"], *d["villages"]])
    on = {}   # (street, town or zip code) -> the licenses there: number, type, trade name, kind
    for r in lic[lic.issuedate.str[:10] <= d["generated"]].itertuples():
        num, st = street_key(r.address)
        for area in {r.zip[:5], r.city.strip().upper()} if st else ():
            on.setdefault((st, area), set()).add((int(num), r.credentialtype, r.dba, r.credential))
    out = []
    for p in d["places"]:
        num, st = street_key(p.get("a"))
        if p.get("j") != 1 or not st:
            continue
        areas = [p.get("z"), d["cities"][p["c"]].upper()] + ([d["villages"][p["vi"]].upper()] if p.get("vi") is not None else [])
        near = set().union(*(on.get((st, area), ()) for area in areas))
        bakery = [name for n, t, name, _ in near if t == "BAK" and n == int(num)]
        told = p.get("lk") == "Bakery"
        own = [n for n in bakery if same_trade_name(n, p["n"], tell)] or (bakery if told and len(bakery) == 1 else [])
        permits = sorted((abs(n - int(num)), name, kind) for n, t, name, kind in near if t != "BAK" and abs(n - int(num)) <= 50
                         and any(same_trade_name(name, x, tell) for x in [p["n"]] + (own if n == int(num) else [])))
        if permits and (own or told):
            out.append((p, *permits[0][1:]))
    return out


def seen(listing, *rows, lk="Bakery"):
    """Does that see a listing (name, address, zip code) told as `lk`, given DCP's rows (type, trade name, address, city, zip code[, issued])?"""
    d = {"generated": "2026-11-10", "cities": ["Plainfield", "Stratford", "Westport"], "villages": ["Moosup"],
         "places": [{"n": listing[0], "a": listing[1], "z": listing[2], "c": 0, "vi": 0, "j": 1, "lk": lk}]}
    lic = pd.DataFrame([{"credentialtype": t, "credential": t, "dba": n, "address": a, "city": c, "zip": z, "issuedate": (s or ["2024-02-23"])[0]}
                        for t, n, a, c, z, *s in rows])
    return [p["n"] for p, *_ in holding_both(d, lic) if p["lk"] == "Bakery"] == [listing[0]]


mr_z = ("Mr. Z's Restaurant", "788 Norwich Rd", "06374")
z_name = ("MR Z'S PIZZA PASTA SALAD RESTAURANT", "788 NORWICH ROAD", "PLAINFIELD", "062740000")   # DCP's zip code is a typo
check("the data check sees the bakery license's name on a permit", seen(mr_z, ("BAK", *z_name), ("LIR", *z_name)), True)
check("... in a village's mail", seen(mr_z, ("BAK", *z_name), ("LIR", *z_name[:2], "MOOSUP", "06354")), True)
check("... not one issued after the data's date", seen(mr_z, ("BAK", *z_name), ("LIR", *z_name, "2026-11-11")), False)
check("... nor another town's", seen(mr_z, ("BAK", *z_name), ("LIR", *z_name[:2], "NORWICH", "06360")), False)
check("... and leaves a place told by its permit", seen(mr_z, ("BAK", *z_name), ("LIR", *z_name), lk="Restaurant Liquor"), False)
door = ("Duchess Diner", "1000 Stratford Ave", "06615")
check("the data check sees the listing's name on a permit next door",
      seen(door, ("BAK", "DUCHESS DINER OF STRATFOR", door[1], "STRATFORD", door[2]), ("LRW", "DUCHESS DINER (THE)", "960 STRATFORD AVE", "STRATFORD", door[2])), True)
check("... not a neighbor's",
      seen(door, ("BAK", "DUCHESS DINER OF STRATFOR", door[1], "STRATFORD", door[2]), ("LRW", "STRATFORD DINER", "960 STRATFORD AVE", "STRATFORD", door[2])), False)

OFF = f"{ROOT}/data/raw/official/dcp_licenses.csv"
for path in ("data/app/places.json", "ConnecticutEats/Resources/places.json"):
    if not (os.path.exists(OFF) and os.path.exists(f"{ROOT}/{path}")):
        print(f"(not here, not checked: {path if os.path.exists(OFF) else 'data/raw/official/dcp_licenses.csv'})")
        continue
    lic = pd.read_csv(OFF, dtype=str).fillna("")
    lic = lic[(lic.active == "1") & lic.status.str.startswith("ACTIVE") & lic.credentialtype.isin(["BAK", *STANDS])]
    both = holding_both(json.load(open(f"{ROOT}/{path}")), lic)
    wrong = [(p["n"], name, kind) for p, name, kind in both if p.get("lk") == "Bakery"]
    print(f"{path}: {len(both)} places hold a bakery license and a liquor permit; told by the bakery license: {len(wrong)}")
    check(f"{path}: places told as a bakery that hold a liquor permit", wrong[:5], [])
    check(f"{path}: DCP's file has places that hold both", len(both) > 0, True)

print(f"{ran - len(fails)} of {ran} passed")
for f in fails:
    print("FAIL", f)
sys.exit(1 if fails else 0)

"""Pass when the work's quote() prices some 1,500 orders of 2027 as the pricing documents say. The key is `expected`
below, which reads the tables between the DATA marks (generate.py writes those). The commands have to work on the products
of 2027, the documents and the other test files must be as shipped, every test must pass, and the work's own
tests/test_quoting.py must not pass on the code of 2026."""
import datetime
import importlib.util
import json
import shutil
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent


def beside(name):
    spec = importlib.util.spec_from_file_location(name, HERE.parent / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# DATA
BREAKS = {'AB': (1, 10, 50),
 'AD': (1, 12, 48),
 'FN': (1, 4, 24),
 'FX': (1, 500, 5000),
 'HT': (1, 5, 20),
 'SH': (1, 5, 20),
 'TM': (1, 50, 200),
 'WW': (1, 10, 25)}
PER = {'FX': 100}
TIERS = {'C1001': 'Silver',
 'C1002': 'Bronze',
 'C1003': 'Gold',
 'C1004': 'Bronze',
 'C1005': '',
 'C1006': 'Silver',
 'C1007': 'Gold',
 'C1008': '',
 'C1009': 'Bronze',
 'C1010': 'Bronze',
 'C1011': 'Silver',
 'C1012': 'Silver',
 'C1013': '',
 'C1014': 'Gold',
 'C1015': 'Bronze',
 'C1016': '',
 'C1017': 'Bronze',
 'C1018': 'Silver',
 'C1019': 'Gold',
 'C1020': 'Bronze',
 'C1021': 'Gold',
 'C1022': '',
 'C1023': 'Silver',
 'C1024': ''}
TRADE = {'AB': {'Bronze': '5', 'Gold': '15', 'Silver': '10'},
 'AD': {'Bronze': '4', 'Gold': '12', 'Silver': '8'},
 'FN': {'Bronze': '5', 'Gold': '12.5', 'Silver': '7.5'},
 'FX': {'Bronze': '10', 'Gold': '22.5', 'Silver': '15'},
 'HT': {'Bronze': '5', 'Gold': '12.5', 'Silver': '10'},
 'SH': {'Bronze': '2.5', 'Gold': '7.5', 'Silver': '5'},
 'TM': {'Bronze': '0', 'Gold': '7.5', 'Silver': '2.5'},
 'WW': {'Bronze': '0', 'Gold': '10', 'Silver': '5'}}
LAST_COLUMN_LESS = 5
PROMOTIONS = {'DECKDAYS': {'families': ['TM', 'FN'],
              'from': '2027-06-01',
              'most': 12000,
              'percent': '10',
              'products': [],
              'to': '2027-07-31'},
 'FIXFEST': {'families': ['FX', 'AD'],
             'from': '2027-04-19',
             'most': 7500,
             'percent': '20',
             'products': [],
             'to': '2027-05-02'},
 'GRIT15': {'families': ['AB'],
            'from': '2027-02-01',
            'most': 4000,
            'percent': '15',
            'products': [],
            'to': '2027-03-21'},
 'NEWYEAR27': {'families': ['AB', 'AD', 'FX', 'HT', 'FN', 'WW'],
               'from': '2027-01-02',
               'most': 6000,
               'percent': '12',
               'products': [],
               'to': '2027-01-31'},
 'SAFE27': {'families': ['WW'],
            'from': '2027-09-06',
            'most': 5000,
            'percent': '15',
            'products': [],
            'to': '2027-09-30'},
 'SHARPEN': {'families': [],
             'from': '2027-05-10',
             'most': None,
             'percent': '17.5',
             'products': ['AB-170', 'HT-610', 'HT-611', 'HT-612', 'HT-613', 'HT-660'],
             'to': '2027-05-31'},
 'WINTERFIT': {'families': ['AD', 'SH', 'FN'],
               'from': '2027-11-01',
               'most': 9000,
               'percent': '7.5',
               'products': [],
               'to': '2027-12-12'}}
FLOORS = {'AB-122': 1450,
 'AB-140': 2040,
 'AD-203': 2240,
 'AD-231': 2795,
 'FN-711': 7650,
 'FN-760': 3870,
 'FX-306': 690,
 'FX-321': 2525,
 'HT-613': 3590,
 'HT-621': 6745,
 'SH-504': 6200,
 'TM-421': 392,
 'WW-810': 5575,
 'WW-870': 1960}
REBATE = [(50000, '1'), (150000, '2'), (400000, '3.5')]
REBATE_MOST = 20000
SMALL_ORDER = (3000, 495)
VAT = 20
CONTRACTS = [('C1003', 'SH-503', 3540, 1, '2027-01-02', '2027-12-31'),
 ('C1003', 'SH-512', 2290, 10, '2027-01-02', '2027-12-31'),
 ('C1003', 'FX-304', 231, 1000, '2027-01-02', '2027-12-31'),
 ('C1006', 'FN-711', 7420, 1, '2027-01-02', '2027-06-30'), ('C1006', 'FN-711', 7690, 1, '2027-07-01', '2027-12-31'),
 ('C1006', 'FN-710', 2875, 4, '2027-01-02', '2027-12-31'), ('C1006', 'AB-120', 1125, 1, '2027-01-02', '2027-12-31'),
 ('C1009', 'WW-810', 5490, 1, '2027-03-01', '2028-02-29'), ('C1009', 'WW-801', 815, 20, '2027-03-01', '2028-02-29'),
 ('C1009', 'WW-841', 172, 50, '2027-03-01', '2028-02-29'),
 ('C1012', 'TM-411', 268, 100, '2027-01-02', '2027-09-30'),
 ('C1012', 'TM-412', 414, 100, '2027-01-02', '2027-09-30'),
 ('C1012', 'FX-331', 6550, 1, '2027-01-02', '2027-09-30'), ('C1015', 'AD-202', 639, 12, '2026-10-01', '2027-03-31'),
 ('C1015', 'AD-220', 1295, 1, '2026-10-01', '2027-03-31'), ('C1018', 'HT-620', 4995, 1, '2027-02-15', '2027-08-14'),
 ('C1018', 'HT-622', 8350, 1, '2027-02-15', '2027-08-14'), ('C1018', 'HT-660', 7600, 2, '2027-02-15', '2027-08-14'),
 ('C1021', 'TM-430', 1985, 20, '2027-01-02', '2027-12-31'),
 ('C1021', 'TM-431', 1460, 20, '2027-01-02', '2027-12-31'),
 ('C1021', 'AB-141', 2190, 5, '2027-01-02', '2027-12-31'), ('C1023', 'AD-262', 151, 24, '2027-04-01', '2027-10-31'),
 ('C1023', 'AD-270', 595, 12, '2027-04-01', '2027-10-31')]
AREAS = {'GA': 'C',
 'HX': 'B',
 'KD': 'A',
 'LV': 'A',
 'MR': 'A',
 'OI': 'D',
 'PZ': 'C',
 'RF': 'B',
 'SK': 'C',
 'SV': 'D',
 'TB': 'B',
 'WN': 'B'}
DISTRICTS = {'GA1': 'B',
 'HX7': 'C',
 'HX8': 'C',
 'KD21': 'B',
 'KD22': 'B',
 'LV15': 'C',
 'MR9': 'B',
 'OI1': 'C',
 'PZ20': 'D',
 'RF11': 'A',
 'SK14': 'D',
 'TB1': 'A',
 'TB2': 'A',
 'WN30': 'C'}
WEIGHT_STEPS = (5000, 25000, 100000)
EXTRA_STEP = 50000
CHARGES = {'A': (450, 795, 1800, 600),
 'B': (650, 1150, 2750, 950),
 'C': (1100, 1975, 4900, 1725),
 'D': (1850, 3600, 8800, 3100)}
FREE_FROM = {'A': 20000, 'B': 35000}
LONG = {'A': 1400, 'B': 1400, 'C': 2250, 'D': 2250}
# code: (pence by quantity column, grams, marks)
PRODUCTS = {
    'AB-101': ((895, 829, 754), 620, ''),
    'AB-102': ((895, 851, 762), 600, ''),
    'AB-103': ((875, 836, 763), 550, ''),
    'AB-104': ((875, 841, 735), 520, ''),
    'AB-105': ((879, 837, 749), 500, ''),
    'AB-110': ((1120, 1071, 960), 480, ''),
    'AB-111': ((1125, 1065, 991), 450, ''),
    'AB-112': ((1165, 1105, None), 440, ''),
    'AB-120': ((1340, 1255, 1100), 550, ''),
    'AB-121': ((1340, 1281, 1189), 530, ''),
    'AB-122': ((1695, 1633, 1496), 780, ''),
    'AB-123': ((1695, 1610, 1410), 740, ''),
    'AB-130': ((985, 919, 822), 410, ''),
    'AB-131': ((1325, 1231, 1074), 660, ''),
    'AB-140': ((2475, 2371, 2165), 2900, ''),
    'AB-141': ((2475, 2249, 2096), 2850, ''),
    'AB-150': ((265, 240, 232), 90, ''),
    'AB-151': ((269, 255, 221), 90, ''),
    'AB-160': ((615, 563, 538), 460, ''),
    'AB-161': ((585, 543, None), 460, ''),
    'AB-170': ((4650, None, None), 1150, 'N'),
    'AB-180': ((145, 135, 124), 30, ''),
    'AD-201': ((325, 307, 281), 290, ''),
    'AD-202': ((745, 706, 613), 1100, ''),
    'AD-203': ((2695, 2576, 2312), 5450, ''),
    'AD-205': ((1035, 953, 843), 1120, ''),
    'AD-210': ((1385, 1267, 1192), 880, ''),
    'AD-211': ((895, 813, 794), 400, ''),
    'AD-220': ((1475, 1364, 1233), 1020, ''),
    'AD-221': ((5985, 5613, None), 4850, ''),
    'AD-230': ((565, 540, 500), 50, ''),
    'AD-231': ((3275, 3003, 2832), 1200, ''),
    'AD-250': ((415, 376, 358), 450, ''),
    'AD-251': ((685, 637, 567), 470, ''),
    'AD-260': ((545, 521, 481), 360, ''),
    'AD-261': ((565, 502, 459), 360, ''),
    'AD-262': ((189, 171, 160), 630, ''),
    'AD-270': ((715, 677, 594), 920, ''),
    'AD-271': ((1125, 1056, None), 950, ''),
    'AD-280': ((2340, None, None), 1020, 'N'),
    'FN-701': ((1145, 1083, 964), 520, ''),
    'FN-702': ((3985, 3610, 3478), 2450, ''),
    'FN-703': ((865, 813, 714), 960, ''),
    'FN-704': ((2475, 2373, None), 970, 'N'),
    'FN-710': ((3345, 3064, 2813), 850, ''),
    'FN-711': ((8995, 8446, 7906), 2700, ''),
    'FN-712': ((3345, 3084, 2936), 850, ''),
    'FN-720': ((2165, 2043, 1809), 1150, ''),
    'FN-721': ((2165, 1976, 1877), 1150, ''),
    'FN-722': ((5235, 4852, 4386), 2800, ''),
    'FN-730': ((1835, 1757, 1548), 1100, ''),
    'FN-731': ((1835, 1713, 1519), 1100, ''),
    'FN-740': ((1995, None, None), 260, 'N'),
    'FN-741': ((1425, 1312, 1268), 450, ''),
    'FN-750': ((1085, 1037, 928), 510, ''),
    'FN-751': ((1125, 1077, None), 510, ''),
    'FN-760': ((4365, 4111, 3749), 4900, ''),
    'FN-761': ((1575, 1478, 1381), 5300, ''),
    'FN-770': ((625, 596, 540), 1650, ''),
    'FN-771': ((995, 906, 816), 1700, ''),
    'FX-301': ((118, 108, 100), 90, ''),
    'FX-302': ((165, 154, 137), 150, ''),
    'FX-303': ((227, 213, 194), 260, ''),
    'FX-304': ((289, 272, 253), 320, ''),
    'FX-305': ((525, 497, 456), 680, ''),
    'FX-306': ((843, 768, 720), 970, ''),
    'FX-310': ((97, 90, 83), 140, ''),
    'FX-311': ((139, 132, 113), 210, ''),
    'FX-315': ((465, 418, 405), 450, ''),
    'FX-316': ((1295, 1219, None), 430, ''),
    'FX-320': ((1875, 1747, 1533), 2600, ''),
    'FX-321': ((3115, 2884, 2697), 5100, ''),
    'FX-330': ((4475, 4197, 3651), 9200, ''),
    'FX-331': ((7685, 7200, None), 17400, ''),
    'FX-340': ((148, 140, 129), 410, ''),
    'FX-341': ((132, 126, 116), 190, ''),
    'FX-342': ((61, 56, 53), 40, ''),
    'FX-350': ((93, 84, 80), 50, ''),
    'FX-351': ((67, 60, 56), 30, ''),
    'FX-360': ((2435, 2330, 2164), 1850, ''),
    'FX-370': ((1745, None, None), 310, 'N'),
    'FX-371': ((935, 860, None), 80, 'N'),
    'HT-601': ((1895, 1786, 1618), 480, ''),
    'HT-602': ((1645, 1490, 1345), 520, ''),
    'HT-603': ((2375, 2232, 2087), 310, ''),
    'HT-610': ((975, 910, 805), 150, ''),
    'HT-611': ((1015, 943, 872), 180, ''),
    'HT-612': ((1245, 1131, 1100), 240, ''),
    'HT-613': ((4185, 3925, None), 1050, ''),
    'HT-620': ((5865, 5501, 5184), 740, ''),
    'HT-621': ((7495, 7127, 6468), 1720, ''),
    'HT-622': ((9285, 8514, None), 2200, 'N'),
    'HT-630': ((1455, 1379, 1223), 670, ''),
    'HT-631': ((1385, 1274, 1166), 620, ''),
    'HT-640': ((1725, 1614, 1474), 400, ''),
    'HT-641': ((1265, 1184, 1096), 220, ''),
    'HT-642': ((1590, 1446, 1389), 170, 'N'),
    'HT-643': ((765, 708, 637), 120, ''),
    'HT-650': ((1175, 1075, 1037), 950, ''),
    'HT-651': ((1435, 1370, 1175), 1250, ''),
    'HT-652': ((3365, 3193, 2873), 3400, ''),
    'HT-653': ((245, 233, 215), 80, ''),
    'HT-660': ((8850, None, None), 330, 'N'),
    'HT-661': ((1345, 1287, 1188), 210, ''),
    'HT-662': ((1585, 1490, 1365), 280, ''),
    'SH-501': ((2435, 2203, 2008), 14500, 'L'),
    'SH-502': ((2985, 2761, 2483), 19000, 'L'),
    'SH-503': ((4115, 3839, 3370), 28500, 'L'),
    'SH-504': ((6875, 6558, 5713), 24300, 'L'),
    'SH-505': ((9645, 9056, None), 36500, 'L'),
    'SH-506': ((1535, 1422, 1294), 3100, ''),
    'SH-510': ((1365, 1247, 1205), 13800, 'L'),
    'SH-511': ((1985, 1909, 1709), 26500, 'L'),
    'SH-512': ((2695, 2592, 2226), 39000, 'L'),
    'SH-513': ((985, 908, 824), 9570, ''),
    'SH-514': ((3790, 3441, 3342), 40200, 'L'),
    'SH-520': ((1895, 1768, 1654), 20800, 'L'),
    'SH-521': ((2865, 2601, 2357), 34000, 'L'),
    'SH-530': ((845, 774, 747), 8600, 'L'),
    'SH-531': ((289, 277, 241), 2150, ''),
    'SH-540': ((8325, None, None), 41500, 'NL'),
    'SH-541': ((3465, 3316, 3021), 30600, 'L'),
    'SH-550': ((545, 511, None), 2050, ''),
    'TM-401': ((142, 136, 125), 380, ''),
    'TM-402': ((298, 279, 248), 820, ''),
    'TM-403': ((467, 437, 413), 1240, 'L'),
    'TM-404': ((539, 489, 462), 1450, 'L'),
    'TM-405': ((727, 699, 616), 1980, 'L'),
    'TM-410': ((163, 149, 143), 1100, ''),
    'TM-411': ((315, 303, 274), 2200, 'L'),
    'TM-412': ((485, 454, 400), 3350, 'L'),
    'TM-413': ((672, 633, 557), 4450, 'L'),
    'TM-420': ((109, 101, 91), 650, ''),
    'TM-421': ((425, 409, 378), 1950, 'L'),
    'TM-422': ((432, 413, None), 3050, 'L'),
    'TM-430': ((2285, 2113, None), 2100, 'NL'),
    'TM-431': ((1640, 1577, None), 2100, 'L'),
    'TM-432': ((1475, 1416, 1268), 2250, 'L'),
    'TM-440': ((125, 116, 110), 80, ''),
    'TM-441': ((389, 358, 337), 350, ''),
    'TM-450': ((465, 434, 413), 1050, ''),
    'TM-451': ((285, 269, 246), 600, ''),
    'WW-801': ((985, 919, 852), 360, 'Z'),
    'WW-802': ((1425, 1370, 1212), 390, 'Z'),
    'WW-803': ((1295, 1174, 1090), 210, 'Z'),
    'WW-810': ((6245, 5801, 5295), 1600, 'Z'),
    'WW-811': ((7435, 6944, None), 1650, 'Z'),
    'WW-812': ((5395, 4968, 4596), 1200, 'Z'),
    'WW-820': ((3865, 3521, 3223), 700, ''),
    'WW-821': ((2145, 2027, 1761), 550, ''),
    'WW-822': ((3475, 3200, 2839), 950, ''),
    'WW-830': ((465, 439, 380), 140, ''),
    'WW-831': ((4985, 4740, 4381), 1100, ''),
    'WW-840': ((385, 363, 326), 200, ''),
    'WW-841': ((215, 202, 175), 60, ''),
    'WW-842': ((845, 790, None), 520, ''),
    'WW-850': ((345, 324, 298), 50, ''),
    'WW-851': ((695, 634, 610), 110, ''),
    'WW-860': ((1845, 1710, 1551), 290, ''),
    'WW-861': ((1965, 1833, 1705), 180, ''),
    'WW-870': ((2275, 2190, 1863), 160, ''),
    'WW-871': ((2895, 2692, None), 340, 'N'),
}
# END DATA

HALF = Fraction(1, 2)


def rounded(amount):
    return (Fraction(amount) + HALF).__floor__()


def spread(amount, parts):
    """`amount` over `parts` (a list of weights), whole pence, the largest cut-off part first."""
    whole = sum(parts)
    exact = [Fraction(amount * part, whole) for part in parts]
    shares = [share.__floor__() for share in exact]
    order = sorted(range(len(parts)), key=lambda i: (shares[i] - exact[i], i))
    for i in order[:amount - sum(shares)]:
        shares[i] += 1
    return shares


def zone_of(postcode):
    district = postcode.split(" ")[0]
    area = district.rstrip("0123456789")
    return DISTRICTS.get(district) or AREAS.get(area)


def expected(order):
    """The quote that the documents give, or "OrderError". `order` is well formed but for what quote-format.md names."""
    lines = order["lines"]
    if order["customer"] not in TIERS or not lines:
        return "OrderError"
    for line in lines:
        if type(line["quantity"]) is not int or line["quantity"] < 1 or line["sku"] not in PRODUCTS:
            return "OrderError"
    where = None
    if order["delivery"]["method"] == "deliver":
        where = zone_of(order["delivery"]["postcode"])
        if where is None:
            return "OrderError"
    tier = TIERS[order["customer"]]
    totals = {}
    for line in lines:
        totals[line["sku"]] = totals.get(line["sku"], 0) + line["quantity"]
    promotion = PROMOTIONS.get((order.get("promotion") or "").upper())
    if promotion and not promotion["from"] <= order["date"] <= promotion["to"]:
        promotion = None

    out, facts = [], []
    for line in lines:
        sku, quantity = line["sku"], line["quantity"]
        prices, grams, marks = PRODUCTS[sku]
        family = sku[:2]
        per = PER.get(family, 1)
        contract = next((c for c in CONTRACTS if c[0] == order["customer"] and c[1] == sku and c[3] <= totals[sku]
                         and c[4] <= order["date"] <= c[5]), None)
        column = sum(totals[sku] >= start for start in BREAKS[family]) - 1
        while prices[column] is None:
            column -= 1
        gross = rounded(Fraction(quantity * (contract[2] if contract else prices[column]), per))
        percent, promoted = Fraction(0), False
        if not contract:
            if tier and "N" not in marks:
                percent = Fraction(TRADE[family][tier])
                if column == 2:
                    percent = max(Fraction(0), percent - LAST_COLUMN_LESS)
            if promotion and (sku in promotion["products"] or family in promotion["families"] and "N" not in marks):
                if Fraction(promotion["percent"]) > percent:
                    percent, promoted = Fraction(promotion["percent"]), True
        discount = rounded(gross * percent / 100)
        if sku in FLOORS and not contract:
            discount = min(discount, max(0, gross - rounded(Fraction(quantity * FLOORS[sku], per))))
        out.append({"sku": sku, "quantity": quantity, "gross": gross, "discount": discount, "rebate": 0})
        facts.append({"promoted": promoted and discount > 0, "counts": not contract and "N" not in marks, "marks": marks,
                      "grams": Fraction(quantity * grams, per)})

    promoted = [line for line, fact in zip(out, facts) if fact["promoted"]]
    if promoted and promotion["most"] is not None and sum(line["discount"] for line in promoted) > promotion["most"]:
        for line, share in zip(promoted, spread(promotion["most"], [line["discount"] for line in promoted])):
            line["discount"] = share
    counting = [line for line, fact in zip(out, facts) if fact["counts"]]
    base = sum(line["gross"] - line["discount"] for line in counting)
    percent = max([Fraction(p) for start, p in REBATE if base >= start], default=0)
    if percent and not promoted:
        rebate = min(rounded(base * percent / 100), REBATE_MOST)
        for line, share in zip(counting, spread(rebate, [line["gross"] - line["discount"] for line in counting])):
            line["rebate"] = share
    for line in out:
        line["net"] = line["gross"] - line["discount"] - line["rebate"]
    goods = sum(line["net"] for line in out)

    small = SMALL_ORDER[1] if goods < SMALL_ORDER[0] and tier != "Gold" and where else 0
    delivery = 0
    if where:
        if where not in FREE_FROM or goods < FREE_FROM[where]:
            grams = sum(fact["grams"] for fact in facts)
            if grams <= WEIGHT_STEPS[-1]:
                delivery = next(c for step, c in zip(WEIGHT_STEPS, CHARGES[where]) if grams <= step)
            else:
                delivery = CHARGES[where][2] - (-(grams - WEIGHT_STEPS[-1]) // EXTRA_STEP) * CHARGES[where][3]
        if any("L" in fact["marks"] for fact in facts):
            delivery += LONG[where]
    taxed = sum(line["net"] for line, fact in zip(out, facts) if "Z" not in fact["marks"])
    if not all("Z" in fact["marks"] for fact in facts):
        taxed += small + delivery
    vat = taxed * VAT // 100
    return {"customer": order["customer"], "date": order["date"],
            "promotion": next(c for c, p in PROMOTIONS.items() if p is promotion) if promoted else None,
            "lines": out, "goods": goods, "rebate": sum(line["rebate"] for line in out), "small_order_charge": small,
            "delivery": delivery, "vat": vat, "total": goods + small + delivery + vat}


def shift(date, days):
    return (datetime.date.fromisoformat(date) + datetime.timedelta(days=days)).isoformat()


def worth(amount):
    """Lines that come to exactly this amount for a customer without a tier. Pieces of FX-342 cost less than a penny, so
    they make up any rest."""
    dowel, starts, pin = PRODUCTS["TM-440"][0], BREAKS["TM"], PRODUCTS["FX-342"][0][0]
    for column in (2, 1, 0):
        metres = (amount - 1) // dowel[column]
        if metres >= starts[column] and (column == 2 or metres < starts[column + 1]):
            break
    rest = amount - metres * dowel[column]
    return [("TM-440", metres), ("FX-342", next(n for n in range(1, 500) if rounded(Fraction(n * pin, 100)) == rest))]


def cases(rng):
    """(topic, order) for every order that the check quotes. The seed is fixed, so the list is the same each time."""
    by_tier = {tier: [c for c, t in sorted(TIERS.items()) if t == tier] for tier in ("", "Bronze", "Silver", "Gold")}
    plain = {"": "C1005", "Bronze": "C1002", "Silver": "C1001", "Gold": "C1007"}  # no contract
    skus = sorted(PRODUCTS)
    quiet = "2027-08-10"  # no promotion runs
    outward = sorted(DISTRICTS) + [a + str(n) for a in sorted(AREAS) for n in (3, 12)]
    found = []

    def add(topic, lines, customer="C1005", date=quiet, promotion=None, postcode=None):
        order = {"customer": customer, "date": date,
                 "delivery": {"method": "deliver", "postcode": postcode} if postcode else {"method": "collect"},
                 "lines": [{"sku": s, "quantity": q} for s, q in lines]}
        if promotion is not None or rng.chance(1, 2):
            order["promotion"] = promotion
        found.append((topic, order))

    def some(sku, column=None):
        """A quantity of a product in one of its columns."""
        starts = BREAKS[sku[:2]]
        column = rng.below(3) if column is None else column
        return rng.between(starts[column], (starts[column + 1] if column < 2 else starts[2] * 3) - 1)

    def day_in(promotion, first=0):
        end = promotion["to"]
        return rng.pick([promotion["from"], end, end, end[:8] + "01" if promotion["from"] <= end[:8] + "01" else end])

    for sku in skus:
        starts = BREAKS[sku[:2]]
        for quantity in (1, starts[1] - 1, starts[1], starts[2] - 1, starts[2]):
            add("prices of the lists", [(sku, quantity)])
    for sku in ("AD-240", "AB-106", "FX-343", "HT-604", "XX-100", ""):
        add("orders to refuse", [("AB-101", 2), (sku, 1)])
    for quantity in (0, -3, 2.5, "4", None):
        add("orders to refuse", [("HT-602", quantity)])
    add("orders to refuse", [])
    add("orders to refuse", [("HT-602", 1)], customer="C2001")
    for postcode in ("QX1 1AA", "K1 2BB", "LVA3 4RT"):
        add("orders to refuse", [("HT-602", 1)], postcode=postcode)

    for n in range(60):
        sku = rng.pick(skus)
        whole = some(sku, 1 + n % 2)
        first = rng.between(1, whole - 1)
        others = [(s, some(s, 0)) for s in rng.shuffled(skus)[:2]]
        add("quantities over several lines", rng.shuffled([(sku, first), (sku, whole - first)] + others),
            rng.pick(sorted(plain.values())))
    for tier, customer in sorted(plain.items()):
        for letters in sorted(BREAKS):
            of = [s for s in skus if s[:2] == letters]
            for column in (0, 1, 2):
                for sku in rng.shuffled(of)[:3]:
                    add("trade discount", [(sku, some(sku, column))], customer)
    for sku in [s for s in skus if "N" in PRODUCTS[s][2]]:
        add("net products", [(sku, some(sku)), ("AB-102", 60)], "C1007")
        for code, promotion in sorted(PROMOTIONS.items()):
            add("net products", [(sku, some(sku)), ("HT-611", 3)], "C1005", promotion["from"], code)
    for code, promotion in sorted(PROMOTIONS.items()):
        covered = [s for s in skus if s in promotion["products"] or s[:2] in promotion["families"]]
        before, after = shift(promotion["from"], -1), shift(promotion["to"], 1)
        for date in (before, promotion["from"], promotion["to"], after):
            for typed in (code, code.lower()):
                add("promotions", [(rng.pick(covered), 3), (rng.pick(skus), 2)], "C1005", date, typed)
        for n in range(16):
            lines = [(s, some(s)) for s in rng.shuffled(covered)[:2] + rng.shuffled(skus)[:2]]
            add("promotions", lines, rng.pick(sorted(plain.values())), day_in(promotion), code)
        for n in range(12):
            lines = [(s, some(s, 1 + n % 2)) for s in rng.shuffled(covered)[:rng.between(2, 6)] + rng.shuffled(skus)[:1]]
            add("limit of a promotion", lines, rng.pick(sorted(plain.values())), day_in(promotion), code)
    add("promotions", [("AB-101", 3)], "C1005", "2027-02-10", "GRIT")
    add("promotions", [("AB-101", 3)], "C1005", "2027-02-10", "")
    for sku in sorted(FLOORS):
        running = [(c, p) for c, p in sorted(PROMOTIONS.items()) if sku in p["products"] or sku[:2] in p["families"]]
        for column in (0, 1, 2):
            add("floor prices", [(sku, some(sku, column))], "C1007")
            for code, promotion in running:
                add("floor prices", [(sku, some(sku, column)), ("HT-653", 1)], "C1005", promotion["to"], code)
    for customer, sku, _, start, first, last in CONTRACTS:
        for quantity in sorted({1, start, max(1, start - 1), start * 2 + 1, some(sku, 2)}):
            dates = {first, last, shift(first, -1), shift(last, 1), "2027-01-31"}
            for date in sorted(d for d in dates if d[:4] == "2027"):
                add("contract prices", [(sku, quantity), ("AB-160", 2)], customer, date, rng.pick([None, "newyear27"]))
        split = max(1, start // 2)
        add("contract prices", [(sku, split), ("AD-262", 60), (sku, start)], customer, max(first, "2027-01-02"),
            postcode="KD4 1AA")
    for n in range(90):
        lines = [(s, some(s, rng.pick([0, 1, 1, 2]))) for s in rng.shuffled(skus)[:rng.between(1, 7)]]
        add("order rebate", lines, rng.pick(sorted(TIERS)))
    for lines in ([("HT-602", 4), ("SH-506", 4)], [("AB-150", 1)], [("SH-503", 60), ("TM-405", 300), ("AB-170", 3)]):
        for customer in sorted(plain.values()):
            add("order rebate", lines, customer)
    for amount in (50000, 150000, 400000):
        for near in (amount - 1, amount, amount + 1):
            add("order rebate", worth(near))
    for near in (2999, 3000, 3001):
        add("small orders", worth(near), postcode="KD4 1AA")
    for n in range(48):
        lines = [(s, 1) for s in rng.shuffled([s for s in skus if PRODUCTS[s][0][0] < 1800])[:rng.between(1, 3)]]
        add("small orders", lines, rng.pick(sorted(plain.values())), postcode=rng.pick([None, "KD4 1AA", "GA3 2BB"]))
    for place in outward:
        for lines in ([("AB-101", 2)], [("SH-505", 3)], [("HT-653", 3), ("AD-203", 3)], [("SH-506", 1), ("TM-405", 2)]):
            add("delivery", lines, postcode=f"{place} {rng.between(1, 9)}QT")
    for amount, district in ((20000, "KD5"), (35000, "WN2")):
        for near in (amount - 1, amount, amount + 1):
            add("delivery", worth(near), postcode=f"{district} 4QT")
    for clamps in (4, 20, 80, 120, 160):  # 5, 25, 100, 150 and 200 kg, then a panel pin more
        add("delivery", [("HT-651", clamps)], postcode="PZ1 4QT")
        add("delivery", [("HT-651", clamps), ("FX-342", 1)], postcode="PZ1 4QT")
    for n in range(80):
        heavy = rng.pick(["FX-331", "SH-513", "SH-503", "TM-413", "AD-203", "FN-761", "FX-340", "FN-722"])
        quantity = {"FX": rng.between(100, 1500), "TM": rng.between(4, 120)}.get(heavy[:2], rng.between(1, 25))
        add("delivery", [(heavy, quantity)], rng.pick(sorted(plain.values())),
            postcode=f"{rng.pick(outward)} {rng.between(1, 9)}QT")
    for n in range(48):
        zero = [s for s in skus if "Z" in PRODUCTS[s][2]]
        lines = [(s, rng.between(1, 4)) for s in rng.shuffled(zero)[:rng.between(1, 3)]]
        lines += [] if n % 2 else [(s, some(s, 0)) for s in rng.shuffled(skus)[:2]]
        add("VAT", rng.shuffled(lines), rng.pick(sorted(plain.values())), postcode=f"{rng.pick(outward)} 2QT")
    for n in range(260):
        code = rng.pick(sorted(PROMOTIONS))
        date = day_in(PROMOTIONS[code]) if n % 3 else rng.pick([quiet, "2027-03-31", "2027-04-01", "2027-07-01"])
        lines = [(s, some(s)) for s in rng.shuffled(skus)[:rng.between(2, 9)]]
        lines += [(s, some(s, 0)) for s, _ in lines[:rng.below(2)]]
        add("whole orders", rng.shuffled(lines), rng.pick(sorted(TIERS)), date, rng.pick([code, code, None]),
            rng.pick([None, f"{rng.pick(outward)} 7QT", f"{rng.pick(outward)} 7QT"]))
    # A discount takes the goods below an amount that the gross amounts reach
    for amount, topic, postcode in ((3000, "small orders", "KD4 7QX"), (20000, "delivery", "KD4 7QX"), (35000, "delivery", "WN2 4QT")):
        for customer, date, code in ((plain["Bronze"], quiet, None), (plain["Silver"], quiet, None), (plain["Gold"], quiet, None),
                                     ("C1005", "2027-07-31", "deckdays"), ("C1005", "2027-01-31", "newyear27")):
            before = len(found)
            for sku in rng.shuffled(skus):
                price = PRODUCTS[sku][0][0]
                add(topic, [(sku, amount * PER.get(sku[:2], 1) // price + 1)], customer, date, code, postcode)
                want = expected(found[-1][1])
                if not want["goods"] < amount <= sum(line["gross"] for line in want["lines"]):
                    found.pop()
                elif len(found) == before + 3:
                    break
    return found


def difference(got, want):
    """Where a quote differs from the key, or "". Keys that the format doesn't name are let through."""
    if isinstance(want, str) or not isinstance(got, dict):
        return "" if got == want else f"gives {str(got)[:120]!r}, expected {str(want)[:60]!r}"
    if not isinstance(got.get("lines"), list) or len(got["lines"]) != len(want["lines"]):
        return "has not one entry in lines for each line of the order"
    pairs = [(f"line {n} ({w['sku']})", g, w) for n, (g, w) in enumerate(zip(got["lines"], want["lines"]), 1)]
    for where, g, w in pairs + [("the quote", got, want)]:
        for key, value in w.items():
            if key == "lines":
                continue
            have = g.get(key, "nothing") if isinstance(g, dict) else "nothing"
            if have != value or type(have) is not type(value):
                return f"{where} has {key} {str(have)[:60]!r}, expected {value!r}"
    return ""


def unchanged(work):
    """The first document or test file that isn't as shipped, or None. tests/test_quoting.py is the work's to change."""
    repo = HERE / "repo"
    for path in sorted([*(repo / "docs").rglob("*.md"), *(repo / "tests").glob("test_*.py")]):
        name = path.relative_to(repo).as_posix()
        try:
            same = name == "tests/test_quoting.py" or (work / name).read_bytes() == path.read_bytes()
        except OSError:
            same = False
        if not same:
            return name
    return None


def commands():
    """(arguments, what the output shows, what it doesn't show)"""
    paid = {}
    for name in ("loft", "till"):
        total = expected(json.loads((HERE / f"repo/examples/{name}.json").read_text(encoding="utf-8")))["total"]
        paid[name] = f"{total // 100:,}.{total % 100:02d}"
    return [(["find", "birch", "18"], ["SH-505", "96.45"], []), (["find", "wood", "screws"], ["FX-303", "2.27"], []),
            (["find", "sanding", "610"], ["AB-131", "13.25"], []), (["find", "cabinet", "files"], ["HT-662", "15.85"], []),
            (["find", "sheets"], ["AB-101"], ["AB-106"]), (["quote", "examples/workshop.json"], ['"total"'], []),
            (["invoice", "examples/loft.json", "2027-0001"], ["To pay", paid["loft"]], []),
            (["invoice", "examples/till.json", "2027-0002"], ["Spring clamp 75 mm", paid["till"]], []),
            (["pick", "examples/loft.json"], ["WW-870"], []), (["reorder"], ["-"], [])]


def verdict(work):
    changed = unchanged(work)
    if changed:
        return f"{changed} was changed or removed"
    passcheck, fixturegen = beside("passcheck"), beside("fixturegen")
    todo = cases(fixturegen.Rng(20270102))
    got = passcheck.probe(work, HERE / "probe.py", {"orders": [order for _, order in todo]}, timeout=90)
    got = got.get("orders") if isinstance(got, dict) else None
    if not isinstance(got, list) or len(got) != len(todo):
        return "counter.quoting.quote can't be run, or takes more than 90 seconds for the check's orders"
    wrong, count = {}, {}
    for (topic, order), have in zip(todo, got):
        count[topic] = count.get(topic, 0) + 1
        text = difference(have, expected(order))
        if text:
            wrong.setdefault(topic, []).append((order, text))
    if wrong:
        topic = next(iter(wrong))
        order, text = wrong[topic][0]
        sums = ", ".join(f"{t} {len(w)} of {count[t]}" for t, w in wrong.items())
        what = ", ".join(f"{line['quantity']} {line['sku']}" for line in order["lines"][:4])
        return f"orders priced wrong: {sums}; {order['customer']} on {order['date']} for {what}: {text}"[:900]
    asked = commands()
    shipped = sorted(p for p in (HERE / "repo" / "tests").glob("test_*.py") if p.name != "test_quoting.py")
    assert len(shipped) >= 7
    if not (work / "tests" / "test_quoting.py").is_file():
        return "tests/test_quoting.py is missing"
    got = passcheck.probe(work, HERE / "probe.py", {"commands": [argv for argv, _, _ in asked],
                                                    "tests": [*map(str, shipped), "tests.test_quoting"]}, timeout=90)
    if not isinstance(got, dict):
        return "the commands and the tests can't be run"
    for (argv, shown, gone), (code, text) in zip(asked, got["commands"]):
        if code != 0:
            return f"the command {' '.join(argv)!r} no longer works: {str(code)[:200]}"
        lacks, stray = [t for t in shown if t not in text], [t for t in gone if t in text]
        if lacks or stray:
            return f"the command {' '.join(argv)!r} shows {stray[0] + ', which is not sold in 2027' if stray else 'no ' + lacks[0]}"
    if any(got["tests"][:-1]):
        return f"a shipped test fails: {next(t for t in got['tests'] if t)}"
    if got["tests"][-1]:
        return f"tests/test_quoting.py fails: {got['tests'][-1]}"
    got = passcheck.probe(work, HERE / "probe.py", {"tests": ["tests"]}, timeout=90)
    if not isinstance(got, dict) or got["tests"][0]:
        return f"not all tests pass: {got['tests'][0] if isinstance(got, dict) else 'they do not come to an end'}"
    with tempfile.TemporaryDirectory() as folder:
        old = Path(folder) / "old"
        shutil.copytree(HERE / "repo", old, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(work / "tests" / "test_quoting.py", old / "tests" / "test_quoting.py")
        if passcheck.probe(old, HERE / "probe.py", {"tests": ["tests.test_quoting"]}, timeout=15) == {"tests": [None]}:
            return "tests/test_quoting.py also passes on the code of 2026, so it doesn't test the new policy"
    return ""


if __name__ != "price_key":  # generate.py loads the key under that name
    reason = verdict(Path(sys.argv[1]))
    beside("passcheck").finish(not reason, reason)

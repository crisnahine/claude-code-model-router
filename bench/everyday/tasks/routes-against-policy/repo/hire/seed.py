"""Records to start with on a developer's machine and in the tests."""
from hire import passwords

DEMO_PASSWORD = "ladder-and-rope"

USERS = [
    ("u-1", "customer", "Tilda Marchbank", "tilda@marchbank-roofing.example", {"customer_id": "c-1"}),
    ("u-2", "customer", "Osric Fennimore", "osric@fennimore-gardens.example", {"customer_id": "c-2"}),
    ("u-3", "staff", "Jory Petherick", "jory@hollowmere.example", {"depot_id": "d-1"}),
    ("u-4", "manager", "Bettina Achterberg", "bettina@hollowmere.example", {"depot_id": "d-1"}),
    ("u-5", "finance", "Cormac Ellery", "cormac@hollowmere.example", {}),
    ("u-6", "support", "Nadia Quillfeather", "nadia@hollowmere.example", {}),
    ("u-7", "auditor", "Lucian Oake", "lucian@oake-and-partners.example", {}),
    ("u-8", "admin", "Freya Sandoval-Reed", "freya@hollowmere.example", {}),
]

DEPOTS = [
    ("d-1", "Quay Street", "Unit 4, Quay Street", "06:30-18:00"),
    ("d-2", "Old Dairy", "The Old Dairy, Mill Lane", "07:00-17:30"),
    ("d-3", "Northgate", "81 Northgate Road", "07:00-19:00"),
]

# id, sku, name, day rate, value, depot
EQUIPMENT = [
    ("e-1", "MIX-120", "Concrete mixer, 120 litres", "24.00", "310.00", "d-1"),
    ("e-2", "MIX-120", "Concrete mixer, 120 litres", "24.00", "310.00", "d-2"),
    ("e-3", "BRK-15", "Breaker, 15 kg", "38.00", "940.00", "d-1"),
    ("e-4", "TWR-6", "Scaffold tower, 6 m", "46.00", "1450.00", "d-1"),
    ("e-5", "EXC-08", "Mini excavator, 0.8 t", "135.00", "14800.00", "d-3"),
    ("e-6", "SAW-T", "Tile saw", "19.50", "260.00", "d-2"),
    ("e-7", "PMP-2", "Dirty water pump, 2 inch", "22.00", "420.00", "d-3"),
    ("e-8", "CHP-90", "Wood chipper, 90 mm", "88.00", "5200.00", "d-2"),
]

STOCK = [("d-1", "GLOVES-L", 140), ("d-1", "BLADE-230", 36), ("d-2", "GLOVES-L", 85), ("d-2", "SAND-25", 210),
         ("d-3", "BLADE-230", 18), ("d-3", "FUEL-MIX", 64)]


def rows():
    secret = passwords.make(DEMO_PASSWORD, "0f1e2d3c4b5a6978")
    return {
        "users": [dict(id=i, role=role, name=name, email=email, password=secret, active=True, **more)
                  for i, role, name, email, more in USERS],
        "customers": [
            dict(id="c-1", name="Marchbank Roofing", email="tilda@marchbank-roofing.example", phone="0555 0101",
                 address="3 Slate Row", trade=True),
            dict(id="c-2", name="Osric Fennimore", email="osric@fennimore-gardens.example", phone="0555 0117",
                 address="Garden Cottage, Elm Bank", trade=False),
        ],
        "documents": [
            dict(id="doc-1", customer_id="c-1", kind="driving licence", number="MARCH-7702", added="2025-02-11"),
            dict(id="doc-2", customer_id="c-2", kind="passport", number="X4410927", added="2025-05-30"),
        ],
        "notes": [dict(id="n-1", customer_id="c-1", by="staff:u-3", at="2025-06-02T08:15:00",
                       text="Prefers delivery before seven. Yard gate code is on the drop sheet.")],
        "depots": [dict(id=i, name=name, address=address, hours=hours, open=True) for i, name, address, hours in DEPOTS],
        "rotas": [dict(id="ro-1", depot_id="d-1", week="2025-W41",
                       shifts=[{"day": "mon", "who": "Jory Petherick", "from": "06:30", "to": "14:30"},
                               {"day": "mon", "who": "Bettina Achterberg", "from": "09:30", "to": "18:00"}])],
        "equipment": [dict(id=i, sku=sku, name=name, day_rate=rate, value=value, depot_id=depot, state="ready")
                      for i, sku, name, rate, value, depot in EQUIPMENT],
        "stock": [dict(id=f"st-{n}", depot_id=depot, sku=sku, count=count)
                  for n, (depot, sku, count) in enumerate(STOCK, 1)],
        "bookings": [
            dict(id="b-1", customer_id="c-1", item_id="e-4", start="2025-10-06", end="2025-10-10", status="reserved",
                 total="173.88", discount=None),
            dict(id="b-2", customer_id="c-2", item_id="e-8", start="2025-10-02", end="2025-10-03", status="out",
                 total="212.96", discount=None),
            dict(id="b-3", customer_id="c-1", item_id="e-3", start="2025-09-15", end="2025-09-16", status="returned",
                 total="91.96", discount=None),
        ],
        "invoices": [
            dict(id="inv-1", customer_id="c-1", booking_id="b-3", net="76.00", vat="15.96", total="91.96", status="sent",
                 issued="2025-09-17", sent_to=["tilda@marchbank-roofing.example"]),
            dict(id="inv-2", customer_id="c-2", booking_id="b-2", net="176.00", vat="36.96", total="212.96",
                 status="open", issued="2025-10-03", sent_to=[]),
        ],
        "payments": [dict(id="pay-1", invoice_id="inv-1", customer_id="c-1", amount="50.00", kind="payment",
                          at="2025-09-20T10:02:00", reference="PSP-88120")],
        "discounts": [dict(id="dis-1", code="AUTUMN10", sku="CHP-90", percent=10, until="2025-11-30")],
        "keys": [dict(id="k-1", name="till system", secret="", revoked=True, created="2024-01-08")],
        "audit": [dict(id="a-1", at="2025-09-17T09:00:00", by="finance:u-5", action="invoice.issue", target="inv-1")],
    }

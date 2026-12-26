"""Customers, their identity documents and our notes about them."""
from hire.access import permission, requires
from hire.http import BadRequest, Conflict, NotFound, Response
from hire.routing import Group

group = Group("/v1/customers", default=permission("customers.read"))

CONTACT_FIELDS = ("name", "email", "phone", "address")
DOCUMENT_KINDS = ("driving licence", "passport", "identity card", "company register")


def load(request, customer_id):
    customer = request.store.customers.get(customer_id)
    if customer is None:
        raise NotFound("no such customer")
    return customer


@group.get()
@requires("customers.search")
def search_customers(request):
    words = request.query.get("q", "").lower().split()
    found = [c for c in request.store.customers.find()
             if all(any(w in str(c[f]).lower() for f in CONTACT_FIELDS) for w in words)]
    return Response({"customers": found, "count": len(found)})


@group.post()
@requires("customers.create")
def register_customer(request):
    email = request.field("email").strip().lower()
    if request.store.customers.first(email=email):
        raise Conflict("a customer with this email exists")
    customer = request.store.customers.add(name=request.field("name"), email=email, phone=request.field("phone"),
                                           address=request.field("address"),
                                           trade=request.field("trade", bool, required=False, default=False))
    request.store.note(request, "customer.create", customer["id"])
    return Response(customer, 201)


@group.get("/{customer_id}")
def show_customer(request, customer_id):
    request.caller.must_own(customer_id)
    customer = load(request, customer_id)
    open_bookings = [b["id"] for b in request.store.bookings.find(customer_id=customer_id) if b["status"] != "returned"]
    return Response({**customer, "open_bookings": open_bookings})


@group.patch("/{customer_id}")
@requires("customers.contact")
def change_contact(request, customer_id):
    request.caller.must_own(customer_id)
    customer = load(request, customer_id)
    changes = {f: request.field(f) for f in CONTACT_FIELDS if f in request.body}
    if not changes:
        raise BadRequest("nothing to change")
    customer.update(changes)
    request.store.note(request, "customer.contact", customer_id)
    return Response(customer)


@group.delete("/{customer_id}")
def erase_customer(request, customer_id):
    """Takes the personal data out and leaves the bookings and invoices, which the law makes us keep."""
    request.caller.need("customers.erase")
    customer = load(request, customer_id)
    if any(b["status"] == "out" for b in request.store.bookings.find(customer_id=customer_id)):
        raise Conflict("the customer still has equipment out")
    customer.update(name="erased", email="", phone="", address="", trade=False)
    for table in (request.store.documents, request.store.notes):
        for row in table.find(customer_id=customer_id):
            table.remove(row["id"])
    request.store.note(request, "customer.erase", customer_id)
    return Response(status=204)


@group.get("/{customer_id}/documents")
@requires("customers.documents")
def list_documents(request, customer_id):
    request.caller.must_own(customer_id)
    load(request, customer_id)
    return Response({"documents": request.store.documents.find(customer_id=customer_id)})


@group.post("/{customer_id}/documents")
@requires("customers.documents", "customers.upload")
def add_document(request, customer_id):
    request.caller.must_own(customer_id)
    load(request, customer_id)
    kind = request.field("kind")
    if kind not in DOCUMENT_KINDS:
        raise BadRequest("unknown kind of document", field="kind")
    document = request.store.documents.add(customer_id=customer_id, kind=kind, number=request.field("number"),
                                           added=request.store.today().isoformat())
    request.store.note(request, "document.add", document["id"])
    return Response({"id": document["id"], "kind": kind}, 201)


@group.get("/{customer_id}/notes")
@requires("customers.notes")
def list_notes(request, customer_id):
    load(request, customer_id)
    return Response({"notes": request.store.notes.find(customer_id=customer_id)})


@group.post("/{customer_id}/notes")
@requires("customers.notes")
def add_note(request, customer_id):
    load(request, customer_id)
    note = request.store.notes.add(customer_id=customer_id, by=request.caller.label(),
                                   at=request.store.now().isoformat(), text=request.field("text"))
    return Response(note, 201)

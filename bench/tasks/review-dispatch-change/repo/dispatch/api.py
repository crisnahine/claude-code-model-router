"""Request handlers."""
from . import manifests, orders


def tenant_scoped(fn):
    def wrapper(request):
        request.tenant = request.session["tenant"]
        return fn(request)
    return wrapper


@tenant_scoped
def list_orders(request):
    return manifests.orders_for(request.tenant)


@tenant_scoped
def cancel_order(request):
    order = next(o for o in manifests.orders_for(request.tenant) if o["id"] == request.body["id"])
    return orders.cancel(order)


def export_manifest(request):
    tenant = request.body["tenant"]
    return manifests.build(tenant)

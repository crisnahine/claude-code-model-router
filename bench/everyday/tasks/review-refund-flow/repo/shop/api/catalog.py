"""The catalogue over HTTP. Anybody can read it."""
from shop import catalog, money, stock
from shop.api.http import Response


def _view(conn, product):
    level = stock.level(conn, product.sku)
    return {
        "sku": product.sku,
        "title": product.title,
        "price": product.price,
        "price_text": money.format_amount(product.price, product.currency),
        "currency": product.currency,
        "available": "no" if level <= 0 else "few" if level <= product.reorder_at else "yes",
    }


def get_product(app, request, sku):
    return Response(200, _view(app.conn, catalog.find(app.conn, sku)))


def search_products(app, request):
    found = catalog.search(app.conn, request.query.get("q", ""))
    return Response(200, {"products": [_view(app.conn, product) for product in found]})

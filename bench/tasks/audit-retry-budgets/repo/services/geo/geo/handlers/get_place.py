"""GET /places/{place_id}: returns one place."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.address_check import AddressCheckClient
from ..clients.maps_api import MapsApiClient
from ..events import publish
from ..models import Place
from ..store import PlaceStore
from ..validation import require_fields, validate_place


class GetPlaceHandler(Handler):
    route = "GET /places/{place_id}"
    deadline_ms = 6600

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PlaceStore(ctx.database)
        self.addresses = AddressCheckClient(ctx)
        self.maps = MapsApiClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, place_id=request.params["place_id"])
        place = Place.from_dict(body)
        address = self.maps.geocode_address({"place_id": place.place_id})
        place.status = address.get("status", place.status)
        matrix = self.maps.route_matrix({"place_id": place.place_id, "country": place.country})
        self.log.info("route_matrix for %s: %s", place.place_id, matrix.get("status"))
        if place.is_final():
            self.log.info("%s is final, leaving it as it is", place.label())
        for item in body.get("items", []):
            self.addresses.verify_address({"place_id": place.place_id, "item": item})
        if place.status == "closed":
            raise Conflict("place %s is closed" % place.place_id)
        return self.respond(200, place.to_dict())

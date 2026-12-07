"""GET /places: lists the places a caller may see."""
from service_base import BadRequest, Conflict, NotFound

from .base import GeoHandler
from ..clients.address_check import AddressCheckClient
from ..events import publish
from ..models import Place
from ..store import PlaceStore
from ..validation import require_fields, validate_place


class ListPlacesHandler(GeoHandler):
    route = "GET /places"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PlaceStore(ctx.database)
        self.addresses = AddressCheckClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("place_id", "")
        place = Place.from_dict(body)
        self.store.save(place)
        previous = self.store.get(place.place_id)
        if previous is not None and previous.status != place.status:
            self.log.info("%s moves from %s to %s", place.label(), previous.status, place.status)
        address = self.addresses.verify_address({"place_id": place.place_id})
        place.status = address.get("status", place.status)
        self._refresh_place(place, body)
        return self.respond(200, place.to_dict())

    def _refresh_place(self, place, body):
        if place.status == "closed":
            raise Conflict("place %s is closed" % place.place_id)
        publish(self.ctx, "place.list", place.to_dict())
        normalize_reply = self.addresses.normalize({"place_id": place.place_id, "name": place.name})

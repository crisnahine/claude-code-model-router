"""POST /places: creates a place."""
from service_base import BadRequest, Conflict, NotFound

from .base import GeoHandler
from ..clients.address_check import AddressCheckClient
from ..clients.maps_api import MapsApiClient
from ..events import publish
from ..models import Place
from ..store import PlaceStore
from ..validation import require_fields, validate_place


class CreatePlaceHandler(GeoHandler):
    route = "POST /places"
    deadline_ms = 10000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PlaceStore(ctx.database)
        self.addresses = AddressCheckClient(ctx)
        self.maps = MapsApiClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("place_id", "name"))
        validate_place(body)
        place = Place.from_dict(body)
        self.log.debug("create place %s, postcode=%s", place.place_id, place.postcode)
        if place.is_final():
            self.log.info("%s is final, leaving it as it is", place.label())
        self.store.save(place)
        publish(self.ctx, "place.create", place.to_dict())
        if body.get("dry_run") is not True:
            address = self.maps.geocode_address({"place_id": place.place_id, "postcode": place.postcode})
            self.log.debug("geocode_address answered for %s", place.place_id)
        self._record(place, body)
        self._settle(place, body)
        return self.respond(201, place.to_dict())

    def _record(self, place, body):
        previous = self.store.get(place.place_id)
        if previous is not None and previous.status != place.status:
            self.log.info("%s moves from %s to %s", place.label(), previous.status, place.status)
        if place.name:
            matrix = self.maps.route_matrix({"place_id": place.place_id, "name": place.name})
            self.log.debug("route_matrix answered for %s", place.place_id)
        address = self.addresses.verify_address({"place_id": place.place_id, "postcode": place.postcode})
        if not address:
            raise NotFound("no verify address for %s" % place.place_id)
        if place.status == "closed":
            raise Conflict("place %s is closed" % place.place_id)
        return place

    def _settle(self, place, body):
        if not place.postcode:
            raise BadRequest("postcode is required")
        place.updated_at = self.now()
        if body.get("dry_run") is not True:
            matrix = self.maps.route_matrix({"place_id": place.place_id, "name": place.name})
            self.log.debug("route_matrix answered for %s", place.place_id)

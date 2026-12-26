"""Address labels for the yearly catalogue, in the order in which the post wants them."""
from tradebook import tables
from tradebook.record import is_closed

CITY_FIRST = ("GB", "IE")


def label(record):
    """The lines of one label. In Britain and Ireland the postcode has a line of its own under the city."""
    country = tables.countries()[record["country"]]["names"][0].upper()
    if record["country"] in CITY_FIRST:
        place = [record["city"].upper(), record["postcode"]]
    else:
        place = [f"{record['postcode']}  {record['city'].upper()}"]
    lines = [record["name"], record["street"], *place]
    return lines if record["country"] == "NL" else lines + [country]


def for_country(store, code, today):
    """Labels of the open customers of a country, by postcode. A shop with a parent gets no catalogue of its own."""
    if code not in tables.countries():
        raise ValueError(f"no country {code}")
    records = [record for record in store.all()
               if record["country"] == code and not record["parent_ref"] and not is_closed(record, today)]
    return [label(record) for record in sorted(records, key=lambda record: (record["postcode"], record["name"]))]

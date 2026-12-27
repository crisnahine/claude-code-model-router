"""The machines list, the card of one machine, and the workshop's board."""
from hirebook.queries import assets, booking_lines, catalogue, faults, inspections, workshop

PAGE_SIZE = 50


def page(conn, user, number, all_depots=False):
    rows = assets.page(conn, max(number, 1), PAGE_SIZE, None if all_depots else user["depot_id"])
    return 200, {"machines": rows, "more": len(rows) == PAGE_SIZE}


def scan(conn, user, code):
    machine = assets.by_serial(conn, code)
    if machine:
        return 200, {"machine": machine}
    close = assets.by_serial_typed(conn, code)
    return (200, {"machine": close[0]}) if len(close) == 1 else (404, {"error": "No such machine."})


def card(conn, user, asset_id):
    return 200, {"machine": assets.get(conn, asset_id), "last_hire": booking_lines.last_hire(conn, asset_id),
                 "last_inspection": inspections.last_of_asset(conn, asset_id),
                 "faults": faults.open_for_asset(conn, asset_id)}


def card_history(conn, user, asset_id):
    return 200, {"hires": booking_lines.history_of_asset(conn, asset_id), "jobs": workshop.for_asset(conn, asset_id),
                 "faults": faults.all_for_asset(conn, asset_id), "repairs": workshop.cost_of_repairs(conn, asset_id)}


def board(conn, user):
    return 200, {"in_progress": workshop.in_progress(conn, user["depot_id"]), "new": faults.oldest_new(conn),
                 "severe": faults.severe(conn)}


def report_fault(conn, user, asset_id, severity, description):
    if not 1 <= severity <= 5 or not description.strip():
        return 400, {"error": "A fault needs a severity from 1 to 5 and a description."}
    fault_id = faults.add(conn, asset_id, severity, description.strip(), user["user_id"])
    if severity >= 4:
        assets.set_status(conn, [asset_id], "workshop")
    return 201, {"id": fault_id}


def models(conn, user, text):
    return 200, {"models": catalogue.search_models(conn, text)}

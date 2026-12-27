"""What can go wrong for the caller."""

STATUS = {
    "bad_request": 400, "no_token": 401, "not_allowed": 403, "not_found": 404, "method_not_allowed": 405, "lane_full": 409,
    "club_lane": 409, "slot_over": 409, "already_cancelled": 409, "pass_empty": 409, "visited_today": 409, "internal": 500,
}


class ApiError(Exception):
    """An error with one of the codes in docs/http-api.md."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message, self.status = code, message, STATUS[code]


class SettingsError(Exception):
    """The settings don't make sense. Lanebook doesn't start with them."""

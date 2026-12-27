"""What the API refuses. The server turns it into a status and a JSON body."""


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(f"{code}: {message}")
        self.status = status
        self.code = code
        self.message = message


def bad(code, message):
    return ApiError(400, code, message)


def missing(what, number):
    return ApiError(404, "not_found", f"There is no {what} {number}.")


def conflict(message):
    return ApiError(409, "conflict", message)

"""Everything that Meterhouse refuses, by code. docs/errors.md has the same table for people outside."""

CATALOGUE = {
    "not_signed_in": (401, "Sign in first: the token is missing, unknown or out of date."),
    "not_allowed": (403, "Your role doesn't include this."),
    "unknown_path": (404, "There is nothing at this address."),
    "unknown_site": (404, "There is no site with the code {site}."),
    "unknown_document": (404, "There is no document {id} at this site."),
    "unknown_method": (405, "This address doesn't take {method}."),
    "site_closed": (409, "The site was closed on {day}, so nothing can be added to it."),
    "too_large": (413, "The file is larger than {limit} MB."),
    "wrong_type": (415, "We can't take a file of type {type} here. Send one of: {allowed}."),
    "bad_query": (400, "{problem}"),
    "not_utf8": (422, "The file isn't in UTF-8. Save it again with that encoding."),
    "empty_file": (422, "There is nothing in the file that we could take in."),
    "wrong_header": (422, "These columns are missing from the header line: {missing}."),
    "bad_row": (422, "{problem}"),
}


class Refused(Exception):
    """A request that gets an answer other than 200, with the code of the reason and, in a file, the line."""

    def __init__(self, code, line=None, **values):
        self.code = code
        self.line = line
        self.status, text = CATALOGUE[code]
        self.message = text.format(**values)
        super().__init__(f"{code}: {self.message}")

    def payload(self):
        return {"error": self.code, "message": self.message, "line": self.line}

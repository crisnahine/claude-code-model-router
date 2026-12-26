"""What our two providers want to be sent. The addresses and the time we give them are in the settings."""
from urllib.parse import quote


class Monteveil:
    """Version 3 of their API."""
    name = "monteveil"

    def __init__(self, transport, account: dict, timeouts: dict):
        self._transport = transport
        self._base = account["base_url"]
        self._secret = account.get("secret", "")
        self._timeouts = timeouts

    def _send(self, operation: str, method: str, path: str, body=None, key: str = None) -> dict:
        headers = {"Authorization": f"Bearer {self._secret}"}
        if key:
            headers["Idempotency-Key"] = key
        read = self._timeouts["operations"].get(operation, self._timeouts["read"])
        return self._transport.send(self.name, method, self._base + path, headers, body, (self._timeouts["connect"], read))

    def sale(self, amount: int, card_token: str, key: str) -> str:
        """Take money from a card in one step. The id of the sale."""
        return self._send("sale", "POST", "/v3/sales", {"amount": amount, "card": card_token, "capture": True}, key)["id"]

    def authorise(self, amount: int, card_token: str, key: str) -> str:
        """Reserve an amount on a card. The id of the reservation."""
        return self._send("authorise", "POST", "/v3/authorisations", {"amount": amount, "card": card_token}, key)["id"]

    def capture(self, authorisation: str, key: str) -> str:
        """Collect what was reserved. The id of the sale."""
        return self._send("capture", "POST", f"/v3/authorisations/{authorisation}/capture", {}, key)["id"]

    def release(self, key: str) -> None:
        """Give up a reservation, by the key it was asked for with. It is no error if there is none."""
        self._send("release", "POST", "/v3/authorisations/release", {"key": key})

    def charge_mandate(self, mandate: str, amount: int, reference: str) -> str:
        """Collect by direct debit. Each request is a new collection."""
        body = {"amount": amount, "text": f"Brinefold Baths {reference}"}
        return self._send("mandate", "POST", f"/v3/mandates/{quote(mandate)}/collections", body)["id"]

    def look_up(self, key: str):
        """The id of the sale that was asked for with a key, or None if they never got such a request."""
        return self._send("lookup", "GET", f"/v3/sales?key={quote(key)}").get("id")

    def look_up_collection(self, mandate: str, reference: str):
        """The id of a collection by the reference in its text, or None. They book collections overnight, so this can say
        None on the day itself."""
        text = quote(f"Brinefold Baths {reference}")
        return self._send("lookup", "GET", f"/v3/mandates/{quote(mandate)}/collections?text={text}").get("id")


class Cardanell:
    """Our second provider. It takes a sale into its books at once and collects at night."""
    name = "cardanell"

    def __init__(self, transport, account: dict, timeouts: dict):
        self._transport = transport
        self._base = account["base_url"]
        self._merchant = account["merchant"]
        self._secret = account.get("secret", "")
        self._timeouts = timeouts

    def _send(self, path: str, body: dict) -> dict:
        headers = {"X-Merchant": self._merchant, "X-Secret": self._secret}
        waits = (self._timeouts["connect"], self._timeouts["read"])
        return self._transport.send(self.name, "POST", self._base + path, headers, body, waits)

    def sale(self, amount: int, card_token: str, key: str) -> str:
        """Hand in a sale. The number of the slip, by which their nightly file refers to it."""
        return self._send("/gate/slips", {"cents": amount, "token": card_token, "unique": key})["slip"]

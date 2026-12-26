"""Who may use the proxy: the client's address first, then its token."""
import hmac
import ipaddress

# An address that failed too often waits this long, in milliseconds.
SHUT_OUT = 15 * 60 * 1000


def within(address, networks):
    client = ipaddress.ip_address(address)
    for text in networks:
        network = ipaddress.ip_network(text, strict=False)
        if client.version == network.version and client in network:
            return True
    return False


def read_tokens(path):
    """{token: name} of a token file, one "name token" on each line."""
    tokens = {}
    with open(path, encoding="utf-8") as file:
        for line in file:
            parts = line.split("#", 1)[0].split()
            if len(parts) == 2:
                tokens[parts[1]] = parts[0]
    return tokens


class Gate:
    def __init__(self, settings, tokens=None):
        self.settings = settings
        self.tokens = tokens or {}
        self.failures = {}

    def name_of(self, token):
        for known, name in self.tokens.items():
            if hmac.compare_digest(known.encode(), token.encode()):
                return name
        return None

    def shut_out(self, address, now):
        count, last = self.failures.get(address, (0, 0))
        if now - last >= SHUT_OUT:
            self.failures.pop(address, None)
            return False
        return count >= self.settings["access.max_failures"]

    def decide(self, address, token, now):
        """("ok", name or None), or ("refused", reason)."""
        if within(address, self.settings["access.deny"]) or not within(address, self.settings["access.allow"]):
            return "refused", "address"
        if self.shut_out(address, now):
            return "refused", "too many failures"
        if token is None:
            return ("ok", None) if self.settings["access.anonymous_read"] else ("refused", "token needed")
        name = self.name_of(token)
        if name is None:
            count, _ = self.failures.get(address, (0, 0))
            self.failures[address] = (count + 1, now)
            return "refused", "unknown token"
        self.failures.pop(address, None)
        return "ok", name

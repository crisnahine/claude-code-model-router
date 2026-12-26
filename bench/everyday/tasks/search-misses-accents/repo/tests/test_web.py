import json
from urllib.parse import urlencode

from oarlist.web import App
from tests.helpers import WithRegister


class Web(WithRegister):
    def get(self, path, **asked):
        said = []
        body = App(self.folder)({"REQUEST_METHOD": "GET", "PATH_INFO": path, "QUERY_STRING": urlencode(asked)},
                                lambda status, headers: said.append(status))
        return int(said[0][:3]), json.loads(b"".join(body))

    def test_the_search(self):
        status, found = self.get("/members", q="Käthe")
        self.assertEqual((status, found), (200, [{"number": "M0005", "name": "Käthe Jäkelin", "club": "VEL", "town": "Ambry", "left": None}]))
        self.assertEqual(self.get("/members")[1], [])

    def test_former_members(self):
        self.assertEqual(len(self.get("/members", q="halvor")[1]), 1)
        self.assertEqual(self.get("/members", q="halvor", former=1)[1][1]["left"], "2025-12-31")

    def test_one_member(self):
        self.assertEqual(self.get("/members/M0001")[1]["name"], "Ingeborg Halvorsen")
        self.assertEqual(self.get("/members/M0004")[0], 404)

    def test_the_gate(self):
        self.assertEqual(self.get("/gate/HALV-0001-G")[1], {"opens": True})
        self.assertEqual(self.get("/gate/HALV-0001-A")[1], {"opens": False})

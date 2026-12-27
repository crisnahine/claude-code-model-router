import io
import json
import unittest

from lanebook.errors import SettingsError
from lanebook.http.server import wsgi
from tests.helpers import call, fine, make_app


class Requests(unittest.TestCase):
    def test_no_such_route_or_method(self):
        app = make_app()
        self.assertEqual(call(app, "GET", "/lanes")[1]["error"]["code"], "not_found")
        self.assertEqual(call(app, "DELETE", "/pools")[1]["error"]["code"], "method_not_allowed")

    def test_a_fault_of_ours_keeps_its_details(self):
        app, log = make_app(), []
        app.log = log.append
        app.store.db.close()
        status, data = call(app, "GET", "/pools/mill/slots", day="2026-12-07")
        self.assertEqual((status, data["error"]), (500, {"code": "internal", "message": "something went wrong here"}))
        self.assertIn("ProgrammingError", log[0])

    def test_through_the_server(self):
        seen = []
        environ = {"REQUEST_METHOD": "GET", "PATH_INFO": "/pools/mill/slots", "QUERY_STRING": "day=2026-12-07", "wsgi.input": io.BytesIO()}
        body = b"".join(wsgi(make_app())(environ, lambda status, headers: seen.append((status, dict(headers)))))
        self.assertEqual(json.loads(body)["day"], "2026-12-07")
        self.assertEqual(seen[0][0], "200 OK")
        self.assertEqual(seen[0][1]["Cache-Control"], "no-store")


class Start(unittest.TestCase):
    def test_each_dependency_has_a_probe(self):
        app = make_app()
        with self.assertRaises(SettingsError):
            type(app)(app.settings, app.store, app.clock, {"database": fine, "sauna": fine}, {})
        with self.assertRaises(SettingsError):
            type(app)(app.settings, app.store, app.clock, {}, {})


if __name__ == "__main__":
    unittest.main()

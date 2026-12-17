import unittest

import httpkit
from fakes import ScriptedTransport


def rows(n):
    return [{"id": i} for i in range(1, n + 1)]


class TestClient(unittest.TestCase):
    def test_get_returns_the_body(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": httpkit.Reply(200, {"v": 1})}))
        self.assertEqual(client.get("/a"), {"v": 1})

    def test_a_404_raises_not_found(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": httpkit.Reply(404)}))
        with self.assertRaises(httpkit.NotFoundError):
            client.get("/a")

    def test_other_4xx_raise_a_status_error_that_is_not_a_server_error(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": httpkit.Reply(409)}))
        with self.assertRaises(httpkit.HttpStatusError) as caught:
            client.get("/a")
        self.assertNotIsInstance(caught.exception, httpkit.ServerError)
        self.assertEqual(caught.exception.status, 409)

    def test_the_timeout_is_passed_on_in_milliseconds_and_a_call_can_replace_it(self):
        transport = ScriptedTransport({"/a": httpkit.Reply(200)})
        client = httpkit.Client("http://x", timeout=2500, transport=transport)
        client.get("/a")
        client.get("/a", timeout=40)
        self.assertEqual([r.timeout_ms for r in transport.requests], [2500, 40])

    def test_a_timeout_must_be_a_positive_number(self):
        for bad in (0, -1, "3", True, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                httpkit.Client("http://x", timeout=bad)

    def test_a_transport_timeout_raises_request_timeout(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": TimeoutError()}))
        with self.assertRaises(httpkit.RequestTimeout):
            client.get("/a")

    def test_a_dropped_connection_raises_connect_error(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": ConnectionResetError()}))
        with self.assertRaises(httpkit.ConnectError):
            client.get("/a")

    def test_there_are_no_retries_unless_asked_for(self):
        transport = ScriptedTransport({"/a": [ConnectionError(), httpkit.Reply(200)]})
        client = httpkit.Client("http://x", transport=transport)
        with self.assertRaises(httpkit.ConnectError):
            client.get("/a")
        self.assertEqual(len(transport.requests), 1)

    def test_retries_resend_after_a_failure_and_stop_when_they_run_out(self):
        transport = ScriptedTransport({"/a": [ConnectionError(), httpkit.Reply(500), httpkit.Reply(200, {"ok": 1})]})
        self.assertEqual(httpkit.Client("http://x", retries=2, transport=transport).get("/a"), {"ok": 1})
        transport = ScriptedTransport({"/a": ConnectionError()})
        with self.assertRaises(httpkit.ConnectError):
            httpkit.Client("http://x", retries=3, transport=transport).get("/a")
        self.assertEqual(len(transport.requests), 4)

    def test_a_404_is_not_retried(self):
        transport = ScriptedTransport({"/a": httpkit.Reply(404)})
        with self.assertRaises(httpkit.NotFoundError):
            httpkit.Client("http://x", retries=3, transport=transport).get("/a")
        self.assertEqual(len(transport.requests), 1)


class TestPages(unittest.TestCase):
    def listing(self):
        return ScriptedTransport({"/l": [httpkit.Reply(200, {"items": rows(2), "next_cursor": "c1"}),
                                         httpkit.Reply(200, {"items": rows(1), "next_cursor": None})]})

    def test_get_all_returns_one_page_and_its_cursor(self):
        client = httpkit.Client("http://x", transport=self.listing())
        page = client.get_all("/l")
        self.assertEqual((len(page), page.cursor), (2, "c1"))

    def test_the_cursor_goes_back_as_a_parameter(self):
        transport = self.listing()
        client = httpkit.Client("http://x", transport=transport)
        client.get_all("/l", {"status": "open"}, cursor="c1")
        self.assertEqual(transport.requests[0].params, {"status": "open", "cursor": "c1"})

    def test_pages_walks_to_the_last_page(self):
        client = httpkit.Client("http://x", transport=self.listing())
        self.assertEqual([len(p) for p in client.pages("/l")], [2, 1])

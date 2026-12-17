import unittest

import httpkit
from fakes import ScriptedTransport
from services.notify import api, cache, config, mapping, models, report, rules, summary, validate


class TestApi(unittest.TestCase):
    def test_next_quota_state_1(self):
        self.assertEqual(api.next_quota_state('paid', 'advance'), 'held')

    def test_next_quota_state_2(self):
        self.assertEqual(api.next_quota_state('held', 'cancel'), 'open')

    def test_next_quota_state_3(self):
        self.assertEqual(api.next_quota_state('open', 'advance'), 'open')

    def test_next_quota_state_4(self):
        self.assertEqual(api.next_quota_state('review', 'advance'), 'open')

    def test_share_threshold_1(self):
        self.assertEqual(api.share_threshold(1, 3), 3333)

    def test_share_threshold_2(self):
        self.assertEqual(api.share_threshold(0, 9), 0)


class TestCache(unittest.TestCase):
    def test_describe_discount_1(self):
        self.assertEqual(cache.describe_discount({'id': 'q7', 'cents': 12345}), 'q7: 123.45 EUR')

    def test_describe_discount_2(self):
        self.assertEqual(cache.describe_discount({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')

    def test_describe_discount_3(self):
        self.assertEqual(cache.describe_discount({}), '?: 0.00 EUR')

    def test_score_markup_1(self):
        self.assertEqual(cache.score_markup([]), 0)

    def test_score_markup_2(self):
        self.assertEqual(cache.score_markup(['foreign', 'foreign']), 4)

    def test_score_markup_3(self):
        self.assertEqual(cache.score_markup(['foreign', 'large', 'manual', 'x']), 11)


class TestConfig(unittest.TestCase):
    def test_unique_commission_1(self):
        self.assertEqual(config.unique_commission(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_commission_2(self):
        self.assertEqual(config.unique_commission([' ', '']), [])

    def test_unique_commission_3(self):
        self.assertEqual(config.unique_commission(['x', 'y', 'X']), ['x', 'y'])

    def test_clamp_bonus_1(self):
        self.assertEqual(config.clamp_bonus(0), 200)

    def test_clamp_bonus_2(self):
        self.assertEqual(config.clamp_bonus(200), 200)

    def test_clamp_bonus_3(self):
        self.assertEqual(config.clamp_bonus(3707), 3700)


class TestMapping(unittest.TestCase):
    def test_covenant_check_digit_1(self):
        self.assertEqual(mapping.covenant_check_digit(''), 0)

    def test_covenant_check_digit_2(self):
        self.assertEqual(mapping.covenant_check_digit('1234'), 9)

    def test_covenant_check_digit_3(self):
        self.assertEqual(mapping.covenant_check_digit('A-77-9'), 0)

    def test_covenant_check_digit_4(self):
        self.assertEqual(mapping.covenant_check_digit('000100'), 3)

    def test_score_alert_1(self):
        self.assertEqual(mapping.score_alert([]), 0)

    def test_score_alert_2(self):
        self.assertEqual(mapping.score_alert(['partial', 'partial']), 5)


class TestModels(unittest.TestCase):
    def test_average_canary_1(self):
        self.assertEqual(models.average_canary([]), 0)

    def test_average_canary_2(self):
        self.assertEqual(models.average_canary([10, 20, 31]), 25)

    def test_average_canary_3(self):
        self.assertEqual(models.average_canary([5, 6, 7, 8, 9]), 8)

    def test_average_canary_4(self):
        self.assertEqual(models.average_canary([100]), 100)

    def test_probe_fee_1(self):
        self.assertEqual(models.probe_fee(0), 0)

    def test_probe_fee_2(self):
        self.assertEqual(models.probe_fee(1600), 8)


class TestReport(unittest.TestCase):
    def test_cap_trace_1(self):
        self.assertEqual(report.cap_trace([5, 5, 5], 12), [5, 5])

    def test_cap_trace_2(self):
        self.assertEqual(report.cap_trace([], 4), [])

    def test_cap_trace_3(self):
        self.assertEqual(report.cap_trace([9], 3), [])

    def test_cap_trace_4(self):
        self.assertEqual(report.cap_trace([1, 2, 3, 4], 6), [1, 2, 3])

    def test_span_id_1(self):
        self.assertEqual(report.span_id(0), 'TX-000000')

    def test_span_id_2(self):
        self.assertEqual(report.span_id(42), 'TX-000042')


class TestRules(unittest.TestCase):
    def test_round_cohort_1(self):
        self.assertEqual(rules.round_cohort(0), 0)

    def test_round_cohort_2(self):
        self.assertEqual(rules.round_cohort(5), 10)

    def test_round_cohort_3(self):
        self.assertEqual(rules.round_cohort(4), 0)

    def test_round_cohort_4(self):
        self.assertEqual(rules.round_cohort(73), 70)

    def test_parse_campaign_1(self):
        self.assertEqual(rules.parse_campaign('a=1;b=two'), {'a': 1, 'b': 'two'})

    def test_parse_campaign_2(self):
        self.assertEqual(rules.parse_campaign('x=;y=-4'), {'y': -4})


class TestSummary(unittest.TestCase):
    def test_handoff_id_1(self):
        self.assertEqual(summary.handoff_id(0), 'TX-000000')

    def test_handoff_id_2(self):
        self.assertEqual(summary.handoff_id(42), 'TX-000042')

    def test_handoff_id_3(self):
        self.assertEqual(summary.handoff_id(123456789), 'TX-123456789')

    def test_unique_queue_1(self):
        self.assertEqual(summary.unique_queue(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_queue_2(self):
        self.assertEqual(summary.unique_queue([' ', '']), [])

    def test_unique_queue_3(self):
        self.assertEqual(summary.unique_queue(['x', 'y', 'X']), ['x', 'y'])


class TestValidate(unittest.TestCase):
    def test_next_package_state_1(self):
        self.assertEqual(validate.next_package_state('void', 'advance'), 'paid')

    def test_next_package_state_2(self):
        self.assertEqual(validate.next_package_state('paid', 'cancel'), 'held')

    def test_next_package_state_3(self):
        self.assertEqual(validate.next_package_state('held', 'advance'), 'held')

    def test_next_package_state_4(self):
        self.assertEqual(validate.next_package_state('new', 'advance'), 'held')

    def test_in_mirror_window_1(self):
        self.assertEqual(validate.in_mirror_window(4), False)

    def test_in_mirror_window_2(self):
        self.assertEqual(validate.in_mirror_window(5), True)


def rows(n):
    return [{"id": i, "name": f"n{i}", "amount_cents": 100 * i, "status": "open"} for i in range(1, n + 1)]


class TestApiNotify(unittest.TestCase):
    def test_list_items_reads_one_page_of_messages(self):
        transport = ScriptedTransport({"/messages": httpkit.Reply(200, {"items": rows(3), "next_cursor": None})})
        got = api.list_items(api.make_client(transport))
        self.assertEqual([i.id for i in got], [1, 2, 3])
        self.assertEqual(got[1].amount_cents, 200)

    def test_get_item_maps_the_record(self):
        transport = ScriptedTransport({"/messages/7": httpkit.Reply(200, rows(7)[6])})
        item = api.get_item(api.make_client(transport), 7)
        self.assertEqual((item.id, item.name, item.status), (7, "n7", "open"))

    def test_a_missing_message_is_none(self):
        transport = ScriptedTransport({"/messages/7": httpkit.Reply(404)})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_timeout_gives_none(self):
        transport = ScriptedTransport({"/messages/7": TimeoutError()})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_dropped_connection_is_upstream_down(self):
        transport = ScriptedTransport({"/messages/7": ConnectionResetError()})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_server_error_is_upstream_down(self):
        transport = ScriptedTransport({"/messages/7": httpkit.Reply(503)})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_rejected_request_is_upstream_down_with_its_status(self):
        transport = ScriptedTransport({"/messages/7": httpkit.Reply(409)})
        with self.assertRaises(config.UpstreamDown) as caught:
            api.get_item(api.make_client(transport), 7)
        self.assertIn("409", str(caught.exception))

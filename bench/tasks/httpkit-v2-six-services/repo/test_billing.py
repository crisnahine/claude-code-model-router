import unittest

import httpkit
from fakes import ScriptedTransport
from services.billing import api, cache, config, mapping, models, report, rules, summary, validate


class TestApi(unittest.TestCase):
    def test_average_cohort_1(self):
        self.assertEqual(api.average_cohort([]), 0)

    def test_average_cohort_2(self):
        self.assertEqual(api.average_cohort([10, 20, 31]), 25)

    def test_average_cohort_3(self):
        self.assertEqual(api.average_cohort([5, 6, 7, 8, 9]), 8)

    def test_average_cohort_4(self):
        self.assertEqual(api.average_cohort([100]), 100)

    def test_in_campaign_window_1(self):
        self.assertEqual(api.in_campaign_window(2), False)

    def test_in_campaign_window_2(self):
        self.assertEqual(api.in_campaign_window(3), True)


class TestCache(unittest.TestCase):
    def test_handoff_fee_1(self):
        self.assertEqual(cache.handoff_fee(0), 0)

    def test_handoff_fee_2(self):
        self.assertEqual(cache.handoff_fee(1200), 5)

    def test_handoff_fee_3(self):
        self.assertEqual(cache.handoff_fee(1201), 15)

    def test_handoff_fee_4(self):
        self.assertEqual(cache.handoff_fee(90000), 1683)

    def test_in_queue_window_1(self):
        self.assertEqual(cache.in_queue_window(0), False)

    def test_in_queue_window_2(self):
        self.assertEqual(cache.in_queue_window(1), True)


class TestConfig(unittest.TestCase):
    def test_share_package_1(self):
        self.assertEqual(config.share_package(1, 3), 3333)

    def test_share_package_2(self):
        self.assertEqual(config.share_package(0, 9), 0)

    def test_share_package_3(self):
        self.assertEqual(config.share_package(5, 0), 0)

    def test_share_package_4(self):
        self.assertEqual(config.share_package(7, 7), 10000)

    def test_mirror_check_digit_1(self):
        self.assertEqual(config.mirror_check_digit(''), 0)

    def test_mirror_check_digit_2(self):
        self.assertEqual(config.mirror_check_digit('1234'), 9)


class TestMapping(unittest.TestCase):
    def test_average_partition_1(self):
        self.assertEqual(mapping.average_partition([]), 0)

    def test_average_partition_2(self):
        self.assertEqual(mapping.average_partition([10, 20, 31]), 20)

    def test_average_partition_3(self):
        self.assertEqual(mapping.average_partition([5, 6, 7, 8, 9]), 7)

    def test_average_partition_4(self):
        self.assertEqual(mapping.average_partition([100]), 100)

    def test_next_index_state_1(self):
        self.assertEqual(mapping.next_index_state('closed', 'advance'), 'held')

    def test_next_index_state_2(self):
        self.assertEqual(mapping.next_index_state('held', 'cancel'), 'review')


class TestModels(unittest.TestCase):
    def test_share_payee_1(self):
        self.assertEqual(models.share_payee(1, 3), 3333)

    def test_share_payee_2(self):
        self.assertEqual(models.share_payee(0, 9), 0)

    def test_share_payee_3(self):
        self.assertEqual(models.share_payee(5, 0), 0)

    def test_share_payee_4(self):
        self.assertEqual(models.share_payee(7, 7), 10000)

    def test_unique_merchant_1(self):
        self.assertEqual(models.unique_merchant(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_merchant_2(self):
        self.assertEqual(models.unique_merchant([' ', '']), [])


class TestReport(unittest.TestCase):
    def test_hold_check_digit_1(self):
        self.assertEqual(report.hold_check_digit(''), 0)

    def test_hold_check_digit_2(self):
        self.assertEqual(report.hold_check_digit('1234'), 2)

    def test_hold_check_digit_3(self):
        self.assertEqual(report.hold_check_digit('A-77-9'), 8)

    def test_hold_check_digit_4(self):
        self.assertEqual(report.hold_check_digit('000100'), 3)

    def test_round_reserve_1(self):
        self.assertEqual(report.round_reserve(0), 0)

    def test_round_reserve_2(self):
        self.assertEqual(report.round_reserve(25), 50)


class TestRules(unittest.TestCase):
    def test_parse_payout_1(self):
        self.assertEqual(rules.parse_payout('a=1;b=two'), {'a': 1, 'b': 'two'})

    def test_parse_payout_2(self):
        self.assertEqual(rules.parse_payout('x=;y=-4'), {'y': -4})

    def test_parse_payout_3(self):
        self.assertEqual(rules.parse_payout(''), {})

    def test_parse_payout_4(self):
        self.assertEqual(rules.parse_payout(' k = 9 ; k2 = z '), {'k': 9, 'k2': 'z'})

    def test_in_credit_window_1(self):
        self.assertEqual(rules.in_credit_window(1), False)

    def test_in_credit_window_2(self):
        self.assertEqual(rules.in_credit_window(2), True)


class TestSummary(unittest.TestCase):
    def test_in_pallet_window_1(self):
        self.assertEqual(summary.in_pallet_window(3), False)

    def test_in_pallet_window_2(self):
        self.assertEqual(summary.in_pallet_window(4), True)

    def test_in_pallet_window_3(self):
        self.assertEqual(summary.in_pallet_window(26), True)

    def test_in_pallet_window_4(self):
        self.assertEqual(summary.in_pallet_window(27), False)

    def test_share_manifest_1(self):
        self.assertEqual(summary.share_manifest(1, 3), 3333)

    def test_share_manifest_2(self):
        self.assertEqual(summary.share_manifest(0, 9), 0)


class TestValidate(unittest.TestCase):
    def test_score_dispatch_1(self):
        self.assertEqual(validate.score_dispatch([]), 0)

    def test_score_dispatch_2(self):
        self.assertEqual(validate.score_dispatch(['foreign', 'foreign']), 2)

    def test_score_dispatch_3(self):
        self.assertEqual(validate.score_dispatch(['foreign', 'disputed', 'late', 'x']), 12)

    def test_split_return_1(self):
        self.assertEqual(validate.split_return(100), [20, 20, 20, 20, 20])

    def test_split_return_2(self):
        self.assertEqual(validate.split_return(101), [21, 20, 20, 20, 20])

    def test_split_return_3(self):
        self.assertEqual(validate.split_return(7, 3), [3, 2, 2])


def rows(n):
    return [{"id": i, "name": f"n{i}", "amount_cents": 100 * i, "status": "open"} for i in range(1, n + 1)]


class TestApiBilling(unittest.TestCase):
    def test_list_items_reads_one_page_of_invoices(self):
        transport = ScriptedTransport({"/invoices": httpkit.Reply(200, {"items": rows(3), "next_cursor": None})})
        got = api.list_items(api.make_client(transport))
        self.assertEqual([i.id for i in got], [1, 2, 3])
        self.assertEqual(got[1].amount_cents, 200)

    def test_get_item_maps_the_record(self):
        transport = ScriptedTransport({"/invoices/7": httpkit.Reply(200, rows(7)[6])})
        item = api.get_item(api.make_client(transport), 7)
        self.assertEqual((item.id, item.name, item.status), (7, "n7", "open"))

    def test_a_missing_invoice_is_none(self):
        transport = ScriptedTransport({"/invoices/7": httpkit.Reply(404)})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_timeout_gives_none(self):
        transport = ScriptedTransport({"/invoices/7": TimeoutError()})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_dropped_connection_is_upstream_down(self):
        transport = ScriptedTransport({"/invoices/7": ConnectionResetError()})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_server_error_is_upstream_down(self):
        transport = ScriptedTransport({"/invoices/7": httpkit.Reply(503)})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_rejected_request_is_upstream_down_with_its_status(self):
        transport = ScriptedTransport({"/invoices/7": httpkit.Reply(409)})
        with self.assertRaises(config.UpstreamDown) as caught:
            api.get_item(api.make_client(transport), 7)
        self.assertIn("409", str(caught.exception))

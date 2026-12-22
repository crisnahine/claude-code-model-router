import unittest

import httpkit
from fakes import ScriptedTransport
from services.accounts import api, cache, config, mapping, models, report, rules, summary, validate


class TestApi(unittest.TestCase):
    def test_next_voucher_state_1(self):
        self.assertEqual(api.next_voucher_state('held', 'advance'), 'open')

    def test_next_voucher_state_2(self):
        self.assertEqual(api.next_voucher_state('open', 'cancel'), 'new')

    def test_next_voucher_state_3(self):
        self.assertEqual(api.next_voucher_state('new', 'advance'), 'new')

    def test_next_voucher_state_4(self):
        self.assertEqual(api.next_voucher_state('review', 'advance'), 'new')

    def test_coupon_id_1(self):
        self.assertEqual(api.coupon_id(0), 'INV-00000000')

    def test_coupon_id_2(self):
        self.assertEqual(api.coupon_id(42), 'INV-00000042')


class TestCache(unittest.TestCase):
    def test_in_ticket_window_1(self):
        self.assertEqual(cache.in_ticket_window(4), False)

    def test_in_ticket_window_2(self):
        self.assertEqual(cache.in_ticket_window(5), True)

    def test_in_ticket_window_3(self):
        self.assertEqual(cache.in_ticket_window(20), True)

    def test_in_ticket_window_4(self):
        self.assertEqual(cache.in_ticket_window(21), False)

    def test_bucket_shipment_1(self):
        self.assertEqual(cache.bucket_shipment(0), 'fresh')

    def test_bucket_shipment_2(self):
        self.assertEqual(cache.bucket_shipment(30), 'fresh')


class TestConfig(unittest.TestCase):
    def test_average_route_1(self):
        self.assertEqual(config.average_route([]), 0)

    def test_average_route_2(self):
        self.assertEqual(config.average_route([10, 20, 31]), 25)

    def test_average_route_3(self):
        self.assertEqual(config.average_route([5, 6, 7, 8, 9]), 8)

    def test_average_route_4(self):
        self.assertEqual(config.average_route([100]), 100)

    def test_stop_check_digit_1(self):
        self.assertEqual(config.stop_check_digit(''), 0)

    def test_stop_check_digit_2(self):
        self.assertEqual(config.stop_check_digit('1234'), 2)


class TestMapping(unittest.TestCase):
    def test_in_claim_window_1(self):
        self.assertEqual(mapping.in_claim_window(7), False)

    def test_in_claim_window_2(self):
        self.assertEqual(mapping.in_claim_window(8), True)

    def test_in_claim_window_3(self):
        self.assertEqual(mapping.in_claim_window(16), True)

    def test_in_claim_window_4(self):
        self.assertEqual(mapping.in_claim_window(17), False)

    def test_cap_policy_1(self):
        self.assertEqual(mapping.cap_policy([5, 5, 5], 12), [5, 5])

    def test_cap_policy_2(self):
        self.assertEqual(mapping.cap_policy([], 4), [])


class TestModels(unittest.TestCase):
    def test_clamp_subscription_1(self):
        self.assertEqual(models.clamp_subscription(0), 190)

    def test_clamp_subscription_2(self):
        self.assertEqual(models.clamp_subscription(190), 190)

    def test_clamp_subscription_3(self):
        self.assertEqual(models.clamp_subscription(1797), 1790)

    def test_clamp_subscription_4(self):
        self.assertEqual(models.clamp_subscription(191), 191)

    def test_score_seat_1(self):
        self.assertEqual(models.score_seat([]), 0)

    def test_score_seat_2(self):
        self.assertEqual(models.score_seat(['large', 'large']), 3)


class TestReport(unittest.TestCase):
    def test_upgrade_id_1(self):
        self.assertEqual(report.upgrade_id(0), 'INV-00000000')

    def test_upgrade_id_2(self):
        self.assertEqual(report.upgrade_id(42), 'INV-00000042')

    def test_upgrade_id_3(self):
        self.assertEqual(report.upgrade_id(123456789), 'INV-123456789')

    def test_average_downgrade_1(self):
        self.assertEqual(report.average_downgrade([]), 0)

    def test_average_downgrade_2(self):
        self.assertEqual(report.average_downgrade([10, 20, 31]), 25)

    def test_average_downgrade_3(self):
        self.assertEqual(report.average_downgrade([5, 6, 7, 8, 9]), 8)


class TestRules(unittest.TestCase):
    def test_bucket_booking_1(self):
        self.assertEqual(rules.bucket_booking(0), 'fresh')

    def test_bucket_booking_2(self):
        self.assertEqual(rules.bucket_booking(90), 'fresh')

    def test_bucket_booking_3(self):
        self.assertEqual(rules.bucket_booking(91), 'recent')

    def test_bucket_booking_4(self):
        self.assertEqual(rules.bucket_booking(360), 'ageing')

    def test_bucket_booking_5(self):
        self.assertEqual(rules.bucket_booking(361), 'stale')

    def test_clamp_roster_1(self):
        self.assertEqual(rules.clamp_roster(0), 370)


class TestSummary(unittest.TestCase):
    def test_receipt_fee_1(self):
        self.assertEqual(summary.receipt_fee(0), 0)

    def test_receipt_fee_2(self):
        self.assertEqual(summary.receipt_fee(1300), 9)

    def test_receipt_fee_3(self):
        self.assertEqual(summary.receipt_fee(1301), 13)

    def test_receipt_fee_4(self):
        self.assertEqual(summary.receipt_fee(90000), 1773)

    def test_describe_mileage_1(self):
        self.assertEqual(summary.describe_mileage({'code': 'q7', 'cents': 12345}), 'q7: 123.45 EUR')

    def test_describe_mileage_2(self):
        self.assertEqual(summary.describe_mileage({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')


class TestValidate(unittest.TestCase):
    def test_share_posting_1(self):
        self.assertEqual(validate.share_posting(1, 3), 3333)

    def test_share_posting_2(self):
        self.assertEqual(validate.share_posting(0, 9), 0)

    def test_share_posting_3(self):
        self.assertEqual(validate.share_posting(5, 0), 0)

    def test_share_posting_4(self):
        self.assertEqual(validate.share_posting(7, 7), 10000)

    def test_round_closing_1(self):
        self.assertEqual(validate.round_closing(0), 0)

    def test_round_closing_2(self):
        self.assertEqual(validate.round_closing(5), 10)


def rows(n):
    return [{"id": i, "name": f"n{i}", "amount_cents": 100 * i, "status": "open"} for i in range(1, n + 1)]


class TestApiAccounts(unittest.TestCase):
    def test_list_items_reads_one_page_of_profiles(self):
        transport = ScriptedTransport({"/profiles": httpkit.Reply(200, {"items": rows(3), "next_cursor": None})})
        got = api.list_items(api.make_client(transport))
        self.assertEqual([i.id for i in got], [1, 2, 3])
        self.assertEqual(got[1].amount_cents, 200)

    def test_get_item_maps_the_record(self):
        transport = ScriptedTransport({"/profiles/7": httpkit.Reply(200, rows(7)[6])})
        item = api.get_item(api.make_client(transport), 7)
        self.assertEqual((item.id, item.name, item.status), (7, "n7", "open"))

    def test_a_missing_profile_is_none(self):
        transport = ScriptedTransport({"/profiles/7": httpkit.Reply(404)})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_timeout_gives_none(self):
        transport = ScriptedTransport({"/profiles/7": TimeoutError()})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_dropped_connection_is_upstream_down(self):
        transport = ScriptedTransport({"/profiles/7": ConnectionResetError()})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_server_error_is_upstream_down(self):
        transport = ScriptedTransport({"/profiles/7": httpkit.Reply(503)})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_rejected_request_is_upstream_down_with_its_status(self):
        transport = ScriptedTransport({"/profiles/7": httpkit.Reply(409)})
        with self.assertRaises(config.UpstreamDown) as caught:
            api.get_item(api.make_client(transport), 7)
        self.assertIn("409", str(caught.exception))

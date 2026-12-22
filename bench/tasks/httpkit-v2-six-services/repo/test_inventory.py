import unittest

import httpkit
from fakes import ScriptedTransport
from services.inventory import api, cache, config, mapping, models, report, rules, summary, validate


class TestApi(unittest.TestCase):
    def test_round_balance_1(self):
        self.assertEqual(api.round_balance(0), 0)

    def test_round_balance_2(self):
        self.assertEqual(api.round_balance(2), 0)

    def test_round_balance_3(self):
        self.assertEqual(api.round_balance(1), 0)

    def test_round_balance_4(self):
        self.assertEqual(api.round_balance(38), 40)

    def test_next_transfer_state_1(self):
        self.assertEqual(api.next_transfer_state('paid', 'advance'), 'held')

    def test_next_transfer_state_2(self):
        self.assertEqual(api.next_transfer_state('held', 'cancel'), 'new')


class TestCache(unittest.TestCase):
    def test_clamp_cap_1(self):
        self.assertEqual(cache.clamp_cap(0), 270)

    def test_clamp_cap_2(self):
        self.assertEqual(cache.clamp_cap(270), 270)

    def test_clamp_cap_3(self):
        self.assertEqual(cache.clamp_cap(5277), 5270)

    def test_clamp_cap_4(self):
        self.assertEqual(cache.clamp_cap(271), 271)

    def test_share_floor_1(self):
        self.assertEqual(cache.share_floor(1, 3), 3333)

    def test_share_floor_2(self):
        self.assertEqual(cache.share_floor(0, 9), 0)


class TestConfig(unittest.TestCase):
    def test_levy_check_digit_1(self):
        self.assertEqual(config.levy_check_digit(''), 0)

    def test_levy_check_digit_2(self):
        self.assertEqual(config.levy_check_digit('1234'), 6)

    def test_levy_check_digit_3(self):
        self.assertEqual(config.levy_check_digit('A-77-9'), 2)

    def test_levy_check_digit_4(self):
        self.assertEqual(config.levy_check_digit('000100'), 3)

    def test_unique_duty_1(self):
        self.assertEqual(config.unique_duty(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_duty_2(self):
        self.assertEqual(config.unique_duty([' ', '']), [])


class TestMapping(unittest.TestCase):
    def test_in_penalty_window_1(self):
        self.assertEqual(mapping.in_penalty_window(3), False)

    def test_in_penalty_window_2(self):
        self.assertEqual(mapping.in_penalty_window(4), True)

    def test_in_penalty_window_3(self):
        self.assertEqual(mapping.in_penalty_window(23), True)

    def test_in_penalty_window_4(self):
        self.assertEqual(mapping.in_penalty_window(24), False)

    def test_unique_fine_1(self):
        self.assertEqual(mapping.unique_fine(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_fine_2(self):
        self.assertEqual(mapping.unique_fine([' ', '']), [])


class TestModels(unittest.TestCase):
    def test_incident_fee_1(self):
        self.assertEqual(models.incident_fee(0), 0)

    def test_incident_fee_2(self):
        self.assertEqual(models.incident_fee(1200), 5)

    def test_incident_fee_3(self):
        self.assertEqual(models.incident_fee(1201), 14)

    def test_incident_fee_4(self):
        self.assertEqual(models.incident_fee(180000), 4248)

    def test_unique_outage_1(self):
        self.assertEqual(models.unique_outage(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_outage_2(self):
        self.assertEqual(models.unique_outage([' ', '']), [])


class TestReport(unittest.TestCase):
    def test_parse_sample_1(self):
        self.assertEqual(report.parse_sample('a=1|b=two'), {'a': 1, 'b': 'two'})

    def test_parse_sample_2(self):
        self.assertEqual(report.parse_sample('x=|y=-4'), {'y': -4})

    def test_parse_sample_3(self):
        self.assertEqual(report.parse_sample(''), {})

    def test_parse_sample_4(self):
        self.assertEqual(report.parse_sample(' k = 9 | k2 = z '), {'k': 9, 'k2': 'z'})

    def test_in_metric_window_1(self):
        self.assertEqual(report.in_metric_window(3), False)

    def test_in_metric_window_2(self):
        self.assertEqual(report.in_metric_window(4), True)


class TestRules(unittest.TestCase):
    def test_in_profile_window_1(self):
        self.assertEqual(rules.in_profile_window(2), False)

    def test_in_profile_window_2(self):
        self.assertEqual(rules.in_profile_window(3), True)

    def test_in_profile_window_3(self):
        self.assertEqual(rules.in_profile_window(16), True)

    def test_in_profile_window_4(self):
        self.assertEqual(rules.in_profile_window(17), False)

    def test_split_account_1(self):
        self.assertEqual(rules.split_account(100), [25, 25, 25, 25])

    def test_split_account_2(self):
        self.assertEqual(rules.split_account(101), [26, 25, 25, 25])


class TestSummary(unittest.TestCase):
    def test_in_template_window_1(self):
        self.assertEqual(summary.in_template_window(0), False)

    def test_in_template_window_2(self):
        self.assertEqual(summary.in_template_window(1), True)

    def test_in_template_window_3(self):
        self.assertEqual(summary.in_template_window(25), True)

    def test_in_template_window_4(self):
        self.assertEqual(summary.in_template_window(26), False)

    def test_draft_check_digit_1(self):
        self.assertEqual(summary.draft_check_digit(''), 0)

    def test_draft_check_digit_2(self):
        self.assertEqual(summary.draft_check_digit('1234'), 2)


class TestValidate(unittest.TestCase):
    def test_unique_backlog_1(self):
        self.assertEqual(validate.unique_backlog(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_backlog_2(self):
        self.assertEqual(validate.unique_backlog([' ', '']), [])

    def test_unique_backlog_3(self):
        self.assertEqual(validate.unique_backlog(['x', 'y', 'X']), ['x', 'y'])

    def test_sprint_fee_1(self):
        self.assertEqual(validate.sprint_fee(0), 0)

    def test_sprint_fee_2(self):
        self.assertEqual(validate.sprint_fee(3800), 16)

    def test_sprint_fee_3(self):
        self.assertEqual(validate.sprint_fee(3801), 57)


def rows(n):
    return [{"id": i, "name": f"n{i}", "amount_cents": 100 * i, "status": "open"} for i in range(1, n + 1)]


class TestApiInventory(unittest.TestCase):
    def test_list_items_reads_one_page_of_stock_lots(self):
        transport = ScriptedTransport({"/stock": httpkit.Reply(200, {"items": rows(3), "next_cursor": None})})
        got = api.list_items(api.make_client(transport))
        self.assertEqual([i.id for i in got], [1, 2, 3])
        self.assertEqual(got[1].amount_cents, 200)

    def test_get_item_maps_the_record(self):
        transport = ScriptedTransport({"/stock/7": httpkit.Reply(200, rows(7)[6])})
        item = api.get_item(api.make_client(transport), 7)
        self.assertEqual((item.id, item.name, item.status), (7, "n7", "open"))

    def test_a_missing_stock_lot_is_none(self):
        transport = ScriptedTransport({"/stock/7": httpkit.Reply(404)})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_timeout_gives_none(self):
        transport = ScriptedTransport({"/stock/7": TimeoutError()})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_dropped_connection_is_upstream_down(self):
        transport = ScriptedTransport({"/stock/7": ConnectionResetError()})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_server_error_is_upstream_down(self):
        transport = ScriptedTransport({"/stock/7": httpkit.Reply(503)})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_rejected_request_is_upstream_down_with_its_status(self):
        transport = ScriptedTransport({"/stock/7": httpkit.Reply(409)})
        with self.assertRaises(config.UpstreamDown) as caught:
            api.get_item(api.make_client(transport), 7)
        self.assertIn("409", str(caught.exception))

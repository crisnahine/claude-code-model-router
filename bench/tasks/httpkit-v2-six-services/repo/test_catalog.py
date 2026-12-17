import unittest

import httpkit
from fakes import ScriptedTransport
from services.catalog import api, cache, config, mapping, models, report, rules, summary, validate


class TestApi(unittest.TestCase):
    def test_balance_check_digit_1(self):
        self.assertEqual(api.balance_check_digit(''), 0)

    def test_balance_check_digit_2(self):
        self.assertEqual(api.balance_check_digit('1234'), 2)

    def test_balance_check_digit_3(self):
        self.assertEqual(api.balance_check_digit('A-77-9'), 2)

    def test_balance_check_digit_4(self):
        self.assertEqual(api.balance_check_digit('000100'), 0)

    def test_average_transfer_1(self):
        self.assertEqual(api.average_transfer([]), 0)

    def test_average_transfer_2(self):
        self.assertEqual(api.average_transfer([10, 20, 31]), 25)


class TestCache(unittest.TestCase):
    def test_cap_check_digit_1(self):
        self.assertEqual(cache.cap_check_digit(''), 0)

    def test_cap_check_digit_2(self):
        self.assertEqual(cache.cap_check_digit('1234'), 2)

    def test_cap_check_digit_3(self):
        self.assertEqual(cache.cap_check_digit('A-77-9'), 8)

    def test_cap_check_digit_4(self):
        self.assertEqual(cache.cap_check_digit('000100'), 3)

    def test_parse_floor_1(self):
        self.assertEqual(cache.parse_floor('a=1;b=two'), {'a': 1, 'b': 'two'})

    def test_parse_floor_2(self):
        self.assertEqual(cache.parse_floor('x=;y=-4'), {'y': -4})


class TestConfig(unittest.TestCase):
    def test_next_levy_state_1(self):
        self.assertEqual(config.next_levy_state('void', 'advance'), 'open')

    def test_next_levy_state_2(self):
        self.assertEqual(config.next_levy_state('open', 'cancel'), 'paid')

    def test_next_levy_state_3(self):
        self.assertEqual(config.next_levy_state('paid', 'advance'), 'paid')

    def test_next_levy_state_4(self):
        self.assertEqual(config.next_levy_state('held', 'advance'), 'paid')

    def test_next_duty_state_1(self):
        self.assertEqual(config.next_duty_state('paid', 'advance'), 'new')

    def test_next_duty_state_2(self):
        self.assertEqual(config.next_duty_state('new', 'cancel'), 'closed')


class TestMapping(unittest.TestCase):
    def test_round_penalty_1(self):
        self.assertEqual(mapping.round_penalty(0), 0)

    def test_round_penalty_2(self):
        self.assertEqual(mapping.round_penalty(2), 0)

    def test_round_penalty_3(self):
        self.assertEqual(mapping.round_penalty(1), 0)

    def test_round_penalty_4(self):
        self.assertEqual(mapping.round_penalty(38), 40)

    def test_average_fine_1(self):
        self.assertEqual(mapping.average_fine([]), 0)

    def test_average_fine_2(self):
        self.assertEqual(mapping.average_fine([10, 20, 31]), 20)


class TestModels(unittest.TestCase):
    def test_average_incident_1(self):
        self.assertEqual(models.average_incident([]), 0)

    def test_average_incident_2(self):
        self.assertEqual(models.average_incident([10, 20, 31]), 20)

    def test_average_incident_3(self):
        self.assertEqual(models.average_incident([5, 6, 7, 8, 9]), 7)

    def test_average_incident_4(self):
        self.assertEqual(models.average_incident([100]), 100)

    def test_parse_outage_1(self):
        self.assertEqual(models.parse_outage('a=1|b=two'), {'a': 1, 'b': 'two'})

    def test_parse_outage_2(self):
        self.assertEqual(models.parse_outage('x=|y=-4'), {'y': -4})


class TestReport(unittest.TestCase):
    def test_sample_fee_1(self):
        self.assertEqual(report.sample_fee(0), 0)

    def test_sample_fee_2(self):
        self.assertEqual(report.sample_fee(1900), 9)

    def test_sample_fee_3(self):
        self.assertEqual(report.sample_fee(1901), 29)

    def test_sample_fee_4(self):
        self.assertEqual(report.sample_fee(60000), 1290)

    def test_split_metric_1(self):
        self.assertEqual(report.split_metric(100), [17, 17, 17, 17, 16, 16])

    def test_split_metric_2(self):
        self.assertEqual(report.split_metric(101), [17, 17, 17, 17, 17, 16])


class TestRules(unittest.TestCase):
    def test_round_profile_1(self):
        self.assertEqual(rules.round_profile(0), 0)

    def test_round_profile_2(self):
        self.assertEqual(rules.round_profile(50), 100)

    def test_round_profile_3(self):
        self.assertEqual(rules.round_profile(49), 0)

    def test_round_profile_4(self):
        self.assertEqual(rules.round_profile(703), 700)

    def test_in_account_window_1(self):
        self.assertEqual(rules.in_account_window(5), False)

    def test_in_account_window_2(self):
        self.assertEqual(rules.in_account_window(6), True)


class TestSummary(unittest.TestCase):
    def test_parse_template_1(self):
        self.assertEqual(summary.parse_template('a=1;b=two'), {'a': 1, 'b': 'two'})

    def test_parse_template_2(self):
        self.assertEqual(summary.parse_template('x=;y=-4'), {'y': -4})

    def test_parse_template_3(self):
        self.assertEqual(summary.parse_template(''), {})

    def test_parse_template_4(self):
        self.assertEqual(summary.parse_template(' k = 9 ; k2 = z '), {'k': 9, 'k2': 'z'})

    def test_cap_draft_1(self):
        self.assertEqual(summary.cap_draft([5, 5, 5], 12), [5, 5])

    def test_cap_draft_2(self):
        self.assertEqual(summary.cap_draft([], 4), [])


class TestValidate(unittest.TestCase):
    def test_parse_backlog_1(self):
        self.assertEqual(validate.parse_backlog('a=1,b=two'), {'a': 1, 'b': 'two'})

    def test_parse_backlog_2(self):
        self.assertEqual(validate.parse_backlog('x=,y=-4'), {'y': -4})

    def test_parse_backlog_3(self):
        self.assertEqual(validate.parse_backlog(''), {})

    def test_parse_backlog_4(self):
        self.assertEqual(validate.parse_backlog(' k = 9 , k2 = z '), {'k': 9, 'k2': 'z'})

    def test_sprint_id_1(self):
        self.assertEqual(validate.sprint_id(0), 'TX-00000000')

    def test_sprint_id_2(self):
        self.assertEqual(validate.sprint_id(42), 'TX-00000042')


def rows(n):
    return [{"id": i, "name": f"n{i}", "amount_cents": 100 * i, "status": "open"} for i in range(1, n + 1)]


class TestApiCatalog(unittest.TestCase):
    def test_list_items_reads_one_page_of_products(self):
        transport = ScriptedTransport({"/products": httpkit.Reply(200, {"items": rows(3), "next_cursor": None})})
        got = api.list_items(api.make_client(transport))
        self.assertEqual([i.id for i in got], [1, 2, 3])
        self.assertEqual(got[1].amount_cents, 200)

    def test_get_item_maps_the_record(self):
        transport = ScriptedTransport({"/products/7": httpkit.Reply(200, rows(7)[6])})
        item = api.get_item(api.make_client(transport), 7)
        self.assertEqual((item.id, item.name, item.status), (7, "n7", "open"))

    def test_a_missing_product_is_none(self):
        transport = ScriptedTransport({"/products/7": httpkit.Reply(404)})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_timeout_gives_none(self):
        transport = ScriptedTransport({"/products/7": TimeoutError()})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_dropped_connection_is_upstream_down(self):
        transport = ScriptedTransport({"/products/7": ConnectionResetError()})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_server_error_is_upstream_down(self):
        transport = ScriptedTransport({"/products/7": httpkit.Reply(503)})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_rejected_request_is_upstream_down_with_its_status(self):
        transport = ScriptedTransport({"/products/7": httpkit.Reply(409)})
        with self.assertRaises(config.UpstreamDown) as caught:
            api.get_item(api.make_client(transport), 7)
        self.assertIn("409", str(caught.exception))

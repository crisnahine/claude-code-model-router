import unittest

import httpkit
from fakes import ScriptedTransport
from services.shipping import api, cache, config, mapping, models, report, rules, summary, validate


class TestApi(unittest.TestCase):
    def test_next_incident_state_1(self):
        self.assertEqual(api.next_incident_state('closed', 'advance'), 'void')

    def test_next_incident_state_2(self):
        self.assertEqual(api.next_incident_state('void', 'cancel'), 'held')

    def test_next_incident_state_3(self):
        self.assertEqual(api.next_incident_state('held', 'advance'), 'held')

    def test_next_incident_state_4(self):
        self.assertEqual(api.next_incident_state('open', 'advance'), 'held')

    def test_average_outage_1(self):
        self.assertEqual(api.average_outage([]), 0)

    def test_average_outage_2(self):
        self.assertEqual(api.average_outage([10, 20, 31]), 20)


class TestCache(unittest.TestCase):
    def test_split_sample_1(self):
        self.assertEqual(cache.split_sample(100), [50, 50])

    def test_split_sample_2(self):
        self.assertEqual(cache.split_sample(101), [51, 50])

    def test_split_sample_3(self):
        self.assertEqual(cache.split_sample(7, 3), [3, 2, 2])

    def test_split_sample_4(self):
        self.assertEqual(cache.split_sample(0, 4), [0, 0, 0, 0])

    def test_score_metric_1(self):
        self.assertEqual(cache.score_metric([]), 0)

    def test_score_metric_2(self):
        self.assertEqual(cache.score_metric(['foreign', 'foreign']), 5)


class TestConfig(unittest.TestCase):
    def test_in_profile_window_1(self):
        self.assertEqual(config.in_profile_window(1), False)

    def test_in_profile_window_2(self):
        self.assertEqual(config.in_profile_window(2), True)

    def test_in_profile_window_3(self):
        self.assertEqual(config.in_profile_window(26), True)

    def test_in_profile_window_4(self):
        self.assertEqual(config.in_profile_window(27), False)

    def test_cap_account_1(self):
        self.assertEqual(config.cap_account([5, 5, 5], 12), [5, 5])

    def test_cap_account_2(self):
        self.assertEqual(config.cap_account([], 4), [])


class TestMapping(unittest.TestCase):
    def test_next_template_state_1(self):
        self.assertEqual(mapping.next_template_state('held', 'advance'), 'paid')

    def test_next_template_state_2(self):
        self.assertEqual(mapping.next_template_state('paid', 'cancel'), 'new')

    def test_next_template_state_3(self):
        self.assertEqual(mapping.next_template_state('new', 'advance'), 'new')

    def test_next_template_state_4(self):
        self.assertEqual(mapping.next_template_state('closed', 'advance'), 'new')

    def test_describe_draft_1(self):
        self.assertEqual(mapping.describe_draft({'ref': 'q7', 'cents': 12345}), 'q7: 123.45 GBP')

    def test_describe_draft_2(self):
        self.assertEqual(mapping.describe_draft({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')


class TestModels(unittest.TestCase):
    def test_bucket_backlog_1(self):
        self.assertEqual(models.bucket_backlog(0), 'fresh')

    def test_bucket_backlog_2(self):
        self.assertEqual(models.bucket_backlog(80), 'fresh')

    def test_bucket_backlog_3(self):
        self.assertEqual(models.bucket_backlog(81), 'recent')

    def test_bucket_backlog_4(self):
        self.assertEqual(models.bucket_backlog(250), 'ageing')

    def test_bucket_backlog_5(self):
        self.assertEqual(models.bucket_backlog(251), 'stale')

    def test_sprint_id_1(self):
        self.assertEqual(models.sprint_id(0), 'INV-000000')


class TestReport(unittest.TestCase):
    def test_round_snapshot_1(self):
        self.assertEqual(report.round_snapshot(0), 0)

    def test_round_snapshot_2(self):
        self.assertEqual(report.round_snapshot(2), 0)

    def test_round_snapshot_3(self):
        self.assertEqual(report.round_snapshot(1), 0)

    def test_round_snapshot_4(self):
        self.assertEqual(report.round_snapshot(38), 40)

    def test_split_archive_1(self):
        self.assertEqual(report.split_archive(100), [20, 20, 20, 20, 20])

    def test_split_archive_2(self):
        self.assertEqual(report.split_archive(101), [21, 20, 20, 20, 20])


class TestRules(unittest.TestCase):
    def test_share_settlement_1(self):
        self.assertEqual(rules.share_settlement(1, 3), 3333)

    def test_share_settlement_2(self):
        self.assertEqual(rules.share_settlement(0, 9), 0)

    def test_share_settlement_3(self):
        self.assertEqual(rules.share_settlement(5, 0), 0)

    def test_share_settlement_4(self):
        self.assertEqual(rules.share_settlement(7, 7), 10000)

    def test_parse_chargeback_1(self):
        self.assertEqual(rules.parse_chargeback('a=1;b=two'), {'a': 1, 'b': 'two'})

    def test_parse_chargeback_2(self):
        self.assertEqual(rules.parse_chargeback('x=;y=-4'), {'y': -4})


class TestSummary(unittest.TestCase):
    def test_parse_statement_1(self):
        self.assertEqual(summary.parse_statement('a=1,b=two'), {'a': 1, 'b': 'two'})

    def test_parse_statement_2(self):
        self.assertEqual(summary.parse_statement('x=,y=-4'), {'y': -4})

    def test_parse_statement_3(self):
        self.assertEqual(summary.parse_statement(''), {})

    def test_parse_statement_4(self):
        self.assertEqual(summary.parse_statement(' k = 9 , k2 = z '), {'k': 9, 'k2': 'z'})

    def test_share_instalment_1(self):
        self.assertEqual(summary.share_instalment(1, 3), 3333)

    def test_share_instalment_2(self):
        self.assertEqual(summary.share_instalment(0, 9), 0)


class TestValidate(unittest.TestCase):
    def test_bucket_adjustment_1(self):
        self.assertEqual(validate.bucket_adjustment(0), 'fresh')

    def test_bucket_adjustment_2(self):
        self.assertEqual(validate.bucket_adjustment(90), 'fresh')

    def test_bucket_adjustment_3(self):
        self.assertEqual(validate.bucket_adjustment(91), 'recent')

    def test_bucket_adjustment_4(self):
        self.assertEqual(validate.bucket_adjustment(230), 'ageing')

    def test_bucket_adjustment_5(self):
        self.assertEqual(validate.bucket_adjustment(231), 'stale')

    def test_accrual_fee_1(self):
        self.assertEqual(validate.accrual_fee(0), 0)


def rows(n):
    return [{"id": i, "name": f"n{i}", "amount_cents": 100 * i, "status": "open"} for i in range(1, n + 1)]


class TestApiShipping(unittest.TestCase):
    def test_list_items_reads_one_page_of_shipments(self):
        transport = ScriptedTransport({"/shipments": httpkit.Reply(200, {"items": rows(3), "next_cursor": None})})
        got = api.list_items(api.make_client(transport))
        self.assertEqual([i.id for i in got], [1, 2, 3])
        self.assertEqual(got[1].amount_cents, 200)

    def test_get_item_maps_the_record(self):
        transport = ScriptedTransport({"/shipments/7": httpkit.Reply(200, rows(7)[6])})
        item = api.get_item(api.make_client(transport), 7)
        self.assertEqual((item.id, item.name, item.status), (7, "n7", "open"))

    def test_a_missing_shipment_is_none(self):
        transport = ScriptedTransport({"/shipments/7": httpkit.Reply(404)})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_timeout_gives_none(self):
        transport = ScriptedTransport({"/shipments/7": TimeoutError()})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_dropped_connection_is_upstream_down(self):
        transport = ScriptedTransport({"/shipments/7": ConnectionResetError()})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_server_error_is_upstream_down(self):
        transport = ScriptedTransport({"/shipments/7": httpkit.Reply(503)})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_rejected_request_is_upstream_down_with_its_status(self):
        transport = ScriptedTransport({"/shipments/7": httpkit.Reply(409)})
        with self.assertRaises(config.UpstreamDown) as caught:
            api.get_item(api.make_client(transport), 7)
        self.assertIn("409", str(caught.exception))

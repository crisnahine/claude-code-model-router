"""Tests for search.crawl."""
import unittest

from search import crawl

RECORDS = [{'doc_id': 'DOC-2942',
            'index': 'staging',
            'terms': 0,
            'score': 51550,
            'freshness': 'fresh',
            'lang': 'en'},
           {'doc_id': 'DOC-0666',
            'index': 'help',
            'terms': 8,
            'score': 48550,
            'freshness': 'pending',
            'lang': 'fr'},
           {'doc_id': 'DOC-6759',
            'index': 'staging',
            'terms': 7,
            'score': 53600,
            'freshness': 'dropped',
            'lang': 'fr'},
           {'doc_id': 'DOC-2738',
            'index': 'staging',
            'terms': 7,
            'score': 33900,
            'freshness': 'stale',
            'lang': 'fr'},
           {'doc_id': 'DOC-5918',
            'index': 'help',
            'terms': 4,
            'score': 35550,
            'freshness': 'dropped',
            'lang': 'de'},
           {'doc_id': 'DOC-3700',
            'index': 'help',
            'terms': 9,
            'score': 33800,
            'freshness': 'pending',
            'lang': 'de'},
           {'doc_id': 'DOC-4740',
            'index': 'help',
            'terms': 1,
            'score': 43799,
            'freshness': 'pending',
            'lang': 'de'},
           {'doc_id': 'DOC-6319',
            'index': 'main',
            'terms': 4,
            'score': 44450,
            'freshness': 'dropped',
            'lang': 'de'},
           {'doc_id': 'DOC-5450',
            'index': 'archive',
            'terms': 2,
            'score': 18100,
            'freshness': 'stale',
            'lang': 'de'},
           {'doc_id': 'DOC-3607',
            'index': 'help',
            'terms': 9,
            'score': 58000,
            'freshness': 'pending',
            'lang': 'en'}]


class CrawlTest(unittest.TestCase):
    def test_page_of_docs_1(self):
        self.assertEqual(
            crawl.page_of_docs(RECORDS[0:10], 2, 2),
            {'items': ['DOC-6759', 'DOC-2738'], 'more': True},
        )

    def test_drop_stale_1(self):
        self.assertEqual(
            crawl.drop_stale(RECORDS[1:7]),
            [{'doc_id': 'DOC-0666',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'fr',
              'score': 48550,
              'terms': 8},
             {'doc_id': 'DOC-6759',
              'freshness': 'dropped',
              'index': 'staging',
              'lang': 'fr',
              'score': 53600,
              'terms': 7},
             {'doc_id': 'DOC-5918',
              'freshness': 'dropped',
              'index': 'help',
              'lang': 'de',
              'score': 35550,
              'terms': 4},
             {'doc_id': 'DOC-3700',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'de',
              'score': 33800,
              'terms': 9},
             {'doc_id': 'DOC-4740',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'de',
              'score': 43799,
              'terms': 1}],
        )

    def test_drop_stale_2(self):
        self.assertEqual(
            crawl.drop_stale(RECORDS[2:10]),
            [{'doc_id': 'DOC-6759',
              'freshness': 'dropped',
              'index': 'staging',
              'lang': 'fr',
              'score': 53600,
              'terms': 7},
             {'doc_id': 'DOC-5918',
              'freshness': 'dropped',
              'index': 'help',
              'lang': 'de',
              'score': 35550,
              'terms': 4},
             {'doc_id': 'DOC-3700',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'de',
              'score': 33800,
              'terms': 9},
             {'doc_id': 'DOC-4740',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'de',
              'score': 43799,
              'terms': 1},
             {'doc_id': 'DOC-6319',
              'freshness': 'dropped',
              'index': 'main',
              'lang': 'de',
              'score': 44450,
              'terms': 4},
             {'doc_id': 'DOC-3607',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'en',
              'score': 58000,
              'terms': 9}],
        )

    def test_index_summary_1(self):
        self.assertEqual(
            crawl.index_summary(RECORDS[2:6], 'staging'),
            {'average': 43750.0, 'count': 2},
        )

    def test_index_summary_2(self):
        self.assertEqual(
            crawl.index_summary(RECORDS[1:7], 'nobody'),
            {'average': 0, 'count': 0},
        )

    def test_lang_shares_1(self):
        self.assertEqual(
            crawl.lang_shares(RECORDS[0:10]),
            {'de': 41, 'en': 26, 'fr': 32},
        )

    def test_set_score_1(self):
        self.assertEqual(
            crawl.set_score(RECORDS[4], 'ops', 35650),
            {'doc_id': 'DOC-5918',
             'freshness': 'dropped',
             'index': 'help',
             'lang': 'de',
             'score': 35650,
             'terms': 4},
        )

    def test_set_score_2(self):
        self.assertEqual(
            crawl.set_score(RECORDS[6], 'lee', 43799),
            {'doc_id': 'DOC-4740',
             'freshness': 'pending',
             'index': 'help',
             'lang': 'de',
             'score': 43799,
             'terms': 1},
        )


if __name__ == "__main__":
    unittest.main()

import unittest

from cairn.markup import to_html, walks_named
from tests.helpers import site, walk


class Markup(unittest.TestCase):
    def test_paragraphs_and_lists(self):
        self.assertEqual(to_html("One\nline\n\n- a\n- b", site()), "<p>One line</p>\n<ul><li>a</li><li>b</li></ul>")

    def test_a_heading_with_text_right_below(self):
        self.assertEqual(to_html("## Gates\nClose them.", site()), '<h2 id="gates">Gates</h2>\n<p>Close them.</p>')

    def test_bold_slanted_and_links(self):
        self.assertEqual(to_html("**Not** a *tent*, [see](water.html)", site()),
                         '<p><strong>Not</strong> a <em>tent</em>, <a href="water.html">see</a></p>')

    def test_a_walk_by_its_number(self):
        self.assertIn('<a href="../walks/hollin-bank-round.html">Hollin Bank Round</a>', to_html("See [[1]].", site(walk())))
        self.assertIn("[[7]]", to_html("See [[7]].", site(walk())))
        self.assertEqual(walks_named("[[1]] and [[22]]"), [1, 22])

    def test_text_is_escaped(self):
        self.assertEqual(to_html("a < b", site()), "<p>a &lt; b</p>")

import unittest

from counter import invoices

QUOTE = {"customer": "C1006", "date": "2026-11-20", "delivery": 595, "goods": 3900, "vat": 899, "total": 5394,
         "lines": [{"sku": "HT-630", "quantity": 3, "gross": 4215, "discount": 315, "net": 3900}]}


class Invoices(unittest.TestCase):
    def test_an_invoice(self):
        text = invoices.render(QUOTE, "2026-0412")
        lines = text.splitlines()
        self.assertTrue(all(len(line) <= invoices.WIDTH for line in lines), text)
        self.assertIn("Fenlode Furniture, Loveden", lines)
        self.assertIn("Date 2026-11-20    Due 2026-12-20", lines)
        self.assertEqual(lines[-1].split(), ["To", "pay", "£53.94"])
        self.assertNotIn("Small order", text)

    def test_what_is_new_in_2027_is_printed(self):
        line = dict(QUOTE["lines"][0], rebate=40, net=3860)
        text = invoices.render(dict(QUOTE, lines=[line], small_order_charge=495, promotion="SHARPEN"), "2027-0001")
        for part in ("order rebate", "-£0.40", "Small order charge", "£4.95", "Promotion SHARPEN applied."):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()

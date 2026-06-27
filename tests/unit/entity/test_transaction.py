__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import os
from datetime import date

from bs4 import BeautifulSoup

from amazonorders.entity.transaction import Transaction
from tests.unittestcase import UnitTestCase


class TestTransaction(UnitTestCase):
    def test_parse(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transaction-snippet.html"), "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        transaction = Transaction(parsed, self.test_config, date(2024, 1, 1))

        # THEN
        self.assertEqual(transaction.completed_date, date(2024, 1, 1))
        self.assertEqual(transaction.payment_method, "My Payment Method")
        self.assertIsNone(transaction.payment_method_last_4)
        self.assertEqual(transaction.order_number, "123-4567890-1234567")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.com/gp/css/summary/edit.html?orderID=123-4567890-1234567")  # noqa
        self.assertEqual(transaction.seller, "AMZN Mktp COM")
        self.assertEqual(transaction.grand_total, -12.34)
        self.assertEqual(transaction.is_refund, False)
        self.assertEqual(str(transaction), "Transaction 2024-01-01: Order #123-4567890-1234567, Grand Total: -12.34")
        self.assertEqual(
            repr(transaction), '<Transaction 2024-01-01: "Order #123-4567890-1234567, Grand Total: -12.34">'
        )

    def test_order_number_from_json_digital_keeps_leading_letter(self):
        # GIVEN a digital order whose number carries a leading "D" (e.g. Audible)
        from_url = Transaction._order_number_from_json({
            "orderDetailsUrl": "https://www.amazon.fr/gp/css/order-details?orderID=D01-2000001-2000001",
            "orderDisplayString": "Commande n° D01-2000001-2000001"})
        from_display = Transaction._order_number_from_json({
            "orderDetailsUrl": "",
            "orderDisplayString": "Commande n° D01-2000002-2000002"})
        physical = Transaction._order_number_from_json({
            "orderDetailsUrl": "https://www.amazon.fr/gp/css/summary/edit.html?orderID=403-1000001-1000001",
            "orderDisplayString": "Commande n° 403-1000001-1000001"})

        # THEN the leading letter is preserved (not stripped to "01-...")
        self.assertEqual("D01-2000001-2000001", from_url)
        self.assertEqual("D01-2000002-2000002", from_display)
        self.assertEqual("403-1000001-1000001", physical)

    def test_parse_refund(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transaction-refund-snippet.html"), "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        transaction = Transaction(parsed, self.test_config, date(2024, 1, 1))

        # THEN
        self.assertEqual(transaction.completed_date, date(2024, 1, 1))
        self.assertEqual(transaction.payment_method, "My Payment Method")
        self.assertIsNone(transaction.payment_method_last_4)
        self.assertEqual(transaction.order_number, "123-4567890-1234567")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.com/gp/css/summary/edit.html?orderID=123-4567890-1234567")  # noqa
        self.assertEqual(transaction.seller, "AMZN Mktp COM")
        self.assertEqual(transaction.grand_total, 12.34)
        self.assertEqual(transaction.is_refund, True)
        self.assertEqual(str(transaction), "Transaction 2024-01-01: Order #123-4567890-1234567, Grand Total: 12.34")
        self.assertEqual(
            repr(transaction), '<Transaction 2024-01-01: "Order #123-4567890-1234567, Grand Total: 12.34">'
        )

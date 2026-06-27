__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import datetime
import json
import os
from unittest.mock import patch

import responses
from bs4 import BeautifulSoup

from amazonorders.exception import AmazonOrdersError, AmazonOrdersAuthRedirectError
from amazonorders.session import AmazonSession
from amazonorders.transactions import (
    AmazonTransactions,
    _parse_transaction_form_tag,
    _parse_transaction_next_data,
)
from tests.unittestcase import UnitTestCase


class TestTransactions(UnitTestCase):
    def setUp(self):
        super().setUp()

        self.amazon_session = AmazonSession("some-username@gmail.com",
                                            "some-password",
                                            config=self.test_config)

        self.amazon_transactions = AmazonTransactions(self.amazon_session)

    def test_get_transactions_unauthenticated(self):
        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            self.amazon_transactions.get_transactions()

        self.assertEqual("Call AmazonSession.login() to authenticate first.", str(cm.exception))

    @responses.activate
    def test_get_transactions_session_expires(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        auth_redirect_response = self.given_authenticated_url_renders_login(method=responses.POST)
        signout_response = self.given_logout_response_success()

        # WHEN
        with self.assertRaises(AmazonOrdersAuthRedirectError) as cm:
            self.amazon_transactions.get_transactions(keep_paging=False)

        self.assertIn("Amazon redirected to login.", str(cm.exception))
        self.assertFalse(self.amazon_session.is_authenticated)
        self.assertEqual(1, auth_redirect_response.call_count)
        self.assertEqual(1, signout_response.call_count)

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2024, 10, 11)
        days = 1
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-snippet.html"), "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(days=days, keep_paging=False)

        # THEN
        self.assertEqual(1, len(transactions))
        transaction = transactions[0]
        self.assertEqual(transaction.completed_date, datetime.date(2024, 10, 11))
        self.assertEqual(transaction.payment_method, "Visa ****1234")
        self.assertEqual(transaction.payment_method_last_4, "1234")
        self.assertEqual(transaction.grand_total, -45.19)
        self.assertFalse(transaction.is_refund)
        self.assertEqual(transaction.order_number, "123-4567890-1234567")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.ca/gp/css/summary/edit.html?orderID=123-4567890-1234567")
        self.assertEqual(transaction.seller, "AMZN Mktp CA")
        self.assertEqual(1, resp.call_count)

    @responses.activate
    def test_get_transactions_by_order_id(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        order_id = "123-4567890-1234567"
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-snippet.html"), "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}?transactionTag={order_id}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(order_id=order_id, keep_paging=False)

        # THEN
        self.assertEqual(2, len(transactions))
        self.assertEqual(order_id, transactions[0].order_number)
        self.assertEqual(1, resp.call_count)
        self.assertIn(f"transactionTag={order_id}", resp.calls[0].request.url)

    @responses.activate
    def test_get_transactions_errors_with_meta(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        resp = responses.add(
            responses.POST,
            f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
            status=503,
        )
        next_page_data = {"some": "meta"}

        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            self.amazon_transactions.get_transactions(next_page_data=next_page_data, keep_paging=False)

        # THEN
        self.assertEqual(1, resp.call_count)
        self.assertEqual(cm.exception.meta, next_page_data)

    @responses.activate
    def test_get_transactions_invalid_page(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "500.html"), "r", encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            self.amazon_transactions.get_transactions(keep_paging=False)

        # THEN
        self.assertEqual(1, resp.call_count)
        self.assertIn("Could not parse Transaction history.", str(cm.exception))

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_refunded_empty_order_link(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 2, 28)
        days = 30
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-refunded.html"),
                  "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(days=days, keep_paging=False)

        # THEN
        self.assertEqual(19, len(transactions))
        transaction = transactions[0]
        self.assertEqual(transaction.completed_date, datetime.date(2025, 2, 28))
        self.assertEqual(transaction.payment_method, "WELLS FARGO BANK NATIONAL ASSOCIATION ***863")
        self.assertEqual(transaction.payment_method_last_4, "863")
        self.assertEqual(transaction.grand_total, 55.96)
        self.assertTrue(transaction.is_refund)
        self.assertEqual(transaction.order_number, "0000000019080621061")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.com/gp/your-account/order-details?orderID=0000000019080621061")
        self.assertIsNone(transaction.seller)
        self.assertEqual(1, resp.call_count)

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_paginated(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 5, 27)
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-with-next-page.html"),
                  "r",
                  encoding="utf-8") as f:
            resp1 = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-in-progress.html"),
                  "r",
                  encoding="utf-8") as f:
            resp2 = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions()

        # THEN
        self.assertEqual(40, len(transactions))
        self.assertEqual(1, resp1.call_count)
        self.assertEqual(1, resp2.call_count)

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_with_pending(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 2, 13)
        days = 30
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-in-progress.html"),
                  "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(days=days, keep_paging=False)

        # THEN
        self.assertEqual(20, len(transactions))
        transaction = transactions[0]
        self.assertEqual(transaction.completed_date, datetime.date(2025, 2, 12))
        self.assertEqual(transaction.payment_method, "Prime Visa ****1111")
        self.assertEqual(transaction.payment_method_last_4, "1111")
        self.assertEqual(transaction.grand_total, -26.29)
        self.assertFalse(transaction.is_refund)
        self.assertEqual(transaction.order_number, "234-8832881-7100260")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.com/gp/css/summary/edit.html?orderID=234-8832881-7100260")
        self.assertEqual(transaction.seller, "AMZN Mktp US")
        transaction = transactions[1]
        self.assertEqual(transaction.completed_date, datetime.date(2025, 2, 7))
        self.assertEqual(transaction.payment_method, "Prime Visa ****1111")
        self.assertEqual(transaction.payment_method_last_4, "1111")
        self.assertEqual(transaction.grand_total, 43.94)
        self.assertTrue(transaction.is_refund)
        self.assertEqual(transaction.order_number, "234-3017692-4601031")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.com/gp/css/summary/edit.html?orderID=234-3017692-4601031")
        self.assertEqual(transaction.seller, "AMZN Mktp US")
        self.assertEqual(1, resp.call_count)

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_grand_total_blank(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 2, 19)
        days = 30
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-grand-total-blank.html"),
                  "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(days=days, keep_paging=False)

        # THEN
        self.assertEqual(19, len(transactions))
        self.assertEqual(1, resp.call_count)

    @responses.activate
    def test_get_transactions_zero_transactions(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-zero-transactions.html"),
                  "r",
                  encoding="utf-8") as f:
            responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(keep_paging=False)

        # THEN
        self.assertEqual(0, len(transactions))

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_fr(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2026, 6, 27)
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-fr.html"), "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(keep_paging=False)

        # THEN
        self.assertEqual(3, len(transactions))

        charge = transactions[0]
        self.assertEqual(charge.completed_date, datetime.date(2026, 6, 26))
        self.assertEqual(charge.payment_method, "Mastercard World Elite ****1234")
        self.assertEqual(charge.payment_method_last_4, "1234")
        self.assertEqual(charge.grand_total, -13.04)
        self.assertFalse(charge.is_refund)
        self.assertEqual(charge.order_number, "403-1000001-1000001")
        self.assertEqual(charge.order_details_link,
                         "https://www.amazon.fr/gp/css/summary/edit.html?orderID=403-1000001-1000001")
        self.assertEqual(charge.seller, "Amazon.fr")

        refund = transactions[1]
        self.assertEqual(refund.completed_date, datetime.date(2026, 5, 21))
        self.assertEqual(refund.grand_total, 9.99)
        self.assertTrue(refund.is_refund)
        self.assertEqual(refund.order_number, "407-1000002-1000002")
        self.assertEqual(refund.seller, "AMZN Mktp FR")

        # A gift-card charge with a localized thousands separator and no associated Order.
        gift_card = transactions[2]
        self.assertEqual(gift_card.completed_date, datetime.date(2026, 4, 7))
        self.assertEqual(gift_card.payment_method, "Carte cadeau Amazon")
        self.assertIsNone(gift_card.payment_method_last_4)
        self.assertEqual(gift_card.grand_total, -1234.56)
        self.assertFalse(gift_card.is_refund)
        self.assertIsNone(gift_card.order_number)
        self.assertIsNone(gift_card.order_details_link)

        self.assertEqual(1, resp.call_count)

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_fr_paginates_via_iris(self, mock_today):
        # GIVEN a first Next.js page with more pages, and two JSON pagination API responses
        mock_today.date.today.return_value = datetime.date(2026, 6, 27)
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-fr-paged.html"),
                  "r", encoding="utf-8") as f:
            first_page = responses.add(
                responses.POST, self.test_config.constants.TRANSACTION_HISTORY_URL,
                body=f.read(), status=200)
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-fr-iris-page1.json"),
                  "r", encoding="utf-8") as f:
            responses.add(
                responses.POST, self.test_config.constants.TRANSACTION_HISTORY_IRIS_URL,
                body=f.read(), status=200, content_type="application/json")
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-fr-iris-page2.json"),
                  "r", encoding="utf-8") as f:
            responses.add(
                responses.POST, self.test_config.constants.TRANSACTION_HISTORY_IRIS_URL,
                body=f.read(), status=200, content_type="application/json")

        # WHEN
        transactions = self.amazon_transactions.get_transactions(days=400)

        # THEN all three pages' Transactions are returned, newest-first
        self.assertEqual(3, len(transactions))
        self.assertEqual(["111-1111111-1111111", "222-2222222-2222222", "333-3333333-3333333"],
                         [t.order_number for t in transactions])
        # page 1 (Next.js) card charge, page 2 (iris) gift-card charge, page 3 (iris) refund
        self.assertEqual("Mastercard World Elite ****1234", transactions[0].payment_method)
        self.assertEqual("Chèque-cadeau Amazon", transactions[1].payment_method)
        self.assertEqual(-20.00, transactions[1].grand_total)
        self.assertTrue(transactions[2].is_refund)
        self.assertEqual(5.00, transactions[2].grand_total)

        # AND the JSON API was paged twice, advancing the cursor, with the upx token header
        self.assertEqual(1, first_page.call_count)
        iris_calls = [c for c in responses.calls if "iris" in c.request.url]
        self.assertEqual(2, len(iris_calls))
        self.assertEqual("cursor-1", json.loads(iris_calls[0].request.body)["exclusiveStartKey"])
        self.assertEqual("cursor-2", json.loads(iris_calls[1].request.body)["exclusiveStartKey"])
        self.assertEqual("test-upx-token", iris_calls[0].request.headers["x-amzn-upx-token"])

    def test_parse_transaction_next_data_returns_iris_context_when_more_pages(self):
        # GIVEN a first page that has more pages, with the pagination token present
        next_data = {
            "props": {"pageProps": {
                "token": "some-upx-token",
                "request": {"locale": "fr_FR"},
                "state": {"transactionResponseState": {
                    "visibleTransactionResponse": {"transactionList": []},
                    "hasMore": True,
                    "lastEvaluatedPageKey": "some-cursor",
                }},
            }}
        }

        # WHEN
        transactions, iris_context = _parse_transaction_next_data(next_data, self.test_config)

        # THEN the pagination context needed to fetch the next page is returned
        self.assertEqual([], transactions)
        self.assertEqual("some-upx-token", iris_context["token"])
        self.assertEqual("some-cursor", iris_context["exclusive_start_key"])
        self.assertEqual("fr_FR", iris_context["locale"])

    def test_parse_transaction_next_data_warns_when_token_missing(self):
        # GIVEN more pages exist but the page is missing the pagination token
        next_data = {
            "props": {"pageProps": {"state": {"transactionResponseState": {
                "visibleTransactionResponse": {"transactionList": []},
                "hasMore": True,
                "lastEvaluatedPageKey": "some-cursor",
            }}}}
        }

        # WHEN
        with self.assertLogs("amazonorders.transactions", level="WARNING") as logs:
            transactions, iris_context = _parse_transaction_next_data(next_data, self.test_config)

        # THEN no paging is attempted and the caller is warned
        self.assertEqual([], transactions)
        self.assertIsNone(iris_context)
        self.assertTrue(any("pagination token could not be found" in m for m in logs.output))

    def test_parse_transaction_form_tag(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transaction-form-tag.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)
            form_tag = parsed.select_one("form")

        # WHEN
        transactions, next_page_data = _parse_transaction_form_tag(
            form_tag, self.test_config
        )

        # THEN
        self.assertEqual(len(transactions), 2)
        self.assertEqual(
            next_page_data,
            {
                "ppw-widgetState": "the-ppw-widgetState",
                "ie": "UTF-8",
                'ppw-widgetEvent:DefaultNextPageNavigationEvent:{"nextPageKey":"key"}': "",
            },
        )

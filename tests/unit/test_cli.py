__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import csv
import datetime
import io
import json
import os
from types import SimpleNamespace
from unittest.mock import patch

import responses
from click.testing import CliRunner

from amazonorders import cli
from amazonorders.cli import amazon_orders_cli
from tests.unittestcase import UnitTestCase


class TestCli(UnitTestCase):
    def setUp(self):
        super().setUp()

        self.test_config.save()

        self.runner = CliRunner()

    def test_missing_credentials(self):
        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "",
                                          "--password", ""
                                      ])

        # THEN
        self.assertEqual(2, response.exit_code)
        self.assertTrue("Usage: " in response.output)

    @responses.activate
    def test_login_command(self):
        # GIVEN
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "login"
                                      ])

        self.assertEqual(0, response.exit_code)
        self.assert_login_responses_success()
        self.assertIn("Successfully logged in to Amazon", response.output)

    @responses.activate
    def test_logout_command(self):
        # GIVEN
        self.given_persisted_session_exists()
        signout_response = self.given_logout_response_success()

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "logout"
                                      ])

        self.assertEqual(0, response.exit_code)
        self.assertEqual(1, signout_response.call_count)
        self.assertIn("Successfully logged out of Amazon", response.output)

    @responses.activate
    def test_check_session_command(self):
        # GIVEN
        self.given_persisted_session_exists()

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "check-session"
                                      ])

        self.assertEqual(0, response.exit_code)
        self.assertIn("A persisted session exists", response.output)

    @responses.activate
    def test_history_command(self):
        # GIVEN
        year = 2023
        start_index = 10
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        resp = self.given_order_history_exists(year, start_index)

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "history", "--year", year, "--start-index", start_index, "--single-page"])

        # THEN
        self.assertEqual(0, response.exit_code)
        self.assert_login_responses_success()
        self.assertEqual(1, resp.call_count)
        self.assertIn("Order #112-0069846-3887437", response.output)
        self.assertIn("Order #113-1909885-6198667", response.output)
        self.assertIn("Order #112-4188066-0547448", response.output)
        self.assertIn("Order #112-9685975-5907428", response.output)
        self.assertIn("Order #112-1544475-9165068", response.output)
        self.assertIn("Order #112-9858173-0430628", response.output)
        self.assertIn("Order #112-3899501-4971443", response.output)
        self.assertIn("Order #112-2545298-6805068", response.output)
        self.assertIn("Order #113-4970960-6452217", response.output)
        self.assertIn("Order #112-9733602-9062669", response.output)

    @responses.activate
    def test_order_command(self):
        # GIVEN
        order_id = "112-2961628-4757846"
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-112-2961628-4757846.html"), "r",
                  encoding="utf-8") as f:
            resp1 = responses.add(
                responses.GET,
                f"{self.test_config.constants.ORDER_DETAILS_URL}?orderID={order_id}",
                body=f.read(),
                status=200,
            )

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "order", order_id
                                      ])

        # THEN
        self.assertEqual(0, response.exit_code)
        self.assertEqual(1, resp1.call_count)
        self.assert_login_responses_success()
        self.assertIn("Order #112-2961628-4757846", response.output)

    @responses.activate
    def test_order_command_json_format(self):
        # GIVEN
        order_id = "112-2961628-4757846"
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-112-2961628-4757846.html"), "r",
                  encoding="utf-8") as f:
            responses.add(
                responses.GET,
                f"{self.test_config.constants.ORDER_DETAILS_URL}?orderID={order_id}",
                body=f.read(),
                status=200,
            )

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "--format", "json",
                                          "order", order_id
                                      ])

        # THEN the banner and progress text are suppressed and stdout is valid JSON
        self.assertEqual(0, response.exit_code)
        data = json.loads(response.output)
        self.assertEqual(order_id, data["order_number"])
        self.assertIn("grand_total", data)
        self.assertIsInstance(data["shipments"], list)
        self.assertNotIn("parsed", data)
        self.assertNotIn("config", data)

    @responses.activate
    def test_order_command_json_output_file_is_utf8(self):
        # GIVEN
        order_id = "112-2961628-4757846"
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-112-2961628-4757846.html"), "r",
                  encoding="utf-8") as f:
            responses.add(
                responses.GET,
                f"{self.test_config.constants.ORDER_DETAILS_URL}?orderID={order_id}",
                body=f.read(),
                status=200,
            )
        output_path = os.path.join(os.path.dirname(self.test_config.config_path), "export.json")

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "--format", "json",
                                          "--output", output_path,
                                          "order", order_id
                                      ])

        # THEN the payload is written to the file as UTF-8 (no BOM), not to stdout
        self.assertEqual(0, response.exit_code)
        self.assertIn("Output written to", response.output)
        self.assertTrue(os.path.exists(output_path))
        with open(output_path, "rb") as f:
            raw = f.read()
        self.assertNotEqual(b"\xef\xbb\xbf", raw[:3])
        data = json.loads(raw.decode("utf-8"))
        self.assertEqual(order_id, data["order_number"])

    @responses.activate
    def test_history_command_json_format(self):
        # GIVEN
        year = 2023
        start_index = 10
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        self.given_order_history_exists(year, start_index)

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "--format", "json",
                                          "history", "--year", year, "--start-index", start_index, "--single-page"
                                      ])

        # THEN stdout is a valid JSON array of orders
        self.assertEqual(0, response.exit_code)
        data = json.loads(response.output)
        self.assertIsInstance(data, list)
        order_numbers = [o["order_number"] for o in data]
        self.assertIn("112-0069846-3887437", order_numbers)
        self.assertIn("112-9733602-9062669", order_numbers)

    def _sample_csv_order(self, items):
        # A lightweight stand-in carrying every attribute the CSV row builders read, so the helpers
        # can be unit-tested without a live parse.
        return SimpleNamespace(
            index=0, order_number="123-4567890-1234567", order_placed_date=datetime.date(2024, 1, 2),
            cancelled=False, grand_total=3.0, grand_total_ttc=None, subtotal=3.0, shipping_total=0.0,
            free_shipping=None, total_before_tax=3.0, estimated_tax=0.0, gift_card=None, gift_wrap=None,
            import_fees_deposit=None, promotion_applied=None, coupon_savings=None, reward_points=None,
            subscription_discount=None, multibuy_discount=None, amazon_discount=None, refund_total=None,
            payment_method="Visa", payment_method_last_4=1234,
            recipient=SimpleNamespace(name="Alex Laird", address="1 Main St\nParis"),
            order_details_link="https://www.amazon.fr/order", items=items)

    def test_orders_to_csv_order_level_joins_items(self):
        # GIVEN an Order with two Items
        items = [
            SimpleNamespace(asin="AAAAAAAAAA", title="First thing", quantity=2, price=1.0, condition=None,
                            seller=None, return_status=None, return_eligible_date=None, link="l1", image_link=None),
            SimpleNamespace(asin="BBBBBBBBBB", title="Second thing", quantity=None, price=2.0, condition=None,
                            seller=None, return_status=None, return_eligible_date=None, link="l2", image_link=None),
        ]
        order = self._sample_csv_order(items)

        # WHEN producing order-level CSV
        rows = list(csv.DictReader(io.StringIO(cli._orders_to_csv([order], "order"))))

        # THEN one row per Order, with the Items collapsed into a single ";"-separated cell
        self.assertEqual(1, len(rows))
        self.assertEqual("123-4567890-1234567", rows[0]["order_number"])
        self.assertEqual("2", rows[0]["item_count"])
        self.assertIn("2x First thing (AAAAAAAAAA)", rows[0]["items"])
        self.assertIn("1x Second thing (BBBBBBBBBB)", rows[0]["items"])
        self.assertIn(";", rows[0]["items"])
        # the multi-line recipient address is collapsed into one cell
        self.assertEqual("1 Main St Paris", rows[0]["recipient_address"])

    def test_orders_to_csv_item_level_keyed_by_asin(self):
        # GIVEN an Order with two Items
        items = [
            SimpleNamespace(asin="AAAAAAAAAA", title="First thing", quantity=2, price=1.0, condition="New",
                            seller=None, return_status=None, return_eligible_date=None, link="l1", image_link=None),
            SimpleNamespace(asin="BBBBBBBBBB", title="Second thing", quantity=1, price=2.0, condition=None,
                            seller=None, return_status=None, return_eligible_date=None, link="l2", image_link=None),
        ]
        order = self._sample_csv_order(items)

        # WHEN producing item-level CSV
        reader = csv.DictReader(io.StringIO(cli._orders_to_csv([order], "item")))
        rows = list(reader)

        # THEN one row per Item, keyed by ASIN, carrying the parent Order context
        self.assertEqual("asin", reader.fieldnames[0])
        self.assertEqual(["AAAAAAAAAA", "BBBBBBBBBB"], [r["asin"] for r in rows])
        self.assertEqual("First thing", rows[0]["title"])
        self.assertEqual("123-4567890-1234567", rows[0]["order_number"])
        self.assertEqual("3.0", rows[0]["order_grand_total"])

    @responses.activate
    def test_order_command_csv_format(self):
        # GIVEN
        order_id = "112-2961628-4757846"
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-112-2961628-4757846.html"), "r",
                  encoding="utf-8") as f:
            responses.add(responses.GET,
                          f"{self.test_config.constants.ORDER_DETAILS_URL}?orderID={order_id}",
                          body=f.read(), status=200)

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "--format", "csv",
                                          "order", order_id
                                      ])

        # THEN stdout is valid CSV with one order row and the items collapsed into one cell
        self.assertEqual(0, response.exit_code)
        rows = list(csv.DictReader(io.StringIO(response.output)))
        self.assertEqual(1, len(rows))
        self.assertEqual(order_id, rows[0]["order_number"])
        self.assertEqual("1", rows[0]["item_count"])
        self.assertIn("B01NAWKYZ0", rows[0]["items"])

    @responses.activate
    def test_order_command_csv_item_level(self):
        # GIVEN
        order_id = "112-2961628-4757846"
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-112-2961628-4757846.html"), "r",
                  encoding="utf-8") as f:
            responses.add(responses.GET,
                          f"{self.test_config.constants.ORDER_DETAILS_URL}?orderID={order_id}",
                          body=f.read(), status=200)

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "--format", "csv", "--csv-level", "item",
                                          "order", order_id
                                      ])

        # THEN stdout is valid CSV with one row per Item, keyed by ASIN
        self.assertEqual(0, response.exit_code)
        rows = list(csv.DictReader(io.StringIO(response.output)))
        self.assertEqual(1, len(rows))
        self.assertEqual("B01NAWKYZ0", rows[0]["asin"])
        self.assertEqual(order_id, rows[0]["order_number"])

    @responses.activate
    def test_history_command_csv_format(self):
        # GIVEN
        year = 2023
        start_index = 10
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        self.given_order_history_exists(year, start_index)

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "--format", "csv",
                                          "history", "--year", year, "--start-index", start_index, "--single-page"
                                      ])

        # THEN stdout is valid CSV with one row per Order
        self.assertEqual(0, response.exit_code)
        rows = list(csv.DictReader(io.StringIO(response.output)))
        order_numbers = [r["order_number"] for r in rows]
        self.assertIn("112-0069846-3887437", order_numbers)
        self.assertIn("112-9733602-9062669", order_numbers)
        self.assertIn("items", rows[0])

    @responses.activate
    def test_history_command_all_years(self):
        # GIVEN a history landing page whose year dropdown lists 2024 and 2018, and the per-year pages
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-history-all-years-landing.html"), "r",
                  encoding="utf-8") as f:
            responses.add(
                responses.GET,
                f"{self.test_config.constants.ORDER_HISTORY_URL}?timeFilter=year-{datetime.date.today().year}",
                body=f.read(),
                status=200,
            )
        self.given_order_history_exists(2024, 0)
        self.given_order_history_exists(2018, 0)

        # WHEN exporting all years at once
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "--format", "csv",
                                          "history", "--all-years", "--single-page"
                                      ])

        # THEN one CSV with Orders from every discovered year
        self.assertEqual(0, response.exit_code)
        rows = list(csv.DictReader(io.StringIO(response.output)))
        order_numbers = [r["order_number"] for r in rows]
        self.assertIn("111-1212549-9423423", order_numbers)  # from 2024
        self.assertIn("111-1312286-5482642", order_numbers)  # from 2018

    @responses.activate
    def test_history_command_all_years_rejects_time_filter(self):
        # GIVEN
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()

        # WHEN --all-years is combined with --year
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "history", "--all-years", "--year", 2024
                                      ])

        # THEN it fails with a clear message
        self.assertEqual(2, response.exit_code)
        self.assertIn("--all-years cannot be combined", response.output)

    @responses.activate
    def test_history_command_last_3_months(self):
        # GIVEN a 3-month time filter (no --year), the invocation that previously crashed
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        resp = self.given_order_history_exists_for_time_filter("months-3", "order-history-2024-0.html")

        # WHEN fetching the last 3 months without specifying a year
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "history", "--last-3-months", "--single-page"
                                      ])

        # THEN it succeeds (a lone time filter must not be treated as a conflict)
        self.assertEqual(0, response.exit_code)
        self.assertEqual(1, resp.call_count)

    @responses.activate
    def test_history_command_rejects_multiple_time_filters(self):
        # GIVEN
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()

        # WHEN two mutually exclusive time filters are combined
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "history", "--last-3-months", "--last-30-days"
                                      ])

        # THEN it fails with a clear message
        self.assertEqual(2, response.exit_code)
        self.assertIn("Only one of", response.output)

    @responses.activate
    def test_track_command(self):
        # GIVEN
        order_id = "112-5939971-8962610"
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "orders", f"order-details-{order_id}.html"), "r",
                  encoding="utf-8") as f:
            responses.add(
                responses.GET,
                f"{self.test_config.constants.ORDER_DETAILS_URL}?orderID={order_id}",
                body=f.read(),
                status=200,
            )
        tracking_link = (f"{self.test_config.constants.BASE_URL}/gp/your-account/ship-track"
                         "?itemId=jhmjovklllrovop&orderId=112-5939971-8962610&shipmentId=QHsqp5CyV"
                         "&packageIndex=0&ref_=ppx_hzod_shipconns_dt_b_track_package_0")
        with open(os.path.join(self.RESOURCES_DIR, "orders", "ship-track-fr.html"), "r", encoding="utf-8") as f:
            tracking_resp = responses.add(responses.GET, tracking_link, body=f.read(), status=200)

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "track", order_id
                                      ])

        # THEN
        self.assertEqual(0, response.exit_code)
        self.assertEqual(1, tracking_resp.call_count)
        self.assertIn("Tracking #FR1234567890", response.output)
        self.assertIn("OUT_FOR_DELIVERY", response.output)

    @responses.activate
    def test_track_command_json_format(self):
        # GIVEN
        order_id = "112-5939971-8962610"
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "orders", f"order-details-{order_id}.html"), "r",
                  encoding="utf-8") as f:
            responses.add(
                responses.GET,
                f"{self.test_config.constants.ORDER_DETAILS_URL}?orderID={order_id}",
                body=f.read(),
                status=200,
            )
        tracking_link = (f"{self.test_config.constants.BASE_URL}/gp/your-account/ship-track"
                         "?itemId=jhmjovklllrovop&orderId=112-5939971-8962610&shipmentId=QHsqp5CyV"
                         "&packageIndex=0&ref_=ppx_hzod_shipconns_dt_b_track_package_0")
        with open(os.path.join(self.RESOURCES_DIR, "orders", "ship-track-fr.html"), "r", encoding="utf-8") as f:
            responses.add(responses.GET, tracking_link, body=f.read(), status=200)

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "--format", "json",
                                          "track", order_id
                                      ])

        # THEN stdout is a valid JSON array of trackings
        self.assertEqual(0, response.exit_code)
        data = json.loads(response.output)
        self.assertIsInstance(data, list)
        self.assertEqual("FR1234567890", data[0]["tracking_id"])

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_transactions_command(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2024, 10, 11)
        days = 1
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-snippet.html"),
                  "r", encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        response = self.runner.invoke(
            amazon_orders_cli,
            [
                "--config-path", self.test_config.config_path,
                "--username", "some-username@gmail.com",
                "--password", "some-password",
                "transactions", "--days",
                days,
            ],
        )

        # THEN
        self.assertEqual(0, response.exit_code)
        self.assertEqual(1, resp.call_count)
        self.assert_login_responses_success()
        self.assertIn("1 Transactions parsed", response.output)
        self.assertIn("Transaction: 2024-10-11\n  Order #123-4567890-1234567\n  Grand Total: -$45.19", response.output)

    @responses.activate
    def test_balance_command(self):
        # GIVEN
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "balance", "balance.html"), "r", encoding="utf-8") as f:
            resp = responses.add(
                responses.GET,
                self.test_config.constants.GIFT_CARD_BALANCE_URL,
                body=f.read(),
                status=200,
            )

        # WHEN
        response = self.runner.invoke(
            amazon_orders_cli,
            [
                "--config-path", self.test_config.config_path,
                "--username", "some-username@gmail.com",
                "--password", "some-password",
                "balance",
            ],
        )

        # THEN
        self.assertEqual(0, response.exit_code)
        self.assertEqual(1, resp.call_count)
        self.assert_login_responses_success()
        self.assertIn("Gift Card Balance: $25.00", response.output)

    @responses.activate
    def test_balance_command_json_format(self):
        # GIVEN
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "balance", "balance.html"), "r", encoding="utf-8") as f:
            responses.add(
                responses.GET,
                self.test_config.constants.GIFT_CARD_BALANCE_URL,
                body=f.read(),
                status=200,
            )

        # WHEN
        response = self.runner.invoke(
            amazon_orders_cli,
            [
                "--config-path", self.test_config.config_path,
                "--username", "some-username@gmail.com",
                "--password", "some-password",
                "--format", "json",
                "balance",
            ],
        )

        # THEN
        self.assertEqual(0, response.exit_code)
        data = json.loads(response.output)
        self.assertEqual(25.00, data["value"])
        self.assertEqual("$25.00", data["value_str"])

    @responses.activate
    def test_balance_command_csv_format(self):
        # GIVEN
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        with open(os.path.join(self.RESOURCES_DIR, "balance", "balance.html"), "r", encoding="utf-8") as f:
            responses.add(
                responses.GET,
                self.test_config.constants.GIFT_CARD_BALANCE_URL,
                body=f.read(),
                status=200,
            )

        # WHEN
        response = self.runner.invoke(
            amazon_orders_cli,
            [
                "--config-path", self.test_config.config_path,
                "--username", "some-username@gmail.com",
                "--password", "some-password",
                "--format", "csv",
                "balance",
            ],
        )

        # THEN
        self.assertEqual(0, response.exit_code)
        rows = list(csv.DictReader(io.StringIO(response.output)))
        self.assertEqual(1, len(rows))
        self.assertEqual("25.0", rows[0]["value"])
        self.assertEqual("$25.00", rows[0]["value_str"])

    @responses.activate
    def test_history_command_error(self):
        # GIVEN
        self.given_unauthenticated_home_page()
        with open(os.path.join(self.RESOURCES_DIR, "auth", "signin.html"), "r", encoding="utf-8") as f:
            resp1 = responses.add(
                responses.GET,
                self.test_config.constants.SIGN_IN_URL,
                body=f.read(),
                status=200,
            )
        with open(os.path.join(self.RESOURCES_DIR, "auth", "post-signin-invalid-password.html"), "r",
                  encoding="utf-8") as f:
            resp2 = responses.add(
                responses.POST,
                self.test_config.constants.SIGN_IN_URL,
                body=f.read(),
                status=200,
            )

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "history"
                                      ])

        # THEN
        self.assertEqual(2, response.exit_code)
        self.assertEqual(1, resp1.call_count)
        self.assertEqual(1, resp2.call_count)
        self.assertIn("Error from Amazon: There was a problem. Your password is incorrect.", response.output)

    @responses.activate
    def test_order_command_error(self):
        # GIVEN
        self.given_unauthenticated_home_page()
        with open(os.path.join(self.RESOURCES_DIR, "auth", "signin.html"), "r", encoding="utf-8") as f:
            resp1 = responses.add(
                responses.GET,
                self.test_config.constants.SIGN_IN_URL,
                body=f.read(),
                status=200,
            )
        with open(os.path.join(self.RESOURCES_DIR, "auth", "post-signin-invalid-password.html"), "r",
                  encoding="utf-8") as f:
            resp2 = responses.add(
                responses.POST,
                self.test_config.constants.SIGN_IN_URL,
                body=f.read(),
                status=200,
            )

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "--username", "some-username@gmail.com",
                                          "--password", "some-password",
                                          "order", "1234-fake-id"
                                      ])

        # THEN
        self.assertEqual(2, response.exit_code)
        self.assertEqual(1, resp1.call_count)
        self.assertEqual(1, resp2.call_count)
        self.assertIn("Error from Amazon: There was a problem. Your password is incorrect.", response.output)

    @responses.activate
    def test_transactions_command_error(self):
        # GIVEN
        self.given_unauthenticated_home_page()
        with open(os.path.join(self.RESOURCES_DIR, "auth", "signin.html"), "r", encoding="utf-8") as f:
            resp1 = responses.add(
                responses.GET,
                self.test_config.constants.SIGN_IN_URL,
                body=f.read(),
                status=200,
            )
        with open(os.path.join(self.RESOURCES_DIR, "auth", "post-signin-invalid-password.html"), "r",
                  encoding="utf-8") as f:
            resp2 = responses.add(
                responses.POST,
                self.test_config.constants.SIGN_IN_URL,
                body=f.read(),
                status=200,
            )

        # WHEN
        response = self.runner.invoke(
            amazon_orders_cli,
            [
                "--config-path", self.test_config.config_path,
                "--username", "some-username@gmail.com",
                "--password", "some-password",
                "transactions"
            ],
        )

        # THEN
        self.assertEqual(2, response.exit_code)
        self.assertEqual(1, resp1.call_count)
        self.assertEqual(1, resp2.call_count)
        self.assertIn("Error from Amazon: There was a problem. Your password is incorrect.", response.output)

    @responses.activate
    def test_persisted_session_stale_logout(self):
        # GIVEN
        self.given_persisted_session_exists()
        self.given_unauthenticated_home_page()
        self.given_login_responses_success()
        auth_redirect_response = self.given_authenticated_url_redirects_to_login()
        signout_response = self.given_logout_response_success()

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "history"
                                      ])

        self.assertEqual(0, response.exit_code)
        self.assertEqual(1, auth_redirect_response.call_count)
        self.assertEqual(1, signout_response.call_count)
        self.assert_no_auth_cookies_persisted()
        self.assertIn("Amazon redirected to login", response.output)
        self.assertIn("logged out, so try running the command again", response.output)

    def test_update_config(self):
        # GIVEN
        self.test_config.save()
        with open(self.test_config.config_path, "r") as f:
            self.assertIn("max_auth_attempts: 10", f.read())

        # WHEN
        response = self.runner.invoke(amazon_orders_cli,
                                      [
                                          "--config-path", self.test_config.config_path,
                                          "update-config", "max_auth_attempts", "7"
                                      ])

        # THEN
        self.assertEqual(0, response.exit_code)
        self.assertIn("max_auth_attempts\" updated", response.output)
        with open(self.test_config.config_path, "r") as f:
            self.assertIn("max_auth_attempts: 7", f.read())

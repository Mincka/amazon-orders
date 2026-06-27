__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import datetime
import json
import os
from unittest.mock import Mock, patch

from bs4 import BeautifulSoup

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.order import Order
from amazonorders.exception import AmazonOrdersError
from tests.unittestcase import UnitTestCase


class TestOrder(UnitTestCase):
    def test_order_currency_stripped(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-currency-stripped-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.subtotal, 1111.99)
        self.assertEqual(order.shipping_total, 2222.99)
        self.assertEqual(order.total_before_tax, 3333.99)
        self.assertEqual(order.estimated_tax, 4444.99)
        self.assertIsNone(order.refund_total)
        self.assertIsNone(order.subscription_discount)
        self.assertEqual(order.grand_total, 7777.99)

    def test_order_promotion_applied(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-promotion-applied-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.promotion_applied, -0.05)

    def test_order_subscriptions_and_reward_points(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-subscriptions-and-reward-points-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.subscription_discount, -0.78)
        self.assertEqual(order.reward_points, -5.98)

    def test_order_coupon_savings(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-coupon-savings.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.coupon_savings, -3.89)

    def test_order_free_shipping(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-111-6778632-7354601.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.free_shipping, -2.99)

    def test_order_coupon_savings_multiple(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-coupon-savings-multiple.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.coupon_savings, -1.29)

    def test_order_amazon_discount(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-amazon-discount-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.amazon_discount, -1.62)

    def test_order_gift_wrap(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-gift-wrap-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.gift_wrap, 3.99)

    def test_order_multibuy_discount(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-multibuy-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.multibuy_discount, -3.74)

    def test_order_gift_card(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-gift-card-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.gift_card, -2.37)

    def test_order_fr_full_details_summary(self):
        # GIVEN an amazon.fr order details page with a French order summary ("Récapitulatif")
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-fr-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN the French labels are parsed into the detail fields
        self.assertEqual(55.80, order.subtotal)             # "Articles :"
        self.assertEqual(0.00, order.shipping_total)        # "Livraison :"
        self.assertEqual(55.80, order.total_before_tax)     # "Total hors TVA :"
        self.assertEqual(11.17, order.estimated_tax)        # "Estimation de la TVA :"
        self.assertEqual(-66.97, order.gift_card)           # "Montant du chèque-cadeau :"
        # grand_total is the gross "Total" row (matching the listing); the bold "Montant total TTC"
        # is the amount actually charged (0,00 € here, fully paid by gift card)
        self.assertEqual(66.97, order.grand_total)          # "Total :"
        self.assertEqual(0.00, order.grand_total_ttc)       # "Montant total TTC :"
        # the amazon.fr payment widget: prefer the card instrument over the gift card
        self.assertEqual("Mastercard World Elite", order.payment_method)
        self.assertEqual(1234, order.payment_method_last_4)
        # the item seller is labelled "Vendu par : X" (with a French no-break space before the colon)
        self.assertEqual(1, len(order.items))
        self.assertIsNotNone(order.items[0].seller)
        self.assertEqual("Cable Matters", order.items[0].seller.name)

    def test_order_fr_alt_summary_com_localized_labels(self):
        # GIVEN an amazon.fr order using the ".com-localized" summary layout, whose labels differ
        # from the main French template ("Sous-total du ou des articles", "Total hors taxes",
        # "Impôt", "Total pour cette commande")
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-fr-alt-summary-snippet.html"),
                  "r", encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN every row maps to a populated field
        self.assertEqual(9.43, order.subtotal)              # "Sous-total du ou des articles :"
        self.assertEqual(-2.00, order.promotion_applied)    # "Promotions :"
        self.assertEqual(7.43, order.total_before_tax)      # "Total hors taxes :"
        self.assertEqual(0.52, order.estimated_tax)         # "Impôt :"
        self.assertEqual(7.95, order.grand_total)           # "Total pour cette commande :"

    def test_order_fr_digital_summary_outside_subtotals_container(self):
        # GIVEN an amazon.fr digital order that renders the summary rows outside the usual
        # orderSubtotals / od-subtotals container, and labels before-tax as "Montant HT"
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-fr-digital-snippet.html"),
                  "r", encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN the totals are still parsed via the fallback selector (no gross "Total" row here, so
        # grand_total falls back to the bold "Montant total TTC")
        self.assertEqual(20.56, order.grand_total)          # "Montant total TTC :"
        self.assertEqual(20.56, order.grand_total_ttc)      # "Montant total TTC :"
        self.assertEqual(17.13, order.total_before_tax)     # "Montant HT :"
        self.assertEqual(3.43, order.estimated_tax)         # bare "TVA :" (exact-matched)

    def test_order_full_details_grand_total_keeps_clone(self):
        # GIVEN a history "clone" carrying the listing "Total", and a details page that also exposes
        # the net "Montant total TTC"
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-fr-snippet.html"),
                  "r", encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)
        clone = Mock()
        clone.index = 3
        clone.cancelled = False
        clone.order_number = "403-1000003-1000003"
        clone.order_details_link = "https://www.amazon.fr/gp/your-account/order-details"
        clone.grand_total = 66.97
        clone.order_placed_date = datetime.date(2026, 6, 22)
        clone.recipient = Mock()
        clone.shipments = []
        clone.items = []

        # WHEN the full-details Order is built from the details page with that clone
        order = Order(parsed, self.test_config, full_details=True, clone=clone)

        # THEN grand_total stays the clone's listing value (history and --full-details agree), while
        # the net-of-gift-card amount is exposed separately as grand_total_ttc
        self.assertEqual(66.97, order.grand_total)
        self.assertEqual(0.00, order.grand_total_ttc)

    def test_order_full_details_cancelled_clone_skips_grand_total(self):
        # GIVEN a details page with no parseable grand total, for an order already known (via the
        # history clone) to be cancelled — the cancelled status is not re-rendered on the details page
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-missing-grand-total-snippet.html"),
                  "r", encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)
        clone = Mock()
        clone.index = 11
        clone.cancelled = True
        clone.order_number = "403-1000004-1000004"
        clone.order_details_link = "https://www.amazon.fr/gp/your-account/order-details"
        clone.grand_total = None
        clone.order_placed_date = datetime.date(2026, 4, 7)
        clone.recipient = Mock()
        clone.shipments = []
        clone.items = []

        # WHEN (self.test_config raises on a missing required total when an order is NOT cancelled)
        order = Order(parsed, self.test_config, full_details=True, clone=clone)

        # THEN the cancelled flag short-circuits totals parsing: no raise/warn, no total
        self.assertTrue(order.cancelled)
        self.assertIsNone(order.grand_total)

    def test_order_fr_import_fees_deposit(self):
        # GIVEN an international amazon.fr order whose summary includes an import-fees deposit
        # ("Acompte Frais d'Import"), which is added on top of the gross "Total" to reach the
        # charged "Montant total TTC"
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-fr-import-fees-snippet.html"),
                  "r", encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN the import fee is captured separately, and Total + import fee == charged TTC
        self.assertEqual(3.42, order.import_fees_deposit)
        self.assertEqual(52.09, order.grand_total)
        self.assertEqual(55.51, order.grand_total_ttc)
        self.assertEqual(order.grand_total_ttc, round(order.grand_total + order.import_fees_deposit, 2))

    def test_order_fr_cancelled_details_page_no_clone(self):
        # GIVEN an amazon.fr cancelled order's details page parsed WITHOUT a history clone (the
        # `order <id>` path). Amazon strips the order number and totals and renders the cancellation
        # as "Cette commande a été annulée." in h4.a-alert-heading (French, not "cancelled").
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-fr-cancelled-snippet.html"),
                  "r", encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN (self.test_config raises on a missing required order number when an order is NOT cancelled)
        order = Order(parsed, self.test_config, full_details=True)

        # THEN the FR cancellation is detected, making order_number/totals non-required (no raise)
        self.assertTrue(order.cancelled)
        self.assertIsNone(order.order_number)
        self.assertIsNone(order.grand_total)

    def test_order_to_dict_is_json_serializable(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-112-2961628-4757846.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)
        order = Order(parsed, self.test_config, full_details=True)

        # WHEN
        data = order.to_dict()

        # THEN internal attributes are excluded
        self.assertNotIn("parsed", data)
        self.assertNotIn("config", data)
        # dates are serialized to ISO strings and nested entities to dicts
        self.assertEqual("2020-10-18", data["order_placed_date"])
        self.assertIsInstance(data["recipient"], dict)
        self.assertEqual("Alex Laird", data["recipient"]["name"])
        self.assertIsInstance(data["shipments"], list)
        self.assertIsInstance(data["shipments"][0]["items"], list)
        self.assertEqual(76.11, data["grand_total"])
        # and the whole structure round-trips through json
        self.assertIsInstance(json.loads(json.dumps(data)), dict)

    def test_order_fr_physical_grand_total(self):
        # GIVEN a physical amazon.fr order whose total renders in the a-span2 header column
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-history-fr-physical-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config)

        # THEN
        self.assertEqual(order.grand_total, 13.04)

    def test_order_fr_cancelled_no_grand_total_warning(self):
        # GIVEN a cancelled amazon.fr order ("Annulé(s)") which has no total column
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-history-fr-cancelled-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        with patch("amazonorders.entity.order.logger") as mock_logger:
            order = Order(parsed, self.test_config)

        # THEN the order is recognized as cancelled and no grand_total warning is emitted
        self.assertTrue(order.cancelled)
        self.assertIsNone(order.grand_total)
        mock_logger.warning.assert_not_called()

    def test_order_fr_digital_credit_non_monetary_grand_total(self):
        # GIVEN a digital amazon.fr order (e.g. Audible) whose total is a credit, not a monetary
        # amount, and renders in the wider a-span8 a-span-last header column
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-history-fr-digital-credit-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        with patch("amazonorders.entity.order.logger") as mock_logger:
            order = Order(parsed, self.test_config)

        # THEN a non-monetary total is treated as absent, without a warning
        self.assertIsNone(order.grand_total)
        mock_logger.warning.assert_not_called()

    def test_order_missing_grand_total_raises_exception_by_default(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-missing-grand-total-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN / THEN
        with self.assertRaises(AmazonOrdersError) as context:
            Order(parsed, self.test_config, full_details=True)

        self.assertIn("grand_total could not be parsed", str(context.exception))
        self.assertIn("warn_on_missing_required_field=False", str(context.exception))

    def test_order_missing_grand_total_logs_warning_when_configured(self):
        # GIVEN
        config = AmazonOrdersConfig(data={
            "output_dir": self.test_output_dir,
            "cookie_jar_path": self.test_cookie_jar_path,
            "warn_on_missing_required_field": True
        })
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-missing-grand-total-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), config.bs4_parser)

        # WHEN
        with patch("amazonorders.entity.order.logger") as mock_logger:
            order = Order(parsed, config, full_details=True)

        # THEN
        self.assertIsNone(order.grand_total)
        mock_logger.warning.assert_called_once()
        self.assertIn("grand_total could not be parsed", mock_logger.warning.call_args[0][0])

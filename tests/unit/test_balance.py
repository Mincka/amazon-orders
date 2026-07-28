__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import os

import responses

from amazonorders.balance import AmazonBalance
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.exception import AmazonOrdersError, AmazonOrdersAuthRedirectError
from amazonorders.session import AmazonSession
from tests.unittestcase import UnitTestCase


class TestBalance(UnitTestCase):
    def setUp(self):
        super().setUp()

        self.amazon_session = AmazonSession("some-username@gmail.com",
                                            "some-password",
                                            config=self.test_config)

        self.amazon_balance = AmazonBalance(self.amazon_session)

    def given_balance_page_exists(self, html_file="balance.html", config=None):
        config = config or self.test_config
        with open(os.path.join(self.RESOURCES_DIR, "balance", html_file), "r", encoding="utf-8") as f:
            return responses.add(
                responses.GET,
                config.constants.GIFT_CARD_BALANCE_URL,
                body=f.read(),
                status=200,
            )

    def test_get_gift_card_balance_unauthenticated(self):
        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            self.amazon_balance.get_gift_card_balance()

        # THEN
        self.assertEqual("Call AmazonSession.login() to authenticate first.", str(cm.exception))

    @responses.activate
    def test_get_gift_card_balance(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        resp = self.given_balance_page_exists()

        # WHEN
        balance = self.amazon_balance.get_gift_card_balance()

        # THEN
        self.assertEqual(25.00, balance.value)
        self.assertEqual("$25.00", balance.value_str)
        self.assertEqual(1, resp.call_count)

    @responses.activate
    def test_get_gift_card_balance_localized(self):
        # GIVEN a storefront rendering the balance in a non-US format (amazon.fr)
        config = AmazonOrdersConfig(data={"domain": "amazon.fr",
                                          "output_dir": self.test_output_dir,
                                          "cookie_jar_path": self.test_cookie_jar_path})
        amazon_session = AmazonSession("some-username@gmail.com", "some-password", config=config)
        amazon_session.is_authenticated = True
        resp = self.given_balance_page_exists("balance-fr.html", config=config)

        # WHEN
        balance = AmazonBalance(amazon_session, config=config).get_gift_card_balance()

        # THEN
        self.assertEqual("https://www.amazon.fr/gp/css/gc/balance", config.constants.GIFT_CARD_BALANCE_URL)
        self.assertEqual(1175.50, balance.value)
        self.assertEqual("€", balance.currency)
        self.assertEqual(1, resp.call_count)

    @responses.activate
    def test_get_gift_card_balance_unparsable(self):
        # GIVEN an authenticated page with no balance figure (Amazon changed the markup)
        self.amazon_session.is_authenticated = True
        responses.add(
            responses.GET,
            self.test_config.constants.GIFT_CARD_BALANCE_URL,
            body="<html><body><div id='gc-balance-left-pane'></div></body></html>",
            status=200,
        )

        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            self.amazon_balance.get_gift_card_balance()

        # THEN
        self.assertIn("Could not parse the gift card balance", str(cm.exception))

    @responses.activate
    def test_get_gift_card_balance_session_expires(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        auth_redirect_response = self.given_authenticated_url_renders_login()
        signout_response = self.given_logout_response_success()

        # WHEN
        with self.assertRaises(AmazonOrdersAuthRedirectError) as cm:
            self.amazon_balance.get_gift_card_balance()

        # THEN
        self.assertIn("Amazon redirected to login.", str(cm.exception))
        self.assertFalse(self.amazon_session.is_authenticated)
        self.assertEqual(1, auth_redirect_response.call_count)
        self.assertEqual(1, signout_response.call_count)

    @responses.activate
    def test_to_dict(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        self.given_balance_page_exists()

        # WHEN
        balance = self.amazon_balance.get_gift_card_balance()

        # THEN
        self.assertEqual({"value": 25.00, "value_str": "$25.00", "currency": "$"},
                         balance.to_dict())

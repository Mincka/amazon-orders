__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import logging
from typing import Optional

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.gift_card_balance import GiftCardBalance
from amazonorders.exception import AmazonOrdersError
from amazonorders.session import AmazonSession

logger = logging.getLogger(__name__)


class AmazonBalance:
    """
    Using an authenticated :class:`~amazonorders.session.AmazonSession`, can be used to query Amazon
    for the account's gift card balance.
    """

    def __init__(self,
                 amazon_session: AmazonSession,
                 debug: Optional[bool] = None,
                 config: Optional[AmazonOrdersConfig] = None) -> None:
        if not debug:
            debug = amazon_session.debug
        if not config:
            config = amazon_session.config

        #: The session to use for requests.
        self.amazon_session: AmazonSession = amazon_session
        #: The config to use.
        self.config: AmazonOrdersConfig = config

        #: Setting logger to ``DEBUG`` will send output to ``stderr``.
        self.debug: bool = debug
        if self.debug:
            logger.setLevel(logging.DEBUG)

    def get_gift_card_balance(self) -> GiftCardBalance:
        """
        Get the gift card balance of the account.

        :return: The account's :class:`~amazonorders.entity.gift_card_balance.GiftCardBalance`.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        page_response = self.amazon_session.get(self.config.constants.GIFT_CARD_BALANCE_URL)
        self.amazon_session.check_response(page_response)

        balance = GiftCardBalance(page_response.parsed, self.config)

        # An authenticated page that has no balance figure means the markup moved, not that the
        # account has no credit — Amazon renders "0.00" for an empty balance. Fail loudly.
        if balance.value is None:
            raise AmazonOrdersError(
                "Could not parse the gift card balance from "
                f"{self.config.constants.GIFT_CARD_BALANCE_URL}. Amazon may have changed the page."
            )

        return balance

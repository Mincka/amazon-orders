__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import logging
from typing import Optional

from bs4 import Tag

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable

logger = logging.getLogger(__name__)


class GiftCardBalance(Parsable):
    """
    An Amazon account's gift card balance ("Your account balance", "Solde de votre compte") — the
    prepaid credit Amazon spends before charging the payment method on an Order.

    The balance is a single figure on its own page, so unlike the other entities this one is built
    from the whole parsed page rather than from a row of a listing.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        super().__init__(parsed, config)

        #: The balance as rendered by the storefront, e.g. ``"$25.00"`` or ``"175,00 €"``.
        self.value_str: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_GIFT_CARD_BALANCE_SELECTOR
        )
        #: The balance as a primitive, in the storefront's currency.
        self.value: Optional[float] = self.safe_parse(self._parse_value)
        #: The currency symbol of the storefront the balance was read from.
        self.currency: Optional[str] = getattr(self.config.constants, "CURRENCY_SYMBOL", None)

    def __repr__(self) -> str:
        return f"<GiftCardBalance: {self.value_str}>"

    def __str__(self) -> str:  # pragma: no cover
        return f"GiftCardBalance: {self.value_str}"

    def _parse_value(self) -> Optional[float]:
        if not self.value_str:
            return None
        value = self.to_currency(self.value_str)
        return float(value) if value is not None else None

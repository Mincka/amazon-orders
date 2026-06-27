__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import logging
import re
from datetime import date
from typing import Any, Dict, Union, Optional

from bs4 import Tag
from dateutil import parser as date_parser

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable, _localize_month_names
from amazonorders.exception import AmazonOrdersError

logger = logging.getLogger(__name__)


def _to_date(value: Optional[str]) -> Optional[date]:
    """
    Parse a (possibly localized, e.g. French "26 juin 2026") date string, returning ``None`` if it
    cannot be parsed.
    """
    if not value:
        return None
    try:
        return date_parser.parse(_localize_month_names(value), fuzzy=True).date()
    except (ValueError, OverflowError):
        return None


class Transaction(Parsable):
    """
    An Amazon Transaction.

    Older storefronts render Transactions as HTML parsed via CSS selectors. Newer storefronts
    (e.g. amazon.fr) embed each Transaction as a JSON object in the page's ``__NEXT_DATA__`` blob;
    passing that object as ``data`` populates the same fields from JSON instead (which is
    locale-independent and more robust than scraping the rendered markup).
    """

    def __init__(self,
                 parsed: Optional[Tag],
                 config: AmazonOrdersConfig,
                 completed_date: Optional[date] = None,
                 data: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(parsed, config)  # type: ignore[arg-type]

        if data is not None:
            self._populate_from_json(data, completed_date)
            return

        #: The Transaction completed date.
        self.completed_date: Optional[date] = completed_date
        #: The Transaction payment method.
        self.payment_method: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRANSACTION_PAYMENT_METHOD_SELECTOR
        )
        #: The Transaction payment method's last digits, parsed from :attr:`payment_method`.
        #: ``None`` if no masked digits.
        self.payment_method_last_4: Optional[str] = self.safe_parse(self._parse_payment_method_last_4)
        #: The Transaction grand total.
        self.grand_total: Optional[float] = self.safe_parse(self._parse_grand_total)
        #: The Transaction was a refund or not.
        self.is_refund: bool = bool(self.grand_total and self.grand_total > 0)
        #: The Transaction Order number.
        self.order_number: Optional[str] = self.safe_parse(self._parse_order_number)
        #: The Transaction Order details link.
        self.order_details_link: Optional[str] = self.safe_parse(self._parse_order_details_link)
        #: The Transaction seller name.
        self.seller: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRANSACTION_SELLER_NAME_SELECTOR
        )

    def _populate_from_json(self,
                            data: Dict[str, Any],
                            completed_date: Optional[date]) -> None:
        self.completed_date = completed_date or _to_date(data.get("formattedDate"))
        amount = data.get("formattedAmount")
        self.grand_total = self.to_currency(amount) if amount else None

        # Amazon labels each Transaction's amount as a "Charge" or "Refund" (locale-independent);
        # fall back to the sign of the amount if that detail is missing.
        status_type = (data.get("statusInfo") or {}).get("amountDetailsStatusType")
        if status_type:
            self.is_refund = status_type.lower() == "refund"
        else:
            self.is_refund = bool(self.grand_total and self.grand_total > 0)

        payment_method = data.get("paymentMethodDisplayStringData") or {}
        name = payment_method.get("paymentMethodName")
        last_4 = (payment_method.get("paymentMethodNumber") or {}).get("lastDigits")
        self.payment_method_last_4 = last_4 or None
        if name and last_4:
            self.payment_method = f"{name} ****{last_4}"
        else:
            self.payment_method = name

        order_data = data.get("orderData") or []
        order = order_data[0] if order_data else {}
        self.order_number = self._order_number_from_json(order)
        self.order_details_link = order.get("orderDetailsUrl")
        if not self.order_details_link and self.order_number:
            self.order_details_link = \
                f"{self.config.constants.ORDER_DETAILS_URL}?orderID={self.order_number}"

        self.seller = data.get("statementDescriptor")

    @staticmethod
    def _order_number_from_json(order: Dict[str, Any]) -> Optional[str]:
        # Prefer the orderID embedded in the details URL (locale-independent), falling back to the
        # trailing number in the display string (e.g. "Commande n° 403-1000001-1000001"). Order
        # numbers may carry a leading letter, e.g. digital orders like "D01-2000001-2000001".
        match = re.search(r"orderID=([A-Za-z0-9][0-9-]*)", order.get("orderDetailsUrl") or "")
        if match:
            return match.group(1)
        match = re.search(r"([A-Za-z]?[0-9][0-9-]*[0-9])\s*$", order.get("orderDisplayString") or "")
        return match.group(1) if match else None

    def __repr__(self) -> str:
        return f"<Transaction {self.completed_date}: \"Order #{self.order_number}, Grand Total: {self.grand_total}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"Transaction {self.completed_date}: Order #{self.order_number}, Grand Total: {self.grand_total}"

    def _parse_grand_total(self) -> Union[float, int, None]:
        value = self.simple_parse(self.config.selectors.FIELD_TRANSACTION_GRAND_TOTAL_SELECTOR)

        value = self.to_currency(value)

        if value is None:  # pragma: no cover
            err_msg = ("Order.grand_total did not populate, but it's required. "
                       "Check if Amazon changed the HTML.")
            if not self.config.warn_on_missing_required_field:
                raise AmazonOrdersError(err_msg)
            else:
                logger.warning(err_msg)

        return value

    def _parse_order_number(self) -> Optional[str]:
        value = self.simple_parse(self.config.selectors.FIELD_TRANSACTION_ORDER_NUMBER_SELECTOR)

        if value is None:  # pragma: no cover
            err_msg = ("Transaction.order_number did not populate, but it's required. "
                       "Check if Amazon changed the HTML.")
            if not self.config.warn_on_missing_required_field:
                raise AmazonOrdersError(err_msg)
            else:
                logger.warning(err_msg)

                return None

        match = re.match(".*#([0-9-]+)$", value)
        value = match.group(1) if match else ""

        return value

    def _parse_order_details_link(self) -> Optional[str]:
        value = self.simple_parse(self.config.selectors.FIELD_TRANSACTION_ORDER_LINK_SELECTOR, attr_name="href")

        if not value and self.order_number:
            value = f"{self.config.constants.ORDER_DETAILS_URL}?orderID={self.order_number}"

        return value

    def _parse_payment_method_last_4(self) -> Optional[str]:
        if not self.payment_method:
            return None

        match = re.search(r"\*+(\d+)$", self.payment_method)

        return match.group(1) if match else None

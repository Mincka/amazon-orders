__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import json
import logging
from datetime import date
from typing import Any, List, Optional, TypeVar, Union

from bs4 import BeautifulSoup, Tag

from amazonorders import util
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.item import Item
from amazonorders.entity.parsable import Parsable
from amazonorders.entity.recipient import Recipient
from amazonorders.entity.shipment import Shipment
from amazonorders.exception import AmazonOrdersError

logger = logging.getLogger(__name__)

OrderEntity = TypeVar("OrderEntity", bound="Order")


class Order(Parsable):
    """
    An Amazon Order. If desired fields are populated as ``None``, ensure ``full_details`` is ``True`` when
    retrieving the Order (for instance, with :func:`~amazonorders.orders.AmazonOrders.get_order_history`), since
    by default it is ``False`` (enabling slows down querying).
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig,
                 full_details: bool = False,
                 clone: Optional[OrderEntity] = None,
                 index: Optional[int] = None,
                 order_number: Optional[str] = None) -> None:
        super().__init__(parsed, config)

        #: If the Orders full details were populated from its details page.
        self.full_details: bool = full_details

        #: Where the Order appeared in the history when it was queried. This will inevitably change (e.g. when a new
        #: Order is placed, all indexes will then be off by one), but is still captured as it may be applicable in
        #: various use-cases. Populated when the Order was fetched through
        #: :func:`~amazonorders.orders.AmazonOrders.get_order_history` (use ``start_index`` to correlate), or when
        #: the ``clone`` has its ``index`` set.
        self.index: Optional[int] = index if index is not None else (clone.index if clone else None)

        #: ``True`` if the Order was cancelled. When ``True``, fields like ``grand_total`` and the totals on the
        #: details page may be ``None`` because Amazon stops rendering them.
        self.cancelled: bool = clone.cancelled if clone else bool(
            self.parsed and util.select(self.parsed, self.config.selectors.ORDER_SKIP_TOTALS))

        #: The Order Shipments.
        self.shipments: List[Shipment] = clone.shipments if clone else self._parse_shipments()
        #: The Order Items.
        self.items: List[Item] = clone.items if clone and not full_details else self._parse_items()
        #: The Order number. May be ``None`` only when the Order is :attr:`cancelled` and Amazon stripped the order
        #: number from the details page (the ``order_number`` parameter is used as a fallback in that case).
        self.order_number: Optional[str] = clone.order_number if clone else self.safe_simple_parse(
            selector=self.config.selectors.FIELD_ORDER_NUMBER_SELECTOR,
            required=not self.cancelled,
            prefix_split="#",
            prefix_split_fuzzy=True) or order_number
        #: The Order details link.
        self.order_details_link: Optional[str] = clone.order_details_link if clone else self.safe_parse(
            self._parse_order_details_link)
        #: The Order grand total — the value shown as "Total" on the order history listing (gross of
        #: a gift card, net of order-level discounts). Whenever the history clone is available it is
        #: authoritative, so ``history`` and ``history --full-details`` always agree; only a direct
        #: details-page parse (the ``order`` command) derives it from the page. See ``grand_total_ttc``
        #: for amazon.fr's net-of-gift-card amount.
        self.grand_total: Optional[float] = clone.grand_total if clone \
            else self.safe_parse(self._parse_grand_total)
        #: The Order placed date.
        self.order_placed_date: date = clone.order_placed_date if clone else self.safe_simple_parse(
            selector=self.config.selectors.FIELD_ORDER_PLACED_DATE_SELECTOR,
            suffix_split="Order #",
            suffix_split_fuzzy=True,
            parse_date=True)
        #: The Order Recipients.
        # Like items and grand_total, re-parse the recipient from the details page when full_details
        # is set (its address is cleaner and complete), falling back to the history clone if the
        # details page omits it (e.g. some digital orders).
        if clone and not full_details:
            self.recipient = clone.recipient
        else:
            self.recipient = self.safe_parse(self._parse_recipient)
            if self.recipient is None and clone:
                self.recipient = clone.recipient

        # Fields below this point are only populated if `full_details` is True

        #: The Order payment method. Only populated when ``full_details`` is ``True``.
        self.payment_method: Optional[str] = self._if_full_details(
            self.safe_parse(self._parse_payment_method))
        #: The Order payment method's last 4 digits. Only populated when ``full_details`` is ``True``.
        self.payment_method_last_4: Optional[int] = self._if_full_details(
            self.safe_parse(self._parse_payment_method_last_4))
        #: The Order subtotal. Only populated when ``full_details`` is ``True``.
        self.subtotal: Optional[float] = self._if_full_details(self._parse_currency(["subtotal", "articles"]))
        #: The Order shipping total. Only populated when ``full_details`` is ``True``.
        self.shipping_total: Optional[float] = self._if_full_details(self._parse_currency(["shipping", "livraison"]))
        #: The Order free shipping. Only populated when ``full_details`` is ``True``.
        self.free_shipping: Optional[float] = self._if_full_details(
            self._parse_currency(["free shipping", "livraison gratuite"]))
        #: The Order promotion applied. Only populated when ``full_details`` is ``True``.
        self.promotion_applied: Optional[float] = self._if_full_details(
            self._parse_currency(["promotion", "réduction promotionnelle"], combine_multiple=True))
        #: The Order coupon savings. Only populated when ``full_details`` is ``True``.
        self.coupon_savings: Optional[float] = self._if_full_details(
            self._parse_currency(["coupon", "bon de réduction", "bon de reduction"], combine_multiple=True))
        #: The Order reward points. Only populated when ``full_details`` is ``True``.
        self.reward_points: Optional[float] = self._if_full_details(
            self._parse_currency(["reward", "récompense", "recompense"], combine_multiple=True))
        subscribe_discount = self._if_full_details(
            self._parse_currency(["subscribe", "abonnez", "prévoyez et économisez", "prevoyez et economisez"]))
        subscription_discount = self._if_full_details(
            self._parse_currency(["subscription", "abonnement"]))
        #: The Order Subscribe & Save discount. Only populated when ``full_details`` is ``True``.
        self.subscription_discount: Optional[float] = subscribe_discount if subscribe_discount is not None \
            else subscription_discount
        #: The Order total before tax. Only populated when ``full_details`` is ``True``.
        self.total_before_tax: Optional[float] = self._if_full_details(
            self._parse_currency(["before tax", "hors tva", "hors taxes", "montant ht"]))
        #: The Order estimated tax. Only populated when ``full_details`` is ``True``.
        # amazon.fr labels tax as "Estimation de la TVA" (main), "Impôt" (.com-localized layout) or
        # a bare "TVA" (digital). "TVA" must be matched exactly, since it is also a substring of
        # "Total hors TVA".
        estimated_tax = self._parse_currency(["estimated tax", "estimation de la tva", "impôt", "impot"])
        if estimated_tax is None:
            estimated_tax = self._parse_currency(["tva", "tax"], exact=True)
        self.estimated_tax: Optional[float] = self._if_full_details(estimated_tax)
        #: The Order refund total. Only populated when ``full_details`` is ``True``.
        self.refund_total: Optional[float] = self._if_full_details(
            self._parse_currency(["refund total", "remboursement"]))
        #: The Multibuy discount. Only populated when ``full_details`` is ``True``.
        self.multibuy_discount: Optional[float] = self._if_full_details(
            self._parse_currency(["multibuy discount", "remise multi-achat", "remise quantité", "remise quantite"]))
        #: The Amazon discount. Only populated when ``full_details`` is ``True``.
        self.amazon_discount: Optional[float] = self._if_full_details(
            self._parse_currency(["amazon discount", "remise amazon"]))
        #: The Gift Card total. Only populated when ``full_details`` is ``True``.
        self.gift_card: Optional[float] = self._if_full_details(
            self._parse_currency(["gift card amount", "chèque-cadeau", "cheque-cadeau"]))
        #: The Gift Wrap total. Only populated when ``full_details`` is ``True``.
        self.gift_wrap: Optional[float] = self._if_full_details(
            self._parse_currency(["gift wrap", "emballage cadeau"]))
        #: The import fees deposit charged on international orders (amazon.fr "Acompte Frais
        #: d'Import"). Included in ``grand_total_ttc`` but reported separately here. Only populated
        #: when ``full_details`` is ``True``.
        self.import_fees_deposit: Optional[float] = self._if_full_details(
            self._parse_currency(["import fees deposit", "frais d'import", "frais d’import"]))
        #: The amazon.fr "Montant total TTC" — the tax-included amount actually charged after any
        #: gift card or credit (i.e. ``grand_total`` net of ``gift_card``). ``None`` on sites that
        #: don't render a separate net total. Only populated when ``full_details`` is ``True``.
        self.grand_total_ttc: Optional[float] = self._if_full_details(
            self._parse_currency(["montant total ttc"], exact=True))

    def __repr__(self) -> str:
        return f"<Order #{self.order_number}: \"{self.items}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"Order #{self.order_number}: {self.items}"

    def _parse_shipments(self) -> List[Shipment]:
        if not self.parsed or len(util.select(self.parsed, self.config.selectors.ORDER_SKIP_ITEMS)) > 0:
            return []

        shipments: List[Shipment] = [self.config.shipment_cls(x, self.config)
                                     for x in util.select(self.parsed,
                                                          self.config.selectors.SHIPMENT_ENTITY_SELECTOR)]
        shipments.sort()
        return shipments

    def _parse_items(self) -> List[Item]:
        if not self.parsed or len(util.select(self.parsed, self.config.selectors.ORDER_SKIP_ITEMS)) > 0:
            return []

        items: List[Item] = [self.config.item_cls(x, self.config)
                             for x in util.select(self.parsed,
                                                  self.config.selectors.ITEM_ENTITY_SELECTOR)]
        items.sort()
        return items

    def _parse_order_details_link(self) -> Optional[str]:
        value = self.simple_parse(self.config.selectors.FIELD_ORDER_DETAILS_LINK_SELECTOR, attr_name="href")

        if not value and self.order_number:
            value = f"{self.config.constants.ORDER_DETAILS_URL}?orderID={self.order_number}"

        return value

    def _parse_grand_total(self) -> Optional[float]:
        # Skip totals parsing for cancelled orders. Use the already-resolved flag (which, for a
        # full-details Order, comes from the history clone) rather than re-detecting on the details
        # page, where Amazon renders the cancelled status differently.
        if self.cancelled:
            return None

        # Skip totals parsing for unsupported order types (Fresh, Whole Foods, physical stores)
        if len(util.select(self.parsed, self.config.selectors.ORDER_SKIP_ITEMS)) > 0:
            return None

        # On a details page, prefer the gross order-total row by exact label so amazon.fr's "Total"
        # is not confused with "Total hors TVA" or the net "Montant total TTC". "Total pour cette
        # commande" is the equivalent row in the .com-localized layout. Falls through to the
        # selector-based path below for the history listing columns and other layouts.
        total = self._parse_currency(["grand total", "order total", "total", "total pour cette commande"],
                                     exact=True)
        if total is not None:
            return total

        value = self.simple_parse(self.config.selectors.FIELD_ORDER_GRAND_TOTAL_SELECTOR)

        total_str = "total"

        located_label = bool(value)
        if not value:
            value = self._parse_currency(["grand total", "montant total ttc"])
            located_label = value is not None
        elif isinstance(value, str) and value.lower().startswith(total_str):
            value = value[len(total_str):].strip()

        parsed_value = self.to_currency(value)

        if parsed_value is None:
            # Some orders legitimately have no monetary grand total: digital orders paid entirely with
            # an Audible credit or bundled with a subscription render the total as non-numeric text
            # (e.g. "1 crédit Audible"). When a total label was located but isn't a parseable amount,
            # treat the total as absent rather than warning about an HTML change.
            if located_label and isinstance(value, str) and value.strip():
                logger.debug(
                    f"Order {getattr(self, 'order_number', 'UNKNOWN')} has a non-monetary grand total "
                    f"({value.strip()!r}); leaving grand_total unset.")
                return None

            err_msg = (f"Order {getattr(self, 'order_number', 'UNKNOWN')} grand_total could not be parsed, but it's "
                       f"required. Check if Amazon changed the HTML or set "
                       f"warn_on_missing_required_field=False in config.")
            if not self.config.warn_on_missing_required_field:
                raise AmazonOrdersError(err_msg)
            else:
                logger.warning(err_msg)

        return parsed_value

    def _parse_recipient(self) -> Optional[Recipient]:
        # At least for now, we don't populate Recipient data for digital orders
        if util.select_one(self.parsed, self.config.selectors.FIELD_ORDER_GIFT_CARD_INSTANCE_SELECTOR):
            return None

        value = util.select_one(self.parsed, self.config.selectors.FIELD_ORDER_ADDRESS_SELECTOR)

        if not value:
            value = util.select_one(self.parsed, self.config.selectors.FIELD_ORDER_ADDRESS_FALLBACK_1_SELECTOR)

            if value:
                data_popover = value.get("data-a-popover", {})  # type: ignore[var-annotated]
                inline_content = data_popover.get("inlineContent")  # type: ignore[union-attr]
                if inline_content:
                    value = BeautifulSoup(json.loads(inline_content), self.config.bs4_parser)

        if not value:
            # TODO: there are multiple shipToData tags, we should double check we're picking the right one
            #  associated with the order; should also be able to eliminate the use of find_parent() here with
            #  a better CSS selector, we just need to make sure we have good test coverage around this path first
            parsed_parent = self.parsed.find_parent()

            if parsed_parent is None:  # pragma: no cover
                err_msg = ("Recipient parent not found, but it's required. "
                           "Check if Amazon changed the HTML.")
                if not self.config.warn_on_missing_required_field:
                    raise AmazonOrdersError(err_msg)
                else:
                    logger.warning(err_msg)

                    return None

            parent_tag = util.select_one(
                parsed_parent,
                self.config.selectors.FIELD_ORDER_ADDRESS_FALLBACK_2_SELECTOR
            )

            if parent_tag:
                value = BeautifulSoup(str(parent_tag.contents[0]).strip(), self.config.bs4_parser)

        if not value:
            return None

        return Recipient(value, self.config)

    def _parse_payment_method(self) -> Optional[str]:
        # .com renders the card type as the alt text of an instrument logo image.
        value = self.simple_parse(self.config.selectors.FIELD_ORDER_PAYMENT_METHOD_SELECTOR,
                                  attr_name="alt")
        if value:
            return value
        # amazon.fr renders payment in a Next.js widget; prefer the card instrument over a gift card.
        return self.simple_parse(self.config.selectors.FIELD_ORDER_PAYMENT_METHOD_FR_SELECTOR) or None

    def _parse_payment_method_last_4(self) -> Optional[int]:
        value = self.simple_parse(self.config.selectors.FIELD_ORDER_PAYMENT_METHOD_LAST_4_SELECTOR,
                                  prefix_split="ending in")
        if value:
            return value
        return self.simple_parse(self.config.selectors.FIELD_ORDER_PAYMENT_METHOD_LAST_4_FR_SELECTOR) or None

    def _parse_currency(self,
                        contains: Union[str, List[str]],
                        combine_multiple: bool = False,
                        exact: bool = False) -> Optional[float]:
        # ``contains`` may be a single label fragment or a list of locale-specific alternatives
        # (e.g. the English label plus its amazon.fr equivalent). A row matches if it contains any
        # of them, mirroring how date parsing localizes month names. When ``exact`` is set, the
        # row's label (its text minus the value) must equal an alias rather than merely contain it
        # — needed to tell amazon.fr's "Total" apart from "Total hors TVA" and "Montant total TTC".
        aliases = [contains] if isinstance(contains, str) else contains
        aliases = [a.lower() for a in aliases]

        value = None

        for tag in util.select(self.parsed, self.config.selectors.FIELD_ORDER_SUBTOTALS_TAG_ITERATOR_SELECTOR):
            if util.select_one(tag, self.config.selectors.FIELD_ORDER_SUBTOTALS_TAG_POPOVER_PRELOAD_SELECTOR):
                continue

            inner_tag = util.select_one(tag, self.config.selectors.FIELD_ORDER_SUBTOTALS_INNER_TAG_SELECTOR)

            if exact:
                label = tag.text
                if inner_tag:
                    label = label.replace(inner_tag.text, "", 1)
                # ``str.split()`` collapses runs of whitespace, including the no-break and
                # narrow no-break spaces amazon.fr puts before the colon.
                label = " ".join(label.split()).rstrip(":").strip().lower()
                matched = label in aliases
            else:
                matched = any(alias in tag.text.lower() for alias in aliases)

            if matched and inner_tag:
                currency = self.to_currency(inner_tag.text)
                if currency is not None:
                    if value is None:
                        value = 0.0
                    value += currency

                if not combine_multiple:
                    break

        return value

    def _if_full_details(self,
                         value: Any) -> Union[Any, None]:
        return value if self.full_details else None

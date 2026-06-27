__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import datetime
import json
import logging
from typing import Dict, List, Optional, Tuple, Any

from bs4 import Tag
from dateutil import parser

from amazonorders import util
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.transaction import Transaction
from amazonorders.exception import AmazonOrdersError
from amazonorders.session import AmazonSession

logger = logging.getLogger(__name__)


def _parse_transaction_form_tag(form_tag: Tag,
                                config: AmazonOrdersConfig) \
        -> Tuple[List[Transaction], Optional[Dict[str, str]]]:
    transactions = []
    date_container_tags = util.select(form_tag, config.selectors.TRANSACTION_DATE_CONTAINERS_SELECTOR)
    for date_container_tag in date_container_tags:
        date_tag = util.select_one(date_container_tag, config.selectors.FIELD_TRANSACTION_COMPLETED_DATE_SELECTOR)
        if not date_tag:
            logger.warning("Could not find date tag in Transaction form.")
            continue

        date_str = date_tag.text
        date = parser.parse(date_str).date()

        transactions_container_tag = date_container_tag.find_next_sibling(
            config.selectors.TRANSACTIONS_CONTAINER_SELECTOR)
        if not isinstance(transactions_container_tag, Tag):
            logger.warning("Could not find Transactions container tag in Transaction form.")
            continue

        transaction_tags = util.select(transactions_container_tag, config.selectors.TRANSACTIONS_SELECTOR)
        for transaction_tag in transaction_tags:
            transaction = Transaction(transaction_tag, config, date)
            transactions.append(transaction)

    form_state_input = util.select_one(form_tag, config.selectors.TRANSACTIONS_NEXT_PAGE_INPUT_STATE_SELECTOR)
    form_ie_input = util.select_one(form_tag, config.selectors.TRANSACTIONS_NEXT_PAGE_INPUT_IE_SELECTOR)
    next_page_input = util.select_one(form_tag, config.selectors.TRANSACTIONS_NEXT_PAGE_INPUT_SELECTOR)
    if not next_page_input or not form_state_input or not form_ie_input:
        return transactions, None

    next_page_data = {
        "ppw-widgetState": str(form_state_input["value"]),
        "ie": str(form_ie_input["value"]),
        str(next_page_input["name"]): "",
    }

    return transactions, next_page_data


def _select_next_data(parsed: Tag,
                      config: AmazonOrdersConfig) -> Optional[Dict[str, Any]]:
    """
    Return the parsed ``__NEXT_DATA__`` JSON for storefronts (e.g. amazon.fr) that render the
    Transaction history as a Next.js page, or ``None`` if the page has no such blob.
    """
    next_data_tag = util.select_one(parsed, config.selectors.TRANSACTION_HISTORY_NEXT_DATA_SELECTOR)
    if not next_data_tag:
        return None
    try:
        return json.loads(next_data_tag.string or next_data_tag.text)  # type: ignore[no-any-return]
    except (ValueError, TypeError):
        return None


def _parse_transaction_next_data(next_data: Dict[str, Any],
                                 config: AmazonOrdersConfig) \
        -> Tuple[List[Transaction], Optional[Dict[str, Any]]]:
    """
    Parse the first page of Transactions from a Next.js page's ``__NEXT_DATA__`` blob.

    Returns the page's Transactions and, when more pages exist, an ``iris_context`` dict carrying
    everything needed to fetch the next page from the JSON pagination API (see
    :meth:`AmazonTransactions._fetch_iris_transactions_page`), or ``None`` when this is the last page.
    """
    page_props = (next_data.get("props") or {}).get("pageProps") or {}
    state = (page_props.get("state") or {}).get("transactionResponseState") or {}
    transaction_list = (state.get("visibleTransactionResponse") or {}).get("transactionList") or []

    transactions = [Transaction(None, config, data=t) for t in transaction_list]

    iris_context: Optional[Dict[str, Any]] = None
    if state.get("hasMore") and state.get("lastEvaluatedPageKey"):
        # The page embeds a short-lived JWT (audience "iris") used to authorize the pagination API.
        token = page_props.get("token")
        if token:
            iris_context = {
                "token": token,
                "exclusive_start_key": state["lastEvaluatedPageKey"],
                "locale": (page_props.get("request") or {}).get("locale"),
            }
        else:
            logger.warning("More Transactions are available, but the pagination token could not be "
                           "found on the page; only the first page was returned.")

    return transactions, iris_context


class AmazonTransactions:
    """
    Using an authenticated :class:`~amazonorders.session.AmazonSession`, can be used to query Amazon
    for Transaction details and history.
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

    def get_transactions(self,
                         days: int = 365,
                         next_page_data: Optional[Dict[str, Any]] = None,
                         keep_paging: bool = True,
                         order_id: Optional[str] = None) -> List[Transaction]:
        """
        Get Amazon Transaction history for a given number of days, or for a single Order.

        :param days: The number of days worth of Transactions to get. Ignored when ``order_id`` is given.
        :param next_page_data: If a call to this method previously errored out, passing the exception's
            :attr:`~amazonorders.exception.AmazonOrdersError.meta` will continue paging where it left off.
        :param keep_paging: ``False`` if only one page should be fetched.
        :param order_id: If given, only Transactions for this Amazon Order ID are returned, scoped
            server-side via Amazon's ``transactionTag`` filter (the ``days`` window does not apply).
        :return: A list of the requested Transactions.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        url = self.config.constants.TRANSACTION_HISTORY_URL
        min_date: Optional[datetime.date] = None
        if order_id:
            url = f"{url}?transactionTag={order_id}"
        else:
            min_date = datetime.date.today() - datetime.timedelta(days=days)

        transactions: List[Transaction] = []
        first_page = True
        while first_page or keep_paging:
            first_page = False

            page_response = self.amazon_session.post(url, data=next_page_data)
            self.amazon_session.check_response(page_response, meta=next_page_data)

            form_tag = util.select_one(page_response.parsed,
                                       self.config.selectors.TRANSACTION_HISTORY_FORM_SELECTOR)

            if form_tag:
                loaded_transactions, next_page_data = (
                    _parse_transaction_form_tag(form_tag, self.config)
                )
            else:
                next_data = _select_next_data(page_response.parsed, self.config)
                if next_data is not None:
                    # Next.js storefront (e.g. amazon.fr): the rendered page is only the first
                    # page; older pages come from the JSON pagination API.
                    loaded_transactions, iris_context = (
                        _parse_transaction_next_data(next_data, self.config)
                    )
                    reached_cutoff = self._append_within_window(
                        loaded_transactions, transactions, min_date, order_id)
                    while keep_paging and not reached_cutoff and iris_context and not order_id:
                        page_transactions, iris_context = (
                            self._fetch_iris_transactions_page(iris_context)
                        )
                        reached_cutoff = self._append_within_window(
                            page_transactions, transactions, min_date, order_id)
                    break
                else:
                    transaction_container = util.select_one(
                        page_response.parsed,
                        self.config.selectors.TRANSACTION_HISTORY_CONTAINER_SELECTOR)
                    empty_markers = ("don't have any transactions", "aucune transaction")
                    if (transaction_container
                            and any(m in transaction_container.text.lower() for m in empty_markers)):
                        break
                    else:
                        raise AmazonOrdersError(
                            "Could not parse Transaction history. Check if Amazon changed the HTML.")

            if self._append_within_window(loaded_transactions, transactions, min_date, order_id):
                next_page_data = None

            if not next_page_data:
                keep_paging = False

        return transactions

    @staticmethod
    def _append_within_window(loaded_transactions: List[Transaction],
                              transactions: List[Transaction],
                              min_date: Optional[datetime.date],
                              order_id: Optional[str]) -> bool:
        """
        Append each Transaction that falls within the requested date window to ``transactions``.

        :return: ``True`` once a Transaction older than ``min_date`` is reached (the cutoff), since
            Transactions are returned newest-first and no further paging is needed.
        """
        for transaction in loaded_transactions:
            if (order_id
                    or min_date is None
                    or transaction.completed_date is None
                    or transaction.completed_date >= min_date):
                transactions.append(transaction)
            else:
                return True
        return False

    def _fetch_iris_transactions_page(self,
                                      iris_context: Dict[str, Any]) \
            -> Tuple[List[Transaction], Optional[Dict[str, Any]]]:
        """
        Fetch one page of Transactions from the JSON pagination API used by Next.js storefronts.

        :param iris_context: The pagination context from a previous page (token, cursor, locale).
        :return: The page's Transactions and the ``iris_context`` for the next page, or ``None``
            when the last page has been reached.
        """
        body = {
            "type": "GetTransactions",
            "locale": iris_context.get("locale") or "en_US",
            "surfaceInfo": {
                "surfaceType": "desktop",
                "clientApplicationType": "browser",
                "surfaceFeatures": [],
                "userAgent": self.config.constants.BASE_HEADERS.get("User-Agent", ""),
            },
            "transactionsViewRequest": {"filtersControls": {"includeFilters": True}},
            "exclusiveStartKey": iris_context["exclusive_start_key"],
            "widgetName": "ViewTransactions",
        }
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "x-amzn-upx-token": iris_context["token"],
            "Referer": self.config.constants.TRANSACTION_HISTORY_URL,
            # This is a same-origin fetch(), not a navigation, so override the BASE_HEADERS defaults.
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
        }

        page_response = self.amazon_session.post(
            self.config.constants.TRANSACTION_HISTORY_IRIS_URL, json=body, headers=headers)
        self.amazon_session.check_response(page_response)

        try:
            payload = page_response.response.json()
        except ValueError as e:
            raise AmazonOrdersError("Could not parse the paged Transaction history (expected JSON). "
                                    "Check if Amazon changed the API.") from e

        display_response = payload.get("displayResponse") or {}
        transactions = [Transaction(None, self.config, data=t)
                        for t in (display_response.get("transactionsList") or [])]

        next_context: Optional[Dict[str, Any]] = None
        next_key = display_response.get("lastEvaluatedKey")
        if next_key:
            next_context = {**iris_context, "exclusive_start_key": next_key}

        return transactions, next_context

__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import html
import json
import logging
import re
from datetime import date
from typing import Any, Dict, List, Optional

from bs4 import Tag
from dateutil import parser as date_parser

from amazonorders import util
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable, _localize_month_names

logger = logging.getLogger(__name__)

#: Matches ``window.csrfToken = '...';`` in an inline script on the tracking page. The token is
#: needed to call the live map-tracking endpoint (see
#: :func:`~amazonorders.orders.AmazonOrders.get_tracking_location`).
_CSRF_TOKEN_RE = re.compile(r"window\.csrfToken\s*=\s*['\"]([^'\"]+)['\"]")


def _clean_text(value: Optional[str]) -> Optional[str]:
    """
    Unescape any HTML entities (the ``page-state`` JSON embeds e.g. ``&nbsp;``) and normalize
    non-breaking and duplicate whitespace into single spaces.
    """
    if not value:
        return None
    value = html.unescape(value).replace("\xa0", " ").replace(" ", " ")
    return re.sub(r"\s\s+", " ", value).strip()


def _to_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def _to_date(value: str) -> Optional[date]:
    try:
        return date_parser.parse(_localize_month_names(value), fuzzy=True).date()
    except (ValueError, OverflowError):
        return None


class TrackingEvent(Parsable):
    """
    A single event in the history of a :class:`ShipmentTracking`'s journey (for instance, "Out for
    delivery" at a given location and time), parsed from the tracking page's event log.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        super().__init__(parsed, config)

        #: The date of the event (parsed from the date header for its group).
        self.event_date: Optional[date] = self.safe_parse(self._parse_event_date)
        #: The time of the event, as displayed (local to the destination, not parsed to a time object).
        self.time: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRACKING_EVENT_TIME_SELECTOR)
        #: The event status message (e.g. "Out for delivery").
        self.status: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRACKING_EVENT_MESSAGE_SELECTOR)
        #: The event location, if given.
        self.location: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRACKING_EVENT_LOCATION_SELECTOR)

    def __repr__(self) -> str:
        return f"<TrackingEvent: \"{self.status}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"TrackingEvent: {self.status} ({self.event_date} {self.time})"

    def _parse_event_date(self) -> Optional[date]:
        group = self.parsed.find_parent("div", class_="a-row")
        if group is None:
            return None
        date_tag = util.select_one(group, self.config.selectors.FIELD_TRACKING_EVENT_DATE_SELECTOR)
        if not date_tag or not date_tag.text.strip():
            return None
        return _to_date(date_tag.text)


class TrackingMilestone(Parsable):
    """
    A milestone in a :class:`ShipmentTracking`'s progress bar (for instance, "Ordered", "Shipped",
    "Out for delivery", "Delivered").
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        super().__init__(parsed, config)

        #: The milestone label (e.g. "Shipped").
        self.label: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRACKING_MILESTONE_LABEL_SELECTOR)
        #: ``True`` if this milestone has been reached.
        self.reached: bool = self.parsed.attrs.get("data-reached") == "true"
        #: The percent complete toward this milestone (0-100), if given.
        self.percent_complete: Optional[int] = _to_int(self.parsed.attrs.get("data-percent-complete"))

    def __repr__(self) -> str:
        return f"<TrackingMilestone: \"{self.label}\" reached={self.reached}>"

    def __str__(self) -> str:  # pragma: no cover
        return f"TrackingMilestone: {self.label} (reached={self.reached})"


class ShipmentTracking(Parsable):
    """
    The live tracking details for an Amazon Shipment, parsed from its parcel-tracking page (the
    ``ship-track`` page linked from :attr:`~amazonorders.entity.shipment.Shipment.tracking_link`).

    Most headline fields are read from the page's embedded ``page-state`` JSON (which is
    locale-independent), falling back to the rendered DOM for the human-readable status, the milestone
    progress bar, and the detailed event log.

    Retrieve with :func:`~amazonorders.orders.AmazonOrders.get_tracking`. The
    :attr:`tracking_id` and :attr:`csrf_token` captured here can be passed to
    :func:`~amazonorders.orders.AmazonOrders.get_tracking_location` for a live courier-location lookup.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        super().__init__(parsed, config)

        page_state: Dict[str, Any] = self._parse_page_state() or {}

        #: The Order ID this Shipment belongs to.
        self.order_id: Optional[str] = page_state.get("orderId")
        #: The Shipment ID.
        self.shipment_id: Optional[str] = page_state.get("shipmentId")
        #: The Item ID associated with the tracking page.
        self.item_id: Optional[str] = page_state.get("itemId")
        #: The carrier tracking number (e.g. "FR1234567890").
        self.tracking_id: Optional[str] = page_state.get("trackingId") or self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRACKING_NUMBER_SELECTOR,
            prefix_split=":", prefix_split_fuzzy=True)
        #: The machine-readable status (e.g. "OUT_FOR_DELIVERY").
        self.status: Optional[str] = page_state.get("shortStatus")
        #: The human-readable status (e.g. "Out for delivery"), localized to the storefront.
        self.status_text: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRACKING_STATUS_TEXT_SELECTOR)
        #: The delivery promise/window message (e.g. "Arriving today between 12:45 - 14:45").
        self.delivery_promise: Optional[str] = self._promise_message(page_state) or _clean_text(
            self.safe_simple_parse(selector=self.config.selectors.FIELD_TRACKING_PROMISE_SELECTOR))
        #: The "X deliveries before yours" callout message, if the package is out for delivery.
        self.stops_remaining_message: Optional[str] = self._callout_message(page_state)
        #: The percent complete (0-100) of the most recent progress transition.
        self.percent_complete: Optional[int] = self._progress_value(page_state, "lastTransitionPercentComplete")
        #: The last milestone reached (e.g. "OUT_FOR_DELIVERY").
        self.last_reached_milestone: Optional[str] = self._progress_value(page_state, "lastReachedMilestone")
        #: The destination latitude.
        self.destination_latitude: Optional[float] = self._map_value(page_state, "destinationLatitude")
        #: The destination longitude.
        self.destination_longitude: Optional[float] = self._map_value(page_state, "destinationLongitude")
        #: The carrier rendering the Shipment (e.g. "Amazon").
        self.carrier: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRACKING_CARRIER_SELECTOR)
        #: The milestones in the progress bar.
        self.milestones: List[TrackingMilestone] = self._parse_milestones()
        #: The detailed event history.
        self.events: List[TrackingEvent] = self._parse_events()
        #: The CSRF token for the live map-tracking endpoint, if present on the page.
        self.csrf_token: Optional[str] = self._parse_csrf_token()

    def __repr__(self) -> str:
        return f"<ShipmentTracking: \"{self.tracking_id}\" ({self.status})>"

    def __str__(self) -> str:  # pragma: no cover
        return f"ShipmentTracking: {self.tracking_id} ({self.status})"

    def _parse_page_state(self) -> Optional[Dict[str, Any]]:
        for tag in self.parsed.select(self.config.selectors.PAGE_STATE_SELECTOR):
            data_state = tag.attrs.get("data-a-state")
            if not data_state:
                continue
            try:
                meta = json.loads(str(data_state))
            except (ValueError, TypeError):
                continue
            if meta.get("key") == "page-state":
                try:
                    return json.loads(tag.text)  # type: ignore[no-any-return]
                except (ValueError, TypeError):
                    return None
        return None

    @staticmethod
    def _promise_message(page_state: Dict[str, Any]) -> Optional[str]:
        promise = page_state.get("promise") or {}
        return _clean_text(promise.get("promiseMessage"))

    @staticmethod
    def _callout_message(page_state: Dict[str, Any]) -> Optional[str]:
        map_tracking = page_state.get("mapTracking") or {}
        return _clean_text(map_tracking.get("calloutMessage"))

    @staticmethod
    def _progress_value(page_state: Dict[str, Any], key: str) -> Any:
        return (page_state.get("progressTracker") or {}).get(key)

    @staticmethod
    def _map_value(page_state: Dict[str, Any], key: str) -> Optional[float]:
        value = (page_state.get("mapTracking") or {}).get(key)
        return float(value) if value is not None else None

    def _parse_milestones(self) -> List[TrackingMilestone]:
        return [self.config.tracking_milestone_cls(x, self.config)
                for x in util.select(self.parsed, self.config.selectors.TRACKING_MILESTONE_ENTITY_SELECTOR)]

    def _parse_events(self) -> List[TrackingEvent]:
        return [self.config.tracking_event_cls(x, self.config)
                for x in util.select(self.parsed, self.config.selectors.TRACKING_EVENT_ENTITY_SELECTOR)]

    def _parse_csrf_token(self) -> Optional[str]:
        for tag in self.parsed.select("script"):
            match = _CSRF_TOKEN_RE.search(tag.text or "")
            if match:
                return match.group(1)
        return None

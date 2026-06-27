__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import logging
from typing import Optional

from bs4 import Tag

from amazonorders import util
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable

logger = logging.getLogger(__name__)


class Recipient(Parsable):
    """
    The person receiving an Amazon :class:`~amazonorders.entity.order.Order`.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        super().__init__(parsed, config)

        #: The Recipient name.
        self.name: str = self.safe_simple_parse(selector=self.config.selectors.FIELD_RECIPIENT_NAME_SELECTOR,
                                                required=True)
        #: The Recipient address.
        self.address: Optional[str] = self.safe_parse(self._parse_address)

    def __repr__(self) -> str:
        return f"<Recipient: \"{self.name}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"Recipient: {self.name}"

    def _parse_address(self) -> Optional[str]:
        value = self.simple_parse(self.config.selectors.FIELD_RECIPIENT_ADDRESS1_SELECTOR)

        if value:
            values = [
                value,
                self.simple_parse(self.config.selectors.FIELD_RECIPIENT_ADDRESS2_SELECTOR),
                self.simple_parse(self.config.selectors.FIELD_RECIPIENT_ADDRESS_CITY_STATE_POSTAL_SELECTOR),
                self.simple_parse(self.config.selectors.FIELD_RECIPIENT_ADDRESS_COUNTRY_SELECTOR),
            ]
            return "\n".join(filter(None, values))

        # Storefronts like amazon.fr list the address as <li> items after the name, where a line's
        # sub-parts (e.g. street / city) are separated by <br> rather than being separate elements.
        address = self._parse_address_list_items()
        if address:
            return address

        return self.simple_parse(self.config.selectors.FIELD_RECIPIENT_ADDRESS_FALLBACK_SELECTOR)

    def _parse_address_list_items(self) -> Optional[str]:
        items = util.select(self.parsed, self.config.selectors.FIELD_RECIPIENT_ADDRESS_LINE_ITEMS_SELECTOR)
        if len(items) < 2:
            return None

        lines = []
        # The first item is the recipient name; the rest are address lines. Using a "\n" separator
        # turns <br> boundaries into separate lines.
        for item in items[1:]:
            for line in item.get_text("\n").splitlines():
                line = " ".join(line.split())
                if line:
                    lines.append(line)

        return "\n".join(lines) if lines else None

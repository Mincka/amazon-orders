__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import logging
from typing import Optional

from bs4 import Tag

from amazonorders import util
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable

logger = logging.getLogger(__name__)

#: Locale labels that prefix a Seller name (e.g. "Sold by: X", "Vendu par : X").
SELLER_NAME_LABELS = ("Sold by", "Vendu par")


class Seller(Parsable):
    """
    An Amazon Seller of an Amazon :class:`~amazonorders.entity.item.Item`.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        super().__init__(parsed, config)

        #: The Seller name.
        self.name: Optional[str] = self.safe_parse(self._parse_name)
        #: The Seller link.
        self.link: Optional[str] = self.safe_simple_parse(selector=self.config.selectors.FIELD_SELLER_LINK_SELECTOR,
                                                          attr_name="href")

    def _parse_name(self) -> Optional[str]:
        # A linked seller name (e.g. "Sold by: <a>Naisuu</a>" or "Vendu par : <a>AVAENZO</a>") is
        # the bare name, locale-independent.
        link = util.select_one(self.parsed, self.config.selectors.FIELD_SELLER_LINK_SELECTOR)
        if link and link.get_text(strip=True):
            return link.get_text(strip=True)

        # Otherwise strip the locale label off the wrapper's own text. Use a tolerant separator
        # strip because French inserts a (narrow) no-break space before the colon ("Vendu par : X").
        text = self.parsed.get_text(" ", strip=True)
        lowered = text.lower()
        for label in SELLER_NAME_LABELS:
            index = lowered.find(label.lower())
            if index != -1:
                return text[index + len(label):].lstrip(" 	   :-").strip() or None
        return text or None

    def __repr__(self) -> str:
        return f"<Seller: \"{self.name}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"Seller: {self.name}"

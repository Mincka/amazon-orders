__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import os

from bs4 import BeautifulSoup

from amazonorders.entity.recipient import Recipient
from tests.unittestcase import UnitTestCase


class TestRecipient(UnitTestCase):
    def test_recipient_fr_history_popover(self):
        # GIVEN the amazon.fr history listing renders the recipient as a popover whose rows
        # (name, then address lines with <br> between street/city) sit under span.a-color-base
        with open(os.path.join(self.RESOURCES_DIR, "orders", "recipient-fr-popover-snippet.html"),
                  "r", encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        recipient = Recipient(parsed, self.test_config)

        # THEN the name is excluded from the address and the <br> becomes a line break
        self.assertEqual("Alex Laird", recipient.name)
        self.assertEqual("1 rue de la Paix\n75000 Paris\nFrance", recipient.address)

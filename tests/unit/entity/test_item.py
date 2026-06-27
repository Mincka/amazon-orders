__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

from datetime import date

from amazonorders.conf import AmazonOrdersConfig
from bs4 import BeautifulSoup

from amazonorders.entity.item import Item
from tests.unittestcase import UnitTestCase


class TestItem(UnitTestCase):
    def test_return_status_fr_eligible(self):
        # GIVEN an amazon.fr item whose return window is still open
        html = """
<div class="a-fixed-left-grid-col yohtmlc-item">
<div class="a-row"><a class="a-link-normal" href="/dp/B0CW5Y6PKG">Item Title</a></div>
<div data-component="itemReturnEligibility">
<div class="a-row"><span class="a-size-small">Retour, remplacement ou rétractation: éligible jusqu'au 24 juillet 2026</span></div>
</div>
</div>
"""
        parsed = BeautifulSoup(html, self.test_config.bs4_parser)

        # WHEN
        item = Item(parsed, self.test_config)

        # THEN both the date (window open) and the full status text are captured
        self.assertEqual(item.return_eligible_date, date(2026, 7, 24))
        self.assertEqual(item.return_status,
                         "Retour, remplacement ou rétractation: éligible jusqu'au 24 juillet 2026")

    def test_return_status_from_listing_column(self):
        # GIVEN the order history listing renders return eligibility as a small span in the item's
        # right-hand column (no itemReturnEligibility component, unlike the details page)
        html = """
<div class="a-fixed-left-grid item-box">
<div class="a-fixed-left-grid-col a-col-left yohtmlc-item">
<div class="a-row"><a class="a-link-normal" href="/dp/B0BNLMMLLL">Item Title</a></div>
</div>
<div class="a-fixed-left-grid-col a-col-right">
<div class="a-row"><span class="a-size-small">Fenêtre de retour fermée le 21 juin 2026</span></div>
</div>
</div>
"""
        parsed = BeautifulSoup(html, self.test_config.bs4_parser)

        # WHEN
        item = Item(parsed, self.test_config)

        # THEN the listing return line is captured even without the details-page component
        self.assertEqual(item.return_status, "Fenêtre de retour fermée le 21 juin 2026")
        self.assertIsNone(item.return_eligible_date)

    def test_return_status_fr_window_closed(self):
        # GIVEN an amazon.fr item whose return window has closed
        html = """
<div class="a-fixed-left-grid-col yohtmlc-item">
<div class="a-row"><a class="a-link-normal" href="/dp/B0CW5Y6PKG">Item Title</a></div>
<div data-component="itemReturnEligibility">
<div class="a-row"><span class="a-size-small">Fenêtre de retour fermée le 21 juin 2026</span></div>
</div>
</div>
"""
        parsed = BeautifulSoup(html, self.test_config.bs4_parser)

        # WHEN
        item = Item(parsed, self.test_config)

        # THEN no eligible date (window closed), but the status text is still captured
        self.assertIsNone(item.return_eligible_date)
        self.assertEqual(item.return_status, "Fenêtre de retour fermée le 21 juin 2026")

    def test_price_stripped(self):
        # GIVEN
        html = """
<div class="a-fixed-left-grid-col yohtmlc-item a-col-right" style="padding-left:1.5%;float:left;">
<div class="a-row">
<a class="a-link-normal" href="/gp/product/B0018CJYCO/ref=ppx_od_dt_b_asin_title_s00?ie=UTF8&amp;psc=1">
        Item Title
    </a>
</div>
<div class="a-row">
<span class="a-size-small">
<div class="a-row a-size-small">Return window closed on Feb 2, 2019</div>
</span>
</div>
<div class="a-row">
<span class="a-size-small a-color-price">
    $1,234.99
</span>
</div>
</div>
</div>
"""
        parsed = BeautifulSoup(html, self.test_config.bs4_parser)

        # WHEN
        item = Item(parsed, self.test_config)

        # THEN
        self.assertEqual(item.title, "Item Title")
        self.assertEqual(item.price, 1234.99)

    def test_title_starts_with_ampersand_use_lxml(self):
        # GIVEN
        lxml_config = AmazonOrdersConfig(data={
            "output_dir": self.test_output_dir,
            "cookie_jar_path": self.test_cookie_jar_path,
            "bs4_parser": "lxml"
        })
        html = """
<div class="a-fixed-left-grid-col yohtmlc-item a-col-right" style="padding-left:1.5%;float:left;">
<div class="a-row">
    <a class="a-link-normal" href="/dp/B0CW5Y6PKG?ref_=ppx_hzod_title_dt_b_fed_asin_title_0_0">&And Per Se Lined</a>
</div>
</div>
"""
        parsed = BeautifulSoup(html, lxml_config.bs4_parser)

        # WHEN
        item = Item(parsed, lxml_config)

        # THEN
        self.assertEqual(item.title, "&And Per Se Lined")

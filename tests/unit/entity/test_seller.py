__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

from bs4 import BeautifulSoup

from amazonorders.entity.seller import Seller
from tests.unittestcase import UnitTestCase


class TestSeller(UnitTestCase):
    def _seller(self, html: str) -> Seller:
        tag = BeautifulSoup(html, self.test_config.bs4_parser).select_one("[data-component='orderedMerchant']")
        return Seller(tag, self.test_config)

    def test_seller_name_com_linked(self):
        # GIVEN a .com "Sold by: <a>X</a>" merchant block
        seller = self._seller(
            '<div data-component="orderedMerchant"><span class="a-size-small a-color-secondary">'
            'Sold by: <a class="a-link-normal" href="/gp/aag/main?seller=A14SX231AJUHLI">Naisuu</a>'
            '</span></div>')

        # THEN the bare linked name and its link are parsed
        self.assertEqual("Naisuu", seller.name)
        self.assertEqual("https://www.amazon.com/gp/aag/main?seller=A14SX231AJUHLI", seller.link)

    def test_seller_name_com_unlinked(self):
        # GIVEN a .com merchant with no link
        seller = self._seller(
            '<div data-component="orderedMerchant"><span class="a-size-small a-color-secondary">'
            ' Sold by: Amazon.com Services, Inc </span></div>')

        # THEN the label is stripped off the text
        self.assertEqual("Amazon.com Services, Inc", seller.name)
        self.assertIsNone(seller.link)

    def test_seller_name_fr_linked_with_nbsp(self):
        # GIVEN an amazon.fr "Vendu par : <a>X</a>" block, with a no-break space before the colon
        seller = self._seller(
            '<div data-component="orderedMerchant"><span class="a-size-small a-color-secondary">'
            'Vendu par : <a class="a-link-normal" href="/gp/aag/main?seller=A2HI77ZYQGGRR3">'
            'Cable Matters</a></span></div>')

        # THEN the bare linked name is parsed (locale- and whitespace-independent)
        self.assertEqual("Cable Matters", seller.name)

    def test_seller_name_fr_unlinked_with_nbsp(self):
        # GIVEN an amazon.fr merchant sold directly by Amazon (no link), narrow no-break space
        seller = self._seller(
            '<div data-component="orderedMerchant"><span class="a-size-small a-color-secondary">'
            'Vendu par : Amazon.fr</span></div>')

        # THEN the French label and separator are stripped
        self.assertEqual("Amazon.fr", seller.name)
        self.assertIsNone(seller.link)

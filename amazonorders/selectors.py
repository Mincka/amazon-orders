__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

from typing import Optional


class Selector:
    """
    Can be used to extend the definition of a CSS selector, allowing for programmatic inspection
    of the selections results before determining if selector matches.
    """

    def __init__(self,
                 css_selector: str,
                 text: Optional[str] = None,
                 text_contains: Optional[str] = None) -> None:
        #: The CSS selector.
        self.css_selector: str = css_selector
        #: The text within the tag that must match exactly (after stripping).
        self.text: Optional[str] = text
        #: A substring within the tag's text that must be present (case-insensitive). Evaluated only when
        #: :attr:`text` is not set.
        self.text_contains: Optional[str] = text_contains


class Selectors:
    """
    A class containing CSS selectors. Extend and override with ``selectors_class`` in the config:

    .. code-block:: python

        from amazonorders.conf import AmazonOrdersConfig

        config = AmazonOrdersConfig(data={"selectors_class": "my_module.MySelectors"})
    """

    ##########################################################################
    # CSS selectors for Pages
    ##########################################################################

    BAD_INDEX_SELECTOR = "html.a-tablet"

    ##########################################################################
    # CSS selectors for AuthForms
    ##########################################################################

    ACIC_CHALLENGE_SELECTOR = "#aa-challenge-page-captcha-container"
    ACIC_VISUAL_CAPTCHA_MODAL_SELECTOR = ".amzn-captcha-modal"
    ACIC_VISUAL_CAPTCHA_CANVAS_SELECTOR = ".amzn-captcha-modal canvas"
    ACIC_VISUAL_CAPTCHA_QUESTION_SELECTOR = ".amzn-captcha-modal em"
    ACIC_VISUAL_CAPTCHA_VERIFY_SELECTOR = "#amzn-btn-verify-internal"
    AWS_WAF_CHALLENGE_SCRIPT_SELECTOR = 'script[src*="awswaf.com"]'

    SIGN_IN_FORM_SELECTOR = "form[name='signIn']"
    CLAIM_FORM_SELECTOR = "form[name='signIn'].auth-validate-form"
    INTENT_FORM_SELECTOR = "form#intent-confirmation-form"
    INTENT_MESSAGE_SELECTOR = "div#intent-confirmation-container"
    MFA_DEVICE_SELECT_FORM_SELECTOR = "form#auth-select-device-form"
    MFA_DEVICE_SELECT_INPUT_SELECTOR = "input[name='otpDeviceContext']"
    MFA_DEVICE_SELECT_INPUT_SELECTOR_VALUE = "value"
    MFA_FORM_SELECTOR = "form#auth-mfa-form"
    CAPTCHA_1_FORM_SELECTOR = "form.cvf-widget-form-captcha"
    CAPTCHA_2_FORM_SELECTOR = ["form:has(input[id^='captchacharacters'])", "form[action$='validateCaptcha']"]
    CAPTCHA_OTP_FORM_SELECTOR = "form#verification-code-form"
    DEFAULT_ERROR_TAG_SELECTOR = "div#auth-error-message-box"
    CAPTCHA_1_ERROR_SELECTOR = "div.cvf-widget-alert"
    CAPTCHA_2_ERROR_SELECTOR = "div.a-alert-info"

    ##########################################################################
    # CSS selectors for pagination
    ##########################################################################

    NEXT_PAGE_LINK_SELECTOR = "ul.a-pagination li.a-last a"

    ##########################################################################
    # CSS selectors for Entities and Fields
    #
    # A ``FIELD_`` selector can be either a ``str`` or a ``list``. If a
    # ``list`` is given, each selector in the list will be tried. The
    # ``Parsable`` contains helper functions for parsing fields, including
    # ``simple_parse()``, which is suitable for most fields when a ``FIELD_``
    # is passed.
    ##########################################################################

    ORDER_HISTORY_ENTITY_SELECTOR = ["div.order-card",
                                     "div.order"]
    ORDER_HISTORY_COUNT_SELECTOR = ".js-yo-container span.num-orders"
    # The time-period filter dropdown on the Order history page; its "year-YYYY" options enumerate
    # every year for which the account has Order history.
    ORDER_HISTORY_TIME_FILTER_SELECTOR = "option[value^='year-']"
    ORDER_DETAILS_ENTITY_SELECTOR = ["div#orderDetails",
                                     "div#ordersContainer"]
    ITEM_ENTITY_SELECTOR = ["[data-component='purchasedItems'] .a-fixed-left-grid",
                            "div:has(> div.yohtmlc-item)",
                            ".item-box"]
    SHIPMENT_ENTITY_SELECTOR = ["[data-component='orderCard'] [data-component='shipments'] .a-box",
                                "div.shipment",
                                "div.delivery-box"]
    # Selectors defined here mean we don't have a reliable way to parse all details in an Order, so Items and
    # Shipments will be skipped
    ORDER_SKIP_ITEMS = [
        # Identifies an Amazon Fresh order
        ".brand-info-box .brand-logo img",
        # Identifies a Whole Foods Market order
        "a.yohtmlc-order-details-link[href^='/wholefoodsmarket']",
        # Identifies an order from a physical Amazon store
        Selector("div.yohtmlc-shipment-status-primaryText", "Purchased at Amazon")
    ]
    # Selectors defined here mean the Order will not have parsable totals
    ORDER_SKIP_TOTALS = [
        # Identifies a cancelled order on the history page
        Selector("div.yohtmlc-shipment-status-primaryText", "Cancelled"),
        # Identifies a cancelled order on the history page on amazon.fr ("Annulé"/"Annulé(s)"/"Annulée")
        Selector("div.yohtmlc-shipment-status-primaryText", text_contains="annul"),
        # Identifies a cancelled order on the details page (amazon.com "cancelled", amazon.fr
        # "Cette commande a été annulée")
        Selector("h4.a-alert-heading", text_contains="cancelled"),
        Selector("h4.a-alert-heading", text_contains="annul")
    ]

    #####################################
    # CSS selectors for Item fields
    #####################################

    FIELD_ITEM_IMG_LINK_SELECTOR = "a img"
    FIELD_ITEM_QUANTITY_SELECTOR = [".od-item-view-qty",
                                    "span.item-view-qty",
                                    "span.product-image__qty"]
    FIELD_ITEM_TITLE_SELECTOR = ["[data-component='itemTitle']",
                                 ".yohtmlc-item a", ".yohtmlc-product-title"]
    FIELD_ITEM_LINK_SELECTOR = ["[data-component='itemTitle'] a",
                                ".yohtmlc-item a",
                                "a:has(> .yohtmlc-product-title)",
                                ".yohtmlc-product-title a"]
    FIELD_ITEM_TAG_ITERATOR_SELECTOR = [".yohtmlc-item div"]
    FIELD_ITEM_PRICE_SELECTOR = ["[data-component='unitPrice'] .a-text-price :not(.a-offscreen)",
                                 ".yohtmlc-item .a-color-price"]
    FIELD_ITEM_SELLER_SELECTOR = ["[data-component='orderedMerchant']"] + FIELD_ITEM_TAG_ITERATOR_SELECTOR
    # The details page exposes return eligibility as its own component; the order history listing
    # renders it as a small span in the item's right-hand column (amazon.fr: "Fenêtre de retour
    # fermée le ..." / "Retour ou rétractation: éligible jusqu'au ..."). A text_contains filter
    # narrows the broad selectors to the return line.
    FIELD_ITEM_RETURN_SELECTOR = (["[data-component='itemReturnEligibility']",
                                   "div.a-col-right span.a-size-small"]
                                  + FIELD_ITEM_TAG_ITERATOR_SELECTOR)

    #####################################
    # CSS selectors for Order fields
    #####################################

    FIELD_ORDER_DETAILS_LINK_SELECTOR = ["a.yohtmlc-order-details-link",
                                         # Would like to use this or similar, but not yet sure how consistent it is
                                         # ".order-header__header-link-list-item:first-of-type a"
                                         ]
    FIELD_ORDER_NUMBER_SELECTOR = ["[data-component='orderId']",
                                   "[data-component='briefOrderInfo'] div.a-column",
                                   ".order-date-invoice-item :is(bdi, span)[dir='ltr']",
                                   ".yohtmlc-order-id :is(bdi, span)[dir='ltr']",
                                   ":is(bdi, span)[dir='ltr']"]
    FIELD_ORDER_GRAND_TOTAL_SELECTOR = [
        # Order details page: the grand total is the only bold row in the order-summary block, so
        # match its bold value directly. Locale-independent (amazon.com "Grand Total", amazon.fr
        # "Montant total TTC", etc.).
        "[data-component='orderSubtotals'] .a-span-last span.a-text-bold",
        "div#od-subtotals .a-span-last span.a-text-bold",
        # Order history listing page columns.
        "div.yohtmlc-order-total span.value",
        "div.order-header div.a-column.a-span2",
        "div.order-header div.a-col-left .a-span9",
        # Digital orders (e.g. amazon.fr Audible/Kindle) render the total in a wider,
        # last column rather than the physical-order a-span2 column.
        "div.order-header div.a-column.a-span8.a-span-last"]
    FIELD_ORDER_PLACED_DATE_SELECTOR = ["[data-component='orderDate']",
                                        "span.order-date-invoice-item",
                                        "[data-component='briefOrderInfo'] div.a-column",
                                        "div.a-column.a-span4 li.order-header__header-list-item",
                                        "div:is(.a-span3, .a-span12)"]
    FIELD_ORDER_PAYMENT_METHOD_SELECTOR = "img.pmts-payment-credit-card-instrument-logo"
    FIELD_ORDER_PAYMENT_METHOD_LAST_4_SELECTOR = "span:has(img.pmts-payment-credit-card-instrument-logo):last-child"
    # amazon.fr renders payment in a Next.js widget with stable test ids instead of the .com image.
    # Prefer the instrument that has a card number (e.g. the card over a gift card), else the first.
    FIELD_ORDER_PAYMENT_METHOD_FR_SELECTOR = [
        "[data-component='viewPaymentPlanSummaryWidget'] "
        "[data-testid='payment-instrument']:has([data-testid='payment-instrument-number']) "
        "[data-testid='payment-instrument-name']",
        "[data-component='viewPaymentPlanSummaryWidget'] [data-testid='payment-instrument-name']"]
    FIELD_ORDER_PAYMENT_METHOD_LAST_4_FR_SELECTOR = \
        "[data-component='viewPaymentPlanSummaryWidget'] [data-testid='payment-instrument-number']"
    FIELD_ORDER_SUBTOTALS_TAG_ITERATOR_SELECTOR = ["[data-component='orderSubtotals'] div.a-row",
                                                   "div#od-subtotals div.a-row",
                                                   # amazon.fr digital orders render the summary rows
                                                   # outside the containers above.
                                                   "div.a-row.od-line-item-row"]
    FIELD_ORDER_SUBTOTALS_TAG_POPOVER_PRELOAD_SELECTOR = ".a-popover-preload"
    FIELD_ORDER_SUBTOTALS_INNER_TAG_SELECTOR = "div.a-span-last"
    FIELD_ORDER_ADDRESS_SELECTOR = ["div.displayAddressDiv", "[data-component='shippingAddress']"]
    FIELD_ORDER_ADDRESS_FALLBACK_1_SELECTOR = "div.recipient span.a-declarative"
    FIELD_ORDER_ADDRESS_FALLBACK_2_SELECTOR = "script[id^='shipToData']"
    FIELD_ORDER_GIFT_CARD_INSTANCE_SELECTOR = ".gift-card-instance"

    #####################################
    # CSS selectors for Shipment fields
    #####################################

    FIELD_SHIPMENT_TRACKING_LINK_SELECTOR = ["span.track-package-button a",
                                             "a[href*='ship-track?itemId=']"]
    FIELD_SHIPMENT_DELIVERY_STATUS_SELECTOR = ["div.js-shipment-info-container div.a-row",
                                               "span.delivery-box__primary-text",
                                               ".yohtmlc-shipment-status-primaryText",
                                               ".od-status-message"]

    #####################################
    # CSS selectors for ShipmentTracking fields (the ship-track page)
    #####################################

    # The embedded JSON state blob that backs most headline tracking fields. The matching tag is the
    # one whose ``data-a-state`` attribute decodes to ``{"key": "page-state"}``.
    PAGE_STATE_SELECTOR = "script[type='a-state']"
    FIELD_TRACKING_STATUS_TEXT_SELECTOR = [".pt-status-main-status",
                                           ".pt-status-statuses h1"]
    FIELD_TRACKING_PROMISE_SELECTOR = [".pt-promise-main-slot",
                                       "h1.pt-promise-main-slot"]
    FIELD_TRACKING_CARRIER_SELECTOR = [".pt-delivery-card-wrapper h3",
                                       ".delivery-card h3"]
    FIELD_TRACKING_NUMBER_SELECTOR = [".pt-delivery-card-trackingId",
                                      ".tracking-event-trackingId-text h4"]
    TRACKING_MILESTONE_ENTITY_SELECTOR = [".pt-status-milestones .pt-status-milestone"]
    FIELD_TRACKING_MILESTONE_LABEL_SELECTOR = [".pt-status-milestone-label"]
    # Each event row in the "view updated information" modal that carries a status message.
    TRACKING_EVENT_ENTITY_SELECTOR = ["#tracking-events-container .a-row:has(> .a-column .tracking-event-message)",
                                      "#tracking-events-container .a-row:has(.tracking-event-message)"]
    FIELD_TRACKING_EVENT_DATE_SELECTOR = [".tracking-event-date"]
    FIELD_TRACKING_EVENT_TIME_SELECTOR = [".tracking-event-time"]
    FIELD_TRACKING_EVENT_MESSAGE_SELECTOR = [".tracking-event-message"]
    FIELD_TRACKING_EVENT_LOCATION_SELECTOR = [".tracking-event-location"]

    #####################################
    # CSS selectors for Recipient fields
    #####################################

    FIELD_RECIPIENT_NAME_SELECTOR = ["li.displayAddressFullName",
                                     "div:nth-child(1)",
                                     "li:nth-child(1)"]
    FIELD_RECIPIENT_ADDRESS1_SELECTOR = "li.displayAddressAddressLine1"
    FIELD_RECIPIENT_ADDRESS2_SELECTOR = "li.displayAddressAddressLine2"
    FIELD_RECIPIENT_ADDRESS_CITY_STATE_POSTAL_SELECTOR = "li.displayAddressCityStateOrRegionPostalCode"
    FIELD_RECIPIENT_ADDRESS_COUNTRY_SELECTOR = "li.displayAddressCountryName"
    FIELD_RECIPIENT_ADDRESS_FALLBACK_SELECTOR = ["div:nth-child(2)",
                                                 "li:nth-child(2)"]
    # amazon.fr renders the recipient block as a vertical list (name first, then address lines):
    # on the order details page as <ul><li>, and on the history listing as the recipient-address
    # popover rows (<div class="a-popover-preload"> in the page template, or the rendered
    # <div class="a-popover-content">, each wrapping <div class="a-row"> lines). In every case the
    # first line is the recipient name and an address line's sub-parts (street / city) are
    # separated by <br>.
    FIELD_RECIPIENT_ADDRESS_LINE_ITEMS_SELECTOR = ("ul.a-unordered-list li, "
                                                   "span.a-color-base > div.a-row")

    #####################################
    # CSS selectors for Seller fields
    #####################################

    FIELD_SELLER_NAME_SELECTOR = ["a", "span"]
    FIELD_SELLER_LINK_SELECTOR = "a"

    #####################################
    # CSS selectors for Transaction fields
    #####################################

    TRANSACTION_HISTORY_FORM_SELECTOR = "form:has(input[name='ppw-widgetState'])"
    TRANSACTION_HISTORY_CONTAINER_SELECTOR = ".pmts-portal-component"
    # Newer storefronts (e.g. amazon.fr) render the page with Next.js and embed the transaction
    # data, including pagination state, as JSON in this script tag rather than the form above.
    TRANSACTION_HISTORY_NEXT_DATA_SELECTOR = "script#__NEXT_DATA__"
    TRANSACTION_DATE_CONTAINERS_SELECTOR = "div.apx-transaction-date-container"
    TRANSACTIONS_CONTAINER_SELECTOR = "div"
    TRANSACTIONS_SELECTOR = "div.apx-transactions-line-item-component-container:has(*)"

    TRANSACTIONS_NEXT_PAGE_INPUT_SELECTOR = [
        "input[type='submit'][name^='ppw-widgetEvent:DefaultNextPageNavigationEvent']"]
    TRANSACTIONS_NEXT_PAGE_INPUT_STATE_SELECTOR = "input[name='ppw-widgetState']"
    TRANSACTIONS_NEXT_PAGE_INPUT_IE_SELECTOR = "input[name='ie']"

    FIELD_TRANSACTION_COMPLETED_DATE_SELECTOR = "span"
    FIELD_TRANSACTION_PAYMENT_METHOD_SELECTOR = [
        "div.apx-transactions-line-item-component-container > div:nth-child(1) span.a-size-base"]
    FIELD_TRANSACTION_GRAND_TOTAL_SELECTOR = [
        "div.apx-transactions-line-item-component-container > div:nth-child(1) span.a-size-base-plus"]
    FIELD_TRANSACTION_ORDER_NUMBER_SELECTOR = [
        "div.apx-transactions-line-item-component-container div .a-span12"]
    FIELD_TRANSACTION_ORDER_LINK_SELECTOR = [
        "div.apx-transactions-line-item-component-container a.a-link-normal"]
    FIELD_TRANSACTION_SELLER_NAME_SELECTOR = [
        "div.apx-transactions-line-item-component-container :has(a.a-link-normal) + div"]

    #####################################
    # CSS selectors for GiftCardBalance
    #####################################

    # The balance is rendered in its own span on every storefront; the section fallbacks cover a
    # page that drops the id, and are scoped to the balance box so no other amount can match.
    FIELD_GIFT_CARD_BALANCE_SELECTOR = ["#gc-ui-balance-gc-balance-value",
                                        ".gc-balance-left-section .a-color-success",
                                        ".gc-balance-box .a-color-success"]

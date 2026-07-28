# Changelog

All notable changes to this project will be documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased](https://github.com/alexdlaird/amazon-orders/compare/4.4.0...HEAD)

### Added

- `AmazonOrders.get_tracking()` to fetch and parse a Shipment's parcel-tracking (`ship-track`) page into a new `ShipmentTracking` entity, capturing the delivery promise/window, the "X deliveries before yours" callout, the carrier tracking number, machine- and human-readable status, milestone progress, the detailed event history, and the destination GPS coordinates.
- `AmazonOrders.get_tracking_location()` for an opt-in, real-time courier-location lookup (current GPS + stops-remaining) via Amazon's map-tracking endpoint.
- `ShipmentTracking`, `TrackingEvent`, and `TrackingMilestone` entities (overridable via the `shipment_tracking_class`, `tracking_event_class`, and `tracking_milestone_class` config keys).
- `track` CLI command (`amazon-orders track <ORDER_ID>`) to print live parcel-tracking details for each Shipment in an Order, with a `--location` flag for the real-time courier-location lookup and `--format json` support.
- `AmazonBalance.get_gift_card_balance()` to fetch and parse the account's gift card balance page (`/gp/css/gc/balance`) — the prepaid credit Amazon spends before charging the payment method — into a new `GiftCardBalance` entity carrying the raw string, the parsed float, and the storefront's currency symbol.
- `balance` CLI command (`amazon-orders balance`) printing the account's gift card balance, with `--format json` and `--format csv` support.
- `Parsable.to_dict()` serializes any entity (Order, Transaction, etc.) to a JSON-serializable `dict`, recursively converting nested entities, dates (to ISO 8601), and collections.
- `--format json` option on the `history`, `order`, and `transactions` CLI commands, emitting machine-readable JSON to stdout (banner and progress messages suppressed) for piping into other tools.
- `--format csv` option on the `history`, `order`, `transactions`, and `track` CLI commands. For `history`/`order`, a `--csv-level` flag selects either order-level output (one row per Order, with all Items collapsed into a single cell separated by `;`) or item-level output (one row per Item, keyed by the Item's ASIN, carrying the parent Order's number, date, and grand total).
- `--output PATH` option for `--format json`/`csv` exports, writing the file directly as UTF-8 instead of to stdout. This bypasses the console so accented characters (e.g. from `amazon.fr`) survive — shell redirection (`>`) re-encodes through the console code page on Windows and corrupts them.
- `history --all-years` flag (and `AmazonOrders.get_order_history_years()`) to fetch every year the account has Order history for, newest first, in a single command. The available years are discovered from Amazon's time-period filter, so `amazon-orders --format csv history --all-years --full-details` produces a complete export across an account's entire history.
- `Item.asin` field, extracting Amazon's product code from the Item link (`/dp/<ASIN>`, `/gp/product/<ASIN>`).
- `Order.import_fees_deposit` field, capturing the import-fees deposit charged on international orders (amazon.fr "Acompte Frais d'Import").
- `Order.grand_total_ttc` field, the amazon.fr "Montant total TTC" — the tax-included amount actually charged after any gift card or credit.
- `Item.return_status` field, capturing the full return-window status text (e.g. "Return eligible through ...", amazon.fr "Fenêtre de retour fermée le ...") from both the order details page and the history listing.
- Transaction history support for storefronts that render the payments page with Next.js (e.g. `amazon.fr`), parsed from the page's embedded `__NEXT_DATA__` JSON. Localized dates and currency formats are handled, and refunds are detected from Amazon's locale-independent transaction status.
- Localized currency display for `amazon.fr` text output: `Constants.format_currency()` renders the French way (`1 234,50 €` — euro suffix, comma decimal, space thousands separator) instead of `€1,234.50`. The `.com` output is unchanged (`$1,234.50`).
- A French `Accept-Language` header (`fr-FR`) and the `frflex` OpenID `assoc_handle` are now sent for `amazon.fr`.

### Changed

- This fork's non-`.com` locale support is scoped to the French `amazon.fr` site only. The speculative per-region maps (currency, language, and `assoc_handle` for unverified TLDs) were removed in favor of verified French values; any other domain falls back to the `.com` defaults.

### Fixed

- Persisted sessions on non-`.com` marketplaces (`amazon.fr`, `amazon.de`, etc.) are now recognized as authenticated. Regional stores set an `x-acb<tld>` identity cookie (e.g. `x-acbfr`) rather than `x-main`, so `auth_cookies_stored()` matched on `x-main` only and every command re-prompted for credentials despite a valid saved session. Authentication cookies are now matched (and cleared on logout) by the `x-main`/`x-acb` name prefixes.
- Digital orders (e.g. amazon.fr Audible/Kindle, order numbers starting `D01-`) no longer emit a spurious "grand_total could not be parsed" warning. Their total renders in a different header column (now matched) and may be non-monetary (e.g. "1 crédit Audible"); a located-but-non-monetary total is treated as absent rather than a parse failure.
- Cancelled amazon.fr orders are now recognized as cancelled (status "Annulé"/"Annulé(s)"/"Annulée"), so their (absent) totals are skipped instead of emitting a "grand_total could not be parsed" warning, and `Order.cancelled` is correctly `True`. Previously only the English "Cancelled" status was detected.
- `--full-details` now populates the order summary fields (`subtotal`, `shipping_total`, `total_before_tax`, `estimated_tax`, `gift_card`, etc.) on amazon.fr orders. The order-summary parser matched English labels only, so French pages ("Articles", "Livraison", "Total hors TVA", "Estimation de la TVA", "Montant du chèque-cadeau") yielded nothing; label matching now accepts locale aliases. The order details grand total is also matched locale-independently (the bold "Montant total TTC" / "Grand Total" summary row), fixing the "grand_total could not be parsed" warning on the `order` command for amazon.fr.
- `amazon-orders transactions` no longer fails with "Could not parse Transaction history" on `amazon.fr` and other Next.js-rendered storefronts.
- `json`/`csv` output no longer has its accented characters corrupted on Windows. stdout is now reconfigured to UTF-8 at startup, and the new `--output PATH` option writes the file as UTF-8 directly, avoiding the double re-encoding (console code page, then shell redirection) that turned `é`/`–`/`®` into mojibake.

## [4.4.0](https://github.com/alexdlaird/amazon-orders/compare/4.3.1...4.4.0) - 2026-06-12

### Added

- `PlaywrightAcicForm` now solves visual grid Puzzles (e.g. "Choose all the buckets") automatically when a WAF solver extra is configured. Puzzles are detected and solved in a loop alongside the existing WAF token challenge, handling any combination Amazon presents.
- `AwsWafForm._solve_visual_captcha()` subclass hook for Puzzle classification. `CapSolverWafForm` implements this via the `AwsWafClassification` task type.
- `browser_timeout` config key (defaults to 30s) controlling how long the browser waits for challenge elements to appear.
- `retry_failures` input on the integration test workflow for fail-fast CI runs.
- Build and stability improvements.

### Added

- `PlaywrightAcicForm` now solves visual grid Puzzles (e.g. "Choose all the buckets") automatically when a WAF solver extra is configured. Puzzles are detected and solved in a loop alongside the existing WAF token challenge, handling any combination Amazon presents.
- `AwsWafForm._solve_visual_captcha()` subclass hook for Puzzle classification. `CapSolverWafForm` implements this via the `AwsWafClassification` task type.
- `browser_timeout` config key (defaults to 30s) controlling how long the browser waits for challenge elements to appear.
- Build and stability improvements.

## [4.3.1](https://github.com/alexdlaird/amazon-orders/compare/4.3.0...4.3.1) - 2026-06-07

### Added

- `AmazonOrders.get_invoice()` to fetch an Order's print-friendly invoice page, returning the response (including its parsed HTML) for rendering or printing.
- `AmazonTransactions.get_transactions()` `order_id` parameter to scope results to a single Order server-side via Amazon's `transactionTag` filter, bypassing the `days` window.

### Added

- `AmazonOrders.get_invoice()` to fetch an Order's print-friendly invoice page, returning the response (including its parsed HTML) for rendering or printing.
- `AmazonTransactions.get_transactions()` `order_id` parameter to scope results to a single Order server-side via Amazon's `transactionTag` filter, bypassing the `days` window.

## [4.3.0](https://github.com/alexdlaird/amazon-orders/compare/4.2.2...4.3.0) - 2026-06-07

### Added

- `[browser]` optional extra (`pip install amazon-orders[browser]`) for handling JavaScript-based authentication challenges via a headless browser. See [the docs](https://amazon-orders.readthedocs.io/browser.html) for setup.
  - `PlaywrightAcicForm` handles the ACIC challenge page. If an embedded AWS WAF CAPTCHA is present, it delegates automatically to any configured WAF solver extra.
  - `PlaywrightJSAuthForm` is a best-effort handler for the JS robot-detection page.
  - `PlaywrightManualWafForm` opens a **visible** browser window for manual WAF CAPTCHA solving — a free alternative to the paid `[waf]` extras for local/interactive use.
- `browser` config key and `AMAZON_BROWSER` environment variable to select between `chromium` (default) and `firefox` browser fingerprints.
- `Transaction.payment_method_last_4`, the masked card digits parsed from `payment_method`, mirroring the existing field on `Order`.

### Changed

- JavaScript-based authentication challenge errors now direct users to the `[browser]` extra rather than reporting the challenge as unsolvable.
- All user-facing error messages that include install commands now wrap those commands in backticks.

### Added

- `[browser]` optional extra (`pip install amazon-orders[browser]`) for handling JavaScript-based authentication challenges via a headless browser. See [the docs](https://amazon-orders.readthedocs.io/browser.html) for setup.
  - `PlaywrightAcicForm` handles the ACIC challenge page. If an embedded WAF is present, it delegates automatically to any configured WAF solver extra.
  - `PlaywrightJSAuthForm` is a best-effort handler for the JS bot-detection page.
  - `PlaywrightManualWafForm` opens a **visible** browser window for you to solve the challenge yourself, suitable when a display is available.
- `browser` config key and `AMAZON_BROWSER` environment variable to select between `chromium` (default) and `firefox` browser user agents.
- `Transaction.payment_method_last_4`, the masked card digits parsed from `payment_method`, mirroring the existing field on `Order`.

## [4.2.2](https://github.com/alexdlaird/amazon-orders/compare/4.2.1...4.2.2) - 2026-06-06

### Fixed

- Improved error messaging for known JavaScript-based authentication challenges.

## [4.2.1](https://github.com/alexdlaird/amazon-orders/compare/4.2.0...4.2.1) - 2026-05-08

### Changed

- WAF solver API keys can now also be set via `AmazonOrdersConfig` (under the lowercased env var name, e.g. `capsolver_api_key`), matching the precedence pattern used for other credentials.

### Changed

- WAF solver API keys can now also be set via `AmazonOrdersConfig` (under the lowercased env var name, e.g. `capsolver_api_key`), matching the precedence pattern used for other credentials.

## [4.2.0](https://github.com/alexdlaird/amazon-orders/compare/4.1.0...4.2.0) - 2026-05-08

### Added

- Support for AWS WAF solving via third-party providers like CapSolver (`pip install amazon-orders[capsolver]`), Anti-Captcha (`pip install amazon-orders[anticaptcha]`), and 2Captcha (`pip install amazon-orders[2captcha]`). See [the docs](https://amazon-orders.readthedocs.io/waf.html) for setup.
- `auth_forms_classes` config option for plugging custom `AuthForm` subclasses into the auth chain without code changes.
- `AmazonSession.default_auth_forms()` static helper that returns the default form chain so callers can more easily extend it.
- Configurable Amazon domain for non-`.com` sites via the `domain` parameter on `AmazonSession`, the `domain` config field, and the `--domain` CLI flag.
- Improved currency parsing for English non-`.com` Amazon sites.

### Added

- Support for AWS WAF solving via third-party providers like CapSolver (`pip install amazon-orders[capsolver]`), Anti-Captcha (`pip install amazon-orders[anticaptcha]`), and 2Captcha (`pip install amazon-orders[2captcha]`). See [the docs](https://amazon-orders.readthedocs.io/waf.html) for setup.
- `auth_forms_classes` config option for plugging custom `AuthForm` subclasses into the auth chain without code changes.
- `AmazonSession.default_auth_forms()` static helper that returns the default form chain so callers can more easily extend it.
- Configurable Amazon domain for non-`.com` sites via the `domain` parameter on `AmazonSession`, the `domain` config field, and the `--domain` CLI flag.
- Improved currency parsing for English non-`.com` Amazon sites.

## [4.1.0](https://github.com/alexdlaird/amazon-orders/compare/4.0.19...4.1.0) - 2026-05-03

### Added

- Python 3.13 support.

### Changed

- `amazoncaptcha` is now an optional dependency. Install with `pip install amazon-orders[captcha]` to enable Captcha auto-solve (only compatible with Python <=3.12. When not installed, Captcha challenges fall back to manual entry.

### Deprecated

- Captcha auto-solve via `amazoncaptcha` is likely to be removed in the future, since Amazon has continued to phase out OCR-style Captchas in favor of WAF.

### Added

- Python 3.13 support.

### Changed

- `amazoncaptcha` is now an optional dependency. Install with `pip install amazon-orders[captcha]` to enable Captcha auto-solve (only compatible with Python <=3.12. When not installed, Captcha challenges fall back to manual entry.

### Deprecated

- Captcha auto-solve via `amazoncaptcha` is likely to be removed in the future, since Amazon has continued to phase out OCR-style Captchas in favor of WAF.

## [4.0.19](https://github.com/alexdlaird/amazon-orders/compare/4.0.18...4.0.19) - 2026-04-29

### Added

- Build and stability improvements.

### Added

- Build and stability improvements.

## [4.0.18](https://github.com/alexdlaird/amazon-orders/compare/4.0.17...4.0.18) - 2025-12-06

### Added

- Order history can now be fetched by `last30` or `months-3` in addition to year-based filtering. Args added to CLI for this functionality are `--last-30-days` and `--last-3-months`.

## [4.0.17](https://github.com/alexdlaird/amazon-orders/compare/4.0.16...4.0.17) - 2025-11-23

### Added

- `warn_on_missing_required_field` to the config file, set to `True`  to log a warning message instead of raising an exception when a required fields are missing.

## [4.0.16](https://github.com/alexdlaird/amazon-orders/compare/4.0.15...4.0.16) - 2025-09-09

### Added

- Stability improvements to auth flow.

## [4.0.15](https://github.com/alexdlaird/amazon-orders/compare/4.0.14...4.0.15) - 2025-09-08

### Added

- Stability improvements to auth flow.

## [4.0.14](https://github.com/alexdlaird/amazon-orders/compare/4.0.13...4.0.14) - 2025-08-24

### Added

- Support for Amazon's new claim for in the auth flow.
- Stability improvements to auth flow.

### Fixed

- Issue printing cancelled orders in CLI.

## [4.0.13](https://github.com/alexdlaird/amazon-orders/compare/4.0.12...4.0.13) - 2025-07-28

### Fixed

- Parsing cancelled orders in history.
- Selector stability for parsing order ID and date.

## [4.0.12](https://github.com/alexdlaird/amazon-orders/compare/4.0.11...4.0.12) - 2025-07-24

### Added

- Documentation improvements.

## [4.0.11](https://github.com/alexdlaird/amazon-orders/compare/4.0.10...4.0.11) - 2025-07-14

### Added

- Support for automating Amazon's new Captcha solution that is pre-populated in the form field.

### Removed

- Support for Python 3.8.

## [4.0.10](https://github.com/alexdlaird/amazon-orders/compare/4.0.9...4.0.10) - 2025-07-12

### Added

- `Order.multibuy_discount`, `Order.amazon_discount`, `Order.gift_card`, and `Order.gift_wrap` fields, which are now parsed alongside other subtotals.

## [4.0.9](https://github.com/alexdlaird/amazon-orders/compare/4.0.8...4.0.9) - 2025-07-09

### Added

- Support for parsing shipping data from new `data-component` tag.
- `Order.reward_points` field, which is now parsed alongside other subtotals.

### Fixed

- Edge case where `Order.subscription_discount` was not populated.

## [4.0.8](https://github.com/alexdlaird/amazon-orders/compare/4.0.7...4.0.8) - 2025-06-27

### Fixed

- Edge case where, when `start_index` exceeds number of orders for the account, an exception was thrown. Now returns an empty list.

## [4.0.7](https://github.com/alexdlaird/amazon-orders/compare/4.0.6...4.0.7) - 2025-05-27

### Added

- Stability improvements.
- Documentation improvements.

### Fixed

- Edge cases where, when zero orders and/or zero transactions existed in the account, an exception was thrown. Now returns an empty list.

## [4.0.6](https://github.com/alexdlaird/amazon-orders/compare/4.0.5...4.0.6) - 2025-05-12

### Added

- Stability improvements for auth flow.

## [4.0.5](https://github.com/alexdlaird/amazon-orders/compare/4.0.4...4.0.5) - 2025-05-01

### Added

- Ability to pass `next_page_data` to [get_transactions()](https://amazon-orders.readthedocs.io/api.html#amazonorders.transactions.AmazonTransactions.get_transactions).
- Stability improvements.
- Documentation improvements (including adding [AmazonTransactions](https://amazon-orders.readthedocs.io/api.html#amazonorders.transactions.AmazonTransactions) to docs).

## [4.0.4](https://github.com/alexdlaird/amazon-orders/compare/4.0.3...4.0.4) - 2025-04-30

### Added

- Stability improvements and increased test coverage.
- Documentation improvements.

## [4.0.3](https://github.com/alexdlaird/amazon-orders/compare/4.0.2...4.0.3) - 2025-04-29

### Added

- Stability improvements for auth flow.
- Documentation improvements.

## [4.0.2](https://github.com/alexdlaird/amazon-orders/compare/4.0.1...4.0.2) - 2025-04-25

### Added

- Improvements around auth retry logic.
- Detect JavaScript-based auth challenges (which can be solved) and give more clear error for them.
- Stability improvements.
- Documentation improvements.

### Added

- Stability improvements for auth flow.
- Documentation improvements.

## [4.0.1](https://github.com/alexdlaird/amazon-orders/compare/4.0.0...4.0.1) - 2025-04-22

### Added

- Stability improvements around cookies, authentication, and logout.

## [4.0.0](https://github.com/alexdlaird/amazon-orders/compare/3.2.19...4.0.0) - 2025-04-21

### Added

- Improvements to error handling and logging when persisted session expires.
- Stability improvements.

### Changed

- `AmazonOrders.get_order_history()` now fetches each individual order using `asyncio` for 5-10x performance improvements.
- `AmazonOrders.request` now takes `persist_cookies`, which defaults to `False`. Cookies are now only persisted when the login form is submitted, rather than with every request.
- `AmazonSession` is now thread-safe.
- Support for Amazon's new login auth flow.
- Renamed `constants.Constants.TRANSACTION_HISTORY_LANDING_ROUTE` to `constants.Constants.TRANSACTION_HISTORY_ROUTE`.
- Renamed `constants.Constants.TRANSACTION_HISTORY_LANDING_URL` to `constants.Constants.TRANSACTION_HISTORY_URL`.
- Testing environment variables are now consistently prefixed with `AMAZON_`.

### Removed

- `AmazonSession.last_response` and `AmazonSession.last_response_parsed`. These variables forced `AmazonSession` in to a statefulness that means its underlying functionality cannot be made async. Use the response object [AmazonSessionResponse](https://amazon-orders.readthedocs.io/api.html#amazonorders.util.AmazonSessionResponse) instead.
- `constants.Constants.ORDER_HISTORY_LANDING_URL`.
- Evaluation of `OTP_SECRET_KEY`, use `AMAZON_OTP_SECRET_KEY`.
- Removed `SIGN_IN_REDIRECT_URL`, as it is no longer needed with the new auth flow.

## [3.2.19](https://github.com/alexdlaird/amazon-orders/compare/3.2.18...3.2.19) - 2025-04-21

### Added

- [`AmazonSession.otp_secret_key`](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.AmazonSession.otp_secret_key) field.
- Values for `username`, `password`, and `otp_secret_key` stored in `AmazonOrdersConfig` will now be used in precedence chain.
- Stability improvements to authentication flows.

### Changed

- `OTP_SECRET_KEY` is replaced with `AMAZON_OTP_SECRET_KEY`. Evaluation of `OTP_SECRET_KEY` will be removed in the next major release.

## [3.2.18](https://github.com/alexdlaird/amazon-orders/compare/3.2.17...3.2.18) - 2025-04-16

### Added

- Documentation improvements.

### Changed

- Paging is more clear now, based on [the value of `keep_paging`](https://amazon-orders.readthedocs.io/api.html#amazonorders.orders.AmazonOrders.get_order_history) (`--single-page` from the CLI) rather than evaluating `start_index`.

## [3.2.17](https://github.com/alexdlaird/amazon-orders/compare/3.2.16...3.2.17) - 2025-04-15

### Added

- Authentication will now use environment variables `AMAZON_USERNAME` and `AMAZON_PASSWORD`, if present.
- OTP can now be auto-solved if environment variable `OTP_SECRET_KEY` is populated with a time-based secret key. 
- Documentation improvements.

## [3.2.16](https://github.com/alexdlaird/amazon-orders/compare/3.2.15...3.2.16) - 2025-04-09

### Added

- [`Order.index` field](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.order.Order.index).
- Fixes for parsing issues from orders made at physical Amazon Store.

## [3.2.15](https://github.com/alexdlaird/amazon-orders/compare/3.2.14...3.2.15) - 2025-03-09

### Fixed

- Issue where `AmazonOrdersConfig` could not be pickled.

## [3.2.14](https://github.com/alexdlaird/amazon-orders/compare/3.2.13...3.2.14) - 2025-03-08

### Added

- `Order.free_shipping` field.

### Fixed

- Duplicate currency symbol in CLI output for Order details.

## [3.2.13](https://github.com/alexdlaird/amazon-orders/compare/3.2.12...3.2.13) - 2025-03-02

### Fixed

- Broken parsing when `Transaction.order_number` is not selected from `<a>` tag.
- Parsing issue with `Transaction.seller` in pending Transactions.

## [3.2.12](https://github.com/alexdlaird/amazon-orders/compare/3.2.11...3.2.12) - 2025-02-24

### Fixed

- `Order.coupon_savings` and `Order.promotion_applied` may have multiple values, sum if so.

## [3.2.11](https://github.com/alexdlaird/amazon-orders/compare/3.2.10...3.2.11) - 2025-02-23

### Added

- `Order.coupon_savings` field, which is now parsed alongside other subtotals.

## [3.2.10](https://github.com/alexdlaird/amazon-orders/compare/3.2.9...3.2.10) - 2025-02-21

### Fixed

- When `full_details=True` is set and an Order's details page can't be parsed, the partial Order will still be returned (along with a warning that it's not fully populated).
- Broken parsing when Amazon renders a completely empty Transaction div.

## [3.2.9](https://github.com/alexdlaird/amazon-orders/compare/3.2.8...3.2.9) - 2025-02-19

### Added

- Further support for Amazon's new `data-component` tag on order ID and order date.

## [3.2.8](https://github.com/alexdlaird/amazon-orders/compare/3.2.7...3.2.8) - 2025-02-18

### Added

- Dependency and documentation improvements (including fixing links to BeautifulSoup entities).

## [3.2.7](https://github.com/alexdlaird/amazon-orders/compare/3.2.6...3.2.7) - 2025-02-17

### Added

- Fixes for parsing Amazon Fresh and Whole Foods Market orders, so they no longer need to be skipped (but their Items and Shipments will still be empty).

## [3.2.6](https://github.com/alexdlaird/amazon-orders/compare/3.2.5...3.2.6) - 2025-02-17

### Added

- Add generic integration tests for Transactions, now in weekly run.
- Other test improvements.

### Fixed

- Broken parsing when Transaction is pending.

## [3.2.5](https://github.com/alexdlaird/amazon-orders/compare/3.2.4...3.2.5) - 2025-02-12

### Fixed

- Parsing errors on gift cards totals and broken item links due to changes in Amazon.com DOM.

## [3.2.4](https://github.com/alexdlaird/amazon-orders/compare/3.2.3...3.2.4) - 2025-02-11

### Added

- `Order.promotion_applied` field, which is now parsed alongside other subtotals.

### Fixed

- Broken parsing of Whole Foods Market orders, these are now skipped.
- Parsing issue on `Order.order_number` and `Order.order_placed` due to changes in Amazon.com DOM.

## [3.2.3](https://github.com/alexdlaird/amazon-orders/compare/3.2.2...3.2.3) - 2025-02-06

### Added

- `bs4_parser` to the config file, which allows for overriding the parser used by BeautifulSoup, defaulting to the built-in `html.parser`.

## [3.2.2](https://github.com/alexdlaird/amazon-orders/compare/3.2.1...3.2.2) - 2025-01-28

### Added

- Stability improvements.

### Fixed

- Broken parsing of Amazon Fresh orders, these are now skipped.

## [3.2.1](https://github.com/alexdlaird/amazon-orders/compare/3.2.0...3.2.1) - 2024-11-08

### Fixed

- Issues with parsing Items and Shipments using the new `data-component`, selectors made more precise.
- Transactions use `util` selector methods, so consistent use of trying a list of selectors is maintained.

## [3.2.0](https://github.com/alexdlaird/amazon-orders/compare/3.1.0...3.2.0) - 2024-11-07

### Added

- Support for [Transactions](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.transaction.Transactions).
- Improvements for currency parsing.

### Changed

- Renamed `AmazonOrderError` to [`AmazonOrdersError`](https://amazon-orders.readthedocs.io/api.html#amazonorders.exception.AmazonOrdersEntityError).

## [3.1.0](https://github.com/alexdlaird/amazon-orders/compare/3.0.0...3.1.0) - 2024-11-04

### Added

- `python-dateutil` as a dependency is now used to parse dates, increasing the types of dates supported and eliminating manually splittings strings apart to find the date.
- `parse_date` to [`simple_parse`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.parsable.Parsable.simple_parse).
- Cleanup for parsing payment method.
- Cleanup for parsing currency totals.
- Stability improvements.

### Changed

- Replaced `simple_parse`'s `link` arg with a more generic [`attr_name`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.parsable.Parsable.simple_parse) (pass "href" or "src" as the value for the same behavior).
- `Order.payment_method_last_4` parses to an `int`, and now uses `safe_simple_parse`.

## [3.0.0](https://github.com/alexdlaird/amazon-orders/compare/2.0.3...3.0.0) - 2024-11-03

### Added

- Retry support to CLI when stale session fails to authenticate the first time.
- Improvements to exception messages on auth failures.
- Documentation improvements.

### Fixed

- Several parsing issues with the implementation of Amazon's new `data-component` tag.

### Removed

- `Order.order_shipped_date`, this cannot be consistently parsed from Amazon.
- `Order.refund_completed_date`, this cannot be consistently parsed from Amazon.

## [2.0.3](https://github.com/alexdlaird/amazon-orders/compare/2.0.2...2.0.3) - 2024-11-01

### Added

- Further support for Amazon's new `data-component` tag on order price, seller, and return eligibility, and fixing an issue with `Shipment` parsing.
- [`Parsable.to_date()`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.parsable.Parsable.to_date) attempts multiple date formats.

### Fixed

- An issue with `Shipment`s parsing with Amazon's new `data-component`.

## [2.0.2](https://github.com/alexdlaird/amazon-orders/compare/2.0.1...2.0.2) - 2024-10-30

### Added

- `item_class` to the config file, which allows for overriding the `Item` class.
- Support for Amazon's new `data-component` tag on order subtotals.
- Build and stability improvements.

### Fixed

- The return value of `Order._parse_recipient()` is now optional, so parsing doesn't break digital goods without a shipping address.
- Redundant order ID logic to parse from the URI, simplified to consistently fetch from page.
- Support for order details selector on Amazon's legacy digital orders page.

## [2.0.1](https://github.com/alexdlaird/amazon-orders/compare/2.0.0...2.0.1) - 2024-10-27

### Added

Build and stability improvements.

## [2.0.0](https://github.com/alexdlaird/amazon-orders/compare/1.1.4...2.0.0) - 2024-10-26

### Added

- Support for Amazon's new `data-component` tags.
- `order_class` to the config file, which allows for overriding the `Order` class.
- `shipment_class` to the config file, which allows for overriding the `Shipment` class.
- Simplified integration tests to more quickly catch regressions.
- Bug fixes and stability improvements.

### Changed

- Removed global constants in `amazonorders.constants`. Now [`amazonorders.constants.Constants`](https://amazon-orders.readthedocs.io/api.html#amazonorders.constants.Constants) and [`amazonorders.selectors.Selectors`](https://amazon-orders.readthedocs.io/api.html#amazonorders.selectors.Selectors) classes are used, can be overridden with `constants_class` and `selectors_class` in the config file.

### Removed

- `session.AUTH_FORMS`. Pass [`auth_forms` when instantiating `AmazonSession`](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.AmazonSession) instead.

## [1.1.4](https://github.com/alexdlaird/amazon-orders/compare/1.1.3...1.1.4) - 2024-06-07

### Added

- Improvements to helper functions for simple parsing support (`prefix_split`, parsing improvements, and more).
- Bug fixes and stability improvements.

## [1.1.3](https://github.com/alexdlaird/amazon-orders/compare/1.1.2...1.1.3) - 2024-06-05

### Added

- Config is now managed through a YAML file, with support for CLI overrides.
- Documentation improvements.

### Fixed

- Parsing issues due to change in Amazon.com DOM.
- Other minor bug fixes.

## [1.1.2](https://github.com/alexdlaird/amazon-orders/compare/1.1.1...1.1.2) - 2024-05-18

### Added

- Build improvements.
- Documentation improvements.
- Test improvements (Amazon no longer provides the `condition` field in many cases).

### Fixed

- Raise `AmazonOrdersNotFoundError` when Order is not found.
- Prices with thousands separator now parse properly.

### Changed

- [AmazonOrder.debug](https://amazon-orders.readthedocs.io/api.html#amazonorders.orders.AmazonOrders.debug)
  defaults to the value
  of [AmazonSession.debug](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.AmazonSession.debug)
  if an override is not passed.

## [1.1.1](https://github.com/alexdlaird/amazon-orders/compare/1.0.16...1.1.1) - 2024-04-09

### Added

- Build improvements.
- Test improvements.

### Changed

- Renamed `kwarg` passed to `IODefault.prompt()` from `captcha_img_url` to `img_url`.
- Renamed `kwarg` passed to `IODefault.prompt()` from `mfa_device_select_choices` to `choices`.

## [1.0.16](https://github.com/alexdlaird/amazon-orders/compare/1.0.15...1.0.16) - 2024-03-24

### Added

- `constants.BASE_URL` will look for the environment variable `AMAZON_BASE_URL` before defaulting
  to "https://www.amazon.com".
- Build and stability improvements.

## [1.0.15](https://github.com/alexdlaird/amazon-orders/compare/1.0.14...1.0.15) - 2024-03-05

### Added

- Build and style improvements.
- Documentation improvements.
- `pytest` to streamline running unit and integration tests.

### Removed

- `conf.VERSION`, moved all version information to `amazonorders/__init__.py`. Get package version
  with `from amazonorders import __version__` instead.

## [1.0.14](https://github.com/alexdlaird/amazon-orders/compare/1.0.13...1.0.14) - 2024-02-26

### Added

- Build improvements.

### Changed

- Renamed `make check-style` to `make check`.

## [1.0.13](https://github.com/alexdlaird/amazon-orders/compare/1.0.12...1.0.13) - 2024-02-20

### Added

- `login` command to CLI.
- If `--username` or `--password` are not given and no stored session, CLI will prompt.
- Build improvements.

### Fixed

- Issue where `Parsable` objects could not be pickled due to BeautifulSoup `Tag` objects.

## [1.0.12](https://github.com/alexdlaird/amazon-orders/compare/1.0.11...1.0.12) - 2024-02-11

### Added

- Relative dependency pinning in `pyproject.toml`.
- Style and stability improvements (check `flake8` with `make check-style`).

### Removed

- `requirements.txt` files to streamline in to `pyproject.toml`.

## [1.0.11](https://github.com/alexdlaird/amazon-orders/compare/1.0.10...1.0.11) - 2024-02-09

### Changed

- `version` command now includes Python version and doesn't printer banner, for easy parsing.

## [1.0.10](https://github.com/alexdlaird/amazon-orders/compare/1.0.9...1.0.10) - 2024-02-08

### Added

- Migrated to `pyproject.toml`.

## [1.0.9](https://github.com/alexdlaird/amazon-orders/compare/1.0.8...1.0.9) - 2024-02-07

### Added

- [AuthForm](https://amazon-orders.readthedocs.io/api.html#amazonorders.forms.AuthForm)'s now
  passes `captcha_img_url` to its `prompt()` fallback for Captcha, useful for
  overriding [IODefault](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.IODefault).
- [MfaDeviceSelectForm](https://amazon-orders.readthedocs.io/api.html#amazonorders.forms.MfaDeviceSelectForm)
  now passes `mfa_device_select_choices` to `prompt()`, useful for
  overrides [IODefault](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.IODefault).
- Documentation improvements.

## [1.0.8](https://github.com/alexdlaird/amazon-orders/compare/1.0.7...1.0.8) - 2024-01-30

### Added

- Stability improvements.

## [1.0.7](https://github.com/alexdlaird/amazon-orders/compare/1.0.6...1.0.7) - 2024-01-29

### Added

- [AuthForm](https://amazon-orders.readthedocs.io/api.html#amazonorders.forms.AuthForm) abstract class, and
  migrated all auth flow items to subclasses of this class.
- [Parsable.simple_parse()](https://amazon-orders.readthedocs.io/api.html#amazonorders.entities.parsable.Parsable.simple_parse),
  which can handle most basic fields when parsed with CSS selectors.
- Stability improvements.
- Test improvements.

### Changed

- Moved all constant variables (URLs, CSS selectors, etc.) to `constants.py`.
- Migrated entities to use CSS selector constants.
- `constants.SIGN_IN_URL` is now the landing page for login, the old value has been moved
  to `constants.SIGN_IN_REDIRECT_URL`.

## [1.0.6](https://github.com/alexdlaird/amazon-orders/compare/1.0.5...1.0.6) - 2024-01-25

### Added

- Support for when local session data is stale (Amazon prompts us to login again).
- Documentation improvements.

### Fixed

- Regression in the Captcha flow introduced in `1.0.5`.

## [1.0.5](https://github.com/alexdlaird/amazon-orders/compare/1.0.4...1.0.5) - 2024-01-25

### Added

- [Item.image_link](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.item.Item.image_link).
- [Item.quantity](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.item.Item.quantity).
- `version` command to CLI.
- Test improvements.

### Changed

- Migrated to using CSS selectors
  in [`AmazonSession`](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.AmazonSession)
- Migrated to using CSS selectors
  in [`AmazonOrders`](https://amazon-orders.readthedocs.io/api.html#amazonorders.orders.AmazonOrders)

## [1.0.4](https://github.com/alexdlaird/amazon-orders/compare/1.0.3...1.0.4) - 2024-01-24

### Added

- A new OTP auth flow from Amazon that can occur after Captcha.
- Parameters `--max-auth-attempts` and `--output-dir` to CLI.
- `DEFAULT_OUTPUT_DIR`, which defaults to `os.getcwd()`, but allows users to change where output files are written.
- [`Troubleshooting`](https://amazon-orders.readthedocs.io/troubleshooting.html) section to the docs.
- Test improvements, including the ability to run dynamic tests using private order data from JSON files.

### Changed

- Improved string representations of entities,
  including [`Order`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.order.Order), moved
  string representation of all fields back to `cli.py` out of the `__str__` method.
- Moved `DEFAULT_COOKIE_JAR_PATH` to `conf.py`.

## [1.0.3](https://github.com/alexdlaird/amazon-orders/compare/1.0.2...1.0.3) - 2024-01-18

### Added

- CLI improvements.
- Documentation improvements.

## [1.0.2](https://github.com/alexdlaird/amazon-orders/compare/1.0.1...1.0.2) - 2024-01-18

### Added

- `IODefault` for I/O operations, which can be extended to use something other than `print()` and `input()`.
- Documentation improvements.
- Test improvements.

### Removed

- `Orders.print_output` variable, `cli.py` now handles output.

## [1.0.1](https://github.com/alexdlaird/amazon-orders/compare/1.0.0...1.0.1) - 2024-01-17

### Added

- Auth flow now also checks session cookies in addition to parsing the page for signs of login.
- All fields to string representation
  of [`Order`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.order.Order), so they are not
  output on the CLI.
- `logout` command to CLI.
- Documentation improvements.
- Test improvements.

### Fixed

- Improvements to CLI, including error message cleanup on auth exceptions.
- [`Order.order_details_link`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.order.Order.order_details_link)
  is now properly populated even on the details page.
- `.gitattributes` to HTML files are now ignore by Linguist.

## [1.0.0](https://github.com/alexdlaird/amazon-orders/releases/tag/1.0.0) - 2024-01-16

- First stable release of `amazon-orders`.

#!/usr/bin/env python

__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import csv
import datetime
import io
import json
import logging
import os
import platform
import sys
import time
from typing import Any, Iterable, List, Optional

import click
from click.core import Context

from amazonorders import __version__, util
from amazonorders.balance import AmazonBalance
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.gift_card_balance import GiftCardBalance
from amazonorders.entity.order import Order
from amazonorders.entity.shipment_tracking import ShipmentTracking
from amazonorders.entity.transaction import Transaction
from amazonorders.exception import AmazonOrdersError, AmazonOrdersAuthError, AmazonOrdersAuthRedirectError
from amazonorders.orders import AmazonOrders
from amazonorders.session import AmazonSession, IODefault
from amazonorders.transactions import AmazonTransactions

logger = logging.getLogger("amazonorders")

banner_path = os.path.join(os.path.abspath(os.path.dirname(__file__)),
                           "banner.txt")
with open(banner_path) as f:
    banner = f.read()


class IOClick(IODefault):
    def echo(self,
             msg: str,
             fg: Optional[str] = None,
             **kwargs: Any) -> None:
        click.secho(msg, fg=fg)

    def prompt(self,
               msg: str,
               type: Optional[Any] = None,
               **kwargs: Any) -> Any:
        for choice in kwargs.get("choices", []):
            self.echo(choice, **kwargs)

        return click.prompt(f"--> {msg}", type=type)


@click.group()
@click.option("--username", help="An Amazon username.")
@click.option("--password", help="An Amazon password.")
@click.option("--debug", is_flag=True, default=False,
              help="Enable debugging and send output to "
                   "command line.")
@click.option("--config-path",
              help="The config path.")
@click.option("--max-auth-attempts",
              help="The max auth loop attempts to make (successes and failures), passing this overrides config value.")
@click.option("--output-dir",
              help="The directory where any output files should be produced, passing this overrides config value.")
@click.option("--domain",
              help="The Amazon domain to target (e.g. amazon.com, amazon.co.uk, amazon.com.au). "
                   "Defaults to amazon.com.")
@click.option("--format", "output_format", type=click.Choice(["text", "json", "csv"]), default="text",
              show_default=True,
              help="Output format. \"json\" and \"csv\" emit machine-readable output to stdout (and "
                   "suppress the banner and progress messages) for piping into other tools or "
                   "spreadsheets.")
@click.option("--csv-level", "csv_level", type=click.Choice(["order", "item"]), default="order",
              show_default=True,
              help="When --format is csv, emit either one row per Order (with all Items joined into a "
                   "single cell, separated by \";\") or one row per Item (keyed by the Item's ASIN). "
                   "Only applies to the history and order commands.")
@click.option("--output", "output_path",
              help="Write json/csv output to this UTF-8 encoded file instead of stdout. This bypasses the "
                   "console entirely, avoiding encoding corruption of accented characters (e.g. on Windows, "
                   "where shell redirection re-encodes stdout). Only applies when --format is json or csv.")
@click.pass_context
def amazon_orders_cli(ctx: Context,
                      **kwargs: Any) -> None:
    """
    amazon-orders is an unofficial library that provides a CLI (and Python API) for Amazon order history.

    This package works by parsing data from Amazon's consumer-facing website. A periodic build validates functionality
    to ensure its stability, but as Amazon provides no official API to use, this package may break at any time. Check
    for updates regularly to ensure you always have the latest stable release.

    This fork supports the English .com version of Amazon and the French amazon.fr version
    (target it with --domain amazon.fr).

    Documentation can be found at https://amazon-orders.readthedocs.io.
    """
    # Ensure stdout itself emits UTF-8 so the stdout path (and any shell redirection) does not get
    # re-encoded to the platform's ANSI/OEM code page, which mangles accented characters on Windows.
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            pass

    if ctx.invoked_subcommand != "version" and kwargs.get("output_format") not in ("json", "csv"):
        _print_banner()

    ctx.ensure_object(dict)
    for key, value in kwargs.items():
        if value:
            ctx.obj[key] = value

    if kwargs["debug"]:
        logger.setLevel(logging.DEBUG)
        logger.addHandler(logging.StreamHandler())

    data = {}
    if kwargs.get("output_dir"):
        data["output_dir"] = kwargs["output_dir"]
    if kwargs.get("max_auth_attempts"):
        data["max_auth_attempts"] = kwargs["max_auth_attempts"]
    if kwargs.get("domain"):
        data["domain"] = kwargs["domain"]
    ctx.obj["conf"] = AmazonOrdersConfig(config_path=kwargs.get("config_path"),
                                         data=data)

    username = kwargs.get("username")
    password = kwargs.get("password")

    amazon_session = AmazonSession(username,
                                   password,
                                   debug=kwargs["debug"],
                                   io=IOClick(),
                                   config=ctx.obj["conf"])

    ctx.obj["amazon_session"] = amazon_session


@amazon_orders_cli.command()
@click.pass_context
@click.option("--year", type=int, default=None,
              help="The year for which to get Order history. Defaults to the current year if no "
                   "time filter is specified.")
@click.option("--last-30-days", "last_30_days", is_flag=True, default=False,
              help="Get Order history for the last 30 days.")
@click.option("--last-3-months", "last_3_months", is_flag=True, default=False,
              help="Get Order history for the past 3 months.")
@click.option("--all-years", "all_years", is_flag=True, default=False,
              help="Get Order history for every year the account has, newest first (the years are "
                   "discovered from Amazon's time-period filter). Use with --full-details and "
                   "--format csv/json for a complete export. Cannot be combined with a time filter.")
@click.option("--start-index",
              help="The index of the Order from which to start fetching in the history.")
@click.option("--single-page", is_flag=True, default=False,
              help="Only one page should be fetched.")
@click.option("--full-details", is_flag=True, default=False,
              help="Get the full details for each Order in the history. "
                   "This will execute an additional request per Order.")
def history(ctx: Context,
            **kwargs: Any) -> None:
    """
    Get the Amazon Order history for a given time period.
    """
    amazon_session = ctx.obj["amazon_session"]

    try:
        _authenticate(amazon_session)

        year = kwargs["year"]
        last_30_days = kwargs["last_30_days"]
        last_3_months = kwargs["last_3_months"]
        all_years = kwargs["all_years"]
        start_index = kwargs["start_index"]
        single_page = kwargs["single_page"]
        full_details = kwargs["full_details"]

        if all_years and (year or last_30_days or last_3_months):
            ctx.fail("--all-years cannot be combined with --year, --last-30-days, or --last-3-months.")

        exclusive_flags = [bool(year), bool(last_3_months), bool(last_30_days)]
        if sum(exclusive_flags) > 1:
            ctx.fail("Only one of --last-30-days, --last-3-months, or --year may be used at a time.")

        output_format = ctx.obj.get("output_format", "text")
        csv_level = ctx.obj.get("csv_level", "order")

        config = ctx.obj["conf"]
        amazon_orders = AmazonOrders(amazon_session,
                                     config=config)

        # Determine the set of (year, time_filter) fetches to perform
        if all_years:
            years = amazon_orders.get_order_history_years()
            fetch_specs = [(y, None) for y in years]
            filter_description = f"all years ({years[-1]}-{years[0]})" if years else "all years"
        elif last_30_days:
            fetch_specs = [(None, "last30")]
            filter_description = "last 30 days"
        elif last_3_months:
            fetch_specs = [(None, "months-3")]
            filter_description = "past 3 months"
        else:
            if year is None:
                year = datetime.date.today().year
            fetch_specs = [(year, None)]
            filter_description = str(year)

        if output_format not in ("json", "csv"):
            optional_start_index = f", startIndex={start_index}, one page" if single_page else ", all pages"
            optional_full_details = ", with full details" if full_details else ""
            click.echo("""-----------------------------------------------------------------------
Order History for {filter_description}{optional_start_index}{optional_full_details}
-----------------------------------------------------------------------\n"""
                       .format(filter_description=filter_description,
                               optional_start_index=optional_start_index,
                               optional_full_details=optional_full_details))
            click.echo("Info: Fetching Order history, this might take a minute ...")

        start_time = time.time()
        total = 0
        collected = []
        for spec_year, spec_filter in fetch_specs:
            if all_years and output_format not in ("json", "csv"):
                click.echo(f"Info: Fetching {spec_year} ...")
            for o in amazon_orders.get_order_history(year=spec_year,
                                                     start_index=None if all_years else start_index,
                                                     full_details=full_details,
                                                     keep_paging=not single_page,
                                                     time_filter=spec_filter):
                if output_format in ("json", "csv"):
                    collected.append(o)
                else:
                    click.echo(f"{_order_output(o, config)}\n")
                total += 1
        end_time = time.time()

        if output_format == "json":
            _emit_machine_output(ctx, json.dumps([o.to_dict() for o in collected], indent=2, ensure_ascii=False))
        elif output_format == "csv":
            _emit_machine_output(ctx, _orders_to_csv(collected, csv_level), nl=False)
        else:
            click.echo(
                "... {total} Orders parsed in {time} seconds.\n".format(total=total,
                                                                        time=int(end_time - start_time)))
    except AmazonOrdersAuthRedirectError:
        _prompt_to_reauth_flow()
    except AmazonOrdersError as e:
        logger.debug("An error occurred.", exc_info=True)
        ctx.fail(str(e))


@amazon_orders_cli.command()
@click.pass_context
@click.argument("order_id")
def order(ctx: Context,
          order_id: str) -> None:
    """
    Get the full details for a given Amazon Order ID.
    """
    amazon_session = ctx.obj["amazon_session"]

    try:
        _authenticate(amazon_session)

        config = ctx.obj["conf"]
        amazon_orders = AmazonOrders(amazon_session,
                                     config=config)

        o = amazon_orders.get_order(order_id)

        output_format = ctx.obj.get("output_format", "text")
        if output_format == "json":
            _emit_machine_output(ctx, json.dumps(o.to_dict(), indent=2, ensure_ascii=False))
        elif output_format == "csv":
            _emit_machine_output(ctx, _orders_to_csv([o], ctx.obj.get("csv_level", "order")), nl=False)
        else:
            click.echo(f"{_order_output(o, config)}\n")
    except AmazonOrdersAuthRedirectError:
        _prompt_to_reauth_flow()
    except AmazonOrdersError as e:
        logger.debug("An error occurred.", exc_info=True)
        ctx.fail(str(e))


@amazon_orders_cli.command()
@click.pass_context
@click.argument("order_id")
@click.option("--location", is_flag=True, default=False,
              help="Also perform a live courier-location lookup (current GPS and stops remaining) for each "
                   "tracked Shipment. This makes an additional real-time request per Shipment.")
def track(ctx: Context,
          order_id: str,
          location: bool) -> None:
    """
    Get live parcel-tracking details for each Shipment in a given Amazon Order ID.
    """
    amazon_session = ctx.obj["amazon_session"]

    try:
        _authenticate(amazon_session)

        config = ctx.obj["conf"]
        amazon_orders = AmazonOrders(amazon_session,
                                     config=config)

        o = amazon_orders.get_order(order_id)

        output_format = ctx.obj.get("output_format", "text")

        trackings = []
        tracking_objects = []
        for shipment in o.shipments:
            if not shipment.tracking_link:
                continue

            tracking = amazon_orders.get_tracking(shipment)
            live_location = amazon_orders.get_tracking_location(tracking) if location else None

            if output_format == "json":
                entry = tracking.to_dict()
                if location:
                    entry["live_location"] = live_location
                trackings.append(entry)
            elif output_format == "csv":
                tracking_objects.append(tracking)
            else:
                click.echo(f"{_tracking_output(tracking, config)}\n")
                if location:
                    click.echo(f"  Live Location: {live_location}\n")

        if output_format == "json":
            _emit_machine_output(ctx, json.dumps(trackings, indent=2, ensure_ascii=False))
        elif output_format == "csv":
            _emit_machine_output(ctx, _trackings_to_csv(tracking_objects), nl=False)
        elif not trackings:
            click.echo("Info: No Shipments with tracking were found for this Order.\n")
    except AmazonOrdersAuthRedirectError:
        _prompt_to_reauth_flow()
    except AmazonOrdersError as e:
        logger.debug("An error occurred.", exc_info=True)
        ctx.fail(str(e))


@amazon_orders_cli.command()
@click.pass_context
@click.option("--days", default=365,
              help="The number of days of Transactions to get.")
def transactions(ctx: Context, **kwargs: Any):
    """
    Get Amazon Transaction history for a given number of days.
    """
    amazon_session = ctx.obj["amazon_session"]

    try:
        _authenticate(amazon_session)

        days = kwargs["days"]
        output_format = ctx.obj.get("output_format", "text")

        if output_format not in ("json", "csv"):
            click.echo(
                """-----------------------------------------------------------------------
Transaction History for {days} days
-----------------------------------------------------------------------\n""".format(days=days)
            )
            click.echo("Info: Fetching Transaction history, this might take a minute ...")

        config = ctx.obj["conf"]
        amazon_transactions = AmazonTransactions(amazon_session,
                                                 config=config)

        start_time = time.time()
        total = 0
        collected = []
        for t in amazon_transactions.get_transactions(days=days):
            if output_format in ("json", "csv"):
                collected.append(t)
            else:
                click.echo(f"{_transaction_output(t, config)}\n")
            total += 1
        end_time = time.time()

        if output_format == "json":
            _emit_machine_output(ctx, json.dumps([t.to_dict() for t in collected], indent=2, ensure_ascii=False))
        elif output_format == "csv":
            _emit_machine_output(ctx, _transactions_to_csv(collected), nl=False)
        else:
            click.echo(
                "... {total} Transactions parsed in {time} seconds.\n".format(total=total,
                                                                              time=int(end_time - start_time)))
    except AmazonOrdersAuthRedirectError:
        _prompt_to_reauth_flow()
    except AmazonOrdersError as e:
        logger.debug("An error occurred.", exc_info=True)
        ctx.fail(str(e))


@amazon_orders_cli.command()
@click.pass_context
def balance(ctx: Context) -> None:
    """
    Get the gift card balance of the Amazon account (the prepaid credit spent before the payment
    method on an Order).
    """
    amazon_session = ctx.obj["amazon_session"]

    try:
        _authenticate(amazon_session)

        amazon_balance = AmazonBalance(amazon_session,
                                       config=ctx.obj["conf"])

        b = amazon_balance.get_gift_card_balance()

        output_format = ctx.obj.get("output_format", "text")
        if output_format == "json":
            _emit_machine_output(ctx, json.dumps(b.to_dict(), indent=2, ensure_ascii=False))
        elif output_format == "csv":
            _emit_machine_output(ctx, _balance_to_csv(b), nl=False)
        else:
            click.echo(f"Gift Card Balance: {b.value_str}\n")
    except AmazonOrdersAuthRedirectError:
        _prompt_to_reauth_flow()
    except AmazonOrdersError as e:
        logger.debug("An error occurred.", exc_info=True)
        ctx.fail(str(e))


@amazon_orders_cli.command(short_help="Check if a persisted session exists.")
@click.pass_context
def check_session(ctx: Context) -> None:
    """
    Check if a persisted session exists, meaning commands can be called without needing to provide credentials.
    """
    amazon_session = ctx.obj["amazon_session"]
    if amazon_session.auth_cookies_stored():
        click.echo("Info: A persisted session exists.\n")
    else:
        click.echo("Info: No persisted session exists.\n")


@amazon_orders_cli.command()
@click.pass_context
def login(ctx: Context) -> None:
    """
    Login to establish an Amazon session and cookies.
    """
    amazon_session = ctx.obj["amazon_session"]

    if amazon_session.auth_cookies_stored():
        click.echo(
            "Info: A persisted session exists. Call the `logout` command first to change users.\n")
    else:
        _authenticate(amazon_session)

        click.echo("Info: Successfully logged in to Amazon, session persisted.\n")


@amazon_orders_cli.command()
@click.pass_context
def logout(ctx: Context) -> None:
    """
    Logout of existing Amazon sessions and clear cookies.
    """
    amazon_session = ctx.obj["amazon_session"]
    amazon_session.logout()

    click.echo("Info: Successfully logged out of Amazon.\n")


@amazon_orders_cli.command()
@click.pass_context
@click.argument("key")
@click.argument("value")
def update_config(ctx: Context,
                  key: str,
                  value: str) -> None:
    """
    Persist the given config value to the config file.
    """
    conf = ctx.obj["conf"]

    conf.update_config(key, util.to_type(value))

    click.echo(f"Info: Config \"{key}\" updated to \"{value}\".\n")


@amazon_orders_cli.command()
@click.pass_context
def version(ctx: Context) -> None:
    """
    Show the banner and package version.
    """
    click.echo(f"amazon-orders/{__version__} Python/{platform.python_version()}")
    ctx.exit(0)


def _print_banner() -> None:
    click.echo(banner.format(version=__version__))


def _emit_machine_output(ctx: Context,
                         payload: str,
                         nl: bool = True) -> None:
    """Emit machine-readable (json/csv) output. When ``--output`` is given, write the payload to that
    file as UTF-8 (bypassing the console, so accented characters survive); otherwise echo to stdout."""
    output_path = ctx.obj.get("output_path")
    if output_path:
        # newline="" disables platform newline translation so the file matches the payload exactly
        # (preserving the "\n" line endings the CSV writer emits, just as the stdout path does).
        with open(output_path, "w", encoding="utf-8", newline="") as f:
            f.write(payload)
        click.echo(f"Info: Output written to {output_path}\n")
    else:
        click.echo(payload, nl=nl)


def _authenticate(amazon_session: AmazonSession,
                  retries: int = 0) -> None:
    try:
        if amazon_session.auth_cookies_stored():
            if amazon_session.username or amazon_session.password:
                click.echo(
                    "Info: The given username and password are being ignored because a previous session still exists. "
                    "To reauthenticate, call the `logout` command first.\n")
        else:
            if not amazon_session.username:
                amazon_session.username = click.prompt("Username")
            if not amazon_session.password:
                amazon_session.password = click.prompt("Password", hide_input=True)
                click.echo("")

        amazon_session.login()
    except AmazonOrdersAuthError as e:
        if retries < amazon_session.config.max_auth_retries:
            if amazon_session.username:
                click.secho(str(f"{e}\n"), fg="red")
                click.echo(
                    f"Info: Authenticating '{amazon_session.username}' failed. If using 2FA, wait a minute before "
                    "retrying with a new OTP.\n")

            amazon_session.password = None

            _authenticate(amazon_session, retries=retries + 1)
        else:
            raise e


def _prompt_to_reauth_flow() -> None:
    click.echo("... Amazon redirected to login, which likely means the persisted session is stale. It was logged "
               "out, so try running the command again.\n")


def _order_output(o: Order,
                  config: AmazonOrdersConfig) -> str:
    order_str = """-----------------------------------------------------------------------
Order #{order_number}
-----------------------------------------------------------------------""".format(order_number=o.order_number)

    order_str += f"\n  Shipments: {o.shipments}"
    order_str += f"\n  Order Details Link: {o.order_details_link}"
    if o.grand_total:
        order_str += f"\n  Grand Total: {config.constants.format_currency(o.grand_total)}"
    order_str += f"\n  Order Placed Date: {o.order_placed_date}"
    if o.recipient:
        order_str += f"\n  {o.recipient}"
    else:
        order_str += "\n  Recipient: None"

    if o.payment_method:
        order_str += f"\n  Payment Method: {o.payment_method}"
    if o.payment_method_last_4:
        order_str += f"\n  Payment Method Last 4: {o.payment_method_last_4}"
    if o.subtotal:
        order_str += f"\n  Subtotal: {config.constants.format_currency(o.subtotal)}"
    if o.shipping_total:
        order_str += f"\n  Shipping Total: {config.constants.format_currency(o.shipping_total)}"
    if o.free_shipping:
        order_str += f"\n  Free Shipping: {config.constants.format_currency(o.free_shipping)}"
    if o.subscription_discount:
        order_str += f"\n  Subscription Discount: {config.constants.format_currency(o.subscription_discount)}"
    if o.total_before_tax:
        order_str += f"\n  Total Before Tax: {config.constants.format_currency(o.total_before_tax)}"
    if o.estimated_tax:
        order_str += f"\n  Estimated Tax: {config.constants.format_currency(o.estimated_tax)}"
    if o.refund_total:
        order_str += f"\n  Refund Total: {config.constants.format_currency(o.refund_total)}"

    order_str += "\n-----------------------------------------------------------------------"

    return order_str


def _tracking_output(t: ShipmentTracking,
                     config: AmazonOrdersConfig) -> str:
    tracking_str = """-----------------------------------------------------------------------
Tracking #{tracking_id}
-----------------------------------------------------------------------""".format(tracking_id=t.tracking_id)

    if t.status:
        tracking_str += f"\n  Status: {t.status}"
    if t.status_text:
        tracking_str += f"\n  Status Text: {t.status_text}"
    if t.delivery_promise:
        tracking_str += f"\n  Delivery Promise: {t.delivery_promise}"
    if t.stops_remaining_message:
        tracking_str += f"\n  Stops Remaining: {t.stops_remaining_message}"
    if t.percent_complete is not None:
        tracking_str += f"\n  Percent Complete: {t.percent_complete}"
    if t.carrier:
        tracking_str += f"\n  Carrier: {t.carrier}"
    if t.last_reached_milestone:
        tracking_str += f"\n  Last Reached Milestone: {t.last_reached_milestone}"
    if t.events:
        tracking_str += "\n  Events:"
        for e in t.events:
            location = f" ({e.location})" if e.location else ""
            tracking_str += f"\n    - {e.event_date or ''} {e.time or ''} {e.status}{location}".rstrip()

    tracking_str += "\n-----------------------------------------------------------------------"

    return tracking_str


def _transaction_output(t: Transaction,
                        config: AmazonOrdersConfig) -> str:
    transaction_str = f"Transaction: {t.completed_date}"
    transaction_str += f"\n  Order #{t.order_number}"
    if t.grand_total is not None:
        label = "Refund" if t.is_refund else "Grand Total"
        transaction_str += f"\n  {label}: {config.constants.format_currency(t.grand_total)}"
    if t.payment_method:
        transaction_str += f"\n  Payment Method: {t.payment_method}"
    if t.seller:
        transaction_str += f"\n  Seller: {t.seller}"
    transaction_str += f"\n  Order Details Link: {t.order_details_link}"

    return transaction_str


#: Columns emitted for the order-level CSV (one row per Order; all Items collapsed into the
#: ``items`` cell, separated by ";").
ORDER_CSV_FIELDS = [
    "index", "order_number", "order_placed_date", "cancelled",
    "grand_total", "grand_total_ttc", "subtotal", "shipping_total", "free_shipping",
    "total_before_tax", "estimated_tax", "gift_card", "gift_wrap", "import_fees_deposit",
    "promotion_applied", "coupon_savings", "reward_points", "subscription_discount",
    "multibuy_discount", "amazon_discount", "refund_total",
    "payment_method", "payment_method_last_4",
    "recipient_name", "recipient_address",
    "item_count", "items", "order_details_link",
]
#: Columns emitted for the item-level CSV (one row per Item, keyed by ASIN, with parent-Order context).
ITEM_CSV_FIELDS = [
    "asin", "title", "quantity", "price", "condition", "seller",
    "return_status", "return_eligible_date", "link", "image_link",
    "order_number", "order_placed_date", "order_grand_total",
]
TRANSACTION_CSV_FIELDS = [
    "completed_date", "order_number", "grand_total", "is_refund",
    "payment_method", "seller", "order_details_link",
]
TRACKING_CSV_FIELDS = [
    "order_id", "tracking_id", "status", "status_text", "delivery_promise",
    "carrier", "last_reached_milestone", "percent_complete", "stops_remaining_message", "events",
]
BALANCE_CSV_FIELDS = ["value", "currency", "value_str"]


def _csv_clean(value: Any) -> Any:
    """Normalize a value for a single CSV cell: ``None`` becomes empty, dates become ISO 8601, and
    whitespace (including embedded newlines, e.g. a multi-line recipient address) is collapsed."""
    if value is None:
        return ""
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    if isinstance(value, str):
        return " ".join(value.split())
    return value


def _item_summary(item: Any) -> str:
    qty = item.quantity or 1
    title = " ".join(item.title.split()) if item.title else ""
    summary = f"{qty}x {title}".strip()
    if item.asin:
        summary = f"{summary} ({item.asin})"
    return summary


def _order_csv_row(o: Order) -> dict:
    recipient = getattr(o, "recipient", None)
    return {
        "index": o.index,
        "order_number": o.order_number,
        "order_placed_date": o.order_placed_date,
        "cancelled": o.cancelled,
        "grand_total": o.grand_total,
        "grand_total_ttc": o.grand_total_ttc,
        "subtotal": o.subtotal,
        "shipping_total": o.shipping_total,
        "free_shipping": o.free_shipping,
        "total_before_tax": o.total_before_tax,
        "estimated_tax": o.estimated_tax,
        "gift_card": o.gift_card,
        "gift_wrap": o.gift_wrap,
        "import_fees_deposit": o.import_fees_deposit,
        "promotion_applied": o.promotion_applied,
        "coupon_savings": o.coupon_savings,
        "reward_points": o.reward_points,
        "subscription_discount": o.subscription_discount,
        "multibuy_discount": o.multibuy_discount,
        "amazon_discount": o.amazon_discount,
        "refund_total": o.refund_total,
        "payment_method": o.payment_method,
        "payment_method_last_4": o.payment_method_last_4,
        "recipient_name": recipient.name if recipient else None,
        "recipient_address": recipient.address if recipient else None,
        "item_count": len(o.items),
        "items": "; ".join(_item_summary(i) for i in o.items),
        "order_details_link": o.order_details_link,
    }


def _item_csv_row(item: Any, o: Order) -> dict:
    seller = getattr(item, "seller", None)
    return {
        "asin": item.asin,
        "title": item.title,
        "quantity": item.quantity,
        "price": item.price,
        "condition": item.condition,
        "seller": getattr(seller, "name", seller),
        "return_status": item.return_status,
        "return_eligible_date": item.return_eligible_date,
        "link": item.link,
        "image_link": item.image_link,
        "order_number": o.order_number,
        "order_placed_date": o.order_placed_date,
        "order_grand_total": o.grand_total,
    }


def _write_csv(fieldnames: List[str],
               rows: Iterable[dict]) -> str:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: _csv_clean(value) for key, value in row.items()})
    return output.getvalue()


def _orders_to_csv(orders: List[Order],
                   level: str) -> str:
    if level == "item":
        return _write_csv(ITEM_CSV_FIELDS,
                          (_item_csv_row(item, o) for o in orders for item in o.items))
    return _write_csv(ORDER_CSV_FIELDS, (_order_csv_row(o) for o in orders))


def _transactions_to_csv(transactions: List[Transaction]) -> str:
    rows = ({
        "completed_date": t.completed_date,
        "order_number": t.order_number,
        "grand_total": t.grand_total,
        "is_refund": t.is_refund,
        "payment_method": t.payment_method,
        "seller": getattr(t.seller, "name", t.seller),
        "order_details_link": t.order_details_link,
    } for t in transactions)
    return _write_csv(TRANSACTION_CSV_FIELDS, rows)


def _balance_to_csv(b: GiftCardBalance) -> str:
    return _write_csv(BALANCE_CSV_FIELDS,
                      [{"value": b.value, "currency": b.currency, "value_str": b.value_str}])


def _trackings_to_csv(trackings: List[ShipmentTracking]) -> str:
    def _row(t: ShipmentTracking) -> dict:
        events = "; ".join(
            " ".join(str(part) for part in [e.event_date or "", e.time or "", e.status,
                                            f"({e.location})" if e.location else ""] if part).strip()
            for e in (t.events or [])
        )
        return {
            "order_id": t.order_id,
            "tracking_id": t.tracking_id,
            "status": t.status,
            "status_text": t.status_text,
            "delivery_promise": t.delivery_promise,
            "carrier": t.carrier,
            "last_reached_milestone": t.last_reached_milestone,
            "percent_complete": t.percent_complete,
            "stops_remaining_message": t.stops_remaining_message,
            "events": events,
        }

    return _write_csv(TRACKING_CSV_FIELDS, (_row(t) for t in trackings))


if __name__ == "__main__":
    amazon_orders_cli(obj={})

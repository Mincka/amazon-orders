__copyright__ = "Copyright (c) 2024-2025 Alex Laird"
__license__ = "MIT"

import os

from bs4 import BeautifulSoup

from amazonorders.entity.shipment_tracking import ShipmentTracking
from tests.unittestcase import UnitTestCase


class TestShipmentTracking(UnitTestCase):
    def setUp(self):
        super().setUp()

        with open(os.path.join(self.RESOURCES_DIR, "orders", "ship-track-fr.html"),
                  "r",
                  encoding="utf-8") as f:
            self.parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

    def test_tracking_headline_fields(self):
        # WHEN
        tracking = ShipmentTracking(self.parsed, self.test_config)

        # THEN
        self.assertEqual(tracking.order_id, "403-1000001-1000001")
        self.assertEqual(tracking.shipment_id, "T3Ry8rf34")
        self.assertEqual(tracking.item_id, "okqpqqjullmvwo")
        self.assertEqual(tracking.tracking_id, "FR1234567890")
        self.assertEqual(tracking.status, "OUT_FOR_DELIVERY")
        self.assertEqual(tracking.status_text, "En cours de livraison")
        self.assertEqual(tracking.stops_remaining_message, "5 livraisons avant la vôtre.")
        self.assertEqual(tracking.percent_complete, 67)
        self.assertEqual(tracking.last_reached_milestone, "OUT_FOR_DELIVERY")
        self.assertEqual(tracking.destination_latitude, 48.856600)
        self.assertEqual(tracking.destination_longitude, 2.352200)
        self.assertEqual(tracking.carrier, "Livraison par Amazon")
        self.assertEqual(tracking.csrf_token, "hKl0DYLZpT2yFGOtZ4y/XxB4Q0Zh4UoV9ThxOSj+P0LlAAAAAGo/qM8AAAAB")

    def test_tracking_delivery_promise(self):
        # WHEN
        tracking = ShipmentTracking(self.parsed, self.test_config)

        # THEN
        self.assertIsNotNone(tracking.delivery_promise)
        self.assertTrue(tracking.delivery_promise.startswith("Arrive aujourd'hui"))
        self.assertIn("12:45 - 14:45", tracking.delivery_promise)
        # The &nbsp; from the page-state JSON should be normalized to a regular space.
        self.assertNotIn("\xa0", tracking.delivery_promise)
        self.assertNotIn("&nbsp;", tracking.delivery_promise)

    def test_tracking_milestones(self):
        # WHEN
        tracking = ShipmentTracking(self.parsed, self.test_config)

        # THEN
        self.assertEqual(len(tracking.milestones), 4)
        self.assertEqual([m.label for m in tracking.milestones],
                         ["Commandé", "Expédié", "En cours de livraison", "Livré"])
        self.assertEqual([m.reached for m in tracking.milestones], [True, True, True, False])
        self.assertEqual(tracking.milestones[3].percent_complete, 57)

    def test_tracking_events(self):
        # WHEN
        tracking = ShipmentTracking(self.parsed, self.test_config)

        # THEN
        self.assertEqual(len(tracking.events), 3)
        first = tracking.events[0]
        self.assertEqual(first.status, "En cours de livraison")
        self.assertEqual(first.location, "Paris, FR")
        self.assertEqual(first.time, "11:35")
        self.assertIsNotNone(first.event_date)
        self.assertEqual(first.event_date.month, 6)
        self.assertEqual(first.event_date.day, 27)
        # The final event has no time/location rendered.
        last = tracking.events[2]
        self.assertEqual(last.status, "Le colis a quitté les locaux de l'expéditeur")
        self.assertIsNone(last.time)
        self.assertIsNone(last.location)

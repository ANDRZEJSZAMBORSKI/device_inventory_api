
from django.test import TestCase
from django.utils import timezone

from inventory.models import (
    DeviceHistory,
    Device,
    Employee,
    EventType,
)

from tests.factory_boy_factories import (
    DeviceFactory as DeviceFactoryBoy,
    EmployeeFactory as EmployeeFactoryBoy,
    DeviceHistoryFactory as DeviceHistoryFactoryBoy,
)


class TestDeviceHistoryFactoryBoy(TestCase):

    def test_create_device_history(self):
        history = DeviceHistoryFactoryBoy.create()

        self.assertIsInstance(history, DeviceHistory)
        self.assertIsNotNone(history.pk)
        self.assertIsInstance(history.device, Device)
        self.assertIsInstance(history.actor, Employee)
        self.assertEqual(history.event_type, EventType.ADD_NEW_DEVICE)
        self.assertEqual(history.description, "Description")
        self.assertEqual(history.details, {})
        self.assertIsNotNone(history.created_at)

    def test_create_with_valid_data(self):
        device = DeviceFactoryBoy.create()
        actor = EmployeeFactoryBoy.create()

        details = {
            "source": "test",
            "previous_value": "offline",
            "new_value": "online",
        }

        history = DeviceHistoryFactoryBoy.create(
            device=device,
            actor=actor,
            event_type=EventType.SET_ONLINE,
            description="Device status changed",
            details=details,
        )

        self.assertEqual(history.device, device)
        self.assertEqual(history.actor, actor)
        self.assertEqual(history.event_type, EventType.SET_ONLINE)
        self.assertEqual(history.description, "Device status changed")
        self.assertEqual(history.details, details)

    def test_create_with_every_valid_event_type(self):
        device = DeviceFactoryBoy.create()
        actor = EmployeeFactoryBoy.create()

        for event_type in EventType.values:
            with self.subTest(event_type=event_type):
                history = DeviceHistoryFactoryBoy.create(
                    device=device,
                    actor=actor,
                    event_type=event_type,
                )

                self.assertEqual(history.event_type, event_type)

    def test_invalid_event_type_uses_default(self):
        invalid_values = [
            None,
            "",
            "invalid_event",
            "ADD_NEW_DEVICE",
            123,
            [],
            {},
        ]

        for event_type in invalid_values:
            with self.subTest(event_type=event_type):
                history = DeviceHistoryFactoryBoy.create(
                    event_type=event_type
                )

                self.assertEqual(
                    history.event_type,
                    EventType.ADD_NEW_DEVICE,
                )

    def test_missing_event_type_uses_default(self):
        history = DeviceHistoryFactoryBoy.create()

        self.assertEqual(history.event_type, EventType.ADD_NEW_DEVICE)

    def test_none_device_creates_device(self):
        history = DeviceHistoryFactoryBoy.create(device=None)

        self.assertIsInstance(history.device, Device)
        self.assertIsNotNone(history.device_id)

    def test_missing_device_creates_device(self):
        history = DeviceHistoryFactoryBoy.create()

        self.assertIsInstance(history.device, Device)

    def test_invalid_device_creates_device(self):
        invalid_device = EmployeeFactoryBoy.create()

        history = DeviceHistoryFactoryBoy.create(
            device=invalid_device
        )

        self.assertIsInstance(history.device, Device)
        self.assertNotEqual(history.device_id, invalid_device.pk)

    def test_none_actor_creates_employee(self):
        history = DeviceHistoryFactoryBoy.create(actor=None)

        self.assertIsInstance(history.actor, Employee)
        self.assertIsNotNone(history.actor_id)

    def test_missing_actor_creates_employee(self):
        history = DeviceHistoryFactoryBoy.create()

        self.assertIsInstance(history.actor, Employee)

    def test_invalid_actor_creates_employee(self):
        invalid_actor = DeviceFactoryBoy.create()

        history = DeviceHistoryFactoryBoy.create(
            actor=invalid_actor
        )

        self.assertIsInstance(history.actor, Employee)
        self.assertNotEqual(history.actor_id, invalid_actor.pk)

    def test_valid_description_is_preserved(self):
        description = "Firmware update started"

        history = DeviceHistoryFactoryBoy.create(
            description=description
        )

        self.assertEqual(history.description, description)

    def test_description_is_stripped(self):
        history = DeviceHistoryFactoryBoy.create(
            description="  Firmware update started  "
        )

        self.assertEqual(
            history.description,
            "Firmware update started",
        )

    def test_invalid_description_uses_default(self):
        invalid_values = [
            None,
            "",
            "   ",
            123,
            [],
            {},
        ]

        for description in invalid_values:
            with self.subTest(description=description):
                history = DeviceHistoryFactoryBoy.create(
                    description=description
                )

                self.assertEqual(
                    history.description,
                    "Description",
                )

    def test_missing_description_uses_default(self):
        history = DeviceHistoryFactoryBoy.create()

        self.assertEqual(history.description, "Description")

    def test_description_with_max_length_is_preserved(self):
        description = "A" * 1000

        history = DeviceHistoryFactoryBoy.create(
            description=description
        )

        self.assertEqual(history.description, description)
        self.assertEqual(len(history.description), 1000)

    def test_description_exceeding_max_length_uses_default(self):
        history = DeviceHistoryFactoryBoy.create(
            description="A" * 1001
        )

        self.assertEqual(history.description, "Description")

    def test_valid_details_are_preserved(self):
        details = {
            "old_status": "offline",
            "new_status": "online",
            "changed_by": "admin",
            "metadata": {
                "source": "test",
                "version": 1,
            },
        }

        history = DeviceHistoryFactoryBoy.create(
            details=details
        )

        self.assertEqual(history.details, details)

    def test_empty_details_are_preserved(self):
        history = DeviceHistoryFactoryBoy.create(details={})

        self.assertEqual(history.details, {})

    def test_invalid_details_use_default(self):
        invalid_values = [
            None,
            [],
            (),
            "invalid",
            123,
            True,
        ]

        for details in invalid_values:
            with self.subTest(details=details):
                history = DeviceHistoryFactoryBoy.create(
                    details=details
                )

                self.assertEqual(history.details, {})

    def test_missing_details_uses_default(self):
        history = DeviceHistoryFactoryBoy.create()

        self.assertEqual(history.details, {})

    def test_created_at_is_set_automatically(self):
        before_creation = timezone.now()

        history = DeviceHistoryFactoryBoy.create()

        after_creation = timezone.now()

        self.assertGreaterEqual(
            history.created_at,
            before_creation,
        )
        self.assertLessEqual(
            history.created_at,
            after_creation,
        )

    def test_created_record_exists_in_database(self):
        history = DeviceHistoryFactoryBoy.create()

        self.assertTrue(
            DeviceHistory.objects.filter(pk=history.pk).exists()
        )

    def test_create_batch(self):
        histories = DeviceHistoryFactoryBoy.create_batch(5)

        self.assertEqual(len(histories), 5)

        for history in histories:
            with self.subTest(history=history.pk):
                self.assertIsInstance(history, DeviceHistory)
                self.assertIsNotNone(history.pk)
                self.assertIsInstance(history.device, Device)
                self.assertIsInstance(history.actor, Employee)
                self.assertEqual(
                    history.event_type,
                    EventType.ADD_NEW_DEVICE,
                )
                self.assertEqual(history.description, "Description")
                self.assertEqual(history.details, {})

        self.assertEqual(
            DeviceHistory.objects.filter(
                pk__in=[history.pk for history in histories]
            ).count(),
            5,
        )

    def test_create_batch_with_overrides(self):
        device = DeviceFactoryBoy.create()
        actor = EmployeeFactoryBoy.create()

        histories = DeviceHistoryFactoryBoy.create_batch(
            3,
            device=device,
            actor=actor,
            event_type=EventType.SET_OFFLINE,
            description="Device went offline",
            details={"source": "batch"},
        )

        self.assertEqual(len(histories), 3)

        for history in histories:
            with self.subTest(history=history.pk):
                self.assertEqual(history.device, device)
                self.assertEqual(history.actor, actor)
                self.assertEqual(
                    history.event_type,
                    EventType.SET_OFFLINE,
                )
                self.assertEqual(
                    history.description,
                    "Device went offline",
                )
                self.assertEqual(
                    history.details,
                    {"source": "batch"},
                )

    def test_create_batch_with_different_devices(self):
        devices = [
            DeviceFactoryBoy.create()
            for _ in range(3)
        ]

        histories = [
            DeviceHistoryFactoryBoy.create(device=device)
            for device in devices
        ]

        self.assertEqual(len(histories), 3)

        self.assertEqual(
            {history.device_id for history in histories},
            {device.pk for device in devices},
        )

    def test_multiple_history_records_can_use_same_device(self):
        device = DeviceFactoryBoy.create()
        actor = EmployeeFactoryBoy.create()

        histories = [
            DeviceHistoryFactoryBoy.create(
                device=device,
                actor=actor,
                event_type=event_type,
            )
            for event_type in EventType.values
        ]

        self.assertEqual(len(histories), len(EventType.values))

        self.assertTrue(
            all(history.device_id == device.pk for history in histories)
        )
        self.assertTrue(
            all(history.actor_id == actor.pk for history in histories)
        )

        self.assertEqual(
            DeviceHistory.objects.filter(device=device).count(),
            len(EventType.values),
        )

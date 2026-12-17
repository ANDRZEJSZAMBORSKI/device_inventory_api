from datetime import datetime
from unittest.mock import patch

from django.db import IntegrityError, connection
from django.test import TestCase
from django.utils import timezone

from inventory.models import (
    Device,
    DeviceCounter,
    DeviceStatus,
    Manufacturer,
    Category,
)

from tests.factory_boy_factories import (
    DeviceFactory,
    ManufacturerFactory,
    CategoryFactory,
)


class TestDeviceFactoryBoy(TestCase):

    def test_create_device(self):
        device = DeviceFactory.create()

        self.assertIsInstance(device, Device)
        self.assertIsNotNone(device.pk)
        self.assertTrue(device.device_id.startswith("device-"))
        self.assertIsInstance(device.manufacturer, Manufacturer)
        self.assertIsInstance(device.category, Category)

    def test_create_device_with_default_values(self):
        device = DeviceFactory.create()

        self.assertEqual(device.firmware_version, "1.0.0")
        self.assertEqual(device.state, DeviceStatus.OFFLINE)
        self.assertIsNone(device.last_seen_at)

    def test_create_device_with_existing_manufacturer(self):
        manufacturer = ManufacturerFactory.create()

        device = DeviceFactory.create(manufacturer=manufacturer)

        self.assertEqual(device.manufacturer, manufacturer)
        self.assertEqual(
            Manufacturer.objects.filter(pk=manufacturer.pk).count(),
            1,
        )

    def test_create_device_with_existing_category(self):
        category = CategoryFactory.create()

        device = DeviceFactory.create(category=category)

        self.assertEqual(device.category, category)
        self.assertEqual(
            Category.objects.filter(pk=category.pk).count(),
            1,
        )

    def test_create_device_with_both_existing_foreign_keys(self):
        manufacturer = ManufacturerFactory.create()
        category = CategoryFactory.create()

        device = DeviceFactory.create(
            manufacturer=manufacturer,
            category=category,
        )

        self.assertEqual(device.manufacturer, manufacturer)
        self.assertEqual(device.category, category)

    def test_create_device_with_none_manufacturer(self):
        device = DeviceFactory.create(manufacturer=None)

        self.assertIsInstance(device.manufacturer, Manufacturer)

    def test_create_device_with_none_category(self):
        device = DeviceFactory.create(category=None)

        self.assertIsInstance(device.category, Category)

    def test_create_device_with_wrong_manufacturer_type(self):
        device = DeviceFactory.create(manufacturer="invalid")

        self.assertIsInstance(device.manufacturer, Manufacturer)

    def test_create_device_with_wrong_category_type(self):
        device = DeviceFactory.create(category="invalid")

        self.assertIsInstance(device.category, Category)

    def test_create_device_with_all_valid_states(self):
        for state in DeviceStatus.values:
            with self.subTest(state=state):
                device = DeviceFactory.create(state=state)

                self.assertEqual(device.state, state)

    def test_invalid_state_becomes_offline(self):
        invalid_states = [
            None,
            "",
            "invalid",
            "ONLINE",
            123,
            [],
            {},
        ]

        for state in invalid_states:
            with self.subTest(state=state):
                device = DeviceFactory.create(state=state)

                self.assertEqual(device.state, DeviceStatus.OFFLINE)

    def test_default_firmware_version(self):
        device = DeviceFactory.create()

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_invalid_firmware_version_becomes_default(self):
        invalid_versions = [
            None,
            "",
            " ",
            "          ",
            "12345678901",
            123,
            [],
            {},
        ]

        for firmware_version in invalid_versions:
            with self.subTest(firmware_version=firmware_version):
                device = DeviceFactory.create(
                    firmware_version=firmware_version,
                )

                self.assertEqual(device.firmware_version, "1.0.0")

    def test_valid_firmware_version_is_preserved(self):
        valid_versions = [
            "1",
            "1.0",
            "1.0.0",
            "1234567890",
            " 1.2.3 ",
        ]

        for firmware_version in valid_versions:
            with self.subTest(firmware_version=firmware_version):
                device = DeviceFactory.create(
                    firmware_version=firmware_version,
                )

                self.assertEqual(
                    device.firmware_version,
                    firmware_version.strip(),
                )

    def test_last_seen_at_defaults_to_none(self):
        device = DeviceFactory.create()

        self.assertIsNone(device.last_seen_at)

    def test_last_seen_at_explicit_none(self):
        device = DeviceFactory.create(last_seen_at=None)

        self.assertIsNone(device.last_seen_at)

    def test_last_seen_at_valid_datetime_is_preserved(self):
        value = timezone.now()

        device = DeviceFactory.create(last_seen_at=value)

        self.assertEqual(device.last_seen_at, value)

    def test_invalid_last_seen_at_becomes_datetime(self):
        invalid_values = [
            "not-a-date",
            123,
            [],
            {},
            object(),
        ]

        for value in invalid_values:
            with self.subTest(value=type(value).__name__):
                before = timezone.now()

                device = DeviceFactory.create(last_seen_at=value)

                after = timezone.now()

                self.assertIsInstance(device.last_seen_at, datetime)
                self.assertLessEqual(before, device.last_seen_at)
                self.assertLessEqual(device.last_seen_at, after)

    def test_device_is_saved_in_database(self):
        device = DeviceFactory.create()

        self.assertTrue(
            Device.objects.filter(pk=device.pk).exists()
        )

    def test_device_counter_exists(self):
        self.assertTrue(
            DeviceCounter.objects.filter(pk=1).exists()
        )

    def test_device_counter_initial_value(self):
        counter = DeviceCounter.objects.get(pk=1)

        self.assertGreaterEqual(counter.next_value, 0)

    def test_device_id_is_unique(self):
        first = DeviceFactory.create()
        second = DeviceFactory.create()

        self.assertNotEqual(first.device_id, second.device_id)

    def test_device_id_is_generated_by_model(self):
        device = DeviceFactory.create()

        self.assertTrue(device.device_id.startswith("device-"))
        self.assertEqual(device.device_id, device.pk)

    def test_factory_create_batch(self):
        devices = DeviceFactory.create_batch(5)

        self.assertEqual(len(devices), 5)
        self.assertEqual(
            len({device.device_id for device in devices}),
            5,
        )
        self.assertEqual(Device.objects.count(), 5)

    def test_factory_create_batch_with_shared_foreign_keys(self):
        manufacturer = ManufacturerFactory.create()
        category = CategoryFactory.create()

        devices = DeviceFactory.create_batch(
            5,
            manufacturer=manufacturer,
            category=category,
        )

        self.assertEqual(len(devices), 5)

        self.assertTrue(
            all(device.manufacturer == manufacturer for device in devices)
        )
        self.assertTrue(
            all(device.category == category for device in devices)
        )

    def test_factory_create_batch_increments_device_counter(self):
        before = DeviceCounter.objects.get(pk=1).next_value

        DeviceFactory.create_batch(5)

        after = DeviceCounter.objects.get(pk=1).next_value

        if connection.vendor == "postgresql":
            self.assertEqual(after, before + 5)
        else:
            self.assertEqual(after, before)

    def test_factory_retries_after_integrity_error(self):
        real_create = Device.objects.create
        call_count = 0

        def create_with_retry(*args, **kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 1:
                raise IntegrityError("Simulated integrity error")

            return real_create(*args, **kwargs)

        with patch.object(
            Device.objects,
            "create",
            side_effect=create_with_retry,
        ) as mocked_create:
            device = DeviceFactory.create()

        self.assertIsInstance(device, Device)
        self.assertIsNotNone(device.pk)
        self.assertEqual(mocked_create.call_count, 2)

    def test_factory_recreates_foreign_keys_after_integrity_error(self):
        manufacturer_count_before = Manufacturer.objects.count()
        category_count_before = Category.objects.count()

        real_create = Device.objects.create
        call_count = 0

        def create_with_retry(*args, **kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 1:
                raise IntegrityError("Simulated integrity error")

            return real_create(*args, **kwargs)

        with patch.object(
            Device.objects,
            "create",
            side_effect=create_with_retry,
        ):
            device = DeviceFactory.create()

        self.assertIsInstance(device, Device)
        self.assertIsNotNone(device.pk)

        self.assertEqual(
            Manufacturer.objects.count(),
            manufacturer_count_before + 2,
        )
        self.assertEqual(
            Category.objects.count(),
            category_count_before + 2,
        )

    def test_factory_preserves_valid_state(self):
        for state in DeviceStatus.values:
            with self.subTest(state=state):
                device = DeviceFactory.create(state=state)
                device.refresh_from_db()

                self.assertEqual(device.state, state)

    def test_factory_preserves_valid_firmware_version(self):
        firmware_versions = [
            "1",
            "2.0",
            "3.1.5",
            "1234567890",
        ]

        for firmware_version in firmware_versions:
            with self.subTest(firmware_version=firmware_version):
                device = DeviceFactory.create(
                    firmware_version=firmware_version,
                )
                device.refresh_from_db()

                self.assertEqual(
                    device.firmware_version,
                    firmware_version,
                )

    def test_factory_preserves_manufacturer_and_category(self):
        manufacturer = ManufacturerFactory.create()
        category = CategoryFactory.create()

        device = DeviceFactory.create(
            manufacturer=manufacturer,
            category=category,
        )
        device.refresh_from_db()

        self.assertEqual(device.manufacturer_id, manufacturer.pk)
        self.assertEqual(device.category_id, category.pk)

    def test_factory_create_batch_generates_unique_ids(self):
        for batch_size in [1, 2, 5, 10]:
            with self.subTest(batch_size=batch_size):
                count_before = Device.objects.count()

                devices = DeviceFactory.create_batch(batch_size)

                device_ids = [device.device_id for device in devices]

                self.assertEqual(len(devices), batch_size)
                self.assertEqual(len(set(device_ids)), batch_size)
                self.assertEqual(
                    Device.objects.count(),
                    count_before + batch_size,
                )

    def test_factory_create_batch_preserves_individual_values(self):
        devices = DeviceFactory.create_batch(
            3,
            state=DeviceStatus.ONLINE,
            firmware_version="2.0.0",
        )

        self.assertTrue(
            all(device.state == DeviceStatus.ONLINE for device in devices)
        )
        self.assertTrue(
            all(device.firmware_version == "2.0.0" for device in devices)
        )

    def test_create_batch_zero_raises_error(self):
        with self.assertRaises((ValueError, AssertionError)):
            DeviceFactory.create_batch(0)
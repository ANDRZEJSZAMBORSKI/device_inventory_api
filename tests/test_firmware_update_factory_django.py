
from datetime import datetime, timedelta
import unicodedata

from django.test import TestCase
from django.utils import timezone

from inventory.models import (
    Device,
    FirmwareUpdate,
    FirmwareUpdateStatus,
)
from tests.factory_boy_factories import (
    DeviceFactory as DeviceFactoryBoy,
    FirmwareUpdateFactory as FirmwareUpdateFactoryBoy,
)


class TestFirmwareUpdateFactoryBoy(TestCase):

    def test_create_returns_saved_instance(self):
        firmware_update = FirmwareUpdateFactoryBoy.create()

        self.assertIsInstance(firmware_update, FirmwareUpdate)
        self.assertIsNotNone(firmware_update.pk)
        self.assertTrue(
            FirmwareUpdate.objects.filter(pk=firmware_update.pk).exists()
        )

    def test_create_with_device_none(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(device=None)

        self.assertIsInstance(firmware_update.device, Device)

    def test_create_with_invalid_device(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(device="invalid")

        self.assertIsInstance(firmware_update.device, Device)

    def test_create_uses_device_firmware_version(self):
        device = DeviceFactoryBoy.create()

        firmware_update = FirmwareUpdateFactoryBoy.create(
            device=device,
            current_version="Incorrect",
        )

        self.assertEqual(
            firmware_update.current_version,
            device.firmware_version,
        )

    def test_create_preserves_valid_target_version(self):
        device = DeviceFactoryBoy.create()
        target_version = FirmwareUpdateFactoryBoy.get_next_version(
            device.firmware_version
        )

        firmware_update = FirmwareUpdateFactoryBoy.create(
            device=device,
            target_version=target_version,
        )

        self.assertEqual(firmware_update.target_version, target_version)

    def test_create_strips_target_version(self):
        device = DeviceFactoryBoy.create()
        target_version = FirmwareUpdateFactoryBoy.get_next_version(
            device.firmware_version
        )

        firmware_update = FirmwareUpdateFactoryBoy.create(
            device=device,
            target_version=f"  {target_version}  ",
        )

        self.assertEqual(firmware_update.target_version, target_version)

    def test_create_replaces_invalid_target_version(self):
        invalid_values = [
            None,
            "",
            "   ",
            "x" * 11,
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                device = DeviceFactoryBoy.create()

                firmware_update = FirmwareUpdateFactoryBoy.create(
                    device=device,
                    target_version=value,
                )

                self.assertNotEqual(
                    firmware_update.target_version,
                    device.firmware_version,
                )
                self.assertGreater(
                    len(firmware_update.target_version),
                    0,
                )
                self.assertLessEqual(
                    len(firmware_update.target_version),
                    10,
                )

    def test_create_replaces_target_version_equal_to_current(self):
        device = DeviceFactoryBoy.create()

        firmware_update = FirmwareUpdateFactoryBoy.create(
            device=device,
            target_version=device.firmware_version,
        )

        self.assertNotEqual(
            firmware_update.target_version,
            firmware_update.current_version,
        )

    def test_get_next_version_returns_different_version(self):
        current_version = "1.0.0"

        target_version = FirmwareUpdateFactoryBoy.get_next_version(
            current_version
        )

        self.assertNotEqual(target_version, current_version)
        self.assertEqual(target_version[:-1], current_version[:-1])

    def test_get_next_version_returns_letter_or_number(self):
        target_version = FirmwareUpdateFactoryBoy.get_next_version("1.0.A")

        category = unicodedata.category(target_version[-1])

        self.assertTrue(
            category.startswith("L") or category.startswith("N")
        )

    def test_get_next_version_does_not_return_normalized_equivalent(self):
        from core.normalization import normalize_text_re

        current_version = "1.0.A"

        target_version = FirmwareUpdateFactoryBoy.get_next_version(
            current_version
        )

        self.assertNotEqual(
            normalize_text_re(current_version),
            normalize_text_re(target_version),
        )

    def test_default_status_is_pending(self):
        firmware_update = FirmwareUpdateFactoryBoy.create()

        self.assertEqual(
            firmware_update.status,
            FirmwareUpdateStatus.PENDING,
        )

    def test_invalid_status_becomes_pending(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(
            status="invalid",
        )

        self.assertEqual(
            firmware_update.status,
            FirmwareUpdateStatus.PENDING,
        )

    def test_none_status_becomes_pending(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(status=None)

        self.assertEqual(
            firmware_update.status,
            FirmwareUpdateStatus.PENDING,
        )

    def test_pending_status_has_no_timestamps(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.PENDING,
        )

        self.assertIsNone(firmware_update.started_at)
        self.assertIsNone(firmware_update.completed_at)

    def test_pending_status_clears_supplied_timestamps(self):
        now = timezone.now()

        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.PENDING,
            started_at=now,
            completed_at=now + timedelta(minutes=5),
        )

        self.assertIsNone(firmware_update.started_at)
        self.assertIsNone(firmware_update.completed_at)

    def test_in_progress_status_has_started_at(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.IN_PROGRESS,
        )

        self.assertIsNotNone(firmware_update.started_at)
        self.assertTrue(timezone.is_aware(firmware_update.started_at))

    def test_in_progress_status_clears_completed_at(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.IN_PROGRESS,
            completed_at=timezone.now(),
        )

        self.assertIsNone(firmware_update.completed_at)

    def test_terminal_statuses_have_both_timestamps(self):
        statuses = [
                    FirmwareUpdateStatus.COMPLETED,
                    FirmwareUpdateStatus.FAILED,
                ]

        for status in statuses:
            with self.subTest(status=status):
                firmware_update = FirmwareUpdateFactoryBoy.create(
                    status=status,
                )

                self.assertIsNotNone(firmware_update.started_at)
                self.assertIsNotNone(firmware_update.completed_at)
                self.assertGreaterEqual(
                    firmware_update.completed_at,
                    firmware_update.started_at,
                )

    def test_cancelled_status_without_started_at(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.CANCELLED,
            started_at=None,
        )

        self.assertIsNone(firmware_update.started_at)
        self.assertIsNotNone(firmware_update.completed_at)

    def test_cancelled_status_with_started_at(self):
        started_at = timezone.now()

        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.CANCELLED,
            started_at=started_at,
        )

        self.assertIsNotNone(firmware_update.started_at)
        self.assertIsNotNone(firmware_update.completed_at)
        self.assertGreaterEqual(
            firmware_update.completed_at,
            firmware_update.started_at,
        )

    def test_existing_in_progress_update_causes_pending_fallback(self):
        device = DeviceFactoryBoy.create()

        first_update = FirmwareUpdateFactoryBoy.create(
            device=device,
            status=FirmwareUpdateStatus.IN_PROGRESS,
        )

        second_update = FirmwareUpdateFactoryBoy.create(
            device=device,
            status=FirmwareUpdateStatus.IN_PROGRESS,
        )

        self.assertEqual(
            first_update.status,
            FirmwareUpdateStatus.IN_PROGRESS,
        )
        self.assertEqual(
            second_update.status,
            FirmwareUpdateStatus.PENDING,
        )

    def test_naive_started_at_becomes_aware(self):
        started_at = datetime(2026, 1, 1, 10, 0, 0)

        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.IN_PROGRESS,
            started_at=started_at,
        )

        self.assertTrue(timezone.is_aware(firmware_update.started_at))

    def test_naive_completed_at_becomes_aware(self):
        started_at = timezone.now()
        completed_at = datetime(2026, 1, 2, 10, 0, 0)

        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.COMPLETED,
            started_at=started_at,
            completed_at=completed_at,
        )

        self.assertTrue(timezone.is_aware(firmware_update.completed_at))

    def test_completed_at_before_started_at_is_corrected(self):
        started_at = timezone.now()
        completed_at = started_at - timedelta(days=1)

        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.COMPLETED,
            started_at=started_at,
            completed_at=completed_at,
        )

        self.assertGreaterEqual(
            firmware_update.completed_at,
            firmware_update.started_at,
        )

    def test_invalid_started_at_is_replaced(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.IN_PROGRESS,
            started_at="invalid",
        )

        self.assertIsNotNone(firmware_update.started_at)
        self.assertTrue(timezone.is_aware(firmware_update.started_at))

    def test_invalid_completed_at_is_replaced(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.COMPLETED,
            completed_at="invalid",
        )

        self.assertIsNotNone(firmware_update.completed_at)
        self.assertTrue(timezone.is_aware(firmware_update.completed_at))
        self.assertGreaterEqual(
            firmware_update.completed_at,
            firmware_update.started_at,
        )

    def test_failed_status_has_default_error_message(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.FAILED,
        )

        self.assertEqual(firmware_update.error_message, "Error")

    def test_failed_status_preserves_valid_error_message(self):
        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.FAILED,
            error_message="  Firmware installation failed  ",
        )

        self.assertEqual(
            firmware_update.error_message,
            "Firmware installation failed",
        )

    def test_failed_status_replaces_invalid_error_message(self):
        invalid_values = [
            None,
            "",
            "   ",
            "x" * 1001,
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                firmware_update = FirmwareUpdateFactoryBoy.create(
                    status=FirmwareUpdateStatus.FAILED,
                    error_message=value,
                )

                self.assertEqual(
                    firmware_update.error_message,
                    "Error",
                )

    def test_failed_status_accepts_maximum_error_message_length(self):
        error_message = "x" * 1000

        firmware_update = FirmwareUpdateFactoryBoy.create(
            status=FirmwareUpdateStatus.FAILED,
            error_message=error_message,
        )

        self.assertEqual(
            firmware_update.error_message,
            error_message,
        )

    def test_non_failed_status_clears_error_message(self):
        statuses = [
            FirmwareUpdateStatus.PENDING,
            FirmwareUpdateStatus.IN_PROGRESS,
            FirmwareUpdateStatus.COMPLETED,
            FirmwareUpdateStatus.CANCELLED,
        ]

        for status in statuses:
            with self.subTest(status=status):
                firmware_update = FirmwareUpdateFactoryBoy.create(
                    status=status,
                    error_message="Some error",
                )

                self.assertEqual(firmware_update.error_message, "")

    def test_create_batch_creates_requested_number_of_records(self):
        firmware_updates = FirmwareUpdateFactoryBoy.create_batch(3)

        self.assertEqual(len(firmware_updates), 3)
        self.assertEqual(
            FirmwareUpdate.objects.count(),
            3,
        )

    def test_create_batch_zero_raises_error(self):
        with self.assertRaises((ValueError, AssertionError)):
            FirmwareUpdateFactoryBoy.create_batch(0)

    def test_create_batch_one_creates_one_record(self):
        firmware_updates = FirmwareUpdateFactoryBoy.create_batch(1)

        self.assertEqual(len(firmware_updates), 1)
        self.assertIsNotNone(firmware_updates[0].pk)

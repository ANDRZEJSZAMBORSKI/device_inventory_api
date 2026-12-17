
from datetime import datetime, timedelta

from django.test import TestCase
from django.utils import timezone

from inventory.models import (
    Device,
    Employee,
    Maintenance,
    MaintenanceType,
    MaintenanceStatus,
)

from tests.factory_boy_factories import MaintenanceFactory


class TestMaintenanceFactoryBoy(TestCase):

    # Creation

    def test_create_maintenance(self):
        maintenance = MaintenanceFactory.create()

        self.assertIsInstance(maintenance, Maintenance)
        self.assertIsNotNone(maintenance.pk)
        self.assertIsInstance(maintenance.device, Device)
        self.assertIsInstance(maintenance.reported_by, Employee)
        self.assertIsInstance(maintenance.assigned_to, Employee)

    def test_default_values(self):
        maintenance = MaintenanceFactory.create()

        self.assertEqual(
            maintenance.maintenance_type,
            MaintenanceType.DIAGNOSTICS,
        )
        self.assertEqual(
            maintenance.status,
            MaintenanceStatus.PENDING,
        )
        self.assertIsNone(maintenance.started_at)
        self.assertIsNone(maintenance.completed_at)
        self.assertEqual(maintenance.description, "")
        self.assertEqual(maintenance.resolution, "")

    def test_reported_at_is_generated(self):
        before = timezone.now()

        maintenance = MaintenanceFactory.create()

        after = timezone.now()

        self.assertGreaterEqual(maintenance.reported_at, before)
        self.assertLessEqual(maintenance.reported_at, after)

    def test_existing_device_is_preserved(self):
        device = MaintenanceFactory.create().device

        maintenance = MaintenanceFactory.create(device=device)

        self.assertEqual(maintenance.device, device)

    def test_existing_reported_by_is_preserved(self):
        employee = MaintenanceFactory.create().reported_by

        maintenance = MaintenanceFactory.create(reported_by=employee)

        self.assertEqual(maintenance.reported_by, employee)

    def test_existing_assigned_to_is_preserved(self):
        employee = MaintenanceFactory.create().assigned_to

        maintenance = MaintenanceFactory.create(assigned_to=employee)

        self.assertEqual(maintenance.assigned_to, employee)

    def test_same_employee_can_report_and_perform_maintenance(self):
        employee = MaintenanceFactory.create().reported_by

        maintenance = MaintenanceFactory.create(
            reported_by=employee,
            assigned_to=employee,
        )

        self.assertEqual(maintenance.reported_by, employee)
        self.assertEqual(maintenance.assigned_to, employee)

    def test_invalid_device_is_replaced(self):
        maintenance = MaintenanceFactory.create(device="invalid")

        self.assertIsInstance(maintenance.device, Device)

    def test_invalid_reported_by_is_replaced(self):
        maintenance = MaintenanceFactory.create(reported_by="invalid")

        self.assertIsInstance(maintenance.reported_by, Employee)

    def test_invalid_assigned_to_is_replaced(self):
        maintenance = MaintenanceFactory.create(assigned_to="invalid")

        self.assertIsInstance(maintenance.assigned_to, Employee)

    # Maintenance type

    def test_all_maintenance_types_are_preserved(self):
        for maintenance_type in MaintenanceType.values:
            with self.subTest(maintenance_type=maintenance_type):
                maintenance = MaintenanceFactory.create(
                    maintenance_type=maintenance_type,
                )

                self.assertEqual(
                    maintenance.maintenance_type,
                    maintenance_type,
                )

    def test_invalid_maintenance_types_use_default(self):
        for maintenance_type in (None, "", "invalid", 123):
            with self.subTest(maintenance_type=maintenance_type):
                maintenance = MaintenanceFactory.create(
                    maintenance_type=maintenance_type,
                )

                self.assertEqual(
                    maintenance.maintenance_type,
                    MaintenanceType.DIAGNOSTICS,
                )

    # Status

    def test_all_maintenance_statuses_are_preserved(self):
        for status in MaintenanceStatus.values:
            with self.subTest(status=status):
                maintenance = MaintenanceFactory.create(status=status)

                self.assertEqual(maintenance.status, status)

    def test_invalid_statuses_use_pending(self):
        for status in (None, "", "invalid", 123):
            with self.subTest(status=status):
                maintenance = MaintenanceFactory.create(status=status)

                self.assertEqual(
                    maintenance.status,
                    MaintenanceStatus.PENDING,
                )

    def test_pending_status_has_no_started_at(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.PENDING,
            started_at=timezone.now(),
        )

        self.assertIsNone(maintenance.started_at)

    def test_pending_status_has_no_completed_at(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.PENDING,
            completed_at=timezone.now(),
        )

        self.assertIsNone(maintenance.completed_at)

    def test_in_progress_status_has_started_at(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.IN_PROGRESS,
        )

        self.assertIsNotNone(maintenance.started_at)
        self.assertIsNone(maintenance.completed_at)

    def test_completed_and_failed_statuses_have_both_timestamps(self):
        for status in (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
        ):
            with self.subTest(status=status):
                maintenance = MaintenanceFactory.create(status=status)

                self.assertIsNotNone(maintenance.started_at)
                self.assertIsNotNone(maintenance.completed_at)
                self.assertGreaterEqual(
                    maintenance.completed_at,
                    maintenance.started_at,
                )

    def test_cancelled_status_can_have_no_started_at(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.CANCELLED,
            started_at=None,
        )

        self.assertIsNone(maintenance.started_at)
        self.assertIsNotNone(maintenance.completed_at)

    def test_cancelled_status_can_have_started_at(self):
        started_at = timezone.now()

        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.CANCELLED,
            started_at=started_at,
        )

        self.assertEqual(maintenance.started_at, started_at)
        self.assertIsNotNone(maintenance.completed_at)
        self.assertGreaterEqual(
            maintenance.completed_at,
            maintenance.started_at,
        )

    # Timestamps

    def test_naive_started_at_becomes_aware(self):
        started_at = datetime(2026, 1, 10, 12, 0, 0)

        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.IN_PROGRESS,
            started_at=started_at,
        )

        self.assertTrue(timezone.is_aware(maintenance.started_at))

    def test_invalid_started_at_is_replaced(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.IN_PROGRESS,
            started_at="invalid",
        )

        self.assertIsInstance(maintenance.started_at, datetime)
        self.assertTrue(timezone.is_aware(maintenance.started_at))

    def test_naive_completed_at_becomes_aware(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.COMPLETED,
            started_at=datetime(2026, 1, 10, 10, 0, 0),
            completed_at=datetime(2026, 1, 11, 10, 0, 0),
        )

        self.assertTrue(timezone.is_aware(maintenance.started_at))
        self.assertTrue(timezone.is_aware(maintenance.completed_at))

    def test_invalid_completed_at_is_replaced(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.COMPLETED,
            completed_at="invalid",
        )

        self.assertIsInstance(maintenance.completed_at, datetime)
        self.assertTrue(timezone.is_aware(maintenance.completed_at))

    def test_completed_before_started_is_corrected(self):
        started_at = timezone.now()
        completed_at = started_at - timedelta(days=1)

        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.COMPLETED,
            started_at=started_at,
            completed_at=completed_at,
        )

        self.assertGreaterEqual(
            maintenance.completed_at,
            maintenance.started_at,
        )

    def test_non_terminal_statuses_have_no_completed_at(self):
        for status in (
            MaintenanceStatus.PENDING,
            MaintenanceStatus.IN_PROGRESS,
        ):
            with self.subTest(status=status):
                maintenance = MaintenanceFactory.create(
                    status=status,
                    completed_at=timezone.now(),
                )

                self.assertIsNone(maintenance.completed_at)

    # Description

    def test_description_is_stripped(self):
        maintenance = MaintenanceFactory.create(
            description="  Routine maintenance  ",
        )

        self.assertEqual(
            maintenance.description,
            "Routine maintenance",
        )

    def test_empty_description_is_preserved(self):
        maintenance = MaintenanceFactory.create(description="")

        self.assertEqual(maintenance.description, "")

    def test_none_description_becomes_empty(self):
        maintenance = MaintenanceFactory.create(description=None)

        self.assertEqual(maintenance.description, "")

    def test_non_string_description_becomes_empty(self):
        maintenance = MaintenanceFactory.create(description=123)

        self.assertEqual(maintenance.description, "")

    def test_description_over_max_length_becomes_empty(self):
        maintenance = MaintenanceFactory.create(
            description="A" * 1001,
        )

        self.assertEqual(maintenance.description, "")

    def test_description_at_max_length_is_preserved(self):
        description = "A" * 1000

        maintenance = MaintenanceFactory.create(
            description=description,
        )

        self.assertEqual(len(maintenance.description), 1000)

    # Resolution

    def test_completed_and_failed_statuses_get_default_resolution(self):
        for status in (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
        ):
            with self.subTest(status=status):
                maintenance = MaintenanceFactory.create(
                    status=status,
                    resolution="",
                )

                self.assertEqual(
                    maintenance.resolution,
                    "Resolution",
                )

    def test_cancelled_status_allows_empty_resolution(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.CANCELLED,
            resolution="",
        )

        self.assertEqual(maintenance.resolution, "")

    def test_cancelled_status_allows_nonempty_resolution(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.CANCELLED,
            resolution="  Cancelled by administrator  ",
        )

        self.assertEqual(
            maintenance.resolution,
            "Cancelled by administrator",
        )

    def test_non_terminal_statuses_have_empty_resolution(self):
        for status in (
            MaintenanceStatus.PENDING,
            MaintenanceStatus.IN_PROGRESS,
        ):
            with self.subTest(status=status):
                maintenance = MaintenanceFactory.create(
                    status=status,
                    resolution="Some resolution",
                )

                self.assertEqual(maintenance.resolution, "")

    def test_resolution_is_stripped(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.COMPLETED,
            resolution="  Replaced damaged component  ",
        )

        self.assertEqual(
            maintenance.resolution,
            "Replaced damaged component",
        )

    def test_invalid_resolutions_use_default(self):
        for resolution in (None, 123, "A" * 1001):
            with self.subTest(resolution=resolution):
                maintenance = MaintenanceFactory.create(
                    status=MaintenanceStatus.COMPLETED,
                    resolution=resolution,
                )

                self.assertEqual(
                    maintenance.resolution,
                    "Resolution",
                )

    def test_resolution_at_max_length_is_preserved(self):
        resolution = "A" * 1000

        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.COMPLETED,
            resolution=resolution,
        )

        self.assertEqual(len(maintenance.resolution), 1000)

    # Database

    def test_created_object_is_saved(self):
        maintenance = MaintenanceFactory.create()

        self.assertTrue(
            Maintenance.objects.filter(pk=maintenance.pk).exists(),
        )

    def test_created_values_match_database(self):
        maintenance = MaintenanceFactory.create(
            status=MaintenanceStatus.COMPLETED,
            description="Routine maintenance",
            resolution="Component replaced",
        )

        maintenance.refresh_from_db()

        self.assertEqual(
            maintenance.status,
            MaintenanceStatus.COMPLETED,
        )
        self.assertEqual(
            maintenance.description,
            "Routine maintenance",
        )
        self.assertEqual(
            maintenance.resolution,
            "Component replaced",
        )
        self.assertIsNotNone(maintenance.started_at)
        self.assertIsNotNone(maintenance.completed_at)

    def test_foreign_keys_are_saved(self):
        maintenance = MaintenanceFactory.create()
        maintenance.refresh_from_db()

        self.assertTrue(
            Device.objects.filter(pk=maintenance.device_id).exists(),
        )
        self.assertTrue(
            Employee.objects.filter(pk=maintenance.reported_by_id).exists(),
        )
        self.assertTrue(
            Employee.objects.filter(pk=maintenance.assigned_to_id).exists(),
        )

    # Batch creation

    def test_create_batch(self):
        maintenances = MaintenanceFactory.create_batch(5)

        self.assertEqual(len(maintenances), 5)

        for maintenance in maintenances:
            with self.subTest(maintenance=maintenance.pk):
                self.assertIsInstance(maintenance, Maintenance)
                self.assertIsNotNone(maintenance.pk)

    def test_create_batch_with_kwargs(self):
        maintenances = MaintenanceFactory.create_batch(
            3,
            status=MaintenanceStatus.IN_PROGRESS,
            maintenance_type=MaintenanceType.CLEANING,
        )

        self.assertEqual(len(maintenances), 3)

        for maintenance in maintenances:
            with self.subTest(maintenance=maintenance.pk):
                self.assertEqual(
                    maintenance.status,
                    MaintenanceStatus.IN_PROGRESS,
                )
                self.assertEqual(
                    maintenance.maintenance_type,
                    MaintenanceType.CLEANING,
                )
                self.assertIsNotNone(maintenance.started_at)
                self.assertIsNone(maintenance.completed_at)

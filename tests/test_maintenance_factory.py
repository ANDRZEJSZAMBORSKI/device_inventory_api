
from datetime import datetime, timedelta

import pytest

from django.utils import timezone

from inventory.models import (
    Device,
    Employee,
    Maintenance,
    MaintenanceType,
    MaintenanceStatus,
)


class TestMaintenanceFactoryBoyCreation:

    def test_create_maintenance(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create()

        assert isinstance(maintenance, Maintenance)
        assert maintenance.pk is not None
        assert isinstance(maintenance.device, Device)
        assert isinstance(maintenance.reported_by, Employee)
        assert isinstance(maintenance.assigned_to, Employee)

    def test_default_values(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create()

        assert maintenance.maintenance_type == MaintenanceType.DIAGNOSTICS
        assert maintenance.status == MaintenanceStatus.PENDING
        assert maintenance.started_at is None
        assert maintenance.completed_at is None
        assert maintenance.description == ""
        assert maintenance.resolution == ""

    def test_reported_at_is_generated(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        before = timezone.now()
        maintenance = factory.create()
        after = timezone.now()

        assert before <= maintenance.reported_at <= after

    def test_existing_device_is_preserved(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]
        device = factory_boy_factories[Device].create()

        maintenance = factory.create(device=device)

        assert maintenance.device == device

    def test_existing_reported_by_is_preserved(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]
        employee = factory_boy_factories[Employee].create()

        maintenance = factory.create(reported_by=employee)

        assert maintenance.reported_by == employee

    def test_existing_assigned_to_is_preserved(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]
        employee = factory_boy_factories[Employee].create()

        maintenance = factory.create(assigned_to=employee)

        assert maintenance.assigned_to == employee

    def test_same_employee_can_report_and_perform_maintenance(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]
        employee = factory_boy_factories[Employee].create()

        maintenance = factory.create(
            reported_by=employee,
            assigned_to=employee,
        )

        assert maintenance.reported_by == employee
        assert maintenance.assigned_to == employee

    def test_invalid_device_is_replaced(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(device="invalid")

        assert isinstance(maintenance.device, Device)

    def test_invalid_reported_by_is_replaced(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(reported_by="invalid")

        assert isinstance(maintenance.reported_by, Employee)

    def test_invalid_assigned_to_is_replaced(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(assigned_to="invalid")

        assert isinstance(maintenance.assigned_to, Employee)


class TestMaintenanceFactoryBoyMaintenanceType:

    @pytest.mark.parametrize(
        "maintenance_type",
        MaintenanceType.values,
    )
    def test_all_maintenance_types_are_preserved(
        self,
        factory_boy_factories,
        maintenance_type,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            maintenance_type=maintenance_type,
        )

        assert maintenance.maintenance_type == maintenance_type

    @pytest.mark.parametrize(
        "maintenance_type",
        [None, "", "invalid", 123],
    )
    def test_invalid_maintenance_type_uses_default(
        self,
        factory_boy_factories,
        maintenance_type,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            maintenance_type=maintenance_type,
        )

        assert maintenance.maintenance_type == MaintenanceType.DIAGNOSTICS


class TestMaintenanceFactoryBoyStatus:

    @pytest.mark.parametrize(
        "status",
        MaintenanceStatus.values,
    )
    def test_all_maintenance_statuses_are_preserved(
        self,
        factory_boy_factories,
        status,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(status=status)

        assert maintenance.status == status

    @pytest.mark.parametrize(
        "status",
        [None, "", "invalid", 123],
    )
    def test_invalid_status_uses_pending(
        self,
        factory_boy_factories,
        status,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(status=status)

        assert maintenance.status == MaintenanceStatus.PENDING

    def test_pending_status_has_no_started_at(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]
        started_at = timezone.now()

        maintenance = factory.create(
            status=MaintenanceStatus.PENDING,
            started_at=started_at,
        )

        assert maintenance.started_at is None

    def test_pending_status_has_no_completed_at(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]
        completed_at = timezone.now()

        maintenance = factory.create(
            status=MaintenanceStatus.PENDING,
            completed_at=completed_at,
        )

        assert maintenance.completed_at is None

    def test_in_progress_status_has_started_at(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.IN_PROGRESS,
        )

        assert maintenance.started_at is not None
        assert maintenance.completed_at is None

    @pytest.mark.parametrize(
        "status",
        [
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
        ],
    )
    def test_terminal_statuses_have_both_timestamps(
        self,
        factory_boy_factories,
        status,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(status=status)

        assert maintenance.started_at is not None
        assert maintenance.completed_at is not None
        assert maintenance.completed_at >= maintenance.started_at

    def test_cancelled_status_can_have_no_started_at(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.CANCELLED,
            started_at=None,
        )

        assert maintenance.started_at is None
        assert maintenance.completed_at is not None

    def test_cancelled_status_can_have_started_at(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]
        started_at = timezone.now()

        maintenance = factory.create(
            status=MaintenanceStatus.CANCELLED,
            started_at=started_at,
        )

        assert maintenance.started_at == started_at
        assert maintenance.completed_at is not None
        assert maintenance.completed_at >= maintenance.started_at


class TestMaintenanceFactoryBoyTimestamps:

    def test_naive_started_at_becomes_aware(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]
        started_at = datetime(2026, 1, 10, 12, 0, 0)

        maintenance = factory.create(
            status=MaintenanceStatus.IN_PROGRESS,
            started_at=started_at,
        )

        assert timezone.is_aware(maintenance.started_at)

    def test_invalid_started_at_is_replaced(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.IN_PROGRESS,
            started_at="invalid",
        )

        assert isinstance(maintenance.started_at, datetime)
        assert timezone.is_aware(maintenance.started_at)

    def test_pending_started_at_is_always_none(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.PENDING,
            started_at="invalid",
        )

        assert maintenance.started_at is None

    def test_naive_completed_at_becomes_aware(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.COMPLETED,
            started_at=datetime(2026, 1, 10, 10, 0, 0),
            completed_at=datetime(2026, 1, 11, 10, 0, 0),
        )

        assert timezone.is_aware(maintenance.started_at)
        assert timezone.is_aware(maintenance.completed_at)

    def test_invalid_completed_at_is_replaced(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.COMPLETED,
            completed_at="invalid",
        )

        assert isinstance(maintenance.completed_at, datetime)
        assert timezone.is_aware(maintenance.completed_at)

    def test_completed_before_started_is_corrected(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]
        started_at = timezone.now()
        completed_at = started_at - timedelta(days=1)

        maintenance = factory.create(
            status=MaintenanceStatus.COMPLETED,
            started_at=started_at,
            completed_at=completed_at,
        )

        assert maintenance.completed_at >= maintenance.started_at

    @pytest.mark.parametrize(
        "status",
        [
            MaintenanceStatus.PENDING,
            MaintenanceStatus.IN_PROGRESS,
        ],
    )
    def test_non_terminal_status_has_no_completed_at(
        self,
        factory_boy_factories,
        status,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=status,
            completed_at=timezone.now(),
        )

        assert maintenance.completed_at is None


class TestMaintenanceFactoryBoyDescription:

    def test_description_is_stripped(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            description="  Routine maintenance  ",
        )

        assert maintenance.description == "Routine maintenance"

    def test_empty_description_is_preserved(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(description="")

        assert maintenance.description == ""

    def test_none_description_becomes_empty(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(description=None)

        assert maintenance.description == ""

    def test_non_string_description_becomes_empty(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(description=123)

        assert maintenance.description == ""

    def test_description_over_max_length_becomes_empty(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(description="A" * 1001)

        assert maintenance.description == ""

    def test_description_at_max_length_is_preserved(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]
        description = "A" * 1000

        maintenance = factory.create(description=description)

        assert len(maintenance.description) == 1000


class TestMaintenanceFactoryBoyResolution:

    @pytest.mark.parametrize(
        "status",
        [
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
        ],
    )
    def test_terminal_status_gets_default_resolution(
        self,
        factory_boy_factories,
        status,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=status,
            resolution="",
        )

        assert maintenance.resolution == "Resolution"

    def test_cancelled_status_allows_empty_resolution(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.CANCELLED,
            resolution="",
        )

        assert maintenance.resolution == ""

    def test_cancelled_status_allows_nonempty_resolution(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.CANCELLED,
            resolution="  Cancelled by administrator  ",
        )

        assert maintenance.resolution == "Cancelled by administrator"

    @pytest.mark.parametrize(
        "status",
        [
            MaintenanceStatus.PENDING,
            MaintenanceStatus.IN_PROGRESS,
        ],
    )
    def test_non_terminal_status_has_empty_resolution(
        self,
        factory_boy_factories,
        status,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=status,
            resolution="Some resolution",
        )

        assert maintenance.resolution == ""

    def test_resolution_is_stripped(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.COMPLETED,
            resolution="  Replaced damaged component  ",
        )

        assert maintenance.resolution == "Replaced damaged component"

    @pytest.mark.parametrize(
        "resolution",
        [None, 123, "A" * 1001],
    )
    def test_invalid_resolution_uses_default(
        self,
        factory_boy_factories,
        resolution,
    ):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.COMPLETED,
            resolution=resolution,
        )

        assert maintenance.resolution == "Resolution"

    def test_resolution_at_max_length_is_preserved(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Maintenance]
        resolution = "A" * 1000

        maintenance = factory.create(
            status=MaintenanceStatus.COMPLETED,
            resolution=resolution,
        )

        assert len(maintenance.resolution) == 1000


class TestMaintenanceFactoryBoyDatabase:

    def test_created_object_is_saved(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create()

        assert Maintenance.objects.filter(pk=maintenance.pk).exists()

    def test_created_values_match_database(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create(
            status=MaintenanceStatus.COMPLETED,
            description="Routine maintenance",
            resolution="Component replaced",
        )

        maintenance.refresh_from_db()

        assert maintenance.status == MaintenanceStatus.COMPLETED
        assert maintenance.description == "Routine maintenance"
        assert maintenance.resolution == "Component replaced"
        assert maintenance.started_at is not None
        assert maintenance.completed_at is not None

    def test_foreign_keys_are_saved(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenance = factory.create()
        maintenance.refresh_from_db()

        assert Device.objects.filter(
            pk=maintenance.device_id,
        ).exists()

        assert Employee.objects.filter(
            pk=maintenance.reported_by_id,
        ).exists()

        assert Employee.objects.filter(
            pk=maintenance.assigned_to_id,
        ).exists()


class TestMaintenanceFactoryBoyBatch:

    def test_create_batch(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenances = factory.create_batch(5)

        assert len(maintenances) == 5
        assert all(
            isinstance(maintenance, Maintenance)
            for maintenance in maintenances
        )
        assert all(
            maintenance.pk is not None
            for maintenance in maintenances
        )

    def test_create_batch_with_kwargs(self, factory_boy_factories):
        factory = factory_boy_factories[Maintenance]

        maintenances = factory.create_batch(
            3,
            status=MaintenanceStatus.IN_PROGRESS,
            maintenance_type=MaintenanceType.CLEANING,
        )

        assert len(maintenances) == 3

        for maintenance in maintenances:
            assert maintenance.status == MaintenanceStatus.IN_PROGRESS
            assert maintenance.maintenance_type == MaintenanceType.CLEANING
            assert maintenance.started_at is not None
            assert maintenance.completed_at is None

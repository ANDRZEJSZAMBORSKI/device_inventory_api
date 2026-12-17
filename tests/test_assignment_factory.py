
from datetime import datetime, timedelta

import pytest

from django.db import IntegrityError, transaction
from django.utils import timezone

from django.db.models.deletion import ProtectedError

from inventory.models import Assignment, Device, Employee


pytestmark = pytest.mark.django_db


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_future_datetime(days=5):
    return timezone.now() + timedelta(days=days)


def create_returned_assignment(factory, **kwargs):
    assignment = factory.create(**kwargs)

    assignment.returned_by = assignment.employee
    assignment.returned_at = make_future_datetime()
    assignment.save(update_fields=["returned_by", "returned_at"])

    return assignment


# ---------------------------------------------------------------------------
# Default values and basic creation
# ---------------------------------------------------------------------------

class TestAssignmentCreation:
    def test_create_assignment(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert isinstance(assignment, Assignment)
        assert assignment.pk is not None
        assert Assignment.objects.filter(pk=assignment.pk).exists()


    def test_create_assignment_has_device(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert isinstance(assignment.device, Device)
        assert assignment.device_id is not None


    def test_create_assignment_has_employee(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert isinstance(assignment.employee, Employee)
        assert assignment.employee_id is not None


    def test_create_assignment_has_assigned_by(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert isinstance(assignment.assigned_by, Employee)
        assert assignment.assigned_by_id is not None


    def test_returned_by_defaults_to_none(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert assignment.returned_by is None


    def test_returned_at_defaults_to_none(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert assignment.returned_at is None


    def test_notes_defaults_to_empty_string(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert assignment.notes == ""


    def test_assignment_is_active_by_default(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert assignment.returned_at is None
        assert assignment.returned_by is None


    def test_assigned_at_is_generated(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert assignment.assigned_at is not None
        assert timezone.is_aware(assignment.assigned_at)


    def test_created_assignment_is_saved(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        saved = Assignment.objects.get(pk=assignment.pk)

        assert saved.device_id == assignment.device_id
        assert saved.employee_id == assignment.employee_id
        assert saved.assigned_by_id == assignment.assigned_by_id


    # ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Device handling
# ---------------------------------------------------------------------------

class TestAssignmentDeviceHandling:
    def test_missing_device_is_created(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert assignment.device_id is not None
        assert Device.objects.filter(pk=assignment.device_id).exists()


    def test_none_device_is_replaced(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(device=None)

        assert isinstance(assignment.device, Device)


    def test_wrong_type_device_is_replaced(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            device="not-a-device",
        )

        assert isinstance(assignment.device, Device)


    def test_existing_device_is_used_when_available(self, factory_boy_factories):
        device = factory_boy_factories[Device].create()

        assignment = factory_boy_factories[Assignment].create(
            device=device,
        )

        assert assignment.device_id == device.pk


    def test_device_with_active_assignment_is_replaced(self, factory_boy_factories):
        factory = factory_boy_factories[Assignment]

        first = factory.create()
        second = factory.create(device=first.device)

        assert first.device_id != second.device_id


    def test_device_with_historical_assignment_can_be_reused(self, factory_boy_factories):
        factory = factory_boy_factories[Assignment]

        employee = factory_boy_factories[Employee].create()
        device = factory_boy_factories[Device].create()

        historical = create_returned_assignment(
            factory,
            device=device,
            employee=employee,
        )

        second = factory.create(device=device)

        assert historical.device_id == second.device_id


    def test_device_with_only_historical_assignments_is_reusable(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Assignment]

        device = factory_boy_factories[Device].create()

        first = create_returned_assignment(factory, device=device)
        second = factory.create(device=device)

        assert first.device_id == second.device_id


    def test_device_with_active_assignment_is_not_reused(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Assignment]

        device = factory_boy_factories[Device].create()
        first = factory.create(device=device)
        second = factory.create(device=device)

        assert first.device_id == device.pk
        assert second.device_id != device.pk


    # ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Employee handling
# ---------------------------------------------------------------------------

class TestAssignmentEmployeeHandling:
    def test_missing_employee_is_created(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create()

        assert isinstance(assignment.employee, Employee)


    def test_none_employee_is_replaced(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            employee=None,
        )

        assert isinstance(assignment.employee, Employee)


    def test_wrong_type_employee_is_replaced(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            employee="not-an-employee",
        )

        assert isinstance(assignment.employee, Employee)


    def test_existing_employee_is_used(self, factory_boy_factories):
        employee = factory_boy_factories[Employee].create()

        assignment = factory_boy_factories[Assignment].create(
            employee=employee,
        )

        assert assignment.employee_id == employee.pk


    def test_missing_assigned_by_is_created(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            assigned_by=None,
        )

        assert isinstance(assignment.assigned_by, Employee)


    def test_wrong_type_assigned_by_is_replaced(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            assigned_by="not-an-employee",
        )

        assert isinstance(assignment.assigned_by, Employee)


    def test_existing_assigned_by_is_used(self, factory_boy_factories):
        assigned_by = factory_boy_factories[Employee].create()

        assignment = factory_boy_factories[Assignment].create(
            assigned_by=assigned_by,
        )

        assert assignment.assigned_by_id == assigned_by.pk


    def test_returned_by_none_is_preserved(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            returned_by=None,
        )

        assert assignment.returned_by is None


    def test_wrong_type_returned_by_is_replaced(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            returned_by="not-an-employee",
        )

        assert isinstance(assignment.returned_by, Employee)
        assert assignment.returned_at is not None


    def test_existing_returned_by_is_used(self, factory_boy_factories):
        returned_by = factory_boy_factories[Employee].create()

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
        )

        assert assignment.returned_by_id == returned_by.pk


    # ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# returned_by and returned_at consistency
# ---------------------------------------------------------------------------

class TestAssignmentReturnConsistency:
    def test_returned_by_without_returned_at_gets_future_datetime(
        self,
        factory_boy_factories,
    ):
        returned_by = factory_boy_factories[Employee].create()

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
        )

        assert assignment.returned_by_id == returned_by.pk
        assert assignment.returned_at is not None
        assert assignment.returned_at > timezone.now()


    def test_returned_by_with_none_returned_at_gets_future_datetime(
        self,
        factory_boy_factories,
    ):
        returned_by = factory_boy_factories[Employee].create()

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=None,
        )

        assert assignment.returned_by_id == returned_by.pk
        assert assignment.returned_at is not None
        assert assignment.returned_at > timezone.now()


    @pytest.mark.parametrize(
        "invalid_value",
        [
            "not-a-datetime",
            123,
            [],
            {},
        ],
    )
    def test_invalid_returned_at_is_replaced(
        self,
        factory_boy_factories,
        invalid_value,
    ):
        returned_by = factory_boy_factories[Employee].create()

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=invalid_value,
        )

        assert assignment.returned_at is not None
        assert assignment.returned_at > timezone.now()


    def test_naive_returned_at_is_made_aware(self, factory_boy_factories):
        returned_by = factory_boy_factories[Employee].create()

        naive_datetime = datetime.now() + timedelta(days=5)

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=naive_datetime,
        )

        assert timezone.is_aware(assignment.returned_at)


    def test_future_aware_returned_at_is_preserved(self, factory_boy_factories):
        returned_by = factory_boy_factories[Employee].create()
        returned_at = make_future_datetime(days=10)

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        assert assignment.returned_at == returned_at


    def test_past_returned_at_is_replaced(self, factory_boy_factories):
        returned_by = factory_boy_factories[Employee].create()
        returned_at = timezone.now() - timedelta(days=5)

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        assert assignment.returned_at > timezone.now()


    def test_near_future_returned_at_is_replaced(self, factory_boy_factories):
        returned_by = factory_boy_factories[Employee].create()
        returned_at = timezone.now() + timedelta(seconds=30)

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        assert assignment.returned_at > timezone.now() + timedelta(minutes=1)


    def test_returned_at_exactly_one_minute_ahead_is_not_assumed_invalid(
        self,
        factory_boy_factories,
    ):
        returned_by = factory_boy_factories[Employee].create()
        returned_at = timezone.now() + timedelta(minutes=5)

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        assert assignment.returned_at == returned_at


    @pytest.mark.parametrize(
        "returned_at",
        [
            None,
            timezone.now(),
            timezone.now() - timedelta(seconds=1),
            timezone.now() - timedelta(days=1),
        ],
    )
    def test_returned_at_is_cleared_when_returned_by_is_none(
        self,
        factory_boy_factories,
        returned_at,
    ):
        assignment = factory_boy_factories[Assignment].create(
            returned_by=None,
            returned_at=returned_at,
        )

        assert assignment.returned_by is None
        assert assignment.returned_at is None


    def test_returned_by_and_returned_at_are_both_saved(
        self,
        factory_boy_factories,
    ):
        returned_by = factory_boy_factories[Employee].create()
        returned_at = make_future_datetime(days=7)

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        saved = Assignment.objects.get(pk=assignment.pk)

        assert saved.returned_by_id == returned_by.pk
        assert saved.returned_at == returned_at


    # ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# notes handling
# ---------------------------------------------------------------------------

class TestAssignmentNotes:
    def test_notes_empty_string_is_preserved(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(notes="")

        assert assignment.notes == ""


    def test_notes_valid_text_is_preserved(self, factory_boy_factories):
        notes = "Device assigned to employee."

        assignment = factory_boy_factories[Assignment].create(
            notes=notes,
        )

        assert assignment.notes == notes


    def test_notes_none_becomes_empty_string(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            notes=None,
        )

        assert assignment.notes == ""


    @pytest.mark.parametrize(
        "invalid_notes",
        [
            123,
            12.5,
            [],
            {},
            True,
        ],
    )
    def test_non_string_notes_become_empty_string(
        self,
        factory_boy_factories,
        invalid_notes,
    ):
        assignment = factory_boy_factories[Assignment].create(
            notes=invalid_notes,
        )

        assert assignment.notes == ""


    @pytest.mark.parametrize(
        "invalid_notes",
        [
            " ",
            "   ",
            "\t",
            "\n",
            " \t\n ",
        ],
    )
    def test_whitespace_only_notes_become_empty_string(
        self,
        factory_boy_factories,
        invalid_notes,
    ):
        assignment = factory_boy_factories[Assignment].create(
            notes=invalid_notes,
        )

        assert assignment.notes == ""


    def test_notes_with_exactly_1000_characters_are_accepted(
        self,
        factory_boy_factories,
    ):
        notes = "A" * 1000

        assignment = factory_boy_factories[Assignment].create(
            notes=notes,
        )

        assert assignment.notes == notes


    def test_notes_with_more_than_1000_characters_become_empty_string(
        self,
        factory_boy_factories,
    ):
        notes = "A" * 1001

        assignment = factory_boy_factories[Assignment].create(
            notes=notes,
        )

        assert assignment.notes == ""


    def test_notes_with_leading_and_trailing_spaces_are_saved(
        self,
        factory_boy_factories,
    ):
        assignment = factory_boy_factories[Assignment].create(
            notes="  Device assigned  ",
        )

        assert assignment.notes == "Device assigned"


    def test_notes_are_persisted_after_reload(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            notes="Assignment history",
        )

        saved = Assignment.objects.get(pk=assignment.pk)

        assert saved.notes == "Assignment history"


    # ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# create_batch
# ---------------------------------------------------------------------------

class TestAssignmentCreateBatch:
    def test_create_batch_creates_requested_number_of_objects(
        self,
        factory_boy_factories,
    ):
        assignments = factory_boy_factories[Assignment].create_batch(5)

        assert len(assignments) == 5
        assert Assignment.objects.count() == 5


    def test_create_batch_creates_distinct_assignment_objects(
        self,
        factory_boy_factories,
    ):
        assignments = factory_boy_factories[Assignment].create_batch(5)

        ids = [assignment.pk for assignment in assignments]

        assert len(ids) == len(set(ids))


    def test_create_batch_creates_distinct_devices_for_active_assignments(
        self,
        factory_boy_factories,
    ):
        assignments = factory_boy_factories[Assignment].create_batch(5)

        device_ids = [assignment.device_id for assignment in assignments]

        assert len(device_ids) == len(set(device_ids))


    def test_create_batch_objects_are_saved(self, factory_boy_factories):
        assignments = factory_boy_factories[Assignment].create_batch(3)

        for assignment in assignments:
            assert Assignment.objects.filter(pk=assignment.pk).exists()


    def test_create_batch_zero_raises_error(self, factory_boy_factories):
        with pytest.raises((ValueError, AssertionError)):
            factory_boy_factories[Assignment].create_batch(0)


    # ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Database constraints
# ---------------------------------------------------------------------------

class TestAssignmentDatabaseConstraints:
    def test_database_rejects_second_active_assignment_for_same_device(
        self,
        factory_boy_factories,
    ):
        first = factory_boy_factories[Assignment].create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Assignment.objects.create(
                    device=first.device,
                    employee=first.employee,
                    assigned_by=first.assigned_by,
                    returned_by=None,
                    returned_at=None,
                    notes="",
                )


    def test_database_allows_new_assignment_after_previous_return(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[Assignment]

        first = create_returned_assignment(factory)

        second = factory.create(device=first.device)

        assert first.device_id == second.device_id
        assert first.returned_at is not None
        assert second.returned_at is None


    def test_database_rejects_returned_by_without_returned_at(
        self,
        factory_boy_factories,
    ):
        assignment = factory_boy_factories[Assignment].create()
        returned_by = factory_boy_factories[Employee].create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Assignment.objects.create(
                    device=factory_boy_factories[Device].create(),
                    employee=assignment.employee,
                    assigned_by=assignment.assigned_by,
                    returned_by=returned_by,
                    returned_at=None,
                    notes="",
                )


    def test_database_rejects_returned_at_without_returned_by(
        self,
        factory_boy_factories,
    ):
        assignment = factory_boy_factories[Assignment].create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Assignment.objects.create(
                    device=factory_boy_factories[Device].create(),
                    employee=assignment.employee,
                    assigned_by=assignment.assigned_by,
                    returned_by=None,
                    returned_at=make_future_datetime(),
                    notes="",
                )


    def test_database_rejects_return_before_assignment(
        self,
        factory_boy_factories,
    ):
        assignment = factory_boy_factories[Assignment].create()
        returned_by = factory_boy_factories[Employee].create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Assignment.objects.create(
                    device=factory_boy_factories[Device].create(),
                    employee=assignment.employee,
                    assigned_by=assignment.assigned_by,
                    returned_by=returned_by,
                    returned_at=timezone.now() - timedelta(days=10),
                    notes="",
                )


    # ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# ForeignKey PROTECT behavior
# ---------------------------------------------------------------------------

class TestAssignmentForeignKeyProtect:
    def test_device_cannot_be_deleted_while_assignment_exists(
        self,
        factory_boy_factories,
    ):
        assignment = factory_boy_factories[Assignment].create()

        with pytest.raises(ProtectedError):
            assignment.device.delete()


    @pytest.mark.parametrize(
        "employee_field",
        [
            "employee",
            "assigned_by",
            "returned_by",
        ],
    )
    def test_employee_cannot_be_deleted_while_referenced_by_assignment(
        self,
        factory_boy_factories,
        employee_field,
    ):
        factory = factory_boy_factories[Assignment]
        employee = factory_boy_factories[Employee].create()

        kwargs = {employee_field: employee}

        if employee_field == "returned_by":
            kwargs["returned_at"] = make_future_datetime()

        assignment = factory.create(**kwargs)

        assert getattr(assignment, f"{employee_field}_id") == employee.pk

        with pytest.raises(ProtectedError):
            employee.delete()


    # ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Retry after IntegrityError
# ---------------------------------------------------------------------------

class TestAssignmentFactoryRetry:
    def test_factory_retries_after_integrity_error(
        self,
        factory_boy_factories,
        monkeypatch,
    ):
        factory = factory_boy_factories[Assignment]

        manager = Assignment.objects
        original_create = manager.create
        call_count = 0

        def create_with_one_failure(*args, **kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 1:
                raise IntegrityError("Simulated integrity error")

            return original_create(*args, **kwargs)

        monkeypatch.setattr(
            manager,
            "create",
            create_with_one_failure,
        )

        assignment = factory.create()

        assert isinstance(assignment, Assignment)
        assert assignment.pk is not None
        assert call_count == 2


    def test_factory_propagates_non_integrity_error(
        self,
        factory_boy_factories,
        monkeypatch,
    ):
        factory = factory_boy_factories[Assignment]

        manager = Assignment.objects

        def raise_runtime_error(*args, **kwargs):
            raise RuntimeError("Unexpected error")

        monkeypatch.setattr(
            manager,
            "create",
            raise_runtime_error,
        )

        with pytest.raises(RuntimeError, match="Unexpected error"):
            factory.create()


    def test_factory_retries_until_non_integrity_error_occurs(
        self,
        factory_boy_factories,
        monkeypatch,
    ):
        factory = factory_boy_factories[Assignment]

        manager = Assignment.objects
        call_count = 0

        def fail_once_then_stop(*args, **kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 1:
                raise IntegrityError("First attempt failed")

            raise RuntimeError("Stop retry test")

        monkeypatch.setattr(
            manager,
            "create",
            fail_once_then_stop,
        )

        with pytest.raises(RuntimeError, match="Stop retry test"):
            factory.create()

        assert call_count == 2


    # ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Explicitly supplied values and combinations
# ---------------------------------------------------------------------------

class TestAssignmentExplicitValues:
    def test_all_valid_foreign_keys_are_preserved(self, factory_boy_factories):
        device = factory_boy_factories[Device].create()
        employee = factory_boy_factories[Employee].create()
        assigned_by = factory_boy_factories[Employee].create()
        returned_by = factory_boy_factories[Employee].create()

        returned_at = make_future_datetime(days=10)

        assignment = factory_boy_factories[Assignment].create(
            device=device,
            employee=employee,
            assigned_by=assigned_by,
            returned_by=returned_by,
            returned_at=returned_at,
            notes="Complete assignment",
        )

        assert assignment.device_id == device.pk
        assert assignment.employee_id == employee.pk
        assert assignment.assigned_by_id == assigned_by.pk
        assert assignment.returned_by_id == returned_by.pk
        assert assignment.returned_at == returned_at
        assert assignment.notes == "Complete assignment"


    def test_active_assignment_can_have_notes(self, factory_boy_factories):
        assignment = factory_boy_factories[Assignment].create(
            notes="Currently assigned",
        )

        assert assignment.returned_at is None
        assert assignment.returned_by is None
        assert assignment.notes == "Currently assigned"


    def test_historical_assignment_has_return_fields(
        self,
        factory_boy_factories,
    ):
        returned_by = factory_boy_factories[Employee].create()
        returned_at = make_future_datetime(days=3)

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        assert assignment.returned_by_id == returned_by.pk
        assert assignment.returned_at == returned_at


    def test_factory_does_not_change_employee_to_assigned_by(
        self,
        factory_boy_factories,
    ):
        employee = factory_boy_factories[Employee].create()
        assigned_by = factory_boy_factories[Employee].create()

        assignment = factory_boy_factories[Assignment].create(
            employee=employee,
            assigned_by=assigned_by,
        )

        assert assignment.employee_id == employee.pk
        assert assignment.assigned_by_id == assigned_by.pk


    def test_factory_does_not_change_valid_notes(
        self,
        factory_boy_factories,
    ):
        notes = "Checked and approved"

        assignment = factory_boy_factories[Assignment].create(
            notes=notes,
        )

        assert assignment.notes == notes


    def test_factory_preserves_valid_return_datetime_after_reload(
        self,
        factory_boy_factories,
    ):
        returned_by = factory_boy_factories[Employee].create()
        returned_at = make_future_datetime(days=15)

        assignment = factory_boy_factories[Assignment].create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        saved = Assignment.objects.get(pk=assignment.pk)

        assert saved.returned_at == returned_at
        assert saved.returned_by_id == returned_by.pk


from datetime import datetime, timedelta
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone

from inventory.models import Assignment, Device, Employee
from tests.factory_boy_factories import (
    AssignmentFactory,
    DeviceFactory,
    EmployeeFactory,
)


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
# 1. Default values and basic creation
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyCreation(TestCase):

    def test_create_assignment(self):
        assignment = AssignmentFactory.create()

        self.assertIsInstance(assignment, Assignment)
        self.assertIsNotNone(assignment.pk)
        self.assertTrue(
            Assignment.objects.filter(pk=assignment.pk).exists()
        )

    def test_create_assignment_has_device(self):
        assignment = AssignmentFactory.create()

        self.assertIsInstance(assignment.device, Device)
        self.assertIsNotNone(assignment.device_id)

    def test_create_assignment_has_employee(self):
        assignment = AssignmentFactory.create()

        self.assertIsInstance(assignment.employee, Employee)
        self.assertIsNotNone(assignment.employee_id)

    def test_create_assignment_has_assigned_by(self):
        assignment = AssignmentFactory.create()

        self.assertIsInstance(assignment.assigned_by, Employee)
        self.assertIsNotNone(assignment.assigned_by_id)

    def test_returned_by_defaults_to_none(self):
        assignment = AssignmentFactory.create()

        self.assertIsNone(assignment.returned_by)

    def test_returned_at_defaults_to_none(self):
        assignment = AssignmentFactory.create()

        self.assertIsNone(assignment.returned_at)

    def test_notes_defaults_to_empty_string(self):
        assignment = AssignmentFactory.create()

        self.assertEqual(assignment.notes, "")

    def test_assignment_is_active_by_default(self):
        assignment = AssignmentFactory.create()

        self.assertIsNone(assignment.returned_at)
        self.assertIsNone(assignment.returned_by)

    def test_assigned_at_is_generated(self):
        assignment = AssignmentFactory.create()

        self.assertIsNotNone(assignment.assigned_at)
        self.assertTrue(timezone.is_aware(assignment.assigned_at))

    def test_created_assignment_is_saved(self):
        assignment = AssignmentFactory.create()

        saved = Assignment.objects.get(pk=assignment.pk)

        self.assertEqual(saved.device_id, assignment.device_id)
        self.assertEqual(saved.employee_id, assignment.employee_id)
        self.assertEqual(saved.assigned_by_id, assignment.assigned_by_id)


# ---------------------------------------------------------------------------
# 2. Device handling
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyDevice(TestCase):

    def test_missing_device_is_created(self):
        assignment = AssignmentFactory.create()

        self.assertIsNotNone(assignment.device_id)
        self.assertTrue(
            Device.objects.filter(pk=assignment.device_id).exists()
        )

    def test_none_device_is_replaced(self):
        assignment = AssignmentFactory.create(device=None)

        self.assertIsInstance(assignment.device, Device)

    def test_wrong_type_device_is_replaced(self):
        assignment = AssignmentFactory.create(
            device="not-a-device",
        )

        self.assertIsInstance(assignment.device, Device)

    def test_existing_device_is_used_when_available(self):
        device = DeviceFactory.create()

        assignment = AssignmentFactory.create(device=device)

        self.assertEqual(assignment.device_id, device.pk)

    def test_device_with_active_assignment_is_replaced(self):
        first = AssignmentFactory.create()
        second = AssignmentFactory.create(device=first.device)

        self.assertNotEqual(first.device_id, second.device_id)

    def test_device_with_historical_assignment_can_be_reused(self):
        employee = EmployeeFactory.create()
        device = DeviceFactory.create()

        historical = create_returned_assignment(
            AssignmentFactory,
            device=device,
            employee=employee,
        )

        second = AssignmentFactory.create(device=device)

        self.assertEqual(historical.device_id, second.device_id)

    def test_device_with_only_historical_assignments_is_reusable(self):
        device = DeviceFactory.create()

        first = create_returned_assignment(
            AssignmentFactory,
            device=device,
        )
        second = AssignmentFactory.create(device=device)

        self.assertEqual(first.device_id, second.device_id)

    def test_device_with_active_assignment_is_not_reused(self):
        device = DeviceFactory.create()

        first = AssignmentFactory.create(device=device)
        second = AssignmentFactory.create(device=device)

        self.assertEqual(first.device_id, device.pk)
        self.assertNotEqual(second.device_id, device.pk)


# ---------------------------------------------------------------------------
# 3. Employee handling
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyEmployee(TestCase):

    def test_missing_employee_is_created(self):
        assignment = AssignmentFactory.create()

        self.assertIsInstance(assignment.employee, Employee)

    def test_none_employee_is_replaced(self):
        assignment = AssignmentFactory.create(employee=None)

        self.assertIsInstance(assignment.employee, Employee)

    def test_wrong_type_employee_is_replaced(self):
        assignment = AssignmentFactory.create(
            employee="not-an-employee",
        )

        self.assertIsInstance(assignment.employee, Employee)

    def test_existing_employee_is_used(self):
        employee = EmployeeFactory.create()

        assignment = AssignmentFactory.create(employee=employee)

        self.assertEqual(assignment.employee_id, employee.pk)

    def test_missing_assigned_by_is_created(self):
        assignment = AssignmentFactory.create(assigned_by=None)

        self.assertIsInstance(assignment.assigned_by, Employee)

    def test_wrong_type_assigned_by_is_replaced(self):
        assignment = AssignmentFactory.create(
            assigned_by="not-an-employee",
        )

        self.assertIsInstance(assignment.assigned_by, Employee)

    def test_existing_assigned_by_is_used(self):
        assigned_by = EmployeeFactory.create()

        assignment = AssignmentFactory.create(
            assigned_by=assigned_by,
        )

        self.assertEqual(assignment.assigned_by_id, assigned_by.pk)

    def test_returned_by_none_is_preserved(self):
        assignment = AssignmentFactory.create(returned_by=None)

        self.assertIsNone(assignment.returned_by)

    def test_wrong_type_returned_by_is_replaced(self):
        assignment = AssignmentFactory.create(
            returned_by="not-an-employee",
        )

        self.assertIsInstance(assignment.returned_by, Employee)
        self.assertIsNotNone(assignment.returned_at)

    def test_existing_returned_by_is_used(self):
        returned_by = EmployeeFactory.create()

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
        )

        self.assertEqual(assignment.returned_by_id, returned_by.pk)


# ---------------------------------------------------------------------------
# 4. returned_by and returned_at consistency
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyReturnFields(TestCase):

    def test_returned_by_without_returned_at_gets_future_datetime(self):
        returned_by = EmployeeFactory.create()

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
        )

        self.assertEqual(assignment.returned_by_id, returned_by.pk)
        self.assertIsNotNone(assignment.returned_at)
        self.assertGreater(assignment.returned_at, timezone.now())

    def test_returned_by_with_none_returned_at_gets_future_datetime(self):
        returned_by = EmployeeFactory.create()

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
            returned_at=None,
        )

        self.assertEqual(assignment.returned_by_id, returned_by.pk)
        self.assertIsNotNone(assignment.returned_at)
        self.assertGreater(assignment.returned_at, timezone.now())

    def test_invalid_returned_at_is_replaced(self):
        invalid_values = [
            "not-a-datetime",
            123,
            [],
            {},
        ]

        for invalid_value in invalid_values:
            with self.subTest(invalid_value=invalid_value):
                returned_by = EmployeeFactory.create()

                assignment = AssignmentFactory.create(
                    returned_by=returned_by,
                    returned_at=invalid_value,
                )

                self.assertIsNotNone(assignment.returned_at)
                self.assertGreater(
                    assignment.returned_at,
                    timezone.now(),
                )

    def test_naive_returned_at_is_made_aware(self):
        returned_by = EmployeeFactory.create()

        naive_datetime = datetime.now() + timedelta(days=5)

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
            returned_at=naive_datetime,
        )

        self.assertTrue(timezone.is_aware(assignment.returned_at))

    def test_future_aware_returned_at_is_preserved(self):
        returned_by = EmployeeFactory.create()
        returned_at = make_future_datetime(days=10)

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        self.assertEqual(assignment.returned_at, returned_at)

    def test_past_returned_at_is_replaced(self):
        returned_by = EmployeeFactory.create()
        returned_at = timezone.now() - timedelta(days=5)

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        self.assertGreater(assignment.returned_at, timezone.now())

    def test_near_future_returned_at_is_replaced(self):
        returned_by = EmployeeFactory.create()
        returned_at = timezone.now() + timedelta(seconds=30)

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        self.assertGreater(
            assignment.returned_at,
            timezone.now() + timedelta(minutes=1),
        )

    def test_future_returned_at_is_not_assumed_invalid(self):
        returned_by = EmployeeFactory.create()
        returned_at = timezone.now() + timedelta(minutes=5)

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        self.assertEqual(assignment.returned_at, returned_at)

    def test_returned_at_is_cleared_when_returned_by_is_none(self):
        returned_at_values = [
            None,
            timezone.now(),
            timezone.now() - timedelta(seconds=1),
            timezone.now() - timedelta(days=1),
        ]

        for returned_at in returned_at_values:
            with self.subTest(returned_at=returned_at):
                assignment = AssignmentFactory.create(
                    returned_by=None,
                    returned_at=returned_at,
                )

                self.assertIsNone(assignment.returned_by)
                self.assertIsNone(assignment.returned_at)

    def test_returned_by_and_returned_at_are_both_saved(self):
        returned_by = EmployeeFactory.create()
        returned_at = make_future_datetime(days=7)

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        saved = Assignment.objects.get(pk=assignment.pk)

        self.assertEqual(saved.returned_by_id, returned_by.pk)
        self.assertEqual(saved.returned_at, returned_at)


# ---------------------------------------------------------------------------
# 5. Notes handling
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyNotes(TestCase):

    def test_notes_empty_string_is_preserved(self):
        assignment = AssignmentFactory.create(notes="")

        self.assertEqual(assignment.notes, "")

    def test_notes_valid_text_is_preserved(self):
        notes = "Device assigned to employee."

        assignment = AssignmentFactory.create(notes=notes)

        self.assertEqual(assignment.notes, notes)

    def test_notes_none_becomes_empty_string(self):
        assignment = AssignmentFactory.create(notes=None)

        self.assertEqual(assignment.notes, "")

    def test_non_string_notes_become_empty_string(self):
        invalid_values = [
            123,
            12.5,
            [],
            {},
            True,
        ]

        for invalid_notes in invalid_values:
            with self.subTest(invalid_notes=invalid_notes):
                assignment = AssignmentFactory.create(
                    notes=invalid_notes,
                )

                self.assertEqual(assignment.notes, "")

    def test_whitespace_only_notes_become_empty_string(self):
        invalid_values = [
            " ",
            "   ",
            "\t",
            "\n",
            " \t\n ",
        ]

        for invalid_notes in invalid_values:
            with self.subTest(invalid_notes=repr(invalid_notes)):
                assignment = AssignmentFactory.create(
                    notes=invalid_notes,
                )

                self.assertEqual(assignment.notes, "")

    def test_notes_with_exactly_1000_characters_are_accepted(self):
        notes = "A" * 1000

        assignment = AssignmentFactory.create(notes=notes)

        self.assertEqual(assignment.notes, notes)

    def test_notes_with_more_than_1000_characters_become_empty_string(self):
        notes = "A" * 1001

        assignment = AssignmentFactory.create(notes=notes)

        self.assertEqual(assignment.notes, "")

    def test_notes_with_leading_and_trailing_spaces_are_saved(self):
        assignment = AssignmentFactory.create(
            notes="  Device assigned  ",
        )

        self.assertEqual(assignment.notes, "Device assigned")

    def test_notes_are_persisted_after_reload(self):
        assignment = AssignmentFactory.create(
            notes="Assignment history",
        )

        saved = Assignment.objects.get(pk=assignment.pk)

        self.assertEqual(saved.notes, "Assignment history")


# ---------------------------------------------------------------------------
# 6. create_batch
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyBatch(TestCase):

    def test_create_batch_creates_requested_number_of_objects(self):
        assignments = AssignmentFactory.create_batch(5)

        self.assertEqual(len(assignments), 5)
        self.assertEqual(Assignment.objects.count(), 5)

    def test_create_batch_creates_distinct_assignment_objects(self):
        assignments = AssignmentFactory.create_batch(5)

        ids = [assignment.pk for assignment in assignments]

        self.assertEqual(len(ids), len(set(ids)))

    def test_create_batch_creates_distinct_devices_for_active_assignments(self):
        assignments = AssignmentFactory.create_batch(5)

        device_ids = [
            assignment.device_id
            for assignment in assignments
        ]

        self.assertEqual(len(device_ids), len(set(device_ids)))

    def test_create_batch_objects_are_saved(self):
        assignments = AssignmentFactory.create_batch(3)

        for assignment in assignments:
            with self.subTest(assignment_id=assignment.pk):
                self.assertTrue(
                    Assignment.objects.filter(
                        pk=assignment.pk,
                    ).exists()
                )

    def test_create_batch_zero_raises_error(self):
        with self.assertRaises((ValueError, AssertionError)):
            AssignmentFactory.create_batch(0)


# ---------------------------------------------------------------------------
# 7. Database constraints
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyDatabaseConstraints(TestCase):

    def test_database_rejects_second_active_assignment_for_same_device(self):
        first = AssignmentFactory.create()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Assignment.objects.create(
                    device=first.device,
                    employee=first.employee,
                    assigned_by=first.assigned_by,
                    returned_by=None,
                    returned_at=None,
                    notes="",
                )

    def test_database_allows_new_assignment_after_previous_return(self):
        first = create_returned_assignment(AssignmentFactory)

        second = AssignmentFactory.create(device=first.device)

        self.assertEqual(first.device_id, second.device_id)
        self.assertIsNotNone(first.returned_at)
        self.assertIsNone(second.returned_at)

    def test_database_rejects_returned_by_without_returned_at(self):
        assignment = AssignmentFactory.create()
        returned_by = EmployeeFactory.create()
        device = DeviceFactory.create()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Assignment.objects.create(
                    device=device,
                    employee=assignment.employee,
                    assigned_by=assignment.assigned_by,
                    returned_by=returned_by,
                    returned_at=None,
                    notes="",
                )

    def test_database_rejects_returned_at_without_returned_by(self):
        assignment = AssignmentFactory.create()
        device = DeviceFactory.create()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Assignment.objects.create(
                    device=device,
                    employee=assignment.employee,
                    assigned_by=assignment.assigned_by,
                    returned_by=None,
                    returned_at=make_future_datetime(),
                    notes="",
                )

    def test_database_rejects_return_before_assignment(self):
        assignment = AssignmentFactory.create()
        returned_by = EmployeeFactory.create()
        device = DeviceFactory.create()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Assignment.objects.create(
                    device=device,
                    employee=assignment.employee,
                    assigned_by=assignment.assigned_by,
                    returned_by=returned_by,
                    returned_at=timezone.now() - timedelta(days=10),
                    notes="",
                )


# ---------------------------------------------------------------------------
# 8. ForeignKey PROTECT behavior
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyProtect(TestCase):

    def test_device_cannot_be_deleted_while_assignment_exists(self):
        assignment = AssignmentFactory.create()

        with self.assertRaises(ProtectedError):
            assignment.device.delete()

    def test_employee_cannot_be_deleted_while_referenced_by_assignment(self):
        employee_fields = [
            "employee",
            "assigned_by",
            "returned_by",
        ]

        for employee_field in employee_fields:
            with self.subTest(employee_field=employee_field):
                employee = EmployeeFactory.create()

                kwargs = {
                    employee_field: employee,
                }

                if employee_field == "returned_by":
                    kwargs["returned_at"] = make_future_datetime()

                assignment = AssignmentFactory.create(**kwargs)

                self.assertEqual(
                    getattr(assignment, f"{employee_field}_id"),
                    employee.pk,
                )

                with self.assertRaises(ProtectedError):
                    employee.delete()


# ---------------------------------------------------------------------------
# 9. Retry after IntegrityError
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyRetry(TestCase):

    def test_factory_retries_after_integrity_error(self):
        original_save = Assignment.save
        call_count = 0

        def save_with_one_failure(instance, *args, **kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 1:
                raise IntegrityError("Simulated integrity error")

            return original_save(instance, *args, **kwargs)

        with patch.object(
            Assignment,
            "save",
            autospec=True,
            side_effect=save_with_one_failure,
        ):
            assignment = AssignmentFactory.create()

        self.assertIsInstance(assignment, Assignment)
        self.assertIsNotNone(assignment.pk)
        self.assertEqual(call_count, 2)

    def test_factory_propagates_non_integrity_error(self):
        def raise_runtime_error(instance, *args, **kwargs):
            raise RuntimeError("Unexpected error")

        with patch.object(
            Assignment,
            "save",
            autospec=True,
            side_effect=raise_runtime_error,
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Unexpected error",
            ):
                AssignmentFactory.create()

    def test_factory_retries_until_non_integrity_error_occurs(self):
        original_save = Assignment.save
        call_count = 0

        def fail_once_then_stop(instance, *args, **kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 1:
                raise IntegrityError("First attempt failed")

            raise RuntimeError("Stop retry test")

        with patch.object(
            Assignment,
            "save",
            autospec=True,
            side_effect=fail_once_then_stop,
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Stop retry test",
            ):
                AssignmentFactory.create()

        self.assertEqual(call_count, 2)


# ---------------------------------------------------------------------------
# 10. Explicitly supplied values and combinations
# ---------------------------------------------------------------------------

class TestAssignmentFactoryBoyExplicitValues(TestCase):

    def test_all_valid_foreign_keys_are_preserved(self):
        device = DeviceFactory.create()
        employee = EmployeeFactory.create()
        assigned_by = EmployeeFactory.create()
        returned_by = EmployeeFactory.create()

        returned_at = make_future_datetime(days=10)

        assignment = AssignmentFactory.create(
            device=device,
            employee=employee,
            assigned_by=assigned_by,
            returned_by=returned_by,
            returned_at=returned_at,
            notes="Complete assignment",
        )

        self.assertEqual(assignment.device_id, device.pk)
        self.assertEqual(assignment.employee_id, employee.pk)
        self.assertEqual(assignment.assigned_by_id, assigned_by.pk)
        self.assertEqual(assignment.returned_by_id, returned_by.pk)
        self.assertEqual(assignment.returned_at, returned_at)
        self.assertEqual(assignment.notes, "Complete assignment")

    def test_active_assignment_can_have_notes(self):
        assignment = AssignmentFactory.create(
            notes="Currently assigned",
        )

        self.assertIsNone(assignment.returned_at)
        self.assertIsNone(assignment.returned_by)
        self.assertEqual(assignment.notes, "Currently assigned")

    def test_historical_assignment_has_return_fields(self):
        returned_by = EmployeeFactory.create()
        returned_at = make_future_datetime(days=3)

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        self.assertEqual(assignment.returned_by_id, returned_by.pk)
        self.assertEqual(assignment.returned_at, returned_at)

    def test_factory_does_not_change_employee_to_assigned_by(self):
        employee = EmployeeFactory.create()
        assigned_by = EmployeeFactory.create()

        assignment = AssignmentFactory.create(
            employee=employee,
            assigned_by=assigned_by,
        )

        self.assertEqual(assignment.employee_id, employee.pk)
        self.assertEqual(assignment.assigned_by_id, assigned_by.pk)

    def test_factory_does_not_change_valid_notes(self):
        notes = "Checked and approved"

        assignment = AssignmentFactory.create(notes=notes)

        self.assertEqual(assignment.notes, notes)

    def test_factory_preserves_valid_return_datetime_after_reload(self):
        returned_by = EmployeeFactory.create()
        returned_at = make_future_datetime(days=15)

        assignment = AssignmentFactory.create(
            returned_by=returned_by,
            returned_at=returned_at,
        )

        saved = Assignment.objects.get(pk=assignment.pk)

        self.assertEqual(saved.returned_at, returned_at)
        self.assertEqual(saved.returned_by_id, returned_by.pk)


from django.test import TestCase
from django.utils import timezone

from inventory.models import (
    Employee,
    EmployeeHistory,
    EmployeeHistoryEventType,
)
from tests.factory_boy_factories.employee_factory import EmployeeFactory
from tests.factory_boy_factories.employee_history_factory import (
    EmployeeHistoryFactory,
)


class TestEmployeeHistoryFactoryBoy(TestCase):

    def test_create_with_default_values(self):
        history = EmployeeHistoryFactory.create()

        self.assertIsInstance(history, EmployeeHistory)
        self.assertIsNotNone(history.pk)

        self.assertIsInstance(history.employee, Employee)
        self.assertIsNotNone(history.employee.pk)

        self.assertIsInstance(history.actor, Employee)
        self.assertIsNotNone(history.actor.pk)

        self.assertEqual(
            history.event_type,
            EmployeeHistoryEventType.CREATED,
        )
        self.assertEqual(history.description, "Description")
        self.assertEqual(history.details, {})
        self.assertIsNotNone(history.created_at)

        self.assertTrue(
            EmployeeHistory.objects.filter(pk=history.pk).exists()
        )

    def test_create_with_custom_employee_and_actor(self):
        employee = EmployeeFactory.create()
        actor = EmployeeFactory.create()

        history = EmployeeHistoryFactory.create(
            employee=employee,
            actor=actor,
        )

        self.assertEqual(history.employee, employee)
        self.assertEqual(history.actor, actor)
        self.assertEqual(history.employee_id, employee.pk)
        self.assertEqual(history.actor_id, actor.pk)

    def test_create_with_same_employee_and_actor(self):
        employee = EmployeeFactory.create()

        history = EmployeeHistoryFactory.create(
            employee=employee,
            actor=employee,
        )

        self.assertEqual(history.employee, employee)
        self.assertEqual(history.actor, employee)
        self.assertEqual(history.employee_id, history.actor_id)

    def test_invalid_employee_is_replaced(self):
        history = EmployeeHistoryFactory.create(employee=None)

        self.assertIsInstance(history.employee, Employee)
        self.assertIsNotNone(history.employee.pk)
        self.assertTrue(
            Employee.objects.filter(pk=history.employee_id).exists()
        )

    def test_invalid_actor_is_replaced(self):
        history = EmployeeHistoryFactory.create(actor=None)

        self.assertIsInstance(history.actor, Employee)
        self.assertIsNotNone(history.actor.pk)
        self.assertTrue(
            Employee.objects.filter(pk=history.actor_id).exists()
        )

    def test_create_with_every_valid_event_type(self):
        for event_type in EmployeeHistoryEventType.values:
            with self.subTest(event_type=event_type):
                history = EmployeeHistoryFactory.create(
                    event_type=event_type,
                )

                self.assertEqual(history.event_type, event_type)

    def test_invalid_event_type_is_replaced(self):
        invalid_values = [
            None,
            "",
            "invalid_event",
            "CREATED",
            123,
            [],
            {},
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                history = EmployeeHistoryFactory.create(
                    event_type=value,
                )

                self.assertEqual(
                    history.event_type,
                    EmployeeHistoryEventType.CREATED,
                )

    def test_create_with_custom_description(self):
        history = EmployeeHistoryFactory.create(
            description="  Employee created  ",
        )

        self.assertEqual(history.description, "Employee created")

    def test_create_with_description_of_maximum_length(self):
        description = "A" * 1000

        history = EmployeeHistoryFactory.create(
            description=description,
        )

        self.assertEqual(history.description, description)
        self.assertEqual(len(history.description), 1000)

    def test_invalid_description_is_replaced(self):
        invalid_values = [
            None,
            "",
            " ",
            "     ",
            "\t\n ",
            123,
            [],
            {},
            "A" * 1001,
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                history = EmployeeHistoryFactory.create(
                    description=value,
                )

                self.assertEqual(history.description, "Description")

    def test_create_with_custom_details(self):
        details = {
            "old_department": "IT",
            "new_department": "Security",
            "changed_by": {
                "source": "admin",
                "confirmed": True,
            },
            "tags": ["department", "employee"],
        }

        history = EmployeeHistoryFactory.create(details=details)

        self.assertEqual(history.details, details)

    def test_invalid_details_are_replaced(self):
        invalid_values = [
            None,
            "",
            "invalid",
            123,
            [],
            (),
            True,
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                history = EmployeeHistoryFactory.create(
                    details=value,
                )

                self.assertEqual(history.details, {})

    def test_create_with_all_custom_values(self):
        employee = EmployeeFactory.create()
        actor = EmployeeFactory.create()

        details = {
            "old_job_title": "Junior Developer",
            "new_job_title": "Senior Developer",
        }

        history = EmployeeHistoryFactory.create(
            employee=employee,
            actor=actor,
            event_type=EmployeeHistoryEventType.JOB_TITLE_CHANGED,
            description="Job title changed",
            details=details,
        )

        self.assertEqual(history.employee, employee)
        self.assertEqual(history.actor, actor)
        self.assertEqual(
            history.event_type,
            EmployeeHistoryEventType.JOB_TITLE_CHANGED,
        )
        self.assertEqual(history.description, "Job title changed")
        self.assertEqual(history.details, details)

    def test_created_at_is_set_automatically(self):
        before_creation = timezone.now()

        history = EmployeeHistoryFactory.create()

        after_creation = timezone.now()

        self.assertLessEqual(before_creation, history.created_at)
        self.assertLessEqual(history.created_at, after_creation)

    def test_str_representation(self):
        history = EmployeeHistoryFactory.create()

        expected = (
            f"{history.employee.employee_id} | "
            f"{history.event_type} | "
            f"{history.created_at}"
        )

        self.assertEqual(str(history), expected)

    def test_created_object_can_be_retrieved_from_database(self):
        history = EmployeeHistoryFactory.create(
            event_type=EmployeeHistoryEventType.PROFILE_UPDATED,
            description="Employee profile updated",
            details={"source": "test"},
        )

        saved_history = EmployeeHistory.objects.get(pk=history.pk)

        self.assertEqual(saved_history.employee_id, history.employee_id)
        self.assertEqual(saved_history.actor_id, history.actor_id)
        self.assertEqual(saved_history.event_type, history.event_type)
        self.assertEqual(saved_history.description, history.description)
        self.assertEqual(saved_history.details, history.details)

    def test_create_batch(self):
        histories = EmployeeHistoryFactory.create_batch(5)

        self.assertEqual(len(histories), 5)

        history_ids = [history.pk for history in histories]

        self.assertEqual(len(set(history_ids)), 5)
        self.assertEqual(
            EmployeeHistory.objects.filter(pk__in=history_ids).count(),
            5,
        )

        for history in histories:
            with self.subTest(history_id=history.pk):
                self.assertIsInstance(history, EmployeeHistory)
                self.assertIsNotNone(history.employee_id)
                self.assertIsNotNone(history.actor_id)
                self.assertEqual(
                    history.event_type,
                    EmployeeHistoryEventType.CREATED,
                )
                self.assertEqual(history.description, "Description")
                self.assertEqual(history.details, {})

    def test_create_batch_with_custom_values(self):
        employee = EmployeeFactory.create()
        actor = EmployeeFactory.create()

        histories = EmployeeHistoryFactory.create_batch(
            3,
            employee=employee,
            actor=actor,
            event_type=EmployeeHistoryEventType.DEPARTMENT_CHANGED,
            description="Department changed",
            details={"source": "batch"},
        )

        self.assertEqual(len(histories), 3)

        for history in histories:
            with self.subTest(history_id=history.pk):
                self.assertEqual(history.employee, employee)
                self.assertEqual(history.actor, actor)
                self.assertEqual(
                    history.event_type,
                    EmployeeHistoryEventType.DEPARTMENT_CHANGED,
                )
                self.assertEqual(history.description, "Department changed")
                self.assertEqual(history.details, {"source": "batch"})

    def test_create_batch_rejects_invalid_size(self):
        invalid_sizes = [
            0,
            -1,
            -10,
            1.5,
            "5",
            None,
            True,
            False,
        ]

        for size in invalid_sizes:
            with self.subTest(size=size):
                with self.assertRaisesRegex(
                    ValueError,
                    "Batch size must be a positive integer",
                ):
                    EmployeeHistoryFactory.create_batch(size)

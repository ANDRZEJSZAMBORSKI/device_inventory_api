
import pytest

from django.utils import timezone

from inventory.models import Employee, EmployeeHistory, EmployeeHistoryEventType


@pytest.mark.django_db
class TestEmployeeHistoryFactoryBoy:

    def test_create_with_default_values(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        history = factory.create()

        assert isinstance(history, EmployeeHistory)
        assert history.pk is not None

        assert isinstance(history.employee, Employee)
        assert history.employee.pk is not None

        assert isinstance(history.actor, Employee)
        assert history.actor.pk is not None

        assert history.event_type == EmployeeHistoryEventType.CREATED
        assert history.description == "Description"
        assert history.details == {}
        assert history.created_at is not None

        assert EmployeeHistory.objects.filter(pk=history.pk).exists()

    def test_create_with_custom_employee_and_actor(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        employee = factory_boy_factories[Employee].create()
        actor = factory_boy_factories[Employee].create()

        history = factory.create(
            employee=employee,
            actor=actor,
        )

        assert history.employee == employee
        assert history.actor == actor
        assert history.employee_id == employee.pk
        assert history.actor_id == actor.pk

    def test_create_with_same_employee_and_actor(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        employee = factory_boy_factories[Employee].create()

        history = factory.create(
            employee=employee,
            actor=employee,
        )

        assert history.employee == employee
        assert history.actor == employee
        assert history.employee_id == history.actor_id

    @pytest.mark.parametrize(
        "field",
        ["employee", "actor"],
    )
    @pytest.mark.parametrize(
        "invalid_value",
        [None, "", "invalid", 123, [], {}],
    )
    def test_invalid_employee_or_actor_is_replaced(
        self,
        factory_boy_factories,
        field,
        invalid_value,
    ):
        factory = factory_boy_factories[EmployeeHistory]

        history = factory.create(**{field: invalid_value})

        value = getattr(history, field)

        assert isinstance(value, Employee)
        assert value.pk is not None
        assert Employee.objects.filter(pk=value.pk).exists()

    @pytest.mark.parametrize(
        "event_type",
        EmployeeHistoryEventType.values,
    )
    def test_create_with_every_valid_event_type(
        self,
        factory_boy_factories,
        event_type,
    ):
        factory = factory_boy_factories[EmployeeHistory]

        history = factory.create(event_type=event_type)

        assert history.event_type == event_type

    @pytest.mark.parametrize(
        "invalid_event_type",
        [
            None,
            "",
            "invalid_event",
            "CREATED",
            123,
            [],
            {},
        ],
    )
    def test_invalid_event_type_is_replaced(
        self,
        factory_boy_factories,
        invalid_event_type,
    ):
        factory = factory_boy_factories[EmployeeHistory]

        history = factory.create(event_type=invalid_event_type)

        assert history.event_type == EmployeeHistoryEventType.CREATED

    def test_create_with_custom_description(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        history = factory.create(description="  Employee created  ")

        assert history.description == "Employee created"

    def test_create_with_description_of_maximum_length(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[EmployeeHistory]

        description = "A" * 1000

        history = factory.create(description=description)

        assert history.description == description
        assert len(history.description) == 1000

    @pytest.mark.parametrize(
        "invalid_description",
        [
            None,
            "",
            " ",
            "     ",
            "\t\n ",
            123,
            [],
            {},
            "A" * 1001,
        ],
    )
    def test_invalid_description_is_replaced(
        self,
        factory_boy_factories,
        invalid_description,
    ):
        factory = factory_boy_factories[EmployeeHistory]

        history = factory.create(description=invalid_description)

        assert history.description == "Description"

    def test_create_with_custom_details(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        details = {
            "old_department": "IT",
            "new_department": "Security",
            "changed_by": {
                "source": "admin",
                "confirmed": True,
            },
            "tags": ["department", "employee"],
        }

        history = factory.create(details=details)

        assert history.details == details

    @pytest.mark.parametrize(
        "invalid_details",
        [
            None,
            "",
            "invalid",
            123,
            [],
            (),
            True,
        ],
    )
    def test_invalid_details_are_replaced(
        self,
        factory_boy_factories,
        invalid_details,
    ):
        factory = factory_boy_factories[EmployeeHistory]

        history = factory.create(details=invalid_details)

        assert history.details == {}

    def test_create_with_all_custom_values(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        employee = factory_boy_factories[Employee].create()
        actor = factory_boy_factories[Employee].create()

        details = {
            "old_job_title": "Junior Developer",
            "new_job_title": "Senior Developer",
        }

        history = factory.create(
            employee=employee,
            actor=actor,
            event_type=EmployeeHistoryEventType.JOB_TITLE_CHANGED,
            description="Job title changed",
            details=details,
        )

        assert history.employee == employee
        assert history.actor == actor
        assert history.event_type == EmployeeHistoryEventType.JOB_TITLE_CHANGED
        assert history.description == "Job title changed"
        assert history.details == details

    def test_created_at_is_set_automatically(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        before_creation = timezone.now()
        history = factory.create()
        after_creation = timezone.now()

        assert before_creation <= history.created_at <= after_creation

    def test_str_representation(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        history = factory.create()

        expected = (
            f"{history.employee.employee_id} | "
            f"{history.event_type} | "
            f"{history.created_at}"
        )

        assert str(history) == expected

    def test_created_object_can_be_retrieved_from_database(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[EmployeeHistory]

        history = factory.create(
            event_type=EmployeeHistoryEventType.PROFILE_UPDATED,
            description="Employee profile updated",
            details={"source": "test"},
        )

        saved_history = EmployeeHistory.objects.get(pk=history.pk)

        assert saved_history.employee_id == history.employee_id
        assert saved_history.actor_id == history.actor_id
        assert saved_history.event_type == history.event_type
        assert saved_history.description == history.description
        assert saved_history.details == history.details

    def test_create_batch(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        histories = factory.create_batch(5)

        assert len(histories) == 5

        history_ids = [history.pk for history in histories]

        assert len(set(history_ids)) == 5
        assert EmployeeHistory.objects.filter(pk__in=history_ids).count() == 5

        for history in histories:
            assert isinstance(history, EmployeeHistory)
            assert history.employee_id is not None
            assert history.actor_id is not None
            assert history.event_type == EmployeeHistoryEventType.CREATED
            assert history.description == "Description"
            assert history.details == {}

    def test_create_batch_with_custom_values(self, factory_boy_factories):
        factory = factory_boy_factories[EmployeeHistory]

        employee = factory_boy_factories[Employee].create()
        actor = factory_boy_factories[Employee].create()

        histories = factory.create_batch(
            3,
            employee=employee,
            actor=actor,
            event_type=EmployeeHistoryEventType.DEPARTMENT_CHANGED,
            description="Department changed",
            details={"source": "batch"},
        )

        assert len(histories) == 3

        for history in histories:
            assert history.employee == employee
            assert history.actor == actor
            assert history.event_type == EmployeeHistoryEventType.DEPARTMENT_CHANGED
            assert history.description == "Department changed"
            assert history.details == {"source": "batch"}

    @pytest.mark.parametrize(
        "size",
        [
            0,
            -1,
            -10,
            1.5,
            "5",
            None,
            True,
            False,
        ],
    )
    def test_create_batch_rejects_invalid_size(
        self,
        factory_boy_factories,
        size,
    ):
        factory = factory_boy_factories[EmployeeHistory]

        with pytest.raises(ValueError, match="Batch size must be a positive integer"):
            factory.create_batch(size)


import pytest
import re

from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.db.models.functions import Lower, Trim

from inventory.models import Department


@pytest.fixture
def office_factory(factory_boy_factories):
    return factory_boy_factories[Department]


@pytest.mark.django_db
class TestDepartmentFactory:

    # Basic creation

    def test_create_department(self, office_factory):
        department = office_factory.create()

        assert isinstance(department, Department)
        assert department.pk is not None
        assert department.code == "DEPARTMENT-1"
        assert department.name == "Department 1"
        assert department.is_active is True

    def test_create_department_with_custom_data(self, office_factory):
        department = office_factory.create(
            code="IT",
            name="Information Technology",
            is_active=False,
        )

        assert department.code == "IT"
        assert department.name == "Information Technology"
        assert department.is_active is False

    def test_create_department_with_custom_code(self, office_factory):
        department = office_factory.create(code="HR")

        assert department.code == "HR"
        assert department.name == "Department HR"

    def test_create_department_with_custom_name(self, office_factory):
        department = office_factory.create(
            name="Human Resources",
        )

        assert department.code == "DEPARTMENT-1"
        assert department.name == "Human Resources"

    def test_create_department_with_false_is_active(self, office_factory):
        department = office_factory.create(is_active=False)

        assert department.is_active is False

    def test_create_department_with_true_is_active(self, office_factory):
        department = office_factory.create(is_active=True)

        assert department.is_active is True

    # Invalid code values

    @pytest.mark.parametrize(
        "code",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            1.5,
            [],
            {},
            False,
        ],
    )
    def test_invalid_code_generates_default_code(self, code, office_factory):
        department = office_factory.create(code=code)

        assert re.fullmatch(
            r"DEPARTMENT-[0-9]+",
            department.code,
        )

        assert department.code != str(code)

    def test_missing_code_generates_default_code(self, office_factory):
        department = office_factory.create()

        assert department.code == "DEPARTMENT-1"

    def test_code_with_maximum_length(self, office_factory):
        code = "A" * 20

        department = office_factory.create(code=code)

        assert department.code == code

    @pytest.mark.parametrize(
        "code",
        [
            "A" * 21,
            "A" * 50,
            "A" * 100,
        ],
    )
    def test_code_exceeding_maximum_length_generates_default(self, code, office_factory):
        department = office_factory.create(code=code)

        assert re.fullmatch(
            r"DEPARTMENT-[0-9]+",
            department.code,
        )

    # Generated code numbering

    def test_generated_code_starts_at_one(self, office_factory):
        department = office_factory.create()

        assert department.code == "DEPARTMENT-1"

    def test_generated_code_increments(self, office_factory):
        first = office_factory.create()
        second = office_factory.create()

        assert first.code == "DEPARTMENT-1"
        assert second.code == "DEPARTMENT-2"

    def test_generated_code_uses_next_available_number(self, office_factory):
        Department.objects.create(
            code="DEPARTMENT-1",
            name="Existing department",
        )
        Department.objects.create(
            code="DEPARTMENT-2",
            name="Existing department 2",
        )

        department = office_factory.create()

        assert department.code == "DEPARTMENT-3"

    def test_explicit_free_generated_code_is_preserved(self, office_factory):
        department = office_factory.create(
            code="DEPARTMENT-15",
        )

        assert department.code == "DEPARTMENT-15"

    def test_explicit_generated_code_updates_counter(self, office_factory):
        office_factory.create(code="DEPARTMENT-15")

        department = office_factory.create()

        assert department.code == "DEPARTMENT-16"

    def test_conflicting_generated_code_gets_next_number(self, office_factory):
        Department.objects.create(
            code="DEPARTMENT-5",
            name="Existing department",
        )

        department = office_factory.create(
            code="DEPARTMENT-5",
        )

        assert department.code == "DEPARTMENT-6"

    def test_generated_code_skips_existing_numbers(self, office_factory):
        Department.objects.create(
            code="DEPARTMENT-1",
            name="Existing 1",
        )
        Department.objects.create(
            code="DEPARTMENT-3",
            name="Existing 3",
        )

        department = office_factory.create()

        assert department.code == "DEPARTMENT-4"

    def test_generated_code_after_prepopulated_database(self, office_factory):
        Department.objects.create(
            code="DEPARTMENT-50",
            name="Existing department",
        )

        department = office_factory.create()

        assert department.code == "DEPARTMENT-51"

    # Code uniqueness

    def test_duplicate_custom_code_generates_new_code(self, office_factory):
        office_factory.create(
            code="IT",
            name="IT department",
        )

        department = office_factory.create(
            code="IT",
            name="Another department",
        )

        assert department.code.startswith("DEPARTMENT-")
        assert department.code != "IT"

    def test_code_uniqueness_is_case_insensitive(self, office_factory):
        office_factory.create(
            code="Laptop",
            name="First",
        )

        department = office_factory.create(
            code="laptop",
            name="Second",
        )

        assert department.code.startswith("DEPARTMENT-")

    @pytest.mark.parametrize(
        "existing_code,new_code",
        [
            ("Laptop", "laptop"),
            ("Laptop", " LAPTOP "),
            (" LAPTOP ", "Laptop"),
            ("Android", " android "),
        ],
    )
    def test_case_and_whitespace_code_collisions(
        self,
        existing_code,
        new_code,
        office_factory,
    ):
        Department.objects.create(
            code=existing_code,
            name="Existing department",
        )

        department = office_factory.create(
            code=new_code,
        )

        assert department.code.startswith("DEPARTMENT-")

    def test_generated_code_is_unique(self, office_factory):
        departments = office_factory.create_batch(20)

        codes = [department.code for department in departments]

        assert len(codes) == len(set(codes))

    def test_repeated_creation_generates_unique_codes(self, office_factory):
        departments = [
            office_factory.create()
            for _ in range(20)
        ]

        codes = [department.code for department in departments]

        assert len(codes) == len(set(codes))

    # Name validation

    def test_missing_name_uses_default_name(self, office_factory):
        department = office_factory.create()

        assert department.name == "Department 1"

    def test_name_none_uses_code_based_name(self, office_factory):
        department = office_factory.create(name=None)

        assert department.name == "Department DEPARTMENT-1"

    @pytest.mark.parametrize(
        "name",
        [
            "",
            " ",
            "\t",
            "\n",
            123,
            1.5,
            [],
            {},
            False,
        ],
    )
    def test_invalid_name_uses_code_based_name(self, name, office_factory):
        department = office_factory.create(name=name)

        assert department.name == f"Department {department.code}"

    def test_name_with_maximum_length(self, office_factory):
        name = "A" * 100

        department = office_factory.create(name=name)

        assert department.name == name

    @pytest.mark.parametrize(
        "name",
        [
            "A" * 101,
            "A" * 150,
            "A" * 200,
        ],
    )
    def test_name_exceeding_maximum_length_uses_default(self, name, office_factory):
        department = office_factory.create(name=name)

        assert department.name == f"Department {department.code}"

    def test_invalid_name_with_custom_code(self, office_factory):
        department = office_factory.create(
            code="HR",
            name=None,
        )

        assert department.code == "HR"
        assert department.name == "Department HR"

    def test_missing_name_with_custom_code(self, office_factory):
        department = office_factory.create(code="FIN")

        assert department.name == "Department FIN"

    def test_invalid_name_with_explicit_generated_code(self, office_factory):
        department = office_factory.create(
            code="DEPARTMENT-15",
            name=None,
        )

        assert department.code == "DEPARTMENT-15"
        assert department.name == "Department DEPARTMENT-15"

    # is_active validation

    @pytest.mark.parametrize(
        "is_active",
        [
            None,
            0,
            1,
            "",
            "True",
            "False",
            [],
            {},
        ],
    )
    def test_invalid_is_active_uses_true(self, is_active, office_factory):
        department = office_factory.create(
            is_active=is_active,
        )

        assert department.is_active is True

    # Batch creation

    @pytest.mark.parametrize(
        "size",
        [1, 2, 5, 10, 25],
    )
    def test_create_batch(self, size, office_factory):
        departments = office_factory.create_batch(size)

        assert len(departments) == size
        assert all(
            isinstance(department, Department)
            for department in departments
        )
        assert all(
            department.pk is not None
            for department in departments
        )

        codes = [department.code for department in departments]

        assert len(codes) == len(set(codes))

    def test_create_batch_with_custom_names(self, office_factory):
        departments = office_factory.create_batch(
            3,
            is_active=False,
        )

        assert len(departments) == 3
        assert all(
            department.is_active is False
            for department in departments
        )

    def test_create_batch_preserves_database_records(self, office_factory):
        existing = office_factory.create()

        created = office_factory.create_batch(5)

        assert Department.objects.count() == 6
        assert Department.objects.filter(pk=existing.pk).exists()

        assert len(created) == 5

    # Database uniqueness constraints

    def test_database_rejects_duplicate_code(self, office_factory):
        Department.objects.create(
            code="Laptop",
            name="First",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Department.objects.create(
                    code="laptop",
                    name="Second",
                )

    def test_database_rejects_empty_code(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Department.objects.create(
                    code="",
                    name="Department",
                )

    def test_database_rejects_empty_name(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Department.objects.create(
                    code="VALID",
                    name="",
                )

    # Retry behavior

    def test_factory_retries_after_integrity_error(self, office_factory):
        original_create = Department.objects.create
        calls = 0

        def create_with_one_failure(*args, **kwargs):
            nonlocal calls

            calls += 1

            if calls == 1:
                raise IntegrityError("Simulated integrity error")

            return original_create(*args, **kwargs)

        with patch.object(
            Department.objects,
            "create",
            side_effect=create_with_one_failure,
        ):
            department = office_factory.create(
                code="CUSTOM",
                name="Custom department",
            )

        assert calls == 2
        assert department.code == "CUSTOM"
        assert department.name == "Custom department"

    def test_factory_recomputes_data_after_integrity_error(self, office_factory):
        original_prepare = office_factory._prepare_department_data
        calls = 0

        def prepare_with_competing_insert(
            model_class,
            *args,
            **kwargs,
        ):
            nonlocal calls

            calls += 1

            prepared = original_prepare(
                model_class,
                *args,
                **kwargs,
            )

            if calls == 1:
                original_create = model_class.objects.create

                original_create(
                    code=prepared["code"],
                    name="Competing department",
                )

            return prepared

        with patch.object(
            office_factory,
            "_prepare_department_data",
            side_effect=prepare_with_competing_insert,
        ):
            department = office_factory.create(
                code="DEPARTMENT-1",
            )

        assert calls >= 2
        assert department.code != "DEPARTMENT-1"
        assert Department.objects.filter(
            code="DEPARTMENT-1",
        ).exists()

    # Database persistence

    def test_created_department_is_saved(self, office_factory):
        department = office_factory.create()

        assert Department.objects.filter(
            pk=department.pk,
        ).exists()

    def test_created_department_can_be_reloaded(self, office_factory):
        department = office_factory.create(
            code="RELOAD",
            name="Reload test",
            is_active=False,
        )

        reloaded = Department.objects.get(pk=department.pk)

        assert reloaded.code == "RELOAD"
        assert reloaded.name == "Reload test"
        assert reloaded.is_active is False

    def test_factory_creates_expected_number_of_records(self, office_factory):
        office_factory.create_batch(10)

        assert Department.objects.count() == 10

    def test_custom_names_are_preserved(self, office_factory):
        names = [
            "Human Resources",
            "Finance",
            "Information Technology",
        ]

        departments = [
            office_factory.create(name=name)
            for name in names
        ]

        assert [department.name for department in departments] == names

    def test_create_batch_zero_raises_error(self, factory_boy_factories):
        with pytest.raises((ValueError, AssertionError)):
            factory_boy_factories[Department].create_batch(0)
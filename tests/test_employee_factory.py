
import re
from unittest.mock import patch

import pytest

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from inventory.models import Employee, Department, Office

from tests.factory_boy_factories import (
    DepartmentFactory as DepartmentFactoryBoy,
    OfficeFactory as OfficeFactoryBoy,
)


@pytest.fixture
def employee_factory(factory_boy_factories):
    return factory_boy_factories[Employee]


@pytest.mark.django_db
class TestEmployeeFactory:

    # ---------------------------------------------------------
    # Basic creation
    # ---------------------------------------------------------

    def test_create_employee_with_defaults(self, employee_factory):
        employee = employee_factory.create()

        assert isinstance(employee, Employee)
        assert employee.employee_id == "EMPLOYEE-1"
        assert employee.first_name == "Employee 1"
        assert employee.last_name == "Employee 1"
        assert employee.email == "employee_1@org.org"
        assert employee.job_title == "Job title 1"
        assert isinstance(employee.department, Department)
        assert isinstance(employee.office, Office)
        assert employee.is_active is True

    def test_create_employee_persists_in_database(self, employee_factory):
        employee = employee_factory.create()

        assert Employee.objects.filter(pk=employee.pk).exists()

    def test_create_multiple_employees(self, employee_factory):
        employees = employee_factory.create_batch(5)

        assert len(employees) == 5
        assert Employee.objects.count() == 5
        assert len({employee.employee_id for employee in employees}) == 5
        assert len({employee.email for employee in employees}) == 5

    def test_create_employee_with_custom_data(self, employee_factory):
        department = DepartmentFactoryBoy.create()
        office = OfficeFactoryBoy.create()

        employee = employee_factory.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john.smith@example.com",
            department=department,
            job_title="Developer",
            office=office,
            is_active=False,
        )

        assert employee.employee_id == "EMP-001"
        assert employee.first_name == "John"
        assert employee.last_name == "Smith"
        assert employee.email == "john.smith@example.com"
        assert employee.department == department
        assert employee.job_title == "Developer"
        assert employee.office == office
        assert employee.is_active is False

    # ---------------------------------------------------------
    # Employee ID generation
    # ---------------------------------------------------------

    @pytest.mark.parametrize(
        "employee_id",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            123.45,
            False,
            [],
            {},
        ],
    )
    def test_invalid_employee_id_generates_new_id(
        self, employee_factory, employee_id
    ):
        employee = employee_factory.create(employee_id=employee_id)

        assert re.fullmatch(
            r"EMPLOYEE-[0-9]+",
            employee.employee_id,
        )

    @pytest.mark.parametrize("length", [21, 50, 100])
    def test_too_long_employee_id_generates_new_id(
        self, employee_factory, length
    ):
        employee = employee_factory.create(
            employee_id="A" * length
        )

        assert re.fullmatch(
            r"EMPLOYEE-[0-9]+",
            employee.employee_id,
        )

    def test_employee_id_with_maximum_length_is_preserved(
        self, employee_factory
    ):
        employee_id = "A" * 20

        employee = employee_factory.create(
            employee_id=employee_id
        )

        assert employee.employee_id == employee_id

    def test_custom_employee_id_is_preserved(self, employee_factory):
        employee = employee_factory.create(
            employee_id="EMP-100"
        )

        assert employee.employee_id == "EMP-100"

    def test_generated_employee_id_increments(self, employee_factory):
        first = employee_factory.create()
        second = employee_factory.create()
        third = employee_factory.create()

        assert first.employee_id == "EMPLOYEE-1"
        assert second.employee_id == "EMPLOYEE-2"
        assert third.employee_id == "EMPLOYEE-3"

    def test_generated_employee_id_uses_existing_maximum(
        self, employee_factory
    ):
        department = DepartmentFactoryBoy.create()
        office = OfficeFactoryBoy.create()

        Employee.objects.create(
            employee_id="EMPLOYEE-20",
            first_name="Existing",
            last_name="Employee",
            email="existing20@example.com",
            department=department,
            job_title="Developer",
            office=office,
        )

        employee = employee_factory.create()

        assert employee.employee_id == "EMPLOYEE-21"

    def test_generated_employee_id_uses_maximum_not_first_gap(
        self, employee_factory
    ):
        department = DepartmentFactoryBoy.create()
        office = OfficeFactoryBoy.create()

        for number in [1, 3, 5]:
            Employee.objects.create(
                employee_id=f"EMPLOYEE-{number}",
                first_name=f"First{number}",
                last_name=f"Last{number}",
                email=f"existing{number}@example.com",
                department=department,
                job_title="Developer",
                office=office,
            )

        employee = employee_factory.create()

        assert employee.employee_id == "EMPLOYEE-6"

    def test_explicit_free_generated_employee_id_is_preserved(
        self, employee_factory
    ):
        employee = employee_factory.create(
            employee_id="EMPLOYEE-50"
        )

        assert employee.employee_id == "EMPLOYEE-50"

    def test_next_generated_id_after_explicit_number(
        self, employee_factory
    ):
        employee_factory.create(employee_id="EMPLOYEE-50")

        employee = employee_factory.create()

        assert employee.employee_id == "EMPLOYEE-51"

    def test_duplicate_employee_id_generates_new_id(
        self, employee_factory
    ):
        employee_factory.create(employee_id="EMP-001")

        employee = employee_factory.create(
            employee_id="EMP-001"
        )

        assert employee.employee_id != "EMP-001"
        assert re.fullmatch(
            r"EMPLOYEE-[0-9]+",
            employee.employee_id,
        )

    def test_employee_id_collision_is_case_insensitive(
        self, employee_factory
    ):
        employee_factory.create(employee_id="EMP-ABC")

        employee = employee_factory.create(
            employee_id="emp-abc"
        )

        assert employee.employee_id != "emp-abc"

    def test_generated_employee_id_collision_is_resolved(
        self, employee_factory
    ):
        employee_factory.create(employee_id="EMPLOYEE-5")

        employee = employee_factory.create(
            employee_id="EMPLOYEE-5"
        )

        assert employee.employee_id == "EMPLOYEE-6"

    # ---------------------------------------------------------
    # First name
    # ---------------------------------------------------------

    @pytest.mark.parametrize(
        "first_name",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            123.45,
            False,
            [],
            {},
        ],
    )
    def test_invalid_first_name_uses_fallback(
        self, employee_factory, first_name
    ):
        employee = employee_factory.create(
            employee_id="EMP-001",
            first_name=first_name,
        )

        assert employee.first_name == "Employee EMP-001"

    def test_first_name_with_maximum_length_is_preserved(
        self, employee_factory
    ):
        first_name = "A" * 100

        employee = employee_factory.create(
            first_name=first_name
        )

        assert employee.first_name == first_name

    def test_first_name_over_maximum_length_uses_fallback(
        self, employee_factory
    ):
        employee = employee_factory.create(
            employee_id="EMP-001",
            first_name="A" * 101,
        )

        assert employee.first_name == "Employee EMP-001"

    def test_custom_first_name_is_preserved(self, employee_factory):
        employee = employee_factory.create(
            first_name="Alice"
        )

        assert employee.first_name == "Alice"

    # ---------------------------------------------------------
    # Last name
    # ---------------------------------------------------------

    @pytest.mark.parametrize(
        "last_name",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            123.45,
            False,
            [],
            {},
        ],
    )
    def test_invalid_last_name_uses_fallback(
        self, employee_factory, last_name
    ):
        employee = employee_factory.create(
            employee_id="EMP-001",
            last_name=last_name,
        )

        assert employee.last_name == "Employee EMP-001"

    def test_last_name_with_maximum_length_is_preserved(
        self, employee_factory
    ):
        last_name = "B" * 100

        employee = employee_factory.create(
            last_name=last_name
        )

        assert employee.last_name == last_name

    def test_last_name_over_maximum_length_uses_fallback(
        self, employee_factory
    ):
        employee = employee_factory.create(
            employee_id="EMP-001",
            last_name="B" * 101,
        )

        assert employee.last_name == "Employee EMP-001"

    def test_custom_last_name_is_preserved(self, employee_factory):
        employee = employee_factory.create(
            last_name="Brown"
        )

        assert employee.last_name == "Brown"

    # ---------------------------------------------------------
    # Email validation
    # ---------------------------------------------------------

    @pytest.mark.parametrize(
        "email",
        [
            "john@example.com",
            "john.doe@example.org",
            "john+test@example.com",
            "john_doe@example.co.uk",
            "JOHN@EXAMPLE.COM",
        ],
    )
    def test_valid_email_is_preserved(
        self, employee_factory, email
    ):
        employee = employee_factory.create(email=email)

        assert employee.email == email

    @pytest.mark.parametrize(
        "email",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            "not-an-email",
            "john.example.com",
            "@example.com",
            "john@",
            "john@@example.com",
            "john example@example.com",
            "john@example",
            123,
            123.45,
            False,
            [],
            {},
        ],
    )
    def test_invalid_email_generates_fallback(
        self, employee_factory, email
    ):
        employee = employee_factory.create(
            employee_id="EMP-001",
            email=email,
        )

        assert employee.email == "employee_EMP-001@org.org"

    def test_email_with_maximum_length_is_valid(self, employee_factory):
        local_part = "a" * 64
        domain_part = ".".join([
            "b" * 63,
            "c" * 63,
            "d" * 61,
        ])
        email = f"{local_part}@{domain_part}"

        assert len(email) == 254
        assert employee_factory._is_valid_email(email) is True

    def test_email_over_maximum_length_is_invalid(self, employee_factory):
        local_part = "a" * 64
        domain_part = ".".join([
            "b" * 63,
            "c" * 63,
            "d" * 62,
        ])
        email = f"{local_part}@{domain_part}"

        assert len(email) == 255
        assert employee_factory._is_valid_email(email) is False

    def test_email_validator_rejects_non_string_values(self, employee_factory):
        for value in [None, 123, 123.45, False, [], {}]:
            assert employee_factory._is_valid_email(value) is False

    def test_email_validator_accepts_valid_email(self, employee_factory):
        assert employee_factory._is_valid_email(
            "john@example.com"
        ) is True

    def test_email_validator_rejects_invalid_email(self, employee_factory):
        assert employee_factory._is_valid_email(
            "not-an-email"
        ) is False

    def test_duplicate_email_generates_new_email(
        self, employee_factory
    ):
        employee_factory.create(
            employee_id="EMP-001",
            email="john@example.com",
        )

        employee = employee_factory.create(
            employee_id="EMP-002",
            email="john@example.com",
        )

        assert employee.email == "employee_EMP-002@org.org"

    def test_email_collision_is_case_insensitive(
        self, employee_factory
    ):
        employee_factory.create(
            employee_id="EMP-001",
            email="john@example.com",
        )

        employee = employee_factory.create(
            employee_id="EMP-002",
            email="JOHN@EXAMPLE.COM",
        )

        assert employee.email == "employee_EMP-002@org.org"

    def test_email_collision_with_outer_spaces(
        self, employee_factory
    ):
        employee_factory.create(
            employee_id="EMP-001",
            email="john@example.com",
        )

        employee = employee_factory.create(
            employee_id="EMP-002",
            email=" john@example.com ",
        )

        assert employee.email != "john@example.com"

    def test_generated_emails_are_unique(self, employee_factory):
        employees = employee_factory.create_batch(10)

        emails = [employee.email for employee in employees]

        assert len(emails) == len(set(emails))

    def test_missing_email_with_generated_id_uses_numeric_email(
        self, employee_factory
    ):
        employee = employee_factory.create()

        assert employee.employee_id == "EMPLOYEE-1"
        assert employee.email == "employee_1@org.org"

    def test_missing_email_with_custom_id_uses_id_based_email(
        self, employee_factory
    ):
        employee = employee_factory.create(
            employee_id="EMP-100"
        )

        assert employee.email == "employee_EMP-100@org.org"

    def test_invalid_email_with_generated_id_uses_id_based_email(
        self, employee_factory
    ):
        employee = employee_factory.create(
            email="invalid-email"
        )

        assert employee.email == "employee_EMPLOYEE-1@org.org"

    # ---------------------------------------------------------
    # Job title
    # ---------------------------------------------------------

    @pytest.mark.parametrize(
        "job_title",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            123.45,
            False,
            [],
            {},
        ],
    )
    def test_invalid_job_title_uses_fallback(
        self, employee_factory, job_title
    ):
        employee = employee_factory.create(
            employee_id="EMP-001",
            job_title=job_title,
        )

        assert employee.job_title == "Job title EMP-001"

    def test_job_title_with_maximum_length_is_preserved(
        self, employee_factory
    ):
        job_title = "A" * 100

        employee = employee_factory.create(
            job_title=job_title
        )

        assert employee.job_title == job_title

    def test_job_title_over_maximum_length_uses_fallback(
        self, employee_factory
    ):
        employee = employee_factory.create(
            employee_id="EMP-001",
            job_title="A" * 101,
        )

        assert employee.job_title == "Job title EMP-001"

    def test_custom_job_title_is_preserved(self, employee_factory):
        employee = employee_factory.create(
            job_title="Senior Developer"
        )

        assert employee.job_title == "Senior Developer"

    # ---------------------------------------------------------
    # Department foreign key
    # ---------------------------------------------------------

    def test_department_is_created_automatically(
        self, employee_factory
    ):
        employee = employee_factory.create()

        assert isinstance(employee.department, Department)
        assert Department.objects.filter(
            pk=employee.department.pk
        ).exists()

    def test_existing_department_is_preserved(
        self, employee_factory
    ):
        department = DepartmentFactoryBoy.create()

        employee = employee_factory.create(
            department=department
        )

        assert employee.department == department

    def test_none_department_creates_new_department(
        self, employee_factory
    ):
        employee = employee_factory.create(
            department=None
        )

        assert isinstance(employee.department, Department)

    @pytest.mark.parametrize(
        "department",
        [
            "Department",
            123,
            123.45,
            False,
            [],
            {},
        ],
    )
    def test_invalid_department_creates_new_department(
        self, employee_factory, department
    ):
        employee = employee_factory.create(
            department=department
        )

        assert isinstance(employee.department, Department)

    def test_existing_department_is_not_duplicated(
        self, employee_factory
    ):
        department = DepartmentFactoryBoy.create()
        count_before = Department.objects.count()

        employee_factory.create(
            department=department
        )

        assert Department.objects.count() == count_before

    # ---------------------------------------------------------
    # Office foreign key
    # ---------------------------------------------------------

    def test_office_is_created_automatically(self, employee_factory):
        employee = employee_factory.create()

        assert isinstance(employee.office, Office)
        assert Office.objects.filter(
            pk=employee.office.pk
        ).exists()

    def test_existing_office_is_preserved(self, employee_factory):
        office = OfficeFactoryBoy.create()

        employee = employee_factory.create(
            office=office
        )

        assert employee.office == office

    def test_none_office_creates_new_office(self, employee_factory):
        employee = employee_factory.create(
            office=None
        )

        assert isinstance(employee.office, Office)

    @pytest.mark.parametrize(
        "office",
        [
            "Office",
            123,
            123.45,
            False,
            [],
            {},
        ],
    )
    def test_invalid_office_creates_new_office(
        self, employee_factory, office
    ):
        employee = employee_factory.create(
            office=office
        )

        assert isinstance(employee.office, Office)

    def test_existing_office_is_not_duplicated(self, employee_factory):
        office = OfficeFactoryBoy.create()
        count_before = Office.objects.count()

        employee_factory.create(
            office=office
        )

        assert Office.objects.count() == count_before

    # ---------------------------------------------------------
    # is_active
    # ---------------------------------------------------------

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
    def test_invalid_is_active_uses_true(
        self, employee_factory, is_active
    ):
        employee = employee_factory.create(
            is_active=is_active
        )

        assert employee.is_active is True

    def test_is_active_false_is_preserved(self, employee_factory):
        employee = employee_factory.create(
            is_active=False
        )

        assert employee.is_active is False

    def test_is_active_true_is_preserved(self, employee_factory):
        employee = employee_factory.create(
            is_active=True
        )

        assert employee.is_active is True

    # ---------------------------------------------------------
    # Database constraints
    # ---------------------------------------------------------

    def test_database_rejects_duplicate_employee_id(
        self, employee_factory
    ):
        employee = employee_factory.create(
            employee_id="EMP-001"
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Employee.objects.create(
                    employee_id=employee.employee_id,
                    first_name="Another",
                    last_name="Employee",
                    email="another@example.com",
                    department=employee.department,
                    job_title="Developer",
                    office=employee.office,
                )

    def test_database_rejects_case_insensitive_employee_id_duplicate(
        self, employee_factory
    ):
        employee = employee_factory.create(
            employee_id="EMP-ABC"
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Employee.objects.create(
                    employee_id="emp-abc",
                    first_name="Another",
                    last_name="Employee",
                    email="another@example.com",
                    department=employee.department,
                    job_title="Developer",
                    office=employee.office,
                )

    def test_database_rejects_duplicate_email(self, employee_factory):
        employee = employee_factory.create(
            email="john@example.com"
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Employee.objects.create(
                    employee_id="EMP-999",
                    first_name="Another",
                    last_name="Employee",
                    email=employee.email,
                    department=employee.department,
                    job_title="Developer",
                    office=employee.office,
                )

    def test_database_rejects_case_insensitive_email_duplicate(
        self, employee_factory
    ):
        employee = employee_factory.create(
            email="john@example.com"
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Employee.objects.create(
                    employee_id="EMP-999",
                    first_name="Another",
                    last_name="Employee",
                    email="JOHN@EXAMPLE.COM",
                    department=employee.department,
                    job_title="Developer",
                    office=employee.office,
                )

    @pytest.mark.parametrize(
        "field",
        [
            "employee_id",
            "first_name",
            "last_name",
            "email",
            "job_title",
        ],
    )
    def test_database_rejects_empty_required_fields(
        self, employee_factory, field
    ):
        employee = employee_factory.create()

        data = {
            "employee_id": "EMP-999",
            "first_name": "Test",
            "last_name": "Employee",
            "email": "test999@example.com",
            "department": employee.department,
            "job_title": "Developer",
            "office": employee.office,
        }

        data[field] = ""

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Employee.objects.create(**data)

    def test_database_rejects_missing_department(self, employee_factory):
        employee = employee_factory.create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Employee.objects.create(
                    employee_id="EMP-999",
                    first_name="Test",
                    last_name="Employee",
                    email="test999@example.com",
                    department_id=None,
                    job_title="Developer",
                    office=employee.office,
                )

    def test_database_rejects_missing_office(self, employee_factory):
        employee = employee_factory.create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Employee.objects.create(
                    employee_id="EMP-999",
                    first_name="Test",
                    last_name="Employee",
                    email="test999@example.com",
                    department=employee.department,
                    job_title="Developer",
                    office_id=None,
                )

    # ---------------------------------------------------------
    # Foreign key protection
    # ---------------------------------------------------------

    def test_department_protected_from_deletion(self, employee_factory):
        employee = employee_factory.create()

        with pytest.raises(ProtectedError):
            employee.department.delete()

    def test_office_protected_from_deletion(self, employee_factory):
        employee = employee_factory.create()

        with pytest.raises(ProtectedError):
            employee.office.delete()

    # ---------------------------------------------------------
    # IntegrityError retry behavior
    # ---------------------------------------------------------

    def test_factory_retries_after_integrity_error(
        self, employee_factory
    ):
        real_create = Employee.objects.create
        calls = 0

        def create_with_retry(*args, **kwargs):
            nonlocal calls
            calls += 1

            if calls == 1:
                raise IntegrityError("Simulated integrity error")

            return real_create(*args, **kwargs)

        with patch.object(
            Employee.objects,
            "create",
            side_effect=create_with_retry,
        ) as mocked_create:
            employee = employee_factory.create(
                employee_id="EMP-RETRY",
                first_name="Retry",
                last_name="Test",
                email="retry@example.com",
                job_title="Developer",
            )

        assert mocked_create.call_count == 2
        assert employee.employee_id == "EMP-RETRY"
        assert employee.email == "retry@example.com"
        assert employee.first_name == "Retry"

    def test_factory_recomputes_duplicate_email(
        self, employee_factory
    ):
        existing = employee_factory.create(
            employee_id="EMP-EXISTING",
            email="duplicate@example.com",
        )

        employee = employee_factory.create(
            employee_id="EMP-NEW",
            email="duplicate@example.com",
        )

        assert employee.email == "employee_EMP-NEW@org.org"
        assert employee.email != existing.email

    # ---------------------------------------------------------
    # Ordering and string representation
    # ---------------------------------------------------------

    def test_employee_string_representation(self, employee_factory):
        employee = employee_factory.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
        )

        result = str(employee)

        assert "EMP-001" in result
        assert "John" in result
        assert "Smith" in result
        assert "Office:" in result
        assert "Department:" in result

    def test_employee_ordering(self, employee_factory):
        department = DepartmentFactoryBoy.create()
        office = OfficeFactoryBoy.create()

        employee_factory.create(
            employee_id="EMP-003",
            first_name="Zack",
            last_name="Brown",
            email="zack@example.com",
            department=department,
            office=office,
        )

        employee_factory.create(
            employee_id="EMP-002",
            first_name="Alice",
            last_name="Smith",
            email="alice@example.com",
            department=department,
            office=office,
        )

        employee_factory.create(
            employee_id="EMP-001",
            first_name="Alice",
            last_name="Brown",
            email="alicebrown@example.com",
            department=department,
            office=office,
        )

        employees = list(Employee.objects.all())

        assert [employee.employee_id for employee in employees] == [
            "EMP-001",
            "EMP-002",
            "EMP-003",
        ]

    def test_create_batch_zero_raises_error(self, factory_boy_factories):
        with pytest.raises((ValueError, AssertionError)):
            factory_boy_factories[Employee].create_batch(0)
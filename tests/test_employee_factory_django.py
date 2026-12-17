
import re
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from inventory.models import Employee, Department, Office

from tests.factory_boy_factories.employee_factory import EmployeeFactory
from tests.factory_boy_factories import (
    DepartmentFactory as DepartmentFactoryBoy,
    OfficeFactory as OfficeFactoryBoy,
)


class TestEmployeeFactoryBoy(TestCase):

    def setUp(self):
        self.factory = EmployeeFactory

    # ---------------------------------------------------------
    # Basic creation
    # ---------------------------------------------------------

    def test_create_employee_with_defaults(self):
        employee = self.factory.create()

        self.assertIsInstance(employee, Employee)
        self.assertEqual(employee.employee_id, "EMPLOYEE-1")
        self.assertEqual(employee.first_name, "Employee 1")
        self.assertEqual(employee.last_name, "Employee 1")
        self.assertEqual(employee.email, "employee_1@org.org")
        self.assertEqual(employee.job_title, "Job title 1")
        self.assertIsInstance(employee.department, Department)
        self.assertIsInstance(employee.office, Office)
        self.assertIs(employee.is_active, True)

    def test_create_employee_persists_in_database(self):
        employee = self.factory.create()

        self.assertTrue(
            Employee.objects.filter(pk=employee.pk).exists()
        )

    def test_create_multiple_employees(self):
        employees = self.factory.create_batch(5)

        self.assertEqual(len(employees), 5)
        self.assertEqual(Employee.objects.count(), 5)

        self.assertEqual(
            len({employee.employee_id for employee in employees}),
            5,
        )

        self.assertEqual(
            len({employee.email for employee in employees}),
            5,
        )

    def test_create_employee_with_custom_data(self):
        department = DepartmentFactoryBoy.create()
        office = OfficeFactoryBoy.create()

        employee = self.factory.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john.smith@example.com",
            department=department,
            job_title="Developer",
            office=office,
            is_active=False,
        )

        self.assertEqual(employee.employee_id, "EMP-001")
        self.assertEqual(employee.first_name, "John")
        self.assertEqual(employee.last_name, "Smith")
        self.assertEqual(employee.email, "john.smith@example.com")
        self.assertEqual(employee.department, department)
        self.assertEqual(employee.job_title, "Developer")
        self.assertEqual(employee.office, office)
        self.assertIs(employee.is_active, False)

    # ---------------------------------------------------------
    # Employee ID generation
    # ---------------------------------------------------------

    def test_invalid_employee_id_generates_new_id(self):
        invalid_values = [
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
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                employee = self.factory.create(employee_id=value)

                self.assertRegex(
                    employee.employee_id,
                    r"^EMPLOYEE-[0-9]+$",
                )

    def test_too_long_employee_id_generates_new_id(self):
        for length in [21, 50, 100]:
            with self.subTest(length=length):
                employee = self.factory.create(
                    employee_id="A" * length
                )

                self.assertRegex(
                    employee.employee_id,
                    r"^EMPLOYEE-[0-9]+$",
                )

    def test_employee_id_with_maximum_length_is_preserved(self):
        employee_id = "A" * 20

        employee = self.factory.create(
            employee_id=employee_id
        )

        self.assertEqual(employee.employee_id, employee_id)

    def test_custom_employee_id_is_preserved(self):
        employee = self.factory.create(
            employee_id="EMP-100"
        )

        self.assertEqual(employee.employee_id, "EMP-100")

    def test_generated_employee_id_increments(self):
        first = self.factory.create()
        second = self.factory.create()
        third = self.factory.create()

        self.assertEqual(first.employee_id, "EMPLOYEE-1")
        self.assertEqual(second.employee_id, "EMPLOYEE-2")
        self.assertEqual(third.employee_id, "EMPLOYEE-3")

    def test_generated_employee_id_uses_existing_maximum(self):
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

        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-21")

    def test_generated_employee_id_uses_maximum_not_first_gap(self):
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

        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-6")

    def test_explicit_free_generated_employee_id_is_preserved(self):
        employee = self.factory.create(
            employee_id="EMPLOYEE-50"
        )

        self.assertEqual(employee.employee_id, "EMPLOYEE-50")

    def test_next_generated_id_after_explicit_number(self):
        self.factory.create(employee_id="EMPLOYEE-50")

        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-51")

    def test_duplicate_employee_id_generates_new_id(self):
        self.factory.create(employee_id="EMP-001")

        employee = self.factory.create(
            employee_id="EMP-001"
        )

        self.assertNotEqual(employee.employee_id, "EMP-001")
        self.assertRegex(
            employee.employee_id,
            r"^EMPLOYEE-[0-9]+$",
        )

    def test_employee_id_collision_is_case_insensitive(self):
        self.factory.create(employee_id="EMP-ABC")

        employee = self.factory.create(
            employee_id="emp-abc"
        )

        self.assertNotEqual(employee.employee_id, "emp-abc")

    def test_generated_employee_id_collision_is_resolved(self):
        self.factory.create(employee_id="EMPLOYEE-5")

        employee = self.factory.create(
            employee_id="EMPLOYEE-5"
        )

        self.assertEqual(employee.employee_id, "EMPLOYEE-6")

    # ---------------------------------------------------------
    # First name
    # ---------------------------------------------------------

    def test_invalid_first_name_uses_fallback(self):
        invalid_values = [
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
        ]

        for index, value in enumerate(invalid_values, start=1):
            with self.subTest(value=value):
                employee_id = f"EMP-{index:03d}"

                employee = self.factory.create(
                    employee_id=employee_id,
                    first_name=value,
                )

                self.assertEqual(
                    employee.first_name,
                    f"Employee {employee_id}",
                )
                self.assertEqual(employee.employee_id, employee_id)
                
    def test_first_name_with_maximum_length_is_preserved(self):
        first_name = "A" * 100

        employee = self.factory.create(
            first_name=first_name
        )

        self.assertEqual(employee.first_name, first_name)

    def test_first_name_over_maximum_length_uses_fallback(self):
        employee = self.factory.create(
            employee_id="EMP-001",
            first_name="A" * 101,
        )

        self.assertEqual(
            employee.first_name,
            "Employee EMP-001",
        )

    def test_custom_first_name_is_preserved(self):
        employee = self.factory.create(
            first_name="Alice"
        )

        self.assertEqual(employee.first_name, "Alice")

    # ---------------------------------------------------------
    # Last name
    # ---------------------------------------------------------

    def test_invalid_last_name_uses_fallback(self):
        invalid_values = [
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
        ]

        for index, value in enumerate(invalid_values, start=1):
            with self.subTest(value=value):
                employee_id = f"EMP-{index:03d}"

                employee = self.factory.create(
                    employee_id=employee_id,
                    last_name=value,
                )

                self.assertEqual(
                    employee.last_name,
                    f"Employee {employee_id}",
                )
                self.assertEqual(employee.employee_id, employee_id)

    def test_last_name_with_maximum_length_is_preserved(self):
        last_name = "B" * 100

        employee = self.factory.create(
            last_name=last_name
        )

        self.assertEqual(employee.last_name, last_name)

    def test_last_name_over_maximum_length_uses_fallback(self):
        employee = self.factory.create(
            employee_id="EMP-001",
            last_name="B" * 101,
        )

        self.assertEqual(
            employee.last_name,
            "Employee EMP-001",
        )

    def test_custom_last_name_is_preserved(self):
        employee = self.factory.create(
            last_name="Brown"
        )

        self.assertEqual(employee.last_name, "Brown")

    # ---------------------------------------------------------
    # Email validation
    # ---------------------------------------------------------

    def test_valid_emails_are_preserved(self):
        valid_values = [
            "john@example.com",
            "john.doe@example.org",
            "john+test@example.com",
            "john_doe@example.co.uk",
            "JANE@EXAMPLE.COM",
        ]

        for index, value in enumerate(valid_values, start=1):
            with self.subTest(email=value):
                employee = self.factory.create(
                    employee_id=f"EMP-{index:03d}",
                    email=value,
                )

                self.assertEqual(employee.email, value)

    def test_invalid_emails_generate_fallback(self):
        invalid_values = [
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
        ]

        for index, value in enumerate(invalid_values, start=1):
            with self.subTest(email=value):
                employee_id = f"EMP-{index:03d}"

                employee = self.factory.create(
                    employee_id=employee_id,
                    email=value,
                )

                self.assertEqual(
                    employee.email,
                    f"employee_{employee_id}@org.org",
                )
                self.assertEqual(employee.employee_id, employee_id)

    def test_email_with_maximum_length_is_valid(self):
        local_part = "a" * 64
        domain_part = ".".join([
            "b" * 63,
            "c" * 63,
            "d" * 61,
        ])
        email = f"{local_part}@{domain_part}"

        self.assertEqual(len(email), 254)
        self.assertTrue(
            self.factory._is_valid_email(email)
        )

    def test_email_over_maximum_length_is_invalid(self):
        local_part = "a" * 64
        domain_part = ".".join([
            "b" * 63,
            "c" * 63,
            "d" * 62,
        ])
        email = f"{local_part}@{domain_part}"

        self.assertEqual(len(email), 255)
        self.assertFalse(
            self.factory._is_valid_email(email)
        )

    def test_email_validator_rejects_non_string_values(self):
        invalid_values = [
            None,
            123,
            123.45,
            False,
            [],
            {},
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                self.assertFalse(
                    self.factory._is_valid_email(value)
                )

    def test_email_validator_accepts_valid_email(self):
        self.assertTrue(
            self.factory._is_valid_email(
                "john@example.com"
            )
        )

    def test_email_validator_rejects_invalid_email(self):
        self.assertFalse(
            self.factory._is_valid_email(
                "not-an-email"
            )
        )

    def test_duplicate_email_generates_new_email(self):
        self.factory.create(
            employee_id="EMP-001",
            email="john@example.com",
        )

        employee = self.factory.create(
            employee_id="EMP-002",
            email="john@example.com",
        )

        self.assertEqual(
            employee.email,
            "employee_EMP-002@org.org",
        )

    def test_email_collision_is_case_insensitive(self):
        self.factory.create(
            employee_id="EMP-001",
            email="john@example.com",
        )

        employee = self.factory.create(
            employee_id="EMP-002",
            email="JOHN@EXAMPLE.COM",
        )

        self.assertEqual(
            employee.email,
            "employee_EMP-002@org.org",
        )

    def test_email_collision_with_outer_spaces(self):
        self.factory.create(
            employee_id="EMP-001",
            email="john@example.com",
        )

        employee = self.factory.create(
            employee_id="EMP-002",
            email=" john@example.com ",
        )

        self.assertNotEqual(
            employee.email,
            "john@example.com",
        )

    def test_generated_emails_are_unique(self):
        employees = self.factory.create_batch(10)

        emails = [
            employee.email
            for employee in employees
        ]

        self.assertEqual(len(emails), len(set(emails)))

    def test_missing_email_with_generated_id_uses_numeric_email(self):
        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-1")
        self.assertEqual(employee.email, "employee_1@org.org")

    def test_missing_email_with_custom_id_uses_id_based_email(self):
        employee = self.factory.create(
            employee_id="EMP-100"
        )

        self.assertEqual(
            employee.email,
            "employee_EMP-100@org.org",
        )

    def test_invalid_email_with_generated_id_uses_id_based_email(self):
        employee = self.factory.create(
            email="invalid-email"
        )

        self.assertEqual(
            employee.email,
            "employee_EMPLOYEE-1@org.org",
        )

    # ---------------------------------------------------------
    # Job title
    # ---------------------------------------------------------

    def test_invalid_job_title_uses_fallback(self):
        invalid_values = [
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
        ]

        for index, value in enumerate(invalid_values, start=1):
            with self.subTest(value=value):
                employee_id = f"EMP-{index:03d}"

                employee = self.factory.create(
                    employee_id=employee_id,
                    job_title=value,
                )

                self.assertEqual(
                    employee.job_title,
                    f"Job title {employee_id}",
                )
                self.assertEqual(employee.employee_id, employee_id)

    def test_job_title_with_maximum_length_is_preserved(self):
        job_title = "A" * 100

        employee = self.factory.create(
            job_title=job_title
        )

        self.assertEqual(employee.job_title, job_title)

    def test_job_title_over_maximum_length_uses_fallback(self):
        employee = self.factory.create(
            employee_id="EMP-001",
            job_title="A" * 101,
        )

        self.assertEqual(
            employee.job_title,
            "Job title EMP-001",
        )

    def test_custom_job_title_is_preserved(self):
        employee = self.factory.create(
            job_title="Senior Developer"
        )

        self.assertEqual(
            employee.job_title,
            "Senior Developer",
        )

    # ---------------------------------------------------------
    # Department foreign key
    # ---------------------------------------------------------

    def test_department_is_created_automatically(self):
        employee = self.factory.create()

        self.assertIsInstance(employee.department, Department)
        self.assertTrue(
            Department.objects.filter(
                pk=employee.department.pk
            ).exists()
        )

    def test_existing_department_is_preserved(self):
        department = DepartmentFactoryBoy.create()

        employee = self.factory.create(
            department=department
        )

        self.assertEqual(employee.department, department)

    def test_none_department_creates_new_department(self):
        employee = self.factory.create(
            department=None
        )

        self.assertIsInstance(employee.department, Department)

    def test_invalid_department_creates_new_department(self):
        invalid_values = [
            "Department",
            123,
            123.45,
            False,
            [],
            {},
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                employee = self.factory.create(
                    department=value
                )

                self.assertIsInstance(
                    employee.department,
                    Department,
                )

    def test_existing_department_is_not_duplicated(self):
        department = DepartmentFactoryBoy.create()
        count_before = Department.objects.count()

        self.factory.create(
            department=department
        )

        self.assertEqual(
            Department.objects.count(),
            count_before,
        )

    # ---------------------------------------------------------
    # Office foreign key
    # ---------------------------------------------------------

    def test_office_is_created_automatically(self):
        employee = self.factory.create()

        self.assertIsInstance(employee.office, Office)
        self.assertTrue(
            Office.objects.filter(
                pk=employee.office.pk
            ).exists()
        )

    def test_existing_office_is_preserved(self):
        office = OfficeFactoryBoy.create()

        employee = self.factory.create(
            office=office
        )

        self.assertEqual(employee.office, office)

    def test_none_office_creates_new_office(self):
        employee = self.factory.create(
            office=None
        )

        self.assertIsInstance(employee.office, Office)

    def test_invalid_office_creates_new_office(self):
        invalid_values = [
            "Office",
            123,
            123.45,
            False,
            [],
            {},
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                employee = self.factory.create(
                    office=value
                )

                self.assertIsInstance(
                    employee.office,
                    Office,
                )

    def test_existing_office_is_not_duplicated(self):
        office = OfficeFactoryBoy.create()
        count_before = Office.objects.count()

        self.factory.create(
            office=office
        )

        self.assertEqual(
            Office.objects.count(),
            count_before,
        )

    # ---------------------------------------------------------
    # is_active
    # ---------------------------------------------------------

    def test_invalid_is_active_values_use_true(self):
        invalid_values = [
            None,
            0,
            1,
            "",
            "True",
            "False",
            [],
            {},
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                employee = self.factory.create(
                    is_active=value
                )

                self.assertIs(employee.is_active, True)

    def test_is_active_false_is_preserved(self):
        employee = self.factory.create(
            is_active=False
        )

        self.assertIs(employee.is_active, False)

    def test_is_active_true_is_preserved(self):
        employee = self.factory.create(
            is_active=True
        )

        self.assertIs(employee.is_active, True)

    # ---------------------------------------------------------
    # Database constraints
    # ---------------------------------------------------------

    def test_database_rejects_duplicate_employee_id(self):
        employee = self.factory.create(
            employee_id="EMP-001"
        )

        with self.assertRaises(IntegrityError):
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

    def test_database_rejects_case_insensitive_employee_id_duplicate(self):
        employee = self.factory.create(
            employee_id="EMP-ABC"
        )

        with self.assertRaises(IntegrityError):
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

    def test_database_rejects_duplicate_email(self):
        employee = self.factory.create(
            email="john@example.com"
        )

        with self.assertRaises(IntegrityError):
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

    def test_database_rejects_case_insensitive_email_duplicate(self):
        employee = self.factory.create(
            email="john@example.com"
        )

        with self.assertRaises(IntegrityError):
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

    def test_database_rejects_empty_required_fields(self):
        employee = self.factory.create()

        fields = [
            "employee_id",
            "first_name",
            "last_name",
            "email",
            "job_title",
        ]

        for field in fields:
            with self.subTest(field=field):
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

                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        Employee.objects.create(**data)

    def test_database_rejects_missing_department(self):
        employee = self.factory.create()

        with self.assertRaises(IntegrityError):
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

    def test_database_rejects_missing_office(self):
        employee = self.factory.create()

        with self.assertRaises(IntegrityError):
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

    def test_department_protected_from_deletion(self):
        employee = self.factory.create()

        with self.assertRaises(ProtectedError):
            employee.department.delete()

    def test_office_protected_from_deletion(self):
        employee = self.factory.create()

        with self.assertRaises(ProtectedError):
            employee.office.delete()

    # ---------------------------------------------------------
    # IntegrityError retry behavior
    # ---------------------------------------------------------

    def test_factory_retries_after_integrity_error(self):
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
            employee = self.factory.create(
                employee_id="EMP-RETRY",
                first_name="Retry",
                last_name="Test",
                email="retry@example.com",
                job_title="Developer",
            )

        self.assertEqual(mocked_create.call_count, 2)
        self.assertEqual(employee.employee_id, "EMP-RETRY")
        self.assertEqual(employee.email, "retry@example.com")
        self.assertEqual(employee.first_name, "Retry")

    def test_factory_recomputes_duplicate_email(self):
        existing = self.factory.create(
            employee_id="EMP-EXISTING",
            email="duplicate@example.com",
        )

        employee = self.factory.create(
            employee_id="EMP-NEW",
            email="duplicate@example.com",
        )

        self.assertEqual(
            employee.email,
            "employee_EMP-NEW@org.org",
        )
        self.assertNotEqual(employee.email, existing.email)

    # ---------------------------------------------------------
    # Ordering and string representation
    # ---------------------------------------------------------

    def test_employee_string_representation(self):
        employee = self.factory.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
        )

        result = str(employee)

        self.assertIn("EMP-001", result)
        self.assertIn("John", result)
        self.assertIn("Smith", result)
        self.assertIn("Office:", result)
        self.assertIn("Department:", result)

    def test_employee_ordering(self):
        department = DepartmentFactoryBoy.create()
        office = OfficeFactoryBoy.create()

        self.factory.create(
            employee_id="EMP-003",
            first_name="Zack",
            last_name="Brown",
            email="zack@example.com",
            department=department,
            office=office,
        )

        self.factory.create(
            employee_id="EMP-002",
            first_name="Alice",
            last_name="Smith",
            email="alice@example.com",
            department=department,
            office=office,
        )

        self.factory.create(
            employee_id="EMP-001",
            first_name="Alice",
            last_name="Brown",
            email="alicebrown@example.com",
            department=department,
            office=office,
        )

        employees = list(Employee.objects.all())

        self.assertEqual(
            [employee.employee_id for employee in employees],
            [
                "EMP-001",
                "EMP-002",
                "EMP-003",
            ],
        )

    def test_create_batch_zero_raises_error(self):
        with self.assertRaises((ValueError, AssertionError)):
            EmployeeFactory.create_batch(0)

import re
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import TestCase

from inventory.models import Department
from tests.factory_boy_factories import DepartmentFactory


class TestDepartmentFactoryBoy(TestCase):

    # Basic creation

    def test_create_department(self):
        department = DepartmentFactory.create()

        self.assertIsInstance(department, Department)
        self.assertIsNotNone(department.pk)
        self.assertEqual(department.code, "DEPARTMENT-1")
        self.assertEqual(department.name, "Department 1")
        self.assertIs(department.is_active, True)

    def test_create_department_with_custom_data(self):
        department = DepartmentFactory.create(
            code="IT",
            name="Information Technology",
            is_active=False,
        )

        self.assertEqual(department.code, "IT")
        self.assertEqual(department.name, "Information Technology")
        self.assertIs(department.is_active, False)

    def test_create_department_with_custom_code(self):
        department = DepartmentFactory.create(code="HR")

        self.assertEqual(department.code, "HR")
        self.assertEqual(department.name, "Department HR")

    def test_create_department_with_custom_name(self):
        department = DepartmentFactory.create(
            name="Human Resources",
        )

        self.assertEqual(department.code, "DEPARTMENT-1")
        self.assertEqual(department.name, "Human Resources")

    def test_create_department_with_false_is_active(self):
        department = DepartmentFactory.create(is_active=False)

        self.assertIs(department.is_active, False)

    def test_create_department_with_true_is_active(self):
        department = DepartmentFactory.create(is_active=True)

        self.assertIs(department.is_active, True)

    # Invalid code values

    def test_invalid_code_generates_default_code(self):
        invalid_codes = [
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
        ]

        for code in invalid_codes:
            with self.subTest(code=code):
                Department.objects.all().delete()

                department = DepartmentFactory.create(code=code)

                self.assertRegex(
                    department.code,
                    r"^DEPARTMENT-[0-9]+$",
                )

                self.assertNotEqual(department.code, str(code))

    def test_missing_code_generates_default_code(self):
        department = DepartmentFactory.create()

        self.assertEqual(department.code, "DEPARTMENT-1")

    def test_code_with_maximum_length(self):
        code = "A" * 20

        department = DepartmentFactory.create(code=code)

        self.assertEqual(department.code, code)

    def test_code_exceeding_maximum_length(self):
        invalid_codes = [
            "A" * 21,
            "A" * 50,
            "A" * 100,
        ]

        for code in invalid_codes:
            with self.subTest(length=len(code)):
                Department.objects.all().delete()

                department = DepartmentFactory.create(code=code)

                self.assertRegex(
                    department.code,
                    r"^DEPARTMENT-[0-9]+$",
                )

    # Generated code numbering

    def test_generated_code_starts_at_one(self):
        department = DepartmentFactory.create()

        self.assertEqual(department.code, "DEPARTMENT-1")

    def test_generated_code_increments(self):
        first = DepartmentFactory.create()
        second = DepartmentFactory.create()

        self.assertEqual(first.code, "DEPARTMENT-1")
        self.assertEqual(second.code, "DEPARTMENT-2")

    def test_generated_code_uses_next_available_number(self):
        Department.objects.create(
            code="DEPARTMENT-1",
            name="Existing department",
        )
        Department.objects.create(
            code="DEPARTMENT-2",
            name="Existing department 2",
        )

        department = DepartmentFactory.create()

        self.assertEqual(department.code, "DEPARTMENT-3")

    def test_explicit_free_generated_code_is_preserved(self):
        department = DepartmentFactory.create(
            code="DEPARTMENT-15",
        )

        self.assertEqual(department.code, "DEPARTMENT-15")

    def test_explicit_generated_code_updates_counter(self):
        DepartmentFactory.create(code="DEPARTMENT-15")

        department = DepartmentFactory.create()

        self.assertEqual(department.code, "DEPARTMENT-16")

    def test_conflicting_generated_code_gets_next_number(self):
        Department.objects.create(
            code="DEPARTMENT-5",
            name="Existing department",
        )

        department = DepartmentFactory.create(
            code="DEPARTMENT-5",
        )

        self.assertEqual(department.code, "DEPARTMENT-6")

    def test_generated_code_skips_existing_numbers(self):
        Department.objects.create(
            code="DEPARTMENT-1",
            name="Existing 1",
        )
        Department.objects.create(
            code="DEPARTMENT-3",
            name="Existing 3",
        )

        department = DepartmentFactory.create()

        self.assertEqual(department.code, "DEPARTMENT-4")

    def test_generated_code_after_prepopulated_database(self):
        Department.objects.create(
            code="DEPARTMENT-50",
            name="Existing department",
        )

        department = DepartmentFactory.create()

        self.assertEqual(department.code, "DEPARTMENT-51")

    # Code uniqueness

    def test_duplicate_custom_code_generates_new_code(self):
        DepartmentFactory.create(
            code="IT",
            name="IT department",
        )

        department = DepartmentFactory.create(
            code="IT",
            name="Another department",
        )

        self.assertRegex(
            department.code,
            r"^DEPARTMENT-[0-9]+$",
        )
        self.assertNotEqual(department.code, "IT")

    def test_code_uniqueness_is_case_insensitive(self):
        DepartmentFactory.create(
            code="Laptop",
            name="First",
        )

        department = DepartmentFactory.create(
            code="laptop",
            name="Second",
        )

        self.assertRegex(
            department.code,
            r"^DEPARTMENT-[0-9]+$",
        )

    def test_case_and_whitespace_code_collisions(self):
        cases = [
            ("Laptop", "laptop"),
            ("Laptop", " LAPTOP "),
            (" LAPTOP ", "Laptop"),
            ("Android", " android "),
        ]

        for existing_code, new_code in cases:
            with self.subTest(
                existing_code=existing_code,
                new_code=new_code,
            ):
                Department.objects.all().delete()

                Department.objects.create(
                    code=existing_code,
                    name="Existing department",
                )

                department = DepartmentFactory.create(
                    code=new_code,
                )

                self.assertRegex(
                    department.code,
                    r"^DEPARTMENT-[0-9]+$",
                )

    def test_generated_code_is_unique(self):
        departments = DepartmentFactory.create_batch(20)

        codes = [
            department.code
            for department in departments
        ]

        self.assertEqual(len(codes), len(set(codes)))

    def test_repeated_creation_generates_unique_codes(self):
        departments = [
            DepartmentFactory.create()
            for _ in range(20)
        ]

        codes = [
            department.code
            for department in departments
        ]

        self.assertEqual(len(codes), len(set(codes)))

    # Name validation

    def test_missing_name_uses_default_name(self):
        department = DepartmentFactory.create()

        self.assertEqual(department.name, "Department 1")

    def test_name_none_uses_code_based_name(self):
        department = DepartmentFactory.create(name=None)

        self.assertEqual(
            department.name,
            "Department DEPARTMENT-1",
        )

    def test_invalid_name_uses_code_based_name(self):
        invalid_names = [
            "",
            " ",
            "\t",
            "\n",
            123,
            1.5,
            [],
            {},
            False,
        ]

        for name in invalid_names:
            with self.subTest(name=name):
                Department.objects.all().delete()

                department = DepartmentFactory.create(name=name)

                self.assertEqual(
                    department.name,
                    f"Department {department.code}",
                )

    def test_name_with_maximum_length(self):
        name = "A" * 100

        department = DepartmentFactory.create(name=name)

        self.assertEqual(department.name, name)

    def test_name_exceeding_maximum_length(self):
        invalid_names = [
            "A" * 101,
            "A" * 150,
            "A" * 200,
        ]

        for name in invalid_names:
            with self.subTest(length=len(name)):
                Department.objects.all().delete()

                department = DepartmentFactory.create(name=name)

                self.assertEqual(
                    department.name,
                    f"Department {department.code}",
                )

    def test_invalid_name_with_custom_code(self):
        department = DepartmentFactory.create(
            code="HR",
            name=None,
        )

        self.assertEqual(department.code, "HR")
        self.assertEqual(department.name, "Department HR")

    def test_missing_name_with_custom_code(self):
        department = DepartmentFactory.create(code="FIN")

        self.assertEqual(department.name, "Department FIN")

    def test_invalid_name_with_explicit_generated_code(self):
        department = DepartmentFactory.create(
            code="DEPARTMENT-15",
            name=None,
        )

        self.assertEqual(department.code, "DEPARTMENT-15")
        self.assertEqual(
            department.name,
            "Department DEPARTMENT-15",
        )

    # is_active validation

    def test_invalid_is_active_uses_true(self):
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
                Department.objects.all().delete()

                department = DepartmentFactory.create(
                    is_active=value,
                )

                self.assertIs(department.is_active, True)

    # Batch creation

    def test_create_batch(self):
        sizes = [1, 2, 5, 10, 25]

        for size in sizes:
            with self.subTest(size=size):
                Department.objects.all().delete()

                departments = DepartmentFactory.create_batch(size)

                self.assertEqual(len(departments), size)

                self.assertTrue(
                    all(
                        isinstance(department, Department)
                        for department in departments
                    )
                )

                self.assertTrue(
                    all(
                        department.pk is not None
                        for department in departments
                    )
                )

                codes = [
                    department.code
                    for department in departments
                ]

                self.assertEqual(
                    len(codes),
                    len(set(codes)),
                )

    def test_create_batch_with_custom_names(self):
        departments = DepartmentFactory.create_batch(
            3,
            is_active=False,
        )

        self.assertEqual(len(departments), 3)

        self.assertTrue(
            all(
                department.is_active is False
                for department in departments
            )
        )

    def test_create_batch_preserves_database_records(self):
        existing = DepartmentFactory.create()

        created = DepartmentFactory.create_batch(5)

        self.assertEqual(Department.objects.count(), 6)

        self.assertTrue(
            Department.objects.filter(pk=existing.pk).exists()
        )

        self.assertEqual(len(created), 5)

    # Database uniqueness constraints

    def test_database_rejects_duplicate_code(self):
        Department.objects.create(
            code="Laptop",
            name="First",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Department.objects.create(
                    code="laptop",
                    name="Second",
                )

    def test_database_rejects_empty_code(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Department.objects.create(
                    code="",
                    name="Department",
                )

    def test_database_rejects_empty_name(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Department.objects.create(
                    code="VALID",
                    name="",
                )

    # Retry behavior

    def test_factory_retries_after_integrity_error(self):
        original_create = Department.objects.create
        calls = 0

        def create_with_one_failure(*args, **kwargs):
            nonlocal calls

            calls += 1

            if calls == 1:
                raise IntegrityError(
                    "Simulated integrity error",
                )

            return original_create(*args, **kwargs)

        with patch.object(
            Department.objects,
            "create",
            side_effect=create_with_one_failure,
        ):
            department = DepartmentFactory.create(
                code="CUSTOM",
                name="Custom department",
            )

        self.assertEqual(calls, 2)
        self.assertEqual(department.code, "CUSTOM")
        self.assertEqual(department.name, "Custom department")

    def test_factory_recomputes_data_after_integrity_error(self):
        original_prepare = DepartmentFactory._prepare_department_data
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
                model_class.objects.create(
                    code=prepared["code"],
                    name="Competing department",
                )

            return prepared

        with patch.object(
            DepartmentFactory,
            "_prepare_department_data",
            side_effect=prepare_with_competing_insert,
        ):
            department = DepartmentFactory.create(
                code="DEPARTMENT-1",
            )

        self.assertGreaterEqual(calls, 2)
        self.assertNotEqual(department.code, "DEPARTMENT-1")

        self.assertTrue(
            Department.objects.filter(
                code="DEPARTMENT-1",
            ).exists()
        )

    # Database persistence

    def test_created_department_is_saved(self):
        department = DepartmentFactory.create()

        self.assertTrue(
            Department.objects.filter(
                pk=department.pk,
            ).exists()
        )

    def test_created_department_can_be_reloaded(self):
        department = DepartmentFactory.create(
            code="RELOAD",
            name="Reload test",
            is_active=False,
        )

        reloaded = Department.objects.get(pk=department.pk)

        self.assertEqual(reloaded.code, "RELOAD")
        self.assertEqual(reloaded.name, "Reload test")
        self.assertIs(reloaded.is_active, False)

    def test_factory_creates_expected_number_of_records(self):
        DepartmentFactory.create_batch(10)

        self.assertEqual(Department.objects.count(), 10)

    def test_custom_names_are_preserved(self):
        names = [
            "Human Resources",
            "Finance",
            "Information Technology",
        ]

        departments = [
            DepartmentFactory.create(name=name)
            for name in names
        ]

        self.assertEqual(
            [department.name for department in departments],
            names,
        )

    def test_create_batch_zero_raises_error(self):
        with self.assertRaises((ValueError, AssertionError)):
            DepartmentFactory.create_batch(0)
import unittest
from django.test import TestCase
from django.db import connection
from django.test import TestCase, skipUnlessDBFeature
from inventory.models import (
    Manufacturer,
    Category,
    Office,
    Department,
    Employee,
    Device,
    Assignment,
    FirmwareUpdate,
    DeviceStatus,
    FirmwareUpdateStatus,
    Maintenance,
    MaintenanceType,
    MaintenanceStatus,
    EventType,
    DeviceHistory,
    EmployeeHistoryEventType,
    EmployeeHistory,
)
from datetime import datetime, timedelta, timezone, date
from django.utils import timezone as t_zone
from tests.factories.manufacturer_factory import ManufacturerFactory
from tests.factories.category_factory import CategoryFactory
from tests.factories.office_factory import OfficeFactory
from tests.factories.department_factory import DepartmentFactory
from tests.factories.employee_factory import EmployeeFactory
from tests.factories.device_factory import DeviceFactory
from tests.factories.assignment_factory import AssignmentFactory
from tests.factories.firmware_update_factory import FirmwareUpdateFactory
from tests.factories.maintenance_factory import MaintenanceFactory
from tests.factories.device_history_factory import DeviceHistoryFactory
from tests.factories.employee_history_factory import EmployeeHistoryFactory

class TestManufacturerFactory(TestCase):

    def setUp(self):
        self.factories = {
            Manufacturer: ManufacturerFactory(),
            Category: CategoryFactory(),
            Office: OfficeFactory(),
            Department: DepartmentFactory(),
            Employee: EmployeeFactory(),
            Device: DeviceFactory(),
            Assignment: AssignmentFactory(),
            FirmwareUpdate: FirmwareUpdateFactory(),
        }

    # --------------------------------------------------
    # FIXTURE REGISTRATION
    # --------------------------------------------------

    def test_factory_registration(self):
        self.assertIn(Manufacturer, self.factories)
        self.assertIsInstance(
            self.factories[Manufacturer],
            ManufacturerFactory,
        )

    # --------------------------------------------------
    # SINGLE CREATE
    # --------------------------------------------------

    def test_create_default(self):
        manufacturer = self.factories[Manufacturer].create()

        self.assertTrue(
            Manufacturer.objects.filter(pk=manufacturer.pk).exists()
        )
        self.assertIsInstance(manufacturer, Manufacturer)
        self.assertIsNotNone(manufacturer.pk)
        self.assertEqual(manufacturer.name, "Manufacturer 1")
        self.assertEqual(manufacturer.website, "")

    def test_create_custom_name(self):
        manufacturer = self.factories[Manufacturer].create(
            name="Lenovo",
        )

        self.assertEqual(manufacturer.name, "Lenovo")

    def test_create_custom_website(self):
        manufacturer = self.factories[Manufacturer].create(
            name="Lenovo",
            website="https://www.lenovo.com",
        )

        self.assertEqual(
            manufacturer.website,
            "https://www.lenovo.com",
        )

    def test_create_without_website(self):
        manufacturer = self.factories[Manufacturer].create(
            name="Lenovo",
        )

        self.assertEqual(manufacturer.website, "")

    def test_create_custom_name_does_not_change_counter(self):
        factory = self.factories[Manufacturer]

        factory.create(name="Lenovo")
        manufacturer = factory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 1")

    # --------------------------------------------------
    # BATCH CREATE
    # --------------------------------------------------

    def test_create_batch(self):
        manufacturers = self.factories[Manufacturer].create_batch(3)

        self.assertEqual(len(manufacturers), 3)

        self.assertEqual(
            [manufacturer.name for manufacturer in manufacturers],
            [
                "Manufacturer 1",
                "Manufacturer 2",
                "Manufacturer 3",
            ],
        )

    def test_create_batch_custom_name(self):
        manufacturers = self.factories[Manufacturer].create_batch(
            3,
            name=["Lenovo", "Dell", "HP"],
        )

        self.assertEqual(
            [manufacturer.name for manufacturer in manufacturers],
            ["Lenovo", "Dell", "HP"],
        )

    def test_create_batch_shared_website(self):
        manufacturers = self.factories[Manufacturer].create_batch(
            3,
            website="https://example.com",
        )

        self.assertTrue(
            all(
                manufacturer.website == "https://example.com"
                for manufacturer in manufacturers
            )
        )

    def test_create_batch_mixed_values(self):
        manufacturers = self.factories[Manufacturer].create_batch(
            3,
            name=["Lenovo", "Dell", "HP"],
            website=[
                "https://www.lenovo.com",
                "https://www.dell.com",
                "https://www.hp.com",
            ],
        )

        self.assertEqual(len(manufacturers), 3)

        self.assertEqual(manufacturers[0].name, "Lenovo")
        self.assertEqual(manufacturers[1].name, "Dell")
        self.assertEqual(manufacturers[2].name, "HP")
        self.assertEqual(
            manufacturers[0].website,
            "https://www.lenovo.com",
        )
        self.assertEqual(
            manufacturers[1].website,
            "https://www.dell.com",
        )
        self.assertEqual(
            manufacturers[2].website,
            "https://www.hp.com",
        )

    # --------------------------------------------------
    # EXISTING DATABASE RECORDS
    # --------------------------------------------------

    def test_counter_continues_from_existing_records(self):
        Manufacturer.objects.create(name="Manufacturer 5")

        factory = ManufacturerFactory()
        manufacturer = factory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 6")

    def test_counter_ignores_custom_names(self):
        Manufacturer.objects.create(name="Lenovo")

        factory = ManufacturerFactory()
        manufacturer = factory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 1")

    # --------------------------------------------------
    # DATABASE PERSISTENCE
    # --------------------------------------------------

    def test_created_object_exists_in_database(self):
        manufacturer = self.factories[Manufacturer].create()

        self.assertTrue(
            Manufacturer.objects.filter(pk=manufacturer.pk).exists()
        )

    # --------------------------------------------------
    # COUNTER AND NAME COLLISIONS
    # --------------------------------------------------

    def test_custom_generated_name_updates_counter(self):
        factory = self.factories[Manufacturer]

        first = factory.create(name="Manufacturer 5")
        second = factory.create()

        self.assertEqual(first.name, "Manufacturer 5")
        self.assertEqual(second.name, "Manufacturer 6")

    def test_existing_custom_generated_name_gets_next_number(self):
        Manufacturer.objects.create(name="Manufacturer 5")

        factory = ManufacturerFactory()
        manufacturer = factory.create(name="Manufacturer 5")

        self.assertEqual(manufacturer.name, "Manufacturer 6")

    def test_counter_continues_after_existing_custom_name(self):
        Manufacturer.objects.create(name="Manufacturer 5")

        factory = ManufacturerFactory()

        first = factory.create(name="Manufacturer 5")
        second = factory.create()

        self.assertEqual(first.name, "Manufacturer 6")
        self.assertEqual(second.name, "Manufacturer 7")

    def test_multiple_factory_instances_generate_unique_names(self):
        factory_one = ManufacturerFactory()
        factory_two = ManufacturerFactory()

        first = factory_one.create()
        second = factory_two.create()
        third = factory_one.create()

        self.assertEqual(first.name, "Manufacturer 1")
        self.assertEqual(second.name, "Manufacturer 2")
        self.assertEqual(third.name, "Manufacturer 3")

    def test_existing_custom_name_is_checked_case_insensitively(self):
        Manufacturer.objects.create(name="MANUFACTURER 5")

        factory = ManufacturerFactory()
        manufacturer = factory.create(name=" manufacturer 5 ")

        self.assertEqual(manufacturer.name, "Manufacturer 6")

class TestCategoryFactory(TestCase):

    def setUp(self):
        self.factories = {
            Manufacturer: ManufacturerFactory(),
            Category: CategoryFactory(),
            Office: OfficeFactory(),
            Department: DepartmentFactory(),
            Employee: EmployeeFactory(),
            Device: DeviceFactory(),
            Assignment: AssignmentFactory(),
            FirmwareUpdate: FirmwareUpdateFactory(),
        }

    # FIXTURE REGISTRATION

    def test_factory_registration(self):
        self.assertIn(Category, self.factories)
        self.assertIsInstance(
            self.factories[Category],
            CategoryFactory,
        )

    # SINGLE CREATE

    def test_create_default(self):
        category = self.factories[Category].create()

        self.assertIsInstance(category, Category)
        self.assertIsNotNone(category.pk)
        self.assertEqual(category.name, "Category 1")
        self.assertEqual(category.description, "")

    def test_create_custom_name(self):
        category = self.factories[Category].create(
            name="Laptop",
        )

        self.assertEqual(category.name, "Laptop")

    def test_create_custom_description(self):
        category = self.factories[Category].create(
            name="Laptop",
            description="Portable computers",
        )

        self.assertEqual(
            category.description,
            "Portable computers",
        )

    def test_create_without_description(self):
        category = self.factories[Category].create(
            name="Laptop",
        )

        self.assertEqual(category.description, "")

    def test_custom_name_does_not_change_counter(self):
        factory = self.factories[Category]

        factory.create(name="Laptop")
        category = factory.create()

        self.assertEqual(category.name, "Category 1")

    # BATCH CREATE

    def test_create_batch(self):
        categories = self.factories[Category].create_batch(3)

        self.assertEqual(len(categories), 3)
        self.assertEqual(
            [category.name for category in categories],
            [
                "Category 1",
                "Category 2",
                "Category 3",
            ],
        )

    def test_create_batch_custom_name(self):
        categories = self.factories[Category].create_batch(
            3,
            name=["Laptop", "Desktop", "Server"],
        )

        self.assertEqual(
            [category.name for category in categories],
            ["Laptop", "Desktop", "Server"],
        )

    def test_create_batch_shared_description(self):
        categories = self.factories[Category].create_batch(
            3,
            description="Computer equipment",
        )

        self.assertTrue(
            all(
                category.description == "Computer equipment"
                for category in categories
            )
        )

    def test_create_batch_mixed_values(self):
        categories = self.factories[Category].create_batch(
            3,
            name=["Laptop", "Desktop", "Server"],
            description=[
                "Portable computers",
                "Stationary computers",
                "Network computers",
            ],
        )

        self.assertEqual(len(categories), 3)
        self.assertEqual(
            categories[0].description,
            "Portable computers",
        )
        self.assertEqual(
            categories[1].description,
            "Stationary computers",
        )
        self.assertEqual(
            categories[2].description,
            "Network computers",
        )

    # EXISTING DATABASE RECORDS

    def test_counter_continues_from_existing_records(self):
        Category.objects.create(name="Category 5")

        factory = CategoryFactory()
        category = factory.create()

        self.assertEqual(category.name, "Category 6")

    def test_counter_ignores_custom_names(self):
        Category.objects.create(name="Laptop")

        factory = CategoryFactory()
        category = factory.create()

        self.assertEqual(category.name, "Category 1")

    # DATABASE PERSISTENCE

    def test_created_object_exists_in_database(self):
        category = self.factories[Category].create()

        self.assertTrue(
            Category.objects.filter(pk=category.pk).exists()
        )

    # --------------------------------------------------
    # COUNTER AND NAME COLLISIONS
    # --------------------------------------------------

    def test_custom_generated_name_updates_counter(self):
        factory = self.factories[Category]

        first = factory.create(name="Category 5")
        second = factory.create()

        self.assertEqual(first.name, "Category 5")
        self.assertEqual(second.name, "Category 6")

    def test_existing_custom_generated_name_gets_next_number(self):
        Category.objects.create(name="Category 5")

        factory = CategoryFactory()
        category = factory.create(name="Category 5")

        self.assertEqual(category.name, "Category 6")

    def test_counter_continues_after_existing_custom_name(self):
        Category.objects.create(name="Category 5")

        factory = CategoryFactory()

        first = factory.create(name="Category 5")
        second = factory.create()

        self.assertEqual(first.name, "Category 6")
        self.assertEqual(second.name, "Category 7")

    def test_multiple_factory_instances_generate_unique_names(self):
        factory_one = CategoryFactory()
        factory_two = CategoryFactory()

        first = factory_one.create()
        second = factory_two.create()
        third = factory_one.create()

        self.assertEqual(first.name, "Category 1")
        self.assertEqual(second.name, "Category 2")
        self.assertEqual(third.name, "Category 3")

    def test_existing_custom_name_is_checked_case_insensitively(self):
        Category.objects.create(name="CATEGORY 5")

        factory = CategoryFactory()
        category = factory.create(name=" category 5 ")

        self.assertEqual(category.name, "Category 6")

class TestOfficeFactory(TestCase):

    def setUp(self):
        self.factories = {
            Manufacturer: ManufacturerFactory(),
            Category: CategoryFactory(),
            Office: OfficeFactory(),
            Department: DepartmentFactory(),
            Employee: EmployeeFactory(),
            Device: DeviceFactory(),
            Assignment: AssignmentFactory(),
            FirmwareUpdate: FirmwareUpdateFactory(),
        }
        self.factory = self.factories[Office]

    def test_factory_registered(self):
        self.assertIn(Office, self.factories)

    def test_create_default(self):
        office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-1")
        self.assertEqual(office.name, "Office 1")
        self.assertEqual(office.address, "Test address 1")
        self.assertEqual(office.city, "Warsaw")
        self.assertEqual(office.country, "Poland")
        self.assertIs(office.is_active, True)

    def test_create_custom_values(self):
        office = self.factory.create(
            code="WAR-01",
            name="Main Office",
            address="Main Street 10",
            city="Krakow",
            country="Poland",
            is_active=False,
        )

        self.assertEqual(office.code, "WAR-01")
        self.assertEqual(office.name, "Main Office")
        self.assertEqual(office.address, "Main Street 10")
        self.assertEqual(office.city, "Krakow")
        self.assertEqual(office.country, "Poland")
        self.assertIs(office.is_active, False)

    def test_create_custom_code_generates_default_name_and_address(self):
        office = self.factory.create(code="WAR-01")

        self.assertEqual(office.code, "WAR-01")
        self.assertEqual(office.name, "Office WAR-01")
        self.assertEqual(office.address, "Test address WAR-01")

    def test_create_custom_office_number_updates_counter(self):
        office = self.factory.create(code="OFFICE-50")
        next_office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-50")
        self.assertEqual(next_office.code, "OFFICE-51")

    def test_create_lower_office_number_does_not_decrease_counter(self):
        self.factory.create(code="OFFICE-20")
        office = self.factory.create(code="OFFICE-5")
        next_office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-5")
        self.assertEqual(next_office.code, "OFFICE-21")

    def test_create_duplicate_custom_code_generates_new_code(self):
        self.factory.create(code="WAR-01")
        office = self.factory.create(code="WAR-01")

        self.assertEqual(office.code, "OFFICE-1")

    def test_create_duplicate_office_code_generates_next_number(self):
        self.factory.create(code="OFFICE-5")
        office = self.factory.create(code="OFFICE-5")

        self.assertEqual(office.code, "OFFICE-6")

    def test_create_duplicate_code_is_case_insensitive(self):
        self.factory.create(code="OFFICE-5")
        office = self.factory.create(code="office-5")

        self.assertEqual(office.code, "OFFICE-6")

    def test_create_duplicate_code_ignores_surrounding_whitespace(self):
        self.factory.create(code="OFFICE-5")
        office = self.factory.create(code=" OFFICE-5 ")

        self.assertEqual(office.code, "OFFICE-6")

    def test_create_empty_code_generates_default_code(self):
        office = self.factory.create(code="")

        self.assertEqual(office.code, "OFFICE-1")

    def test_create_none_code_generates_default_code(self):
        office = self.factory.create(code=None)

        self.assertEqual(office.code, "OFFICE-1")

    def test_create_invalid_code_type_generates_default_code(self):
        office = self.factory.create(code=123)

        self.assertEqual(office.code, "OFFICE-1")

    def test_create_invalid_name_uses_default(self):
        for index, value in enumerate(("", "   ", None, 123)):
            office = self.factory.create(
                code=f"WAR-{index}",
                name=value,
            )
            self.assertEqual(office.name, f"Office WAR-{index}")

    def test_create_invalid_address_uses_default(self):
        for index, value in enumerate(("", "   ", None, 123)):
            office = self.factory.create(
                code=f"ADDR-{index}",
                address=value,
            )
            self.assertEqual(
                office.address,
                f"Test address ADDR-{index}",
            )

    def test_create_invalid_city_uses_default(self):
        for value in ("", "   ", None, 123):
            office = self.factory.create(
                code=f"CITY-{value}",
                city=value,
            )
            self.assertEqual(office.city, "Warsaw")

    def test_create_invalid_country_uses_default(self):
        for value in ("", "   ", None, 123):
            office = self.factory.create(
                code=f"COUNTRY-{value}",
                country=value,
            )
            self.assertEqual(office.country, "Poland")

    def test_create_invalid_is_active_uses_default(self):
        for value in (None, "False", 1):
            office = self.factory.create(
                code=f"ACTIVE-{value}",
                is_active=value,
            )
            self.assertIs(office.is_active, True)

    def test_create_false_is_active_preserved(self):
        office = self.factory.create(is_active=False)

        self.assertIs(office.is_active, False)

    def test_create_batch(self):
        offices = self.factory.create_batch(size=3)

        self.assertEqual(len(offices), 3)
        self.assertEqual(
            [office.code for office in offices],
            ["OFFICE-1", "OFFICE-2", "OFFICE-3"],
        )

    def test_create_batch_custom_values(self):
        offices = self.factory.create_batch(
            size=2,
            code=["WAR-01", "WAR-02"],
            city="Warsaw",
            is_active=False,
        )

        self.assertEqual(
            [office.code for office in offices],
            ["WAR-01", "WAR-02"],
        )
        self.assertTrue(
            all(office.city == "Warsaw" for office in offices)
        )
        self.assertTrue(
            all(office.is_active is False for office in offices)
        )

    def test_create_batch_mixed_values(self):
        offices = self.factory.create_batch(
            size=3,
            code=["WAR-01", "WAR-02", "WAR-03"],
            name=["Office A", "Office B", "Office C"],
            city="Warsaw",
        )

        self.assertEqual(
            [office.name for office in offices],
            ["Office A", "Office B", "Office C"],
        )
        self.assertTrue(
            all(office.city == "Warsaw" for office in offices)
        )

    def test_counter_continues_from_existing_database_records(self):
        Office.objects.create(
            code="OFFICE-25",
            name="Existing Office",
            address="Existing address",
            city="Warsaw",
            country="Poland",
        )

        factory = type(self.factory)()
        office = factory.create()

        self.assertEqual(office.code, "OFFICE-26")

    def test_custom_code_does_not_affect_counter(self):
        self.factory.create(code="WAR-100")
        office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-1")

    def test_duplicate_custom_code_after_office_number(self):
        self.factory.create(code="OFFICE-10")
        self.factory.create(code="OFFICE-11")

        office = self.factory.create(code="OFFICE-10")

        self.assertEqual(office.code, "OFFICE-12")

    def test_created_office_exists_in_database(self):
        office = self.factory.create()

        self.assertTrue(
            Office.objects.filter(pk=office.pk).exists()
        )


class TestDepartmentFactory(TestCase):

    def setUp(self):
        self.factories = {
            Manufacturer: ManufacturerFactory(),
            Category: CategoryFactory(),
            Office: OfficeFactory(),
            Department: DepartmentFactory(),
            Employee: EmployeeFactory(),
            Device: DeviceFactory(),
            Assignment: AssignmentFactory(),
            FirmwareUpdate: FirmwareUpdateFactory(),
        }
        self.factory = self.factories[Department]

    def test_factory_registered(self):
        self.assertIn(Department, self.factories)

    def test_create_default(self):
        department = self.factory.create()

        self.assertEqual(department.code, "DEPARTMENT-1")
        self.assertEqual(department.name, "Department 1")
        self.assertIs(department.is_active, True)

    def test_create_custom_values(self):
        department = self.factory.create(
            code="HR-01",
            name="Human Resources",
            is_active=False,
        )

        self.assertEqual(department.code, "HR-01")
        self.assertEqual(department.name, "Human Resources")
        self.assertIs(department.is_active, False)

    def test_create_custom_code_generates_default_name(self):
        department = self.factory.create(code="HR-01")

        self.assertEqual(department.code, "HR-01")
        self.assertEqual(department.name, "Department HR-01")

    def test_create_custom_department_number_updates_counter(self):
        department = self.factory.create(code="DEPARTMENT-50")
        next_department = self.factory.create()

        self.assertEqual(department.code, "DEPARTMENT-50")
        self.assertEqual(next_department.code, "DEPARTMENT-51")

    def test_create_lower_department_number_does_not_decrease_counter(self):
        self.factory.create(code="DEPARTMENT-20")
        department = self.factory.create(code="DEPARTMENT-5")
        next_department = self.factory.create()

        self.assertEqual(department.code, "DEPARTMENT-5")
        self.assertEqual(next_department.code, "DEPARTMENT-21")

    def test_create_duplicate_custom_code_generates_new_code(self):
        self.factory.create(code="HR-01")
        department = self.factory.create(code="HR-01")

        self.assertEqual(department.code, "DEPARTMENT-1")

    def test_create_duplicate_department_code_generates_next_number(self):
        self.factory.create(code="DEPARTMENT-5")
        department = self.factory.create(code="DEPARTMENT-5")

        self.assertEqual(department.code, "DEPARTMENT-6")

    def test_create_duplicate_code_is_case_insensitive(self):
        self.factory.create(code="DEPARTMENT-5")
        department = self.factory.create(code="department-5")

        self.assertEqual(department.code, "DEPARTMENT-6")

    def test_create_duplicate_code_ignores_surrounding_whitespace(self):
        self.factory.create(code="DEPARTMENT-5")
        department = self.factory.create(code=" DEPARTMENT-5 ")

        self.assertEqual(department.code, "DEPARTMENT-6")

    def test_create_empty_code_generates_default_code(self):
        department = self.factory.create(code="")

        self.assertEqual(department.code, "DEPARTMENT-1")

    def test_create_none_code_generates_default_code(self):
        department = self.factory.create(code=None)

        self.assertEqual(department.code, "DEPARTMENT-1")

    def test_create_invalid_code_type_generates_default_code(self):
        department = self.factory.create(code=123)

        self.assertEqual(department.code, "DEPARTMENT-1")

    def test_create_invalid_name_uses_default(self):
        for index, value in enumerate(("", "   ", None, 123)):
            department = self.factory.create(
                code=f"HR-{index}",
                name=value,
            )
            self.assertEqual(
                department.name,
                f"Department HR-{index}",
            )

    def test_create_invalid_is_active_uses_default(self):
        for value in (None, "False", 1):
            department = self.factory.create(
                code=f"ACTIVE-{value}",
                is_active=value,
            )
            self.assertIs(department.is_active, True)

    def test_create_false_is_active_preserved(self):
        department = self.factory.create(is_active=False)

        self.assertIs(department.is_active, False)

    def test_create_batch(self):
        departments = self.factory.create_batch(size=3)

        self.assertEqual(len(departments), 3)
        self.assertEqual(
            [department.code for department in departments],
            [
                "DEPARTMENT-1",
                "DEPARTMENT-2",
                "DEPARTMENT-3",
            ],
        )

    def test_create_batch_custom_values(self):
        departments = self.factory.create_batch(
            size=2,
            code=["HR-01", "HR-02"],
            is_active=False,
        )

        self.assertEqual(
            [department.code for department in departments],
            ["HR-01", "HR-02"],
        )
        self.assertTrue(
            all(department.is_active is False for department in departments)
        )

    def test_create_batch_mixed_values(self):
        departments = self.factory.create_batch(
            size=3,
            code=["HR-01", "HR-02", "HR-03"],
            name=["Human Resources", "IT", "Finance"],
        )

        self.assertEqual(
            [department.name for department in departments],
            ["Human Resources", "IT", "Finance"],
        )

    def test_counter_continues_from_existing_database_records(self):
        Department.objects.create(
            code="DEPARTMENT-25",
            name="Existing Department",
        )

        factory = type(self.factory)()
        department = factory.create()

        self.assertEqual(department.code, "DEPARTMENT-26")

    def test_custom_code_does_not_affect_counter(self):
        self.factory.create(code="HR-100")
        department = self.factory.create()

        self.assertEqual(department.code, "DEPARTMENT-1")

    def test_duplicate_custom_code_after_department_number(self):
        self.factory.create(code="DEPARTMENT-10")
        self.factory.create(code="DEPARTMENT-11")

        department = self.factory.create(code="DEPARTMENT-10")

        self.assertEqual(department.code, "DEPARTMENT-12")

    def test_created_department_exists_in_database(self):
        department = self.factory.create()

        self.assertTrue(
            Department.objects.filter(pk=department.pk).exists()
        )


class TestEmployeeFactory(TestCase):

    def setUp(self):
        self.factories = {
            Manufacturer: ManufacturerFactory(),
            Category: CategoryFactory(),
            Office: OfficeFactory(),
            Department: DepartmentFactory(),
            Employee: EmployeeFactory(),
            Device: DeviceFactory(),
            Assignment: AssignmentFactory(),
            FirmwareUpdate: FirmwareUpdateFactory(),
        }
        self.factory = self.factories[Employee]

    def test_factory_registered(self):
        self.assertIn(Employee, self.factories)

    def test_create_default(self):
        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-1")
        self.assertEqual(employee.first_name, "Employee 1")
        self.assertEqual(employee.last_name, "Employee 1")
        self.assertEqual(employee.email, "employee_1@org.org")
        self.assertEqual(employee.job_title, "Job title 1")
        self.assertIs(employee.is_active, True)
        self.assertIsInstance(employee.department, Department)
        self.assertIsInstance(employee.office, Office)

    def test_create_returns_employee_instance(self):
        employee = self.factory.create()
        self.assertIsInstance(employee, Employee)

    def test_create_persisted(self):
        employee = self.factory.create()
        self.assertTrue(Employee.objects.filter(pk=employee.pk).exists())

    def test_create_custom_values(self):
        department = self.factories[Department].create(name="IT")
        office = self.factories[Office].create(code="WAR-01")

        employee = self.factory.create(
            employee_id="HR-01",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            department=department,
            office=office,
            job_title="Administrator",
            is_active=False,
        )

        self.assertEqual(employee.employee_id, "HR-01")
        self.assertEqual(employee.first_name, "John")
        self.assertEqual(employee.last_name, "Smith")
        self.assertEqual(employee.email, "john@example.com")
        self.assertEqual(employee.department, department)
        self.assertEqual(employee.office, office)
        self.assertEqual(employee.job_title, "Administrator")
        self.assertIs(employee.is_active, False)

    def test_create_custom_employee_id(self):
        employee = self.factory.create(employee_id="HR-01")
        self.assertEqual(employee.employee_id, "HR-01")

    def test_create_custom_employee_id_updates_counter(self):
        employee = self.factory.create(employee_id="EMPLOYEE-15")

        self.assertEqual(employee.employee_id, "EMPLOYEE-15")
        self.assertEqual(self.factory._counter, 15)

    def test_create_next_id_after_custom_id(self):
        self.factory.create(employee_id="EMPLOYEE-15")
        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-16")

    def test_create_duplicate_employee_id(self):
        self.factory.create(employee_id="EMPLOYEE-10")
        employee = self.factory.create(employee_id="EMPLOYEE-10")

        self.assertEqual(employee.employee_id, "EMPLOYEE-11")

    def test_create_duplicate_employee_id_case_insensitive(self):
        self.factory.create(employee_id="EMPLOYEE-10")
        employee = self.factory.create(employee_id="employee-10")

        self.assertEqual(employee.employee_id, "EMPLOYEE-11")

    def test_create_duplicate_employee_id_with_whitespace(self):
        self.factory.create(employee_id="EMPLOYEE-10")
        employee = self.factory.create(employee_id=" EMPLOYEE-10 ")

        self.assertEqual(employee.employee_id, "EMPLOYEE-11")

    def test_create_custom_id_does_not_change_counter(self):
        employee = self.factory.create(employee_id="HR-50")

        self.assertEqual(employee.employee_id, "HR-50")
        self.assertEqual(self.factory._counter, 0)

    def test_create_duplicate_custom_id(self):
        self.factory.create(employee_id="HR-01")
        employee = self.factory.create(employee_id="HR-01")

        self.assertEqual(employee.employee_id, "EMPLOYEE-1")

    def test_counter_initialized_from_database(self):
        Employee.objects.create(
            employee_id="EMPLOYEE-25",
            first_name="John",
            last_name="Smith",
            email="john25@example.com",
            department=self.factories[Department].create(),
            office=self.factories[Office].create(),
            job_title="Manager",
        )

        factory = self.factories[Employee].__class__()

        self.assertEqual(factory._counter, 25)

    def test_create_invalid_employee_id(self):
        employee = self.factory.create(employee_id=123)
        self.assertEqual(employee.employee_id, "EMPLOYEE-1")

    def test_create_employee_id_none(self):
        employee = self.factory.create(employee_id=None)
        self.assertEqual(employee.employee_id, "EMPLOYEE-1")

    def test_create_employee_id_empty(self):
        employee = self.factory.create(employee_id="")
        self.assertEqual(employee.employee_id, "EMPLOYEE-1")

    def test_create_employee_id_whitespace(self):
        employee = self.factory.create(employee_id="   ")
        self.assertEqual(employee.employee_id, "EMPLOYEE-1")

    def test_create_custom_email(self):
        employee = self.factory.create(email="custom@example.com")
        self.assertEqual(employee.email, "custom@example.com")

    def test_create_email_none(self):
        employee = self.factory.create(email=None)
        self.assertEqual(employee.email, "employee_EMPLOYEE-1@org.org")

    def test_create_email_empty(self):
        employee = self.factory.create(email="")
        self.assertEqual(employee.email, "employee_EMPLOYEE-1@org.org")

    def test_create_email_whitespace(self):
        employee = self.factory.create(email="   ")
        self.assertEqual(employee.email, "employee_EMPLOYEE-1@org.org")

    def test_create_email_invalid_type(self):
        employee = self.factory.create(email=123)
        self.assertEqual(employee.email, "employee_EMPLOYEE-1@org.org")

    def test_create_duplicate_email(self):
        self.factory.create(email="john@example.com")
        employee = self.factory.create(email="john@example.com")

        self.assertEqual(employee.email, "employee_EMPLOYEE-2@org.org")

    def test_create_duplicate_email_case_insensitive(self):
        self.factory.create(email="john@example.com")
        employee = self.factory.create(email="JOHN@EXAMPLE.COM")

        self.assertEqual(employee.email, "employee_EMPLOYEE-2@org.org")

    def test_create_duplicate_email_with_whitespace(self):
        self.factory.create(email="john@example.com")
        employee = self.factory.create(email=" john@example.com ")

        self.assertEqual(employee.email, "employee_EMPLOYEE-2@org.org")

    def test_create_generated_email_collision(self):
        Employee.objects.create(
            employee_id="EMPLOYEE-1",
            first_name="John",
            last_name="Smith",
            email="employee_1@org.org",
            department=self.factories[Department].create(),
            office=self.factories[Office].create(),
            job_title="Manager",
        )

        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-2")
        self.assertEqual(employee.email, "employee_2@org.org")

    def test_create_generated_email_collision_2(self):
        Employee.objects.create(
            employee_id="EXTERNAL-1",
            first_name="John",
            last_name="Smith",
            email="employee_1@org.org",
            department=self.factories[Department].create(),
            office=self.factories[Office].create(),
            job_title="Manager",
        )

        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-1")
        self.assertEqual(employee.email, "employee__1@org.org")

    def test_create_multiple_generated_email_collisions(self):
        for email in (
            "employee_1@org.org",
            "employee__1@org.org",
            "employee___1@org.org",
        ):
            Employee.objects.create(
                employee_id=f"EXTERNAL-{len(email)}",
                first_name="John",
                last_name="Smith",
                email=email,
                department=self.factories[Department].create(),
                office=self.factories[Office].create(),
                job_title="Manager",
            )

        employee = self.factory.create()

        self.assertEqual(employee.email, "employee____1@org.org")

    def test_create_email_collision_with_custom_employee_id(self):
        self.factory.create(
            employee_id="EMPLOYEE-10",
            email="john@example.com",
        )

        employee = self.factory.create(
            employee_id="HR-01",
            email="john@example.com",
        )

        self.assertEqual(employee.email, "employee_HR-01@org.org")

    def test_create_email_collision_after_employee_id_generation(self):
        self.factory.create(
            employee_id="EMPLOYEE-1",
            email="john@example.com",
        )

        employee = self.factory.create(email="john@example.com")

        self.assertEqual(employee.email, "employee_EMPLOYEE-2@org.org")

    def test_create_custom_first_name(self):
        employee = self.factory.create(first_name="John")
        self.assertEqual(employee.first_name, "John")

    def test_create_first_name_none(self):
        employee = self.factory.create(first_name=None)
        self.assertEqual(employee.first_name, "Employee EMPLOYEE-1")

    def test_create_first_name_empty(self):
        employee = self.factory.create(first_name="")
        self.assertEqual(employee.first_name, "Employee EMPLOYEE-1")

    def test_create_first_name_whitespace(self):
        employee = self.factory.create(first_name="   ")
        self.assertEqual(employee.first_name, "Employee EMPLOYEE-1")

    def test_create_first_name_invalid_type(self):
        employee = self.factory.create(first_name=123)
        self.assertEqual(employee.first_name, "Employee EMPLOYEE-1")

    def test_create_custom_last_name(self):
        employee = self.factory.create(last_name="Smith")
        self.assertEqual(employee.last_name, "Smith")

    def test_create_last_name_none(self):
        employee = self.factory.create(last_name=None)
        self.assertEqual(employee.last_name, "Employee EMPLOYEE-1")

    def test_create_last_name_empty(self):
        employee = self.factory.create(last_name="")
        self.assertEqual(employee.last_name, "Employee EMPLOYEE-1")

    def test_create_last_name_whitespace(self):
        employee = self.factory.create(last_name="   ")
        self.assertEqual(employee.last_name, "Employee EMPLOYEE-1")

    def test_create_last_name_invalid_type(self):
        employee = self.factory.create(last_name=123)
        self.assertEqual(employee.last_name, "Employee EMPLOYEE-1")

    def test_create_custom_job_title(self):
        employee = self.factory.create(job_title="Developer")
        self.assertEqual(employee.job_title, "Developer")

    def test_create_job_title_none(self):
        employee = self.factory.create(job_title=None)
        self.assertEqual(employee.job_title, "Job title EMPLOYEE-1")

    def test_create_job_title_empty(self):
        employee = self.factory.create(job_title="")
        self.assertEqual(employee.job_title, "Job title EMPLOYEE-1")

    def test_create_job_title_whitespace(self):
        employee = self.factory.create(job_title="   ")
        self.assertEqual(employee.job_title, "Job title EMPLOYEE-1")

    def test_create_job_title_invalid_type(self):
        employee = self.factory.create(job_title=123)
        self.assertEqual(employee.job_title, "Job title EMPLOYEE-1")

    def test_create_department_automatically(self):
        employee = self.factory.create()

        self.assertIsNotNone(employee.department)
        self.assertTrue(
            Department.objects.filter(pk=employee.department.pk).exists()
        )

    def test_create_office_automatically(self):
        employee = self.factory.create()

        self.assertIsNotNone(employee.office)
        self.assertTrue(
            Office.objects.filter(pk=employee.office.pk).exists()
        )

    def test_create_with_existing_department(self):
        department = self.factories[Department].create()
        employee = self.factory.create(department=department)

        self.assertEqual(employee.department, department)

    def test_create_with_existing_office(self):
        office = self.factories[Office].create()
        employee = self.factory.create(office=office)

        self.assertEqual(employee.office, office)

    def test_create_with_invalid_department(self):
        employee = self.factory.create(department="IT")
        self.assertIsInstance(employee.department, Department)

    def test_create_with_invalid_office(self):
        employee = self.factory.create(office="Warsaw")
        self.assertIsInstance(employee.office, Office)

    def test_create_with_none_department(self):
        employee = self.factory.create(department=None)
        self.assertIsInstance(employee.department, Department)

    def test_create_with_none_office(self):
        employee = self.factory.create(office=None)
        self.assertIsInstance(employee.office, Office)

    def test_create_is_active_default(self):
        employee = self.factory.create()
        self.assertIs(employee.is_active, True)

    def test_create_is_active_true(self):
        employee = self.factory.create(is_active=True)
        self.assertIs(employee.is_active, True)

    def test_create_is_active_false(self):
        employee = self.factory.create(is_active=False)
        self.assertIs(employee.is_active, False)

    def test_create_is_active_none(self):
        employee = self.factory.create(is_active=None)
        self.assertIs(employee.is_active, True)

    def test_create_is_active_invalid_type(self):
        employee = self.factory.create(is_active="yes")
        self.assertIs(employee.is_active, True)

    def test_create_batch_default(self):
        employees = self.factory.create_batch(size=3)

        self.assertEqual(len(employees), 3)
        self.assertTrue(
            all(isinstance(employee, Employee) for employee in employees)
        )

    def test_create_batch_custom_employee_ids(self):
        employees = self.factory.create_batch(
            size=3,
            employee_id=["HR-01", "HR-02", "HR-03"],
        )

        self.assertEqual(
            [employee.employee_id for employee in employees],
            ["HR-01", "HR-02", "HR-03"],
        )

    def test_create_batch_custom_emails(self):
        employees = self.factory.create_batch(
            size=2,
            email=["one@example.com", "two@example.com"],
        )

        self.assertEqual(
            [employee.email for employee in employees],
            ["one@example.com", "two@example.com"],
        )

    def test_create_batch_custom_departments(self):
        departments = [
            self.factories[Department].create(),
            self.factories[Department].create(),
        ]

        employees = self.factory.create_batch(
            size=2,
            department=departments,
        )

        self.assertEqual(employees[0].department, departments[0])
        self.assertEqual(employees[1].department, departments[1])

    def test_create_batch_custom_offices(self):
        offices = [
            self.factories[Office].create(),
            self.factories[Office].create(),
        ]

        employees = self.factory.create_batch(
            size=2,
            office=offices,
        )

        self.assertEqual(employees[0].office, offices[0])
        self.assertEqual(employees[1].office, offices[1])

    def test_create_batch_unique_generated_ids(self):
        employees = self.factory.create_batch(size=5)
        ids = [employee.employee_id for employee in employees]

        self.assertEqual(len(ids), len(set(ids)))

    def test_create_batch_unique_generated_emails(self):
        employees = self.factory.create_batch(size=5)
        emails = [employee.email for employee in employees]

        self.assertEqual(len(emails), len(set(emails)))

    def test_factory_counter_stale_after_external_insert(self):
        factory = EmployeeFactory()

        Employee.objects.create(
            employee_id="EMPLOYEE-50",
            first_name="External",
            last_name="Employee",
            email="external50@example.com",
            department=self.factories[Department].create(),
            office=self.factories[Office].create(),
            job_title="Manager",
        )

        employee = factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-51")


class TestEmployeeFactoryContract(TestCase):

    def setUp(self):
        self.factories = {
            Manufacturer: ManufacturerFactory(),
            Category: CategoryFactory(),
            Office: OfficeFactory(),
            Department: DepartmentFactory(),
            Employee: EmployeeFactory(),
            Device: DeviceFactory(),
            Assignment: AssignmentFactory(),
            FirmwareUpdate: FirmwareUpdateFactory(),
        }
        self.factory = self.factories[Employee]

    def create_existing_employee(self, employee_id, email):
        return Employee.objects.create(
            employee_id=employee_id,
            first_name="External",
            last_name="Employee",
            email=email,
            department=self.factories[Department].create(),
            office=self.factories[Office].create(),
            job_title="Manager",
        )

    def test_email_collision_without_employee_id_collision(self):
        self.create_existing_employee(
            employee_id="EXTERNAL-1",
            email="employee_1@org.org",
        )

        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-1")
        self.assertEqual(employee.email, "employee__1@org.org")

    def test_employee_id_and_email_collision_together(self):
        self.create_existing_employee(
            employee_id="EMPLOYEE-1",
            email="employee_1@org.org",
        )

        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-2")
        self.assertEqual(employee.email, "employee_2@org.org")

    def test_generated_email_collision_case_insensitive(self):
        self.create_existing_employee(
            employee_id="EXTERNAL-1",
            email="EMPLOYEE_1@ORG.ORG",
        )

        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-1")
        self.assertEqual(employee.email, "employee__1@org.org")

    def test_counter_refreshes_after_external_insert_on_existing_factory(self):
        self.create_existing_employee(
            employee_id="EMPLOYEE-50",
            email="external50@example.com",
        )

        employee = self.factory.create()

        self.assertEqual(employee.employee_id, "EMPLOYEE-51")

    def test_counter_refreshes_between_create_calls(self):
        first = self.factory.create()

        self.create_existing_employee(
            employee_id="EMPLOYEE-50",
            email="external50@example.com",
        )

        second = self.factory.create()

        self.assertEqual(first.employee_id, "EMPLOYEE-1")
        self.assertEqual(second.employee_id, "EMPLOYEE-51")

    def test_generated_email_is_unique_in_database(self):
        employees = self.factory.create_batch(size=10)
        emails = [employee.email for employee in employees]

        self.assertEqual(len(emails), len(set(emails)))
        self.assertEqual(
            Employee.objects.filter(email__in=emails).count(),
            10,
        )

    def test_generated_employee_ids_are_unique_in_database(self):
        employees = self.factory.create_batch(size=10)
        employee_ids = [employee.employee_id for employee in employees]

        self.assertEqual(len(employee_ids), len(set(employee_ids)))
        self.assertEqual(
            Employee.objects.filter(
                employee_id__in=employee_ids
            ).count(),
            10,
        )

    def test_custom_values_are_not_replaced_when_valid(self):
        department = self.factories[Department].create()
        office = self.factories[Office].create()

        employee = self.factory.create(
            employee_id="CUSTOM-100",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            department=department,
            office=office,
            job_title="Administrator",
            is_active=False,
        )

        self.assertEqual(employee.employee_id, "CUSTOM-100")
        self.assertEqual(employee.first_name, "John")
        self.assertEqual(employee.last_name, "Smith")
        self.assertEqual(employee.email, "john@example.com")
        self.assertEqual(employee.department, department)
        self.assertEqual(employee.office, office)
        self.assertEqual(employee.job_title, "Administrator")
        self.assertIs(employee.is_active, False)


class TestDeviceFactory(TestCase):

    def setUp(self):
        self.factories = {
            Manufacturer: ManufacturerFactory(),
            Category: CategoryFactory(),
            Office: OfficeFactory(),
            Department: DepartmentFactory(),
            Employee: EmployeeFactory(),
            Device: DeviceFactory(),
            Assignment: AssignmentFactory(),
            FirmwareUpdate: FirmwareUpdateFactory(),
        }
        self.factory = self.factories[Device]

    # Basic creation

    def test_create_default(self):
        device = self.factory.create()

        self.assertIsInstance(device, Device)
        self.assertTrue(device.device_id)
        self.assertIsNotNone(device.manufacturer)
        self.assertIsInstance(device.manufacturer, Manufacturer)
        self.assertIsInstance(device.category, Category)
        self.assertEqual(device.firmware_version, "1.0.0")
        self.assertEqual(device.state, DeviceStatus.OFFLINE)
        self.assertIsNone(device.last_seen_at)

    def test_create_multiple_devices(self):
        first = self.factory.create()
        second = self.factory.create()
        third = self.factory.create()

        self.assertNotEqual(first.device_id, second.device_id)
        self.assertNotEqual(second.device_id, third.device_id)
        self.assertNotEqual(first.device_id, third.device_id)

    # Manufacturer

    def test_create_generates_manufacturer(self):
        device = self.factory.create()

        self.assertIsNotNone(device.manufacturer)
        self.assertIsInstance(device.manufacturer, Manufacturer)

    def test_create_with_existing_manufacturer(self):
        manufacturer = self.factories[Manufacturer].create()

        device = self.factory.create(manufacturer=manufacturer)

        self.assertEqual(device.manufacturer, manufacturer)

    def test_create_with_none_manufacturer(self):
        device = self.factory.create(manufacturer=None)

        self.assertIsNotNone(device.manufacturer)
        self.assertIsInstance(device.manufacturer, Manufacturer)

    def test_create_with_invalid_manufacturer(self):
        device = self.factory.create(manufacturer="invalid")

        self.assertIsNotNone(device.manufacturer)
        self.assertIsInstance(device.manufacturer, Manufacturer)

    # Category

    def test_create_generates_category(self):
        device = self.factory.create()

        self.assertIsNotNone(device.category)
        self.assertIsInstance(device.category, Category)

    def test_create_with_existing_category(self):
        category = self.factories[Category].create()

        device = self.factory.create(category=category)

        self.assertEqual(device.category, category)

    def test_create_with_none_category(self):
        device = self.factory.create(category=None)

        self.assertIsNotNone(device.category)
        self.assertIsInstance(device.category, Category)

    def test_create_with_invalid_category(self):
        device = self.factory.create(category="invalid")

        self.assertIsNotNone(device.category)
        self.assertIsInstance(device.category, Category)

    # Firmware version

    def test_create_default_firmware_version(self):
        device = self.factory.create()

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_custom_firmware_version(self):
        device = self.factory.create(firmware_version="2.5.1")

        self.assertEqual(device.firmware_version, "2.5.1")

    def test_create_with_invalid_firmware_version_none(self):
        device = self.factory.create(firmware_version=None)

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_invalid_firmware_version_empty(self):
        device = self.factory.create(firmware_version="")

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_invalid_firmware_version_whitespace(self):
        device = self.factory.create(firmware_version="   ")

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_invalid_firmware_version_integer(self):
        device = self.factory.create(firmware_version=123)

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_invalid_firmware_version_list(self):
        device = self.factory.create(firmware_version=[])

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_invalid_firmware_version_dict(self):
        device = self.factory.create(firmware_version={})

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_nonempty_arbitrary_firmware_version(self):
        device = self.factory.create(firmware_version="custom-version")

        self.assertEqual(device.firmware_version, "1.0.0")

    # Device state

    def test_create_default_state(self):
        device = self.factory.create()

        self.assertEqual(device.state, DeviceStatus.OFFLINE)

    def test_create_with_valid_state_online(self):
        device = self.factory.create(state=DeviceStatus.ONLINE)

        self.assertEqual(device.state, DeviceStatus.ONLINE)

    def test_create_with_valid_state_offline(self):
        device = self.factory.create(state=DeviceStatus.OFFLINE)

        self.assertEqual(device.state, DeviceStatus.OFFLINE)

    def test_create_with_valid_state_dfu_in_progress(self):
        device = self.factory.create(state=DeviceStatus.DFU_IN_PROGRESS)

        self.assertEqual(device.state, DeviceStatus.DFU_IN_PROGRESS)

    def test_create_with_valid_state_under_maintenance(self):
        device = self.factory.create(state=DeviceStatus.UNDER_MAINTENANCE)

        self.assertEqual(device.state, DeviceStatus.UNDER_MAINTENANCE)

    def test_create_with_valid_state_retired(self):
        device = self.factory.create(state=DeviceStatus.RETIRED)

        self.assertEqual(device.state, DeviceStatus.RETIRED)

    def test_create_with_invalid_state_none(self):
        device = self.factory.create(state=None)

        self.assertEqual(device.state, DeviceStatus.OFFLINE)

    def test_create_with_invalid_state_empty(self):
        device = self.factory.create(state="")

        self.assertEqual(device.state, DeviceStatus.OFFLINE)

    def test_create_with_invalid_state_unknown(self):
        device = self.factory.create(state="unknown")

        self.assertEqual(device.state, DeviceStatus.OFFLINE)

    def test_create_with_invalid_state_uppercase(self):
        device = self.factory.create(state="ONLINE")

        self.assertEqual(device.state, DeviceStatus.OFFLINE)

    def test_create_with_invalid_state_integer(self):
        device = self.factory.create(state=123)

        self.assertEqual(device.state, DeviceStatus.OFFLINE)

    def test_create_with_invalid_state_list(self):
        device = self.factory.create(state=[])

        self.assertEqual(device.state, DeviceStatus.OFFLINE)

    def test_create_with_explicit_device_status_choice(self):
        device = self.factory.create(state=DeviceStatus.ONLINE)

        self.assertEqual(device.state, DeviceStatus.ONLINE)

    # Last seen at

    def test_create_without_last_seen_at(self):
        device = self.factory.create()

        self.assertIsNone(device.last_seen_at)

    def test_create_with_none_last_seen_at(self):
        device = self.factory.create(last_seen_at=None)

        self.assertIsNone(device.last_seen_at)

    def test_create_with_custom_last_seen_at(self):
        from django.utils import timezone

        last_seen = t_zone.now()

        device = self.factory.create(last_seen_at=last_seen)

        self.assertEqual(device.last_seen_at, last_seen)

    def test_create_with_invalid_last_seen_at_string(self):
        from django.utils import timezone

        before = t_zone.now()
        device = self.factory.create(last_seen_at="yesterday")
        after = t_zone.now()

        self.assertLessEqual(before, device.last_seen_at)
        self.assertLessEqual(device.last_seen_at, after)

    def test_create_with_invalid_last_seen_at_integer(self):
        from django.utils import timezone

        before = t_zone.now()
        device = self.factory.create(last_seen_at=123)
        after = t_zone.now()

        self.assertLessEqual(before, device.last_seen_at)
        self.assertLessEqual(device.last_seen_at, after)

    def test_create_with_invalid_last_seen_at_list(self):
        from django.utils import timezone

        before = t_zone.now()
        device = self.factory.create(last_seen_at=[])
        after = t_zone.now()

        self.assertLessEqual(before, device.last_seen_at)
        self.assertLessEqual(device.last_seen_at, after)

    def test_create_updates_current_time_for_each_device(self):
        from django.utils import timezone

        first = self.factory.create(last_seen_at="invalid")
        first_time = first.last_seen_at

        second = self.factory.create(last_seen_at="invalid")

        self.assertGreaterEqual(second.last_seen_at, first_time)
        self.assertLessEqual(second.last_seen_at, t_zone.now())

    # Combined custom values

    def test_create_with_all_custom_values(self):
        from django.utils import timezone

        manufacturer = self.factories[Manufacturer].create()
        category = self.factories[Category].create()
        last_seen = t_zone.now()

        device = self.factory.create(
            manufacturer=manufacturer,
            category=category,
            firmware_version="3.2.1",
            state=DeviceStatus.ONLINE,
            last_seen_at=last_seen,
        )

        self.assertEqual(device.manufacturer, manufacturer)
        self.assertEqual(device.category, category)
        self.assertEqual(device.firmware_version, "3.2.1")
        self.assertEqual(device.state, DeviceStatus.ONLINE)
        self.assertEqual(device.last_seen_at, last_seen)

    # Batch creation

    def test_create_batch(self):
        devices = self.factory.create_batch(size=5)

        self.assertEqual(len(devices), 5)
        self.assertTrue(
            all(isinstance(device, Device) for device in devices)
        )

    def test_create_batch_generates_unique_device_ids(self):
        devices = self.factory.create_batch(size=10)
        device_ids = [device.device_id for device in devices]

        self.assertEqual(len(device_ids), len(set(device_ids)))
        self.assertEqual(
            Device.objects.filter(device_id__in=device_ids).count(),
            10,
        )

    def test_create_batch_generates_valid_relations(self):
        devices = self.factory.create_batch(size=5)

        for device in devices:
            self.assertIsInstance(device.manufacturer, Manufacturer)
            self.assertIsInstance(device.category, Category)

    def test_create_with_firmware_version_with_spaces(self):
        device = self.factory.create(firmware_version="  1.2.3  ")

        self.assertEqual(device.firmware_version, "1.2.3")

    def test_create_with_firmware_version_max_length(self):
        device = self.factory.create(firmware_version="1234567890")

        self.assertEqual(device.firmware_version, "1234567890")

    def test_create_with_firmware_version_exceeding_max_length(self):
        device = self.factory.create(firmware_version="12345678901")

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_firmware_version_empty_string(self):
        device = self.factory.create(firmware_version="")

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_firmware_version_whitespace_only(self):
        device = self.factory.create(firmware_version="     ")

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_firmware_version_none(self):
        device = self.factory.create(firmware_version=None)

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_with_firmware_version_non_string(self):
        device = self.factory.create(firmware_version=123)

        self.assertEqual(device.firmware_version, "1.0.0")

    def test_create_without_firmware_version(self):
        device = self.factory.create()

        self.assertEqual(device.firmware_version, "1.0.0")

@unittest.skipUnless(
    connection.vendor == "sqlite",
    "SQLite-specific device ID behavior",
)
class TestDeviceIdSQLite(TestCase):

    def setUp(self):
        self.factory = DeviceFactory()

    def test_first_device_id(self):
        device = self.factory.create()

        self.assertEqual(device.device_id, "device-001")

    def test_sequential_device_ids(self):
        first = self.factory.create()
        second = self.factory.create()
        third = self.factory.create()

        self.assertEqual(first.device_id, "device-001")
        self.assertEqual(second.device_id, "device-002")
        self.assertEqual(third.device_id, "device-003")

    def test_device_id_after_deleting_last_device(self):
        first = self.factory.create()
        second = self.factory.create()

        second.delete()

        third = self.factory.create()

        self.assertEqual(first.device_id, "device-001")
        self.assertEqual(third.device_id, "device-002")

    def test_device_id_after_deleting_middle_device(self):
        first = self.factory.create()
        second = self.factory.create()
        third = self.factory.create()

        second.delete()

        fourth = self.factory.create()

        self.assertEqual(fourth.device_id, "device-004")


@unittest.skipUnless(
    connection.vendor == "postgresql",
    "PostgreSQL-specific device ID behavior",
)
class TestDeviceIdPostgreSQL(TestCase):

    def setUp(self):
        self.factory = DeviceFactory()

    def test_first_device_id(self):
        device = self.factory.create()

        self.assertEqual(device.device_id, "device-001")

    def test_sequential_device_ids(self):
        first = self.factory.create()
        second = self.factory.create()
        third = self.factory.create()

        self.assertEqual(first.device_id, "device-001")
        self.assertEqual(second.device_id, "device-002")
        self.assertEqual(third.device_id, "device-003")

    def test_device_id_after_deleting_last_device(self):
        first = self.factory.create()
        second = self.factory.create()
        second_id = second.device_id

        second.delete()

        third = self.factory.create()

        self.assertEqual(first.device_id, "device-001")
        self.assertEqual(second_id, "device-002")
        self.assertIsNone(second.device_id)
        self.assertFalse(Device.objects.filter(pk="device-002").exists())
        self.assertEqual(third.device_id, "device-003")

    def test_device_id_after_deleting_middle_device(self):
        first = self.factory.create()
        second = self.factory.create()
        second_id = second.device_id
        third = self.factory.create()

        second.delete()

        fourth = self.factory.create()

        self.assertEqual(first.device_id, "device-001")
        self.assertEqual(second_id, "device-002")
        self.assertIsNone(second.device_id)
        self.assertFalse(Device.objects.filter(pk="device-002").exists())
        self.assertEqual(third.device_id, "device-003")
        self.assertEqual(fourth.device_id, "device-004")


class TestAssignmentFactory(TestCase):

    def setUp(self):
        self.factory = AssignmentFactory()

    def test_create_default_assignment(self):
        assignment = self.factory.create()

        self.assertIsInstance(assignment, Assignment)
        self.assertIsNotNone(assignment.pk)
        self.assertIsInstance(assignment.device, Device)
        self.assertIsInstance(assignment.employee, Employee)
        self.assertIsInstance(assignment.assigned_by, Employee)
        self.assertIsNone(assignment.returned_by)
        self.assertIsNone(assignment.returned_at)
        self.assertEqual(assignment.notes, "")

    def test_created_assignment_exists_in_database(self):
        assignment = self.factory.create()

        self.assertTrue(Assignment.objects.filter(pk=assignment.pk).exists())

    def test_preserve_passed_device(self):
        device = self.factory.device.create()

        assignment = self.factory.create(device=device)

        self.assertEqual(assignment.device_id, device.pk)

    def test_generate_device_when_device_is_none(self):
        assignment = self.factory.create(device=None)

        self.assertIsInstance(assignment.device, Device)

    def test_generate_device_when_wrong_type_passed(self):
        assignment = self.factory.create(device="INVALID")

        self.assertIsInstance(assignment.device, Device)

    def test_preserve_passed_employee(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(employee=employee)

        self.assertEqual(assignment.employee_id, employee.pk)

    def test_generate_employee_when_wrong_type_passed(self):
        assignment = self.factory.create(employee="INVALID")

        self.assertIsInstance(assignment.employee, Employee)

    def test_preserve_passed_assigned_by(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(assigned_by=employee)

        self.assertEqual(assignment.assigned_by_id, employee.pk)

    def test_generate_assigned_by_when_wrong_type_passed(self):
        assignment = self.factory.create(assigned_by="INVALID")

        self.assertIsInstance(assignment.assigned_by, Employee)

    def test_generate_returned_by_when_wrong_type_passed(self):
        assignment = self.factory.create(returned_by="INVALID")

        self.assertIsInstance(assignment.returned_by, Employee)
        self.assertIsNotNone(assignment.returned_at)

    def test_generate_another_device_when_device_already_assigned(self):
        first = self.factory.create()

        second = self.factory.create(device=first.device)

        self.assertNotEqual(second.device_id, first.device_id)

    def test_allow_device_with_previous_returned_assignment(self):
        device = self.factory.device.create()
        employee = self.factory.employee.create()

        first = self.factory.create(
            device=device,
            returned_by=employee,
            returned_at=t_zone.now() + timedelta(days=2),
        )

        second = self.factory.create(device=device)

        self.assertEqual(first.device_id, second.device_id)

    def test_multiple_active_assignments_have_different_devices(self):
        first = self.factory.create()
        second = self.factory.create(device=first.device)
        third = self.factory.create(device=first.device)

        self.assertEqual(
            len({
                first.device_id,
                second.device_id,
                third.device_id,
            }),
            3,
        )

    def test_returned_by_none_forces_returned_at_none(self):
        assignment = self.factory.create(
            returned_by=None,
            returned_at=t_zone.now() + timedelta(days=2),
        )

        self.assertIsNone(assignment.returned_by)
        self.assertIsNone(assignment.returned_at)

    def test_returned_by_without_returned_at_generates_date(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(returned_by=employee)

        self.assertEqual(assignment.returned_by_id, employee.pk)
        self.assertIsNotNone(assignment.returned_at)

    def test_returned_at_without_returned_by_is_removed(self):
        assignment = self.factory.create(
            returned_at=t_zone.now() + timedelta(days=2),
        )

        self.assertIsNone(assignment.returned_by)
        self.assertIsNone(assignment.returned_at)

    def test_invalid_returned_at_type_is_replaced(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(
            returned_by=employee,
            returned_at="INVALID",
        )

        self.assertIsNotNone(assignment.returned_at)
        self.assertIsInstance(assignment.returned_at, datetime)

    def test_returned_at_too_close_to_now_is_replaced(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=t_zone.now() + timedelta(seconds=10),
        )

        self.assertGreater(
            assignment.returned_at,
            t_zone.now() + timedelta(seconds=60),
        )

    def test_valid_future_returned_at_is_preserved(self):
        employee = self.factory.employee.create()
        returned_at = t_zone.now() + timedelta(days=5)

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=returned_at,
        )

        self.assertEqual(assignment.returned_at, returned_at)

    def test_naive_returned_at_becomes_aware(self):
        employee = self.factory.employee.create()
        returned_at = datetime.now() + timedelta(days=2)

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=returned_at,
        )

        self.assertTrue(t_zone.is_aware(assignment.returned_at))

    def test_aware_returned_at_remains_aware(self):
        employee = self.factory.employee.create()
        returned_at = t_zone.now() + timedelta(days=2)

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=returned_at,
        )

        self.assertTrue(t_zone.is_aware(assignment.returned_at))

    def test_default_notes(self):
        assignment = self.factory.create()

        self.assertEqual(assignment.notes, "")

    def test_preserve_valid_notes(self):
        notes = "Device assigned to employee"

        assignment = self.factory.create(notes=notes)

        self.assertEqual(assignment.notes, notes)

    def test_empty_notes_are_allowed(self):
        assignment = self.factory.create(notes="")

        self.assertEqual(assignment.notes, "")

    def test_whitespace_notes_are_replaced(self):
        assignment = self.factory.create(notes="     ")

        self.assertEqual(assignment.notes, "")

    def test_none_notes_are_replaced(self):
        assignment = self.factory.create(notes=None)

        self.assertEqual(assignment.notes, "")

    def test_wrong_type_notes_are_replaced(self):
        assignment = self.factory.create(notes=12345)

        self.assertEqual(assignment.notes, "")

    def test_notes_longer_than_max_length_are_replaced(self):
        assignment = self.factory.create(notes="A" * 1001)

        self.assertEqual(assignment.notes, "")

    def test_notes_at_max_length_are_preserved(self):
        notes = "A" * 1000

        assignment = self.factory.create(notes=notes)

        self.assertEqual(assignment.notes, notes)

    def test_created_assignment_satisfies_return_fields_constraint(self):
        assignment = self.factory.create(
            returned_by=self.factory.employee.create(),
        )

        self.assertTrue(
            (
                assignment.returned_by is None
                and assignment.returned_at is None
            )
            or
            (
                assignment.returned_by is not None
                and assignment.returned_at is not None
            )
        )

    def test_created_assignment_has_return_date_after_assignment_date(self):
        assignment = self.factory.create(
            returned_by=self.factory.employee.create(),
        )

        self.assertGreaterEqual(
            assignment.returned_at,
            assignment.assigned_at,
        )

    def test_created_assignment_is_saved_with_consistent_values(self):
        assignment = self.factory.create(
            returned_by=self.factory.employee.create(),
            notes="Test assignment",
        )

        assignment.refresh_from_db()

        self.assertIsNotNone(assignment.pk)
        self.assertIsNotNone(assignment.returned_by)
        self.assertIsNotNone(assignment.returned_at)
        self.assertGreaterEqual(
            assignment.returned_at,
            assignment.assigned_at,
        )
        self.assertEqual(assignment.notes, "Test assignment")

    def test_date_without_time_is_replaced(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=date.today(),
        )

        self.assertIsInstance(assignment.returned_at, datetime)
        self.assertTrue(t_zone.is_aware(assignment.returned_at))

    def test_repeated_creation_with_same_device(self):
        device = self.factory.device.create()

        assignments = [
            self.factory.create(device=device)
            for _ in range(10)
        ]

        device_ids = [item.device_id for item in assignments]

        self.assertEqual(len(set(device_ids)), 10)
        self.assertEqual(
            Assignment.objects.filter(
                device_id__in=device_ids,
                returned_at__isnull=True,
            ).count(),
            10,
        )


class TestFirmwareUpdateFactoryStress(TestCase):

    def setUp(self):
        self.factory = FirmwareUpdateFactory()
        self.device = DeviceFactory().create()

    def _assert_every_status(self, status):
        obj = self.factory.create(device=self.device, status=status)

        self.assertIsNotNone(obj.pk)
        self.assertEqual(obj.status, status)

    def test_every_status_pending(self):
        self._assert_every_status(FirmwareUpdateStatus.PENDING)

    def test_every_status_in_progress(self):
        self._assert_every_status(FirmwareUpdateStatus.IN_PROGRESS)

    def test_every_status_completed(self):
        self._assert_every_status(FirmwareUpdateStatus.COMPLETED)

    def test_every_status_failed(self):
        self._assert_every_status(FirmwareUpdateStatus.FAILED)

    def test_every_status_cancelled(self):
        self._assert_every_status(FirmwareUpdateStatus.CANCELLED)

    def _assert_cancelled_started_at(self, started_at):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=FirmwareUpdateStatus.CANCELLED,
            started_at=started_at,
        )

        self.assertEqual(obj.status, FirmwareUpdateStatus.CANCELLED)
        self.assertIsNotNone(obj.completed_at)

        if started_at is None:
            self.assertIsNone(obj.started_at)
        else:
            self.assertIsInstance(obj.started_at, datetime)
            self.assertTrue(t_zone.is_aware(obj.started_at))

        if obj.started_at is not None:
            self.assertGreaterEqual(obj.completed_at, obj.started_at)

    def test_cancelled_started_at_none(self):
        self._assert_cancelled_started_at(None)

    def test_cancelled_started_at_invalid_string(self):
        self._assert_cancelled_started_at("invalid")

    def test_cancelled_started_at_integer(self):
        self._assert_cancelled_started_at(123)

    def test_cancelled_started_at_naive_datetime(self):
        self._assert_cancelled_started_at(datetime.now())

    def test_cancelled_started_at_aware_datetime(self):
        self._assert_cancelled_started_at(datetime.now(timezone.utc))

    def test_cancelled_started_at_past_datetime(self):
        self._assert_cancelled_started_at(
            datetime.now(timezone.utc) - timedelta(days=100)
        )

    def test_cancelled_started_at_future_datetime(self):
        self._assert_cancelled_started_at(
            datetime.now(timezone.utc) + timedelta(days=365)
        )

    def _assert_finished_status_started_at(self, status, started_at):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=status,
            started_at=started_at,
        )

        self.assertIsInstance(obj.started_at, datetime)
        self.assertTrue(t_zone.is_aware(obj.started_at))
        self.assertIsInstance(obj.completed_at, datetime)
        self.assertTrue(t_zone.is_aware(obj.completed_at))
        self.assertGreaterEqual(obj.completed_at, obj.started_at)

    def test_finished_completed_started_at_none(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.COMPLETED, None
        )

    def test_finished_completed_started_at_invalid(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.COMPLETED, "invalid"
        )

    def test_finished_completed_started_at_integer(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.COMPLETED, 123
        )

    def test_finished_completed_started_at_naive_datetime(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.COMPLETED, datetime.now()
        )

    def test_finished_completed_started_at_past_datetime(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.COMPLETED,
            datetime.now(timezone.utc) - timedelta(days=100),
        )

    def test_finished_completed_started_at_future_datetime(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.COMPLETED,
            datetime.now(timezone.utc) + timedelta(days=365),
        )

    def test_finished_failed_started_at_none(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.FAILED, None
        )

    def test_finished_failed_started_at_invalid(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.FAILED, "invalid"
        )

    def test_finished_failed_started_at_integer(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.FAILED, 123
        )

    def test_finished_failed_started_at_naive_datetime(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.FAILED, datetime.now()
        )

    def test_finished_failed_started_at_past_datetime(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.FAILED,
            datetime.now(timezone.utc) - timedelta(days=100),
        )

    def test_finished_failed_started_at_future_datetime(self):
        self._assert_finished_status_started_at(
            FirmwareUpdateStatus.FAILED,
            datetime.now(timezone.utc) + timedelta(days=365),
        )

    def _assert_completed_at(self, completed_at):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=FirmwareUpdateStatus.COMPLETED,
            started_at=datetime.now(timezone.utc) + timedelta(days=30),
            completed_at=completed_at,
        )

        self.assertGreaterEqual(obj.completed_at, obj.started_at)
        self.assertTrue(t_zone.is_aware(obj.completed_at))

    def test_completed_at_none(self):
        self._assert_completed_at(None)

    def test_completed_at_invalid(self):
        self._assert_completed_at("invalid")

    def test_completed_at_integer(self):
        self._assert_completed_at(123)

    def test_completed_at_naive_datetime(self):
        self._assert_completed_at(datetime.now())

    def test_completed_at_past_datetime(self):
        self._assert_completed_at(
            datetime.now(timezone.utc) - timedelta(days=365)
        )

    def test_completed_at_future_datetime(self):
        self._assert_completed_at(
            datetime.now(timezone.utc) + timedelta(days=365)
        )

    def _assert_target_version(self, target_version):
        obj = self.factory.create(
            device=self.device,
            target_version=target_version,
        )

        self.assertIsInstance(obj.target_version, str)
        self.assertGreater(len(obj.target_version), 0)
        self.assertLessEqual(len(obj.target_version), 10)
        self.assertTrue(obj.target_version.strip())
        self.assertNotEqual(obj.target_version, obj.current_version)

    def test_target_version_none(self):
        self._assert_target_version(None)

    def test_target_version_empty(self):
        self._assert_target_version("")

    def test_target_version_whitespace(self):
        self._assert_target_version("       ")

    def test_target_version_integer(self):
        self._assert_target_version(123)

    def test_target_version_list(self):
        self._assert_target_version([])

    def test_target_version_dict(self):
        self._assert_target_version({})

    def test_target_version_exceeds_max_length(self):
        self._assert_target_version("A" * 11)

    def test_target_version_same_as_current_version(self):
        self._assert_target_version("1.0.0")

    def _assert_failed_error_message(self, error_message):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=FirmwareUpdateStatus.FAILED,
            error_message=error_message,
        )

        self.assertTrue(obj.error_message)
        self.assertLessEqual(len(obj.error_message), 1000)

    def test_failed_error_message_none(self):
        self._assert_failed_error_message(None)

    def test_failed_error_message_empty(self):
        self._assert_failed_error_message("")

    def test_failed_error_message_whitespace(self):
        self._assert_failed_error_message("       ")

    def test_failed_error_message_integer(self):
        self._assert_failed_error_message(123)

    def test_failed_error_message_list(self):
        self._assert_failed_error_message([])

    def test_failed_error_message_dict(self):
        self._assert_failed_error_message({})

    def test_failed_error_message_exceeds_max_length(self):
        self._assert_failed_error_message("X" * 1001)

    def _assert_non_failed_error_message(self, error_message):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=FirmwareUpdateStatus.COMPLETED,
            error_message=error_message,
        )

        self.assertEqual(obj.error_message, "")

    def test_non_failed_error_message_none(self):
        self._assert_non_failed_error_message(None)

    def test_non_failed_error_message_valid_text(self):
        self._assert_non_failed_error_message("Something went wrong")

    def test_non_failed_error_message_whitespace(self):
        self._assert_non_failed_error_message("       ")

    def test_non_failed_error_message_integer(self):
        self._assert_non_failed_error_message(123)

    def test_non_failed_error_message_list(self):
        self._assert_non_failed_error_message([])

    def test_many_in_progress_updates_same_device(self):
        objects = [
            self.factory.create(
                device=self.device,
                status=FirmwareUpdateStatus.IN_PROGRESS,
            )
            for _ in range(20)
        ]

        self.assertEqual(len(objects), 20)
        self.assertEqual(
            FirmwareUpdate.objects.filter(
                device=self.device,
                status=FirmwareUpdateStatus.IN_PROGRESS,
            ).count(),
            1,
        )
        self.assertEqual(
            FirmwareUpdate.objects.filter(
                device=self.device,
                status=FirmwareUpdateStatus.PENDING,
            ).count(),
            19,
        )

    def test_many_devices_and_updates(self):
        devices = [DeviceFactory().create() for _ in range(10)]

        for device in devices:
            for status in FirmwareUpdateStatus.values:
                self.factory.create(device=device, status=status)

        for device in devices:
            self.assertEqual(
                FirmwareUpdate.objects.filter(device=device).count(),
                5,
            )
            self.assertEqual(
                FirmwareUpdate.objects.filter(
                    device=device,
                    status=FirmwareUpdateStatus.IN_PROGRESS,
                ).count(),
                1,
            )

    def _assert_target_version_boundary(self, target_version):
        obj = self.factory.create(
            device=self.device,
            target_version=target_version,
        )

        self.assertGreater(len(obj.target_version), 0)
        self.assertLessEqual(len(obj.target_version), 10)
        self.assertNotEqual(obj.target_version, obj.current_version)

    def test_target_version_boundary_one_character(self):
        self._assert_target_version_boundary("A")

    def test_target_version_boundary_ten_digits(self):
        self._assert_target_version_boundary("1234567890")

    def test_target_version_boundary_ten_characters(self):
        self._assert_target_version_boundary("A" * 10)

    def test_target_version_boundary_surrounding_spaces(self):
        self._assert_target_version_boundary(" A ")

    def test_next_version_many_calls(self):
        current = self.device.firmware_version

        for _ in range(100):
            result = self.factory.get_next_version(current)

            self.assertIsInstance(result, str)
            self.assertEqual(len(result), len(current))
            self.assertNotEqual(result, current)
            self.assertTrue(result[-1].isalnum())
            self.assertEqual(result[:-1], current[:-1])

    def test_historical_started_at_is_preserved(self):
        historical = t_zone.now() - timedelta(days=100)

        for status in (
            FirmwareUpdateStatus.IN_PROGRESS,
            FirmwareUpdateStatus.COMPLETED,
            FirmwareUpdateStatus.FAILED,
            FirmwareUpdateStatus.CANCELLED,
        ):
            with self.subTest(status=status):
                update = self.factory.create(
                    status=status,
                    started_at=historical,
                )

                self.assertEqual(update.started_at, historical)
                self.assertTrue(t_zone.is_aware(update.started_at))


    def test_historical_completed_at_is_preserved(self):
        started = t_zone.now() - timedelta(days=20)
        completed = t_zone.now() - timedelta(days=10)

        for status in (
            FirmwareUpdateStatus.COMPLETED,
            FirmwareUpdateStatus.FAILED,
            FirmwareUpdateStatus.CANCELLED,
        ):
            with self.subTest(status=status):
                update = self.factory.create(
                    status=status,
                    started_at=started,
                    completed_at=completed,
                )

                self.assertEqual(update.started_at, started)
                self.assertEqual(update.completed_at, completed)
                self.assertGreaterEqual(update.completed_at, update.started_at)
                self.assertTrue(t_zone.is_aware(update.started_at))
                self.assertTrue(t_zone.is_aware(update.completed_at))


    def test_historical_naive_datetimes_are_preserved(self):
        started = datetime.now() - timedelta(days=20)
        completed = datetime.now() - timedelta(days=10)

        update = self.factory.create(
            status=FirmwareUpdateStatus.COMPLETED,
            started_at=started,
            completed_at=completed,
        )

        expected_started = t_zone.make_aware(started)
        expected_completed = t_zone.make_aware(completed)

        self.assertEqual(update.started_at, expected_started)
        self.assertEqual(update.completed_at, expected_completed)
        self.assertTrue(t_zone.is_aware(update.started_at))
        self.assertTrue(t_zone.is_aware(update.completed_at))

class TestMaintenanceFactory(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.factories = {
            Device: DeviceFactory(),
            Employee: EmployeeFactory(),
            Maintenance: MaintenanceFactory(),
        }

    def setUp(self):
        self.factory = self.factories[Maintenance]

    # --------------------------------------------------
    # Basic creation
    # --------------------------------------------------

    def test_create_default(self):
        maintenance = self.factory.create()

        self.assertIsInstance(maintenance, Maintenance)
        self.assertIsNotNone(maintenance.device)
        self.assertIsNotNone(maintenance.reported_by)
        self.assertIsNotNone(maintenance.assigned_to)
        self.assertEqual(maintenance.maintenance_type, MaintenanceType.DIAGNOSTICS)
        self.assertEqual(maintenance.status, MaintenanceStatus.PENDING)
        self.assertIsNone(maintenance.started_at)
        self.assertIsNone(maintenance.completed_at)
        self.assertEqual(maintenance.description, "")
        self.assertEqual(maintenance.resolution, "")
        self.assertIsNotNone(maintenance.reported_at)

    def test_every_status_without_arguments(self):
        for status in MaintenanceStatus.values:
            with self.subTest(status=status):
                maintenance = self.factory.create(status=status)

                self.assertEqual(maintenance.status, status)

                if status == MaintenanceStatus.PENDING:
                    self.assertIsNone(maintenance.started_at)
                    self.assertIsNone(maintenance.completed_at)
                    self.assertEqual(maintenance.resolution, "")

                elif status == MaintenanceStatus.IN_PROGRESS:
                    self.assertIsNotNone(maintenance.started_at)
                    self.assertIsNone(maintenance.completed_at)
                    self.assertEqual(maintenance.resolution, "")

                else:
                    self.assertIsNotNone(maintenance.completed_at)
                    self.assertEqual(maintenance.resolution, "Resolution")

    # --------------------------------------------------
    # Maintenance type and status
    # --------------------------------------------------

    def test_every_maintenance_type(self):
        for maintenance_type in MaintenanceType.values:
            with self.subTest(maintenance_type=maintenance_type):
                maintenance = self.factory.create(
                    maintenance_type=maintenance_type
                )
                self.assertEqual(maintenance.maintenance_type, maintenance_type)

    def test_invalid_maintenance_type(self):
        for value in (None, "", "invalid", 123):
            with self.subTest(value=value):
                maintenance = self.factory.create(maintenance_type=value)
                self.assertEqual(
                    maintenance.maintenance_type,
                    MaintenanceType.DIAGNOSTICS,
                )

    def test_invalid_status(self):
        for value in (None, "", "invalid", 123):
            with self.subTest(value=value):
                maintenance = self.factory.create(status=value)
                self.assertEqual(maintenance.status, MaintenanceStatus.PENDING)

    # --------------------------------------------------
    # Foreign keys
    # --------------------------------------------------

    def test_missing_foreign_keys_are_generated(self):
        maintenance = self.factory.create(
            device=None,
            reported_by=None,
            assigned_to=None,
        )

        self.assertIsInstance(maintenance.device, Device)
        self.assertIsInstance(maintenance.reported_by, Employee)
        self.assertIsInstance(maintenance.assigned_to, Employee)

    def test_invalid_foreign_keys_are_replaced(self):
        maintenance = self.factory.create(
            device="invalid",
            reported_by="invalid",
            assigned_to="invalid",
        )

        self.assertIsInstance(maintenance.device, Device)
        self.assertIsInstance(maintenance.reported_by, Employee)
        self.assertIsInstance(maintenance.assigned_to, Employee)

    def test_explicit_foreign_keys_are_preserved(self):
        device = DeviceFactory().create()
        reported_by = EmployeeFactory().create()
        assigned_to = EmployeeFactory().create()

        maintenance = self.factory.create(
            device=device,
            reported_by=reported_by,
            assigned_to=assigned_to,
        )

        self.assertEqual(maintenance.device, device)
        self.assertEqual(maintenance.reported_by, reported_by)
        self.assertEqual(maintenance.assigned_to, assigned_to)

    # --------------------------------------------------
    # started_at
    # --------------------------------------------------

    def test_pending_started_at_is_none(self):
        maintenance = self.factory.create(
            status=MaintenanceStatus.PENDING,
            started_at=t_zone.now(),
        )

        self.assertIsNone(maintenance.started_at)

    def test_in_progress_started_at_is_generated(self):
        maintenance = self.factory.create(
            status=MaintenanceStatus.IN_PROGRESS,
            started_at=None,
        )

        self.assertIsNotNone(maintenance.started_at)
        self.assertTrue(t_zone.is_aware(maintenance.started_at))

    def test_cancelled_started_at_stress(self):
        historical = t_zone.now() - timedelta(days=30)
        future = t_zone.now() + timedelta(days=30)
        naive = datetime(2020, 1, 1)

        cases = [
            (None, None),
            ("invalid", "generated"),
            (123, "generated"),
            (naive, "preserved"),
            (historical, "preserved"),
            (future, "preserved"),
        ]

        for value, expected in cases:
            with self.subTest(value=value):
                maintenance = self.factory.create(
                    status=MaintenanceStatus.CANCELLED,
                    started_at=value,
                )

                if expected is None:
                    self.assertIsNone(maintenance.started_at)
                elif expected == "generated":
                    self.assertIsNotNone(maintenance.started_at)
                    self.assertTrue(t_zone.is_aware(maintenance.started_at))
                elif expected == "preserved":
                    expected_value = (
                        t_zone.make_aware(value)
                        if t_zone.is_naive(value)
                        else value
                    )
                    self.assertEqual(maintenance.started_at, expected_value)

    def test_finished_status_started_at_stress(self):
        historical = t_zone.now() - timedelta(days=30)
        future = t_zone.now() + timedelta(days=30)
        naive = datetime(2020, 1, 1)

        values = [None, "invalid", 123, naive, historical, future]

        for status in (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
        ):
            for value in values:
                with self.subTest(status=status, value=value):
                    maintenance = self.factory.create(
                        status=status,
                        started_at=value,
                    )

                    self.assertIsNotNone(maintenance.started_at)
                    self.assertTrue(t_zone.is_aware(maintenance.started_at))

                    if isinstance(value, datetime):
                        expected = (
                            t_zone.make_aware(value)
                            if t_zone.is_naive(value)
                            else value
                        )
                        self.assertEqual(maintenance.started_at, expected)

    def test_historical_started_at_is_preserved(self):
        historical = t_zone.now() - timedelta(days=365)

        for status in (
            MaintenanceStatus.IN_PROGRESS,
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
            MaintenanceStatus.CANCELLED,
        ):
            with self.subTest(status=status):
                maintenance = self.factory.create(
                    status=status,
                    started_at=historical,
                )

                self.assertEqual(maintenance.started_at, historical)

    # --------------------------------------------------
    # completed_at
    # --------------------------------------------------

    def test_pending_and_in_progress_completed_at_is_none(self):
        for status in (
            MaintenanceStatus.PENDING,
            MaintenanceStatus.IN_PROGRESS,
        ):
            with self.subTest(status=status):
                maintenance = self.factory.create(
                    status=status,
                    completed_at=t_zone.now(),
                )

                self.assertIsNone(maintenance.completed_at)

    def test_completed_at_stress(self):
        started = t_zone.now() - timedelta(days=10)
        historical_before = started - timedelta(days=2)
        historical_after = started + timedelta(days=2)
        future = t_zone.now() + timedelta(days=30)
        naive = datetime(2020, 1, 1)

        values = [
            None,
            "invalid",
            123,
            naive,
            historical_before,
            historical_after,
            future,
        ]

        for status in (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
            MaintenanceStatus.CANCELLED,
        ):
            for value in values:
                with self.subTest(status=status, value=value):
                    maintenance = self.factory.create(
                        status=status,
                        started_at=started,
                        completed_at=value,
                    )

                    self.assertIsNotNone(maintenance.completed_at)
                    self.assertTrue(t_zone.is_aware(maintenance.completed_at))
                    self.assertGreaterEqual(
                        maintenance.completed_at,
                        maintenance.started_at,
                    )

                    if isinstance(value, datetime):
                        expected = (
                            t_zone.make_aware(value)
                            if t_zone.is_naive(value)
                            else value
                        )

                        if expected >= started:
                            self.assertEqual(maintenance.completed_at, expected)

    def test_historical_completed_at_is_preserved(self):
        started = t_zone.now() - timedelta(days=20)
        completed = started + timedelta(days=5)

        for status in (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
            MaintenanceStatus.CANCELLED,
        ):
            with self.subTest(status=status):
                maintenance = self.factory.create(
                    status=status,
                    started_at=started,
                    completed_at=completed,
                )

                self.assertEqual(maintenance.completed_at, completed)

    def test_historical_completed_at_is_corrected(self):
        started = t_zone.now() - timedelta(days=10)
        completed = started - timedelta(days=5)

        maintenance = self.factory.create(
            status=MaintenanceStatus.COMPLETED,
            started_at=started,
            completed_at=completed,
        )

        self.assertGreater(
            maintenance.completed_at,
            maintenance.started_at,
        )

    def test_naive_historical_datetimes_are_preserved(self):
        started = datetime(2020, 1, 1, 10, 0)
        completed = datetime(2020, 1, 2, 10, 0)

        maintenance = self.factory.create(
            status=MaintenanceStatus.COMPLETED,
            started_at=started,
            completed_at=completed,
        )

        self.assertEqual(
            maintenance.started_at,
            t_zone.make_aware(started),
        )
        self.assertEqual(
            maintenance.completed_at,
            t_zone.make_aware(completed),
        )

    # --------------------------------------------------
    # Description
    # --------------------------------------------------

    def test_description_stress(self):
        values = [
            None,
            123,
            "",
            "   ",
            "  Description  ",
            "D" * 1000,
            "D" * 1001,
        ]

        expected = [
            "",
            "",
            "",
            "",
            "Description",
            "D" * 1000,
            "",
        ]

        for value, expected_value in zip(values, expected):
            with self.subTest(value=value):
                maintenance = self.factory.create(description=value)
                self.assertEqual(maintenance.description, expected_value)

    def test_valid_description_is_preserved(self):
        description = "  Hardware diagnostics  "

        maintenance = self.factory.create(description=description)

        self.assertEqual(
            maintenance.description,
            "Hardware diagnostics",
        )

    # --------------------------------------------------
    # Resolution
    # --------------------------------------------------

    def test_final_status_resolution_stress(self):
        values = [
            None,
            123,
            "",
            "   ",
            "  Resolved successfully  ",
            "R" * 1000,
            "R" * 1001,
        ]

        expected = [
            "Resolution",
            "Resolution",
            "Resolution",
            "Resolution",
            "Resolved successfully",
            "R" * 1000,
            "Resolution",
        ]

        for status in (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
        ):
            for value, expected_value in zip(values, expected):
                with self.subTest(status=status, value=value):
                    maintenance = self.factory.create(
                        status=status,
                        resolution=value,
                    )
                    self.assertEqual(
                        maintenance.resolution,
                        expected_value,
                    )

    def test_cancelled_resolution_stress(self):
        values = [
            None,
            123,
            "",
            "   ",
            "  Cancelled by request  ",
            "R" * 1000,
            "R" * 1001,
        ]

        expected = [
            "Resolution",
            "Resolution",
            "",
            "",
            "Cancelled by request",
            "R" * 1000,
            "Resolution",
        ]

        for value, expected_value in zip(values, expected):
            with self.subTest(value=value):
                maintenance = self.factory.create(
                    status=MaintenanceStatus.CANCELLED,
                    resolution=value,
                )
                self.assertEqual(
                    maintenance.resolution,
                    expected_value,
                )

    def test_pending_and_in_progress_resolution_is_empty(self):
        for status in (
            MaintenanceStatus.PENDING,
            MaintenanceStatus.IN_PROGRESS,
        ):
            with self.subTest(status=status):
                maintenance = self.factory.create(
                    status=status,
                    resolution="Some resolution",
                )
                self.assertEqual(maintenance.resolution, "")

    def test_default_resolution_for_final_statuses(self):
        for status in (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
            MaintenanceStatus.CANCELLED,
        ):
            with self.subTest(status=status):
                maintenance = self.factory.create(status=status)
                self.assertEqual(maintenance.resolution, "Resolution")

    # --------------------------------------------------
    # Multiple maintenance records
    # --------------------------------------------------

    def test_multiple_in_progress_maintenances_for_same_device(self):
        device = DeviceFactory().create()

        maintenances = [
            self.factory.create(
                device=device,
                status=MaintenanceStatus.IN_PROGRESS,
            )
            for _ in range(20)
        ]

        self.assertEqual(len(maintenances), 20)

        for maintenance in maintenances:
            self.assertEqual(maintenance.device, device)
            self.assertEqual(
                maintenance.status,
                MaintenanceStatus.IN_PROGRESS,
            )

    def test_many_devices_and_maintenances(self):
        statuses = list(MaintenanceStatus.values)

        for _ in range(10):
            device = DeviceFactory().create()

            for status in statuses:
                with self.subTest(device=device.pk, status=status):
                    maintenance = self.factory.create(
                        device=device,
                        status=status,
                    )

                    self.assertEqual(maintenance.device, device)
                    self.assertEqual(maintenance.status, status)

class TestDeviceHistoryFactory(TestCase):

    def setUp(self):
        self.factories = {
            Device: DeviceFactory(),
            Employee: EmployeeFactory(),
            DeviceHistory: DeviceHistoryFactory(),
        }
        self.factory = self.factories[DeviceHistory]

    # --------------------------------------------------
    # Factory registration
    # --------------------------------------------------

    def test_factory_registration(self):
        self.assertIn(DeviceHistory, self.factories)
        self.assertIsInstance(self.factory, DeviceHistoryFactory)

    # --------------------------------------------------
    # Basic creation
    # --------------------------------------------------

    def test_create_default(self):
        history = self.factory.create()

        self.assertIsInstance(history, DeviceHistory)
        self.assertIsInstance(history.device, Device)
        self.assertIsInstance(history.actor, Employee)
        self.assertEqual(history.event_type, EventType.ADD_NEW_DEVICE)
        self.assertEqual(history.description, "Description")
        self.assertEqual(history.details, {})
        self.assertIsNotNone(history.created_at)

    def test_create_custom_device(self):
        device = self.factories[Device].create()

        history = self.factory.create(device=device)

        self.assertEqual(history.device, device)

    def test_create_custom_actor(self):
        actor = self.factories[Employee].create()

        history = self.factory.create(actor=actor)

        self.assertEqual(history.actor, actor)

    def test_create_custom_event_type(self):
        history = self.factory.create(
            event_type=EventType.UPDATE_COMPLETED
        )

        self.assertEqual(history.event_type, EventType.UPDATE_COMPLETED)

    def test_create_custom_description(self):
        history = self.factory.create(description="Custom description")

        self.assertEqual(history.description, "Custom description")

    def test_create_custom_details(self):
        details = {"old_status": "offline", "new_status": "online"}

        history = self.factory.create(details=details)

        self.assertEqual(history.details, details)

    def test_create_all_custom_values(self):
        device = self.factories[Device].create()
        actor = self.factories[Employee].create()
        details = {"version": "1.0.0"}

        history = self.factory.create(
            device=device,
            actor=actor,
            event_type=EventType.UPDATE_COMPLETED,
            description="Firmware update completed",
            details=details,
        )

        self.assertEqual(history.device, device)
        self.assertEqual(history.actor, actor)
        self.assertEqual(history.event_type, EventType.UPDATE_COMPLETED)
        self.assertEqual(history.description, "Firmware update completed")
        self.assertEqual(history.details, details)

    # --------------------------------------------------
    # Foreign key handling
    # --------------------------------------------------

    def test_create_with_none_device(self):
        history = self.factory.create(device=None)

        self.assertIsInstance(history.device, Device)

    def test_create_with_invalid_device(self):
        history = self.factory.create(device="invalid")

        self.assertIsInstance(history.device, Device)

    def test_create_with_none_actor(self):
        history = self.factory.create(actor=None)

        self.assertIsInstance(history.actor, Employee)

    def test_create_with_invalid_actor(self):
        history = self.factory.create(actor="invalid")

        self.assertIsInstance(history.actor, Employee)

    # --------------------------------------------------
    # Event type handling
    # --------------------------------------------------

    def test_create_without_event_type(self):
        history = self.factory.create()

        self.assertEqual(history.event_type, EventType.ADD_NEW_DEVICE)

    def test_create_with_none_event_type(self):
        history = self.factory.create(event_type=None)

        self.assertEqual(history.event_type, EventType.ADD_NEW_DEVICE)

    def test_create_with_invalid_event_type(self):
        history = self.factory.create(event_type="invalid_event")

        self.assertEqual(history.event_type, EventType.ADD_NEW_DEVICE)

    def test_create_all_event_types(self):
        for event_type in EventType.values:
            with self.subTest(event_type=event_type):
                history = self.factory.create(event_type=event_type)

                self.assertEqual(history.event_type, event_type)

    # --------------------------------------------------
    # Description handling
    # --------------------------------------------------

    def test_description_is_stripped(self):
        history = self.factory.create(
            description="  Custom description  "
        )

        self.assertEqual(history.description, "Custom description")

    def test_description_none_uses_default(self):
        history = self.factory.create(description=None)

        self.assertEqual(history.description, "Description")

    def test_description_empty_uses_default(self):
        history = self.factory.create(description="")

        self.assertEqual(history.description, "Description")

    def test_description_whitespace_uses_default(self):
        history = self.factory.create(description="     ")

        self.assertEqual(history.description, "Description")

    def test_description_invalid_type_uses_default(self):
        history = self.factory.create(description=123)

        self.assertEqual(history.description, "Description")

    def test_description_longer_than_max_length_uses_default(self):
        history = self.factory.create(description="A" * 1001)

        self.assertEqual(history.description, "Description")

    def test_description_exactly_max_length_is_preserved(self):
        description = "A" * 1000

        history = self.factory.create(description=description)

        self.assertEqual(history.description, description)

    # --------------------------------------------------
    # Details handling
    # --------------------------------------------------

    def test_details_default(self):
        history = self.factory.create()

        self.assertEqual(history.details, {})

    def test_details_none_uses_default(self):
        history = self.factory.create(details=None)

        self.assertEqual(history.details, {})

    def test_details_invalid_list_uses_default(self):
        history = self.factory.create(details=["invalid"])

        self.assertEqual(history.details, {})

    def test_details_invalid_string_uses_default(self):
        history = self.factory.create(details="invalid")

        self.assertEqual(history.details, {})

    def test_details_empty_dict_is_preserved(self):
        history = self.factory.create(details={})

        self.assertEqual(history.details, {})

    def test_details_nested_dict_is_preserved(self):
        details = {
            "old_state": {
                "status": "offline",
                "version": "1.0.0",
            },
            "new_state": {
                "status": "online",
                "version": "1.0.1",
            },
        }

        history = self.factory.create(details=details)

        self.assertEqual(history.details, details)

    # --------------------------------------------------
    # Batch creation
    # --------------------------------------------------

    def test_create_batch_default(self):
        histories = self.factory.create_batch(5)

        self.assertEqual(len(histories), 5)

        for history in histories:
            with self.subTest(history=history.pk):
                self.assertIsInstance(history, DeviceHistory)
                self.assertEqual(history.event_type, EventType.ADD_NEW_DEVICE)
                self.assertEqual(history.description, "Description")
                self.assertEqual(history.details, {})

    def test_create_batch_custom_event_type(self):
        histories = self.factory.create_batch(
            5,
            event_type=EventType.UPDATE_COMPLETED,
        )

        self.assertEqual(len(histories), 5)

        for history in histories:
            with self.subTest(history=history.pk):
                self.assertEqual(
                    history.event_type,
                    EventType.UPDATE_COMPLETED,
                )

    def test_create_batch_custom_description(self):
        histories = self.factory.create_batch(
            5,
            description="Batch description",
        )

        self.assertEqual(len(histories), 5)

        for history in histories:
            with self.subTest(history=history.pk):
                self.assertEqual(
                    history.description,
                    "Batch description",
                )

    def test_create_batch_mixed_values(self):
        histories = self.factory.create_batch(
            5,
            event_type=EventType.MAINTENANCE_COMPLETED,
            description="Maintenance completed",
            details={"result": "success"},
        )

        self.assertEqual(len(histories), 5)

        for history in histories:
            with self.subTest(history=history.pk):
                self.assertEqual(
                    history.event_type,
                    EventType.MAINTENANCE_COMPLETED,
                )
                self.assertEqual(
                    history.description,
                    "Maintenance completed",
                )
                self.assertEqual(
                    history.details,
                    {"result": "success"},
                )

    # --------------------------------------------------
    # Database persistence
    # --------------------------------------------------

    def test_created_history_is_saved_in_database(self):
        history = self.factory.create()

        self.assertTrue(
            DeviceHistory.objects.filter(pk=history.pk).exists()
        )

    def test_foreign_keys_are_saved_correctly(self):
        history = self.factory.create()

        self.assertTrue(
            Device.objects.filter(pk=history.device.pk).exists()
        )
        self.assertTrue(
            Employee.objects.filter(pk=history.actor.pk).exists()
        )

    def test_created_at_is_set_automatically(self):
        history = self.factory.create()

        self.assertIsNotNone(history.created_at)
        self.assertLessEqual(
            history.created_at,
            t_zone.now(),
        )

class TestEmployeeHistoryFactory(TestCase):

    def setUp(self):
        self.factories = {
            Employee: EmployeeFactory(),
            EmployeeHistory: EmployeeHistoryFactory(),
        }
        self.factory = self.factories[EmployeeHistory]

    # --------------------------------------------------
    # Factory registration
    # --------------------------------------------------

    def test_factory_registration(self):
        self.assertIn(EmployeeHistory, self.factories)
        self.assertIsInstance(self.factory, EmployeeHistoryFactory)

    # --------------------------------------------------
    # Basic creation
    # --------------------------------------------------

    def test_create_default(self):
        history = self.factory.create()

        self.assertIsInstance(history, EmployeeHistory)
        self.assertIsInstance(history.employee, Employee)
        self.assertIsInstance(history.actor, Employee)
        self.assertIsNotNone(history.employee_id)
        self.assertIsNotNone(history.actor_id)
        self.assertEqual(history.event_type, EmployeeHistoryEventType.CREATED)
        self.assertEqual(history.description, "Description")
        self.assertEqual(history.details, {})

    def test_default_employee_and_actor_are_different(self):
        history = self.factory.create()

        self.assertNotEqual(history.employee_id, history.actor_id)

    def test_create_with_custom_employee(self):
        employee = self.factories[Employee].create()

        history = self.factory.create(employee=employee)

        self.assertEqual(history.employee, employee)

    def test_create_with_custom_actor(self):
        actor = self.factories[Employee].create()

        history = self.factory.create(actor=actor)

        self.assertEqual(history.actor, actor)

    def test_create_with_same_employee_and_actor(self):
        employee = self.factories[Employee].create()

        history = self.factory.create(
            employee=employee,
            actor=employee,
        )

        self.assertEqual(history.employee, employee)
        self.assertEqual(history.actor, employee)
        self.assertEqual(history.employee_id, history.actor_id)

    def test_create_with_custom_event_type(self):
        history = self.factory.create(
            event_type=EmployeeHistoryEventType.DEPARTMENT_CHANGED
        )

        self.assertEqual(
            history.event_type,
            EmployeeHistoryEventType.DEPARTMENT_CHANGED,
        )

    def test_create_with_custom_description(self):
        history = self.factory.create(description="Custom description")

        self.assertEqual(history.description, "Custom description")

    def test_create_with_custom_details(self):
        details = {
            "old_department": "IT",
            "new_department": "HR",
        }

        history = self.factory.create(details=details)

        self.assertEqual(history.details, details)

    def test_create_with_all_custom_values(self):
        employee = self.factories[Employee].create()
        actor = self.factories[Employee].create()
        details = {
            "old_job_title": "Developer",
            "new_job_title": "Lead",
        }

        history = self.factory.create(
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

    # --------------------------------------------------
    # Employee and actor validation
    # --------------------------------------------------

    def test_invalid_employee_is_replaced(self):
        invalid_values = [None, "invalid", 123, [], {}]

        for value in invalid_values:
            with self.subTest(value=value):
                history = self.factory.create(employee=value)

                self.assertIsInstance(history.employee, Employee)
                self.assertIsNotNone(history.employee_id)

    def test_invalid_actor_is_replaced(self):
        invalid_values = [None, "invalid", 123, [], {}]

        for value in invalid_values:
            with self.subTest(value=value):
                history = self.factory.create(actor=value)

                self.assertIsInstance(history.actor, Employee)
                self.assertIsNotNone(history.actor_id)

    # --------------------------------------------------
    # Event type validation
    # --------------------------------------------------

    def test_all_event_types_are_supported(self):
        for event_type in EmployeeHistoryEventType.values:
            with self.subTest(event_type=event_type):
                history = self.factory.create(event_type=event_type)

                self.assertEqual(history.event_type, event_type)

    def test_invalid_event_type_uses_default(self):
        invalid_values = ["invalid", "CREATED", "", None, 123, [], {}]

        for value in invalid_values:
            with self.subTest(value=value):
                history = self.factory.create(event_type=value)

                self.assertEqual(
                    history.event_type,
                    EmployeeHistoryEventType.CREATED,
                )

    def test_missing_event_type_uses_default(self):
        history = self.factory.create()

        self.assertEqual(
            history.event_type,
            EmployeeHistoryEventType.CREATED,
        )

    # --------------------------------------------------
    # Description validation
    # --------------------------------------------------

    def test_description_is_stripped(self):
        history = self.factory.create(
            description="  Department changed  "
        )

        self.assertEqual(history.description, "Department changed")

    def test_empty_description_uses_default(self):
        invalid_values = [None, "", "   ", "\t\n  "]

        for value in invalid_values:
            with self.subTest(value=value):
                history = self.factory.create(description=value)

                self.assertEqual(history.description, "Description")

    def test_missing_description_uses_default(self):
        history = self.factory.create()

        self.assertEqual(history.description, "Description")

    def test_invalid_description_uses_default(self):
        invalid_values = [123, [], {}]

        for value in invalid_values:
            with self.subTest(value=value):
                history = self.factory.create(description=value)

                self.assertEqual(history.description, "Description")

    def test_description_longer_than_1000_uses_default(self):
        history = self.factory.create(description="A" * 1001)

        self.assertEqual(history.description, "Description")

    def test_description_exactly_1000_characters_is_preserved(self):
        description = "A" * 1000

        history = self.factory.create(description=description)

        self.assertEqual(history.description, description)
        self.assertEqual(len(history.description), 1000)

    # --------------------------------------------------
    # Details validation
    # --------------------------------------------------

    def test_missing_details_uses_default(self):
        history = self.factory.create()

        self.assertEqual(history.details, {})

    def test_invalid_details_uses_default(self):
        invalid_values = [None, [], "invalid", 123]

        for value in invalid_values:
            with self.subTest(value=value):
                history = self.factory.create(details=value)

                self.assertEqual(history.details, {})

    def test_empty_details_dict_is_preserved(self):
        history = self.factory.create(details={})

        self.assertEqual(history.details, {})

    def test_custom_details_dict_is_preserved(self):
        details = {
            "old_office": "Warsaw",
            "new_office": "Krakow",
            "changed_by": "admin",
        }

        history = self.factory.create(details=details)

        self.assertEqual(history.details, details)

    def test_nested_details_dict_is_preserved(self):
        details = {
            "old_profile": {
                "department": "IT",
                "job_title": "Developer",
            },
            "new_profile": {
                "department": "HR",
                "job_title": "Manager",
            },
        }

        history = self.factory.create(details=details)

        self.assertEqual(history.details, details)

    # --------------------------------------------------
    # Batch creation
    # --------------------------------------------------

    def test_create_batch_default(self):
        histories = self.factory.create_batch(size=5)

        self.assertEqual(len(histories), 5)

        for history in histories:
            self.assertIsInstance(history, EmployeeHistory)
            self.assertEqual(
                history.event_type,
                EmployeeHistoryEventType.CREATED,
            )
            self.assertEqual(history.description, "Description")
            self.assertEqual(history.details, {})

    def test_create_batch_with_custom_event_type(self):
        histories = self.factory.create_batch(
            size=3,
            event_type=EmployeeHistoryEventType.PROFILE_UPDATED,
        )

        self.assertEqual(len(histories), 3)

        for history in histories:
            self.assertEqual(
                history.event_type,
                EmployeeHistoryEventType.PROFILE_UPDATED,
            )

    def test_create_batch_with_custom_description(self):
        histories = self.factory.create_batch(
            size=3,
            description="Profile updated",
        )

        self.assertEqual(len(histories), 3)

        for history in histories:
            self.assertEqual(history.description, "Profile updated")

    def test_create_batch_with_custom_details(self):
        details = {"source": "factory"}

        histories = self.factory.create_batch(
            size=3,
            details=details,
        )

        self.assertEqual(len(histories), 3)

        for history in histories:
            self.assertEqual(history.details, details)

    # --------------------------------------------------
    # Database persistence
    # --------------------------------------------------

    def test_history_is_saved_in_database(self):
        history = self.factory.create()

        self.assertTrue(
            EmployeeHistory.objects.filter(pk=history.pk).exists()
        )

    def test_history_fields_are_persisted(self):
        employee = self.factories[Employee].create()
        actor = self.factories[Employee].create()
        details = {
            "old_department": "IT",
            "new_department": "HR",
        }

        history = self.factory.create(
            employee=employee,
            actor=actor,
            event_type=EmployeeHistoryEventType.DEPARTMENT_CHANGED,
            description="Department changed",
            details=details,
        )

        saved_history = EmployeeHistory.objects.get(pk=history.pk)

        self.assertEqual(saved_history.employee_id, employee.pk)
        self.assertEqual(saved_history.actor_id, actor.pk)
        self.assertEqual(
            saved_history.event_type,
            EmployeeHistoryEventType.DEPARTMENT_CHANGED,
        )
        self.assertEqual(saved_history.description, "Department changed")
        self.assertEqual(saved_history.details, details)

    def test_created_at_is_set_automatically(self):
        history = self.factory.create()

        self.assertIsNotNone(history.created_at)

    def test_foreign_keys_reference_existing_employees(self):
        history = self.factory.create()

        self.assertTrue(
            Employee.objects.filter(pk=history.employee_id).exists()
        )
        self.assertTrue(
            Employee.objects.filter(pk=history.actor_id).exists()
        )


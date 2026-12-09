import pytest
from django.db import connection
from inventory.models import (
    Manufacturer, 
    Category, 
    Office, 
    Department, 
    Employee, 
    FirmwareUpdate, 
    FirmwareUpdateStatus,
    Maintenance,
    MaintenanceStatus,
    MaintenanceType,
    DeviceHistory,
    EventType,
    EmployeeHistoryEventType,
    EmployeeHistory,
)
from tests.factories.manufacturer_factory import ManufacturerFactory
from tests.factories.category_factory import CategoryFactory
from tests.factories.employee_factory import EmployeeFactory
from inventory.models import Device, DeviceStatus
from datetime import datetime, timedelta, timezone
from django.utils import timezone as t_zone
from datetime import date
from inventory.models import Assignment
from tests.factories.device_factory import DeviceFactory
from tests.factories.device_history_factory import DeviceHistoryFactory

class TestManufacturerFactory:

    @pytest.fixture(autouse=True)
    def setup_factories(self, factories):
        self.factories = factories

    # --------------------------------------------------
    # FIXTURE REGISTRATION
    # --------------------------------------------------

    def test_factory_registration(self):
        assert Manufacturer in self.factories
        assert isinstance(
            self.factories[Manufacturer],
            ManufacturerFactory,
        )

    # --------------------------------------------------
    # SINGLE CREATE
    # --------------------------------------------------

    def test_create_default(self):
        manufacturer = self.factories[Manufacturer].create()
        assert Manufacturer.objects.filter(
                                            pk=manufacturer.pk
                                        ).exists()
        assert isinstance(manufacturer, Manufacturer)
        assert manufacturer.pk is not None
        assert manufacturer.name == "Manufacturer 1"
        assert manufacturer.website == ""

    def test_create_custom_name(self):
        manufacturer = self.factories[Manufacturer].create(
            name="Lenovo",
        )

        assert manufacturer.name == "Lenovo"

    def test_create_custom_website(self):
        manufacturer = self.factories[Manufacturer].create(
            name="Lenovo",
            website="https://www.lenovo.com",
        )

        assert manufacturer.website == "https://www.lenovo.com"

    def test_create_without_website(self):
        manufacturer = self.factories[Manufacturer].create(
            name="Lenovo",
        )

        assert manufacturer.website == ""

    def test_create_custom_name_does_not_change_counter(self):
        factory = self.factories[Manufacturer]

        factory.create(name="Lenovo")

        manufacturer = factory.create()

        assert manufacturer.name == "Manufacturer 1"

    # --------------------------------------------------
    # BATCH CREATE
    # --------------------------------------------------

    def test_create_batch(self):
        manufacturers = self.factories[Manufacturer].create_batch(3)

        assert len(manufacturers) == 3

        assert [
            manufacturer.name for manufacturer in manufacturers
        ] == [
            "Manufacturer 1",
            "Manufacturer 2",
            "Manufacturer 3",
        ]

    def test_create_batch_custom_name(self):
        manufacturers = self.factories[Manufacturer].create_batch(
            3,
            name=["Lenovo", "Dell", "HP"],
        )

        assert [
            manufacturer.name for manufacturer in manufacturers
        ] == ["Lenovo", "Dell", "HP"]

    def test_create_batch_shared_website(self):
        manufacturers = self.factories[Manufacturer].create_batch(
            3,
            website="https://example.com",
        )

        assert all(
            manufacturer.website == "https://example.com"
            for manufacturer in manufacturers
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

        assert len(manufacturers) == 3

        assert manufacturers[0].name == "Lenovo"
        assert manufacturers[1].name == "Dell"
        assert manufacturers[2].name == "HP"
        assert manufacturers[0].website == "https://www.lenovo.com"
        assert manufacturers[1].website == "https://www.dell.com"
        assert manufacturers[2].website == "https://www.hp.com"

    # --------------------------------------------------
    # EXISTING DATABASE RECORDS
    # --------------------------------------------------

    def test_counter_continues_from_existing_records(self):
        Manufacturer.objects.create(name="Manufacturer 5")

        factory = ManufacturerFactory()

        manufacturer = factory.create()

        assert manufacturer.name == "Manufacturer 6"

    def test_counter_ignores_custom_names(self):
        Manufacturer.objects.create(name="Lenovo")

        factory = ManufacturerFactory()

        manufacturer = factory.create()

        assert manufacturer.name == "Manufacturer 1"

    # --------------------------------------------------
    # DATABASE PERSISTENCE
    # --------------------------------------------------

    def test_created_object_exists_in_database(self):
        manufacturer = self.factories[Manufacturer].create()

        assert Manufacturer.objects.filter(
            pk=manufacturer.pk,
        ).exists()

    def test_custom_generated_name_updates_counter(self):
        factory = ManufacturerFactory()

        first = factory.create(name="Manufacturer 5")
        second = factory.create()

        assert first.name == "Manufacturer 5"
        assert second.name == "Manufacturer 6"

    def test_existing_custom_generated_name_gets_next_number(self):
        Manufacturer.objects.create(name="Manufacturer 5")

        factory = ManufacturerFactory()

        manufacturer = factory.create(name="Manufacturer 5")

        assert manufacturer.name == "Manufacturer 6"

    def test_counter_continues_after_existing_custom_name(self):
        Manufacturer.objects.create(name="Manufacturer 5")

        factory = ManufacturerFactory()

        first = factory.create(name="Manufacturer 5")
        second = factory.create()

        assert first.name == "Manufacturer 6"
        assert second.name == "Manufacturer 7"

    def test_multiple_factory_instances_generate_unique_names(self):
        factory_one = ManufacturerFactory()
        factory_two = ManufacturerFactory()

        first = factory_one.create()
        second = factory_two.create()
        third = factory_one.create()

        assert first.name == "Manufacturer 1"
        assert second.name == "Manufacturer 2"
        assert third.name == "Manufacturer 3"

    def test_existing_custom_name_is_checked_case_insensitively(self):
        Manufacturer.objects.create(name="MANUFACTURER 5")

        factory = ManufacturerFactory()

        manufacturer = factory.create(name=" manufacturer 5 ")

        assert manufacturer.name == "Manufacturer 6"

class TestCategoryFactory:

    @pytest.fixture(autouse=True)
    def setup_factories(self, factories):
        self.factories = factories

    # FIXTURE REGISTRATION
    def test_factory_registration(self):
        assert Category in self.factories
        assert isinstance(
            self.factories[Category],
            CategoryFactory,
        )

    # SINGLE CREATE
    def test_create_default(self):
        category = self.factories[Category].create()

        assert isinstance(category, Category)
        assert category.pk is not None
        assert category.name == "Category 1"
        assert category.description == ""

    def test_create_custom_name(self):
        category = self.factories[Category].create(
            name="Laptop",
        )

        assert category.name == "Laptop"

    def test_create_custom_description(self):
        category = self.factories[Category].create(
            name="Laptop",
            description="Portable computers",
        )

        assert category.description == "Portable computers"

    def test_create_without_description(self):
        category = self.factories[Category].create(
            name="Laptop",
        )

        assert category.description == ""

    def test_custom_name_does_not_change_counter(self):
        factory = self.factories[Category]

        factory.create(name="Laptop")

        category = factory.create()

        assert category.name == "Category 1"

    # BATCH CREATE
    def test_create_batch(self):
        categories = self.factories[Category].create_batch(3)

        assert len(categories) == 3

        assert [
            category.name for category in categories
        ] == [
            "Category 1",
            "Category 2",
            "Category 3",
        ]

    def test_create_batch_custom_name(self):
        categories = self.factories[Category].create_batch(
            3,
            name=["Laptop", "Desktop", "Server"],
        )

        assert [
            category.name for category in categories
        ] == ["Laptop", "Desktop", "Server"]

    def test_create_batch_shared_description(self):
        categories = self.factories[Category].create_batch(
            3,
            description="Computer equipment",
        )

        assert all(
            category.description == "Computer equipment"
            for category in categories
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

        assert len(categories) == 3
        assert categories[0].description == "Portable computers"
        assert categories[1].description == "Stationary computers"
        assert categories[2].description == "Network computers"

    # EXISTING DATABASE RECORDS
    def test_counter_continues_from_existing_records(self):
        Category.objects.create(name="Category 5")

        factory = CategoryFactory()
        category = factory.create()

        assert category.name == "Category 6"

    def test_counter_ignores_custom_names(self):
        Category.objects.create(name="Laptop")

        factory = CategoryFactory()
        category = factory.create()

        assert category.name == "Category 1"

    # DATABASE PERSISTENCE
    def test_created_object_exists_in_database(self):
        category = self.factories[Category].create()

        assert Category.objects.filter(
            pk=category.pk,
        ).exists()

    # --------------------------------------------------
    # COUNTER AND NAME COLLISIONS
    # --------------------------------------------------

    def test_custom_generated_name_updates_counter(self):
        factory = self.factories[Category]

        first = factory.create(name="Category 5")
        second = factory.create()

        assert first.name == "Category 5"
        assert second.name == "Category 6"

    def test_existing_custom_generated_name_gets_next_number(self):
        Category.objects.create(name="Category 5")

        factory = CategoryFactory()
        category = factory.create(name="Category 5")

        assert category.name == "Category 6"

    def test_counter_continues_after_existing_custom_name(self):
        Category.objects.create(name="Category 5")

        factory = CategoryFactory()

        first = factory.create(name="Category 5")
        second = factory.create()

        assert first.name == "Category 6"
        assert second.name == "Category 7"

    def test_multiple_factory_instances_generate_unique_names(self):
        factory_one = CategoryFactory()
        factory_two = CategoryFactory()

        first = factory_one.create()
        second = factory_two.create()
        third = factory_one.create()

        assert first.name == "Category 1"
        assert second.name == "Category 2"
        assert third.name == "Category 3"

    def test_existing_custom_name_is_checked_case_insensitively(self):
        Category.objects.create(name="CATEGORY 5")

        factory = CategoryFactory()
        category = factory.create(name=" category 5 ")

        assert category.name == "Category 6"

class TestOfficeFactory:

    @pytest.fixture(autouse=True)
    def setup_factories(self, factories):
        self.factories = factories
        self.factory = factories[Office]

    def test_factory_registered(self):
        assert Office in self.factories

    def test_create_default(self):
        office = self.factory.create()

        assert office.code == "OFFICE-1"
        assert office.name == "Office 1"
        assert office.address == "Test address 1"
        assert office.city == "Warsaw"
        assert office.country == "Poland"
        assert office.is_active is True

    def test_create_custom_values(self):
        office = self.factory.create(
            code="WAR-01",
            name="Main Office",
            address="Main Street 10",
            city="Krakow",
            country="Poland",
            is_active=False,
        )

        assert office.code == "WAR-01"
        assert office.name == "Main Office"
        assert office.address == "Main Street 10"
        assert office.city == "Krakow"
        assert office.country == "Poland"
        assert office.is_active is False

    def test_create_custom_code_generates_default_name_and_address(self):
        office = self.factory.create(code="WAR-01")

        assert office.code == "WAR-01"
        assert office.name == "Office WAR-01"
        assert office.address == "Test address WAR-01"

    def test_create_custom_office_number_updates_counter(self):
        office = self.factory.create(code="OFFICE-50")
        next_office = self.factory.create()

        assert office.code == "OFFICE-50"
        assert next_office.code == "OFFICE-51"

    def test_create_lower_office_number_does_not_decrease_counter(self):
        self.factory.create(code="OFFICE-20")
        office = self.factory.create(code="OFFICE-5")
        next_office = self.factory.create()

        assert office.code == "OFFICE-5"
        assert next_office.code == "OFFICE-21"

    def test_create_duplicate_custom_code_generates_new_code(self):
        self.factory.create(code="WAR-01")
        office = self.factory.create(code="WAR-01")

        assert office.code == "OFFICE-1"

    def test_create_duplicate_office_code_generates_next_number(self):
        self.factory.create(code="OFFICE-5")
        office = self.factory.create(code="OFFICE-5")

        assert office.code == "OFFICE-6"

    def test_create_duplicate_code_is_case_insensitive(self):
        self.factory.create(code="OFFICE-5")
        office = self.factory.create(code="office-5")

        assert office.code == "OFFICE-6"

    def test_create_duplicate_code_ignores_surrounding_whitespace(self):
        self.factory.create(code="OFFICE-5")
        office = self.factory.create(code=" OFFICE-5 ")

        assert office.code == "OFFICE-6"

    def test_create_empty_code_generates_default_code(self):
        office = self.factory.create(code="")

        assert office.code == "OFFICE-1"

    def test_create_none_code_generates_default_code(self):
        office = self.factory.create(code=None)

        assert office.code == "OFFICE-1"

    def test_create_invalid_code_type_generates_default_code(self):
        office = self.factory.create(code=123)

        assert office.code == "OFFICE-1"

    def test_create_invalid_name_uses_default(self):
        for index, value in enumerate(("", "   ", None, 123)):
            office = self.factory.create(
                code=f"WAR-{index}",
                name=value,
            )
            assert office.name == f"Office WAR-{index}"

    def test_create_invalid_address_uses_default(self):
        for index, value in enumerate(("", "   ", None, 123)):
            office = self.factory.create(
                code=f"ADDR-{index}",
                address=value,
            )
            assert office.address == f"Test address ADDR-{index}"

    def test_create_invalid_city_uses_default(self):
        for value in ("", "   ", None, 123):
            office = self.factory.create(
                code=f"CITY-{value}",
                city=value,
            )
            assert office.city == "Warsaw"

    def test_create_invalid_country_uses_default(self):
        for value in ("", "   ", None, 123):
            office = self.factory.create(
                code=f"COUNTRY-{value}",
                country=value,
            )
            assert office.country == "Poland"

    def test_create_invalid_is_active_uses_default(self):
        for value in (None, "False", 1):
            office = self.factory.create(
                code=f"ACTIVE-{value}",
                is_active=value,
            )
            assert office.is_active is True

    def test_create_false_is_active_preserved(self):
        office = self.factory.create(is_active=False)

        assert office.is_active is False

    def test_create_batch(self):
        offices = self.factory.create_batch(size=3)

        assert len(offices) == 3
        assert [office.code for office in offices] == [
            "OFFICE-1",
            "OFFICE-2",
            "OFFICE-3",
        ]

    def test_create_batch_custom_values(self):
        offices = self.factory.create_batch(
            size=2,
            code=["WAR-01", "WAR-02"],
            city="Warsaw",
            is_active=False,
        )

        assert [office.code for office in offices] == [
            "WAR-01",
            "WAR-02",
        ]
        assert all(office.city == "Warsaw" for office in offices)
        assert all(office.is_active is False for office in offices)

    def test_create_batch_mixed_values(self):
        offices = self.factory.create_batch(
            size=3,
            code=["WAR-01", "WAR-02", "WAR-03"],
            name=["Office A", "Office B", "Office C"],
            city="Warsaw",
        )

        assert [office.name for office in offices] == [
            "Office A",
            "Office B",
            "Office C",
        ]
        assert all(office.city == "Warsaw" for office in offices)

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

        assert office.code == "OFFICE-26"

    def test_custom_code_does_not_affect_counter(self):
        self.factory.create(code="WAR-100")
        office = self.factory.create()

        assert office.code == "OFFICE-1"

    def test_duplicate_custom_code_after_office_number(self):
        self.factory.create(code="OFFICE-10")
        self.factory.create(code="OFFICE-11")

        office = self.factory.create(code="OFFICE-10")

        assert office.code == "OFFICE-12"

    def test_created_office_exists_in_database(self):
        office = self.factory.create()

        assert Office.objects.filter(pk=office.pk).exists()


class TestDepartmentFactory:

    @pytest.fixture(autouse=True)
    def setup_factories(self, factories):
        self.factories = factories
        self.factory = factories[Department]

    def test_factory_registered(self):
        assert Department in self.factories

    def test_create_default(self):
        department = self.factory.create()

        assert department.code == "DEPARTMENT-1"
        assert department.name == "Department 1"
        assert department.is_active is True

    def test_create_custom_values(self):
        department = self.factory.create(
            code="HR-01",
            name="Human Resources",
            is_active=False,
        )

        assert department.code == "HR-01"
        assert department.name == "Human Resources"
        assert department.is_active is False

    def test_create_custom_code_generates_default_name(self):
        department = self.factory.create(code="HR-01")

        assert department.code == "HR-01"
        assert department.name == "Department HR-01"

    def test_create_custom_department_number_updates_counter(self):
        department = self.factory.create(code="DEPARTMENT-50")
        next_department = self.factory.create()

        assert department.code == "DEPARTMENT-50"
        assert next_department.code == "DEPARTMENT-51"

    def test_create_lower_department_number_does_not_decrease_counter(self):
        self.factory.create(code="DEPARTMENT-20")
        department = self.factory.create(code="DEPARTMENT-5")
        next_department = self.factory.create()

        assert department.code == "DEPARTMENT-5"
        assert next_department.code == "DEPARTMENT-21"

    def test_create_duplicate_custom_code_generates_new_code(self):
        self.factory.create(code="HR-01")
        department = self.factory.create(code="HR-01")

        assert department.code == "DEPARTMENT-1"

    def test_create_duplicate_department_code_generates_next_number(self):
        self.factory.create(code="DEPARTMENT-5")
        department = self.factory.create(code="DEPARTMENT-5")

        assert department.code == "DEPARTMENT-6"

    def test_create_duplicate_code_is_case_insensitive(self):
        self.factory.create(code="DEPARTMENT-5")
        department = self.factory.create(code="department-5")

        assert department.code == "DEPARTMENT-6"

    def test_create_duplicate_code_ignores_surrounding_whitespace(self):
        self.factory.create(code="DEPARTMENT-5")
        department = self.factory.create(code=" DEPARTMENT-5 ")

        assert department.code == "DEPARTMENT-6"

    def test_create_empty_code_generates_default_code(self):
        department = self.factory.create(code="")

        assert department.code == "DEPARTMENT-1"

    def test_create_none_code_generates_default_code(self):
        department = self.factory.create(code=None)

        assert department.code == "DEPARTMENT-1"

    def test_create_invalid_code_type_generates_default_code(self):
        department = self.factory.create(code=123)

        assert department.code == "DEPARTMENT-1"

    def test_create_invalid_name_uses_default(self):
        for index, value in enumerate(("", "   ", None, 123)):
            department = self.factory.create(
                code=f"HR-{index}",
                name=value,
            )
            assert department.name == f"Department HR-{index}"

    def test_create_invalid_is_active_uses_default(self):
        for value in (None, "False", 1):
            department = self.factory.create(
                code=f"ACTIVE-{value}",
                is_active=value,
            )
            assert department.is_active is True

    def test_create_false_is_active_preserved(self):
        department = self.factory.create(is_active=False)

        assert department.is_active is False

    def test_create_batch(self):
        departments = self.factory.create_batch(size=3)

        assert len(departments) == 3
        assert [department.code for department in departments] == [
            "DEPARTMENT-1",
            "DEPARTMENT-2",
            "DEPARTMENT-3",
        ]

    def test_create_batch_custom_values(self):
        departments = self.factory.create_batch(
            size=2,
            code=["HR-01", "HR-02"],
            is_active=False,
        )

        assert [department.code for department in departments] == [
            "HR-01",
            "HR-02",
        ]
        assert all(department.is_active is False for department in departments)

    def test_create_batch_mixed_values(self):
        departments = self.factory.create_batch(
            size=3,
            code=["HR-01", "HR-02", "HR-03"],
            name=["Human Resources", "IT", "Finance"],
        )

        assert [department.name for department in departments] == [
            "Human Resources",
            "IT",
            "Finance",
        ]

    def test_counter_continues_from_existing_database_records(self):
        Department.objects.create(
            code="DEPARTMENT-25",
            name="Existing Department",
        )

        factory = type(self.factory)()
        department = factory.create()

        assert department.code == "DEPARTMENT-26"

    def test_custom_code_does_not_affect_counter(self):
        self.factory.create(code="HR-100")
        department = self.factory.create()

        assert department.code == "DEPARTMENT-1"

    def test_duplicate_custom_code_after_department_number(self):
        self.factory.create(code="DEPARTMENT-10")
        self.factory.create(code="DEPARTMENT-11")

        department = self.factory.create(code="DEPARTMENT-10")

        assert department.code == "DEPARTMENT-12"

    def test_created_department_exists_in_database(self):
        department = self.factory.create()

        assert Department.objects.filter(pk=department.pk).exists()

class TestEmployeeFactory:

    @pytest.fixture(autouse=True)
    def setup_factories(self, factories):
        self.factories = factories
        self.factory = factories[Employee]

    def test_factory_registered(self):
        assert Employee in self.factories

    def test_create_default(self):
        employee = self.factory.create()

        assert employee.employee_id == "EMPLOYEE-1"
        assert employee.first_name == "Employee 1"
        assert employee.last_name == "Employee 1"
        assert employee.email == "employee_1@org.org"
        assert employee.job_title == "Job title 1"
        assert employee.is_active is True
        assert isinstance(employee.department, Department)
        assert isinstance(employee.office, Office)

    def test_create_returns_employee_instance(self):
        employee = self.factory.create()
        assert isinstance(employee, Employee)

    def test_create_persisted(self):
        employee = self.factory.create()
        assert Employee.objects.filter(pk=employee.pk).exists()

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

        assert employee.employee_id == "HR-01"
        assert employee.first_name == "John"
        assert employee.last_name == "Smith"
        assert employee.email == "john@example.com"
        assert employee.department == department
        assert employee.office == office
        assert employee.job_title == "Administrator"
        assert employee.is_active is False

    def test_create_custom_employee_id(self):
        employee = self.factory.create(employee_id="HR-01")
        assert employee.employee_id == "HR-01"

    def test_create_custom_employee_id_updates_counter(self):
        employee = self.factory.create(employee_id="EMPLOYEE-15")
        assert employee.employee_id == "EMPLOYEE-15"
        assert self.factory._counter == 15

    def test_create_next_id_after_custom_id(self):
        self.factory.create(employee_id="EMPLOYEE-15")

        employee = self.factory.create()

        assert employee.employee_id == "EMPLOYEE-16"

    def test_create_duplicate_employee_id(self):
        self.factory.create(employee_id="EMPLOYEE-10")

        employee = self.factory.create(employee_id="EMPLOYEE-10")

        assert employee.employee_id == "EMPLOYEE-11"

    def test_create_duplicate_employee_id_case_insensitive(self):
        self.factory.create(employee_id="EMPLOYEE-10")

        employee = self.factory.create(employee_id="employee-10")

        assert employee.employee_id == "EMPLOYEE-11"

    def test_create_duplicate_employee_id_with_whitespace(self):
        self.factory.create(employee_id="EMPLOYEE-10")

        employee = self.factory.create(employee_id=" EMPLOYEE-10 ")

        assert employee.employee_id == "EMPLOYEE-11"

    def test_create_custom_id_does_not_change_counter(self):
        employee = self.factory.create(employee_id="HR-50")

        assert employee.employee_id == "HR-50"
        assert self.factory._counter == 0

    def test_create_duplicate_custom_id(self):
        self.factory.create(employee_id="HR-01")

        employee = self.factory.create(employee_id="HR-01")

        assert employee.employee_id == "EMPLOYEE-1"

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

        assert factory._counter == 25

    def test_create_invalid_employee_id(self):
        employee = self.factory.create(employee_id=123)
        assert employee.employee_id == "EMPLOYEE-1"

    def test_create_employee_id_none(self):
        employee = self.factory.create(employee_id=None)
        assert employee.employee_id == "EMPLOYEE-1"

    def test_create_employee_id_empty(self):
        employee = self.factory.create(employee_id="")
        assert employee.employee_id == "EMPLOYEE-1"

    def test_create_employee_id_whitespace(self):
        employee = self.factory.create(employee_id="   ")
        assert employee.employee_id == "EMPLOYEE-1"

    def test_create_custom_email(self):
        employee = self.factory.create(email="custom@example.com")
        assert employee.email == "custom@example.com"

    def test_create_email_none(self):
        employee = self.factory.create(email=None)
        assert employee.email == "employee_EMPLOYEE-1@org.org"

    def test_create_email_empty(self):
        employee = self.factory.create(email="")
        assert employee.email == "employee_EMPLOYEE-1@org.org"

    def test_create_email_whitespace(self):
        employee = self.factory.create(email="   ")
        assert employee.email == "employee_EMPLOYEE-1@org.org"

    def test_create_email_invalid_type(self):
        employee = self.factory.create(email=123)
        assert employee.email == "employee_EMPLOYEE-1@org.org"

    def test_create_duplicate_email(self):
        self.factory.create(email="john@example.com")

        employee = self.factory.create(email="john@example.com")

        assert employee.email == "employee_EMPLOYEE-2@org.org"

    def test_create_duplicate_email_case_insensitive(self):
        self.factory.create(email="john@example.com")

        employee = self.factory.create(email="JOHN@EXAMPLE.COM")

        assert employee.email == "employee_EMPLOYEE-2@org.org"

    def test_create_duplicate_email_with_whitespace(self):
        self.factory.create(email="john@example.com")

        employee = self.factory.create(email=" john@example.com ")

        assert employee.email == "employee_EMPLOYEE-2@org.org"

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
        assert employee.employee_id == "EMPLOYEE-2"
        assert employee.email == "employee_2@org.org"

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
        assert employee.employee_id == "EMPLOYEE-1"
        assert employee.email == "employee__1@org.org"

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

        assert employee.email == "employee____1@org.org"

    def test_create_email_collision_with_custom_employee_id(self):
        self.factory.create(
            employee_id="EMPLOYEE-10",
            email="john@example.com",
        )

        employee = self.factory.create(
            employee_id="HR-01",
            email="john@example.com",
        )

        assert employee.email == "employee_HR-01@org.org"

    def test_create_email_collision_after_employee_id_generation(self):
        self.factory.create(
            employee_id="EMPLOYEE-1",
            email="john@example.com",
        )

        employee = self.factory.create(
            email="john@example.com",
        )

        assert employee.email == "employee_EMPLOYEE-2@org.org"

    def test_create_custom_first_name(self):
        employee = self.factory.create(first_name="John")
        assert employee.first_name == "John"

    def test_create_first_name_none(self):
        employee = self.factory.create(first_name=None)
        assert employee.first_name == "Employee EMPLOYEE-1"

    def test_create_first_name_empty(self):
        employee = self.factory.create(first_name="")
        assert employee.first_name == "Employee EMPLOYEE-1"

    def test_create_first_name_whitespace(self):
        employee = self.factory.create(first_name="   ")
        assert employee.first_name == "Employee EMPLOYEE-1"

    def test_create_first_name_invalid_type(self):
        employee = self.factory.create(first_name=123)
        assert employee.first_name == "Employee EMPLOYEE-1"


    def test_create_custom_last_name(self):
        employee = self.factory.create(last_name="Smith")
        assert employee.last_name == "Smith"

    def test_create_last_name_none(self):
        employee = self.factory.create(last_name=None)
        assert employee.last_name == "Employee EMPLOYEE-1"

    def test_create_last_name_empty(self):
        employee = self.factory.create(last_name="")
        assert employee.last_name == "Employee EMPLOYEE-1"

    def test_create_last_name_whitespace(self):
        employee = self.factory.create(last_name="   ")
        assert employee.last_name == "Employee EMPLOYEE-1"

    def test_create_last_name_invalid_type(self):
        employee = self.factory.create(last_name=123)
        assert employee.last_name == "Employee EMPLOYEE-1"


    def test_create_custom_job_title(self):
        employee = self.factory.create(job_title="Developer")
        assert employee.job_title == "Developer"

    def test_create_job_title_none(self):
        employee = self.factory.create(job_title=None)
        assert employee.job_title == "Job title EMPLOYEE-1"

    def test_create_job_title_empty(self):
        employee = self.factory.create(job_title="")
        assert employee.job_title == "Job title EMPLOYEE-1"

    def test_create_job_title_whitespace(self):
        employee = self.factory.create(job_title="   ")
        assert employee.job_title == "Job title EMPLOYEE-1"

    def test_create_job_title_invalid_type(self):
        employee = self.factory.create(job_title=123)
        assert employee.job_title == "Job title EMPLOYEE-1"

    def test_create_department_automatically(self):
        employee = self.factory.create()
        assert employee.department is not None
        assert Department.objects.filter(pk=employee.department.pk).exists()

    def test_create_office_automatically(self):
        employee = self.factory.create()
        assert employee.office is not None
        assert Office.objects.filter(pk=employee.office.pk).exists()

    def test_create_with_existing_department(self):
        department = self.factories[Department].create()

        employee = self.factory.create(department=department)

        assert employee.department == department

    def test_create_with_existing_office(self):
        office = self.factories[Office].create()

        employee = self.factory.create(office=office)

        assert employee.office == office

    def test_create_with_invalid_department(self):
        employee = self.factory.create(department="IT")
        assert isinstance(employee.department, Department)

    def test_create_with_invalid_office(self):
        employee = self.factory.create(office="Warsaw")
        assert isinstance(employee.office, Office)

    def test_create_with_none_department(self):
        employee = self.factory.create(department=None)
        assert isinstance(employee.department, Department)

    def test_create_with_none_office(self):
        employee = self.factory.create(office=None)
        assert isinstance(employee.office, Office)

    def test_create_is_active_default(self):
        employee = self.factory.create()
        assert employee.is_active is True

    def test_create_is_active_true(self):
        employee = self.factory.create(is_active=True)
        assert employee.is_active is True

    def test_create_is_active_false(self):
        employee = self.factory.create(is_active=False)
        assert employee.is_active is False

    def test_create_is_active_none(self):
        employee = self.factory.create(is_active=None)
        assert employee.is_active is True

    def test_create_is_active_invalid_type(self):
        employee = self.factory.create(is_active="yes")
        assert employee.is_active is True

    def test_create_batch_default(self):
        employees = self.factory.create_batch(size=3)

        assert len(employees) == 3
        assert all(isinstance(employee, Employee) for employee in employees)

    def test_create_batch_custom_employee_ids(self):
        employees = self.factory.create_batch(
            size=3,
            employee_id=["HR-01", "HR-02", "HR-03"],
        )

        assert [employee.employee_id for employee in employees] == [
            "HR-01", "HR-02", "HR-03"
        ]

    def test_create_batch_custom_emails(self):
        employees = self.factory.create_batch(
            size=2,
            email=["one@example.com", "two@example.com"],
        )

        assert [employee.email for employee in employees] == [
            "one@example.com", "two@example.com"
        ]

    def test_create_batch_custom_departments(self):
        departments = [
            self.factories[Department].create(),
            self.factories[Department].create(),
        ]

        employees = self.factory.create_batch(
            size=2,
            department=departments,
        )

        assert employees[0].department == departments[0]
        assert employees[1].department == departments[1]

    def test_create_batch_custom_offices(self):
        offices = [
            self.factories[Office].create(),
            self.factories[Office].create(),
        ]

        employees = self.factory.create_batch(
            size=2,
            office=offices,
        )

        assert employees[0].office == offices[0]
        assert employees[1].office == offices[1]

    def test_create_batch_unique_generated_ids(self):
        employees = self.factory.create_batch(size=5)

        ids = [employee.employee_id for employee in employees]

        assert len(ids) == len(set(ids))

    def test_create_batch_unique_generated_emails(self):
        employees = self.factory.create_batch(size=5)

        emails = [employee.email for employee in employees]

        assert len(emails) == len(set(emails))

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

        assert employee.employee_id == "EMPLOYEE-51"

class TestEmployeeFactoryContract:

    @pytest.fixture(autouse=True)
    def setup_factories(self, factories):
        self.factories = factories
        self.factory = factories[Employee]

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

        assert employee.employee_id == "EMPLOYEE-1"
        assert employee.email == "employee__1@org.org"

    def test_employee_id_and_email_collision_together(self):
        self.create_existing_employee(
            employee_id="EMPLOYEE-1",
            email="employee_1@org.org",
        )

        employee = self.factory.create()

        assert employee.employee_id == "EMPLOYEE-2"
        assert employee.email == "employee_2@org.org"

    def test_generated_email_collision_case_insensitive(self):
        self.create_existing_employee(
            employee_id="EXTERNAL-1",
            email="EMPLOYEE_1@ORG.ORG",
        )

        employee = self.factory.create()

        assert employee.employee_id == "EMPLOYEE-1"
        assert employee.email == "employee__1@org.org"

    def test_counter_refreshes_after_external_insert_on_existing_factory(self):
        self.create_existing_employee(
            employee_id="EMPLOYEE-50",
            email="external50@example.com",
        )

        employee = self.factory.create()

        assert employee.employee_id == "EMPLOYEE-51"

    def test_counter_refreshes_between_create_calls(self):
        first = self.factory.create()

        self.create_existing_employee(
            employee_id="EMPLOYEE-50",
            email="external50@example.com",
        )

        second = self.factory.create()

        assert first.employee_id == "EMPLOYEE-1"
        assert second.employee_id == "EMPLOYEE-51"

    def test_generated_email_is_unique_in_database(self):
        employees = self.factory.create_batch(size=10)

        emails = [employee.email for employee in employees]

        assert len(emails) == len(set(emails))
        assert Employee.objects.filter(email__in=emails).count() == 10

    def test_generated_employee_ids_are_unique_in_database(self):
        employees = self.factory.create_batch(size=10)

        employee_ids = [employee.employee_id for employee in employees]

        assert len(employee_ids) == len(set(employee_ids))
        assert Employee.objects.filter(
            employee_id__in=employee_ids
        ).count() == 10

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

        assert employee.employee_id == "CUSTOM-100"
        assert employee.first_name == "John"
        assert employee.last_name == "Smith"
        assert employee.email == "john@example.com"
        assert employee.department == department
        assert employee.office == office
        assert employee.job_title == "Administrator"
        assert employee.is_active is False


class TestDeviceFactory:

    @pytest.fixture(autouse=True)
    def setup_factories(self, factories):
        self.factories = factories
        self.factory = factories[Device]

    # --------------------------------------------------
    # Basic creation
    # --------------------------------------------------

    def test_create_default(self):
        device = self.factory.create()

        assert isinstance(device, Device)
        assert device.device_id
        assert device.manufacturer is not None
        assert isinstance(device.manufacturer, Manufacturer)
        assert isinstance(device.category, Category)
        assert device.firmware_version == "1.0.0"
        assert device.state == DeviceStatus.OFFLINE
        assert device.last_seen_at is None

    def test_create_multiple_devices(self):
        first = self.factory.create()
        second = self.factory.create()
        third = self.factory.create()

        assert first.device_id != second.device_id
        assert second.device_id != third.device_id
        assert first.device_id != third.device_id

    # --------------------------------------------------
    # Manufacturer
    # --------------------------------------------------

    def test_create_generates_manufacturer(self):
        device = self.factory.create()

        assert device.manufacturer is not None
        assert isinstance(device.manufacturer, Manufacturer)

    def test_create_with_existing_manufacturer(self):
        manufacturer = self.factories[Manufacturer].create()

        device = self.factory.create(manufacturer=manufacturer)

        assert device.manufacturer == manufacturer

    def test_create_with_none_manufacturer(self):
        device = self.factory.create(manufacturer=None)

        assert device.manufacturer is not None
        assert isinstance(device.manufacturer, Manufacturer)

    def test_create_with_invalid_manufacturer(self):
        device = self.factory.create(manufacturer="invalid")

        assert device.manufacturer is not None
        assert isinstance(device.manufacturer, Manufacturer)

    # --------------------------------------------------
    # Category
    # --------------------------------------------------

    def test_create_generates_category(self):
        device = self.factory.create()

        assert device.category is not None
        assert isinstance(device.category, Category)

    def test_create_with_existing_category(self):
        category = self.factories[Category].create()

        device = self.factory.create(category=category)

        assert device.category == category

    def test_create_with_none_category(self):
        device = self.factory.create(category=None)

        assert device.category is not None
        assert isinstance(device.category, Category)

    def test_create_with_invalid_category(self):
        device = self.factory.create(category="invalid")

        assert device.category is not None
        assert isinstance(device.category, Category)

    # --------------------------------------------------
    # Firmware version
    # --------------------------------------------------

    def test_create_default_firmware_version(self):
        device = self.factory.create()

        assert device.firmware_version == "1.0.0"

    def test_create_with_custom_firmware_version(self):
        device = self.factory.create(firmware_version="2.5.1")

        assert device.firmware_version == "2.5.1"

    @pytest.mark.parametrize(
        "firmware_version",
        [
            None,
            "",
            "   ",
            123,
            [],
            {},
        ],
    )
    def test_create_with_invalid_firmware_version(self, firmware_version):
        device = self.factory.create(
            firmware_version=firmware_version
        )

        assert device.firmware_version == "1.0.0"

    def test_create_with_nonempty_arbitrary_firmware_version(self):
        device = self.factory.create(firmware_version="custom-version")

        assert device.firmware_version == "1.0.0"

    # --------------------------------------------------
    # Device state
    # --------------------------------------------------

    def test_create_default_state(self):
        device = self.factory.create()

        assert device.state == DeviceStatus.OFFLINE

    @pytest.mark.parametrize(
        "state",
        DeviceStatus.values,
    )
    def test_create_with_every_valid_state(self, state):
        device = self.factory.create(state=state)

        assert device.state == state

    @pytest.mark.parametrize(
        "state",
        [
            None,
            "",
            "unknown",
            "ONLINE",
            123,
            [],
        ],
    )
    def test_create_with_invalid_state(self, state):
        device = self.factory.create(state=state)

        assert device.state == DeviceStatus.OFFLINE

    def test_create_with_explicit_device_status_choice(self):
        device = self.factory.create(state=DeviceStatus.ONLINE)

        assert device.state == DeviceStatus.ONLINE

    # --------------------------------------------------
    # Last seen at
    # --------------------------------------------------

    def test_create_without_last_seen_at(self):
        device = self.factory.create()

        assert device.last_seen_at is None

    def test_create_with_none_last_seen_at(self):
        device = self.factory.create(last_seen_at=None)

        assert device.last_seen_at is None

    def test_create_with_custom_last_seen_at(self):
        from django.utils import timezone

        last_seen = t_zone.now()

        device = self.factory.create(last_seen_at=last_seen)

        assert device.last_seen_at == last_seen

    @pytest.mark.parametrize(
        "last_seen_at",
        [
            "yesterday",
            123,
            [],
        ],
    )
    def test_create_with_invalid_last_seen_at(self, last_seen_at):
        from django.utils import timezone

        before = t_zone.now()

        device = self.factory.create(last_seen_at=last_seen_at)

        after = t_zone.now()

        assert before <= device.last_seen_at <= after

    def test_create_updates_current_time_for_each_device(self):
        from django.utils import timezone

        first = self.factory.create(last_seen_at="invalid")
        first_time = first.last_seen_at

        second = self.factory.create(last_seen_at="invalid")

        assert second.last_seen_at >= first_time
        assert second.last_seen_at <= t_zone.now()

    # --------------------------------------------------
    # Combined custom values
    # --------------------------------------------------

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

        assert device.manufacturer == manufacturer
        assert device.category == category
        assert device.firmware_version == "3.2.1"
        assert device.state == DeviceStatus.ONLINE
        assert device.last_seen_at == last_seen

    # --------------------------------------------------
    # Batch creation
    # --------------------------------------------------

    def test_create_batch(self):
        devices = self.factory.create_batch(size=5)

        assert len(devices) == 5
        assert all(isinstance(device, Device) for device in devices)

    def test_create_batch_generates_unique_device_ids(self):
        devices = self.factory.create_batch(size=10)

        device_ids = [device.device_id for device in devices]

        assert len(device_ids) == len(set(device_ids))
        assert Device.objects.filter(device_id__in=device_ids).count() == 10

    def test_create_batch_generates_valid_relations(self):
        devices = self.factory.create_batch(size=5)

        for device in devices:
            assert isinstance(device.manufacturer, Manufacturer)
            assert isinstance(device.category, Category)

    def test_create_with_firmware_version_with_spaces(self):
        device = self.factory.create(firmware_version="  1.2.3  ")

        assert device.firmware_version == "1.2.3"

    def test_create_with_firmware_version_max_length(self):
        device = self.factory.create(firmware_version="1234567890")

        assert device.firmware_version == "1234567890"

    def test_create_with_firmware_version_exceeding_max_length(self):
        device = self.factory.create(firmware_version="12345678901")

        assert device.firmware_version == "1.0.0"

    def test_create_with_firmware_version_empty_string(self):
        device = self.factory.create(firmware_version="")

        assert device.firmware_version == "1.0.0"

    def test_create_with_firmware_version_whitespace_only(self):
        device = self.factory.create(firmware_version="     ")

        assert device.firmware_version == "1.0.0"

    def test_create_with_firmware_version_none(self):
        device = self.factory.create(firmware_version=None)

        assert device.firmware_version == "1.0.0"

    def test_create_with_firmware_version_non_string(self):
        device = self.factory.create(firmware_version=123)

        assert device.firmware_version == "1.0.0"

    def test_create_without_firmware_version(self):
        device = self.factory.create()

        assert device.firmware_version == "1.0.0"

@pytest.mark.skipif(
    connection.vendor != "sqlite",
    reason="SQLite-specific device ID behavior",
)
@pytest.mark.django_db
class TestDeviceIdSQLite:

    @pytest.fixture(autouse=True)
    def setup_factory(self, factories):
        self.factory = factories[Device]

    def test_first_device_id(self):
        device = self.factory.create()

        assert device.device_id == "device-001"

    def test_sequential_device_ids(self):
        first = self.factory.create()
        second = self.factory.create()
        third = self.factory.create()

        assert first.device_id == "device-001"
        assert second.device_id == "device-002"
        assert third.device_id == "device-003"

    def test_device_id_after_deleting_last_device(self):
        first = self.factory.create()
        second = self.factory.create()

        second.delete()

        third = self.factory.create()

        assert first.device_id == "device-001"
        assert third.device_id == "device-002"

    def test_device_id_after_deleting_middle_device(self):
        first = self.factory.create()
        second = self.factory.create()
        third = self.factory.create()

        second.delete()

        fourth = self.factory.create()

        assert fourth.device_id == "device-004"

@pytest.mark.skipif(
    connection.vendor != "postgresql",
    reason="PostgreSQL-specific device ID behavior",
)
@pytest.mark.django_db
class TestDeviceIdPostgreSQL:

    @pytest.fixture(autouse=True)
    def setup_factory(self, factories):
        self.factory = factories[Device]

    def test_first_device_id(self):
        device = self.factory.create()

        assert device.device_id == "device-001"

    def test_sequential_device_ids(self):
        first = self.factory.create()
        second = self.factory.create()
        third = self.factory.create()

        assert first.device_id == "device-001"
        assert second.device_id == "device-002"
        assert third.device_id == "device-003"

    def test_device_id_after_deleting_last_device(self):
        first = self.factory.create()
        second = self.factory.create()
        second_id = second.device_id

        second.delete()

        third = self.factory.create()

        assert first.device_id == "device-001"
        assert second_id == "device-002"
        assert second.device_id == None
        assert not Device.objects.filter(pk="device-002").exists()
        assert third.device_id == "device-003"

    def test_device_id_after_deleting_middle_device(self):
        first = self.factory.create()
        second = self.factory.create()
        second_id = second.device_id
        third = self.factory.create()

        second.delete()

        fourth = self.factory.create()

        assert first.device_id == "device-001"
        assert second_id == "device-002"
        assert second.device_id == None
        assert not Device.objects.filter(pk="device-002").exists()
        assert third.device_id == "device-003"
        assert fourth.device_id == "device-004"

@pytest.mark.django_db
class TestAssignmentFactory:

    @pytest.fixture(autouse=True)
    def setup_factory(self, factories):
        self.factory = factories[Assignment]

    def test_create_default_assignment(self):
        assignment = self.factory.create()

        assert isinstance(assignment, Assignment)
        assert assignment.pk is not None
        assert isinstance(assignment.device, Device)
        assert isinstance(assignment.employee, Employee)
        assert isinstance(assignment.assigned_by, Employee)
        assert assignment.returned_by is None
        assert assignment.returned_at is None
        assert assignment.notes == ""

    def test_created_assignment_exists_in_database(self):
        assignment = self.factory.create()

        assert Assignment.objects.filter(pk=assignment.pk).exists()

    def test_preserve_passed_device(self):
        device = self.factory.device.create()

        assignment = self.factory.create(device=device)

        assert assignment.device_id == device.pk

    def test_generate_device_when_device_is_none(self):
        assignment = self.factory.create(device=None)

        assert isinstance(assignment.device, Device)

    def test_generate_device_when_wrong_type_passed(self):
        assignment = self.factory.create(device="INVALID")

        assert isinstance(assignment.device, Device)

    def test_preserve_passed_employee(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(employee=employee)

        assert assignment.employee_id == employee.pk

    def test_generate_employee_when_wrong_type_passed(self):
        assignment = self.factory.create(employee="INVALID")

        assert isinstance(assignment.employee, Employee)

    def test_preserve_passed_assigned_by(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(assigned_by=employee)

        assert assignment.assigned_by_id == employee.pk

    def test_generate_assigned_by_when_wrong_type_passed(self):
        assignment = self.factory.create(assigned_by="INVALID")

        assert isinstance(assignment.assigned_by, Employee)

    def test_generate_returned_by_when_wrong_type_passed(self):
        assignment = self.factory.create(returned_by="INVALID")

        assert isinstance(assignment.returned_by, Employee)
        assert assignment.returned_at is not None

    def test_generate_another_device_when_device_already_assigned(self):
        first = self.factory.create()

        second = self.factory.create(device=first.device)

        assert second.device_id != first.device_id

    def test_allow_device_with_previous_returned_assignment(self):
        device = self.factory.device.create()
        employee = self.factory.employee.create()

        first = self.factory.create(
            device=device,
            returned_by=employee,
            returned_at=t_zone.now() + timedelta(days=2),
        )

        second = self.factory.create(device=device)

        assert first.device_id == second.device_id

    def test_multiple_active_assignments_have_different_devices(self):
        first = self.factory.create()
        second = self.factory.create(device=first.device)
        third = self.factory.create(device=first.device)

        assert len({
            first.device_id,
            second.device_id,
            third.device_id,
        }) == 3

    def test_returned_by_none_forces_returned_at_none(self):
        assignment = self.factory.create(
            returned_by=None,
            returned_at=t_zone.now() + timedelta(days=2),
        )

        assert assignment.returned_by is None
        assert assignment.returned_at is None

    def test_returned_by_without_returned_at_generates_date(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(returned_by=employee)

        assert assignment.returned_by_id == employee.pk
        assert assignment.returned_at is not None

    def test_returned_at_without_returned_by_is_removed(self):
        assignment = self.factory.create(
            returned_at=t_zone.now() + timedelta(days=2),
        )

        assert assignment.returned_by is None
        assert assignment.returned_at is None

    def test_invalid_returned_at_type_is_replaced(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(
            returned_by=employee,
            returned_at="INVALID",
        )

        assert assignment.returned_at is not None
        assert isinstance(assignment.returned_at, datetime)

    def test_returned_at_too_close_to_now_is_replaced(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=t_zone.now() + timedelta(seconds=10),
        )

        assert assignment.returned_at > t_zone.now() + timedelta(seconds=60)

    def test_valid_future_returned_at_is_preserved(self):
        employee = self.factory.employee.create()
        returned_at = t_zone.now() + timedelta(days=5)

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=returned_at,
        )

        assert assignment.returned_at == returned_at

    def test_naive_returned_at_becomes_aware(self):
        employee = self.factory.employee.create()
        returned_at = datetime.now() + timedelta(days=2)

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=returned_at,
        )

        assert t_zone.is_aware(assignment.returned_at)

    def test_aware_returned_at_remains_aware(self):
        employee = self.factory.employee.create()
        returned_at = t_zone.now() + timedelta(days=2)

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=returned_at,
        )

        assert t_zone.is_aware(assignment.returned_at)

    def test_default_notes(self):
        assignment = self.factory.create()

        assert assignment.notes == ""

    def test_preserve_valid_notes(self):
        notes = "Device assigned to employee"

        assignment = self.factory.create(notes=notes)

        assert assignment.notes == notes

    def test_empty_notes_are_allowed(self):
        assignment = self.factory.create(notes="")

        assert assignment.notes == ""

    def test_whitespace_notes_are_replaced(self):
        assignment = self.factory.create(notes="     ")

        assert assignment.notes == ""

    def test_none_notes_are_replaced(self):
        assignment = self.factory.create(notes=None)

        assert assignment.notes == ""

    def test_wrong_type_notes_are_replaced(self):
        assignment = self.factory.create(notes=12345)

        assert assignment.notes == ""

    def test_notes_longer_than_max_length_are_replaced(self):
        assignment = self.factory.create(notes="A" * 1001)

        assert assignment.notes == ""

    def test_notes_at_max_length_are_preserved(self):
        notes = "A" * 1000

        assignment = self.factory.create(notes=notes)

        assert assignment.notes == notes

    def test_created_assignment_satisfies_return_fields_constraint(self):
        assignment = self.factory.create(
            returned_by=self.factory.employee.create(),
        )

        assert (
            (assignment.returned_by is None and assignment.returned_at is None)
            or
            (assignment.returned_by is not None and assignment.returned_at is not None)
        )

    def test_created_assignment_has_return_date_after_assignment_date(self):
        assignment = self.factory.create(
            returned_by=self.factory.employee.create(),
        )

        assert assignment.returned_at >= assignment.assigned_at

    def test_created_assignment_is_saved_with_consistent_values(self):
        assignment = self.factory.create(
            returned_by=self.factory.employee.create(),
            notes="Test assignment",
        )

        assignment.refresh_from_db()

        assert assignment.pk is not None
        assert assignment.returned_by is not None
        assert assignment.returned_at is not None
        assert assignment.returned_at >= assignment.assigned_at
        assert assignment.notes == "Test assignment"

    def test_date_without_time_is_replaced(self):
        employee = self.factory.employee.create()

        assignment = self.factory.create(
            returned_by=employee,
            returned_at=date.today(),
        )

        assert isinstance(assignment.returned_at, datetime)
        assert t_zone.is_aware(assignment.returned_at)

    def test_repeated_creation_with_same_device(self):
        device = self.factory.device.create()

        assignments = [
            self.factory.create(device=device)
            for _ in range(10)
        ]

        device_ids = [item.device_id for item in assignments]

        assert len(set(device_ids)) == 10
        assert Assignment.objects.filter(
            device_id__in=device_ids,
            returned_at__isnull=True,
        ).count() == 10

@pytest.mark.django_db
class TestFirmwareUpdateFactoryStress:

    @pytest.fixture(autouse=True)
    def setup_factory(self, factories):
        self.factory = factories[FirmwareUpdate]
        self.device = factories[Device].create() 

    @pytest.mark.parametrize("status", [
        FirmwareUpdateStatus.PENDING,
        FirmwareUpdateStatus.IN_PROGRESS,
        FirmwareUpdateStatus.COMPLETED,
        FirmwareUpdateStatus.FAILED,
        FirmwareUpdateStatus.CANCELLED,
    ])
    def test_every_status_without_arguments(self, status):
        obj = self.factory.create(device=self.device, status=status)
        assert obj.pk is not None
        assert obj.status == status

    @pytest.mark.parametrize("started_at", [
        None,
        "invalid",
        123,
        datetime.now(),
        datetime.now(timezone.utc),
        datetime.now(timezone.utc) - timedelta(days=100),
        datetime.now(timezone.utc) + timedelta(days=365),
    ])
    def test_cancelled_started_at_stress(self, started_at):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=FirmwareUpdateStatus.CANCELLED,
            started_at=started_at,
        )

        assert obj.status == FirmwareUpdateStatus.CANCELLED
        assert obj.completed_at is not None

        if started_at is None:
            assert obj.started_at is None
        else:
            assert isinstance(obj.started_at, datetime)
            assert t_zone.is_aware(obj.started_at)

        if obj.started_at is not None:
            assert obj.completed_at >= obj.started_at

    @pytest.mark.parametrize("status", [
        FirmwareUpdateStatus.COMPLETED,
        FirmwareUpdateStatus.FAILED,
    ])
    @pytest.mark.parametrize("started_at", [
        None,
        "invalid",
        123,
        datetime.now(),
        datetime.now(timezone.utc) - timedelta(days=100),
        datetime.now(timezone.utc) + timedelta(days=365),
    ])
    def test_finished_status_started_at_stress(self, status, started_at):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=status,
            started_at=started_at,
        )

        assert isinstance(obj.started_at, datetime)
        assert t_zone.is_aware(obj.started_at)
        assert isinstance(obj.completed_at, datetime)
        assert t_zone.is_aware(obj.completed_at)
        assert obj.completed_at >= obj.started_at

    @pytest.mark.parametrize("completed_at", [
        None,
        "invalid",
        123,
        datetime.now(),
        datetime.now(timezone.utc) - timedelta(days=365),
        datetime.now(timezone.utc) + timedelta(days=365),
    ])
    def test_completed_at_stress(self, completed_at):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=FirmwareUpdateStatus.COMPLETED,
            started_at=datetime.now(timezone.utc) + timedelta(days=30),
            completed_at=completed_at,
        )

        assert obj.completed_at >= obj.started_at
        assert t_zone.is_aware(obj.completed_at)

    @pytest.mark.parametrize("target_version", [
        None,
        "",
        "       ",
        123,
        [],
        {},
        "A" * 11,
        "1.0.0",
    ])
    def test_target_version_stress(self, target_version):
        obj = self.factory.create(
            device=self.device,
            target_version=target_version,
        )

        assert isinstance(obj.target_version, str)
        assert 0 < len(obj.target_version) <= 10
        assert obj.target_version.strip()
        assert obj.target_version != obj.current_version

    @pytest.mark.parametrize("error_message", [
        None,
        "",
        "       ",
        123,
        [],
        {},
        "X" * 1001,
    ])
    def test_failed_error_message_stress(self, error_message):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=FirmwareUpdateStatus.FAILED,
            error_message=error_message,
        )

        assert obj.error_message
        assert len(obj.error_message) <= 1000

    @pytest.mark.parametrize("error_message", [
        None,
        "Something went wrong",
        "       ",
        123,
        [],
    ])
    def test_non_failed_error_message_always_empty(self, error_message):
        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=FirmwareUpdateStatus.COMPLETED,
            error_message=error_message,
        )

        assert obj.error_message == ""

    def test_many_in_progress_updates_same_device(self):
        objects = [
            self.factory.create(
                device=self.device,
                status=FirmwareUpdateStatus.IN_PROGRESS,
            )
            for _ in range(20)
        ]

        assert len(objects) == 20
        assert FirmwareUpdate.objects.filter(
            device=self.device,
            status=FirmwareUpdateStatus.IN_PROGRESS,
        ).count() == 1

        assert FirmwareUpdate.objects.filter(
            device=self.device,
            status=FirmwareUpdateStatus.PENDING,
        ).count() == 19

    def test_many_devices_and_updates(self):
        devices = [DeviceFactory().create() for _ in range(10)]

        for device in devices:
            for status in FirmwareUpdateStatus.values:
                self.factory.create(device=device, status=status)

        for device in devices:
            assert FirmwareUpdate.objects.filter(device=device).count() == 5
            assert FirmwareUpdate.objects.filter(
                device=device,
                status=FirmwareUpdateStatus.IN_PROGRESS,
            ).count() == 1

    @pytest.mark.parametrize("target_version", [
        "A",
        "1234567890",
        "A" * 10,
        " A ",
    ])
    def test_target_version_boundaries(self, target_version):
        obj = self.factory.create(
            device=self.device,
            target_version=target_version,
        )

        assert 0 < len(obj.target_version) <= 10
        assert obj.target_version != obj.current_version

   
    def test_next_version_many_calls(self):
        current = self.device.firmware_version

        for _ in range(100):
            result = self.factory.get_next_version(current)

            assert isinstance(result, str)
            assert len(result) == len(current)
            assert result != current
            assert result[-1].isalnum()
            assert result[:-1] == current[:-1]

    @pytest.mark.parametrize("status", [
        FirmwareUpdateStatus.IN_PROGRESS,
        FirmwareUpdateStatus.COMPLETED,
        FirmwareUpdateStatus.FAILED,
        FirmwareUpdateStatus.CANCELLED,
    ])
    def test_historical_started_at_is_preserved(self, status):
        started_at = datetime.now(timezone.utc) - timedelta(days=100)

        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=status,
            started_at=started_at,
        )

        assert obj.started_at == started_at
        assert t_zone.is_aware(obj.started_at)


    @pytest.mark.parametrize("status", [
        FirmwareUpdateStatus.COMPLETED,
        FirmwareUpdateStatus.FAILED,
        FirmwareUpdateStatus.CANCELLED,
    ])
    def test_historical_completed_at_is_preserved(self, status):
        started_at = datetime.now(timezone.utc) - timedelta(days=20)
        completed_at = datetime.now(timezone.utc) - timedelta(days=10)

        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=status,
            started_at=started_at,
            completed_at=completed_at,
        )

        assert obj.started_at == started_at
        assert obj.completed_at == completed_at
        assert obj.completed_at >= obj.started_at
        assert t_zone.is_aware(obj.started_at)
        assert t_zone.is_aware(obj.completed_at)


    def test_historical_naive_datetimes_are_preserved(self):
        started_at = datetime.now() - timedelta(days=20)
        completed_at = datetime.now() - timedelta(days=10)

        obj = self.factory.create(
            device=DeviceFactory().create(),
            status=FirmwareUpdateStatus.COMPLETED,
            started_at=started_at,
            completed_at=completed_at,
        )

        assert t_zone.is_aware(obj.started_at)
        assert t_zone.is_aware(obj.completed_at)

        assert obj.started_at == t_zone.make_aware(started_at)
        assert obj.completed_at == t_zone.make_aware(completed_at)

class TestMaintenanceFactoryStress:

    @pytest.fixture(autouse=True)
    def setup_factory(self, factories):
        self.factories = factories
        self.factory = factories[Maintenance]

    # --------------------------------------------------
    # Basic creation
    # --------------------------------------------------

    def test_create_default(self):
        maintenance = self.factory.create()

        assert isinstance(maintenance, Maintenance)
        assert isinstance(maintenance.device, Device)
        assert isinstance(maintenance.reported_by, Employee)
        assert isinstance(maintenance.assigned_to, Employee)

        assert maintenance.maintenance_type == MaintenanceType.DIAGNOSTICS
        assert maintenance.status == MaintenanceStatus.PENDING

        assert maintenance.started_at is None
        assert maintenance.completed_at is None

        assert maintenance.description == ""
        assert maintenance.resolution == ""

        assert maintenance.reported_at is not None
        assert t_zone.is_aware(maintenance.reported_at)

    def test_every_status_without_arguments(self):
        for status in MaintenanceStatus.values:
            maintenance = self.factory.create(status=status)

            assert maintenance.status == status

            if status == MaintenanceStatus.PENDING:
                assert maintenance.started_at is None
                assert maintenance.completed_at is None
                assert maintenance.resolution == ""

            elif status == MaintenanceStatus.IN_PROGRESS:
                assert maintenance.started_at is not None
                assert maintenance.completed_at is None
                assert maintenance.resolution == ""

            else:
                assert maintenance.completed_at is not None
                assert t_zone.is_aware(maintenance.completed_at)

                if status == MaintenanceStatus.CANCELLED:
                    assert maintenance.started_at is None
                else:
                    assert maintenance.started_at is not None

                assert maintenance.resolution == "Resolution"

    # --------------------------------------------------
    # Maintenance type
    # --------------------------------------------------

    def test_every_maintenance_type(self):
        for maintenance_type in MaintenanceType.values:
            maintenance = self.factory.create(
                maintenance_type=maintenance_type,
            )

            assert maintenance.maintenance_type == maintenance_type

    def test_invalid_maintenance_type(self):
        for value in (None, "", "invalid", 123):
            maintenance = self.factory.create(
                maintenance_type=value,
            )

            assert maintenance.maintenance_type == MaintenanceType.DIAGNOSTICS

    # --------------------------------------------------
    # Status
    # --------------------------------------------------

    def test_invalid_status(self):
        for value in (None, "", "invalid", 123):
            maintenance = self.factory.create(status=value)

            assert maintenance.status == MaintenanceStatus.PENDING
            assert maintenance.started_at is None
            assert maintenance.completed_at is None

    # --------------------------------------------------
    # Foreign keys
    # --------------------------------------------------

    def test_missing_foreign_keys_are_generated(self):
        maintenance = self.factory.create()

        assert isinstance(maintenance.device, Device)
        assert isinstance(maintenance.reported_by, Employee)
        assert isinstance(maintenance.assigned_to, Employee)

    def test_invalid_foreign_keys_are_replaced(self):
        maintenance = self.factory.create(
            device="invalid",
            reported_by="invalid",
            assigned_to=123,
        )

        assert isinstance(maintenance.device, Device)
        assert isinstance(maintenance.reported_by, Employee)
        assert isinstance(maintenance.assigned_to, Employee)

    def test_explicit_foreign_keys_are_preserved(self):
        device = self.factories[Device].create()
        reported_by = self.factories[Employee].create()
        assigned_to = self.factories[Employee].create()

        maintenance = self.factory.create(
            device=device,
            reported_by=reported_by,
            assigned_to=assigned_to,
        )

        assert maintenance.device == device
        assert maintenance.reported_by == reported_by
        assert maintenance.assigned_to == assigned_to

    # --------------------------------------------------
    # Started date
    # --------------------------------------------------

    def test_pending_started_at_is_always_none(self):
        maintenance = self.factory.create(
            status=MaintenanceStatus.PENDING,
            started_at=t_zone.now(),
        )

        assert maintenance.started_at is None

    def test_in_progress_started_at_is_generated(self):
        maintenance = self.factory.create(
            status=MaintenanceStatus.IN_PROGRESS,
        )

        assert maintenance.started_at is not None
        assert t_zone.is_aware(maintenance.started_at)

    def test_cancelled_started_at_stress(self):
        historical = t_zone.now() - timedelta(days=100)
        future = t_zone.now() + timedelta(days=365)
        naive = datetime.now() - timedelta(days=20)

        values = (
            None,
            "invalid",
            123,
            naive,
            historical,
            future,
        )

        for value in values:
            maintenance = self.factory.create(
                status=MaintenanceStatus.CANCELLED,
                started_at=value,
            )

            if value is None:
                assert maintenance.started_at is None

            elif isinstance(value, datetime):
                assert maintenance.started_at is not None
                assert t_zone.is_aware(maintenance.started_at)

                if t_zone.is_aware(value):
                    assert maintenance.started_at == value
                else:
                    assert maintenance.started_at == t_zone.make_aware(value)

            else:
                assert maintenance.started_at is not None
                assert t_zone.is_aware(maintenance.started_at)

    def test_finished_status_started_at_stress(self):
        historical = t_zone.now() - timedelta(days=100)
        future = t_zone.now() + timedelta(days=365)
        naive = datetime.now() - timedelta(days=20)

        values = (
            None,
            "invalid",
            123,
            naive,
            historical,
            future,
        )

        statuses = (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
        )

        for status in statuses:
            for value in values:
                maintenance = self.factory.create(
                    status=status,
                    started_at=value,
                )

                assert maintenance.started_at is not None
                assert t_zone.is_aware(maintenance.started_at)

                if isinstance(value, datetime):
                    if t_zone.is_aware(value):
                        assert maintenance.started_at == value
                    else:
                        assert maintenance.started_at == t_zone.make_aware(value)

    def test_historical_started_at_is_preserved(self):
        historical = t_zone.now() - timedelta(days=100)

        statuses = (
            MaintenanceStatus.IN_PROGRESS,
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
            MaintenanceStatus.CANCELLED,
        )

        for status in statuses:
            maintenance = self.factory.create(
                status=status,
                started_at=historical,
            )

            assert maintenance.started_at == historical
            assert t_zone.is_aware(maintenance.started_at)

    # --------------------------------------------------
    # Completed date
    # --------------------------------------------------

    def test_pending_and_in_progress_completed_at_are_none(self):
        for status in (
            MaintenanceStatus.PENDING,
            MaintenanceStatus.IN_PROGRESS,
        ):
            maintenance = self.factory.create(
                status=status,
                completed_at=t_zone.now(),
            )

            assert maintenance.completed_at is None

    def test_completed_at_stress(self):
        started = t_zone.now() - timedelta(days=30)

        historical_before = t_zone.now() - timedelta(days=40)
        historical_after = t_zone.now() - timedelta(days=20)
        future = t_zone.now() + timedelta(days=365)
        naive = datetime.now() - timedelta(days=20)

        values = (
            None,
            "invalid",
            123,
            naive,
            historical_before,
            historical_after,
            future,
        )

        statuses = (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
            MaintenanceStatus.CANCELLED,
        )

        for status in statuses:
            for value in values:
                maintenance = self.factory.create(
                    status=status,
                    started_at=started,
                    completed_at=value,
                )

                assert maintenance.completed_at is not None
                assert t_zone.is_aware(maintenance.completed_at)
                assert maintenance.completed_at >= maintenance.started_at

                if isinstance(value, datetime):
                    expected = (
                        value
                        if t_zone.is_aware(value)
                        else t_zone.make_aware(value)
                    )

                    if expected >= started:
                        assert maintenance.completed_at == expected

    def test_historical_completed_at_is_preserved(self):
        started = t_zone.now() - timedelta(days=20)
        completed = t_zone.now() - timedelta(days=10)

        statuses = (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
            MaintenanceStatus.CANCELLED,
        )

        for status in statuses:
            maintenance = self.factory.create(
                status=status,
                started_at=started,
                completed_at=completed,
            )

            assert maintenance.started_at == started
            assert maintenance.completed_at == completed
            assert maintenance.completed_at >= maintenance.started_at

            assert t_zone.is_aware(maintenance.started_at)
            assert t_zone.is_aware(maintenance.completed_at)

    def test_historical_completed_at_before_started_at_is_corrected(self):
        started = t_zone.now() - timedelta(days=10)
        completed = t_zone.now() - timedelta(days=20)

        for status in (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
            MaintenanceStatus.CANCELLED,
        ):
            maintenance = self.factory.create(
                status=status,
                started_at=started,
                completed_at=completed,
            )

            assert maintenance.completed_at > maintenance.started_at
            assert maintenance.completed_at != completed
            assert t_zone.is_aware(maintenance.completed_at)

    def test_historical_naive_datetimes_are_preserved(self):
        started = datetime.now() - timedelta(days=20)
        completed = datetime.now() - timedelta(days=10)

        maintenance = self.factory.create(
            status=MaintenanceStatus.COMPLETED,
            started_at=started,
            completed_at=completed,
        )

        expected_started = t_zone.make_aware(started)
        expected_completed = t_zone.make_aware(completed)

        assert maintenance.started_at == expected_started
        assert maintenance.completed_at == expected_completed

        assert t_zone.is_aware(maintenance.started_at)
        assert t_zone.is_aware(maintenance.completed_at)

    # --------------------------------------------------
    # Description
    # --------------------------------------------------

    def test_description_stress(self):
        values = (
            None,
            123,
            "",
            "   ",
            "  Maintenance description  ",
            "A" * 1000,
            "A" * 1001,
        )

        expected = (
            "",
            "",
            "",
            "",
            "Maintenance description",
            "A" * 1000,
            "",
        )

        for value, result in zip(values, expected):
            maintenance = self.factory.create(description=value)

            assert maintenance.description == result

    def test_description_is_preserved_when_valid(self):
        description = "Routine hardware diagnostics"

        maintenance = self.factory.create(
            description=description,
        )

        assert maintenance.description == description

    # --------------------------------------------------
    # Resolution
    # --------------------------------------------------

    def test_final_status_resolution_stress(self):
        statuses = (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
        )

        values = (
            None,
            123,
            "",
            "   ",
            "  Resolved successfully  ",
            "R" * 1000,
            "R" * 1001,
        )

        for status in statuses:
            for value in values:
                maintenance = self.factory.create(
                    status=status,
                    resolution=value,
                )

                if (
                    isinstance(value, str)
                    and value.strip()
                    and len(value.strip()) <= 1000
                ):
                    assert maintenance.resolution == value.strip()
                else:
                    assert maintenance.resolution == "Resolution"

    def test_cancelled_resolution_stress(self):
        values = (
            None,
            123,
            "",
            "   ",
            "  Cancelled by request  ",
            "R" * 1000,
            "R" * 1001,
        )

        for value in values:
            maintenance = self.factory.create(
                status=MaintenanceStatus.CANCELLED,
                resolution=value,
            )

            if isinstance(value, str) and len(value.strip()) <= 1000:
                assert maintenance.resolution == value.strip()
            else:
                assert maintenance.resolution == "Resolution"

    def test_pending_and_in_progress_resolution_are_always_empty(self):
        for status in (
            MaintenanceStatus.PENDING,
            MaintenanceStatus.IN_PROGRESS,
        ):
            maintenance = self.factory.create(
                status=status,
                resolution="Some resolution",
            )

            assert maintenance.resolution == ""

    def test_default_resolution_for_final_statuses(self):
        for status in (
            MaintenanceStatus.COMPLETED,
            MaintenanceStatus.FAILED,
            MaintenanceStatus.CANCELLED,
        ):
            maintenance = self.factory.create(status=status)

            assert maintenance.resolution == "Resolution"

    # --------------------------------------------------
    # Multiple maintenance records
    # --------------------------------------------------

    def test_many_maintenances_same_device(self):
        device = self.factories[Device].create()

        maintenances = [
            self.factory.create(
                device=device,
                status=MaintenanceStatus.IN_PROGRESS,
            )
            for _ in range(20)
        ]

        assert len(maintenances) == 20
        assert Maintenance.objects.filter(device=device).count() == 20

        assert all(item.device == device for item in maintenances)

        assert Maintenance.objects.filter(
            device=device,
            status=MaintenanceStatus.IN_PROGRESS,
        ).count() == 20

    def test_many_devices_and_maintenances(self):
        devices = [
            self.factories[Device].create()
            for _ in range(10)
        ]

        statuses = tuple(MaintenanceStatus.values)

        for device in devices:
            for status in statuses:
                self.factory.create(
                    device=device,
                    status=status,
                )

        for device in devices:
            assert Maintenance.objects.filter(device=device).count() == len(statuses)

class TestDeviceHistoryFactory:

    @pytest.fixture(autouse=True)
    def setup_factories(self, factories):
        self.factories = factories
        self.factory = factories[DeviceHistory]

    # --------------------------------------------------
    # FIXTURE REGISTRATION
    # --------------------------------------------------

    def test_factory_registration(self):
        assert DeviceHistory in self.factories
        assert isinstance(
            self.factories[DeviceHistory],
            DeviceHistoryFactory,
        )

    # --------------------------------------------------
    # SINGLE CREATE
    # --------------------------------------------------

    def test_create_default(self):
        history = self.factory.create()

        assert isinstance(history, DeviceHistory)
        assert history.pk is not None
        assert history.device is not None
        assert isinstance(history.device, Device)
        assert history.actor is not None
        assert isinstance(history.actor, Employee)
        assert history.event_type == EventType.ADD_NEW_DEVICE
        assert history.description == "Description"
        assert history.details == {}
        assert history.created_at is not None

    def test_create_custom_device(self):
        device = self.factories[Device].create()

        history = self.factory.create(device=device)

        assert history.device == device

    def test_create_custom_actor(self):
        actor = self.factories[Employee].create()

        history = self.factory.create(actor=actor)

        assert history.actor == actor

    def test_create_custom_event_type(self):
        history = self.factory.create(
            event_type=EventType.SET_ONLINE,
        )

        assert history.event_type == EventType.SET_ONLINE

    def test_create_custom_description(self):
        history = self.factory.create(
            description="Device connected to network",
        )

        assert history.description == "Device connected to network"

    def test_create_custom_details(self):
        details = {
            "old_status": "offline",
            "new_status": "online",
        }

        history = self.factory.create(details=details)

        assert history.details == details

    def test_create_all_custom_values(self):
        device = self.factories[Device].create()
        actor = self.factories[Employee].create()
        details = {
            "old_status": "offline",
            "new_status": "online",
        }

        history = self.factory.create(
            device=device,
            actor=actor,
            event_type=EventType.SET_ONLINE,
            description="Device connected to network",
            details=details,
        )

        assert history.device == device
        assert history.actor == actor
        assert history.event_type == EventType.SET_ONLINE
        assert history.description == "Device connected to network"
        assert history.details == details

    # --------------------------------------------------
    # RELATED OBJECTS
    # --------------------------------------------------

    def test_create_without_device(self):
        history = self.factory.create(device=None)

        assert isinstance(history.device, Device)

    def test_create_without_actor(self):
        history = self.factory.create(actor=None)

        assert isinstance(history.actor, Employee)

    def test_create_with_invalid_device(self):
        history = self.factory.create(device="invalid")

        assert isinstance(history.device, Device)

    def test_create_with_invalid_actor(self):
        history = self.factory.create(actor="invalid")

        assert isinstance(history.actor, Employee)

    # --------------------------------------------------
    # EVENT TYPE VALIDATION
    # --------------------------------------------------

    def test_create_without_event_type(self):
        history = self.factory.create()

        assert history.event_type == EventType.ADD_NEW_DEVICE

    def test_create_with_none_event_type(self):
        history = self.factory.create(event_type=None)

        assert history.event_type == EventType.ADD_NEW_DEVICE

    def test_create_with_invalid_event_type(self):
        history = self.factory.create(
            event_type="invalid_event",
        )

        assert history.event_type == EventType.ADD_NEW_DEVICE

    def test_create_with_every_valid_event_type(self):
        for event_type in EventType.values:
            history = self.factory.create(
                event_type=event_type,
            )

            assert history.event_type == event_type

    # --------------------------------------------------
    # DESCRIPTION VALIDATION
    # --------------------------------------------------

    def test_description_is_stripped(self):
        history = self.factory.create(
            description="  Device connected  ",
        )

        assert history.description == "Device connected"

    def test_create_without_description(self):
        history = self.factory.create(description=None)

        assert history.description == "Description"

    def test_create_with_empty_description(self):
        history = self.factory.create(description="")

        assert history.description == "Description"

    def test_create_with_whitespace_description(self):
        history = self.factory.create(description="     ")

        assert history.description == "Description"

    def test_create_with_invalid_description_type(self):
        history = self.factory.create(description=123)

        assert history.description == "Description"

    def test_create_with_description_over_max_length(self):
        history = self.factory.create(
            description="A" * 1001,
        )

        assert history.description == "Description"

    def test_create_with_max_length_description(self):
        description = "A" * 1000

        history = self.factory.create(
            description=description,
        )

        assert history.description == description

    # --------------------------------------------------
    # DETAILS VALIDATION
    # --------------------------------------------------

    def test_create_without_details(self):
        history = self.factory.create()

        assert history.details == {}

    def test_create_with_none_details(self):
        history = self.factory.create(details=None)

        assert history.details == {}

    def test_create_with_invalid_details_type(self):
        history = self.factory.create(details=["invalid"])

        assert history.details == {}

    def test_create_with_string_details(self):
        history = self.factory.create(details="invalid")

        assert history.details == {}

    def test_create_with_custom_empty_details(self):
        history = self.factory.create(details={})

        assert history.details == {}

    def test_create_with_nested_details(self):
        details = {
            "status": {
                "old": "offline",
                "new": "online",
            },
            "metadata": {
                "source": "network",
                "verified": True,
            },
        }

        history = self.factory.create(details=details)

        assert history.details == details

    # --------------------------------------------------
    # BATCH CREATE
    # --------------------------------------------------

    def test_create_batch(self):
        histories = self.factory.create_batch(3)

        assert len(histories) == 3
        assert all(
            isinstance(history, DeviceHistory)
            for history in histories
        )
        assert all(
            history.event_type == EventType.ADD_NEW_DEVICE
            for history in histories
        )
        assert all(
            history.description == "Description"
            for history in histories
        )

    def test_create_batch_custom_event_type(self):
        histories = self.factory.create_batch(
            3,
            event_type=[
                EventType.SET_ONLINE,
                EventType.SET_OFFLINE,
                EventType.DELETE_DEVICE,
            ],
        )

        assert [
            history.event_type for history in histories
        ] == [
            EventType.SET_ONLINE,
            EventType.SET_OFFLINE,
            EventType.DELETE_DEVICE,
        ]

    def test_create_batch_shared_description(self):
        histories = self.factory.create_batch(
            3,
            description="Device status changed",
        )

        assert all(
            history.description == "Device status changed"
            for history in histories
        )

    def test_create_batch_mixed_values(self):
        details = [
            {"status": "online"},
            {"status": "offline"},
            {"status": "dfu_in_progress"},
        ]

        histories = self.factory.create_batch(
            3,
            event_type=[
                EventType.SET_ONLINE,
                EventType.SET_OFFLINE,
                EventType.SET_DFU_IN_PROGRESS,
            ],
            description=[
                "Device connected",
                "Device disconnected",
                "Firmware update started",
            ],
            details=details,
        )

        assert len(histories) == 3

        assert [
            history.event_type for history in histories
        ] == [
            EventType.SET_ONLINE,
            EventType.SET_OFFLINE,
            EventType.SET_DFU_IN_PROGRESS,
        ]

        assert [
            history.description for history in histories
        ] == [
            "Device connected",
            "Device disconnected",
            "Firmware update started",
        ]

        assert [
            history.details for history in histories
        ] == details

    # --------------------------------------------------
    # DATABASE PERSISTENCE
    # --------------------------------------------------

    def test_created_object_exists_in_database(self):
        history = self.factory.create()

        assert DeviceHistory.objects.filter(
            pk=history.pk,
        ).exists()

    def test_created_history_has_valid_foreign_keys(self):
        history = self.factory.create()

        assert Device.objects.filter(
            pk=history.device_id,
        ).exists()

        assert Employee.objects.filter(
            pk=history.actor_id,
        ).exists()

    def test_created_at_is_set_automatically(self):
        history = self.factory.create()

        history.refresh_from_db()

        assert history.created_at is not None

class TestEmployeeHistoryFactory:

    @pytest.fixture(autouse=True)
    def setup_factory(self, factories):
        self.factories = factories
        self.factory = factories[EmployeeHistory]

    # --------------------------------------------------
    # Factory registration
    # --------------------------------------------------

    def test_factory_registration(self):
        assert EmployeeHistory in self.factories
        assert isinstance(self.factory, type(self.factories[EmployeeHistory]))

    # --------------------------------------------------
    # Basic creation
    # --------------------------------------------------

    def test_create_default(self):
        history = self.factory.create()

        assert isinstance(history, EmployeeHistory)
        assert isinstance(history.employee, Employee)
        assert isinstance(history.actor, Employee)
        assert history.employee_id is not None
        assert history.actor_id is not None
        assert history.event_type == EmployeeHistoryEventType.CREATED
        assert history.description == "Description"
        assert history.details == {}

    def test_default_employee_and_actor_are_different(self):
        history = self.factory.create()

        assert history.employee_id != history.actor_id

    def test_create_with_custom_employee(self):
        employee = self.factories[Employee].create()

        history = self.factory.create(employee=employee)

        assert history.employee == employee

    def test_create_with_custom_actor(self):
        actor = self.factories[Employee].create()

        history = self.factory.create(actor=actor)

        assert history.actor == actor

    def test_create_with_same_employee_and_actor(self):
        employee = self.factories[Employee].create()

        history = self.factory.create(
            employee=employee,
            actor=employee,
        )

        assert history.employee == employee
        assert history.actor == employee
        assert history.employee_id == history.actor_id

    def test_create_with_custom_event_type(self):
        history = self.factory.create(
            event_type=EmployeeHistoryEventType.DEPARTMENT_CHANGED
        )

        assert history.event_type == EmployeeHistoryEventType.DEPARTMENT_CHANGED

    def test_create_with_custom_description(self):
        history = self.factory.create(description="Custom description")

        assert history.description == "Custom description"

    def test_create_with_custom_details(self):
        details = {
            "old_department": "IT",
            "new_department": "HR",
        }

        history = self.factory.create(details=details)

        assert history.details == details

    def test_create_with_all_custom_values(self):
        employee = self.factories[Employee].create()
        actor = self.factories[Employee].create()
        details = {"old_job_title": "Developer", "new_job_title": "Lead"}

        history = self.factory.create(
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

    # --------------------------------------------------
    # Employee and actor validation
    # --------------------------------------------------

    @pytest.mark.parametrize("value", [None, "invalid", 123, [], {}])
    def test_invalid_employee_is_replaced(self, value):
        history = self.factory.create(employee=value)

        assert isinstance(history.employee, Employee)
        assert history.employee_id is not None

    @pytest.mark.parametrize("value", [None, "invalid", 123, [], {}])
    def test_invalid_actor_is_replaced(self, value):
        history = self.factory.create(actor=value)

        assert isinstance(history.actor, Employee)
        assert history.actor_id is not None

    # --------------------------------------------------
    # Event type validation
    # --------------------------------------------------

    def test_all_event_types_are_supported(self):
        for event_type in EmployeeHistoryEventType.values:
            history = self.factory.create(event_type=event_type)

            assert history.event_type == event_type

    @pytest.mark.parametrize(
        "value",
        ["invalid", "CREATED", "", None, 123, [], {}],
    )
    def test_invalid_event_type_uses_default(self, value):
        history = self.factory.create(event_type=value)

        assert history.event_type == EmployeeHistoryEventType.CREATED

    def test_missing_event_type_uses_default(self):
        history = self.factory.create()

        assert history.event_type == EmployeeHistoryEventType.CREATED

    # --------------------------------------------------
    # Description validation
    # --------------------------------------------------

    def test_description_is_stripped(self):
        history = self.factory.create(description="  Department changed  ")

        assert history.description == "Department changed"

    @pytest.mark.parametrize(
        "value",
        [None, "", "   ", "\t\n  "],
    )
    def test_empty_description_uses_default(self, value):
        history = self.factory.create(description=value)

        assert history.description == "Description"

    def test_missing_description_uses_default(self):
        history = self.factory.create()

        assert history.description == "Description"

    @pytest.mark.parametrize("value", [123, [], {}])
    def test_invalid_description_uses_default(self, value):
        history = self.factory.create(description=value)

        assert history.description == "Description"

    def test_description_longer_than_1000_uses_default(self):
        history = self.factory.create(description="A" * 1001)

        assert history.description == "Description"

    def test_description_exactly_1000_characters_is_preserved(self):
        description = "A" * 1000

        history = self.factory.create(description=description)

        assert history.description == description
        assert len(history.description) == 1000

    # --------------------------------------------------
    # Details validation
    # --------------------------------------------------

    def test_missing_details_uses_default(self):
        history = self.factory.create()

        assert history.details == {}

    @pytest.mark.parametrize("value", [None, [], "invalid", 123])
    def test_invalid_details_uses_default(self, value):
        history = self.factory.create(details=value)

        assert history.details == {}

    def test_empty_details_dict_is_preserved(self):
        history = self.factory.create(details={})

        assert history.details == {}

    def test_custom_details_dict_is_preserved(self):
        details = {
            "old_office": "Warsaw",
            "new_office": "Krakow",
            "changed_by": "admin",
        }

        history = self.factory.create(details=details)

        assert history.details == details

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

        assert history.details == details

    # --------------------------------------------------
    # Batch creation
    # --------------------------------------------------

    def test_create_batch_default(self):
        histories = self.factory.create_batch(size=5)

        assert len(histories) == 5

        for history in histories:
            assert isinstance(history, EmployeeHistory)
            assert history.event_type == EmployeeHistoryEventType.CREATED
            assert history.description == "Description"
            assert history.details == {}

    def test_create_batch_with_custom_event_type(self):
        histories = self.factory.create_batch(
            size=3,
            event_type=EmployeeHistoryEventType.PROFILE_UPDATED,
        )

        assert len(histories) == 3

        for history in histories:
            assert history.event_type == EmployeeHistoryEventType.PROFILE_UPDATED

    def test_create_batch_with_custom_description(self):
        histories = self.factory.create_batch(
            size=3,
            description="Profile updated",
        )

        assert len(histories) == 3

        for history in histories:
            assert history.description == "Profile updated"

    def test_create_batch_with_custom_details(self):
        details = {"source": "factory"}

        histories = self.factory.create_batch(
            size=3,
            details=details,
        )

        assert len(histories) == 3

        for history in histories:
            assert history.details == details

    # --------------------------------------------------
    # Database persistence
    # --------------------------------------------------

    def test_history_is_saved_in_database(self):
        history = self.factory.create()

        assert EmployeeHistory.objects.filter(pk=history.pk).exists()

    def test_history_fields_are_persisted(self):
        employee = self.factories[Employee].create()
        actor = self.factories[Employee].create()
        details = {"old_department": "IT", "new_department": "HR"}

        history = self.factory.create(
            employee=employee,
            actor=actor,
            event_type=EmployeeHistoryEventType.DEPARTMENT_CHANGED,
            description="Department changed",
            details=details,
        )

        saved_history = EmployeeHistory.objects.get(pk=history.pk)

        assert saved_history.employee_id == employee.pk
        assert saved_history.actor_id == actor.pk
        assert saved_history.event_type == EmployeeHistoryEventType.DEPARTMENT_CHANGED
        assert saved_history.description == "Department changed"
        assert saved_history.details == details

    def test_created_at_is_set_automatically(self):
        history = self.factory.create()

        assert history.created_at is not None

    def test_foreign_keys_reference_existing_employees(self):
        history = self.factory.create()

        assert Employee.objects.filter(pk=history.employee_id).exists()
        assert Employee.objects.filter(pk=history.actor_id).exists()


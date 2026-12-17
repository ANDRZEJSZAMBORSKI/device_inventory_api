from django.db import connection
from django.test import TransactionTestCase
from inventory.models import (
    Manufacturer, 
    Category, 
    DeviceCounter, 
    FirmwareUpdate, 
    FirmwareUpdateStatus, 
    Maintenance,
    DeviceHistory,
    EventType,
    EmployeeHistory,
    EmployeeHistoryEventType,
    )
from tests.factory_boy_factories import (
    ManufacturerFactory as ManufacturerFactoryBoy,
    CategoryFactory as CategoryFactoryBoy,
    AssignmentFactory as AssignmentFactoryBoy,
    DeviceFactory as DeviceFactoryBoy,
    EmployeeFactory as EmployeeFactoryBoy,
    FirmwareUpdateFactory as FirmwareUpdateFactoryBoy 
)
from tests.factory_boy_concurrency_worker_uniwersal import (
    simultaneous_creation_with_same_field, 
    simultaneous_device_creation,
    simultaneous_creation_with_same_field_fk,
)


class TestDepartmentFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_code(self):
        if connection.vendor != "postgresql":
            self.skipTest(
                "This integration test requires PostgreSQL."
            )

        simultaneous_creation_with_same_field(
            self,
            factory_module="tests.factory_boy_factories.department_factory",
            factory_class_name="DepartmentFactory",
            model_module="inventory.models",
            model_class_name="Department",
            field_name="code",
            value="Main Department",
            worker_count=8,
            reg_data=r"(?i)^DEPARTMENT-[0-9]+$",
        )

class TestManufacturerFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_name(self):
        if connection.vendor != "postgresql":
            self.skipTest(
                "This integration test requires PostgreSQL."
            )

        simultaneous_creation_with_same_field(
            self,
            factory_module="tests.factory_boy_factories.manufacturer_factory",
            factory_class_name="ManufacturerFactory",
            model_module="inventory.models",
            model_class_name="Manufacturer",
            field_name="name",
            value="Main Manufacturer",
            worker_count=8,
            reg_data=r"(?i)^Manufacturer [0-9]+$",
        )


class TestCategoryFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_name(self):
        if connection.vendor != "postgresql":
            self.skipTest(
                "This integration test requires PostgreSQL."
            )

        simultaneous_creation_with_same_field(
            self,
            factory_module="tests.factory_boy_factories.category_factory",
            factory_class_name="CategoryFactory",
            model_module="inventory.models",
            model_class_name="Category",
            field_name="name",
            value="Main Category",
            worker_count=8,
            reg_data=r"(?i)^Category [0-9]+$",
        )


from django.db import connection
from django.test import TransactionTestCase

from tests.factory_boy_concurrency_worker_uniwersal import (
    simultaneous_creation_with_same_field,
)


class TestOfficeFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_code(self):
        if connection.vendor != "postgresql":
            self.skipTest(
                "This integration test requires PostgreSQL."
            )

        simultaneous_creation_with_same_field(
            self,
            factory_module="tests.factory_boy_factories.office_factory",
            factory_class_name="OfficeFactory",
            model_module="inventory.models",
            model_class_name="Office",
            field_name="code",
            value="Main Office",
            worker_count=8,
            reg_data=r"(?i)^OFFICE-[0-9]+$",
        )

class TestEmployeeFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_employee_id(self):
        if connection.vendor != "postgresql":
            self.skipTest(
                "This integration test requires PostgreSQL."
            )

        simultaneous_creation_with_same_field(
            self,
            factory_module="tests.factory_boy_factories.employee_factory",
            factory_class_name="EmployeeFactory",
            model_module="inventory.models",
            model_class_name="Employee",
            field_name="employee_id",
            value="EMP-CONCURRENT",
            worker_count=8,
            reg_data=r"(?i)^EMPLOYEE-[0-9]+$",
        )

    def test_simultaneous_creation_with_same_email(self):
        if connection.vendor != "postgresql":
            self.skipTest(
                "This integration test requires PostgreSQL."
            )

        simultaneous_creation_with_same_field(
            self,
            factory_module="tests.factory_boy_factories.employee_factory",
            factory_class_name="EmployeeFactory",
            model_module="inventory.models",
            model_class_name="Employee",
            field_name="email",
            value="concurrent@example.com",
            worker_count=8,
            reg_data=r"(?i)^employee_+EMPLOYEE-[0-9]+@org\.org$",
        )

class TestDeviceFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_unique_device_ids(self):
        if connection.vendor != "postgresql":
            self.skipTest("This integration test requires PostgreSQL.")

        DeviceCounter.objects.get_or_create(
            pk=1,
            defaults={"next_value": 0},
        )

        manufacturer = ManufacturerFactoryBoy.create()
        category = CategoryFactoryBoy.create()

        simultaneous_device_creation(
            self,
            manufacturer_pk=manufacturer.pk,
            category_pk=category.pk,
            worker_count=30,
        )

class TestAssignmentFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_device(self):
        if connection.vendor != "postgresql":
            self.skipTest("This integration test requires PostgreSQL.")
        DeviceCounter.objects.get_or_create(
                    pk=1,
                    defaults={"next_value": 0},
                )
        device = DeviceFactoryBoy.create()
        employee = EmployeeFactoryBoy.create()
        assigned_by = EmployeeFactoryBoy.create()

        simultaneous_creation_with_same_field_fk(
                self,
                factory_module="tests.factory_boy_factories.assignment_factory",
                factory_class_name="AssignmentFactory",
                model_module="inventory.models",
                model_class_name="Assignment",
                worker_count=8,
                fields_compare={
                                "device": device,
                                "employee": employee,
                                "assigned_by": assigned_by,
                            },
                fields_unique=("device",),
                device=device,
                employee=employee,
                assigned_by=assigned_by,
            )

class TestFirmwareUpdateFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_device(self):
        if connection.vendor != "postgresql":
            self.skipTest("This integration test requires PostgreSQL.")
        DeviceCounter.objects.get_or_create(
            pk=1,
            defaults={"next_value": 0},
        )
        device = DeviceFactoryBoy.create()

        simultaneous_creation_with_same_field_fk(
            self,
            factory_module="tests.factory_boy_factories.firmware_update_factory",
            factory_class_name="FirmwareUpdateFactory",
            model_module="inventory.models",
            model_class_name="FirmwareUpdate",
            worker_count=8,
            fields_compare={
                "device": device,
            },
            fields_unique=(),
            device=device,
            status=FirmwareUpdateStatus.IN_PROGRESS,
        )

        updates = list(
            FirmwareUpdate.objects.filter(device=device)
        )

        self.assertEqual(len(updates), 8)
        self.assertEqual(
            FirmwareUpdate.objects.filter(
                device=device,
                status=FirmwareUpdateStatus.IN_PROGRESS,
            ).count(),
            1,
        )
        self.assertEqual(
            FirmwareUpdate.objects.filter(
                device=device,
                status=FirmwareUpdateStatus.PENDING,
            ).count(),
            7,
        )

class TestMaintenanceFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_device(self):
        if connection.vendor != "postgresql":
            self.skipTest(
                "This integration test requires PostgreSQL."
            )

        worker_count = 8
        DeviceCounter.objects.get_or_create(
            pk=1,
            defaults={"next_value": 0},
        )
        device = DeviceFactoryBoy.create()

        simultaneous_creation_with_same_field_fk(
            self,
            factory_module="tests.factory_boy_factories.maintenance_factory",
            factory_class_name="MaintenanceFactory",
            model_module="inventory.models",
            model_class_name="Maintenance",
            worker_count=worker_count,
            fields_compare={
                "device": device,
            },
            prepare=True,
            device=device,
        )

        maintenance_records = Maintenance.objects.filter(
            device=device,
        )

        self.assertEqual(
            maintenance_records.count(),
            worker_count,
        )

        self.assertEqual(
            maintenance_records.values("device_id").distinct().count(),
            1,
        )

class TestDeviceHistoryFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_device_and_actor(self):
        if connection.vendor != "postgresql":
            self.skipTest("This integration test requires PostgreSQL.")

        DeviceCounter.objects.get_or_create(
            pk=1,
            defaults={"next_value": 0},
        )

        device = DeviceFactoryBoy.create()
        actor = EmployeeFactoryBoy.create()

        worker_count = 8

        simultaneous_creation_with_same_field_fk(
            self,
            factory_module="tests.factory_boy_factories.device_history_factory",
            factory_class_name="DeviceHistoryFactory",
            model_module="inventory.models",
            model_class_name="DeviceHistory",
            worker_count=worker_count,
            fields_compare={
                "device": device,
                "actor": actor,
            },
            fields_unique=(),
            prepare=True,
            device=device,
            actor=actor,
            event_type=EventType.SET_ONLINE,
            description="Device status changed",
            details={"source": "concurrency_test"},
        )

        histories = DeviceHistory.objects.filter(
            device=device,
            actor=actor,
        )

        self.assertEqual(histories.count(), worker_count)

        self.assertEqual(
            histories.filter(event_type=EventType.SET_ONLINE).count(),
            worker_count,
        )

        self.assertEqual(
            histories.filter(
                description="Device status changed"
            ).count(),
            worker_count,
        )

        self.assertEqual(
            histories.filter(
                details={"source": "concurrency_test"}
            ).count(),
            worker_count,
        )

class TestEmployeeHistoryFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_employee_and_actor(self):
        if connection.vendor != "postgresql":
            self.skipTest("This integration test requires PostgreSQL.")

        employee = EmployeeFactoryBoy.create()
        actor = EmployeeFactoryBoy.create()
        worker_count = 8

        simultaneous_creation_with_same_field_fk(
            self,
            factory_module="tests.factory_boy_factories.employee_history_factory",
            factory_class_name="EmployeeHistoryFactory",
            model_module="inventory.models",
            model_class_name="EmployeeHistory",
            worker_count=worker_count,
            fields_compare={
                "employee": employee,
                "actor": actor,
            },
            fields_unique=(),
            prepare=True,
            employee=employee,
            actor=actor,
            event_type=EmployeeHistoryEventType.CREATED,
            description="Employee history concurrency test",
            details={"source": "concurrency_test"},
        )

        histories = EmployeeHistory.objects.filter(
            employee=employee,
            actor=actor,
        )

        self.assertEqual(histories.count(), worker_count)

        self.assertEqual(
            histories.filter(
                event_type=EmployeeHistoryEventType.CREATED
            ).count(),
            worker_count,
        )

        self.assertEqual(
            histories.filter(
                description="Employee history concurrency test"
            ).count(),
            worker_count,
        )

        self.assertEqual(
            histories.filter(
                details={"source": "concurrency_test"}
            ).count(),
            worker_count,
        )
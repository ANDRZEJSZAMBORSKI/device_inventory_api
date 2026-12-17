import pytest
from django.test import Client
from inventory.models import Manufacturer
from inventory.models import Category
from inventory.models import Office
from inventory.models import Department
from inventory.models import Employee
from inventory.models import Device
from inventory.models import Assignment
from inventory.models import FirmwareUpdate
from inventory.models import Maintenance
from inventory.models import DeviceHistory
from inventory.models import EmployeeHistory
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
from tests.factory_boy_factories import ManufacturerFactory as ManufacturerFactoryBoy
from tests.factory_boy_factories import CategoryFactory as CategoryFactoryBoy
from tests.factory_boy_factories import DepartmentFactory as DepartmentFactoryBoy
from tests.factory_boy_factories import OfficeFactory as OfficeFactoryBoy
from tests.factory_boy_factories import EmployeeFactory as EmployeeFactoryBoy
from tests.factory_boy_factories import DeviceFactory as DeviceFactoryBoy
from tests.factory_boy_factories import AssignmentFactory as AssignmentFactoryBoy
from tests.factory_boy_factories import FirmwareUpdateFactory as FirmwareUpdateFactoryBoy
from tests.factory_boy_factories import MaintenanceFactory as MaintenanceFactoryBoy
from tests.factory_boy_factories import DeviceHistoryFactory as DeviceHistoryFactoryBoy
from tests.factory_boy_factories import EmployeeHistoryFactory as EmployeeHistoryFactoryBoy

@pytest.fixture
def api_client():
    """Provides a Django test client."""
    return Client()

@pytest.fixture
def factories(db):
    return {
        Manufacturer: ManufacturerFactory(),
        Category: CategoryFactory(),
        Office: OfficeFactory(),
        Department: DepartmentFactory(), 
        Employee: EmployeeFactory(),
        Device: DeviceFactory(),
        Assignment: AssignmentFactory(),
        FirmwareUpdate: FirmwareUpdateFactory(),
        Maintenance: MaintenanceFactory(),
        DeviceHistory: DeviceHistoryFactory(),
        EmployeeHistory: EmployeeHistoryFactory(),
    }

@pytest.fixture
def factory_boy_factories(db):
    return {
        Manufacturer: ManufacturerFactoryBoy,
        Category: CategoryFactoryBoy,
        Department: DepartmentFactoryBoy,
        Office: OfficeFactoryBoy,
        Employee: EmployeeFactoryBoy,
        Device: DeviceFactoryBoy,
        Assignment: AssignmentFactoryBoy,
        FirmwareUpdate: FirmwareUpdateFactoryBoy, 
        Maintenance: MaintenanceFactoryBoy,
        DeviceHistory: DeviceHistoryFactoryBoy,
        EmployeeHistory: EmployeeHistoryFactoryBoy,
    }
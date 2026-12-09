from inventory.models import Device, Employee, EventType, DeviceHistory
from tests.factories.device_factory import DeviceFactory
from tests.factories.employee_factory import EmployeeFactory
from .base import BaseFactory

class DeviceHistoryFactory(BaseFactory):
    
    def __init__(self):
        super().__init__(DeviceHistory)
        self.device = DeviceFactory()
        self.employee = EmployeeFactory()

    def create(self, **kwargs):
        if "device" not in kwargs or kwargs["device"] is None or not isinstance(kwargs["device"], Device):
            kwargs["device"] = self.device.create()
        if "actor" not in kwargs or kwargs["actor"] is None or not isinstance(kwargs["actor"], Employee):
            kwargs["actor"] = self.employee.create()
        if "event_type" not in kwargs or kwargs["event_type"] is None or kwargs["event_type"] not in EventType.values:
            kwargs["event_type"] = EventType.ADD_NEW_DEVICE
        if "description" in kwargs and isinstance(kwargs["description"], str):
            kwargs["description"] = kwargs["description"].strip()
        if ("description" not in kwargs or 
                        kwargs["description"] is None or 
                         not isinstance(kwargs["description"], str)  
                         or len(kwargs["description"]) > 1000
                         or kwargs["description"] == ""):
                        kwargs["description"] = "Description"
        if "details" not in kwargs or kwargs["details"] is None or not isinstance(kwargs["details"], dict):
            kwargs["details"] = {}
        return self.model.objects.create(**kwargs)
from inventory.models import Device, Employee, EventType, DeviceHistory
from tests.factory_boy_factories.device_factory import DeviceFactory
from tests.factory_boy_factories.employee_factory import EmployeeFactory
from tests.factory_boy_factories import FactoryBoyBaseFactory
from django.db import IntegrityError, transaction

class DeviceHistoryFactory(FactoryBoyBaseFactory):
    class Meta:
        model = DeviceHistory

    @classmethod
    def _prepare_devicehistory_data(cls, model_class, *args, **kwargs):
        if "device" not in kwargs or kwargs["device"] is None or not isinstance(kwargs["device"], Device):
            kwargs["device"] = DeviceFactory.create()
        if "actor" not in kwargs or kwargs["actor"] is None or not isinstance(kwargs["actor"], Employee):
            kwargs["actor"] = EmployeeFactory.create()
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
        return {**kwargs}    
    
    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs_ = cls._prepare_devicehistory_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_devicehistory_data(model_class, *args, **kwargs)

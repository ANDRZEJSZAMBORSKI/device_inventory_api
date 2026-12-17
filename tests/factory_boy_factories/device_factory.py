from inventory.models import Device, Manufacturer, Category, DeviceStatus
from tests.factory_boy_factories import ManufacturerFactory as ManufacturerFactoryBoy
from tests.factory_boy_factories import CategoryFactory as CategoryFactoryBoy
from tests.factory_boy_factories import FactoryBoyBaseFactory 
from django.utils import timezone as t_zone
from datetime import datetime
from django.db import IntegrityError, transaction

class DeviceFactory(FactoryBoyBaseFactory):
    class Meta:
        model = Device

    @classmethod
    def _prepare_device_data(cls, model_class, *args, **kwargs):  
        _now = t_zone.now()
        if "manufacturer" not in kwargs or kwargs["manufacturer"] is None or not isinstance(kwargs["manufacturer"], Manufacturer):
            kwargs["manufacturer"] = ManufacturerFactoryBoy.create()
        if "category" not in kwargs or kwargs["category"] is None or not isinstance(kwargs["category"], Category):
            kwargs["category"] = CategoryFactoryBoy.create()
        if "firmware_version" in kwargs and isinstance(kwargs["firmware_version"], str):
            kwargs["firmware_version"] = kwargs["firmware_version"].strip()
        if "firmware_version" in kwargs and (kwargs["firmware_version"] is None or not isinstance(kwargs["firmware_version"], str) or kwargs["firmware_version"].strip() == "" or len(kwargs["firmware_version"]) > 10):
            kwargs["firmware_version"] = "1.0.0"
        if "state" in kwargs and (kwargs["state"] is None or kwargs["state"] not in DeviceStatus.values):
            kwargs["state"] = DeviceStatus.OFFLINE
        if "last_seen_at" in kwargs and (kwargs["last_seen_at"] is not None and not isinstance(kwargs["last_seen_at"], datetime)):
            kwargs["last_seen_at"] = _now          
        return {**kwargs}    
    
    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs_ = cls._prepare_device_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_device_data(model_class, *args, **kwargs)
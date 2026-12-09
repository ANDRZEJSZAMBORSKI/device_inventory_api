from inventory.models import Device, Manufacturer, Category, DeviceStatus
from tests.factories.manufacturer_factory import ManufacturerFactory
from tests.factories.category_factory import CategoryFactory
from .base import BaseFactory
from django.utils import timezone as t_zone
from datetime import datetime

class DeviceFactory(BaseFactory):
    
    def __init__(self):
        super().__init__(Device)
        self.manufacturer = ManufacturerFactory()
        self.category = CategoryFactory()
        

    def create(self, **kwargs):
        self.now = t_zone.now()
        if "manufacturer" not in kwargs or kwargs["manufacturer"] is None or not isinstance(kwargs["manufacturer"], Manufacturer):
            kwargs["manufacturer"] = self.manufacturer.create()
        if "category" not in kwargs or kwargs["category"] is None or not isinstance(kwargs["category"], Category):
            kwargs["category"] = self.category.create()
        if "firmware_version" in kwargs and isinstance(kwargs["firmware_version"], str):
            kwargs["firmware_version"] = kwargs["firmware_version"].strip()
        if "firmware_version" in kwargs and (kwargs["firmware_version"] is None or not isinstance(kwargs["firmware_version"], str) or kwargs["firmware_version"].strip() == "" or len(kwargs["firmware_version"]) > 10):
            kwargs["firmware_version"] = "1.0.0"
        if "state" in kwargs and (kwargs["state"] is None or kwargs["state"] not in DeviceStatus.values):
            kwargs["state"] = DeviceStatus.OFFLINE
        if "last_seen_at" in kwargs and (kwargs["last_seen_at"] is not None and not isinstance(kwargs["last_seen_at"], datetime)):
            kwargs["last_seen_at"] = self.now

        return self.model.objects.create(**kwargs)
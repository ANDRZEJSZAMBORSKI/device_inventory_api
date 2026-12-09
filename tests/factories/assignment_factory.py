from inventory.models import Device, Employee, Assignment
from tests.factories.device_factory import DeviceFactory
from tests.factories.employee_factory import EmployeeFactory
from .base import BaseFactory
from django.utils import timezone as t_zone
from datetime import timedelta, datetime

class AssignmentFactory(BaseFactory):
    
    def __init__(self):
        super().__init__(Assignment)
        self.device = DeviceFactory()
        self.employee = EmployeeFactory()
        
    def create(self, **kwargs):
        self.now = t_zone.now() + timedelta(days=1)
        if "device" not in kwargs or kwargs["device"] is None or not isinstance(kwargs["device"], Device):
            kwargs["device"] = self.device.create()

        while self.model.objects.filter(
                                            device=kwargs["device"],
                                            returned_at__isnull=True,
                                        ).exists():
            kwargs["device"] = self.device.create()
        if "employee" not in kwargs or kwargs["employee"] is None or not isinstance(kwargs["employee"], Employee):
            kwargs["employee"] = self.employee.create()
        if "assigned_by" not in kwargs or kwargs["assigned_by"] is None or not isinstance(kwargs["assigned_by"], Employee):
            kwargs["assigned_by"] = self.employee.create()
        if "returned_by" in kwargs and kwargs["returned_by"] is not None and not isinstance(kwargs["returned_by"], Employee):
            kwargs["returned_by"] = self.employee.create()
        kwargs.setdefault("returned_by", None)
        
        if "returned_by" in kwargs and kwargs["returned_by"] is not None:
            if (
                "returned_at" not in kwargs
                or kwargs["returned_at"] is None
                or not isinstance(kwargs["returned_at"], datetime)
            ):
                kwargs["returned_at"] = self.now
            else:
                if t_zone.is_naive(kwargs["returned_at"]):
                    kwargs["returned_at"] = t_zone.make_aware(kwargs["returned_at"])

                if kwargs["returned_at"] < t_zone.now() + timedelta(seconds=60):
                    kwargs["returned_at"] = self.now
        
        if kwargs["returned_by"] is None:
            kwargs["returned_at"] = None
    
        if "notes" in kwargs and (kwargs["notes"] is None or not isinstance(kwargs["notes"], str) or kwargs["notes"].strip() == "" or len(kwargs["notes"]) > 1000):
            kwargs["notes"] = ""
        kwargs.setdefault("notes", "")

        return self.model.objects.create(**kwargs)
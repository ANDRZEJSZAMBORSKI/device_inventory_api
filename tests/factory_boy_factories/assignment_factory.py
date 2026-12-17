from inventory.models import Device, Employee, Assignment
from tests.factory_boy_factories.device_factory import DeviceFactory
from tests.factory_boy_factories.employee_factory import EmployeeFactory
from tests.factory_boy_factories import FactoryBoyBaseFactory
from django.utils import timezone as t_zone
from datetime import timedelta, datetime
from django.db import IntegrityError, transaction

class AssignmentFactory(FactoryBoyBaseFactory):

    class Meta:
        model = Assignment
    
    @classmethod
    def _prepare_assignment_data(cls, model_class, *args, **kwargs): 
        _now = t_zone.now() + timedelta(days=1)
        if "device" not in kwargs or kwargs["device"] is None or not isinstance(kwargs["device"], Device):
            kwargs["device"] = DeviceFactory.create()

        while model_class.objects.filter(
                                            device=kwargs["device"],
                                            returned_at__isnull=True,
                                        ).exists():
            kwargs["device"] = DeviceFactory.create()
        if "employee" not in kwargs or kwargs["employee"] is None or not isinstance(kwargs["employee"], Employee):
            kwargs["employee"] = EmployeeFactory.create()
        if "assigned_by" not in kwargs or kwargs["assigned_by"] is None or not isinstance(kwargs["assigned_by"], Employee):
            kwargs["assigned_by"] = EmployeeFactory.create()
        if "returned_by" in kwargs and kwargs["returned_by"] is not None and not isinstance(kwargs["returned_by"], Employee):
            kwargs["returned_by"] = EmployeeFactory.create()
        kwargs.setdefault("returned_by", None)
        
        if "returned_by" in kwargs and kwargs["returned_by"] is not None:
            if (
                "returned_at" not in kwargs
                or kwargs["returned_at"] is None
                or not isinstance(kwargs["returned_at"], datetime)
            ):
                kwargs["returned_at"] = _now
            else:
                if t_zone.is_naive(kwargs["returned_at"]):
                    kwargs["returned_at"] = t_zone.make_aware(kwargs["returned_at"])

                if kwargs["returned_at"] < t_zone.now() + timedelta(seconds=60):
                    kwargs["returned_at"] = _now
        
        if kwargs["returned_by"] is None:
            kwargs["returned_at"] = None
    
        if "notes" in kwargs and (kwargs["notes"] is None or not isinstance(kwargs["notes"], str) or kwargs["notes"].strip() == "" or len(kwargs["notes"]) > 1000):
            kwargs["notes"] = ""
        kwargs.setdefault("notes", "")

        return {**kwargs}    
    
    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs_ = cls._prepare_assignment_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_assignment_data(model_class, *args, **kwargs)

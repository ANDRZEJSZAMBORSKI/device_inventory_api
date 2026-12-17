from inventory.models import Device, Employee, Maintenance, MaintenanceType, MaintenanceStatus
from tests.factory_boy_factories.device_factory import DeviceFactory
from tests.factory_boy_factories.employee_factory import EmployeeFactory
from tests.factory_boy_factories import FactoryBoyBaseFactory
from django.utils import timezone as t_zone
from datetime import timedelta, datetime
from django.db import IntegrityError, transaction

class MaintenanceFactory(FactoryBoyBaseFactory):

    class Meta:
        model = Maintenance
    
    @classmethod
    def _prepare_maintenance_data(cls, model_class, *args, **kwargs):
        now = t_zone.now() + timedelta(days=1)
        end = t_zone.now() + timedelta(days=2)
        if "device" not in kwargs or kwargs["device"] is None or not isinstance(kwargs["device"], Device):
            kwargs["device"] = DeviceFactory.create()
        if "reported_by" not in kwargs or kwargs["reported_by"] is None or not isinstance(kwargs["reported_by"], Employee):
            kwargs["reported_by"] = EmployeeFactory.create()
        if "assigned_to" not in kwargs or kwargs["assigned_to"] is None or not isinstance(kwargs["assigned_to"], Employee):
            kwargs["assigned_to"] = EmployeeFactory.create()
        if "maintenance_type" not in kwargs or kwargs["maintenance_type"] is None or kwargs["maintenance_type"] not in MaintenanceType.values:
            kwargs["maintenance_type"] = MaintenanceType.DIAGNOSTICS                     
        if "status" not in kwargs or kwargs["status"] is None or kwargs["status"] not in MaintenanceStatus.values:
            kwargs["status"] = MaintenanceStatus.PENDING
        if kwargs["status"] in (
            MaintenanceStatus.IN_PROGRESS, 
            MaintenanceStatus.COMPLETED, 
            MaintenanceStatus.CANCELLED, 
            MaintenanceStatus.FAILED
            ):
            if kwargs["status"] == MaintenanceStatus.CANCELLED:
                if "started_at" not in kwargs or kwargs["started_at"] is None:
                    kwargs["started_at"] = None
                elif not isinstance(kwargs["started_at"], datetime):
                    kwargs["started_at"] = now
                else:
                    if t_zone.is_naive(kwargs["started_at"]):
                        kwargs["started_at"] = t_zone.make_aware(kwargs["started_at"])

                   

            elif (
                "started_at" not in kwargs
                or kwargs["started_at"] is None
                or not isinstance(kwargs["started_at"], datetime)
            ):
                kwargs["started_at"] = now
            else:
                if t_zone.is_naive(kwargs["started_at"]):
                    kwargs["started_at"] = t_zone.make_aware(kwargs["started_at"])

                
        else:
            kwargs["started_at"] = None
        
        if kwargs["status"] not in (MaintenanceStatus.PENDING, MaintenanceStatus.IN_PROGRESS):
             
            if (
                "completed_at" not in kwargs
                or kwargs["completed_at"] is None
                or not isinstance(kwargs["completed_at"], datetime)
            ):
                if kwargs["started_at"] is not None:
                    kwargs["completed_at"] = max(
                                                    end,
                                                    kwargs["started_at"] + timedelta(seconds=60),
                                                )
                else:
                    kwargs["completed_at"] = end
            else:
                if t_zone.is_naive(kwargs["completed_at"]):
                    kwargs["completed_at"] = t_zone.make_aware(kwargs["completed_at"])

                if kwargs["started_at"] is not None and kwargs["completed_at"] < kwargs["started_at"]:
                    kwargs["completed_at"] = max(
                                                    end,
                                                    kwargs["started_at"] + timedelta(seconds=60),
                                                )
        else:
            kwargs["completed_at"] = None
        if "description" in kwargs and isinstance(kwargs["description"], str):
            kwargs["description"] = kwargs["description"].strip()
        if ("description" not in kwargs or 
                        kwargs["description"] is None or 
                         not isinstance(kwargs["description"], str)  
                         or len(kwargs["description"]) > 1000):
                        kwargs["description"] = ""
        
        if "resolution" in kwargs and isinstance(kwargs["resolution"], str):
            kwargs["resolution"] = kwargs["resolution"].strip()
        if kwargs["status"] in (MaintenanceStatus.COMPLETED,
                                MaintenanceStatus.CANCELLED,
                                MaintenanceStatus.FAILED):
            if ("resolution" not in kwargs or 
                            kwargs["resolution"] is None or 
                            not isinstance(kwargs["resolution"], str)  
                            or len(kwargs["resolution"]) > 1000
                            or (kwargs["resolution"] == "" and kwargs["status"] != MaintenanceStatus.CANCELLED)):
                            kwargs["resolution"] = "Resolution"
        else:
            kwargs["resolution"] = ""        
        return {**kwargs}    
    
    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs_ = cls._prepare_maintenance_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_maintenance_data(model_class, *args, **kwargs)

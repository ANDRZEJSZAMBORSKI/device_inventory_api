from inventory.models import Employee, EmployeeHistoryEventType, EmployeeHistory
from tests.factory_boy_factories.employee_factory import EmployeeFactory
from tests.factory_boy_factories import FactoryBoyBaseFactory
from django.db import IntegrityError, transaction

class EmployeeHistoryFactory(FactoryBoyBaseFactory):
    
    class Meta:
        model = EmployeeHistory

    @classmethod
    def _prepare_employeehistory_data(cls, model_class, *args, **kwargs):
        if "employee" not in kwargs or kwargs["employee"] is None or not isinstance(kwargs["employee"], Employee):
            kwargs["employee"] = EmployeeFactory.create()
        if "actor" not in kwargs or kwargs["actor"] is None or not isinstance(kwargs["actor"], Employee):
            kwargs["actor"] = EmployeeFactory.create()
        if "event_type" not in kwargs or kwargs["event_type"] is None or kwargs["event_type"] not in EmployeeHistoryEventType.values:
            kwargs["event_type"] = EmployeeHistoryEventType.CREATED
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
        kwargs_ = cls._prepare_employeehistory_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_employeehistory_data(model_class, *args, **kwargs)

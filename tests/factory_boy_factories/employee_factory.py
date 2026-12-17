from inventory.models import Employee, Department, Office
from tests.factory_boy_factories import FactoryBoyBaseFactory 
from django.db.models.functions import Cast, Substr
from django.db.models import IntegerField
import re
from django.db.models.functions import Lower, Trim
from tests.factory_boy_factories import DepartmentFactory as DepartmentFactoryBoy
from tests.factory_boy_factories import OfficeFactory as OfficeFactoryBoy
from django.db import IntegrityError, transaction
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

class EmployeeFactory(FactoryBoyBaseFactory):
    _EMPLOYEE_CODE_PATTERN = r"(?i)^EMPLOYEE-[0-9]+$"
    class Meta:
        model = Employee

    @classmethod
    def _is_valid_email(cls, value):
        if not isinstance(value, str):
            return False

        if not value.strip() or len(value.strip()) > 254:
            return False

        try:
            validate_email(value.strip())
        except ValidationError:
            return False

        return True

    @classmethod
    def _get_last_employee_number(cls, model_class):
        last_employee = (
                                model_class.objects
                                .filter(employee_id__regex=cls._EMPLOYEE_CODE_PATTERN)
                                .annotate(
                                employee_number=Cast(Substr("employee_id", 10), IntegerField())
                                                        )
                                                        .order_by("-employee_number")
                                                        .first()
                                                    )  
        return last_employee.employee_number if last_employee else 0  

    @classmethod
    def _prepare_employee_data(cls, model_class, *args, **kwargs):
                            
        _counter = cls._get_last_employee_number(model_class)

        if "employee_id" in kwargs and kwargs["employee_id"] is not None and isinstance(kwargs["employee_id"], str) and re.fullmatch(cls._EMPLOYEE_CODE_PATTERN, kwargs["employee_id"].strip()):
            kwargs["employee_id"] = kwargs["employee_id"].strip()
            _counter = max(
                                    _counter,
                                    int(kwargs["employee_id"].split("-")[1])
                                )
            while model_class.objects.annotate(normalized_code=Lower(Trim("employee_id"))).filter(
                                                    normalized_code=kwargs["employee_id"].lower().strip()
                                                ).exists(): 
                _counter += 1 
                kwargs["employee_id"] = f"EMPLOYEE-{_counter}"
        email_exists = False
        if "email" in kwargs and kwargs["email"] is not None and isinstance(kwargs["email"], str):
            email_exists = model_class.objects.annotate(normalized_code=Lower(Trim("email"))).filter(
                                                    normalized_code=kwargs["email"].lower().strip()
                                                ).exists()            
            
        exists = False  
        if "employee_id" in kwargs and kwargs["employee_id"] is not None and isinstance(kwargs["employee_id"], str):
            exists = model_class.objects.annotate(normalized_code=Lower(Trim("employee_id"))).filter(
                                                    normalized_code=kwargs["employee_id"].lower().strip()
                                                ).exists()
        if exists or "employee_id" not in kwargs or kwargs["employee_id"] is None or not isinstance(kwargs["employee_id"], str) or kwargs["employee_id"].strip() == "" or len(kwargs["employee_id"].strip()) > 20:
            _counter += 1
            part = f"EMPLOYEE-{_counter}"
            while model_class.objects.annotate(normalized_code=Lower(Trim("employee_id"))).filter(
                                                                normalized_code=part.lower().strip()
                                                                        ).exists():
                _counter += 1
                part = f"EMPLOYEE-{_counter}"

            kwargs["employee_id"] = part

            kwargs.setdefault("first_name", f"Employee {_counter}")
            kwargs.setdefault("last_name", f"Employee {_counter}")
            
            if "email" not in kwargs:
                part = 'employee_'
                while model_class.objects.annotate(normalized_code=Lower(Trim("email"))).filter(
                                                    normalized_code=f"{part}{_counter}@org.org"
                                                ).exists():
                    part += '_'
                kwargs["email"] = f"{part}{_counter}@org.org"
           
            kwargs.setdefault("job_title", f"Job title {_counter}")
            
            kwargs.setdefault("is_active", True)
                        
        if "first_name" not in kwargs or kwargs["first_name"] is None or not isinstance(kwargs["first_name"], str) or kwargs["first_name"].strip() == "" or len(kwargs["first_name"].strip()) > 100:
            kwargs["first_name"] = f'Employee {kwargs["employee_id"]}'
        if "last_name" not in kwargs or kwargs["last_name"] is None or not isinstance(kwargs["last_name"], str) or kwargs["last_name"].strip() == "" or len(kwargs["last_name"].strip()) > 100:
            kwargs["last_name"] = f'Employee {kwargs["employee_id"]}'
        
        if email_exists or "email" not in kwargs or kwargs["email"] is None or not isinstance(kwargs["email"], str) or kwargs["email"].strip() == "" or len(kwargs["email"].strip()) > 254 or not cls._is_valid_email(kwargs["email"].strip()):
            
            part = 'employee_'
            while model_class.objects.annotate(normalized_code=Lower(Trim("email"))).filter(
                                                    normalized_code=f'{part}{kwargs["employee_id"]}@org.org'
                                                ).exists():
                part += '_'
            kwargs["email"] = f'{part}{kwargs["employee_id"]}@org.org'
        
        if "department" not in kwargs or kwargs["department"] is None or not isinstance(kwargs["department"], Department):
            kwargs["department"] = DepartmentFactoryBoy.create()
        if "job_title" not in kwargs or kwargs["job_title"] is None or not isinstance(kwargs["job_title"], str) or kwargs["job_title"].strip() == "" or len(kwargs["job_title"].strip()) > 100:
            kwargs["job_title"] = f'Job title {kwargs["employee_id"]}'
        if "office" not in kwargs or kwargs["office"] is None or not isinstance(kwargs["office"], Office):
            kwargs["office"] = OfficeFactoryBoy.create()
        if "is_active" not in kwargs or kwargs["is_active"] is None or not isinstance(kwargs["is_active"], bool):
            kwargs["is_active"] = True

        return {**kwargs}       

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs_ = cls._prepare_employee_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_employee_data(model_class, *args, **kwargs)
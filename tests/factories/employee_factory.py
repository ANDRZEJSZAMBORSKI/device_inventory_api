from inventory.models import Employee, Department, Office
from .base import BaseFactory
from django.db.models.functions import Cast, Substr
from django.db.models import IntegerField
import re
from django.db.models.functions import Lower, Trim
from tests.factories.department_factory import DepartmentFactory
from tests.factories.office_factory import OfficeFactory

class EmployeeFactory(BaseFactory):
    EMPLOYEE_CODE_PATTERN = r"(?i)^EMPLOYEE-[0-9]+$"

    def __init__(self, department_factory=None, office_factory=None):
        super().__init__(Employee)
        self.department = department_factory or DepartmentFactory()
        self.office = office_factory or OfficeFactory() 
        last_employee = (
                        self.model.objects
                        .filter(employee_id__regex=self.EMPLOYEE_CODE_PATTERN)
                        .annotate(
                        employee_number=Cast(Substr("employee_id", 10), IntegerField())
                                                )
                                                .order_by("-employee_number")
                                                .first()
                                            ) 
        number = last_employee.employee_number if last_employee else 0 
                            
        self._counter = number 

    def create(self, **kwargs):

        last_employee = (
                        self.model.objects
                        .filter(employee_id__regex=self.EMPLOYEE_CODE_PATTERN)
                        .annotate(
                        employee_number=Cast(Substr("employee_id", 10), IntegerField())
                                                )
                                                .order_by("-employee_number")
                                                .first()
                                            ) 
        number = last_employee.employee_number if last_employee else 0
        self._counter = max(
                            self._counter,
                            number
                                        ) 
        if "employee_id" in kwargs and kwargs["employee_id"] is not None and isinstance(kwargs["employee_id"], str) and re.fullmatch(self.EMPLOYEE_CODE_PATTERN, kwargs["employee_id"].strip()):
            kwargs["employee_id"] = kwargs["employee_id"].strip()
            self._counter = max(
                                    self._counter,
                                    int(kwargs["employee_id"].split("-")[1])
                                )
            while self.model.objects.annotate(normalized_code=Lower(Trim("employee_id"))).filter(
                                                    normalized_code=kwargs["employee_id"].lower().strip()
                                                ).exists(): 
                self._counter += 1 
                kwargs["employee_id"] = f"EMPLOYEE-{self._counter}"
        email_exists = False
        if "email" in kwargs and kwargs["email"] is not None and isinstance(kwargs["email"], str):
            email_exists = self.model.objects.annotate(normalized_code=Lower(Trim("email"))).filter(
                                                    normalized_code=kwargs["email"].lower().strip()
                                                ).exists()            
            
        exists = False  
        if "employee_id" in kwargs and kwargs["employee_id"] is not None and isinstance(kwargs["employee_id"], str):
            exists = self.model.objects.annotate(normalized_code=Lower(Trim("employee_id"))).filter(
                                                    normalized_code=kwargs["employee_id"].lower().strip()
                                                ).exists()
        if exists or "employee_id" not in kwargs or kwargs["employee_id"] is None or not isinstance(kwargs["employee_id"], str) or kwargs["employee_id"].strip() == "":
            self._counter += 1
            part = f"EMPLOYEE-{self._counter}"
            while self.model.objects.annotate(normalized_code=Lower(Trim("employee_id"))).filter(
                                                                normalized_code=part.lower().strip()
                                                                        ).exists():
                self._counter += 1
                part = f"EMPLOYEE-{self._counter}"

            kwargs["employee_id"] = part

            kwargs.setdefault("first_name", f"Employee {self._counter}")
            kwargs.setdefault("last_name", f"Employee {self._counter}")
            
            if "email" not in kwargs:
                part = 'employee_'
                while self.model.objects.annotate(normalized_code=Lower(Trim("email"))).filter(
                                                    normalized_code=f"{part}{self._counter}@org.org"
                                                ).exists():
                    part += '_'
                kwargs["email"] = f"{part}{self._counter}@org.org"
           
            kwargs.setdefault("job_title", f"Job title {self._counter}")
            
            kwargs.setdefault("is_active", True)
                        
        if "first_name" not in kwargs or kwargs["first_name"] is None or not isinstance(kwargs["first_name"], str) or kwargs["first_name"].strip() == "":
            kwargs["first_name"] = f'Employee {kwargs["employee_id"]}'
        if "last_name" not in kwargs or kwargs["last_name"] is None or not isinstance(kwargs["last_name"], str) or kwargs["last_name"].strip() == "":
            kwargs["last_name"] = f'Employee {kwargs["employee_id"]}'
        
        if email_exists or "email" not in kwargs or kwargs["email"] is None or not isinstance(kwargs["email"], str) or kwargs["email"].strip() == "":
            
            part = 'employee_'
            while self.model.objects.annotate(normalized_code=Lower(Trim("email"))).filter(
                                                    normalized_code=f'{part}{kwargs["employee_id"]}@org.org'
                                                ).exists():
                part += '_'
            kwargs["email"] = f'{part}{kwargs["employee_id"]}@org.org'
        
        if "department" not in kwargs or kwargs["department"] is None or not isinstance(kwargs["department"], Department):
            kwargs["department"] = self.department.create()
        if "job_title" not in kwargs or kwargs["job_title"] is None or not isinstance(kwargs["job_title"], str) or kwargs["job_title"].strip() == "":
            kwargs["job_title"] = f'Job title {kwargs["employee_id"]}'
        if "office" not in kwargs or kwargs["office"] is None or not isinstance(kwargs["office"], Office):
            kwargs["office"] = self.office.create()
        if "is_active" not in kwargs or kwargs["is_active"] is None or not isinstance(kwargs["is_active"], bool):
            kwargs["is_active"] = True

        return self.model.objects.create(**kwargs)
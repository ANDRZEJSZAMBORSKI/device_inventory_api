from inventory.models import Department
from .base import BaseFactory
from django.db.models.functions import Cast, Substr
from django.db.models import IntegerField
import re
from django.db.models.functions import Lower, Trim

class DepartmentFactory(BaseFactory):
    DEPARTMENT_CODE_PATTERN = r"(?i)^DEPARTMENT-[0-9]+$"
    def __init__(self):
        super().__init__(Department)
        last_department = (
                        self.model.objects
                        .filter(code__regex=self.DEPARTMENT_CODE_PATTERN)
                        .annotate(
                        department_number=Cast(Substr("code", 12), IntegerField())
                                                )
                                                .order_by("-department_number")
                                                .first()
                                            ) 
        number = last_department.department_number if last_department else 0 
                            
        self._counter = number 

    def create(self, **kwargs):
        if "code" in kwargs and kwargs["code"] is not None and isinstance(kwargs["code"], str) and re.fullmatch(self.DEPARTMENT_CODE_PATTERN, kwargs["code"].strip()):
            kwargs["code"] = kwargs["code"].strip()
            self._counter = max(
                                    self._counter,
                                    int(kwargs["code"].split("-")[1])
                                )
            while self.model.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=kwargs["code"].lower().strip()
                                                ).exists(): 
                self._counter += 1 
                kwargs["code"] = f"DEPARTMENT-{self._counter}"
            
            
        exists = False  
        if "code" in kwargs and kwargs["code"] is not None and isinstance(kwargs["code"], str):
            exists = self.model.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=kwargs["code"].lower().strip()
                                                ).exists()
        if exists or "code" not in kwargs or kwargs["code"] is None or not isinstance(kwargs["code"], str) or kwargs["code"].strip() == "":
            self._counter += 1
            part = f"DEPARTMENT-{self._counter}"
            while self.model.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=part.lower().strip()
                                                            ).exists():
                self._counter += 1
                part = f"DEPARTMENT-{self._counter}"
            kwargs["code"] = part
            kwargs.setdefault("name", f"Department {self._counter}")
 
        if "name" not in kwargs or kwargs["name"] is None or not isinstance(kwargs["name"], str) or kwargs["name"].strip() == "":
            kwargs["name"] = f'Department {kwargs["code"]}'
        if "is_active" not in kwargs or kwargs["is_active"] is None or not isinstance(kwargs["is_active"], bool):
            kwargs["is_active"] = True

        return self.model.objects.create(**kwargs)
from inventory.models import Office
from .base import BaseFactory
from django.db.models.functions import Cast, Substr
from django.db.models import IntegerField
import re
from django.db.models.functions import Lower, Trim

class OfficeFactory(BaseFactory):
    OFFICE_CODE_PATTERN = r"(?i)^OFFICE-[0-9]+$"
    def __init__(self):
        super().__init__(Office)
        last_office = (
                        self.model.objects
                        .filter(code__regex=self.OFFICE_CODE_PATTERN)
                        .annotate(
                        office_number=Cast(Substr("code", 8), IntegerField())
                                                )
                                                .order_by("-office_number")
                                                .first()
                                            ) 
        number = last_office.office_number if last_office else 0 
                            
        self._counter = number 

    def create(self, **kwargs):
        if "code" in kwargs and kwargs["code"] is not None and isinstance(kwargs["code"], str) and re.fullmatch(self.OFFICE_CODE_PATTERN, kwargs["code"].strip()):
            kwargs["code"] = kwargs["code"].strip()
            self._counter = max(
                                    self._counter,
                                    int(kwargs["code"].split("-")[1])
                                )
            while self.model.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=kwargs["code"].lower().strip()
                                                ).exists(): 
                self._counter += 1 
                kwargs["code"] = f"OFFICE-{self._counter}"
            
            
        exists = False  
        if "code" in kwargs and kwargs["code"] is not None and isinstance(kwargs["code"], str):
            exists = self.model.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=kwargs["code"].lower().strip()
                                                ).exists()
        if exists or "code" not in kwargs or kwargs["code"] is None or not isinstance(kwargs["code"], str) or kwargs["code"].strip() == "":
            self._counter += 1
            part = f"OFFICE-{self._counter}"
            while self.model.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=part.lower().strip()
                                                            ).exists():
                self._counter += 1
                part = f"OFFICE-{self._counter}"
            kwargs["code"] = part
            kwargs.setdefault("name", f"Office {self._counter}")
            kwargs.setdefault("address", f"Test address {self._counter}")
        if "name" not in kwargs or kwargs["name"] is None or not isinstance(kwargs["name"], str) or kwargs["name"].strip() == "":
            kwargs["name"] = f'Office {kwargs["code"]}'
        if "address" not in kwargs or kwargs["address"] is None or not isinstance(kwargs["address"], str) or kwargs["address"].strip() == "":
            kwargs["address"] = f'Test address {kwargs["code"]}'
        if "city" not in kwargs or kwargs["city"] is None or not isinstance(kwargs["city"], str) or kwargs["city"].strip() == "":
            kwargs["city"] = "Warsaw"
        if "country" not in kwargs or kwargs["country"] is None or not isinstance(kwargs["country"], str) or kwargs["country"].strip() == "":
            kwargs["country"] = "Poland"
        if "is_active" not in kwargs or kwargs["is_active"] is None or not isinstance(kwargs["is_active"], bool):
            kwargs["is_active"] = True

        return self.model.objects.create(**kwargs)
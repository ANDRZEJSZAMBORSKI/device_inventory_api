from inventory.models import Manufacturer
from .base import BaseFactory
from django.db.models.functions import Cast, Substr
from django.db.models import IntegerField
from django.db.models.functions import Lower, Trim
import re

class ManufacturerFactory(BaseFactory):
    MANUFACTURER_NAME_PATTERN = r"(?i)^Manufacturer [0-9]+$"
    def __init__(self):
        super().__init__(Manufacturer)
        last_manufacturer = (
                        self.model.objects
                        .filter(name__regex=self.MANUFACTURER_NAME_PATTERN)
                        .annotate(
                        manufacturer_number=Cast(Substr("name", 13), IntegerField())
                                                )
                                                .order_by("-manufacturer_number")
                                                .first()
                                            ) 
        number = last_manufacturer.manufacturer_number if last_manufacturer else 0 
                            
        self._counter = number 

    def create(self, **kwargs):
        if "name" in kwargs and kwargs["name"] is not None and isinstance(kwargs["name"], str) and re.fullmatch(self.MANUFACTURER_NAME_PATTERN, kwargs["name"].strip()):
            kwargs["name"] = kwargs["name"].strip()
            self._counter = max(
                                    self._counter,
                                    int(kwargs["name"].split(" ")[1])
                                )
            while self.model.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=kwargs["name"].lower().strip()
                                                ).exists(): 
                self._counter += 1 
                kwargs["name"] = f"Manufacturer {self._counter}"
            
            
        exists = False  
        if "name" in kwargs and kwargs["name"] is not None and isinstance(kwargs["name"], str):
            exists = self.model.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=kwargs["name"].lower().strip()
                                                ).exists()
        if exists or "name" not in kwargs or kwargs["name"] is None or not isinstance(kwargs["name"], str) or kwargs["name"].strip() == "":
            self._counter += 1
            part = f"Manufacturer {self._counter}"
            while self.model.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=part.lower().strip()
                                                            ).exists():
                self._counter += 1
                part = f"Manufacturer {self._counter}"
            kwargs["name"] = part

        if "website" not in kwargs or kwargs["website"] is None or not isinstance(kwargs["website"], str):    
            kwargs["website"] = ""

        return self.model.objects.create(**kwargs)
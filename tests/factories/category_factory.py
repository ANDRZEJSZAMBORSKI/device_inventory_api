from inventory.models import Category
from .base import BaseFactory
from django.db.models.functions import Cast, Substr
from django.db.models import IntegerField
import re
from django.db.models.functions import Lower, Trim

class CategoryFactory(BaseFactory):
    CATEGORY_NAME_PATTERN = r"(?i)^Category [0-9]+$"
    def __init__(self):
        super().__init__(Category)
        last_category = (
                        self.model.objects
                        .filter(name__regex=self.CATEGORY_NAME_PATTERN)
                        .annotate(
                        category_number=Cast(Substr("name", 10), IntegerField())
                                                )
                                                .order_by("-category_number")
                                                .first()
                                            ) 
        number = last_category.category_number if last_category else 0 
                            
        self._counter = number 

    def create(self, **kwargs):

        if "name" in kwargs and kwargs["name"] is not None and isinstance(kwargs["name"], str) and re.fullmatch(self.CATEGORY_NAME_PATTERN, kwargs["name"].strip()):
            kwargs["name"] = kwargs["name"].strip()
            self._counter = max(
                                    self._counter,
                                    int(kwargs["name"].split(" ")[1])
                                )
            while self.model.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=kwargs["name"].lower().strip()
                                                ).exists(): 
                self._counter += 1 
                kwargs["name"] = f"Category {self._counter}"
            
            
        exists = False  
        if "name" in kwargs and kwargs["name"] is not None and isinstance(kwargs["name"], str):
            exists = self.model.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=kwargs["name"].lower().strip()
                                                ).exists()
        if exists or "name" not in kwargs or kwargs["name"] is None or not isinstance(kwargs["name"], str) or kwargs["name"].strip() == "":
            self._counter += 1
            part = f"Category {self._counter}"
            while self.model.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=part.lower().strip()
                                                            ).exists():
                self._counter += 1
                part = f"Category {self._counter}"
            kwargs["name"] = part

        if "description" not in kwargs or kwargs["description"] is None or not isinstance(kwargs["description"], str) or len(kwargs["description"].strip()) > 1000:    
            kwargs["description"] = ""

        return self.model.objects.create(**kwargs)
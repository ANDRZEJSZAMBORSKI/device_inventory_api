import re

from tests.factory_boy_factories import FactoryBoyBaseFactory 
from django.db import IntegrityError, transaction
from django.db.models import IntegerField
from django.db.models.functions import Cast, Lower, Substr, Trim

from inventory.models import Manufacturer

class ManufacturerFactory(FactoryBoyBaseFactory):

    _MANUFACTURER_NAME_PATTERN = r"(?i)^Manufacturer [0-9]+$"
   
    class Meta:
        model = Manufacturer
    
    @classmethod
    def _get_last_manufacturer_number(cls, model_class):
        last_manufacturer = (
                        model_class.objects
                        .filter(name__regex=cls._MANUFACTURER_NAME_PATTERN)
                        .annotate(
                        manufacturer_number=Cast(Substr("name", 13), IntegerField())
                                                )
                                                .order_by("-manufacturer_number")
                                                .first()
                                            ) 
        return last_manufacturer.manufacturer_number if last_manufacturer else 0 

    @classmethod
    def _prepare_manufacturer_data(cls, model_class, *args, **kwargs):
                            
        _counter = cls._get_last_manufacturer_number(model_class)

        if "name" in kwargs and kwargs["name"] is not None and isinstance(kwargs["name"], str) and re.fullmatch(cls._MANUFACTURER_NAME_PATTERN, kwargs["name"].strip()):
            kwargs["name"] = kwargs["name"].strip()
            _counter = max(
                                    _counter,
                                    int(kwargs["name"].split(" ")[1])
                                )
            while model_class.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=kwargs["name"].lower().strip()
                                                ).exists(): 
                _counter += 1 
                kwargs["name"] = f"Manufacturer {_counter}"
            
            
        exists = False  
        if "name" in kwargs and kwargs["name"] is not None and isinstance(kwargs["name"], str):
            exists = model_class.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=kwargs["name"].lower().strip()
                                                ).exists()
        if exists or "name" not in kwargs or kwargs["name"] is None or not isinstance(kwargs["name"], str) or kwargs["name"].strip() == "" or len(kwargs["name"].strip()) > 100:
            _counter += 1
            part = f"Manufacturer {_counter}"
            while model_class.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=part.lower().strip()
                                                            ).exists():
                _counter += 1
                part = f"Manufacturer {_counter}"
            kwargs["name"] = part

        if "website" not in kwargs or kwargs["website"] is None or not isinstance(kwargs["website"], str):    
            kwargs["website"] = ""

        return {**kwargs}       

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs_ = cls._prepare_manufacturer_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_manufacturer_data(model_class, *args, **kwargs)
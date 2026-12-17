from inventory.models import Office
from tests.factory_boy_factories import FactoryBoyBaseFactory
from django.db.models.functions import Cast, Substr
from django.db.models import IntegerField
import re
from django.db.models.functions import Lower, Trim
from django.db import IntegrityError, transaction

class OfficeFactory(FactoryBoyBaseFactory):
    _OFFICE_CODE_PATTERN = r"(?i)^OFFICE-[0-9]+$"
    class Meta:
        model = Office

    @classmethod
    def _get_last_office_number(cls, model_class):
        last_office = (
                                model_class.objects
                                .filter(code__regex=cls._OFFICE_CODE_PATTERN)
                                .annotate(
                                office_number=Cast(Substr("code", 8), IntegerField())
                                                        )
                                                        .order_by("-office_number")
                                                        .first()
                                                    ) 
        return last_office.office_number if last_office else 0  

    @classmethod
    def _prepare_office_data(cls, model_class, *args, **kwargs):
                            
        _counter = cls._get_last_office_number(model_class)

        if "code" in kwargs and kwargs["code"] is not None and isinstance(kwargs["code"], str) and re.fullmatch(cls._OFFICE_CODE_PATTERN, kwargs["code"].strip()):
            kwargs["code"] = kwargs["code"].strip()
            _counter = max(
                                    _counter,
                                    int(kwargs["code"].split("-")[1])
                                )
            while model_class.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=kwargs["code"].lower().strip()
                                                ).exists(): 
                _counter += 1 
                kwargs["code"] = f"OFFICE-{_counter}"
            
            
        exists = False  
        if "code" in kwargs and kwargs["code"] is not None and isinstance(kwargs["code"], str):
            exists = model_class.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=kwargs["code"].lower().strip()
                                                ).exists()
        if exists or "code" not in kwargs or kwargs["code"] is None or not isinstance(kwargs["code"], str) or kwargs["code"].strip() == "" or len(kwargs["code"].strip()) > 20:
            _counter += 1
            part = f"OFFICE-{_counter}"
            while model_class.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=part.lower().strip()
                                                            ).exists():
                _counter += 1
                part = f"OFFICE-{_counter}"
            kwargs["code"] = part
            kwargs.setdefault("name", f"Office {_counter}")
            kwargs.setdefault("address", f"Test address {_counter}")
        if "name" not in kwargs or kwargs["name"] is None or not isinstance(kwargs["name"], str) or kwargs["name"].strip() == "" or len(kwargs["name"].strip()) > 100:
            kwargs["name"] = f'Office {kwargs["code"]}'
        if "address" not in kwargs or kwargs["address"] is None or not isinstance(kwargs["address"], str) or kwargs["address"].strip() == "" or len(kwargs["address"].strip()) > 255:
            kwargs["address"] = f'Test address {kwargs["code"]}'
        if "city" not in kwargs or kwargs["city"] is None or not isinstance(kwargs["city"], str) or kwargs["city"].strip() == "" or len(kwargs["city"].strip()) > 100:
            kwargs["city"] = "Warsaw"
        if "country" not in kwargs or kwargs["country"] is None or not isinstance(kwargs["country"], str) or kwargs["country"].strip() == "" or len(kwargs["country"].strip()) > 100:
            kwargs["country"] = "Poland"
        if "is_active" not in kwargs or kwargs["is_active"] is None or not isinstance(kwargs["is_active"], bool):
            kwargs["is_active"] = True

        return {**kwargs}       

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs_ = cls._prepare_office_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_office_data(model_class, *args, **kwargs)


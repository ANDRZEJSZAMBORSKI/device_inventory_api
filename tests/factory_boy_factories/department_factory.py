from inventory.models import Department
from tests.factory_boy_factories import FactoryBoyBaseFactory
from django.db.models.functions import Cast, Substr
from django.db.models import IntegerField
import re
from django.db.models.functions import Lower, Trim
from django.db import IntegrityError, transaction

class DepartmentFactory(FactoryBoyBaseFactory):
    _DEPARTMENT_CODE_PATTERN = r"(?i)^DEPARTMENT-[0-9]+$"
    class Meta:
        model = Department

    @classmethod
    def _get_last_department_number(cls, model_class):
        last_department = (
                        model_class.objects
                        .filter(code__regex=cls._DEPARTMENT_CODE_PATTERN)
                        .annotate(
                        department_number=Cast(Substr("code", 12), IntegerField())
                                                )
                                                .order_by("-department_number")
                                                .first()
                                            ) 
        return last_department.department_number if last_department else 0  

    @classmethod
    def _prepare_department_data(cls, model_class, *args, **kwargs):
                            
        _counter = cls._get_last_department_number(model_class)

        if "code" in kwargs and kwargs["code"] is not None and isinstance(kwargs["code"], str) and re.fullmatch(cls._DEPARTMENT_CODE_PATTERN, kwargs["code"].strip()):
            kwargs["code"] = kwargs["code"].strip()
            _counter = max(
                                    _counter,
                                    int(kwargs["code"].split("-")[1])
                                )
            while model_class.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=kwargs["code"].lower().strip()
                                                ).exists(): 
                _counter += 1 
                kwargs["code"] = f"DEPARTMENT-{_counter}"
            
            
        exists = False  
        if "code" in kwargs and kwargs["code"] is not None and isinstance(kwargs["code"], str):
            exists = model_class.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=kwargs["code"].lower().strip()
                                                ).exists()
        if exists or "code" not in kwargs or kwargs["code"] is None or not isinstance(kwargs["code"], str) or kwargs["code"].strip() == "" or len(kwargs["code"].strip()) > 20:
            _counter += 1
            part = f"DEPARTMENT-{_counter}"
            while model_class.objects.annotate(normalized_code=Lower(Trim("code"))).filter(
                                                    normalized_code=part.lower().strip()
                                                            ).exists():
                _counter += 1
                part = f"DEPARTMENT-{_counter}"
            kwargs["code"] = part
            kwargs.setdefault("name", f"Department {_counter}")
 
        if "name" not in kwargs or kwargs["name"] is None or not isinstance(kwargs["name"], str) or kwargs["name"].strip() == "" or len(kwargs["name"].strip()) > 100:
            kwargs["name"] = f'Department {kwargs["code"]}'
        if "is_active" not in kwargs or kwargs["is_active"] is None or not isinstance(kwargs["is_active"], bool):
            kwargs["is_active"] = True

        return {**kwargs}       

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs_ = cls._prepare_department_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_department_data(model_class, *args, **kwargs)


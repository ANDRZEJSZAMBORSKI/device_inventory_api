import re

from tests.factory_boy_factories import FactoryBoyBaseFactory
from django.db import IntegrityError, transaction
from django.db.models import IntegerField
from django.db.models.functions import Cast, Lower, Substr, Trim

from inventory.models import Category

class CategoryFactory(FactoryBoyBaseFactory):

    _CATEGORY_NAME_PATTERN = r"(?i)^Category [0-9]+$"
   
    class Meta:
        model = Category
    
    @classmethod
    def _get_last_category_number(cls, model_class):
        last_category = (
                                model_class.objects
                                .filter(name__regex=cls._CATEGORY_NAME_PATTERN)
                                .annotate(
                                category_number=Cast(Substr("name", 10), IntegerField())
                                                        )
                                                        .order_by("-category_number")
                                                        .first()
                                                    ) 
        return last_category.category_number if last_category else 0 

    @classmethod
    def _prepare_category_data(cls, model_class, *args, **kwargs):
                            
        _counter = cls._get_last_category_number(model_class)

        if "name" in kwargs and kwargs["name"] is not None and isinstance(kwargs["name"], str) and re.fullmatch(cls._CATEGORY_NAME_PATTERN, kwargs["name"].strip()):
            kwargs["name"] = kwargs["name"].strip()
            _counter = max(
                                    _counter,
                                    int(kwargs["name"].split(" ")[1])
                                )
            while model_class.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=kwargs["name"].lower().strip()
                                                ).exists(): 
                _counter += 1 
                kwargs["name"] = f"Category {_counter}"
            
            
        exists = False  
        if "name" in kwargs and kwargs["name"] is not None and isinstance(kwargs["name"], str):
            exists = model_class.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=kwargs["name"].lower().strip()
                                                ).exists()
        if exists or "name" not in kwargs or kwargs["name"] is None or not isinstance(kwargs["name"], str) or kwargs["name"].strip() == "" or len(kwargs["name"].strip()) > 100:
            _counter += 1
            part = f"Category {_counter}"
            while model_class.objects.annotate(normalized_code=Lower(Trim("name"))).filter(
                                                    normalized_code=part.lower().strip()
                                                            ).exists():
                _counter += 1
                part = f"Category {_counter}"
            kwargs["name"] = part

        if "description" not in kwargs or kwargs["description"] is None or not isinstance(kwargs["description"], str) or len(kwargs["description"].strip()) > 1000:    
            kwargs["description"] = ""

        return {**kwargs}       

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs_ = cls._prepare_category_data(model_class, *args, **kwargs)
        while True:
            try:
                with transaction.atomic():
                    return model_class.objects.create(**kwargs_)
            except IntegrityError:
                kwargs_ = cls._prepare_category_data(model_class, *args, **kwargs)

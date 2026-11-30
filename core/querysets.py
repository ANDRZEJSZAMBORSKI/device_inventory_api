from django.db import models
from core.normalization import normalize_text_re
from django.db.models import Expression
from core.sql_normalization import NormalizeText
from django.core.exceptions import FieldDoesNotExist

class NormalizedQuerySet(models.QuerySet):

    def update(self, **kwargs):
        for field_name, value in kwargs.items():
            try:
                field = self.model._meta.get_field(field_name)
            except FieldDoesNotExist:
                continue

            if isinstance(field, (models.CharField, models.TextField)):
                if isinstance(value, Expression) or hasattr(value, "resolve_expression"):
                    normalize = NormalizeText()
                    normalize.set_source_expressions([value,])
                    #kwargs[field_name] = normalize.resolve_expression(self.query)
                    kwargs[field_name] = normalize
                    
                else:

                    kwargs[field_name] = normalize_text_re(value)
            

        return super().update(**kwargs)
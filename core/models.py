from django.db import models
from core.normalization import normalize_text_re
from core.managers import NormalizedManager


class BaseModel(models.Model):
    objects = NormalizedManager()

    def save(self, *args, **kwargs):
        for field in self._meta.concrete_fields:
            if isinstance(field, (models.CharField, models.TextField)):
                value = getattr(self, field.attname)
                setattr(self, field.attname, normalize_text_re(value))

        super().save(*args, **kwargs)

    def full_clean(self, *args, **kwargs):
        for field in self._meta.concrete_fields:
            if isinstance(field, (models.CharField, models.TextField)):
                value = getattr(self, field.attname)
                setattr(self, field.attname, normalize_text_re(value))

        super().full_clean(*args, **kwargs)

    class Meta:
        abstract = True
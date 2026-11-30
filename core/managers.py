from django.db import models

from core.querysets import NormalizedQuerySet


class NormalizedManager(models.Manager):

    def get_queryset(self):
        return NormalizedQuerySet(self.model, using=self._db)
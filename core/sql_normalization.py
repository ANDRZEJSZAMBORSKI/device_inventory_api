from django.db import connection
from django.db import models
from django.db.models import Func

class NormalizeText(Func):
    function = "normalize_text"
    output_field = models.TextField()
    
from django.db.backends.signals import connection_created
from django.db import connection
from core.normalization import normalize_text_re

def register_sqlite_functions(sender, connection, **kwargs):
    if connection.vendor != "sqlite":
        return
    sqlite_connection = connection.connection
    sqlite_connection.create_function(
                                            "normalize_text",
                                            1,
                                            normalize_text_re,
                                            deterministic=True,
                                        )
    

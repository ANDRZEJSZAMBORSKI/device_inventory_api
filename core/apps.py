from django.apps import AppConfig
from django.db.backends.signals import connection_created
from django.db.models.signals import post_migrate

class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        from core.sqlite_functions import register_sqlite_functions
        from core.sqlite_triggers import create_normalization_triggers_after_migrate

        connection_created.connect(
                                    register_sqlite_functions,
                                    dispatch_uid="core.register_sqlite_functions",
                                    )
        post_migrate.connect(
                                create_normalization_triggers_after_migrate,
                                dispatch_uid="core.create_normalization_triggers_after_migrate",
                            )
        return super().ready()
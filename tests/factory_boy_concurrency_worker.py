
import os
import traceback


def create_competing_manufacturer(
    db_settings,
    settings_module,
    barrier,
    result_queue,
):
    try:
        os.environ["DJANGO_SETTINGS_MODULE"] = settings_module
        from django.conf import settings
        settings.DATABASES["default"] = db_settings
        import django
        django.setup()

        
        from django.db import connections

        # Connect the worker to the same test database.
        
        connections.databases["default"] = db_settings
        connections.close_all()

        
        from tests.factory_boy_factories import ManufacturerFactory

        original_prepare = (
            ManufacturerFactory._prepare_manufacturer_data
        )

        first_call = True

        def synchronized_prepare(
            cls,
            model_class,
            *args,
            **kwargs,
        ):
            nonlocal first_call

            prepared = original_prepare(
                model_class,
                *args,
                **kwargs,
            )

            if first_call:
                first_call = False

                # All workers must finish preparation
                # before any worker attempts insertion.
                barrier.wait(timeout=30)

            return prepared

        ManufacturerFactory._prepare_manufacturer_data = classmethod(
            synchronized_prepare
        )

        manufacturer = ManufacturerFactory.create(
            name="Lenovo",
        )

        result_queue.put(
            ("success", manufacturer.pk, manufacturer.name)
        )

    except BaseException:
        result_queue.put(
            ("error", traceback.format_exc())
        )

    finally:
        try:
            from django.db import connections
            connections.close_all()
        except Exception:
            pass

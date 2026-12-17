import importlib
import os
import traceback
import multiprocessing
import time
from django.db import connection
from django.db.models.query import QuerySet
from unittest.mock import patch
from enum import Enum

_ENUM_MARKER = "__worker_enum__"


def _encode_worker_value(value):
    if isinstance(value, Enum):
        return {
            _ENUM_MARKER: (
                type(value).__module__,
                type(value).__qualname__,
                value.name,
            )
        }

    if isinstance(value, dict):
        return {
            key: _encode_worker_value(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            _encode_worker_value(item)
            for item in value
        ]

    if isinstance(value, tuple):
        return tuple(
            _encode_worker_value(item)
            for item in value
        )

    return value


def _decode_worker_value(value):
    if isinstance(value, dict) and set(value) == {_ENUM_MARKER}:
        module_name, class_name, member_name = value[_ENUM_MARKER]

        enum_class = importlib.import_module(module_name)

        for part in class_name.split("."):
            enum_class = getattr(enum_class, part)

        return enum_class[member_name]

    if isinstance(value, dict):
        return {
            key: _decode_worker_value(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            _decode_worker_value(item)
            for item in value
        ]

    if isinstance(value, tuple):
        return tuple(
            _decode_worker_value(item)
            for item in value
        )

    return value

def create_competing_module(
    factory_module,
    factory_class_name,
    model_module,
    model_class_name,
    field_name,
    value,
    db_settings,
    settings_module,
    barrier,
    result_queue,
):
    original_prepare_name = None
    original_prepare = None
    modelfactory = None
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

        factory_module_object = importlib.import_module(factory_module)
        modelfactory = getattr(
            factory_module_object,
            factory_class_name,
        )

        model_module_object = importlib.import_module(model_module)
        model = getattr(
            model_module_object,
            model_class_name,
        )


        original_prepare_name = "_prepare_" + model.__name__.lower() + "_data"
        original_prepare_descriptor = vars(modelfactory)[
                                                            original_prepare_name
                                                        ]
        original_prepare = getattr(
                                    modelfactory,
                                    original_prepare_name,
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

        setattr(
                    modelfactory,
                    original_prepare_name,
                    classmethod(synchronized_prepare),
                )

        modelobject = modelfactory.create(
            **{field_name: value}
        )

        result_queue.put(
                            ("success", modelobject.pk, getattr(modelobject, field_name))
                        )

    except BaseException:
        result_queue.put(
            ("error", traceback.format_exc())
        )

    finally:
        try:
            if (
                modelfactory is not None
                and original_prepare_name is not None
                and original_prepare is not None
            ):
                setattr(
                    modelfactory,
                    original_prepare_name,
                    original_prepare_descriptor,
                )

            from django.db import connections
            connections.close_all()

        except Exception:
            pass


def simultaneous_creation_with_same_field(
    self,
    factory_module,
    factory_class_name,
    model_module,
    model_class_name,
    field_name,
    value,
    worker_count,
    reg_data,
):
            

    from django.conf import settings
    model_module_object = importlib.import_module(model_module)
    model = getattr(
                        model_module_object,
                        model_class_name,
                    )
        
    

    # Start from a clean table.
    model.objects.all().delete()

    db_settings = connection.settings_dict.copy()
    settings_module = settings.SETTINGS_MODULE

    context = multiprocessing.get_context("spawn")

    barrier = context.Barrier(worker_count)
    result_queue = context.Queue()

    processes = []

    for _ in range(worker_count):
        process = context.Process(
            target=create_competing_module,
            args=(
                        factory_module,
                        factory_class_name,
                        model_module,
                        model_class_name,
                        field_name,
                        value,
                        db_settings,
                        settings_module,
                        barrier,
                        result_queue,
                    ),
                )

        processes.append(process)

    connection.close()

    # Start all workers.
    for process in processes:
        process.start()

    # Give all workers a common timeout.
    deadline = time.monotonic() + 90

    for process in processes:
        remaining = max(0, deadline - time.monotonic())
        process.join(timeout=remaining)

    # Terminate workers that did not finish.
    for process in processes:
        if process.is_alive():
            process.terminate()
            process.join(timeout=5)

    alive_processes = [
                process
                for process in processes
                if process.is_alive()
            ]

    self.assertEqual(
                alive_processes,
                [],
                "One or more worker processes did not terminate.",
            )

    exit_codes = [
                process.exitcode
                for process in processes
            ]

    self.assertEqual(
                exit_codes,
                [0] * worker_count,
                f"Unexpected worker exit codes: {exit_codes}",
            )

    # Collect results from all workers.
    results = []

    for _ in range(worker_count):
        results.append(result_queue.get(timeout=10))

    result_queue.close()
    result_queue.join_thread()

    errors = [
                result[1]
                for result in results
                if result[0] == "error"
            ]

    self.assertEqual(
                errors,
                [],
                "Worker errors:\n" + "\n".join(errors),
            )

    successful_results = [
                result
                for result in results
                if result[0] == "success"
            ]

    self.assertEqual(
                len(successful_results),
                worker_count,
            )

    # --------------------------------------------------
    # Verify database results
    # --------------------------------------------------

    answers = list(
                model.objects.order_by("pk")
            )

    self.assertEqual(
                len(answers),
                worker_count,
            )

    dates = [
                getattr(answer, field_name)
                for answer in answers
            ]

    # Exactly one process must preserve Main Department.
    self.assertEqual(
                dates.count(value),
                1,
            )

    # All other processes must generate fallback names.
    generated_dates = [
                data
                for data in dates
                if data != value
            ]

    self.assertEqual(
                len(generated_dates),
                worker_count - 1,
            )

    for data in generated_dates:
                self.assertRegex(
                    data,
                    reg_data,
                )

    # No duplicates after case/whitespace normalization.
    normalized_names = [
                data.strip().casefold()
                for data in dates
            ]

    self.assertEqual(
                len(normalized_names),
                len(set(normalized_names)),
            )

    # Every worker result must correspond to a DB record.
    database_records = {
                (answer.pk, getattr(answer, field_name))
                for answer in answers
            }

    worker_records = {
                (result[1], result[2])
                for result in successful_results
            }

    self.assertEqual(
                worker_records,
                database_records,
            )

def create_competing_device(
    db_settings,
    settings_module,
    manufacturer_pk,
    category_pk,
    barrier,
    result_queue,
):
    try:
        original_prepare_name = None
        original_prepare = None
        original_prepare_descriptor = None
        prepare_was_patched = False
        os.environ["DJANGO_SETTINGS_MODULE"] = settings_module

        from django.conf import settings
        settings.DATABASES["default"] = db_settings

        import django
        django.setup()

        from django.db import connections

        connections.databases["default"] = db_settings
        connections.close_all()

        from inventory.models import Manufacturer, Category
        from tests.factory_boy_factories.device_factory import DeviceFactory

        manufacturer = Manufacturer.objects.get(pk=manufacturer_pk)
        category = Category.objects.get(pk=category_pk)

        original_prepare_name = "_prepare_device_data"
        original_prepare_descriptor = vars(DeviceFactory)[
                                                            original_prepare_name
                                                        ]
        original_prepare = getattr(
                                    DeviceFactory,
                                    original_prepare_name,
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

        setattr(
                    DeviceFactory,
                    original_prepare_name,
                    classmethod(synchronized_prepare),
                )
        prepare_was_patched = True

        device = DeviceFactory.create(
            manufacturer=manufacturer,
            category=category,
        )

        result_queue.put(
            ("success", device.pk, device.device_id)
        )

    except BaseException:
        result_queue.put(
            ("error", traceback.format_exc())
        )

    finally:
        try:
            if prepare_was_patched:
                setattr(
                                DeviceFactory,
                                original_prepare_name,
                                original_prepare_descriptor,
                            )

            from django.db import connections
            connections.close_all()
        except Exception:
            pass

def simultaneous_device_creation(
    self,
    manufacturer_pk,
    category_pk,
    worker_count,
):
    import multiprocessing
    import time

    from django.conf import settings
    from django.db import connection

    from inventory.models import Device, DeviceCounter

    existing_device_ids = set(
        Device.objects.values_list("device_id", flat=True)
    )

    counter_before = DeviceCounter.objects.get(pk=1).next_value

    db_settings = connection.settings_dict.copy()
    settings_module = settings.SETTINGS_MODULE

    context = multiprocessing.get_context("spawn")
    barrier = context.Barrier(worker_count)
    result_queue = context.Queue()

    processes = []

    for _ in range(worker_count):
        process = context.Process(
            target=create_competing_device,
            args=(
                db_settings,
                settings_module,
                manufacturer_pk,
                category_pk,
                barrier,
                result_queue,
            ),
        )
        processes.append(process)

    try:
        for process in processes:
            process.start()

        deadline = time.monotonic() + 90

        for process in processes:
            remaining = deadline - time.monotonic()

            if remaining <= 0:
                break

            process.join(timeout=remaining)

        alive_processes = [
            process
            for process in processes
            if process.is_alive()
        ]

        for process in alive_processes:
            process.terminate()

        for process in alive_processes:
            process.join(timeout=5)

        self.assertEqual(
            alive_processes,
            [],
            "Some worker processes did not finish in time.",
        )

        exit_codes = [
            process.exitcode
            for process in processes
        ]

        self.assertEqual(
            exit_codes,
            [0] * worker_count,
            f"Unexpected worker exit codes: {exit_codes}",
        )

        results = []

        for _ in range(worker_count):
            try:
                results.append(result_queue.get(timeout=5))
            except Exception:
                break

        errors = [
            result[1]
            for result in results
            if result[0] == "error"
        ]

        self.assertEqual(
            errors,
            [],
            f"Worker errors:\n{errors}",
        )

        successful_results = [
            result
            for result in results
            if result[0] == "success"
        ]

        self.assertEqual(
            len(successful_results),
            worker_count,
            "Not all workers successfully created a device.",
        )

        new_device_ids = {
            device_id
            for device_id in Device.objects.values_list(
                "device_id",
                flat=True,
            )
            if device_id not in existing_device_ids
        }

        self.assertEqual(
            len(new_device_ids),
            worker_count,
            "Unexpected number of newly created devices.",
        )

        self.assertEqual(
            len(set(
                result[2]
                for result in successful_results
            )),
            worker_count,
            "Workers returned duplicate device IDs.",
        )

        self.assertEqual(
            {
                result[2]
                for result in successful_results
            },
            new_device_ids,
            "Worker results do not match newly created database records.",
        )

        for device_id in new_device_ids:
            self.assertRegex(
                device_id,
                r"^device-[0-9]+$",
            )

        counter_after = DeviceCounter.objects.get(pk=1).next_value

        self.assertEqual(
            counter_after,
            counter_before + worker_count,
            "DeviceCounter was not incremented by the expected amount.",
        )

        devices = Device.objects.filter(
            device_id__in=new_device_ids
        )

        self.assertEqual(
            devices.count(),
            worker_count,
        )

        for device in devices:
            self.assertEqual(device.manufacturer_id, manufacturer_pk)
            self.assertEqual(device.category_id, category_pk)

    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()

            process.join(timeout=5)

        result_queue.close()
        result_queue.join_thread()


def create_competing_module_fk(
    factory_module,
    factory_class_name,
    model_module,
    model_class_name,
    barrier,
    result_queue,
    settings_module,
    db_settings,
    prepare = False,
    **kwargs
):
    original_prepare_name = None
    original_prepare = None
    modelfactory = None
    original_exists = None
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

        factory_module_object = importlib.import_module(factory_module)
        modelfactory = getattr(
            factory_module_object,
            factory_class_name,
        )

        model_module_object = importlib.import_module(model_module)
        model = getattr(
            model_module_object,
            model_class_name,
        )
        worker_kwargs = {
            key: _decode_worker_value(value)
            for key, value in kwargs.items()
        }
        for key, value in worker_kwargs.items():
            field = model._meta.get_field(key)

            if (
                field.is_relation
                and value is not None
            ):
                rel_model = field.remote_field.model
                worker_kwargs[key] = rel_model.objects.get(
                                                            **{field.target_field.attname: value}
                                                        )

        if prepare:

            original_prepare_name = "_prepare_" + model.__name__.lower() + "_data"
            original_prepare_descriptor = vars(modelfactory)[
                                                                original_prepare_name
                                                            ]
            original_prepare = getattr(
                                        modelfactory,
                                        original_prepare_name,
                                    )
        else:

            original_exists = QuerySet.exists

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

        def synchronized_exists(queryset):
            nonlocal first_call

            result = original_exists(queryset)

            if (
                    queryset.model is model
                    and not first_call
                    and not result
                ):
                    first_call = True
                    barrier.wait(timeout=30)

            return result
            
        if prepare:
            setattr(
                        modelfactory,
                        original_prepare_name,
                        classmethod(synchronized_prepare),
                    )

            res_object = modelfactory.create(
                **worker_kwargs
            )

        else:

            with patch.object(QuerySet, "exists", synchronized_exists):
                
                res_object = modelfactory.create(
                    **worker_kwargs
                )

        result_data = {
                field.attname: getattr(res_object, field.attname)
                for field in res_object._meta.concrete_fields
            }

        result_queue.put(("success", result_data))

    except BaseException:
        result_queue.put(("error", traceback.format_exc()))

    finally:
        try:
            if (
                            modelfactory is not None
                            and original_prepare_name is not None
                            and original_prepare is not None
                        ):
                setattr(
                                modelfactory,
                                original_prepare_name,
                                original_prepare_descriptor,
                            )
            from django.db import connections
            connections.close_all()

        except Exception:
            pass

def simultaneous_creation_with_same_field_fk(
    self,
    factory_module,
    factory_class_name,
    model_module,
    model_class_name,
    worker_count,
    fields_compare = {},
    fields_unique = (),
    prepare=False,
    **kwargs,
):
            

    from django.conf import settings
    model_module_object = importlib.import_module(model_module)
    model = getattr(
                        model_module_object,
                        model_class_name,
                    )
    worker_kwargs = kwargs.copy()
    for key, value in worker_kwargs.items():
        field = model._meta.get_field(key)

        if (
            field.is_relation
            and value is not None
            and isinstance(value, field.remote_field.model)
        ):
            worker_kwargs[key] = getattr(
                value,
                field.target_field.attname,
            )   
    worker_kwargs = {
        key: _encode_worker_value(value)
        for key, value in worker_kwargs.items()
    }

    # Start from a clean table.
    model.objects.all().delete()

    db_settings = connection.settings_dict.copy()
    settings_module = settings.SETTINGS_MODULE

    context = multiprocessing.get_context("spawn")

    barrier = context.Barrier(worker_count)
    result_queue = context.Queue()

    processes = []

    for _ in range(worker_count):
        process = context.Process(
            target=create_competing_module_fk,
            args=(
                        factory_module,
                        factory_class_name,
                        model_module,
                        model_class_name,
                        barrier,
                        result_queue,
                        settings_module,
                        db_settings,
                        prepare,
                    ),
            kwargs=worker_kwargs,
                )

        processes.append(process)

    connection.close()

    # Start all workers.
    for process in processes:
        process.start()

    # Give all workers a common timeout.
    deadline = time.monotonic() + 90

    for process in processes:
        remaining = max(0, deadline - time.monotonic())
        process.join(timeout=remaining)

    # Terminate workers that did not finish.
    for process in processes:
        if process.is_alive():
            process.terminate()
            process.join(timeout=5)

    alive_processes = [
                process
                for process in processes
                if process.is_alive()
            ]

    self.assertEqual(
                alive_processes,
                [],
                "One or more worker processes did not terminate.",
            )

    exit_codes = [
                process.exitcode
                for process in processes
            ]

    self.assertEqual(
                exit_codes,
                [0] * worker_count,
                f"Unexpected worker exit codes: {exit_codes}",
            )

    # Collect results from all workers.
    results = []

    for _ in range(worker_count):
        results.append(result_queue.get(timeout=10))

    result_queue.close()
    result_queue.join_thread()

    errors = [
                result[1]
                for result in results
                if result[0] == "error"
            ]

    self.assertEqual(
                errors,
                [],
                "Worker errors:\n" + "\n".join(errors),
            )

    successful_results = [
                result
                for result in results
                if result[0] == "success"
            ]

    self.assertEqual(
                len(successful_results),
                worker_count,
            )

    # --------------------------------------------------
    # Verify database results
    # --------------------------------------------------

    answers = list(
                model.objects.order_by("pk")
            )

    self.assertEqual(
                len(answers),
                worker_count,
            )
    pk_attname = model._meta.pk.attname
    for key, value in fields_compare.items():
        field = model._meta.get_field(key)
        attname = field.attname
        if field.is_relation and value is not None:
            value = getattr(
                value,
                field.target_field.attname,
            )
        dates = [
                    getattr(answer, attname)
                    for answer in answers
                ]
       
        database_records = {
                    (getattr(answer, pk_attname), getattr(answer, attname))
                    for answer in answers
                }

        worker_records = {
                    (result[1][pk_attname], result[1][attname])
                    for result in successful_results
                }

        self.assertEqual(
                    worker_records,
                    database_records,
                    f"Worker results do not match database records for {key}.",
                )
        if key not in fields_unique:
            self.assertEqual(
                dates.count(value),
                worker_count,
                f"Expected all records to preserve {key}={value!r}.",
            )
        
        if key in fields_unique:
            
            self.assertEqual(
                len(dates),
                len(set(dates)),
                f"Duplicate values found in field {key}.",
            )
            
            self.assertEqual(
                        dates.count(value),
                        1,
                        f"Expected exactly one record with {key}={value!r}.",
                    )

        
            generated_dates = [
                        data
                        for data in dates
                        if data != value
                    ]

            self.assertEqual(
                        len(generated_dates),
                        worker_count - 1,
                    )

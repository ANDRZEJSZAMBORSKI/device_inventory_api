from django.test import TestCase, TransactionTestCase
from django.db import close_old_connections
from concurrent.futures import ThreadPoolExecutor
from django.db import transaction, connection
from unittest.mock import patch
from django.db.models import Model
from threading import Event
from threading import Barrier
from django.db import OperationalError
from django.db import IntegrityError
from django.db.transaction import TransactionManagementError
from psycopg.errors import SerializationFailure
from functools import wraps
from typing import Callable
from inspect import signature
from django.db import DatabaseError
from datetime import datetime, timezone
from django.utils import timezone as t_zone
from inventory.models import (
    Assignment,
    Category,
    Department,
    Device,
    DeviceCounter,
    DeviceHistory,
    DeviceStatus,
    Employee,
    EmployeeHistory,
    EventType,
    EmployeeHistoryEventType,
    FirmwareUpdate,
    FirmwareUpdateStatus,
    Maintenance,
    MaintenanceStatus,
    MaintenanceType,
    Manufacturer,
    Office,
)
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from datetime import timedelta
from django.db import models
from django.db.models import (
    F,
    IntegerField,
    CharField,
    Value,
    OrderBy,
)
from django.db.models.functions import Cast, Substr
from django.db import connection
from django.db.models.functions import Lower, Trim, Length, Replace, Upper
from django.db.models.lookups import GreaterThan
from django.utils.functional import Promise
from collections import abc
from django.db.models import CheckConstraint, UniqueConstraint 
import django
from django.db.models import PROTECT

def retry(times: int = 3, exc_types=(Exception,)):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            bound = signature(fn).bind_partial(*args, **kwargs)
            callback = bound.arguments.get("call_back")
            #s = bound.arguments.get("self")
            last = None
            for attempt in range(1, times + 1):
                try:
                    return fn(*args, **kwargs)
                except exc_types as e:
                    if not is_serialization_failure(e): #s.is_serialization_failure(e):
                        raise 
                    last = e
                    if attempt < times and callback is not None:
                        callback()
            raise last
        return wrapper
    return  decorator

def is_serialization_failure(exc: Exception) -> bool:
    if isinstance(exc, SerializationFailure):
        return True

    cause = exc.__cause__
    context = exc.__context__

    if cause is not None:
        return is_serialization_failure(cause) #self.is_serialization_failure(cause)

    if context is not None:
        return is_serialization_failure(context) #self.is_serialization_failure(context)

    return False

def is_serialization_failure_only_cause(exc: Exception) -> bool:
    if exc.__cause__ is None:
        return isinstance(exc, SerializationFailure)

    return (
            isinstance(exc, SerializationFailure)
            or is_serialization_failure(exc.__cause__) #self.is_serialization_failure(exc.__cause__)
        )

class DeviceModelTest(TestCase):

    def test_devices_are_ordered_numerically(self):
        category = Category.objects.create(name="Laptop")
        Device.objects.create(device_id="device-999", category=category)
        Device.objects.create(device_id="device-1000", category=category)
        Device.objects.create(device_id="device-1001", category=category)
        Device.objects.create(device_id="device-998", category=category)

        device_ids = list(
            Device.objects.values_list("device_id", flat=True)
        )

        self.assertEqual(
            device_ids,
            ["device-998", "device-999", "device-1000", "device-1001"],
        )

    def test_filtered_devices_are_ordered_numerically(self):
        category = Category.objects.create(name="Laptop")
        Device.objects.create(device_id="device-1000", state=DeviceStatus.ONLINE, category=category)
        Device.objects.create(device_id="device-999", state=DeviceStatus.ONLINE, category=category)
        Device.objects.create(device_id="device-1001", state=DeviceStatus.OFFLINE, category=category)

        device_ids = list(
            Device.objects
            .filter(state=DeviceStatus.ONLINE)
            .values_list("device_id", flat=True)
        )

        self.assertEqual(device_ids, ["device-999", "device-1000"])
    
    def test_device_str_representation(self):
        category = Category.objects.create(name="Laptop")
        Device.objects.create(category=category)
        Device.objects.create(firmware_version="2.0.0", state=DeviceStatus.ONLINE, category=category)
        device = Device.objects.get(pk="device-001")
        assert str(device) == f"Device:\nid: device-001\nversion: 1.0.0\nstate: Offline"
        device = Device.objects.get(pk="device-002")
        assert str(device) == f"Device:\nid: device-002\nversion: 2.0.0\nstate: Online"

    def test_device_last_seen_at_stores_aware_datetime(self):
        category = Category.objects.create(name="Laptop")
        last_seen = datetime(2026, 11, 14, 12, 30, 0, tzinfo=timezone.utc)
        device = Device.objects.create(last_seen_at=last_seen, category=category)
        device = Device.objects.get(pk=device.device_id)
        assert str(device.last_seen_at) == "2026-11-14 12:30:00+00:00"
        assert t_zone.is_aware(device.last_seen_at)
        assert device.last_seen_at == last_seen

    def test_filter_devices_by_state(self):
        category = Category.objects.create(name="Laptop")
        device1 = Device.objects.create(state=DeviceStatus.ONLINE, category=category)
        device2 = Device.objects.create(state=DeviceStatus.ONLINE, category=category)
        device3 = Device.objects.create(category=category)
        devices_online = [(dev.device_id, dev.state) for dev in Device.objects.filter(state=DeviceStatus.ONLINE).all()]
        assert len(devices_online) == 2
        assert [dev[1] for dev in devices_online] == [DeviceStatus.ONLINE, DeviceStatus.ONLINE]

    def test_duplicate_device_id_raises_integrity_error(self):
        category = Category.objects.create(name="Laptop")
        device = Device.objects.create(category=category)
        count = Device.objects.count()
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Device.objects.create(device_id=device.device_id, category=category)
        assert Device.objects.count() == count
        self.assertEqual(Device.objects.count(), count)

    def test_device_id_is_generated_from_current_sequence(self):
        
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL DeviceCounter-based ID generation")
        category = Category.objects.create(name="Laptop")
        counter = DeviceCounter.objects.get(pk=1)
        initial_value = counter.next_value

        device = Device.objects.create(category=category)

        assert initial_value == 0
        assert device.device_id == "device-001"
        assert Device.objects.count() == 1
        assert DeviceCounter.objects.get(pk=1).next_value == 1
        counter = DeviceCounter.objects.get(pk=1)
        initial_value = counter.next_value
        assert initial_value == 1
        
    def test_first_device_gets_device_id_001(self):
        category = Category.objects.create(name="Laptop")
        device = Device.objects.create(category=category)

        assert device.device_id == "device-001"

    def test_devices_get_sequential_ids(self):
        category = Category.objects.create(name="Laptop")
        device_1 = Device.objects.create(category=category)
        device_2 = Device.objects.create(category=category)
        device_3 = Device.objects.create(category=category)

        assert device_1.device_id == "device-001"
        assert device_2.device_id == "device-002"
        assert device_3.device_id == "device-003"

    def test_device_has_correct_default_values(self):
        category = Category.objects.create(name="Laptop")
        device = Device.objects.create(category=category)

        assert device.firmware_version == "1.0.0"
        assert device.state == DeviceStatus.OFFLINE
        assert device.last_seen_at is None

        assert device.created_at is not None
        assert device.updated_at is not None

    def test_update_device_does_not_change_device_id(self):
        category = Category.objects.create(name="Laptop")
        device = Device.objects.create(category=category)
        original_device_id = device.device_id
        assert original_device_id == "device-001"
        assert device.firmware_version == "1.0.0"
        device.firmware_version = "2.0.0"
        device.save()

        device.refresh_from_db()

        assert device.device_id == original_device_id
        assert device.firmware_version == "2.0.0"

    def test_device_counter_increments_on_creation(self):
        
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL DeviceCounter updates")
        category = Category.objects.create(name="Laptop")
        counter = DeviceCounter.objects.get(pk=1)
        initial_value = counter.next_value

        Device.objects.create(category=category)

        counter.refresh_from_db()

        assert counter.next_value == initial_value + 1

    def test_device_counter_does_not_increment_on_update(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL DeviceCounter updates")
        category = Category.objects.create(name="Laptop")
        device = Device.objects.create(category=category)

        counter = DeviceCounter.objects.get(pk=1)
        initial_value = counter.next_value

        device.firmware_version = "2.0.0"
        device.save()

        counter.refresh_from_db()

        assert counter.next_value == initial_value

    def test_device_counter_matches_created_devices(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL DeviceCounter updates")

        initial_counter = DeviceCounter.objects.get(pk=1).next_value
        initial_count = Device.objects.count()
        category = Category.objects.create(name="Laptop")
        for _ in range(5):
            Device.objects.create(category=category)

        counter = DeviceCounter.objects.get(pk=1)
        devices_count = Device.objects.count()

        assert counter.next_value == initial_counter + 5
        assert devices_count == initial_count + 5

    def test_device_ids_are_unique_and_sequential(self):
        category = Category.objects.create(name="Laptop")
        devices = [Device.objects.create(category=category) for _ in range(10)]

        device_ids = [device.device_id for device in devices]

        assert len(device_ids) == len(set(device_ids))
        assert device_ids == [
            f"device-{number:03d}"
            for number in range(1, 11)
        ]

    def test_device_id_supports_numbers_above_999(self):
        category = Category.objects.create(name="Laptop")
        for number in range(1, 1000):
            Device.objects.create(category=category)

        device = Device.objects.create(category=category)

        assert device.device_id == "device-1000"


    def test_device_id_after_deleting_device(self):
        category = Category.objects.create(name="Laptop")
        device_1 = Device.objects.create(category=category)
        device_2 = Device.objects.create(category=category)
        device_3 = Device.objects.create(category=category)

        device_2.delete()

        device_4 = Device.objects.create(category=category)

        assert device_1.device_id == "device-001"
        assert device_3.device_id == "device-003"
        assert device_4.device_id == "device-004"

    def test_saving_existing_device_does_not_create_new_device(self):
        category = Category.objects.create(name="Laptop")
        device = Device.objects.create(category=category)
        original_id = device.device_id
        initial_count = Device.objects.count()

        device.firmware_version = "2.0.0"
        device.save()

        assert Device.objects.count() == initial_count
        assert device.device_id == original_id

    def test_device_counter_rolls_back_when_device_creation_fails(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL DeviceCounter transaction handling")
        category = Category.objects.create(name="Laptop")
        initial_counter = DeviceCounter.objects.get(pk=1).next_value
        initial_count = Device.objects.count()

        with patch.object(Model, "save", side_effect=Exception("Simulated database error")):
            with self.assertRaisesRegex(Exception, "Simulated database error"):
                Device.objects.create(category=category)

        assert initial_counter == DeviceCounter.objects.get(pk=1).next_value
        assert initial_count == Device.objects.count()

class DeviceSharedDataTest(TestCase):
    
    @classmethod
    def setUpTestData(cls):
        cls.device1 = Device.objects.create(
            firmware_version="1.0.0",
            state=DeviceStatus.ONLINE,
            category=Category.objects.create(name="Laptop1")
        )
        cls.device2 = Device.objects.create(
            firmware_version="2.0.0",
            state=DeviceStatus.ONLINE,
            category=Category.objects.create(name="Laptop2")
        )
        cls.device3 = Device.objects.create(
            firmware_version="3.0.0",
            state=DeviceStatus.OFFLINE,
            category=Category.objects.create(name="Laptop3")
        )

    def test_set_up_test_data_creates_three_devices(self):
        self.assertEqual(Device.objects.count(), 3)

    def test_shared_devices_have_expected_values(self):
        self.assertEqual(self.device1.device_id, "device-001")
        self.assertEqual(self.device1.firmware_version, "1.0.0")
        self.assertEqual(self.device1.state, DeviceStatus.ONLINE)

        self.assertEqual(self.device2.device_id, "device-002")
        self.assertEqual(self.device2.firmware_version, "2.0.0")
        self.assertEqual(self.device2.state, DeviceStatus.ONLINE)

        self.assertEqual(self.device3.device_id, "device-003")
        self.assertEqual(self.device3.firmware_version, "3.0.0")
        self.assertEqual(self.device3.state, DeviceStatus.OFFLINE)

    def test_shared_devices_can_be_filtered_by_state(self):
        online_devices = Device.objects.filter(state=DeviceStatus.ONLINE)
        offline_devices = Device.objects.filter(state=DeviceStatus.OFFLINE)

        self.assertEqual(online_devices.count(), 2)
        self.assertEqual(offline_devices.count(), 1)

class DeviceConcurrencyTest(TransactionTestCase):
    #print("Database name:", connection.settings_dict["NAME"])
    #print("Database test settings:", connection.settings_dict.get("TEST"))
    #print("Transaction mode:", connection.settings_dict["OPTIONS"])
    def setUp(self):
        DeviceCounter.objects.get_or_create(
            pk=1,
            defaults={"next_value": 0}
        )

    def test_concurrent_device_creation_generates_unique_ids(self):
        category = Category.objects.create(name="Laptop")
        barrier = Barrier(5)
        def create_device(_):
            close_old_connections()
            #from django.db import connections
            #db_connection = connections["default"]

            #print(
            #    "Worker database:",
            #    db_connection.settings_dict["NAME"],
            #    "Connection:",
            #    db_connection.connection,
            #)
            barrier.wait()
            try:
                device = Device.objects.create(category=category)
                return device.device_id
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=5) as executor:
            device_ids = list(executor.map(create_device, range(5)))

        assert len(device_ids) == 5
        assert len(set(device_ids)) == 5

        assert sorted(device_ids) == [
            "device-001",
            "device-002",
            "device-003",
            "device-004",
            "device-005",
        ]

class DeviceTransactionTest(TransactionTestCase):
    def setUp(self):
        DeviceCounter.objects.get_or_create(
            pk=1,
            defaults={"next_value": 0}
        )
    
    def test_device_counter_lock_is_released_after_rollback(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL row-level locking and rollback")
        category = Category.objects.create(name="Laptop")
        self.setUp()
        initial_counter = DeviceCounter.objects.get(pk=1).next_value
        initial_count = Device.objects.count()
        with patch.object(Model, "save", side_effect=Exception("Simulated database error")):
            with self.assertRaisesRegex(Exception, "Simulated database error"):
                Device.objects.create(category=category)
        assert initial_counter == DeviceCounter.objects.get(pk=1).next_value
        assert initial_count == Device.objects.count()
        
        device = Device.objects.create(category=category)
        assert device.device_id == f"device-{initial_counter + 1:03d}"
        assert DeviceCounter.objects.get(pk=1).next_value == initial_counter + 1
        assert Device.objects.count() == initial_count + 1

class DeviceIsolationTest(TransactionTestCase):

    def setUp(self):
        DeviceCounter.objects.get_or_create(
            pk=1,
            defaults={"next_value": 100}
        )

    def test_read_committed_allows_non_repeatable_read(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL READ COMMITTED isolation")
        t1_read = Event()
        t2_committed = Event()

        results = {}

        def transaction_1():
            close_old_connections()
            try:
                with transaction.atomic():
                    counter = DeviceCounter.objects.get(pk=1)
                    results["first_read"] = counter.next_value

                    t1_read.set()
                    assert t2_committed.wait(timeout=10)

                    counter.refresh_from_db()
                    results["second_read"] = counter.next_value
            finally:
                close_old_connections()

        def transaction_2():
            close_old_connections()
            try:
                assert t1_read.wait(timeout=10)

                with transaction.atomic():
                    DeviceCounter.objects.filter(pk=1).update(
                        next_value=110
                    )

                t2_committed.set()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(transaction_1)
            future_2 = executor.submit(transaction_2)

            future_1.result(timeout=15)
            future_2.result(timeout=15)

        assert results["first_read"] == 100
        assert results["second_read"] == 110

    def test_repeatable_read_prevents_non_repeatable_read(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL REPEATABLE READ isolation")
        t1_read = Event()
        t2_committed = Event()

        results = {}

        def transaction_1():
            close_old_connections()
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
                                        )
                        counter = DeviceCounter.objects.get(pk=1)
                        results["first_read"] = counter.next_value

                        t1_read.set()
                        assert t2_committed.wait(timeout=10)

                        counter.refresh_from_db()
                        results["second_read"] = counter.next_value
            finally:
                close_old_connections()

        def transaction_2():
            close_old_connections()
            try:
                assert t1_read.wait(timeout=10)

                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
                                        )
                        DeviceCounter.objects.filter(pk=1).update(
                            next_value=110
                        )

                t2_committed.set()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(transaction_1)
            future_2 = executor.submit(transaction_2)

            future_1.result(timeout=15)
            future_2.result(timeout=15)

        assert results["first_read"] == 100
        assert results["second_read"] == 100     

    def test_repeatable_read_prevents_concurrent_update(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL REPEATABLE READ isolation")
        t1_read = Event()
        t2_committed = Event()

        results = {}

        def transaction_1():
            close_old_connections()
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
                                        )
                        counter = DeviceCounter.objects.get(pk=1)
                        results["first_read"] = counter.next_value

                        t1_read.set()
                        assert t2_committed.wait(timeout=10)

                        counter.refresh_from_db()
                        results["second_read"] = counter.next_value
                        DeviceCounter.objects.filter(pk=1).update(
                                                                        next_value=120
                                                                    )
            finally:
                close_old_connections()

        def transaction_2():
            close_old_connections()
            try:
                assert t1_read.wait(timeout=10)

                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
                                        )
                        DeviceCounter.objects.filter(pk=1).update(
                            next_value=110
                        )

                t2_committed.set()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(transaction_1)
            future_2 = executor.submit(transaction_2)

            with self.assertRaises(OperationalError):
                future_1.result(timeout=15)
            future_2.result(timeout=15)

        assert results["first_read"] == 100
        assert results["second_read"] == 100 
        assert DeviceCounter.objects.get(pk=1).next_value == 110

    def test_f_expression_prevents_lost_update(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL transaction isolation setup")
        t1_read = Event()
        t2_committed = Event()

        results = {}

        def transaction_1():
            close_old_connections()
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
                                        )
                        counter = DeviceCounter.objects.get(pk=1)
                        results["first_read"] = counter.next_value

                        t1_read.set()
                        assert t2_committed.wait(timeout=10)

                        counter.refresh_from_db()
                        results["second_read"] = counter.next_value
                        DeviceCounter.objects.filter(pk=1).update(
                                                                        next_value=F("next_value") + 10
                                                                    )
                        counter = DeviceCounter.objects.get(pk=1)
                        results["third_read"] = counter.next_value
            finally:
                close_old_connections()

        def transaction_2():
            close_old_connections()
            try:
                assert t1_read.wait(timeout=10)

                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
                                        )
                        DeviceCounter.objects.filter(pk=1).update(
                            next_value=F("next_value") + 10
                        )

                t2_committed.set()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(transaction_1)
            future_2 = executor.submit(transaction_2)

            future_1.result(timeout=15)
            future_2.result(timeout=15)

        assert results["first_read"] == 100
        assert results["second_read"] == 110
        assert results["third_read"] == 120 
        assert DeviceCounter.objects.get(pk=1).next_value == 120

    def test_select_for_update_prevents_lost_update(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL row-level locking")
        t1_read = Event()
        t2_committed = Event()
        t2_started = Event()
        t2_started_continue = Event()

        results = {}

        def transaction_1():
            close_old_connections()
            try:
                
                with transaction.atomic():
                    
                    counter = DeviceCounter.objects.select_for_update().get(pk=1)
                    results["first_read"] = counter.next_value
                    counter.next_value += 10
                    t1_read.set()
                    assert t2_started.wait(timeout=10)
                    assert not t2_started_continue.wait(timeout=5)
                    assert not t2_committed.is_set()
                    counter.save()
                    counter.refresh_from_db()
                    results["second_read"] = counter.next_value
                                                                    
            finally:
                close_old_connections()

        def transaction_2():
            close_old_connections()
            try:
                assert t1_read.wait(timeout=10)

                with transaction.atomic():
                    t2_started.set()
                    counter = DeviceCounter.objects.select_for_update().get(pk=1)
                    t2_started_continue.set()
                    results["third_read"] = counter.next_value
                    counter.next_value += 10
                    counter.save()
                    counter.refresh_from_db()
                    results["fourth_read"] = counter.next_value
                t2_committed.set()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(transaction_1)
            future_2 = executor.submit(transaction_2)

            future_1.result(timeout=15)
            future_2.result(timeout=15)

        assert results["first_read"] == 100
        assert results["second_read"] == 110
        assert results["third_read"] == 110
        assert results["fourth_read"] == 120
        assert DeviceCounter.objects.get(pk=1).next_value == 120

    def test_select_for_update_nowait_raises_error(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL SELECT FOR UPDATE NOWAIT")
        t1_read = Event()
        t2_committed = Event()
        t2_started = Event()
        t2_started_continue = Event()

        results = {}

        def transaction_1():
            close_old_connections()
            try:
                
                with transaction.atomic():
                    
                    counter = DeviceCounter.objects.select_for_update(nowait=True).get(pk=1)
                    results["first_read"] = counter.next_value
                    counter.next_value += 10
                    t1_read.set()
                    assert t2_started.wait(timeout=10)
                    assert not t2_started_continue.wait(timeout=5)
                    assert not t2_committed.is_set()
                    counter.save()
                    counter.refresh_from_db()
                    results["second_read"] = counter.next_value
                                                                    
            finally:
                close_old_connections()

        def transaction_2():
            close_old_connections()
            try:
                assert t1_read.wait(timeout=10)

                with transaction.atomic():
                    t2_started.set()
                    counter = DeviceCounter.objects.select_for_update(nowait=True).get(pk=1)
                    t2_started_continue.set()
                    results["third_read"] = counter.next_value
                    counter.next_value += 10
                    counter.save()
                    counter.refresh_from_db()
                    results["fourth_read"] = counter.next_value
                t2_committed.set()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(transaction_1)
            future_2 = executor.submit(transaction_2)

            future_1.result(timeout=15)
            with self.assertRaises(OperationalError):
                future_2.result(timeout=15)

        assert results["first_read"] == 100
        assert results["second_read"] == 110
        assert "third_read" not in results
        assert "fourth_read" not in results
        assert DeviceCounter.objects.get(pk=1).next_value == 110

class DeviceSkipLockedTest(TransactionTestCase):

    def setUp(self):

        for i in range(5):
            DeviceCounter.objects.get_or_create(
                pk=i + 1,
                defaults={"next_value": 100 + i}
            )

    def test_select_for_update_skip_locked_skips_locked_rows(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL SELECT FOR UPDATE SKIP LOCKED")
        t1_locked = Event()
        t2_started = Event()
        t2_finished = Event()
        t1_continue = Event()
        t3_end = Event()


        results = {}

        def transaction_1():
            close_old_connections()
            try:
                
                with transaction.atomic():
                    
                    counter1 = DeviceCounter.objects.select_for_update(skip_locked=True).get(pk=1)
                    counter2 = DeviceCounter.objects.select_for_update(skip_locked=True).get(pk=4)
                    t1_locked.set()
                    assert t2_started.wait(timeout=10)
                                                        
            finally:
                close_old_connections()
                t1_continue.set()


        def transaction_3():
            close_old_connections()
            try:
                assert t2_finished.wait(timeout=20)

                with transaction.atomic():
                    
                    jobs_all = DeviceCounter.objects.select_for_update(skip_locked=True).all()
                    jobs_two = DeviceCounter.objects.select_for_update(skip_locked=True).order_by("pk")[:2]
                    results["5_third"] = DeviceCounter.objects.select_for_update(skip_locked=True).filter(pk=5).first()
                    results["1_all_third"] = DeviceCounter.objects.select_for_update(skip_locked=True).filter(pk=1).first()
                    results["jobs_all_third"] = [dc.next_value for dc in list(jobs_all)]
                    results["jobs_two_third"] = [dc.next_value for dc in list(jobs_two)]
                    t3_end.set()

            finally:
                close_old_connections()


        def transaction_2():
            close_old_connections()
            try:
                assert t1_locked.wait(timeout=10)

                with transaction.atomic():
                    
                    jobs_all = DeviceCounter.objects.select_for_update(skip_locked=True).all()
                    jobs_two = DeviceCounter.objects.select_for_update(skip_locked=True).order_by("pk")[:2]
                    results["jobs_all_first"] = [dc.next_value for dc in list(jobs_all)]
                    results["jobs_two_first"] = [dc.next_value for dc in list(jobs_two)]
        
                    t2_started.set()
                    assert t1_continue.wait(timeout=10)
                    jobs_all = DeviceCounter.objects.select_for_update(skip_locked=True).all()
                    jobs_two = DeviceCounter.objects.select_for_update(skip_locked=True).order_by("pk")[:2]
                    results["jobs_all_second"] = [dc.next_value for dc in list(jobs_all)]
                    results["jobs_two_second"] = [dc.next_value for dc in list(jobs_two)]
                    t2_finished.set()
                    assert t3_end.wait(timeout=20)

            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=3) as executor:
            future_1 = executor.submit(transaction_1)
            future_2 = executor.submit(transaction_2)
            future_3 = executor.submit(transaction_3)

            future_1.result(timeout=30)
            future_2.result(timeout=30)
            future_3.result(timeout=30)

            assert results["5_third"] == None
            assert results["1_all_third"] == None
            assert results["jobs_all_third"] == []
            assert results["jobs_two_third"] == []
            assert results["jobs_all_first"] == [101, 102, 104]
            assert results["jobs_two_first"] == [101, 102]
            assert results["jobs_all_second"] == [100, 101, 102, 103, 104]
            assert results["jobs_two_second"] == [100, 101]

class DeviceDeadlockTest(TransactionTestCase):

    def setUp(self):

        for i in range(2):
            DeviceCounter.objects.get_or_create(
                pk=i + 1,
                defaults={"next_value": 100 + i}
            )


    def test_select_for_update_detects_deadlock(self):
        t1_first = Event()
        
        t2_first = Event()
        
    
        results = {}

        def transaction_1():
            close_old_connections()
            try:
                
                with transaction.atomic():
                    
                    counter1 = DeviceCounter.objects.select_for_update().get(pk=1).next_value
                    t1_first.set()
                    t2_first.wait(timeout=10)

                    counter2 = DeviceCounter.objects.select_for_update().get(pk=2).next_value
                    
                    results["first"] = counter1 if counter1 else None
                    results["second"] = counter2 if counter2 else None
                                                        
            finally:
                close_old_connections()
                

        def transaction_2():
            close_old_connections()
            try:
                assert t1_first.wait(timeout=10)

                with transaction.atomic():

                    counter1 = DeviceCounter.objects.select_for_update().get(pk=2).next_value
                    t2_first.set()
                    counter2 = DeviceCounter.objects.select_for_update().get(pk=1).next_value
                    results["third"] = counter1 if counter1 else None
                    results["fourth"] = counter2 if counter2 else None

            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(transaction_1)
            future_2 = executor.submit(transaction_2)

            
            future_1.result(timeout=15)
            with self.assertRaises(OperationalError):
                future_2.result(timeout=15)

            assert results == {'first': 100, 'second': 101}

class DeviceAtomicSavepointTest(TransactionTestCase):

    def setUp(self):

        for i in range(3):
            DeviceCounter.objects.get_or_create(
                pk=i + 1,
                defaults={"next_value": 100 + i}
            )


    def test_nested_atomic_commits_successfully(self):

        with transaction.atomic():
            
            DeviceCounter.objects.filter(pk=1).update(next_value=110)

            try:
                with transaction.atomic():
                    DeviceCounter.objects.filter(pk=2).update(next_value=111)
                    
            except ValueError:
                pass

            DeviceCounter.objects.filter(pk=3).update(next_value=112)

        assert DeviceCounter.objects.get(pk=1).next_value == 110
        assert DeviceCounter.objects.get(pk=2).next_value == 111
        assert DeviceCounter.objects.get(pk=3).next_value == 112

    def test_nested_atomic_rolls_back_to_savepoint(self):   
        with transaction.atomic():
            
            DeviceCounter.objects.filter(pk=1).update(next_value=110)

            try:
                with transaction.atomic():
                    DeviceCounter.objects.filter(pk=2).update(next_value=111)
                    raise ValueError("Something went wrong")
    
            except ValueError:
                pass

            DeviceCounter.objects.filter(pk=3).update(next_value=112)

        assert DeviceCounter.objects.get(pk=1).next_value == 110
        assert DeviceCounter.objects.get(pk=2).next_value == 101
        assert DeviceCounter.objects.get(pk=3).next_value == 112

    def test_nested_atomic_exception_rolls_back_outer_transaction(self):
        with self.assertRaisesRegex(ValueError, "Something went wrong"):
            with transaction.atomic():
                        
                DeviceCounter.objects.filter(pk=1).update(next_value=110)

                        
                with transaction.atomic():
                    DeviceCounter.objects.filter(pk=2).update(next_value=111)
                    raise ValueError("Something went wrong")
                

                DeviceCounter.objects.filter(pk=3).update(next_value=112)

        assert DeviceCounter.objects.get(pk=1).next_value == 100
        assert DeviceCounter.objects.get(pk=2).next_value == 101
        assert DeviceCounter.objects.get(pk=3).next_value == 102

    def test_catching_exception_inside_atomic_marks_transaction_for_rollback(self):
        with transaction.atomic():
                        
            DeviceCounter.objects.filter(pk=1).update(next_value=110)

                        
            with transaction.atomic():
                try:
                    DeviceCounter.objects.filter(pk=2).update(next_value=111)
                    raise ValueError("Something went wrong")
                except ValueError:
                    pass

                DeviceCounter.objects.filter(pk=3).update(next_value=112)
            DeviceCounter.objects.filter(pk=1).update(next_value=113)

        assert DeviceCounter.objects.get(pk=1).next_value == 113
        assert DeviceCounter.objects.get(pk=2).next_value == 111
        assert DeviceCounter.objects.get(pk=3).next_value == 112

    def test_integrity_error_inside_atomic_marks_transaction_for_all_rollback(self):
        with self.assertRaises(TransactionManagementError):
            with transaction.atomic():
                            
                DeviceCounter.objects.filter(pk=1).update(next_value=110)

                            
                with transaction.atomic():
                    try:
                        DeviceCounter.objects.filter(pk=2).update(next_value=111)
                        DeviceCounter.objects.create(pk=1, next_value=999)
                    except IntegrityError:
                        pass

                    DeviceCounter.objects.filter(pk=3).update(next_value=112)
                DeviceCounter.objects.filter(pk=1).update(next_value=113)

        assert DeviceCounter.objects.get(pk=1).next_value == 100
        assert DeviceCounter.objects.get(pk=2).next_value == 101
        assert DeviceCounter.objects.get(pk=3).next_value == 102

    def test_integrity_error_inside_atomic_marks_transaction_for_rollback(self):
        
        with transaction.atomic():
                            
            DeviceCounter.objects.filter(pk=1).update(next_value=110)

                            
            with transaction.atomic():
                try:
                    DeviceCounter.objects.filter(pk=2).update(next_value=111)
                    DeviceCounter.objects.create(pk=1, next_value=999)
                except IntegrityError:
                    pass

                with self.assertRaises(TransactionManagementError):
                    DeviceCounter.objects.filter(pk=3).update(next_value=112)
                
            DeviceCounter.objects.filter(pk=1).update(next_value=113)

        assert DeviceCounter.objects.get(pk=1).next_value == 113
        assert DeviceCounter.objects.get(pk=2).next_value == 101
        assert DeviceCounter.objects.get(pk=3).next_value == 102

    def test_integrity_error_inside_atomic_marks_transaction_for_rollback_try_out(self):
        with transaction.atomic():

            DeviceCounter.objects.filter(pk=1).update(next_value=110)

            try:
                with transaction.atomic():
                    try:
                        DeviceCounter.objects.filter(pk=2).update(next_value=111)
                        DeviceCounter.objects.create(pk=1, next_value=999)
                    except IntegrityError:
                        pass

                    DeviceCounter.objects.filter(pk=3).update(next_value=112)

            except TransactionManagementError:
                pass

            DeviceCounter.objects.filter(pk=1).update(next_value=113)
            assert DeviceCounter.objects.get(pk=1).next_value == 113
            assert DeviceCounter.objects.get(pk=2).next_value == 101
            assert DeviceCounter.objects.get(pk=3).next_value == 102

    def test_nested_atomic_without_savepoint_rolls_back_outer_transaction(self):
        with transaction.atomic():
                        
            DeviceCounter.objects.filter(pk=1).update(next_value=110)

            try:           
                with transaction.atomic(savepoint=False):
                    
                    DeviceCounter.objects.filter(pk=2).update(next_value=111)
                    raise ValueError("Something went wrong")
                    
                
            except ValueError:
                pass
            with self.assertRaises(TransactionManagementError):
                DeviceCounter.objects.filter(pk=3).update(next_value=112)

        assert DeviceCounter.objects.get(pk=1).next_value == 100
        assert DeviceCounter.objects.get(pk=2).next_value == 101
        assert DeviceCounter.objects.get(pk=3).next_value == 102

    def test_manual_savepoint_rollback(self):
        with transaction.atomic():
            DeviceCounter.objects.filter(pk=1).update(next_value=110)
            sid = transaction.savepoint()
            DeviceCounter.objects.filter(pk=2).update(next_value=111)
            transaction.savepoint_rollback(sid)
            sid = transaction.savepoint()
            DeviceCounter.objects.filter(pk=3).update(next_value=112)
            transaction.savepoint_commit(sid)
            DeviceCounter.objects.filter(pk=1).update(next_value=120)

        assert DeviceCounter.objects.get(pk=1).next_value == 120
        assert DeviceCounter.objects.get(pk=2).next_value == 101
        assert DeviceCounter.objects.get(pk=3).next_value == 112

    def test_nested_atomic_without_savepoint_integrity_error_rolls_back_outer_transaction(self):
        with transaction.atomic():

            DeviceCounter.objects.filter(pk=1).update(next_value=21)

            try:
                with transaction.atomic(savepoint=False):

                    DeviceCounter.objects.filter(pk=1).update(next_value=22)

                    DeviceCounter.objects.create(
                        pk=1,
                        next_value=999
                    )

            except IntegrityError:
                pass

        assert DeviceCounter.objects.get(pk=1).next_value == 100

    def test_nested_atomic_without_savepoint_inside_atomic_rolls_back_outer_transaction(self):
        with transaction.atomic():

            DeviceCounter.objects.filter(pk=1).update(next_value=110)

            try:
                with transaction.atomic():

                    DeviceCounter.objects.filter(pk=1).update(next_value=120)

                    with transaction.atomic(savepoint=False):

                        DeviceCounter.objects.filter(pk=1).update(next_value=130)

                        DeviceCounter.objects.create(
                            pk=1,
                            next_value=999
                        )

            except IntegrityError:
                pass

        assert DeviceCounter.objects.get(pk=1).next_value == 110


class DeviceSerializableIsolationTest(TransactionTestCase):

    def setUp(self):

        for i in range(3):
            DeviceCounter.objects.get_or_create(
                pk=i + 1,
                defaults={"next_value": 100}
            )

    def test_serializable_isolation_raises_serialization_failure(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL SERIALIZABLE isolation")
        barrier = Barrier(2)
        def transaction_1():
            close_old_connections()
            try:
                
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"
                                        )
                        counter1 = DeviceCounter.objects.get(pk=1).next_value
                        counter2 = DeviceCounter.objects.get(pk=2).next_value
                        barrier.wait()
                        if (counter1 + counter2) >= 150:
                            DeviceCounter.objects.filter(pk=1).update(
                                                                        next_value=F("next_value") - 100
                                                                    )
            finally:
                close_old_connections()

        def transaction_2():
            close_old_connections()
            try:
                
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"
                                        )
                        counter1 = DeviceCounter.objects.get(pk=1).next_value
                        counter2 = DeviceCounter.objects.get(pk=2).next_value
                        barrier.wait()
                        if (counter1 + counter2) >= 150:
                            DeviceCounter.objects.filter(pk=2).update(
                                                                        next_value=F("next_value") - 100
                                                                    )
            finally:
                close_old_connections()

        transaction_1_failed = False
        transaction_2_failed = False

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(transaction_1)
            future_2 = executor.submit(transaction_2)
            exc1 = None
            exc2 = None
            try:
                future_1.result(timeout=15)
            except OperationalError as error:
                transaction_1_failed = True
                exc1 = error

            try:
                future_2.result(timeout=15)
            except OperationalError as error:
                transaction_2_failed = True
                exc2 = error

        assert transaction_1_failed != transaction_2_failed

        counter1 = DeviceCounter.objects.get(pk=1).next_value
        counter2 = DeviceCounter.objects.get(pk=2).next_value

        assert (counter1, counter2) in [(0, 100), (100, 0)]

        exc = exc1 if (exc1 is not None) else exc2

        assert isinstance(exc.__cause__, SerializationFailure)
        
class DeviceSerializationRetryTest(TransactionTestCase):

    def setUp(self):
    
        for i in range(3):
            DeviceCounter.objects.get_or_create(
                pk=i + 1,
                defaults={"next_value": 100}
            )

    
    @retry(times=3, exc_types=(Exception,))
    def call_retry(self, fn: Callable, call_back: Callable | None = None):
        return fn()

    def get_next_value(self, attempts: list[int], i: int, up: int = 0) -> int:
            attempts[0] += 1
            if attempts[0] < up:
                raise SerializationFailure("Serialization Erro")
            return DeviceCounter.objects.get(pk=i).next_value
    
    def test_serialization_retry_succeeds_without_retry(self):
        
        attempts = [0,]

        next_value = self.call_retry(lambda: self.get_next_value(attempts, 1))

        assert attempts[0] == 1
        assert next_value == 100


    def test_serialization_retry_succeeds_on_second_attempt(self):

        attempts = [0,]
        
        next_value = self.call_retry(lambda: self.get_next_value(attempts, 1, 2))

        assert attempts[0] == 2
        assert next_value == 100


    def test_serialization_retry_raises_after_max_attempts(self):

        attempts = [0,]

        with self.assertRaisesRegex(SerializationFailure, "Serialization Erro"):
            self.call_retry(lambda: self.get_next_value(attempts, 1, 4))

        assert attempts[0] == 3

    def update_counter(self, attempts: list[int]) -> int:
        with transaction.atomic():
            counter = DeviceCounter.objects.get(pk=1).next_value
            attempts[0] += 1
            if attempts[0] == 1:
                raise SerializationFailure("Serialization Erro")
            if attempts[0] == 2:
                DeviceCounter.objects.filter(pk=1).update(next_value = 200)
            return counter

    def call_back_update_counter(self, i: int) -> None:
        with transaction.atomic():
            DeviceCounter.objects.filter(pk=i).update(next_value = 150)
     
    def test_serialization_retry_restarts_entire_transaction(self):

        attempts = [0,]
        assert DeviceCounter.objects.get(pk=1).next_value == 100
        next_value_maybe_old = self.call_retry(lambda: self.update_counter(attempts), 
                                               lambda: self.call_back_update_counter(1))

        assert attempts[0] == 2
        assert next_value_maybe_old == 150
        assert DeviceCounter.objects.get(pk=1).next_value == 200

    def test_operational_error_contains_serialization_failure(self):
        excpt = None
        try:
            try:
                raise SerializationFailure()
            except SerializationFailure as error:
                raise OperationalError() from error
        except OperationalError as exc:
            excpt = exc

        assert isinstance(excpt, OperationalError)
        assert isinstance(excpt.__cause__, SerializationFailure)

    def test_is_serialization_failure_detects_context(self):
        excpt = None
        try:
            try:
                raise SerializationFailure()
            except SerializationFailure:
                raise OperationalError()
        except OperationalError as exc:
            excpt = exc

        assert isinstance(excpt, OperationalError)
        assert excpt.__cause__ is None
        assert isinstance(excpt.__context__, SerializationFailure)
        assert is_serialization_failure(excpt) #self.is_serialization_failure(excpt)

    def test_is_serialization_failure_detects_nested_cause(self):
        excpt = None

        try:
            try:
                raise SerializationFailure()
            except SerializationFailure as error:
                try:
                    raise DatabaseError() from error
                except DatabaseError as db_error:
                    raise OperationalError() from db_error

        except OperationalError as exc:
            excpt = exc

        assert isinstance(excpt, OperationalError)
        assert isinstance(excpt.__cause__, DatabaseError)
        assert isinstance(excpt.__cause__.__cause__, SerializationFailure)

        assert is_serialization_failure(excpt) #self.is_serialization_failure(excpt)

    def test_is_serialization_failure_returns_false_for_integrity_error(self):
        excpt = None
        try:
            raise IntegrityError()
        except IntegrityError as exc:
            excpt = exc    

        assert not is_serialization_failure(excpt) #self.is_serialization_failure(excpt) 

    def test_is_serialization_failure_returns_false_for_nested_integrity_error(self):
        excpt = None

        try:
            try:
                raise IntegrityError()
            except IntegrityError as error:
                raise OperationalError() from error

        except OperationalError as exc:
            excpt = exc

        assert isinstance(excpt, OperationalError)
        assert isinstance(excpt.__cause__, IntegrityError)
        assert not is_serialization_failure(excpt) #self.is_serialization_failure(excpt)

    def update_counter_2(self, attempts: list[int]) -> int:
        with transaction.atomic():
            counter = DeviceCounter.objects.get(pk=1).next_value
            attempts[0] += 1
            if attempts[0] == 1:
                try:
                    raise SerializationFailure("Serialization Erro")
                except SerializationFailure as error:
                    raise OperationalError("Operational Error::Serialization Erro") from error
            if attempts[0] == 2:
                DeviceCounter.objects.filter(pk=1).update(next_value = 200)
            return counter


    def test_retry_recognizes_wrapped_serialization_failure(self):
        attempts = [0,]

        next_value = self.call_retry(lambda: self.update_counter_2(attempts))

        assert attempts[0] == 2
        assert next_value == 100
        assert DeviceCounter.objects.get(pk=1).next_value == 200

    def update_counter_3(self, attempts: list[int]) -> int:
        with transaction.atomic():
            counter = DeviceCounter.objects.get(pk=1).next_value
            attempts[0] += 1
            if attempts[0] == 1:
                try:
                    raise IntegrityError("Integrity Erro")
                except IntegrityError as error:
                    raise OperationalError("Operational Error::Integrity Error") from error
            if attempts[0] == 2:
                DeviceCounter.objects.filter(pk=1).update(next_value = 200)
            return counter

    def test_retry_does_not_retry_wrapped_integrity_error(self):
        attempts = [0,]

        with self.assertRaisesRegex(OperationalError, "Operational Error::Integrity Error") as exc:
            self.call_retry(lambda: self.update_counter_3(attempts))

        assert isinstance(exc.exception, OperationalError)
        assert isinstance(exc.exception.__cause__, IntegrityError)
        assert attempts[0] == 1
        
class DeviceRealSerializationRetryTest(TransactionTestCase):
    
    def setUp(self):
        
        for i in range(5):
            DeviceCounter.objects.get_or_create(
                pk=i + 1,
                defaults={"next_value": 100}
            )
    
    @retry(times=3, exc_types=(Exception,))
    def call_retry(self, fn: Callable, call_back: Callable | None = None):
        return fn()
    
    def test_retry_restarts_transaction_after_real_serialization_failure(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL SERIALIZABLE isolation and serialization failures")
        barrier = Barrier(2)
        flag = [True, True]
        read_count = [0, 0]
        def transaction_1():
            close_old_connections()
            try:
                
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"
                                        )
                        counter1 = DeviceCounter.objects.get(pk=1).next_value
                        counter2 = DeviceCounter.objects.get(pk=2).next_value
                        read_count[0] += 1
                        if flag[0]:
                            flag[0] = False 
                            barrier.wait()
                        if (counter1 + counter2) >= 150:
                            DeviceCounter.objects.filter(pk=1).update(
                                                                        next_value=F("next_value") - 100
                                                                    )
            finally:
                close_old_connections()

        def transaction_2():
            close_old_connections()
            try:
                
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                                            "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"
                                        )
                        counter1 = DeviceCounter.objects.get(pk=1).next_value
                        counter2 = DeviceCounter.objects.get(pk=2).next_value
                        read_count[1] += 1
                        if flag[1]:
                            flag[1] = False
                            barrier.wait()
                        if (counter1 + counter2) >= 150:
                            DeviceCounter.objects.filter(pk=2).update(
                                                                        next_value=F("next_value") - 100
                                                                    )
            finally:
                close_old_connections()

        transaction_1_failed = False
        transaction_2_failed = False

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(lambda: self.call_retry(transaction_1))
            future_2 = executor.submit(lambda: self.call_retry(transaction_2))
            
            exc1 = None
            exc2 = None
            
            try:
                future_1.result(timeout=15)
            except OperationalError as error:
                transaction_1_failed = True
                exc1 = error

            try:
                future_2.result(timeout=15)
            except OperationalError as error:
                transaction_2_failed = True
                exc2 = error

        assert transaction_1_failed == False 
        assert transaction_2_failed == False
        assert exc1 is None
        assert exc2 is None
                
        counter1 = DeviceCounter.objects.get(pk=1).next_value
        counter2 = DeviceCounter.objects.get(pk=2).next_value

        assert (counter1, counter2) in [(0, 100), (100, 0)]

        assert tuple(read_count) in {(1, 2), (2, 1)}

    def test_retry_calls_callback_between_attempts(self):
        attemps = [0]

        def call_serializationfailure():
            raise SerializationFailure()

        def attems_up():
            attemps[0] += 1

        with self.assertRaises(SerializationFailure):
            self.call_retry(call_serializationfailure, attems_up)

        assert attemps[0] == 2

    
    def test_retry_stops_when_callback_raises_exception(self):
        attemps = [0]

        def call_serializationfailure():
            raise SerializationFailure()

        def attems_up():
            attemps[0] += 1
            raise ValueError()
            
        with self.assertRaises(ValueError):
            self.call_retry(call_serializationfailure, attems_up)

        assert attemps[0] == 1 

class ManufacturerModelTest(TestCase):

    def test_create_manufacturer(self):
        manufacturer = Manufacturer.objects.create(
            name="Dell",
            website="https://www.dell.com",
        )

        self.assertEqual(manufacturer.name, "Dell")
        self.assertEqual(manufacturer.website, "https://www.dell.com")
        self.assertEqual(str(manufacturer), "Dell")
        self.assertIsNotNone(manufacturer.created_at)
        self.assertIsNotNone(manufacturer.updated_at)

    def test_manufacturers_are_ordered_by_name_case_insensitive(self):
        Manufacturer.objects.create(name="Zebra")
        Manufacturer.objects.create(name="apple")
        Manufacturer.objects.create(name="Dell")

        manufacturers = list(Manufacturer.objects.all())

        self.assertEqual(
            [manufacturer.name for manufacturer in manufacturers],
            ["apple", "Dell", "Zebra"],
        )   

    def test_manufacturer_name_must_be_unique_case_insensitive(self):
        Manufacturer.objects.create(name="Dell")

        with self.assertRaises(IntegrityError):
            Manufacturer.objects.create(name="dell")

    def test_manufacturer_name_must_be_unique_after_trim(self):
        Manufacturer.objects.create(name="Dell")

        with self.assertRaises(IntegrityError):
            Manufacturer.objects.create(name=" Dell ")

    def test_manufacturer_name_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Manufacturer.objects.create(name="   ")

    def test_manufacturer_name_field_configuration(self):
        name_field = Manufacturer._meta.get_field("name")

        self.assertIsInstance(name_field, models.CharField)
        self.assertEqual(name_field.max_length, 100)
        self.assertFalse(name_field.blank)
        self.assertFalse(name_field.null)

    def test_manufacturer_website_field_configuration(self):
        website_field = Manufacturer._meta.get_field("website")

        self.assertIsInstance(website_field, models.URLField)
        self.assertEqual(website_field.max_length, 200)
        self.assertTrue(website_field.blank)
        self.assertFalse(website_field.null)

    def test_manufacturer_timestamp_fields_configuration(self):
        created_at_field = Manufacturer._meta.get_field("created_at")
        updated_at_field = Manufacturer._meta.get_field("updated_at")

        self.assertIsInstance(created_at_field, models.DateTimeField)
        self.assertTrue(created_at_field.auto_now_add)
        self.assertFalse(created_at_field.auto_now)

        self.assertIsInstance(updated_at_field, models.DateTimeField)
        self.assertTrue(updated_at_field.auto_now)
        self.assertFalse(updated_at_field.auto_now_add)

    def test_manufacturer_verbose_names(self):
        self.assertEqual(
            Manufacturer._meta.verbose_name,
            "Manufacturer",
        )
        self.assertEqual(
            Manufacturer._meta.verbose_name_plural,
            "Manufacturers",
        )

    def test_manufacturer_ordering_configuration(self):
        ordering = Manufacturer._meta.ordering

        self.assertIsInstance(ordering, list)
        self.assertEqual(len(ordering), 1)
        self.assertIsInstance(ordering[0], OrderBy)
        self.assertFalse(ordering[0].descending)
        self.assertIn("descending=False", str(ordering[0]))
        lower_expression = ordering[0].get_source_expressions()[0]

        self.assertIsInstance(lower_expression, Lower)

        trim_expression = lower_expression.get_source_expressions()[0]

        self.assertIsInstance(trim_expression, Trim)

        field_expression = trim_expression.get_source_expressions()[0]

        self.assertIsInstance(field_expression, F)
        self.assertEqual(field_expression.name, "name")

    def test_manufacturer_ordering_sql(self):
        queryset = Manufacturer.objects.all()
        sql = str(queryset.query)

        self.assertIn("LOWER", sql.upper())
        self.assertIn("TRIM", sql.upper())
        self.assertIn("ASC", sql.upper())

        sql, params = queryset.query.sql_with_params()
        self.assertEqual(params, ())

        self.assertIn(
                      str(queryset.query),
                      ( 
                      '''SELECT "inventory_manufacturer"."id", "inventory_manufacturer"."name", "inventory_manufacturer"."website", "inventory_manufacturer"."created_at", "inventory_manufacturer"."updated_at" FROM "inventory_manufacturer" ORDER BY LOWER(TRIM("inventory_manufacturer"."name")) ASC''',
                      '''SELECT "inventory_manufacturer"."id", "inventory_manufacturer"."name", "inventory_manufacturer"."website", "inventory_manufacturer"."created_at", "inventory_manufacturer"."updated_at" FROM "inventory_manufacturer" ORDER BY LOWER(TRIM("inventory_manufacturer"."name")) ASC''',
                      )
        )
        
        self.assertIn(sql, 
                      ( 
                        '''SELECT "inventory_manufacturer"."id", "inventory_manufacturer"."name", "inventory_manufacturer"."website", "inventory_manufacturer"."created_at", "inventory_manufacturer"."updated_at" FROM "inventory_manufacturer" ORDER BY LOWER(TRIM("inventory_manufacturer"."name")) ASC''',
                        '''SELECT "inventory_manufacturer"."id", "inventory_manufacturer"."name", "inventory_manufacturer"."website", "inventory_manufacturer"."created_at", "inventory_manufacturer"."updated_at" FROM "inventory_manufacturer" ORDER BY LOWER(TRIM("inventory_manufacturer"."name")) ASC''',
                        )
                              )
        ordering = Manufacturer._meta.ordering
        assert str(ordering) == '[OrderBy(Lower(Trim(F(name))), descending=False)]'
        assert str(type(ordering)) == "<class 'list'>"
        first = ordering[0]
        assert str(first) == 'OrderBy(Lower(Trim(F(name))), descending=False)'
        lower_expression = first.expression
        assert str(lower_expression) == 'Lower(Trim(F(name)))'
        assert str(type(first)) == "<class 'django.db.models.expressions.OrderBy'>"
        assert str(type(lower_expression)) == "<class 'django.db.models.functions.text.Lower'>"
        lower_expressions = ordering[0].get_source_expressions()
        assert str(lower_expressions) == '[Lower(Trim(F(name)))]'
        assert str(type(lower_expressions)) == "<class 'list'>"
        trim_expression = lower_expression.get_source_expressions()
        assert str(type(trim_expression)) == "<class 'list'>"
        assert str(type(trim_expression[0])) == "<class 'django.db.models.functions.text.Trim'>"
        assert str(trim_expression) == '[Trim(F(name))]'
        assert str(trim_expression[0]) == 'Trim(F(name))'
        f_expression = trim_expression[0].get_source_expressions()
        assert str(f_expression) == '[F(name)]'
        assert str(f_expression[0]) == 'F(name)'
        assert str(type(f_expression)) == "<class 'list'>"
        assert str(type(f_expression[0])) == "<class 'django.db.models.expressions.F'>"
        assert str(f_expression[0].name) == 'name'

    def test_manufacturer_constraints_configuration(self):
        constraints = Manufacturer._meta.constraints
        self.assertEqual(
        str(constraints),
        r"[<CheckConstraint: condition=GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0) name='manufacturer_name_not_blank'>, <UniqueConstraint: expressions=(Lower(Trim(F(name))),) name='unique_manufacturer_name_ci'>]"
    )
        self.assertEqual(str(type(constraints)), "<class 'list'>")
        self.assertEqual(len(constraints), 2)

        check_constraint = constraints[0]
        self.assertEqual(str(check_constraint), r"<CheckConstraint: condition=GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0) name='manufacturer_name_not_blank'>")

        self.assertIsInstance(check_constraint, models.CheckConstraint)
        self.assertEqual(
            check_constraint.name,
            "manufacturer_name_not_blank",
        )
        condition = check_constraint.condition
        self.assertEqual(str(condition), r"GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0)")
        self.assertIsInstance(condition, GreaterThan)
        condition_expressions = condition.get_source_expressions()
        self.assertEqual(len(condition_expressions), 1)
        left_expression = condition_expressions[0]
        
        self.assertEqual(str(condition_expressions), r"[Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value('')))]")
        self.assertEqual(str(type(condition_expressions)), "<class 'list'>")
        self.assertEqual(str(left_expression), r"Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value('')))")
        self.assertEqual(str(type(left_expression)), "<class 'django.db.models.functions.text.Length'>")
        self.assertIsInstance(left_expression, Length)
        self.assertIn(", 0)", str(condition))
        self.assertEqual(condition.rhs, 0)
        self.assertEqual(type(condition.rhs), int)
        self.assertEqual(str(type(condition.rhs)), "<class 'int'>")
        self.assertIsInstance(condition.rhs, int)
        self.assertIsInstance(left_expression, Length)
        length_expressions = left_expression.get_source_expressions()
        self.assertEqual(len(length_expressions), 1)
        self.assertEqual(str(length_expressions), r"[Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))]")
        self.assertEqual(str(type(length_expressions)), "<class 'list'>")
        self.assertIsInstance(length_expressions, list)
        replace_expression = length_expressions[0]
        self.assertEqual(str(replace_expression), r"Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))")
        self.assertEqual(str(type(replace_expression)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertIsInstance(replace_expression, Replace)

        replace_expressions = replace_expression.get_source_expressions()

        self.assertEqual(len(replace_expressions), 3)
        self.assertEqual(str(replace_expressions), "[Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\\t'), Value('')), Value('\\n'), Value('')), Value('\\r'), Value('')), Value('\\x0c'), Value('')), Value('\\x0b'), Value('')]")
        self.assertEqual(str(type(replace_expressions)), "<class 'list'>")
        self.assertIsInstance(replace_expressions, list)

        inner_replace_expression = replace_expressions[0]
        self.assertEqual(str(inner_replace_expression), r"Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value(''))")
        self.assertEqual(str(type(inner_replace_expression)), "<class 'django.db.models.functions.text.Replace'>")
        search_value = replace_expressions[1]
        self.assertEqual(str(search_value), r"Value('\x0b')")
        self.assertEqual(str(type(search_value)), "<class 'django.db.models.expressions.Value'>")
        replacement_value = replace_expressions[2]
        self.assertEqual(str(replacement_value), "Value('')")
        self.assertEqual(str(type(replacement_value)), "<class 'django.db.models.expressions.Value'>")
        self.assertIsInstance(inner_replace_expression, Replace)
        self.assertIsInstance(search_value, Value)
        self.assertIsInstance(replacement_value, Value)

        self.assertEqual(search_value.value, "\x0b")
        self.assertEqual(replacement_value.value, "")
        replace_expression_2 = inner_replace_expression

        self.assertEqual(str(replace_expression_2), "Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\\t'), Value('')), Value('\\n'), Value('')), Value('\\r'), Value('')), Value('\\x0c'), Value(''))")
        self.assertEqual(str(type(replace_expression_2)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertIsInstance(replace_expression_2, Replace)

        replace_expressions_2 = replace_expression_2.get_source_expressions()

        self.assertEqual(len(replace_expressions_2), 3)
        self.assertEqual(str(type(replace_expressions_2)), "<class 'list'>")
        self.assertIsInstance(replace_expressions_2, list)

        inner_replace_expression_2 = replace_expressions_2[0]
        search_value_2 = replace_expressions_2[1]
        replacement_value_2 = replace_expressions_2[2]

        self.assertEqual(str(inner_replace_expression_2), "Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\\t'), Value('')), Value('\\n'), Value('')), Value('\\r'), Value(''))")
        self.assertEqual(str(search_value_2), "Value('\\x0c')")
        self.assertEqual(str(replacement_value_2), "Value('')")

        self.assertEqual(str(type(inner_replace_expression_2)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertEqual(str(type(search_value_2)), "<class 'django.db.models.expressions.Value'>")
        self.assertEqual(str(type(replacement_value_2)), "<class 'django.db.models.expressions.Value'>")

        self.assertIsInstance(inner_replace_expression_2, Replace)
        self.assertIsInstance(search_value_2, Value)
        self.assertIsInstance(replacement_value_2, Value)

        self.assertEqual(search_value_2.value, "\x0c")
        self.assertEqual(replacement_value_2.value, "")

        replace_expression_3 = inner_replace_expression_2

        self.assertEqual(str(replace_expression_3), "Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\\t'), Value('')), Value('\\n'), Value('')), Value('\\r'), Value(''))")
        self.assertEqual(str(type(replace_expression_3)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertIsInstance(replace_expression_3, Replace)

        replace_expressions_3 = replace_expression_3.get_source_expressions()

        self.assertEqual(len(replace_expressions_3), 3)
        self.assertEqual(str(type(replace_expressions_3)), "<class 'list'>")
        self.assertIsInstance(replace_expressions_3, list)

        inner_replace_expression_3 = replace_expressions_3[0]
        search_value_3 = replace_expressions_3[1]
        replacement_value_3 = replace_expressions_3[2]

        self.assertEqual(str(inner_replace_expression_3), "Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\\t'), Value('')), Value('\\n'), Value(''))")
        self.assertEqual(str(search_value_3), "Value('\\r')")
        self.assertEqual(str(replacement_value_3), "Value('')")

        self.assertEqual(str(type(inner_replace_expression_3)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertEqual(str(type(search_value_3)), "<class 'django.db.models.expressions.Value'>")
        self.assertEqual(str(type(replacement_value_3)), "<class 'django.db.models.expressions.Value'>")

        self.assertIsInstance(inner_replace_expression_3, Replace)
        self.assertIsInstance(search_value_3, Value)
        self.assertIsInstance(replacement_value_3, Value)

        self.assertEqual(search_value_3.value, "\r")
        self.assertEqual(replacement_value_3.value, "")

        replace_expression_4 = inner_replace_expression_3

        self.assertEqual(str(replace_expression_4), "Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\\t'), Value('')), Value('\\n'), Value(''))")
        self.assertEqual(str(type(replace_expression_4)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertIsInstance(replace_expression_4, Replace)

        replace_expressions_4 = replace_expression_4.get_source_expressions()

        self.assertEqual(len(replace_expressions_4), 3)
        self.assertEqual(str(type(replace_expressions_4)), "<class 'list'>")
        self.assertIsInstance(replace_expressions_4, list)

        inner_replace_expression_4 = replace_expressions_4[0]
        search_value_4 = replace_expressions_4[1]
        replacement_value_4 = replace_expressions_4[2]

        self.assertEqual(str(inner_replace_expression_4), "Replace(Replace(F(name), Value(' '), Value('')), Value('\\t'), Value(''))")
        self.assertEqual(str(search_value_4), "Value('\\n')")
        self.assertEqual(str(replacement_value_4), "Value('')")

        self.assertEqual(str(type(inner_replace_expression_4)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertEqual(str(type(search_value_4)), "<class 'django.db.models.expressions.Value'>")
        self.assertEqual(str(type(replacement_value_4)), "<class 'django.db.models.expressions.Value'>")

        self.assertIsInstance(inner_replace_expression_4, Replace)
        self.assertIsInstance(search_value_4, Value)
        self.assertIsInstance(replacement_value_4, Value)

        self.assertEqual(search_value_4.value, "\n")
        self.assertEqual(replacement_value_4.value, "")

        replace_expression_5 = inner_replace_expression_4

        self.assertEqual(str(replace_expression_5), "Replace(Replace(F(name), Value(' '), Value('')), Value('\\t'), Value(''))")
        self.assertEqual(str(type(replace_expression_5)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertIsInstance(replace_expression_5, Replace)

        replace_expressions_5 = replace_expression_5.get_source_expressions()

        self.assertEqual(len(replace_expressions_5), 3)
        self.assertEqual(str(type(replace_expressions_5)), "<class 'list'>")
        self.assertIsInstance(replace_expressions_5, list)

        inner_replace_expression_5 = replace_expressions_5[0]
        search_value_5 = replace_expressions_5[1]
        replacement_value_5 = replace_expressions_5[2]

        self.assertEqual(str(inner_replace_expression_5), "Replace(F(name), Value(' '), Value(''))")
        self.assertEqual(str(search_value_5), "Value('\\t')")
        self.assertEqual(str(replacement_value_5), "Value('')")

        self.assertEqual(str(type(inner_replace_expression_5)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertEqual(str(type(search_value_5)), "<class 'django.db.models.expressions.Value'>")
        self.assertEqual(str(type(replacement_value_5)), "<class 'django.db.models.expressions.Value'>")

        self.assertIsInstance(inner_replace_expression_5, Replace)
        self.assertIsInstance(search_value_5, Value)
        self.assertIsInstance(replacement_value_5, Value)

        self.assertEqual(search_value_5.value, "\t")
        self.assertEqual(replacement_value_5.value, "")

        replace_expression_6 = inner_replace_expression_5

        self.assertEqual(str(replace_expression_6), "Replace(F(name), Value(' '), Value(''))")
        self.assertEqual(str(type(replace_expression_6)), "<class 'django.db.models.functions.text.Replace'>")
        self.assertIsInstance(replace_expression_6, Replace)

        replace_expressions_6 = replace_expression_6.get_source_expressions()

        self.assertEqual(len(replace_expressions_6), 3)
        self.assertEqual(str(type(replace_expressions_6)), "<class 'list'>")
        self.assertIsInstance(replace_expressions_6, list)

        field_expression = replace_expressions_6[0]
        search_value_6 = replace_expressions_6[1]
        replacement_value_6 = replace_expressions_6[2]

        self.assertEqual(str(field_expression), "F(name)")
        self.assertEqual(str(search_value_6), "Value(' ')")
        self.assertEqual(str(replacement_value_6), "Value('')")

        self.assertEqual(str(type(field_expression)), "<class 'django.db.models.expressions.F'>")
        self.assertEqual(str(type(search_value_6)), "<class 'django.db.models.expressions.Value'>")
        self.assertEqual(str(type(replacement_value_6)), "<class 'django.db.models.expressions.Value'>")

        self.assertIsInstance(field_expression, F)
        self.assertIsInstance(search_value_6, Value)
        self.assertIsInstance(replacement_value_6, Value)

        self.assertEqual(field_expression.name, "name")
        self.assertEqual(search_value_6.value, " ")
        self.assertEqual(replacement_value_6.value, "")

        unique_constraint = constraints[1]

        self.assertEqual(str(unique_constraint), "<UniqueConstraint: expressions=(Lower(Trim(F(name))),) name='unique_manufacturer_name_ci'>")
        self.assertEqual(str(type(unique_constraint)), "<class 'django.db.models.constraints.UniqueConstraint'>")
        self.assertIsInstance(unique_constraint, models.UniqueConstraint)

        self.assertEqual(unique_constraint.name, "unique_manufacturer_name_ci")
        self.assertEqual(unique_constraint.fields, ())
        self.assertEqual(unique_constraint.condition, None)
        self.assertEqual(unique_constraint.deferrable, None)
        self.assertEqual(unique_constraint.include, ())
        self.assertEqual(unique_constraint.opclasses, ())
        self.assertEqual(unique_constraint.nulls_distinct, None)

        unique_expressions = unique_constraint.expressions

        self.assertEqual(len(unique_expressions), 1)
        self.assertEqual(str(unique_expressions), "(Lower(Trim(F(name))),)")
        self.assertEqual(str(type(unique_expressions)), "<class 'tuple'>")
        self.assertIsInstance(unique_expressions, tuple)

        lower_expression = unique_expressions[0]

        self.assertEqual(str(lower_expression), "Lower(Trim(F(name)))")
        self.assertEqual(str(type(lower_expression)), "<class 'django.db.models.functions.text.Lower'>")
        self.assertIsInstance(lower_expression, Lower)

        lower_expressions = lower_expression.get_source_expressions()

        self.assertEqual(len(lower_expressions), 1)
        self.assertEqual(str(lower_expressions), "[Trim(F(name))]")
        self.assertEqual(str(type(lower_expressions)), "<class 'list'>")
        self.assertIsInstance(lower_expressions, list)

        trim_expression = lower_expressions[0]

        self.assertEqual(str(trim_expression), "Trim(F(name))")
        self.assertEqual(str(type(trim_expression)), "<class 'django.db.models.functions.text.Trim'>")
        self.assertIsInstance(trim_expression, Trim)

        trim_expressions = trim_expression.get_source_expressions()

        self.assertEqual(len(trim_expressions), 1)
        self.assertEqual(str(trim_expressions), "[F(name)]")
        self.assertEqual(str(type(trim_expressions)), "<class 'list'>")
        self.assertIsInstance(trim_expressions, list)

        unique_field_expression = trim_expressions[0]

        self.assertEqual(str(unique_field_expression), "F(name)")
        self.assertEqual(str(type(unique_field_expression)), "<class 'django.db.models.expressions.F'>")
        self.assertIsInstance(unique_field_expression, F)

        self.assertEqual(unique_field_expression.name, "name")

        unique_source_expressions = unique_constraint.expressions

        self.assertEqual(len(unique_source_expressions), 1)
        self.assertEqual(str(unique_source_expressions), "(Lower(Trim(F(name))),)")
        self.assertEqual(str(type(unique_source_expressions)), "<class 'tuple'>")
        self.assertIsInstance(unique_source_expressions, tuple)
        self.assertIsInstance(unique_source_expressions[0], Lower)
        self.assertEqual(str(unique_source_expressions[0]), "Lower(Trim(F(name)))")

        lower_source_expressions = unique_source_expressions[0].get_source_expressions()

        self.assertEqual(len(lower_source_expressions), 1)
        self.assertEqual(
            str(lower_source_expressions),
            "[Trim(F(name))]",
        )
        self.assertEqual(
            str(type(lower_source_expressions)),
            "<class 'list'>",
        )
        self.assertIsInstance(lower_source_expressions, list)

        trim_expression = lower_source_expressions[0]

        self.assertEqual(
            str(trim_expression),
            "Trim(F(name))",
        )
        self.assertEqual(
            str(type(trim_expression)),
            "<class 'django.db.models.functions.text.Trim'>",
        )
        self.assertIsInstance(trim_expression, Trim)

        trim_source_expressions = trim_expression.get_source_expressions()

        self.assertEqual(len(trim_source_expressions), 1)
        self.assertEqual(
            str(trim_source_expressions),
            "[F(name)]",
        )
        self.assertEqual(
            str(type(trim_source_expressions)),
            "<class 'list'>",
        )
        self.assertIsInstance(trim_source_expressions, list)

        field_expression = trim_source_expressions[0]

        self.assertEqual(
            str(field_expression),
            "F(name)",
        )
        self.assertEqual(
            str(type(field_expression)),
            "<class 'django.db.models.expressions.F'>",
        )
        self.assertIsInstance(field_expression, F)
        self.assertEqual(field_expression.name, "name")
        self.assertEqual(str(field_expression.name), "name")
        self.assertEqual(type(field_expression.name), str)
        self.assertIsInstance(field_expression.name, str)

        self.assertEqual(unique_constraint.name, "unique_manufacturer_name_ci")
        self.assertEqual(str(unique_constraint.name), "unique_manufacturer_name_ci")
        self.assertIsInstance(unique_constraint.name, str)

        self.assertEqual(unique_constraint.fields, ())
        self.assertIsInstance(unique_constraint.fields, tuple)

        self.assertIsNone(unique_constraint.condition)
        self.assertIsNone(unique_constraint.deferrable)
        self.assertEqual(unique_constraint.include, ())
        self.assertEqual(unique_constraint.opclasses, ())
        self.assertIsNone(unique_constraint.nulls_distinct)

        self.assertFalse(unique_constraint.violation_error_message == "")
        self.assertIsInstance(
                                unique_constraint.violation_error_message,
                                Promise,
                            )
        self.assertEqual(
                            str(unique_constraint.violation_error_message),
                            "Constraint “%(name)s” is violated.",
                        )
        self.assertEqual(
                            type(unique_constraint.violation_error_message).__name__,
                            "__proxy__",
                        )
        self.assertIsNone(unique_constraint.violation_error_code)

        self.assertFalse(unique_constraint.deconstruct() is None)
        self.assertIsInstance(unique_constraint.deconstruct(), tuple)
        self.assertEqual(len(unique_constraint.deconstruct()), 3)

        deconstructed = unique_constraint.deconstruct()
        self.assertEqual(str(deconstructed), "('django.db.models.UniqueConstraint', (Lower(Trim(F(name))),), {'name': 'unique_manufacturer_name_ci'})")
        self.assertEqual(str(type(deconstructed)), "<class 'tuple'>")
        self.assertIsInstance(deconstructed, tuple)
        self.assertEqual(type(deconstructed), tuple)
        self.assertEqual(len(deconstructed), 3)

        path = deconstructed[0]
        self.assertEqual(path, "django.db.models.UniqueConstraint")
        self.assertEqual(type(path), str)
        self.assertIsInstance(path, str)

        self.assertEqual(str(type(deconstructed[0])), "<class 'str'>")
        self.assertIsInstance(deconstructed[0], str)
        self.assertEqual(str(deconstructed[0]), "django.db.models.UniqueConstraint")

        args = deconstructed[1]

        self.assertIsInstance(args, tuple)
        self.assertEqual(type(args), tuple)
        self.assertEqual(len(args), 1)
        self.assertEqual(str(args), "(Lower(Trim(F(name))),)")

        args_expression = args[0]

        self.assertIsInstance(args_expression, Lower)
        self.assertEqual(type(args_expression), Lower)
        self.assertEqual(str(args_expression), "Lower(Trim(F(name)))")

        self.assertIsInstance(args_expression, Lower)
        self.assertEqual(type(args_expression), Lower)
        self.assertEqual(str(args_expression), "Lower(Trim(F(name)))")

        self.assertEqual(args_expression.function, "LOWER")
        self.assertEqual(type(args_expression.function), str)
        self.assertIsInstance(args_expression.function, str)

        self.assertEqual(str(args_expression.get_source_expressions()), "[Trim(F(name))]")
        self.assertEqual(str(type(args_expression.get_source_expressions())), "<class 'list'>")
        self.assertIsInstance(args_expression.get_source_expressions(), list)
        
        self.assertEqual(args_expression.function, "LOWER")
        self.assertEqual(type(args_expression.function), str)
        self.assertIsInstance(args_expression.function, str)

        lower_source_expressions = args_expression.get_source_expressions()

        self.assertIsInstance(lower_source_expressions, list)
        self.assertEqual(type(lower_source_expressions), list)
        self.assertEqual(len(lower_source_expressions), 1)
        self.assertEqual(str(lower_source_expressions), "[Trim(F(name))]")

        trim_expression = lower_source_expressions[0]

        self.assertIsInstance(trim_expression, Trim)
        self.assertEqual(type(trim_expression), Trim)
        self.assertEqual(str(trim_expression), "Trim(F(name))")

        constructor_args = args_expression._constructor_args
        self.assertEqual(str(constructor_args), "((Trim(F(name)),), {})")
        self.assertIsInstance(constructor_args, tuple)
        self.assertEqual(type(constructor_args), tuple)
        self.assertEqual(len(constructor_args), 2)

        constructor_positional_args = constructor_args[0]

        self.assertIsInstance(constructor_positional_args, tuple)
        self.assertEqual(type(constructor_positional_args), tuple)
        self.assertEqual(len(constructor_positional_args), 1)
        self.assertEqual(str(constructor_positional_args), "(Trim(F(name)),)")

        constructor_keyword_args = constructor_args[1]

        self.assertIsInstance(constructor_keyword_args, dict)
        self.assertEqual(type(constructor_keyword_args), dict)
        self.assertEqual(len(constructor_keyword_args), 0)
        self.assertEqual(constructor_keyword_args, {})

        self.assertEqual(str(args_expression.__dict__),
                "{'_constructor_args': ((Trim(F(name)),), {}), 'source_expressions': [Trim(F(name))], 'extra': {}}")
        source_expressions = args_expression.source_expressions
        self.assertEqual(str(source_expressions), "[Trim(F(name))]")
        self.assertIsInstance(source_expressions, list)
        self.assertEqual(type(source_expressions), list)
        self.assertEqual(len(source_expressions), 1)

        extra = args_expression.extra
        self.assertEqual(str(extra), "{}")
        self.assertIsInstance(extra, dict)
        self.assertEqual(type(extra), dict)
        self.assertEqual(len(extra), 0)

        self.assertIsInstance(trim_expression, Trim)
        self.assertEqual(type(trim_expression), Trim)
        self.assertEqual(str(trim_expression), "Trim(F(name))")

        self.assertEqual(trim_expression.function, "TRIM")
        self.assertEqual(type(trim_expression.function), str)
        self.assertIsInstance(trim_expression.function, str)

        trim_source_expressions = trim_expression.get_source_expressions()

        self.assertEqual(str(trim_expression._constructor_args), "(('name',), {})")
        self.assertEqual(str(type(trim_expression._constructor_args)), "<class 'tuple'>")
        self.assertIsInstance(trim_expression._constructor_args, tuple)
                
        self.assertEqual(str(trim_expression.__dict__), "{'_constructor_args': (('name',), {}), 'source_expressions': [F(name)], 'extra': {}}")

        self.assertIsInstance(trim_source_expressions, list)
        self.assertEqual(type(trim_source_expressions), list)
        self.assertEqual(len(trim_source_expressions), 1)
        self.assertEqual(str(trim_source_expressions), "[F(name)]")

        field_expression = trim_source_expressions[0]

        self.assertIsInstance(field_expression, F)
        self.assertEqual(type(field_expression), F)
        self.assertEqual(str(field_expression), "F(name)")

        trim_constructor_args = trim_expression._constructor_args
        self.assertEqual(str(trim_constructor_args), "(('name',), {})")
        self.assertIsInstance(trim_constructor_args, tuple)

        self.assertIsInstance(trim_constructor_args, tuple)
        self.assertEqual(type(trim_constructor_args), tuple)
        self.assertEqual(len(trim_constructor_args), 2)

        trim_constructor_positional_args = trim_constructor_args[0]

        self.assertIsInstance(trim_constructor_positional_args, tuple)
        self.assertEqual(type(trim_constructor_positional_args), tuple)
        self.assertEqual(len(trim_constructor_positional_args), 1)

        self.assertEqual(trim_constructor_positional_args[0], "name")
        self.assertEqual(type(trim_constructor_positional_args[0]), str)
        self.assertIsInstance(trim_constructor_positional_args[0], str)

        trim_constructor_keyword_args = trim_constructor_args[1]

        self.assertIsInstance(trim_constructor_keyword_args, dict)
        self.assertEqual(type(trim_constructor_keyword_args), dict)
        self.assertEqual(len(trim_constructor_keyword_args), 0)
        self.assertEqual(trim_constructor_keyword_args, {})

        field_expression = trim_source_expressions[0]
        self.assertIsInstance(field_expression, F)
        self.assertEqual(type(field_expression), F)
        self.assertEqual(str(field_expression), "F(name)")

        self.assertEqual(field_expression.name, "name")
        self.assertEqual(type(field_expression.name), str)
        self.assertIsInstance(field_expression.name, str)

        self.assertEqual(field_expression.__dict__, {
            "_constructor_args": (("name",), {}),
            "name": "name",
        })
        field_constructor_name = field_expression.name
        self.assertEqual(field_constructor_name, "name")
        self.assertIsInstance(field_constructor_name, str)
                
        field_constructor_args = field_expression._constructor_args

        self.assertIsInstance(field_constructor_args, tuple)
        self.assertEqual(type(field_constructor_args), tuple)
        self.assertEqual(len(field_constructor_args), 2)

        field_constructor_positional_args = field_constructor_args[0]

        self.assertIsInstance(field_constructor_positional_args, tuple)
        self.assertEqual(type(field_constructor_positional_args), tuple)
        self.assertEqual(len(field_constructor_positional_args), 1)

        self.assertEqual(field_constructor_positional_args[0], "name")
        self.assertEqual(type(field_constructor_positional_args[0]), str)
        self.assertIsInstance(field_constructor_positional_args[0], str)

        field_constructor_keyword_args = field_constructor_args[1]

        self.assertIsInstance(field_constructor_keyword_args, dict)
        self.assertEqual(type(field_constructor_keyword_args), dict)
        self.assertEqual(len(field_constructor_keyword_args), 0)
        self.assertEqual(field_constructor_keyword_args, {})

        kwargs = deconstructed[2]

        self.assertIsInstance(kwargs, dict)
        self.assertEqual(type(kwargs), dict)
        self.assertEqual(len(kwargs), 1)
        self.assertEqual(kwargs, {
            "name": "unique_manufacturer_name_ci",
        })

        kwargs_keys = kwargs.keys()
        dict_keys = type({}.keys())
        self.assertIsInstance(kwargs_keys, dict_keys)
        self.assertEqual(type(kwargs_keys), dict_keys)
        self.assertEqual(len(kwargs_keys), 1)
        self.assertEqual(list(kwargs_keys), ["name"])
        self.assertIsInstance(kwargs_keys, abc.KeysView)
        kwargs_name = kwargs["name"]

        self.assertEqual(kwargs_name, "unique_manufacturer_name_ci")
        self.assertEqual(type(kwargs_name), str)
        self.assertIsInstance(kwargs_name, str)

        self.assertEqual(kwargs.get("name"), "unique_manufacturer_name_ci")
        self.assertIsNone(kwargs.get("condition"))
        self.assertIsNone(kwargs.get("deferrable"))

        self.assertEqual(
                            deconstructed[0],
                            "django.db.models.UniqueConstraint",
                        )
        self.assertEqual(
                            deconstructed[1],
                            unique_constraint.expressions,
                        )
        self.assertEqual(
                            deconstructed[2]["name"],
                            unique_constraint.name,
                        )
        self.assertEqual(len(deconstructed[1]), 1)
        self.assertEqual(len(deconstructed[2]), 1)

        restored_constraint = UniqueConstraint(
                                                    *deconstructed[1],
                                                    **deconstructed[2],
                                                )
        
        self.assertIsInstance(restored_constraint, UniqueConstraint)
        self.assertEqual(type(restored_constraint), UniqueConstraint)

        self.assertEqual(restored_constraint.name, "unique_manufacturer_name_ci")
        self.assertEqual(restored_constraint.name, unique_constraint.name)
        self.assertEqual(len(restored_constraint.expressions), 1)
        self.assertEqual(len(unique_constraint.expressions), 1)
        self.assertIsInstance(restored_constraint.expressions[0], Lower)
        self.assertEqual(type(restored_constraint.expressions[0]), Lower)

        self.assertEqual(
                            restored_constraint.name,
                            unique_constraint.name,
                        )
        self.assertEqual(
                            restored_constraint.expressions,
                            unique_constraint.expressions,
                        )
        self.assertEqual(
                            str(restored_constraint),
                            str(unique_constraint),
                        )
        self.assertEqual(
                            str(restored_constraint.expressions[0]),
                            "Lower(Trim(F(name)))",
                        )

        self.assertEqual(
                            restored_constraint.expressions,
                            unique_constraint.expressions,
                        )

        self.assertEqual(
                            str(restored_constraint),
                            str(unique_constraint),
                        )

        check_constraint = constraints[0]
        check_deconstructed = check_constraint.deconstruct()

        self.assertIsInstance(check_deconstructed, tuple)
        self.assertEqual(type(check_deconstructed), tuple)
        self.assertEqual(len(check_deconstructed), 3)

        check_path = check_deconstructed[0]

        self.assertEqual(
            check_path,
            "django.db.models.CheckConstraint",
        )
        self.assertEqual(type(check_path), str)
        self.assertIsInstance(check_path, str)

        check_args = check_deconstructed[1]

        self.assertIsInstance(check_args, tuple)
        self.assertEqual(type(check_args), tuple)
        self.assertEqual(len(check_args), 0)
        self.assertEqual(check_args, ())

        check_kwargs = check_deconstructed[2]
        self.assertEqual(str(check_kwargs), r"{'name': 'manufacturer_name_not_blank', 'condition': GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0)}")

        self.assertIsInstance(check_kwargs, dict)
        self.assertEqual(type(check_kwargs), dict)
        self.assertEqual(len(check_kwargs), 2)

        check_kwargs_keys = check_kwargs.keys()

        self.assertIsInstance(check_kwargs_keys, abc.KeysView)
        self.assertEqual(type(check_kwargs_keys), dict_keys)
        self.assertEqual(len(check_kwargs_keys), 2)
        self.assertEqual(set(check_kwargs_keys), {"name", "condition"})
        check_kwargs_name = check_kwargs["name"]

        self.assertEqual(check_kwargs_name, "manufacturer_name_not_blank")
        self.assertEqual(type(check_kwargs_name), str)
        self.assertIsInstance(check_kwargs_name, str)

        self.assertEqual(check_kwargs_name, check_constraint.name)
        check_kwargs_condition = check_kwargs["condition"]
        self.assertEqual(str(check_kwargs_condition), r"GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0)")
        self.assertIsInstance(check_kwargs_condition, GreaterThan)
        self.assertEqual(type(check_kwargs_condition), GreaterThan)
        self.assertEqual(
            str(check_kwargs_condition),
            str(check_constraint.condition),
        )

        self.assertIsInstance(check_kwargs_condition, GreaterThan)
        self.assertEqual(type(check_kwargs_condition), GreaterThan)

        self.assertEqual(
            str(check_kwargs_condition),
            str(check_constraint.condition),
        )

        self.assertEqual(check_kwargs_condition.lookup_name, "gt")
        self.assertEqual(type(check_kwargs_condition.lookup_name), str)
        self.assertIsInstance(check_kwargs_condition.lookup_name, str)

        check_condition_source_expressions = (
            check_kwargs_condition.get_source_expressions()
        )

        self.assertEqual(str(check_condition_source_expressions), r"[Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value('')))]")
        self.assertEqual(str(type(check_condition_source_expressions)), "<class 'list'>")
        self.assertEqual((len(check_condition_source_expressions)), 1)

        self.assertEqual(str(check_kwargs_condition.__dict__), r"{'_constructor_args': ((Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0), {}), 'lhs': Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 'rhs': 0, 'bilateral_transforms': [], 'output_field': <django.db.models.fields.BooleanField>}")

        check_condition_lhs = check_kwargs_condition.lhs

        self.assertIsInstance(check_condition_lhs, Length)
        self.assertEqual(type(check_condition_lhs), Length)

        self.assertEqual(
            str(check_condition_lhs),
            str(check_constraint.condition.lhs),
        )
        self.assertIs(
                        check_condition_lhs,
                        check_constraint.condition.lhs,
                    )

        check_condition_rhs = check_kwargs_condition.rhs

        self.assertEqual(check_condition_rhs, 0)
        self.assertEqual(type(check_condition_rhs), int)
        self.assertIsInstance(check_condition_rhs, int)

        check_condition_bilateral_transforms = (
            check_kwargs_condition.bilateral_transforms
        )

        self.assertIsInstance(check_condition_bilateral_transforms, list)
        self.assertEqual(type(check_condition_bilateral_transforms), list)
        self.assertEqual(len(check_condition_bilateral_transforms), 0)
        self.assertEqual(check_condition_bilateral_transforms, [])

        self.assertEqual(str(check_kwargs_condition.output_field), "<django.db.models.fields.BooleanField>")
        self.assertEqual(str(type(check_kwargs_condition.output_field)), "<class 'django.db.models.fields.BooleanField'>")
        output_field = check_kwargs_condition.output_field

        self.assertIsInstance(output_field, models.Field)
        self.assertIsNone(output_field.name)
        self.assertFalse(output_field.primary_key)
        self.assertFalse(output_field.blank)
        self.assertFalse(output_field.null)
        self.assertTrue(output_field.editable)
        self.assertTrue(output_field.serialize)
        self.assertIsNone(output_field.max_length)
        self.assertEqual(str(check_kwargs_condition._constructor_args), r"((Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0), {})")
        self.assertEqual(str(type(check_kwargs_condition._constructor_args)), "<class 'tuple'>")
        self.assertIsInstance(check_kwargs_condition._constructor_args, tuple)
                
        check_condition_output_field = check_kwargs_condition.output_field
        self.assertEqual(str(check_condition_output_field), "<django.db.models.fields.BooleanField>")
        self.assertIsInstance(check_condition_output_field, django.db.models.fields.BooleanField)

        self.assertIsInstance(check_condition_output_field, models.BooleanField)
        self.assertEqual(type(check_condition_output_field), models.BooleanField) 

        self.assertIsNone(check_condition_output_field.name)
        self.assertIsNone(check_condition_output_field.verbose_name)

        self.assertFalse(check_condition_output_field.primary_key)
        self.assertFalse(check_condition_output_field.blank)
        self.assertFalse(check_condition_output_field.null)

        self.assertIsNone(check_condition_output_field.remote_field)
        self.assertFalse(check_condition_output_field.is_relation)

        self.assertTrue(check_condition_output_field.editable)
        self.assertTrue(check_condition_output_field.serialize)

        self.assertIsNone(check_condition_output_field.db_column)
        self.assertFalse(check_condition_output_field.db_index)
        self.assertFalse(check_condition_output_field.auto_created)

        greater_constructor_args = check_kwargs_condition._constructor_args
        self.assertEqual(str(greater_constructor_args), r"((Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0), {})")

        self.assertIsInstance(greater_constructor_args, tuple)
        self.assertEqual(type(greater_constructor_args), tuple)
        self.assertEqual(len(greater_constructor_args), 2)

        greater_positional_args = greater_constructor_args[0]
        self.assertEqual(str(greater_positional_args), r"(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0)")

        self.assertIsInstance(greater_positional_args, tuple)
        self.assertEqual(type(greater_positional_args), tuple)
        self.assertEqual(len(greater_positional_args), 2)
        self.assertEqual(str(greater_positional_args[0]), r"Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value('')))")
        
        self.assertIsInstance(greater_positional_args[0], Length)
        self.assertEqual(
            str(greater_positional_args[0]),
            str(check_condition_lhs),
        )
        self.assertEqual(greater_positional_args[1], 0)
        self.assertEqual(type(greater_positional_args[1]), int)

        greater_keyword_args = greater_constructor_args[1]

        self.assertIsInstance(greater_keyword_args, dict)
        self.assertEqual(type(greater_keyword_args), dict)
        self.assertEqual(len(greater_keyword_args), 0)
        self.assertEqual(greater_keyword_args, {})

        constraints = Manufacturer._meta.constraints
        self.assertEqual(str(constraints), r"[<CheckConstraint: condition=GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0) name='manufacturer_name_not_blank'>, <UniqueConstraint: expressions=(Lower(Trim(F(name))),) name='unique_manufacturer_name_ci'>]")
        self.assertIsInstance(constraints, list)
        check_constraint = constraints[0]
        self.assertEqual(str(check_constraint), r"<CheckConstraint: condition=GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0) name='manufacturer_name_not_blank'>")
        self.assertIsInstance(check_constraint, django.db.models.constraints.CheckConstraint)
        check_deconstructed = check_constraint.deconstruct()
        self.assertEqual(str(check_deconstructed), r"('django.db.models.CheckConstraint', (), {'name': 'manufacturer_name_not_blank', 'condition': GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0)})")
        self.assertIsInstance(check_deconstructed, tuple)
        check_kwargs = check_deconstructed[2]
        self.assertEqual(str(check_kwargs), r"{'name': 'manufacturer_name_not_blank', 'condition': GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0)}")
        self.assertIsInstance(check_kwargs, dict)    
        check_kwargs_condition = check_kwargs["condition"]
        self.assertEqual(str(check_kwargs_condition), r"GreaterThan(Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))), 0)")
        self.assertIsInstance(check_kwargs_condition, django.db.models.lookups.GreaterThan)
        check_condition_lhs = check_kwargs_condition.lhs
        self.assertEqual(str(check_condition_lhs), r"Length(Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value('')))")
        self.assertIsInstance(check_condition_lhs, django.db.models.functions.text.Length)
        check_condition_rhs = check_kwargs_condition.rhs
        self.assertEqual(check_condition_rhs, 0)
        self.assertIsInstance(check_condition_rhs, int)
        self.assertEqual(str(check_condition_lhs.function), "LENGTH")
        self.assertIsInstance(check_condition_lhs.function, str)
        self.assertEqual(str(type(check_condition_lhs.function)), "<class 'str'>")
        self.assertEqual(str(check_condition_lhs.get_source_expressions()), r"[Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))]")
        self.assertIsInstance(check_condition_lhs.get_source_expressions(), list)
        self.assertEqual(str(check_condition_lhs._constructor_args), r"((Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value('')),), {})")
        self.assertIsInstance(check_condition_lhs._constructor_args, tuple)
        self.assertEqual(str(check_condition_lhs.__dict__), r"{'_constructor_args': ((Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value('')),), {}), 'source_expressions': [Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))], 'extra': {}}")

        self.assertEqual(check_condition_lhs.function, "LENGTH")
        self.assertEqual(type(check_condition_lhs.function), str)
        self.assertIsInstance(check_condition_lhs.function, str)

        length_source_expressions = check_condition_lhs.get_source_expressions()

        self.assertEqual(len(length_source_expressions), 1)
        self.assertIsInstance(length_source_expressions, list)
        self.assertEqual(type(length_source_expressions), list)
        self.assertEqual(str(length_source_expressions[0]), r"Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))")
        self.assertIsInstance(length_source_expressions[0], Replace)
        self.assertEqual(type(length_source_expressions[0]), Replace)

        length_constructor_args = check_condition_lhs._constructor_args

        self.assertIsInstance(length_constructor_args, tuple)
        self.assertEqual(type(length_constructor_args), tuple)
        self.assertEqual(len(length_constructor_args), 2)

        length_positional_args = length_constructor_args[0]

        self.assertIsInstance(length_positional_args, tuple)
        self.assertEqual(type(length_positional_args), tuple)
        self.assertEqual(len(length_positional_args), 1)
        self.assertIsInstance(length_positional_args[0], Replace)

        length_keyword_args = length_constructor_args[1]

        self.assertIsInstance(length_keyword_args, dict)
        self.assertEqual(type(length_keyword_args), dict)
        self.assertEqual(len(length_keyword_args), 0)
        self.assertEqual(length_keyword_args, {})

        length_dict = check_condition_lhs.__dict__
        self.assertEqual(str(length_dict), r"{'_constructor_args': ((Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value('')),), {}), 'source_expressions': [Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))], 'extra': {}}")
        self.assertIsInstance(length_dict, dict)
        self.assertEqual(type(length_dict), dict)
        self.assertEqual(len(length_dict), 3)

        self.assertIn("_constructor_args", length_dict)
        self.assertIn("source_expressions", length_dict)
        self.assertIn("extra", length_dict)
        self.assertEqual(str(length_dict["source_expressions"]), r"[Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))]" )
        self.assertEqual(str(check_condition_lhs.get_source_expressions()), r"[Replace(Replace(Replace(Replace(Replace(Replace(F(name), Value(' '), Value('')), Value('\t'), Value('')), Value('\n'), Value('')), Value('\r'), Value('')), Value('\x0c'), Value('')), Value('\x0b'), Value(''))]" )
                
        self.assertEqual(
            length_dict["source_expressions"],
            check_condition_lhs.get_source_expressions(),
        )

        self.assertEqual(length_dict["extra"], {})

        # Length internal structure

        length_constructor_args = check_condition_lhs._constructor_args

        self.assertIsInstance(length_constructor_args, tuple)
        self.assertEqual(type(length_constructor_args), tuple)
        self.assertEqual(len(length_constructor_args), 2)

        length_positional_args = length_constructor_args[0]

        self.assertIsInstance(length_positional_args, tuple)
        self.assertEqual(type(length_positional_args), tuple)
        self.assertEqual(len(length_positional_args), 1)

        self.assertIsInstance(length_positional_args[0], Replace)
        self.assertEqual(type(length_positional_args[0]), Replace)

        length_keyword_args = length_constructor_args[1]

        self.assertIsInstance(length_keyword_args, dict)
        self.assertEqual(type(length_keyword_args), dict)
        self.assertEqual(len(length_keyword_args), 0)
        self.assertEqual(length_keyword_args, {})

        length_dict = check_condition_lhs.__dict__

        self.assertIsInstance(length_dict, dict)
        self.assertEqual(type(length_dict), dict)
        self.assertEqual(len(length_dict), 3)

        self.assertIn("_constructor_args", length_dict)
        self.assertIn("source_expressions", length_dict)
        self.assertIn("extra", length_dict)

        self.assertEqual(
            length_dict["source_expressions"],
            check_condition_lhs.get_source_expressions(),
        )
        self.assertEqual(length_dict["extra"], {})

        # First Replace

        replace_function = check_condition_lhs.get_source_expressions()[0].function

        self.assertEqual(replace_function, "REPLACE")
        self.assertEqual(type(replace_function), str)
        self.assertIsInstance(replace_function, str)

        replace_expression = check_condition_lhs.get_source_expressions()[0]

        self.assertIsInstance(replace_expression, Replace)
        self.assertEqual(type(replace_expression), Replace)

        replace_expressions = replace_expression.get_source_expressions()

        self.assertIsInstance(replace_expressions, list)
        self.assertEqual(type(replace_expressions), list)
        self.assertEqual(len(replace_expressions), 3)

        replace_inner_expression = replace_expressions[0]
        replace_search_value = replace_expressions[1]
        replace_replacement_value = replace_expressions[2]

        self.assertIsInstance(replace_inner_expression, Replace)
        self.assertEqual(type(replace_inner_expression), Replace)

        self.assertIsInstance(replace_search_value, Value)
        self.assertEqual(type(replace_search_value), Value)

        self.assertIsInstance(replace_replacement_value, Value)
        self.assertEqual(type(replace_replacement_value), Value)

        self.assertEqual(replace_search_value.value, "\x0b")
        self.assertEqual(replace_replacement_value.value, "")

        self.assertEqual(replace_expression.function, "REPLACE")
        self.assertEqual(type(replace_expression.function), str)

        self.assertEqual(
            replace_expression._constructor_args,
            ((replace_inner_expression, replace_search_value, replace_replacement_value), {}),
        )
        self.assertIsInstance(replace_expression._constructor_args, tuple)
        self.assertEqual(type(replace_expression._constructor_args), tuple)
        self.assertEqual(len(replace_expression._constructor_args), 2)

        replace_constructor_positional_args = replace_expression._constructor_args[0]

        self.assertIsInstance(replace_constructor_positional_args, tuple)
        self.assertEqual(type(replace_constructor_positional_args), tuple)
        self.assertEqual(len(replace_constructor_positional_args), 3)

        self.assertIs(
            replace_constructor_positional_args[0],
            replace_inner_expression,
        )
        self.assertIs(
            replace_constructor_positional_args[1],
            replace_search_value,
        )
        self.assertIs(
            replace_constructor_positional_args[2],
            replace_replacement_value,
        )

        replace_constructor_keyword_args = replace_expression._constructor_args[1]

        self.assertIsInstance(replace_constructor_keyword_args, dict)
        self.assertEqual(type(replace_constructor_keyword_args), dict)
        self.assertEqual(len(replace_constructor_keyword_args), 0)
        self.assertEqual(replace_constructor_keyword_args, {})

        replace_dict = replace_expression.__dict__

        self.assertIsInstance(replace_dict, dict)
        self.assertEqual(type(replace_dict), dict)
        self.assertEqual(len(replace_dict), 3)

        self.assertIn("_constructor_args", replace_dict)
        self.assertIn("source_expressions", replace_dict)
        self.assertIn("extra", replace_dict)

        self.assertEqual(
            replace_dict["source_expressions"],
            replace_expressions,
        )
        self.assertEqual(replace_dict["extra"], {})

        # Second Replace

        replace_expression_2 = replace_inner_expression

        self.assertIsInstance(replace_expression_2, Replace)
        self.assertEqual(type(replace_expression_2), Replace)
        self.assertEqual(replace_expression_2.function, "REPLACE")

        replace_expressions_2 = replace_expression_2.get_source_expressions()

        self.assertIsInstance(replace_expressions_2, list)
        self.assertEqual(type(replace_expressions_2), list)
        self.assertEqual(len(replace_expressions_2), 3)

        replace_inner_expression_2 = replace_expressions_2[0]
        replace_search_value_2 = replace_expressions_2[1]
        replace_replacement_value_2 = replace_expressions_2[2]

        self.assertIsInstance(replace_inner_expression_2, Replace)
        self.assertEqual(type(replace_inner_expression_2), Replace)

        self.assertIsInstance(replace_search_value_2, Value)
        self.assertEqual(type(replace_search_value_2), Value)

        self.assertIsInstance(replace_replacement_value_2, Value)
        self.assertEqual(type(replace_replacement_value_2), Value)

        self.assertEqual(replace_search_value_2.value, "\x0c")
        self.assertEqual(replace_replacement_value_2.value, "")

        self.assertEqual(
            replace_expression_2._constructor_args,
            ((replace_inner_expression_2, replace_search_value_2, replace_replacement_value_2), {}),
        )

        self.assertEqual(len(replace_expression_2._constructor_args), 2)
        self.assertEqual(len(replace_expression_2._constructor_args[0]), 3)
        self.assertEqual(replace_expression_2._constructor_args[1], {})

        replace_dict_2 = replace_expression_2.__dict__

        self.assertIsInstance(replace_dict_2, dict)
        self.assertEqual(type(replace_dict_2), dict)
        self.assertEqual(len(replace_dict_2), 3)
        self.assertEqual(
            replace_dict_2["source_expressions"],
            replace_expressions_2,
        )
        self.assertEqual(replace_dict_2["extra"], {})

        # Third Replace

        replace_expression_3 = replace_inner_expression_2

        self.assertIsInstance(replace_expression_3, Replace)
        self.assertEqual(type(replace_expression_3), Replace)
        self.assertEqual(replace_expression_3.function, "REPLACE")

        replace_expressions_3 = replace_expression_3.get_source_expressions()

        self.assertIsInstance(replace_expressions_3, list)
        self.assertEqual(type(replace_expressions_3), list)
        self.assertEqual(len(replace_expressions_3), 3)

        replace_inner_expression_3 = replace_expressions_3[0]
        replace_search_value_3 = replace_expressions_3[1]
        replace_replacement_value_3 = replace_expressions_3[2]

        self.assertIsInstance(replace_inner_expression_3, Replace)
        self.assertEqual(type(replace_inner_expression_3), Replace)

        self.assertIsInstance(replace_search_value_3, Value)
        self.assertEqual(type(replace_search_value_3), Value)

        self.assertIsInstance(replace_replacement_value_3, Value)
        self.assertEqual(type(replace_replacement_value_3), Value)

        self.assertEqual(replace_search_value_3.value, "\r")
        self.assertEqual(replace_replacement_value_3.value, "")

        self.assertEqual(
            replace_expression_3._constructor_args,
            ((replace_inner_expression_3, replace_search_value_3, replace_replacement_value_3), {}),
        )

        replace_dict_3 = replace_expression_3.__dict__

        self.assertIsInstance(replace_dict_3, dict)
        self.assertEqual(type(replace_dict_3), dict)
        self.assertEqual(len(replace_dict_3), 3)
        self.assertEqual(
            replace_dict_3["source_expressions"],
            replace_expressions_3,
        )
        self.assertEqual(replace_dict_3["extra"], {})

        # Fourth Replace

        replace_expression_4 = replace_inner_expression_3

        self.assertIsInstance(replace_expression_4, Replace)
        self.assertEqual(type(replace_expression_4), Replace)
        self.assertEqual(replace_expression_4.function, "REPLACE")

        replace_expressions_4 = replace_expression_4.get_source_expressions()

        self.assertIsInstance(replace_expressions_4, list)
        self.assertEqual(type(replace_expressions_4), list)
        self.assertEqual(len(replace_expressions_4), 3)

        replace_inner_expression_4 = replace_expressions_4[0]
        replace_search_value_4 = replace_expressions_4[1]
        replace_replacement_value_4 = replace_expressions_4[2]

        self.assertIsInstance(replace_inner_expression_4, Replace)
        self.assertEqual(type(replace_inner_expression_4), Replace)

        self.assertIsInstance(replace_search_value_4, Value)
        self.assertEqual(type(replace_search_value_4), Value)

        self.assertIsInstance(replace_replacement_value_4, Value)
        self.assertEqual(type(replace_replacement_value_4), Value)

        self.assertEqual(replace_search_value_4.value, "\n")
        self.assertEqual(replace_replacement_value_4.value, "")

        self.assertEqual(
            replace_expression_4._constructor_args,
            ((replace_inner_expression_4, replace_search_value_4, replace_replacement_value_4), {}),
        )

        replace_dict_4 = replace_expression_4.__dict__

        self.assertIsInstance(replace_dict_4, dict)
        self.assertEqual(type(replace_dict_4), dict)
        self.assertEqual(len(replace_dict_4), 3)
        self.assertEqual(
            replace_dict_4["source_expressions"],
            replace_expressions_4,
        )
        self.assertEqual(replace_dict_4["extra"], {})

        # Fifth Replace

        replace_expression_5 = replace_inner_expression_4

        self.assertIsInstance(replace_expression_5, Replace)
        self.assertEqual(type(replace_expression_5), Replace)
        self.assertEqual(replace_expression_5.function, "REPLACE")

        replace_expressions_5 = replace_expression_5.get_source_expressions()

        self.assertIsInstance(replace_expressions_5, list)
        self.assertEqual(type(replace_expressions_5), list)
        self.assertEqual(len(replace_expressions_5), 3)

        replace_inner_expression_5 = replace_expressions_5[0]
        replace_search_value_5 = replace_expressions_5[1]
        replace_replacement_value_5 = replace_expressions_5[2]

        self.assertIsInstance(replace_inner_expression_5, Replace)
        self.assertEqual(type(replace_inner_expression_5), Replace)

        self.assertIsInstance(replace_search_value_5, Value)
        self.assertEqual(type(replace_search_value_5), Value)

        self.assertIsInstance(replace_replacement_value_5, Value)
        self.assertEqual(type(replace_replacement_value_5), Value)

        self.assertEqual(replace_search_value_5.value, "\t")
        self.assertEqual(replace_replacement_value_5.value, "")

        self.assertEqual(
            replace_expression_5._constructor_args,
            ((replace_inner_expression_5, replace_search_value_5, replace_replacement_value_5), {}),
        )

        replace_dict_5 = replace_expression_5.__dict__

        self.assertIsInstance(replace_dict_5, dict)
        self.assertEqual(type(replace_dict_5), dict)
        self.assertEqual(len(replace_dict_5), 3)
        self.assertEqual(
            replace_dict_5["source_expressions"],
            replace_expressions_5,
        )
        self.assertEqual(replace_dict_5["extra"], {})

        # Sixth Replace

        replace_expression_6 = replace_inner_expression_5

        self.assertIsInstance(replace_expression_6, Replace)
        self.assertEqual(type(replace_expression_6), Replace)
        self.assertEqual(replace_expression_6.function, "REPLACE")

        replace_expressions_6 = replace_expression_6.get_source_expressions()

        self.assertIsInstance(replace_expressions_6, list)
        self.assertEqual(type(replace_expressions_6), list)
        self.assertEqual(len(replace_expressions_6), 3)

        field_expression = replace_expressions_6[0]
        search_value_6 = replace_expressions_6[1]
        replacement_value_6 = replace_expressions_6[2]

        self.assertIsInstance(field_expression, F)
        self.assertEqual(type(field_expression), F)

        self.assertIsInstance(search_value_6, Value)
        self.assertEqual(type(search_value_6), Value)

        self.assertIsInstance(replacement_value_6, Value)
        self.assertEqual(type(replacement_value_6), Value)

        self.assertEqual(field_expression.name, "name")
        self.assertEqual(type(field_expression.name), str)

        self.assertEqual(search_value_6.value, " ")
        self.assertEqual(replacement_value_6.value, "")

        self.assertEqual(
            replace_expression_6._constructor_args,
            ((field_expression.name, search_value_6, replacement_value_6), {}),
        )

        replace_dict_6 = replace_expression_6.__dict__

        self.assertIsInstance(replace_dict_6, dict)
        self.assertEqual(type(replace_dict_6), dict)
        self.assertEqual(len(replace_dict_6), 3)
        self.assertEqual(
            replace_dict_6["source_expressions"],
            replace_expressions_6,
        )
        self.assertEqual(replace_dict_6["extra"], {})

        # Final F expression

        self.assertEqual(str(field_expression), "F(name)")
        self.assertEqual(field_expression.name, "name")
        self.assertEqual(type(field_expression.name), str)
        self.assertIsInstance(field_expression.name, str)

        self.assertEqual(
            field_expression.__dict__,
            {
                "_constructor_args": (("name",), {}),
                "name": "name",
            },
        )

        field_constructor_args = field_expression._constructor_args

        self.assertIsInstance(field_constructor_args, tuple)
        self.assertEqual(type(field_constructor_args), tuple)
        self.assertEqual(len(field_constructor_args), 2)

        field_constructor_positional_args = field_constructor_args[0]

        self.assertIsInstance(field_constructor_positional_args, tuple)
        self.assertEqual(type(field_constructor_positional_args), tuple)
        self.assertEqual(len(field_constructor_positional_args), 1)
        self.assertEqual(field_constructor_positional_args[0], "name")
        self.assertEqual(type(field_constructor_positional_args[0]), str)

        field_constructor_keyword_args = field_constructor_args[1]

        self.assertIsInstance(field_constructor_keyword_args, dict)
        self.assertEqual(type(field_constructor_keyword_args), dict)
        self.assertEqual(len(field_constructor_keyword_args), 0)
        self.assertEqual(field_constructor_keyword_args, {})

    def test_manufacturer_name_rejects_whitespace_characters(self):
        whitespace_values = (
            "\t",
            "\n",
            "\r",
            "\f",
            "\v",
            " ",
            "     ",
        )

        for value in whitespace_values:
            with self.subTest(value=repr(value)):
                manufacturer = Manufacturer(name=value)

                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        manufacturer.save()

    def test_manufacturer_name_rejects_whitespace_combinations(self):
        whitespace_values = (
            " \t",
            "\n\r",
            "\f\v",
            " \t\n\r\f\v",
            "\t \n \r \f \v ",
            "\n\n\t\t\r\r\f\f\v\v",
        )

        for value in whitespace_values:
            with self.subTest(value=repr(value)):
                manufacturer = Manufacturer(name=value)

                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        manufacturer.save()

    def test_manufacturer_name_preserves_original_whitespace(self):
        original_name = "  Dell Technologies  "

        manufacturer = Manufacturer.objects.create(
            name=original_name,
        )

        manufacturer.refresh_from_db()

        self.assertEqual(manufacturer.name, "Dell Technologies")
        self.assertEqual(
            Manufacturer.objects.get(pk=manufacturer.pk).name,
            "Dell Technologies",
        )
        self.assertEqual(
            Manufacturer.objects.get(pk=manufacturer.pk).name,
            manufacturer.name,
        )


class CategoryModelTest(TestCase):

    def test_create_category(self):
        category = Category.objects.create(
            name="Laptops",
            description="Portable computers",
        )

        self.assertEqual(category.name, "Laptops")
        self.assertEqual(category.description, "Portable computers")
        self.assertIsNotNone(category.created_at)
        self.assertIsNotNone(category.updated_at)
        self.assertEqual(str(category), "Laptops")

    def test_categories_are_ordered_by_name_case_insensitive(self):
        Category.objects.create(name="Zebra")
        Category.objects.create(name="laptops")
        Category.objects.create(name="Desktop")

        categories = list(Category.objects.all())

        self.assertEqual(
            [category.name for category in categories],
            ["Desktop", "laptops", "Zebra"],
        )

    def test_category_name_must_be_unique_case_insensitive(self):
        Category.objects.create(name="Laptops")

        with self.assertRaises(IntegrityError):
            Category.objects.create(name="laptops")

    def test_category_name_must_be_unique_after_trim(self):
        Category.objects.create(name="Laptops")

        with self.assertRaises(IntegrityError):
            Category.objects.create(name=" Laptops ")

    def test_category_name_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Category.objects.create(name="   ")

    def test_category_description_can_be_empty(self):
        category = Category.objects.create(
            name="Monitors",
            description="",
        )

        self.assertEqual(category.description, "")

    def test_category_description_normalizes_whitespace_to_empty_string(self):
        
        category = Category.objects.create(
            name="Monitors",
            description="   ",
            )
        self.assertEqual(category.description, '')

    def test_category_fields_configuration(self):
        fields = Category._meta

        name_field = fields.get_field("name")
        description_field = fields.get_field("description")
        created_at_field = fields.get_field("created_at")
        updated_at_field = fields.get_field("updated_at")

        self.assertEqual(name_field.get_internal_type(), "CharField")
        self.assertEqual(name_field.max_length, 100)
        self.assertFalse(name_field.blank)
        self.assertFalse(name_field.null)

        self.assertEqual(description_field.get_internal_type(), "CharField")
        self.assertEqual(description_field.max_length, 1000)
        self.assertTrue(description_field.blank)
        self.assertFalse(description_field.null)

        self.assertEqual(created_at_field.get_internal_type(), "DateTimeField")
        self.assertTrue(created_at_field.auto_now_add)

        self.assertEqual(updated_at_field.get_internal_type(), "DateTimeField")
        self.assertTrue(updated_at_field.auto_now)

    def test_category_verbose_names(self):
        self.assertEqual(Category._meta.verbose_name, "Category")
        self.assertEqual(Category._meta.verbose_name_plural, "Categories")
        self.assertEqual(Category._meta.db_table, "inventory_category")

    def test_category_ordering_configuration(self):
        ordering = Category._meta.ordering

        self.assertEqual(len(ordering), 1)
        self.assertFalse(ordering[0].descending)

        expression = ordering[0].expression

        self.assertIsInstance(expression, Lower)
        self.assertIsInstance(expression.get_source_expressions()[0], Trim)

        trim_expression = expression.get_source_expressions()[0]

        self.assertEqual(
            trim_expression.get_source_expressions()[0].name,
            "name",
        )
        

    def test_category_constraints_configuration(self):
        constraints = {
            constraint.name: constraint
            for constraint in Category._meta.constraints
        }

        self.assertEqual(
            set(constraints),
            {
                "unique_category_name_ci",
                "category_name_not_blank",
                "category_description_valid",
            },
        )

        self.assertIsInstance(
            constraints["unique_category_name_ci"],
            UniqueConstraint,
        )

        self.assertIsInstance(
            constraints["category_name_not_blank"],
            CheckConstraint,
        )

        self.assertIsInstance(
            constraints["category_description_valid"],
            CheckConstraint,
        )


class OfficeModelTest(TestCase):

    def test_create_office(self):
        office = Office.objects.create(
            code="WAW-01",
            name="Warsaw Headquarters",
            address="Marszalkowska 1",
            city="Warsaw",
            country="Poland",
        )

        self.assertEqual(office.code, "WAW-01")
        self.assertEqual(office.name, "Warsaw Headquarters")
        self.assertEqual(office.address, "Marszalkowska 1")
        self.assertEqual(office.city, "Warsaw")
        self.assertEqual(office.country, "Poland")
        self.assertTrue(office.is_active)
        self.assertIsNotNone(office.created_at)
        self.assertIsNotNone(office.updated_at)

        self.assertEqual(
            str(office),
            "Office:\nName: Warsaw Headquarters\nCode: WAW-01",
        )

    def test_offices_are_ordered_by_code_case_insensitive(self):
        Office.objects.create(
            code="WAW-03",
            name="Office C",
            address="Address 3",
            city="Warsaw",
            country="Poland",
        )
        Office.objects.create(
            code="waw-01",
            name="Office A",
            address="Address 1",
            city="Warsaw",
            country="Poland",
        )
        Office.objects.create(
            code="WAW-02",
            name="Office B",
            address="Address 2",
            city="Warsaw",
            country="Poland",
        )

        offices = list(Office.objects.all())

        self.assertEqual(
            [office.code for office in offices],
            ["waw-01", "WAW-02", "WAW-03"],
        )

    def test_office_code_must_be_unique_case_insensitive(self):
        Office.objects.create(
            code="WAW-01",
            name="Warsaw Office",
            address="Address 1",
            city="Warsaw",
            country="Poland",
        )

        with self.assertRaises(IntegrityError):
            Office.objects.create(
                code="waw-01",
                name="Another Warsaw Office",
                address="Address 2",
                city="Warsaw",
                country="Poland",
            )

    def test_office_code_must_be_unique_after_trim(self):
        Office.objects.create(
            code="WAW-01",
            name="Warsaw Office",
            address="Address 1",
            city="Warsaw",
            country="Poland",
        )

        with self.assertRaises(IntegrityError):
            Office.objects.create(
                code=" WAW-01 ",
                name="Another Warsaw Office",
                address="Address 2",
                city="Warsaw",
                country="Poland",
            )

    def test_office_code_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Office.objects.create(
                code="   ",
                name="Warsaw Office",
                address="Address 1",
                city="Warsaw",
                country="Poland",
            )

    def test_office_name_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Office.objects.create(
                code="WAW-01",
                name="   ",
                address="Address 1",
                city="Warsaw",
                country="Poland",
            )


    def test_office_address_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Office.objects.create(
                code="WAW-01",
                name="Warsaw Office",
                address="   ",
                city="Warsaw",
                country="Poland",
            )


    def test_office_city_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Office.objects.create(
                code="WAW-01",
                name="Warsaw Office",
                address="Address 1",
                city="   ",
                country="Poland",
            )


    def test_office_country_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Office.objects.create(
                code="WAW-01",
                name="Warsaw Office",
                address="Address 1",
                city="Warsaw",
                country="   ",
            )

    def test_office_can_be_inactive(self):
        office = Office.objects.create(
            code="WAW-02",
            name="Inactive Office",
            address="Address 2",
            city="Warsaw",
            country="Poland",
            is_active=False,
        )

        self.assertFalse(office.is_active)

    def test_office_country_cannot_contain_only_whitespace_(self):
        with self.assertRaises(IntegrityError):
            Office.objects.create(
                code="WAW-01",
                name="Warsaw Office",
                address="Address 1",
                city="Warsaw",
                country="   ",
            )

    def test_office_ordering_configuration(self):
        ordering = Office._meta.ordering

        self.assertEqual(len(ordering), 1)
        self.assertFalse(ordering[0].descending)

        expression = ordering[0].expression

        self.assertIsInstance(expression, Upper)
        self.assertIsInstance(
            expression.get_source_expressions()[0],
            Trim,
        )

        trim_expression = expression.get_source_expressions()[0]

        self.assertEqual(
            trim_expression.get_source_expressions()[0].name,
            "code",
        )

    def test_office_fields_configuration(self):
        fields = Office._meta

        code_field = fields.get_field("code")
        name_field = fields.get_field("name")
        address_field = fields.get_field("address")
        city_field = fields.get_field("city")
        country_field = fields.get_field("country")
        is_active_field = fields.get_field("is_active")
        created_at_field = fields.get_field("created_at")
        updated_at_field = fields.get_field("updated_at")

        self.assertEqual(code_field.get_internal_type(), "CharField")
        self.assertEqual(code_field.max_length, 20)
        self.assertFalse(code_field.blank)
        self.assertFalse(code_field.null)

        self.assertEqual(name_field.get_internal_type(), "CharField")
        self.assertEqual(name_field.max_length, 100)
        self.assertFalse(name_field.blank)
        self.assertFalse(name_field.null)

        self.assertEqual(address_field.get_internal_type(), "CharField")
        self.assertEqual(address_field.max_length, 255)
        self.assertFalse(address_field.blank)
        self.assertFalse(address_field.null)

        self.assertEqual(city_field.get_internal_type(), "CharField")
        self.assertEqual(city_field.max_length, 100)
        self.assertFalse(city_field.blank)
        self.assertFalse(city_field.null)

        self.assertEqual(country_field.get_internal_type(), "CharField")
        self.assertEqual(country_field.max_length, 100)
        self.assertFalse(country_field.blank)
        self.assertFalse(country_field.null)

        self.assertEqual(is_active_field.get_internal_type(), "BooleanField")
        self.assertFalse(is_active_field.blank)
        self.assertFalse(is_active_field.null)
        self.assertTrue(is_active_field.default)

        self.assertEqual(created_at_field.get_internal_type(), "DateTimeField")
        self.assertTrue(created_at_field.auto_now_add)
        self.assertFalse(created_at_field.null)

        self.assertEqual(updated_at_field.get_internal_type(), "DateTimeField")
        self.assertTrue(updated_at_field.auto_now)
        self.assertFalse(updated_at_field.null)

    def test_office_verbose_names(self):
        self.assertEqual(Office._meta.verbose_name, "Office")
        self.assertEqual(Office._meta.verbose_name_plural, "Offices")
        self.assertEqual(Office._meta.db_table, "inventory_office")

    def test_office_constraints_configuration(self):
        constraints = Office._meta.constraints

        self.assertEqual(len(constraints), 6)

        constraint_names = {constraint.name for constraint in constraints}

        self.assertEqual(
            constraint_names,
            {
                "unique_office_code_ci",
                "office_code_not_blank",
                "office_name_not_blank",
                "office_address_not_blank",
                "office_city_not_blank",
                "office_country_not_blank",
            },
        )

        constraints_by_name = {
            constraint.name: constraint
            for constraint in constraints
        }

        self.assertIsInstance(
            constraints_by_name["unique_office_code_ci"],
            UniqueConstraint,
        )

        for name in constraint_names - {"unique_office_code_ci"}:
            with self.subTest(constraint=name):
                self.assertIsInstance(
                    constraints_by_name[name],
                    CheckConstraint,
                )

class DepartmentModelTest(TestCase):

    def test_create_department(self):
        department = Department.objects.create(
            code="IT-01",
            name="IT Department",
        )

        self.assertEqual(department.code, "IT-01")
        self.assertEqual(department.name, "IT Department")
        self.assertTrue(department.is_active)
        self.assertIsNotNone(department.created_at)
        self.assertIsNotNone(department.updated_at)
        self.assertEqual(
            str(department),
            "Department:\nName: IT Department\nCode: IT-01",
        )

    def test_departments_are_ordered_by_code_case_insensitive(self):
        Department.objects.create(code="IT-03", name="Support")
        Department.objects.create(code="it-01", name="Development")
        Department.objects.create(code="IT-02", name="Security")

        departments = list(Department.objects.all())

        self.assertEqual(
            [department.code for department in departments],
            ["it-01", "IT-02", "IT-03"],
        )

    def test_department_code_must_be_unique_case_insensitive(self):
        Department.objects.create(code="IT-01", name="Development")

        with self.assertRaises(IntegrityError):
            Department.objects.create(code="it-01", name="Support")

    def test_department_code_must_be_unique_after_trim(self):
        Department.objects.create(code="IT-01", name="Development")

        with self.assertRaises(IntegrityError):
            Department.objects.create(code=" IT-01 ", name="Support")

    def test_department_code_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Department.objects.create(
                code="   ",
                name="Development",
            )

    def test_department_name_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Department.objects.create(
                code="IT-01",
                name="   ",
            )

    def test_department_can_be_inactive(self):
        department = Department.objects.create(
            code="IT-02",
            name="Former Department",
            is_active=False,
        )

        self.assertFalse(department.is_active)

    def test_department_fields_configuration(self):
        code_field = Department._meta.get_field("code")
        self.assertIsInstance(code_field, models.CharField)
        self.assertEqual(code_field.max_length, 20)
        self.assertFalse(code_field.blank)
        self.assertFalse(code_field.null)

        name_field = Department._meta.get_field("name")
        self.assertIsInstance(name_field, models.CharField)
        self.assertEqual(name_field.max_length, 100)
        self.assertFalse(name_field.blank)
        self.assertFalse(name_field.null)

        is_active_field = Department._meta.get_field("is_active")
        self.assertIsInstance(is_active_field, models.BooleanField)
        self.assertFalse(is_active_field.blank)
        self.assertFalse(is_active_field.null)
        self.assertTrue(is_active_field.default)

        created_at_field = Department._meta.get_field("created_at")
        self.assertIsInstance(created_at_field, models.DateTimeField)
        self.assertTrue(created_at_field.auto_now_add)
        self.assertFalse(created_at_field.null)

        updated_at_field = Department._meta.get_field("updated_at")
        self.assertIsInstance(updated_at_field, models.DateTimeField)
        self.assertTrue(updated_at_field.auto_now)
        self.assertFalse(updated_at_field.null)

    def test_department_verbose_names(self):
        self.assertEqual(Department._meta.verbose_name, "Department")
        self.assertEqual(Department._meta.verbose_name_plural, "Departments")
        self.assertEqual(Department._meta.db_table, "inventory_department")

    def test_department_ordering_configuration(self):
        ordering = Department._meta.ordering

        self.assertEqual(len(ordering), 1)
        self.assertFalse(ordering[0].descending)

        expression = ordering[0].expression
        self.assertIsInstance(expression, Upper)

        trim_expression = expression.get_source_expressions()[0]
        self.assertIsInstance(trim_expression, Trim)

        self.assertEqual(
            trim_expression.get_source_expressions()[0].name,
            "code",
        )

    def test_department_constraints_configuration(self):
        constraints = Department._meta.constraints

        self.assertEqual(len(constraints), 3)

        constraint_names = {
            constraint.name for constraint in constraints
        }

        self.assertEqual(
            constraint_names,
            {
                "unique_department_code_ci",
                "department_code_not_blank",
                "department_name_not_blank",
            },
        )

        self.assertIsInstance(constraints[0], models.UniqueConstraint)

        self.assertTrue(
            all(
                isinstance(constraint, models.CheckConstraint)
                for constraint in constraints[1:]
            )
        )

class EmployeeModelTest(TestCase):

    def setUp(self):
        self.office = Office.objects.create(
            code="WAW-01",
            name="Warsaw Office",
            address="Main Street 1",
            city="Warsaw",
            country="Poland",
        )

        self.department = Department.objects.create(
            code="IT-01",
            name="IT Department",
        )

    def test_create_employee(self):
        employee = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john.smith@example.com",
            job_title="Software Engineer",
            department=self.department,
            office=self.office,
        )

        self.assertEqual(employee.employee_id, "EMP-001")
        self.assertEqual(employee.first_name, "John")
        self.assertEqual(employee.last_name, "Smith")
        self.assertEqual(employee.email, "john.smith@example.com")
        self.assertEqual(employee.job_title, "Software Engineer")
        self.assertEqual(employee.department, self.department)
        self.assertEqual(employee.office, self.office)
        self.assertTrue(employee.is_active)
        self.assertIsNotNone(employee.created_at)
        self.assertIsNotNone(employee.updated_at)
        self.assertEqual(employee.department.code, "IT-01")
        self.assertEqual(employee.department.name, "IT Department")
        self.assertEqual(employee.office.code, "WAW-01")
        self.assertEqual(employee.office.name, "Warsaw Office")
        self.assertEqual(employee.office.address, "Main Street 1")
        self.assertEqual(employee.office.city, "Warsaw")
        self.assertEqual(employee.office.country, "Poland")
        self.assertTrue(employee.department.is_active)
        self.assertTrue(employee.office.is_active)
        self.assertIsNotNone(employee.department.created_at)
        self.assertIsNotNone(employee.department.updated_at)
        self.assertIsNotNone(employee.office.created_at)
        self.assertIsNotNone(employee.office.updated_at)

    def test_employees_are_ordered_by_first_name_last_name_and_employee_id(self):
        Employee.objects.create(
            employee_id="EMP-003",
            first_name="John",
            last_name="Smith",
            email="john3@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )
        Employee.objects.create(
            employee_id="EMP-002",
            first_name="John",
            last_name="Adams",
            email="john2@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )
        Employee.objects.create(
            employee_id="EMP-004",
            first_name="john",
            last_name="Adams",
            email="john4@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )
        Employee.objects.create(
            employee_id="EMP-001",
            first_name="Alice",
            last_name="Brown",
            email="alice@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )

        employees = list(Employee.objects.all())

        self.assertEqual(
            [employee.employee_id for employee in employees],
            ["EMP-001", "EMP-002", "EMP-004", "EMP-003"],
        )

    def test_employee_str(self):
        employee = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john.smith@example.com",
            job_title="Software Engineer",
            department=self.department,
            office=self.office,
        )

        expected = f"""
Employee:
ID: EMP-001
First name: John
Last name: Smith
Office: {self.office}
Department: {self.department}
Active: YES
"""

        self.assertEqual(str(employee), expected)

    def test_employee_id_must_be_unique_case_insensitive(self):
        Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )

        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id="emp-001",
                first_name="Jane",
                last_name="Brown",
                email="jane@example.com",
                job_title="Engineer",
                department=self.department,
                office=self.office,
            )

    def test_employee_id_must_be_unique_after_trim(self):
        Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )

        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id=" EMP-001 ",
                first_name="Jane",
                last_name="Brown",
                email="jane@example.com",
                job_title="Engineer",
                department=self.department,
                office=self.office,
            )

    def test_employee_email_must_be_unique_case_insensitive(self):
        Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )

        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id="EMP-002",
                first_name="Jane",
                last_name="Brown",
                email="JOHN@example.com",
                job_title="Engineer",
                department=self.department,
                office=self.office,
        )

    def test_employee_email_must_be_unique_after_trim(self):
        Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )

        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id="EMP-002",
                first_name="Jane",
                last_name="Brown",
                email=" john@example.com ",
                job_title="Engineer",
                department=self.department,
                office=self.office,
            )

    def test_employee_id_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id="   ",
                first_name="John",
                last_name="Smith",
                email="john@example.com",
                job_title="Engineer",
                department=self.department,
                office=self.office,
            )

    def test_employee_first_name_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id="EMP-001",
                first_name="   ",
                last_name="Smith",
                email="john@example.com",
                job_title="Engineer",
                department=self.department,
                office=self.office,
            )

    def test_employee_last_name_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id="EMP-001",
                first_name="John",
                last_name="   ",
                email="john@example.com",
                job_title="Engineer",
                department=self.department,
                office=self.office,
            )

    def test_employee_email_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id="EMP-001",
                first_name="John",
                last_name="Smith",
                email="   ",
                job_title="Engineer",
                department=self.department,
                office=self.office,
            )

    def test_employee_job_title_cannot_contain_only_whitespace(self):
        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id="EMP-001",
                first_name="John",
                last_name="Smith",
                email="john@example.com",
                job_title="   ",
                department=self.department,
                office=self.office,
            )

    def test_employee_email_must_have_valid_format(self):
        employee = Employee(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="invalid-email",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )

        with self.assertRaises(ValidationError):
            employee.full_clean()

    def test_employee_can_be_inactive(self):
        employee = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
            is_active=False,
        )

        self.assertFalse(employee.is_active)
        self.assertIn("Active: NO", str(employee))

    def test_department_cannot_be_deleted_while_employee_exists(self):
        Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )

        with self.assertRaises(ProtectedError):
            self.department.delete()

    def test_office_cannot_be_deleted_while_employee_exists(self):
        Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )

        with self.assertRaises(ProtectedError):
            self.office.delete()

    def test_employee_fields_configuration(self):
        employee_id_field = Employee._meta.get_field("employee_id")
        self.assertIsInstance(employee_id_field, models.CharField)
        self.assertEqual(employee_id_field.max_length, 20)
        self.assertFalse(employee_id_field.blank)
        self.assertFalse(employee_id_field.null)

        first_name_field = Employee._meta.get_field("first_name")
        self.assertIsInstance(first_name_field, models.CharField)
        self.assertEqual(first_name_field.max_length, 100)
        self.assertFalse(first_name_field.blank)
        self.assertFalse(first_name_field.null)

        last_name_field = Employee._meta.get_field("last_name")
        self.assertIsInstance(last_name_field, models.CharField)
        self.assertEqual(last_name_field.max_length, 100)
        self.assertFalse(last_name_field.blank)
        self.assertFalse(last_name_field.null)

        email_field = Employee._meta.get_field("email")
        self.assertIsInstance(email_field, models.EmailField)
        self.assertFalse(email_field.blank)
        self.assertFalse(email_field.null)

        job_title_field = Employee._meta.get_field("job_title")
        self.assertIsInstance(job_title_field, models.CharField)
        self.assertEqual(job_title_field.max_length, 100)
        self.assertFalse(job_title_field.blank)
        self.assertFalse(job_title_field.null)

        is_active_field = Employee._meta.get_field("is_active")
        self.assertIsInstance(is_active_field, models.BooleanField)
        self.assertFalse(is_active_field.blank)
        self.assertFalse(is_active_field.null)
        self.assertTrue(is_active_field.default)

        created_at_field = Employee._meta.get_field("created_at")
        self.assertIsInstance(created_at_field, models.DateTimeField)
        self.assertTrue(created_at_field.auto_now_add)
        self.assertFalse(created_at_field.null)

        updated_at_field = Employee._meta.get_field("updated_at")
        self.assertIsInstance(updated_at_field, models.DateTimeField)
        self.assertTrue(updated_at_field.auto_now)
        self.assertFalse(updated_at_field.null)

    def test_employee_relationships_configuration(self):
        department_field = Employee._meta.get_field("department")
        self.assertIsInstance(department_field, models.ForeignKey)
        self.assertEqual(department_field.related_model, Department)
        self.assertEqual(department_field.remote_field.on_delete, PROTECT)
        self.assertEqual(department_field.remote_field.related_name, "employees")
        self.assertFalse(department_field.blank)
        self.assertFalse(department_field.null)

        office_field = Employee._meta.get_field("office")
        self.assertIsInstance(office_field, models.ForeignKey)
        self.assertEqual(office_field.related_model, Office)
        self.assertEqual(office_field.remote_field.on_delete, PROTECT)
        self.assertEqual(office_field.remote_field.related_name, "employees")
        self.assertFalse(office_field.blank)
        self.assertFalse(office_field.null)

    def test_employee_verbose_names(self):
        self.assertEqual(Employee._meta.verbose_name, "Employee")
        self.assertEqual(Employee._meta.verbose_name_plural, "Employees")
        self.assertEqual(Employee._meta.db_table, "inventory_employee")

    def test_employee_ordering_configuration(self):
        ordering = Employee._meta.ordering

        self.assertEqual(len(ordering), 3)

        expected_fields = ["first_name", "last_name", "employee_id"]

        for expression, expected_field in zip(ordering, expected_fields):
            self.assertFalse(expression.descending)

            upper_expression = expression.expression
            self.assertIsInstance(upper_expression, Upper)

            trim_expression = upper_expression.get_source_expressions()[0]
            self.assertIsInstance(trim_expression, Trim)

            self.assertEqual(
                trim_expression.get_source_expressions()[0].name,
                expected_field,
            )

    def test_employee_constraints_configuration(self):
        constraints = Employee._meta.constraints

        self.assertEqual(len(constraints), 7)

        constraint_names = {
            constraint.name for constraint in constraints
        }

        self.assertEqual(
            constraint_names,
            {
                "unique_employee_id_ci",
                "employee_id_not_blank",
                "unique_email_ci",
                "email_not_blank",
                "first_name_not_blank",
                "last_name_not_blank",
                "job_title_not_blank",
            },
        )

        unique_constraints = [
            constraint
            for constraint in constraints
            if isinstance(constraint, models.UniqueConstraint)
        ]

        check_constraints = [
            constraint
            for constraint in constraints
            if isinstance(constraint, models.CheckConstraint)
        ]

        self.assertEqual(len(unique_constraints), 2)
        self.assertEqual(len(check_constraints), 5)

class AssignmentModelTest(TestCase):
    def setUp(self):
        self.office = Office.objects.create(
            code="WAW-01",
            name="Warsaw Office",
            address="Main Street 1",
            city="Warsaw",
            country="Poland",
        )

        self.department = Department.objects.create(
            code="IT-01",
            name="IT Department",
        )

        self.employee = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            job_title="Engineer",
            department=self.department,
            office=self.office,
        )

        self.assigned_by = Employee.objects.create(
            employee_id="EMP-002",
            first_name="Alice",
            last_name="Brown",
            email="alice@example.com",
            job_title="IT Manager",
            department=self.department,
            office=self.office,
        )

        self.category = Category.objects.create(
            name="Laptops",
        )

        self.device = Device.objects.create(
            category=self.category,
        )

    def test_create_assignment(self):
        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            notes="New laptop issued",
        )

        self.assertEqual(assignment.device, self.device)
        self.assertEqual(assignment.employee, self.employee)
        self.assertEqual(assignment.assigned_by, self.assigned_by)
        self.assertIsNone(assignment.returned_by)
        self.assertIsNone(assignment.returned_at)
        self.assertEqual(assignment.notes, "New laptop issued")
        self.assertIsNotNone(assignment.assigned_at)

    def test_assignments_are_ordered_by_device_number(self):
        device_2 = Device.objects.create(category=self.category)
        device_3 = Device.objects.create(category=self.category)

        Assignment.objects.create(
            device=device_3,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )
        Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )
        Assignment.objects.create(
            device=device_2,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        assignments = list(Assignment.objects.all())

        self.assertEqual(
            [assignment.device.device_id for assignment in assignments],
            [
                self.device.device_id,
                device_2.device_id,
                device_3.device_id,
            ],
        )

    def test_device_cannot_have_multiple_active_assignments(self):
        Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        with self.assertRaises(IntegrityError):
            Assignment.objects.create(
                device=self.device,
                employee=self.assigned_by,
                assigned_by=self.employee,
            )

    def test_returned_at_requires_returned_by(self):
        with self.assertRaises(IntegrityError):
            Assignment.objects.create(
                device=self.device,
                employee=self.employee,
                assigned_by=self.assigned_by,
                returned_at=t_zone.now(),
            )

    def test_returned_by_requires_returned_at(self):
        with self.assertRaises(IntegrityError):
            Assignment.objects.create(
                device=self.device,
                employee=self.employee,
                assigned_by=self.assigned_by,
                returned_by=self.assigned_by,
            )

    def test_assignment_can_be_returned(self):
        returned_at = t_zone.now() + timedelta(seconds=1)

        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            returned_by=self.assigned_by,
            returned_at=returned_at,
        )
        self.assertEqual(assignment.assigned_by, self.assigned_by)
        self.assertEqual(assignment.returned_by, self.assigned_by)
        self.assertEqual(assignment.returned_at, returned_at)

    def test_returned_at_cannot_be_before_assigned_at(self):
        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        earlier_time = assignment.assigned_at - timedelta(days=1)

        with self.assertRaises(IntegrityError):
            Assignment.objects.filter(pk=assignment.pk).update(
                returned_by=self.assigned_by,
                returned_at=earlier_time,
            )

    def test_assignments_are_ordered_by_assigned_at_for_same_device(self):
        assignment_1 = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            returned_by=self.assigned_by,
            returned_at=t_zone.now() + timedelta(seconds=1),
        )

        assignment_2 = Assignment.objects.create(
            device=self.device,
            employee=self.assigned_by,
            assigned_by=self.employee,
            returned_by=self.employee,
            returned_at=t_zone.now() + timedelta(seconds=1),
        )

        earlier_time = t_zone.now() - timedelta(days=2)
        later_time = t_zone.now() - timedelta(days=1)

        Assignment.objects.filter(pk=assignment_1.pk).update(
            assigned_at=later_time,
        )

        Assignment.objects.filter(pk=assignment_2.pk).update(
            assigned_at=earlier_time,
        )

        assignments = list(Assignment.objects.all())

        self.assertEqual(
            [assignment.pk for assignment in assignments],
            [assignment_2.pk, assignment_1.pk],
        )

    def test_assignments_are_ordered_by_id_when_device_and_assigned_at_are_equal(self):
        assignment_1 = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            returned_by=self.assigned_by,
            returned_at=t_zone.now() + timedelta(seconds=1),
        )

        assignment_2 = Assignment.objects.create(
            device=self.device,
            employee=self.assigned_by,
            assigned_by=self.employee,
            returned_by=self.employee,
            returned_at=t_zone.now() + timedelta(seconds=1),
        )

        assigned_at = t_zone.now() - timedelta(days=1)

        Assignment.objects.filter(
            pk__in=[assignment_1.pk, assignment_2.pk]
        ).update(assigned_at=assigned_at)

        assignments = list(Assignment.objects.all())

        self.assertEqual(
            [assignment.pk for assignment in assignments],
            [assignment_1.pk, assignment_2.pk],
        )

    def test_device_can_have_new_assignment_after_previous_assignment_returned(self):
        first_assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        first_assignment.returned_by = self.assigned_by
        first_assignment.returned_at = t_zone.now()
        first_assignment.save()

        second_assignment = Assignment.objects.create(
            device=self.device,
            employee=self.assigned_by,
            assigned_by=self.employee,
        )

        self.assertIsNotNone(first_assignment.returned_at)
        self.assertEqual(second_assignment.device, self.device)
        self.assertEqual(second_assignment.device, first_assignment.device)
        self.assertIsNone(second_assignment.returned_at)
        self.assertIsNone(second_assignment.returned_by)

        self.assertEqual(
            Assignment.objects.filter(device=self.device).count(),
            2,
        )

    def test_returned_at_can_equal_assigned_at(self):
        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        Assignment.objects.filter(pk=assignment.pk).update(
            returned_by=self.assigned_by,
            returned_at=F("assigned_at"),
        )

        assignment.refresh_from_db()

        self.assertEqual(
            assignment.returned_at,
            assignment.assigned_at,
        )

    def test_assignment_notes_cannot_contain_only_whitespace_characters(self):
        invalid_notes = [
            "\t",
            "\n",
            "\r",
            "\f",
            "\v",
            " \t\n\r\f\v ",
            " ",
            "          ",
        ]

        for notes in invalid_notes:
            with self.subTest(notes=repr(notes)):
                now = t_zone.now() + timedelta(hours=1)
                with transaction.atomic():
                    assignment = Assignment.objects.create(
                        device=self.device,
                        employee=self.employee,
                        assigned_by=self.assigned_by,
                        returned_by=self.assigned_by,
                        returned_at=now,
                        notes=notes,
                    )

                    self.assertEqual(assignment.notes, '')

    def test_assignment_notes_can_be_empty(self):
        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            notes="",
        )

        self.assertEqual(assignment.notes, "")

    def test_assignment_notes_can_be_empty_without_notes(self):
        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        
        )

        self.assertEqual(assignment.notes, "")


    def test_assignment_notes_can_contain_text_with_whitespace_characters(self):
        notes = "Laptop issued\nCondition: good\tUser: John"

        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            notes=notes,
        )

        self.assertEqual(assignment.notes, "Laptop issued Condition: good User: John")

    def test_assignment_str(self):
        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            notes="New laptop issued",
        )

        result = str(assignment)

        self.assertIn(self.device.device_id, result)
        self.assertIn("John", result)
        self.assertIn("Smith", result)
        

    def test_assignment_str_full(self):
        returned_at = t_zone.now() + timedelta(seconds=1)

        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            returned_by=self.assigned_by,
            returned_at=returned_at,
            notes="New laptop issued",
        )

        expected = f"""
Assignment:
{self.device}
Assigned: 
{self.employee}
Assigned by:
{self.assigned_by}
Assigned at: {assignment.assigned_at}
Returned by:
{self.assigned_by}
Returned at: {assignment.returned_at}
"""

        self.assertEqual(str(assignment), expected)

    def test_device_cannot_be_deleted_while_assignment_exists(self):
        Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        with self.assertRaises(ProtectedError):
            self.device.delete()


    def test_device_cannot_be_deleted_while_assignment_exists_2(self):
        Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        with self.assertRaises(ProtectedError):
            self.device.delete()

    def test_employee_cannot_be_deleted_while_assignment_exists(self):
        Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        with self.assertRaises(ProtectedError):
            self.employee.delete()

    def test_assigned_by_employee_cannot_be_deleted_while_assignment_exists(self):
        Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        with self.assertRaises(ProtectedError):
            self.assigned_by.delete()

    def test_returned_by_employee_cannot_be_deleted_while_assignment_exists(self):
        Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            returned_by=self.assigned_by,
            returned_at=t_zone.now() + timedelta(seconds=1),
        )

        with self.assertRaises(ProtectedError):
            self.assigned_by.delete()

    def test_full_clean_normalizes_whitespace_only_notes(self):
        assignment = Assignment(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            notes="   ",
        )

        assignment.full_clean()
        self.assertEqual(assignment.notes, '')

    def test_full_clean_rejects_returned_at_without_returned_by(self):
        assignment = Assignment(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            returned_at=t_zone.now(),
        )

        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_full_clean_rejects_returned_by_without_returned_at(self):
        assignment = Assignment(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
            returned_by=self.assigned_by,
        )

        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_full_clean_rejects_returned_at_before_assigned_at(self):
        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        assignment.returned_by = self.assigned_by
        assignment.returned_at = assignment.assigned_at - timedelta(days=1)

        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_full_clean_rejects_multiple_active_assignments_for_device(self):
        Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        assignment = Assignment(
            device=self.device,
            employee=self.assigned_by,
            assigned_by=self.employee,
        )

        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_full_clean_accepts_valid_returned_assignment(self):
        assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.assigned_by,
        )

        assignment.returned_by = self.assigned_by
        assignment.returned_at = t_zone.now()

        assignment.full_clean()

        self.assertIsNotNone(assignment.returned_by)
        self.assertIsNotNone(assignment.returned_at)

    def test_notes_field_configuration(self):
        field = Assignment._meta.get_field("notes")

        self.assertEqual(field.max_length, 1000)
        self.assertTrue(field.blank)
        self.assertFalse(field.null)
        self.assertEqual(field.default, models.NOT_PROVIDED)

    def test_notes_cannot_be_null(self):
        with self.assertRaises(IntegrityError):
            Assignment.objects.create(
                device=self.device,
                employee=self.employee,
                assigned_by=self.assigned_by,
                notes=None,
            )

    def test_assignment_datetime_fields_configuration(self):
        assigned_at_field = Assignment._meta.get_field("assigned_at")
        returned_at_field = Assignment._meta.get_field("returned_at")

        self.assertTrue(assigned_at_field.auto_now_add)
        self.assertFalse(assigned_at_field.null)
        self.assertTrue(assigned_at_field.blank)

        self.assertTrue(returned_at_field.null)
        self.assertTrue(returned_at_field.blank)
        self.assertIsNone(returned_at_field.default)

    def test_assignment_foreign_keys_configuration(self):
        device_field = Assignment._meta.get_field("device")
        employee_field = Assignment._meta.get_field("employee")
        assigned_by_field = Assignment._meta.get_field("assigned_by")
        returned_by_field = Assignment._meta.get_field("returned_by")

        # Device
        self.assertEqual(device_field.remote_field.model, Device)
        self.assertEqual(device_field.related_model, Device)
        self.assertEqual(device_field.remote_field.on_delete, models.PROTECT)
        self.assertEqual(device_field.remote_field.related_name, "assignments")
        self.assertFalse(device_field.null)
        self.assertFalse(device_field.blank)

        # Employee
        self.assertEqual(employee_field.remote_field.model, Employee)
        self.assertEqual(employee_field.related_model, Employee)
        self.assertEqual(employee_field.remote_field.on_delete, models.PROTECT)
        self.assertFalse(employee_field.null)
        self.assertFalse(employee_field.blank)

        # Assigned by
        self.assertEqual(assigned_by_field.remote_field.model, Employee)
        self.assertEqual(assigned_by_field.related_model, Employee)
        self.assertEqual(assigned_by_field.remote_field.on_delete, models.PROTECT)
        self.assertFalse(assigned_by_field.null)
        self.assertFalse(assigned_by_field.blank)

        # Returned by
        self.assertEqual(returned_by_field.remote_field.model, Employee)
        self.assertEqual(returned_by_field.related_model, Employee)
        self.assertEqual(returned_by_field.remote_field.on_delete, models.PROTECT)
        self.assertTrue(returned_by_field.null)
        self.assertTrue(returned_by_field.blank)

        self.assertEqual(
            device_field.remote_field.related_name,
            "assignments",
        )

        self.assertEqual(
            employee_field.remote_field.related_name,
            "assignments",
        )

        self.assertEqual(
            assigned_by_field.remote_field.related_name,
            "assigned_by",
        )

        self.assertEqual(
            returned_by_field.remote_field.related_name,
            "returned_by",
        )

    def test_assignment_ordering_configuration(self):
        ordering = Assignment._meta.ordering

        # ============================================================
        # GENERAL ORDERING CONFIGURATION
        # ============================================================

        # Check that ordering is a list.
        self.assertIsInstance(ordering, list)

        # Check the number of ordering expressions.
        self.assertEqual(len(ordering), 3)

        # Check the type of every ordering element.
        for expression in ordering:
            self.assertIsInstance(expression, OrderBy)

        # Check the class names of all ordering elements.
        self.assertEqual(
            [expression.__class__.__name__ for expression in ordering],
            ["OrderBy", "OrderBy", "OrderBy"],
        )

        # ============================================================
        # FIRST ORDERING:
        # Cast(Substr("device__device_id", 8), IntegerField()).asc()
        # ============================================================

        first_ordering = ordering[0]

        # Check OrderBy class.
        self.assertIsInstance(first_ordering, OrderBy)
        self.assertEqual(first_ordering.__class__.__name__, "OrderBy")

        # Check ascending direction.
        self.assertFalse(first_ordering.descending)

        # Check explicit NULL ordering options.
        self.assertIsNone(first_ordering.nulls_first)
        self.assertIsNone(first_ordering.nulls_last)

        # Check the first ordering expression.
        cast_expression = first_ordering.expression

        self.assertIsInstance(cast_expression, Cast)
        self.assertEqual(cast_expression.__class__.__name__, "Cast")

        # Check Cast output field.
        self.assertIsInstance(cast_expression.output_field, IntegerField)
        self.assertEqual(
            cast_expression.output_field.__class__.__name__,
            "IntegerField",
        )

        # Check Cast source expressions.
        cast_source_expressions = cast_expression.get_source_expressions()

        self.assertEqual(len(cast_source_expressions), 1)

        # Check nested Substr expression.
        substr_expression = cast_source_expressions[0]

        self.assertIsInstance(substr_expression, Substr)
        self.assertEqual(substr_expression.__class__.__name__, "Substr")

        # Check Substr SQL function attribute.
        self.assertIsInstance(substr_expression.function, str)
        self.assertTrue(len(substr_expression.function) > 0)

        # Check Substr source expressions.
        substr_source_expressions = substr_expression.get_source_expressions()

        self.assertEqual(len(substr_source_expressions), 2)

        # Check first Substr argument: F("device__device_id").
        device_id_expression = substr_source_expressions[0]

        self.assertIsInstance(device_id_expression, F)
        self.assertEqual(device_id_expression.__class__.__name__, "F")
        self.assertEqual(device_id_expression.name, "device__device_id")

        # Check second Substr argument: Value(8).
        start_position_expression = substr_source_expressions[1]

        self.assertIsInstance(start_position_expression, Value)
        self.assertEqual(start_position_expression.__class__.__name__, "Value")
        self.assertEqual(start_position_expression.value, 8)

        # Check Substr output field.
        self.assertIsInstance(substr_expression.output_field, CharField)
        self.assertEqual(
            substr_expression.output_field.__class__.__name__,
            "CharField",
        )

        # Check that Cast contains the expected nested expression.
        self.assertIs(
            cast_expression.get_source_expressions()[0],
            substr_expression,
        )

        # Check that the first ordering expression is exactly Cast.
        self.assertIs(first_ordering.expression, cast_expression)

        # ============================================================
        # SECOND ORDERING:
        # F("assigned_at").asc()
        # ============================================================

        second_ordering = ordering[1]

        # Check OrderBy class.
        self.assertIsInstance(second_ordering, OrderBy)
        self.assertEqual(second_ordering.__class__.__name__, "OrderBy")

        # Check F expression.
        assigned_at_expression = second_ordering.expression

        self.assertIsInstance(assigned_at_expression, F)
        self.assertEqual(assigned_at_expression.__class__.__name__, "F")
        self.assertEqual(assigned_at_expression.name, "assigned_at")

        # Check ascending direction.
        self.assertFalse(second_ordering.descending)

        # Check explicit NULL ordering options.
        self.assertIsNone(second_ordering.nulls_first)
        self.assertIsNone(second_ordering.nulls_last)

        # Check that the expression is the expected F object.
        self.assertIs(second_ordering.expression, assigned_at_expression)

        # ============================================================
        # THIRD ORDERING:
        # F("id").asc()
        # ============================================================

        third_ordering = ordering[2]

        # Check OrderBy class.
        self.assertIsInstance(third_ordering, OrderBy)
        self.assertEqual(third_ordering.__class__.__name__, "OrderBy")

        # Check F expression.
        id_expression = third_ordering.expression

        self.assertIsInstance(id_expression, F)
        self.assertEqual(id_expression.__class__.__name__, "F")
        self.assertEqual(id_expression.name, "id")

        # Check ascending direction.
        self.assertFalse(third_ordering.descending)

        # Check explicit NULL ordering options.
        self.assertIsNone(third_ordering.nulls_first)
        self.assertIsNone(third_ordering.nulls_last)

        # Check that the expression is the expected F object.
        self.assertIs(third_ordering.expression, id_expression)

        # ============================================================
        # COMPLETE ORDERING EXPRESSION SEQUENCE
        # ============================================================

        # Check the exact order of the three expression classes.
        self.assertEqual(
            [
                expression.expression.__class__.__name__
                for expression in ordering
            ],
            ["Cast", "F", "F"],
        )

        # Check all ordering expressions are ascending.
        self.assertEqual(
            [expression.descending for expression in ordering],
            [False, False, False],
        )

        # Check all NULL ordering options.
        self.assertEqual(
            [expression.nulls_first for expression in ordering],
            [None, None, None],
        )

        self.assertEqual(
            [expression.nulls_last for expression in ordering],
            [None, None, None],
        )

        queryset = Assignment.objects.all()
        sql, params = queryset.query.sql_with_params()

        self.assertEqual(params, (8,))

        self.assertTrue(
                            "CAST(" in sql or ")::integer" in sql
                        )
        self.assertIn('"inventory_assignment"."device_id"', sql)

        self.assertRegex(sql, r"\bSUBSTR(?:ING)?\s*\(")

        self.assertTrue(
                            " AS integer)" in sql or ")::integer" in sql
                        )

        self.assertIn('"inventory_assignment"."assigned_at" ASC', sql)
        self.assertIn('"inventory_assignment"."id" ASC', sql)
        self.assertIn(
                      str(queryset.query),
                      ( 
                      '''SELECT "inventory_assignment"."id", "inventory_assignment"."device_id", "inventory_assignment"."employee_id", "inventory_assignment"."assigned_by_id", "inventory_assignment"."returned_by_id", "inventory_assignment"."assigned_at", "inventory_assignment"."returned_at", "inventory_assignment"."notes" FROM "inventory_assignment" ORDER BY CAST(SUBSTR("inventory_assignment"."device_id", 8) AS integer) ASC, "inventory_assignment"."assigned_at" ASC, "inventory_assignment"."id" ASC''',
                      '''SELECT "inventory_assignment"."id", "inventory_assignment"."device_id", "inventory_assignment"."employee_id", "inventory_assignment"."assigned_by_id", "inventory_assignment"."returned_by_id", "inventory_assignment"."assigned_at", "inventory_assignment"."returned_at", "inventory_assignment"."notes" FROM "inventory_assignment" ORDER BY (SUBSTRING("inventory_assignment"."device_id", 8))::integer ASC, "inventory_assignment"."assigned_at" ASC, "inventory_assignment"."id" ASC''',
                      )
        )
        sql, params = queryset.query.sql_with_params()
        
        self.assertIn(sql, 
                      ( 
                        '''SELECT "inventory_assignment"."id", "inventory_assignment"."device_id", "inventory_assignment"."employee_id", "inventory_assignment"."assigned_by_id", "inventory_assignment"."returned_by_id", "inventory_assignment"."assigned_at", "inventory_assignment"."returned_at", "inventory_assignment"."notes" FROM "inventory_assignment" ORDER BY CAST(SUBSTR("inventory_assignment"."device_id", %s) AS integer) ASC, "inventory_assignment"."assigned_at" ASC, "inventory_assignment"."id" ASC''',
                        '''SELECT "inventory_assignment"."id", "inventory_assignment"."device_id", "inventory_assignment"."employee_id", "inventory_assignment"."assigned_by_id", "inventory_assignment"."returned_by_id", "inventory_assignment"."assigned_at", "inventory_assignment"."returned_at", "inventory_assignment"."notes" FROM "inventory_assignment" ORDER BY (SUBSTRING("inventory_assignment"."device_id", %s))::integer ASC, "inventory_assignment"."assigned_at" ASC, "inventory_assignment"."id" ASC''',
                        )
                              )
        assert params == (8,)
        ordering = Assignment._meta.ordering
        first = ordering[0]
        cast_expression = first.expression
        assert str(type(first)) == "<class 'django.db.models.expressions.OrderBy'>"
        assert str(type(cast_expression)) == "<class 'django.db.models.functions.comparison.Cast'>"
        assert str((type(cast_expression).__name__)) == "Cast" 
        assert str(cast_expression.get_source_expressions()) ==  '[Substr(F(device__device_id), Value(8))]'
        substr_expression = cast_expression.get_source_expressions()[0]
        assert str(type(substr_expression)) == "<class 'django.db.models.functions.text.Substr'>"
        assert str(type(substr_expression).__name__) == "Substr"
        assert str(substr_expression.get_source_expressions()) == '[F(device__device_id), Value(8)]'
        source_expressions = substr_expression.get_source_expressions()
        field_expression = source_expressions[0]
        value_expression = source_expressions[1] 
        assert str(type(field_expression)) == "<class 'django.db.models.expressions.F'>"
        assert str(type(field_expression).__name__) == 'F'
        assert str(field_expression.name) == "device__device_id"
        assert str(type(value_expression)) == "<class 'django.db.models.expressions.Value'>"
        assert str(type(value_expression).__name__) == 'Value'
        assert value_expression.value == 8
        self.assertIn(
                        str(substr_expression.function),
                        ('SUBSTR', 'SUBSTRING'),
                    )
        assert str(substr_expression.template) == '%(function)s(%(expressions)s)'
        assert str(substr_expression.arg_joiner) == ', ' 
        assert str(substr_expression.output_field) == '<django.db.models.fields.CharField>'
        assert str(cast_expression.function) == 'CAST'
        assert str(cast_expression.template) == '%(function)s(%(expressions)s AS %(db_type)s)'
        assert str(cast_expression.arg_joiner) == ', ' 
        assert str(cast_expression.output_field) == '<django.db.models.fields.IntegerField>'


        assert str(substr_expression.template) == '%(function)s(%(expressions)s)'
        self.assertIn(
                        substr_expression.function, 
                        ('SUBSTR', 'SUBSTRING')
                    ) 
        assert str(cast_expression.template) == '%(function)s(%(expressions)s AS %(db_type)s)'
        assert str(cast_expression.function) == 'CAST'
        assert str(cast_expression.output_field.db_type(connection)) == 'integer'

    def test_assignment_ordering_configuration_again(self):
        ordering = Assignment._meta.ordering

        # Meta.ordering configuration
        self.assertIsInstance(ordering, list)
        self.assertEqual(len(ordering), 3)

        # First ordering expression: Cast(Substr(...), IntegerField()).asc()
        first_ordering = ordering[0]

        self.assertIsInstance(first_ordering, OrderBy)
        self.assertIsInstance(first_ordering.expression, Cast)
        self.assertFalse(first_ordering.descending)
        self.assertIsNone(first_ordering.nulls_first)
        self.assertIsNone(first_ordering.nulls_last)

        cast_expression = first_ordering.expression

        self.assertEqual(cast_expression.function, "CAST")
        self.assertEqual(
            cast_expression.template,
            "%(function)s(%(expressions)s AS %(db_type)s)",
        )
        self.assertEqual(cast_expression.arg_joiner, ", ")
        self.assertIsInstance(cast_expression.output_field, IntegerField)

        # Cast must contain exactly one source expression: Substr
        cast_sources = cast_expression.get_source_expressions()

        self.assertEqual(len(cast_sources), 1)
        self.assertIsInstance(cast_sources[0], Substr)

        substr_expression = cast_sources[0]

        # Substr configuration
        self.assertIn(
                        substr_expression.function,
                        ("SUBSTR", "SUBSTRING"),
                    )
        self.assertEqual(
            substr_expression.template,
            "%(function)s(%(expressions)s)",
        )
        self.assertEqual(substr_expression.arg_joiner, ", ")
        self.assertIsInstance(substr_expression.output_field, CharField)

        # Substr must contain exactly two source expressions
        substr_sources = substr_expression.get_source_expressions()

        self.assertEqual(len(substr_sources), 2)

        # First Substr argument: F("device__device_id")
        field_expression = substr_sources[0]

        self.assertIsInstance(field_expression, F)
        self.assertEqual(field_expression.name, "device__device_id")

        # Second Substr argument: Value(8)
        value_expression = substr_sources[1]

        self.assertIsInstance(value_expression, Value)
        self.assertEqual(value_expression.value, 8)

        # Second ordering expression: F("assigned_at").asc()
        second_ordering = ordering[1]

        self.assertIsInstance(second_ordering, OrderBy)
        self.assertIsInstance(second_ordering.expression, F)
        self.assertEqual(second_ordering.expression.name, "assigned_at")
        self.assertFalse(second_ordering.descending)
        self.assertIsNone(second_ordering.nulls_first)
        self.assertIsNone(second_ordering.nulls_last)

        # Third ordering expression: F("id").asc()
        third_ordering = ordering[2]

        self.assertIsInstance(third_ordering, OrderBy)
        self.assertIsInstance(third_ordering.expression, F)
        self.assertEqual(third_ordering.expression.name, "id")
        self.assertFalse(third_ordering.descending)
        self.assertIsNone(third_ordering.nulls_first)
        self.assertIsNone(third_ordering.nulls_last)

    def test_assignment_constraints_configuration(self):
        constraints = Assignment._meta.constraints

        self.assertEqual(len(constraints), 4)

        constraint_names = {
            constraint.name for constraint in constraints
        }

        self.assertEqual(
            constraint_names,
            {
                "unique_active_assignment_per_device",
                "assignment_return_fields_consistent",
                "assignment_return_after_assign",
                "assignment_notes_valid",
            },
        )

        unique_constraints = [
            constraint
            for constraint in constraints
            if isinstance(constraint, models.UniqueConstraint)
        ]

        check_constraints = [
            constraint
            for constraint in constraints
            if isinstance(constraint, models.CheckConstraint)
        ]

        self.assertEqual(len(unique_constraints), 1)
        self.assertEqual(len(check_constraints), 3)

    def test_assignment_verbose_names(self):
        self.assertEqual(Assignment._meta.verbose_name, "Assignment")
        self.assertEqual(Assignment._meta.verbose_name_plural, "Assignments")
        self.assertEqual(Assignment._meta.db_table, "inventory_assignment")

class FirmwareUpdateModelTest(TestCase):

    def setUp(self):
        self.category = Category.objects.create(name="Laptops")
        self.device = Device.objects.create(category=self.category)

    def test_create_firmware_update(self):
        firmware_update = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
        )

        self.assertEqual(firmware_update.device, self.device)
        self.assertEqual(firmware_update.current_version, "1.0.0")
        self.assertEqual(firmware_update.target_version, "2.0.0")
        self.assertEqual(firmware_update.status, FirmwareUpdateStatus.PENDING)
        self.assertIsNone(firmware_update.started_at)
        self.assertIsNone(firmware_update.completed_at)
        self.assertIsNotNone(firmware_update.created_at)
        self.assertEqual(firmware_update.error_message, "")

    def test_firmware_update_status_valid_combinations(self):
        now = t_zone.now()

        valid_combinations = [
            (FirmwareUpdateStatus.PENDING, None, None, ""),
            (FirmwareUpdateStatus.IN_PROGRESS, now, None, ""),
            (FirmwareUpdateStatus.COMPLETED, now, now + timedelta(minutes=10), ""),
            (FirmwareUpdateStatus.FAILED, now, now + timedelta(minutes=10), "Update failed"),
            (FirmwareUpdateStatus.CANCELLED, now, now + timedelta(minutes=10), ""),
            (FirmwareUpdateStatus.CANCELLED, None, now, ""),
        ]

        for status, started_at, completed_at, error_message in valid_combinations:
            with self.subTest(status=status, started_at=started_at):
                update = FirmwareUpdate.objects.create(
                    device=self.device,
                    current_version="1.0.0",
                    target_version="2.0.0",
                    status=status,
                    started_at=started_at,
                    completed_at=completed_at,
                    error_message=error_message,
                )

                self.assertEqual(update.status, status)
                self.assertEqual(update.started_at, started_at)
                self.assertEqual(update.completed_at, completed_at)

    def test_firmware_update_status_invalid_combinations(self):
        now = t_zone.now()

        invalid_combinations = [
            (FirmwareUpdateStatus.PENDING, now, None),
            (FirmwareUpdateStatus.PENDING, None, now),
            (FirmwareUpdateStatus.IN_PROGRESS, None, None),
            (FirmwareUpdateStatus.IN_PROGRESS, now, now),
            (FirmwareUpdateStatus.COMPLETED, None, now),
            (FirmwareUpdateStatus.FAILED, now, None),
            (FirmwareUpdateStatus.CANCELLED, None, None),
        ]

        for status, started_at, completed_at in invalid_combinations:
            with self.subTest(status=status, started_at=started_at, completed_at=completed_at):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        FirmwareUpdate.objects.create(
                            device=self.device,
                            current_version="1.0.0",
                            target_version="2.0.0",
                            status=status,
                            started_at=started_at,
                            completed_at=completed_at,
                            error_message="Update failed" if status == FirmwareUpdateStatus.FAILED else "",
                        )

    def test_completed_at_cannot_be_before_started_at(self):
        started_at = t_zone.now()
        completed_at = started_at - timedelta(minutes=10)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FirmwareUpdate.objects.create(
                    device=self.device,
                    current_version="1.0.0",
                    target_version="2.0.0",
                    status=FirmwareUpdateStatus.COMPLETED,
                    started_at=started_at,
                    completed_at=completed_at,
                )

    def test_failed_firmware_update_requires_error_message(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FirmwareUpdate.objects.create(
                    device=self.device,
                    current_version="1.0.0",
                    target_version="2.0.0",
                    status=FirmwareUpdateStatus.FAILED,
                    started_at=t_zone.now(),
                    completed_at=t_zone.now(),
                    error_message="",
                )

    def test_failed_firmware_update_accepts_error_message(self):
        firmware_update = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
            status=FirmwareUpdateStatus.FAILED,
            started_at=t_zone.now(),
            completed_at=t_zone.now(),
            error_message="Connection timeout",
        )

        self.assertEqual(firmware_update.error_message, "Connection timeout")

    def test_non_failed_firmware_update_cannot_have_error_message(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FirmwareUpdate.objects.create(
                    device=self.device,
                    current_version="1.0.0",
                    target_version="2.0.0",
                    status=FirmwareUpdateStatus.PENDING,
                    error_message="Unexpected error",
                )

    def test_current_and_target_versions_must_be_different(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FirmwareUpdate.objects.create(
                    device=self.device,
                    current_version="1.0.0",
                    target_version="1.0.0",
                )

    def test_current_and_target_versions_can_be_different(self):
        firmware_update = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
        )

        self.assertNotEqual(
            firmware_update.current_version,
            firmware_update.target_version,
        )

    def test_current_version_normalizes_whitespace_to_empty_string(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FirmwareUpdate.objects.create(
                    device=self.device,
                    current_version="   ",
                    target_version="2.0.0",
                )

    def test_target_version_normalizes_whitespace_to_empty_string(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FirmwareUpdate.objects.create(
                    device=self.device,
                    current_version="1.0.0",
                    target_version="   ",
                )

    def test_firmware_updates_are_ordered_by_device_number(self):
        device_2 = Device.objects.create(category=self.category)
        device_3 = Device.objects.create(category=self.category)

        update_3 = FirmwareUpdate.objects.create(
            device=device_3,
            current_version="1.0.0",
            target_version="2.0.0",
        )
        update_1 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
        )
        update_2 = FirmwareUpdate.objects.create(
            device=device_2,
            current_version="1.0.0",
            target_version="2.0.0",
        )

        updates = list(FirmwareUpdate.objects.all())

        self.assertEqual(
            [update.pk for update in updates],
            [update_1.pk, update_2.pk, update_3.pk],
        )

    def test_firmware_update_str(self):
        firmware_update = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
        )

        self.assertIn(str(self.device), str(firmware_update))
        self.assertIn("Old version: 1.0.0", str(firmware_update))
        self.assertIn("New version: 2.0.0", str(firmware_update))
        self.assertIn("Status: pending", str(firmware_update))

    def test_device_cannot_be_deleted_while_firmware_update_exists(self):
        FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
        )

        with self.assertRaises(ProtectedError):
            self.device.delete()

    def test_firmware_update_device_foreign_key_configuration(self):
        field = FirmwareUpdate._meta.get_field("device")

        self.assertEqual(field.related_model, Device)
        self.assertEqual(field.remote_field.on_delete, PROTECT)
        self.assertEqual(field.remote_field.related_name, "firmwareupdates")
        self.assertFalse(field.null)
        self.assertFalse(field.blank)

    def test_firmware_update_fields_configuration(self):
        current_version_field = FirmwareUpdate._meta.get_field("current_version")
        self.assertEqual(current_version_field.max_length, 10)
        self.assertFalse(current_version_field.blank)
        self.assertFalse(current_version_field.null)

        target_version_field = FirmwareUpdate._meta.get_field("target_version")
        self.assertEqual(target_version_field.max_length, 10)
        self.assertFalse(target_version_field.blank)
        self.assertFalse(target_version_field.null)

        status_field = FirmwareUpdate._meta.get_field("status")
        self.assertEqual(status_field.max_length, 20)
        self.assertEqual(status_field.default, FirmwareUpdateStatus.PENDING)
        self.assertEqual(status_field.choices, FirmwareUpdateStatus.choices)

        started_at_field = FirmwareUpdate._meta.get_field("started_at")
        self.assertTrue(started_at_field.null)
        self.assertTrue(started_at_field.blank)
        self.assertIsNone(started_at_field.default)

        completed_at_field = FirmwareUpdate._meta.get_field("completed_at")
        self.assertTrue(completed_at_field.null)
        self.assertTrue(completed_at_field.blank)
        self.assertIsNone(completed_at_field.default)

        created_at_field = FirmwareUpdate._meta.get_field("created_at")
        self.assertTrue(created_at_field.auto_now_add)

        error_message_field = FirmwareUpdate._meta.get_field("error_message")
        self.assertEqual(error_message_field.max_length, 1000)
        self.assertTrue(error_message_field.blank)
        self.assertFalse(error_message_field.null)

    def test_firmware_update_ordering_configuration(self):
        ordering = FirmwareUpdate._meta.ordering

        self.assertEqual(len(ordering), 3)

        # First ordering: device number
        self.assertIsInstance(ordering[0], OrderBy)
        self.assertIsInstance(ordering[0].expression, Cast)

        cast_expression = ordering[0].expression
        self.assertIsInstance(cast_expression.get_source_expressions()[0], Substr)

        substr_expression = cast_expression.get_source_expressions()[0]
        self.assertEqual(substr_expression.get_source_expressions()[0].name, "device__device_id")
        self.assertEqual(substr_expression.get_source_expressions()[1].value, 8)

        # Second ordering: created_at
        self.assertIsInstance(ordering[1], OrderBy)
        self.assertIsInstance(ordering[1].expression, F)
        self.assertEqual(ordering[1].expression.name, "created_at")

        # Third ordering: id
        self.assertIsInstance(ordering[2], OrderBy)
        self.assertIsInstance(ordering[2].expression, F)
        self.assertEqual(ordering[2].expression.name, "id")

    def test_firmware_updates_are_ordered_by_created_at_for_same_device(self):
        update_1 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
        )
        update_2 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="2.0.0",
            target_version="3.0.0",
        )

        now = t_zone.now()

        FirmwareUpdate.objects.filter(pk=update_1.pk).update(
            created_at=now + timedelta(minutes=10)
        )
        FirmwareUpdate.objects.filter(pk=update_2.pk).update(
            created_at=now
        )

        updates = list(FirmwareUpdate.objects.filter(device=self.device))

        self.assertEqual(
            [update.pk for update in updates],
            [update_2.pk, update_1.pk],
        )

    def test_firmware_updates_are_ordered_by_id_when_created_at_is_equal(self):
        update_1 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
        )
        update_2 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="2.0.0",
            target_version="3.0.0",
        )

        same_time = t_zone.now()

        FirmwareUpdate.objects.filter(
            pk__in=[update_1.pk, update_2.pk]
        ).update(created_at=same_time)

        updates = list(FirmwareUpdate.objects.filter(device=self.device))

        self.assertEqual(
            [update.pk for update in updates],
            [update_1.pk, update_2.pk],
        )

    def test_firmware_update_status_choices(self):
        status_field = FirmwareUpdate._meta.get_field("status")

        self.assertEqual(
            status_field.choices,
            FirmwareUpdateStatus.choices,
        )

        self.assertEqual(
            {value for value, label in status_field.choices},
            {
                "pending",
                "in_progress",
                "completed",
                "failed",
                "cancelled",
            },
        )

    def test_firmware_update_model_configuration(self):
        self.assertEqual(FirmwareUpdate._meta.verbose_name, "FirmwareUpdate")
        self.assertEqual(FirmwareUpdate._meta.verbose_name_plural, "FirmwareUpdates")
        self.assertEqual(FirmwareUpdate._meta.db_table, "inventory_firmwareupdate")

    def test_device_cannot_have_two_in_progress_firmware_updates(self):
        FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
            status=FirmwareUpdateStatus.IN_PROGRESS,
            started_at=t_zone.now(),
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FirmwareUpdate.objects.create(
                    device=self.device,
                    current_version="2.0.0",
                    target_version="3.0.0",
                    status=FirmwareUpdateStatus.IN_PROGRESS,
                    started_at=t_zone.now(),
                )

    def test_device_can_have_multiple_pending_firmware_updates(self):
        update_1 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
            status=FirmwareUpdateStatus.PENDING,
        )

        update_2 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="2.0.0",
            target_version="3.0.0",
            status=FirmwareUpdateStatus.PENDING,
        )

        self.assertEqual(
            FirmwareUpdate.objects.filter(
                device=self.device,
                status=FirmwareUpdateStatus.PENDING,
            ).count(),
            2,
        )

    def test_different_devices_can_have_in_progress_firmware_updates(self):
        device_2 = Device.objects.create(category=self.category)

        update_1 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
            status=FirmwareUpdateStatus.IN_PROGRESS,
            started_at=t_zone.now(),
        )

        update_2 = FirmwareUpdate.objects.create(
            device=device_2,
            current_version="1.0.0",
            target_version="2.0.0",
            status=FirmwareUpdateStatus.IN_PROGRESS,
            started_at=t_zone.now(),
        )

        self.assertEqual(update_1.status, FirmwareUpdateStatus.IN_PROGRESS)
        self.assertEqual(update_2.status, FirmwareUpdateStatus.IN_PROGRESS)

    def test_device_can_have_new_in_progress_update_after_previous_completed(self):
        update_1 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
            status=FirmwareUpdateStatus.IN_PROGRESS,
            started_at=t_zone.now(),
        )

        completed_at = t_zone.now() + timedelta(minutes=10)

        FirmwareUpdate.objects.filter(pk=update_1.pk).update(
            status=FirmwareUpdateStatus.COMPLETED,
            completed_at=completed_at,
        )

        update_2 = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="2.0.0",
            target_version="3.0.0",
            status=FirmwareUpdateStatus.IN_PROGRESS,
            started_at=t_zone.now(),
        )

        self.assertEqual(update_2.status, FirmwareUpdateStatus.IN_PROGRESS)

class MaintenanceModelTest(TestCase):

    def setUp(self):
        self.category = Category.objects.create(name="Laptops")
        self.department = Department.objects.create(
            code="IT",
            name="IT Department",
        )
        self.office = Office.objects.create(
            code="WAW-01",
            name="Warsaw Office",
            address="Main Street 1",
            city="Warsaw",
            country="Poland",
        )
        self.device = Device.objects.create(category=self.category)

        self.reported_by = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john.smith@example.com",
            department=self.department,
            office=self.office,
            job_title="IT Specialist",
        )
        self.assigned_to = Employee.objects.create(
            employee_id="EMP-002",
            first_name="Jane",
            last_name="Doe",
            email="jane.doe@example.com",
            department=self.department,
            office=self.office,
            job_title="IT Technician",
        )

    def test_create_maintenance(self):
        maintenance = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
        )

        self.assertEqual(maintenance.device, self.device)
        self.assertEqual(maintenance.reported_by, self.reported_by)
        self.assertEqual(maintenance.assigned_to, self.assigned_to)
        self.assertEqual(maintenance.maintenance_type, MaintenanceType.DIAGNOSTICS)
        self.assertEqual(maintenance.status, MaintenanceStatus.PENDING)
        self.assertEqual(maintenance.description, "")
        self.assertEqual(maintenance.resolution, "")
        self.assertIsNotNone(maintenance.reported_at)
        self.assertIsNone(maintenance.started_at)
        self.assertIsNone(maintenance.completed_at)

    def test_valid_status_timestamp_combinations(self):
        now = t_zone.now()

        cases = [
            (MaintenanceStatus.PENDING, None, None, ""),
            (MaintenanceStatus.IN_PROGRESS, now, None, ""),
            (MaintenanceStatus.COMPLETED, now, now + timedelta(minutes=10), "completed"),
            (MaintenanceStatus.FAILED, now, now + timedelta(minutes=10), "failed"),
            (MaintenanceStatus.CANCELLED, now, now + timedelta(minutes=10), "cancelled"),
            (MaintenanceStatus.CANCELLED, None, now, "cancelled"),
        ]

        for status, started_at, completed_at, resolution in cases:
            with self.subTest(status=status, started_at=started_at):
                Maintenance.objects.create(
                    device=self.device,
                    reported_by=self.reported_by,
                    assigned_to=self.assigned_to,
                    maintenance_type=MaintenanceType.DIAGNOSTICS,
                    status=status,
                    started_at=started_at,
                    completed_at=completed_at,
                    resolution=resolution,
                )

    def test_invalid_status_timestamp_combinations(self):
        now = t_zone.now()

        cases = [
            (MaintenanceStatus.PENDING, now, None),
            (MaintenanceStatus.PENDING, None, now),
            (MaintenanceStatus.IN_PROGRESS, None, None),
            (MaintenanceStatus.IN_PROGRESS, now, now),
            (MaintenanceStatus.COMPLETED, None, now),
            (MaintenanceStatus.FAILED, now, None),
            (MaintenanceStatus.CANCELLED, None, None),
        ]

        for status, started_at, completed_at in cases:
            with self.subTest(status=status, started_at=started_at):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        Maintenance.objects.create(
                            device=self.device,
                            reported_by=self.reported_by,
                            assigned_to=self.assigned_to,
                            maintenance_type=MaintenanceType.DIAGNOSTICS,
                            status=status,
                            started_at=started_at,
                            completed_at=completed_at,
                            resolution="Some resolution" if status in (
                                MaintenanceStatus.COMPLETED,
                                MaintenanceStatus.FAILED,
                                MaintenanceStatus.CANCELLED,
                            ) else "",
                        )

    def test_completed_at_cannot_be_before_started_at(self):
        now = t_zone.now()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Maintenance.objects.create(
                    device=self.device,
                    reported_by=self.reported_by,
                    assigned_to=self.assigned_to,
                    maintenance_type=MaintenanceType.DIAGNOSTICS,
                    status=MaintenanceStatus.COMPLETED,
                    started_at=now,
                    completed_at=now - timedelta(minutes=10),
                    resolution="Completed",
                )

    def test_completed_at_can_equal_started_at(self):
        now = t_zone.now()

        maintenance = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
            status=MaintenanceStatus.COMPLETED,
            started_at=now,
            completed_at=now,
            resolution="Completed",
        )

        self.assertEqual(maintenance.started_at, maintenance.completed_at)

    def test_completed_maintenance_requires_resolution(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Maintenance.objects.create(
                    device=self.device,
                    reported_by=self.reported_by,
                    assigned_to=self.assigned_to,
                    maintenance_type=MaintenanceType.DIAGNOSTICS,
                    status=MaintenanceStatus.COMPLETED,
                    started_at=t_zone.now(),
                    completed_at=t_zone.now(),
                )

    def test_failed_maintenance_requires_resolution(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Maintenance.objects.create(
                    device=self.device,
                    reported_by=self.reported_by,
                    assigned_to=self.assigned_to,
                    maintenance_type=MaintenanceType.DIAGNOSTICS,
                    status=MaintenanceStatus.FAILED,
                    started_at=t_zone.now(),
                    completed_at=t_zone.now(),
                )

    def test_cancelled_maintenance_can_have_empty_resolution(self):
        now = t_zone.now()

        maintenance = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
            status=MaintenanceStatus.CANCELLED,
            started_at=now,
            completed_at=now,
        )

        self.assertEqual(maintenance.resolution, "")

    def test_cancelled_maintenance_can_have_resolution(self):
        now = t_zone.now()

        maintenance = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
            status=MaintenanceStatus.CANCELLED,
            started_at=now,
            completed_at=now,
            resolution="Cancelled by administrator",
        )

        self.assertEqual(maintenance.resolution, "Cancelled by administrator")

    def test_pending_maintenance_cannot_have_resolution(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Maintenance.objects.create(
                    device=self.device,
                    reported_by=self.reported_by,
                    assigned_to=self.assigned_to,
                    maintenance_type=MaintenanceType.DIAGNOSTICS,
                    resolution="Already resolved",
                )

    def test_in_progress_maintenance_cannot_have_resolution(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Maintenance.objects.create(
                    device=self.device,
                    reported_by=self.reported_by,
                    assigned_to=self.assigned_to,
                    maintenance_type=MaintenanceType.DIAGNOSTICS,
                    status=MaintenanceStatus.IN_PROGRESS,
                    started_at=t_zone.now(),
                    resolution="Already resolved",
                )

    def test_description_normalizes_whitespace(self):
        maintenance = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
            description="  Check\n\t laptop  ",
        )

        self.assertEqual(maintenance.description, "Check laptop")

    def test_whitespace_only_description_is_normalized_to_empty(self):
        maintenance = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
            description="   ",
        )

        self.assertEqual(maintenance.description, "")

    def test_whitespace_only_resolution_is_invalid_for_completed_status(self):
        now = t_zone.now()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Maintenance.objects.create(
                    device=self.device,
                    reported_by=self.reported_by,
                    assigned_to=self.assigned_to,
                    maintenance_type=MaintenanceType.DIAGNOSTICS,
                    status=MaintenanceStatus.COMPLETED,
                    started_at=now,
                    completed_at=now,
                    resolution="   ",
                )

    def test_invalid_maintenance_type(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Maintenance.objects.create(
                    device=self.device,
                    reported_by=self.reported_by,
                    assigned_to=self.assigned_to,
                    maintenance_type="invalid_type",
                )

    def test_maintenance_type_choices(self):
        field = Maintenance._meta.get_field("maintenance_type")

        self.assertEqual(
            field.choices,
            MaintenanceType.choices,
        )

    def test_status_choices(self):
        field = Maintenance._meta.get_field("status")

        self.assertEqual(
            field.choices,
            MaintenanceStatus.choices,
        )
        self.assertEqual(field.default, MaintenanceStatus.PENDING)

    def test_maintenance_str(self):
        maintenance = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.CLEANING,
        )

        result = str(maintenance)

        self.assertIn(str(self.device), result)
        self.assertIn(str(self.reported_by), result)
        self.assertIn(str(self.assigned_to), result)
        self.assertIn("cleaning", result)
        self.assertIn("pending", result)

    def test_device_cannot_be_deleted_while_maintenance_exists(self):
        Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
        )

        with self.assertRaises(ProtectedError):
            self.device.delete()

    def test_employee_cannot_be_deleted_while_referenced(self):
        Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
        )

        with self.assertRaises(ProtectedError):
            self.reported_by.delete()

    def test_maintenance_foreign_key_configuration(self):
        device_field = Maintenance._meta.get_field("device")
        reported_by_field = Maintenance._meta.get_field("reported_by")
        assigned_to_field = Maintenance._meta.get_field("assigned_to")

        self.assertEqual(device_field.remote_field.model, Device)
        self.assertEqual(device_field.remote_field.on_delete, PROTECT)
        self.assertEqual(device_field.remote_field.related_name, "maintenances")

        self.assertEqual(reported_by_field.remote_field.model, Employee)
        self.assertEqual(reported_by_field.remote_field.on_delete, PROTECT)
        self.assertEqual(reported_by_field.remote_field.related_name, "maintenance_reported_by")

        self.assertEqual(assigned_to_field.remote_field.model, Employee)
        self.assertEqual(assigned_to_field.remote_field.on_delete, PROTECT)
        self.assertEqual(assigned_to_field.remote_field.related_name, "maintenance_assigned_to")

    def test_maintenance_constraints_configuration(self):
        constraints = Maintenance._meta.constraints

        self.assertEqual(len(constraints), 5)
        self.assertEqual(
            {constraint.name for constraint in constraints},
            {
                "maintenance_status_timestamps",
                "maintenance_completed_after_started",
                "maintenance_resolution",
                "maintenance_type_valid",
                "maintenance_description_valid",
            },
        )
        self.assertTrue(
            all(isinstance(constraint, models.CheckConstraint) for constraint in constraints)
        )

    def test_maintenance_verbose_names(self):
        self.assertEqual(Maintenance._meta.verbose_name, "Maintenance")
        self.assertEqual(Maintenance._meta.verbose_name_plural, "Maintenances")

    def test_maintenance_ordering_configuration(self):
        ordering = Maintenance._meta.ordering

        self.assertEqual(len(ordering), 3)

        self.assertIsInstance(ordering[0], OrderBy)
        self.assertIsInstance(ordering[0].expression, Cast)

        cast_expression = ordering[0].expression
        substr_expression = cast_expression.get_source_expressions()[0]

        self.assertIsInstance(substr_expression, Substr)
        self.assertEqual(
            substr_expression.get_source_expressions()[0].name,
            "device__device_id",
        )
        self.assertEqual(
            substr_expression.get_source_expressions()[1].value,
            8,
        )

        self.assertIsInstance(ordering[1], OrderBy)
        self.assertEqual(ordering[1].expression.name, "reported_at")

        self.assertIsInstance(ordering[2], OrderBy)
        self.assertEqual(ordering[2].expression.name, "id")

    def test_maintenance_foreign_keys_blank_null_configuration(self):
        for name in ("device", "reported_by", "assigned_to"):
            with self.subTest(field=name):
                field = Maintenance._meta.get_field(name)
                self.assertIsInstance(field, models.ForeignKey)
                self.assertFalse(field.blank)
                self.assertFalse(field.null)

    def test_maintenance_fields_configuration(self):
        fields = {
            field.name: field
            for field in Maintenance._meta.get_fields()
            if field.concrete
        }

        self.assertEqual(len(fields), 11)

        maintenance_type = fields["maintenance_type"]
        self.assertIsInstance(maintenance_type, models.CharField)
        self.assertEqual(maintenance_type.max_length, 30)
        self.assertEqual(maintenance_type.choices, MaintenanceType.choices)
        self.assertFalse(maintenance_type.blank)
        self.assertFalse(maintenance_type.null)

        status = fields["status"]
        self.assertIsInstance(status, models.CharField)
        self.assertEqual(status.max_length, 20)
        self.assertEqual(status.choices, MaintenanceStatus.choices)
        self.assertEqual(status.default, MaintenanceStatus.PENDING)
        self.assertFalse(status.blank)
        self.assertFalse(status.null)

        for name in ("description", "resolution"):
            with self.subTest(field=name):
                field = fields[name]
                self.assertIsInstance(field, models.CharField)
                self.assertEqual(field.max_length, 1000)
                self.assertTrue(field.blank)
                self.assertFalse(field.null)

        reported_at = fields["reported_at"]
        self.assertIsInstance(reported_at, models.DateTimeField)
        self.assertTrue(reported_at.auto_now_add)

        for name in ("started_at", "completed_at"):
            with self.subTest(field=name):
                field = fields[name]
                self.assertIsInstance(field, models.DateTimeField)
                self.assertTrue(field.null)
                self.assertTrue(field.blank)
                self.assertIsNone(field.default)
                self.assertFalse(field.auto_now_add)

    def test_maintenance_ordering_by_device_number(self):
        device_2 = Device.objects.create(category=self.category)

        maintenance_1 = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
        )
        maintenance_2 = Maintenance.objects.create(
            device=device_2,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.CLEANING,
        )

        timestamp = t_zone.now()

        Maintenance.objects.filter(
            pk__in=[maintenance_1.pk, maintenance_2.pk]
        ).update(reported_at=timestamp)

        self.assertLess(self.device.device_id, device_2.device_id)

        ordered_ids = list(
            Maintenance.objects.filter(
                pk__in=[maintenance_1.pk, maintenance_2.pk]
            ).values_list("pk", flat=True)
        )

        self.assertEqual(
            ordered_ids,
            [maintenance_1.pk, maintenance_2.pk],
        )

    def test_maintenance_ordering_by_reported_at(self):
        earlier = t_zone.now()
        later = earlier + timedelta(minutes=1)

        maintenance_later = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
        )
        maintenance_earlier = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.CLEANING,
        )

        Maintenance.objects.filter(pk=maintenance_later.pk).update(
            reported_at=later
        )
        Maintenance.objects.filter(pk=maintenance_earlier.pk).update(
            reported_at=earlier
        )

        ordered_ids = list(
            Maintenance.objects.filter(
                pk__in=[maintenance_later.pk, maintenance_earlier.pk]
            ).values_list("pk", flat=True)
        )

        self.assertEqual(
            ordered_ids,
            [maintenance_earlier.pk, maintenance_later.pk],
        )

    def test_maintenance_ordering_by_id(self):
        first_created = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.DIAGNOSTICS,
        )
        second_created = Maintenance.objects.create(
            device=self.device,
            reported_by=self.reported_by,
            assigned_to=self.assigned_to,
            maintenance_type=MaintenanceType.CLEANING,
        )

        timestamp = t_zone.now()

        Maintenance.objects.filter(
            pk__in=[first_created.pk, second_created.pk]
        ).update(reported_at=timestamp)

        ordered_ids = list(
            Maintenance.objects.filter(
                pk__in=[first_created.pk, second_created.pk]
            ).values_list("pk", flat=True)
        )

        self.assertEqual(
            ordered_ids,
            [first_created.pk, second_created.pk],
        )

class DeviceHistoryModelTest(TestCase):

    def setUp(self):
        self.category = Category.objects.create(name="Laptops")
        self.department = Department.objects.create(
            code="IT",
            name="IT Department",
        )
        self.office = Office.objects.create(
            code="WAW-01",
            name="Warsaw Office",
            address="Main Street 1",
            city="Warsaw",
            country="Poland",
        )
        self.device = Device.objects.create(category=self.category)
        self.actor = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john.smith@example.com",
            department=self.department,
            office=self.office,
            job_title="IT Specialist",
        )

    def test_create_device_history(self):
        details = {
            "old_status": "offline",
            "new_status": "online",
            "source": "admin",
        }

        event = DeviceHistory.objects.create(
            device=self.device,
            event_type=EventType.SET_ONLINE,
            actor=self.actor,
            description="Device was set online",
            details=details,
        )

        self.assertEqual(event.device, self.device)
        self.assertEqual(event.event_type, EventType.SET_ONLINE)
        self.assertEqual(event.actor, self.actor)
        self.assertEqual(event.description, "Device was set online")
        self.assertEqual(event.details, details)
        self.assertIsNotNone(event.created_at)

    def test_device_history_accepts_all_event_types(self):
        for event_type in EventType.values:
            with self.subTest(event_type=event_type):
                event = DeviceHistory.objects.create(
                    device=self.device,
                    event_type=event_type,
                    actor=self.actor,
                    description=f"Event: {event_type}",
                    details={"event": event_type},
                )

                self.assertEqual(event.event_type, event_type)

    def test_invalid_event_type(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DeviceHistory.objects.create(
                    device=self.device,
                    event_type="invalid_event",
                    actor=self.actor,
                    description="Invalid event",
                    details={},
                )

    def test_empty_description_is_invalid(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DeviceHistory.objects.create(
                    device=self.device,
                    event_type=EventType.SET_ONLINE,
                    actor=self.actor,
                    description="",
                    details={},
                )

    def test_whitespace_only_description_is_invalid(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DeviceHistory.objects.create(
                    device=self.device,
                    event_type=EventType.SET_ONLINE,
                    actor=self.actor,
                    description="   ",
                    details={},
                )

    def test_description_normalizes_whitespace(self):
        event = DeviceHistory.objects.create(
            device=self.device,
            event_type=EventType.SET_ONLINE,
            actor=self.actor,
            description="  Device\n\twas   set online  ",
            details={},
        )

        self.assertEqual(event.description, "Device was set online")

    def test_details_accepts_nested_json(self):
        details = {
            "device": {
                "old_status": "offline",
                "new_status": "online",
            },
            "changes": [
                {"field": "status", "value": "online"},
                {"field": "is_active", "value": True},
            ],
            "metadata": {
                "source": "admin",
                "automated": False,
            },
        }

        event = DeviceHistory.objects.create(
            device=self.device,
            event_type=EventType.SET_ONLINE,
            actor=self.actor,
            description="Device status changed",
            details=details,
        )

        event.refresh_from_db()
        self.assertEqual(event.details, details)

    def test_details_accepts_empty_dictionary(self):
        event = DeviceHistory.objects.create(
            device=self.device,
            event_type=EventType.ADD_NEW_DEVICE,
            actor=self.actor,
            description="New device added",
            details={},
        )

        self.assertEqual(event.details, {})

    def test_details_accepts_empty_list(self):
        event = DeviceHistory.objects.create(
            device=self.device,
            event_type=EventType.ADD_NEW_DEVICE,
            actor=self.actor,
            description="New device added",
            details=[],
        )

        self.assertEqual(event.details, [])

    def test_device_history_str(self):
        event = DeviceHistory.objects.create(
            device=self.device,
            event_type=EventType.SET_ONLINE,
            actor=self.actor,
            description="Device was set online",
            details={},
        )

        result = str(event)

        self.assertIn(str(self.device), result)
        self.assertIn(EventType.SET_ONLINE, result)

    def test_device_cannot_be_deleted_while_history_exists(self):
        DeviceHistory.objects.create(
            device=self.device,
            event_type=EventType.SET_ONLINE,
            actor=self.actor,
            description="Device was set online",
            details={},
        )

        with self.assertRaises(ProtectedError):
            self.device.delete()

    def test_actor_cannot_be_deleted_while_history_exists(self):
        DeviceHistory.objects.create(
            device=self.device,
            event_type=EventType.SET_ONLINE,
            actor=self.actor,
            description="Device was set online",
            details={},
        )

        with self.assertRaises(ProtectedError):
            self.actor.delete()

    def test_device_history_foreign_key_configuration(self):
        device_field = DeviceHistory._meta.get_field("device")
        actor_field = DeviceHistory._meta.get_field("actor")

        self.assertEqual(device_field.remote_field.model, Device)
        self.assertEqual(device_field.remote_field.on_delete, PROTECT)
        self.assertEqual(device_field.remote_field.related_name, "history_events")
        self.assertFalse(device_field.null)
        self.assertFalse(device_field.blank)

        self.assertEqual(actor_field.remote_field.model, Employee)
        self.assertEqual(actor_field.remote_field.on_delete, PROTECT)
        self.assertEqual(actor_field.remote_field.related_name, "device_history_events")
        self.assertFalse(actor_field.null)
        self.assertFalse(actor_field.blank)

    def test_device_history_fields_configuration(self):
        event_type = DeviceHistory._meta.get_field("event_type")
        description = DeviceHistory._meta.get_field("description")
        details = DeviceHistory._meta.get_field("details")
        created_at = DeviceHistory._meta.get_field("created_at")

        self.assertEqual(event_type.max_length, 50)
        self.assertEqual(event_type.choices, EventType.choices)
        self.assertFalse(event_type.blank)

        self.assertEqual(description.max_length, 1000)
        self.assertFalse(description.blank)

        self.assertIsInstance(details, models.JSONField)
        self.assertFalse(details.blank)

        self.assertTrue(created_at.auto_now_add)

    def test_device_history_ordering_configuration(self):
        self.assertEqual(
            DeviceHistory._meta.ordering,
            ["created_at", "id"],
        )

    def test_device_history_constraints_configuration(self):
        constraints = DeviceHistory._meta.constraints

        self.assertEqual(len(constraints), 2)
        self.assertEqual(
            {constraint.name for constraint in constraints},
            {
                "device_history_event_type_valid",
                "device_history_description_valid",
            },
        )
        self.assertTrue(
            all(
                isinstance(constraint, models.CheckConstraint)
                for constraint in constraints
            )
        )

    def test_device_history_verbose_names(self):
        self.assertEqual(
            DeviceHistory._meta.verbose_name,
            "DeviceHistory",
        )
        self.assertEqual(
            DeviceHistory._meta.verbose_name_plural,
            "DeviceHistories",
        )

    def test_device_history_model_configuration(self):
        self.assertEqual(
            DeviceHistory._meta.db_table,
            "inventory_devicehistory",
        )

class EmployeeHistoryModelTest(TestCase):

    def setUp(self):
        self.department = Department.objects.create(
            code="IT",
            name="IT Department",
        )
        self.office = Office.objects.create(
            code="WAW-01",
            name="Warsaw Office",
            address="Main Street 1",
            city="Warsaw",
            country="Poland",
        )
        self.employee = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john.smith@example.com",
            department=self.department,
            office=self.office,
            job_title="IT Specialist",
        )
        self.actor = Employee.objects.create(
            employee_id="EMP-002",
            first_name="Jane",
            last_name="Doe",
            email="jane.doe@example.com",
            department=self.department,
            office=self.office,
            job_title="HR Specialist",
        )

    def test_create_employee_history(self):
        details = {
            "old_department": "HR",
            "new_department": "IT",
        }

        event = EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistoryEventType.DEPARTMENT_CHANGED,
            actor=self.actor,
            description="Employee department changed",
            details=details,
        )

        self.assertEqual(event.employee, self.employee)
        self.assertEqual(event.event_type, EmployeeHistoryEventType.DEPARTMENT_CHANGED)
        self.assertEqual(event.actor, self.actor)
        self.assertEqual(event.description, "Employee department changed")
        self.assertEqual(event.details, details)
        self.assertIsNotNone(event.created_at)

    def test_employee_history_accepts_all_event_types(self):
        for event_type in EmployeeHistoryEventType.values:
            with self.subTest(event_type=event_type):
                event = EmployeeHistory.objects.create(
                    employee=self.employee,
                    event_type=event_type,
                    actor=self.actor,
                    description=f"Event: {event_type}",
                    details={"event": event_type},
                )

                self.assertEqual(event.event_type, event_type)

    def test_invalid_event_type(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                EmployeeHistory.objects.create(
                    employee=self.employee,
                    event_type="invalid_event",
                    actor=self.actor,
                    description="Invalid event",
                    details={},
                )

    def test_empty_description_is_invalid(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                EmployeeHistory.objects.create(
                    employee=self.employee,
                    event_type=EmployeeHistoryEventType.CREATED,
                    actor=self.actor,
                    description="",
                    details={},
                )

    def test_whitespace_only_description_is_invalid(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                EmployeeHistory.objects.create(
                    employee=self.employee,
                    event_type=EmployeeHistoryEventType.CREATED,
                    actor=self.actor,
                    description="   ",
                    details={},
                )

    def test_description_normalizes_whitespace(self):
        event = EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistoryEventType.PROFILE_UPDATED,
            actor=self.actor,
            description="  Employee\n\tprofile   updated  ",
            details={},
        )

        self.assertEqual(event.description, "Employee profile updated")

    def test_details_accepts_nested_json(self):
        details = {
            "profile": {
                "old_job_title": "IT Specialist",
                "new_job_title": "Senior IT Specialist",
            },
            "changes": [
                {"field": "job_title", "value": "Senior IT Specialist"},
                {"field": "is_active", "value": True},
            ],
            "metadata": {
                "source": "admin",
                "automated": False,
            },
        }

        event = EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistoryEventType.PROFILE_UPDATED,
            actor=self.actor,
            description="Employee profile updated",
            details=details,
        )

        event.refresh_from_db()
        self.assertEqual(event.details, details)

    def test_details_accepts_empty_dictionary(self):
        event = EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistoryEventType.CREATED,
            actor=self.actor,
            description="Employee created",
            details={},
        )

        self.assertEqual(event.details, {})

    def test_details_accepts_empty_list(self):
        event = EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistoryEventType.CREATED,
            actor=self.actor,
            description="Employee created",
            details=[],
        )

        self.assertEqual(event.details, [])

    def test_employee_can_be_actor(self):
        event = EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistoryEventType.PROFILE_UPDATED,
            actor=self.employee,
            description="Employee updated own profile",
            details={},
        )

        self.assertEqual(event.employee, event.actor)

    def test_employee_history_str(self):
        event = EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistoryEventType.CREATED,
            actor=self.actor,
            description="Employee created",
            details={},
        )

        result = str(event)

        self.assertIn(self.employee.employee_id, result)
        self.assertIn(EmployeeHistoryEventType.CREATED, result)

    def test_employee_cannot_be_deleted_while_history_exists(self):
        EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistoryEventType.CREATED,
            actor=self.actor,
            description="Employee created",
            details={},
        )

        with self.assertRaises(ProtectedError):
            self.employee.delete()

    def test_actor_cannot_be_deleted_while_history_exists(self):
        EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistoryEventType.CREATED,
            actor=self.actor,
            description="Employee created",
            details={},
        )

        with self.assertRaises(ProtectedError):
            self.actor.delete()

    def test_employee_history_foreign_key_configuration(self):
        employee_field = EmployeeHistory._meta.get_field("employee")
        actor_field = EmployeeHistory._meta.get_field("actor")

        self.assertEqual(employee_field.remote_field.model, Employee)
        self.assertEqual(employee_field.remote_field.on_delete, PROTECT)
        self.assertEqual(employee_field.remote_field.related_name, "history_entries")
        self.assertFalse(employee_field.null)
        self.assertFalse(employee_field.blank)

        self.assertEqual(actor_field.remote_field.model, Employee)
        self.assertEqual(actor_field.remote_field.on_delete, PROTECT)
        self.assertEqual(actor_field.remote_field.related_name, "employee_history_actions")
        self.assertFalse(actor_field.null)
        self.assertFalse(actor_field.blank)

    def test_employee_history_fields_configuration(self):
        event_type = EmployeeHistory._meta.get_field("event_type")
        description = EmployeeHistory._meta.get_field("description")
        details = EmployeeHistory._meta.get_field("details")
        created_at = EmployeeHistory._meta.get_field("created_at")

        self.assertEqual(event_type.max_length, 30)
        self.assertEqual(event_type.choices, EmployeeHistoryEventType.choices)
        self.assertFalse(event_type.blank)
        self.assertFalse(event_type.null)

        self.assertEqual(description.max_length, 1000)
        self.assertFalse(description.blank)
        self.assertFalse(description.null)

        self.assertIsInstance(details, models.JSONField)
        self.assertFalse(details.blank)

        self.assertTrue(created_at.auto_now_add)
        self.assertIsInstance(event_type, models.CharField)
        self.assertIsInstance(description, models.CharField)
        self.assertFalse(details.null)

    def test_employee_history_ordering_configuration(self):
        self.assertEqual(
            EmployeeHistory._meta.ordering,
            ["created_at", "id"],
        )

    def test_employee_history_constraints_configuration(self):
        constraints = EmployeeHistory._meta.constraints

        self.assertEqual(len(constraints), 2)
        self.assertEqual(
            {constraint.name for constraint in constraints},
            {
                "employee_history_event_type_valid",
                "employee_history_description_valid",
            },
        )
        self.assertTrue(
            all(
                isinstance(constraint, models.CheckConstraint)
                for constraint in constraints
            )
        )

    def test_employee_history_model_configuration(self):
        self.assertEqual(
            EmployeeHistory._meta.verbose_name,
            "employee history",
        )
        self.assertEqual(
            EmployeeHistory._meta.verbose_name_plural,
            "employee historys",
        )
        self.assertEqual(
            EmployeeHistory._meta.db_table,
            "inventory_employeehistory",
        )

class DeviceCounterModelTest(TestCase):

    def test_create_device_counter(self):
        counter = DeviceCounter.objects.get(pk=1)

        self.assertEqual(counter.pk, 1)
        self.assertEqual(counter.next_value, 0)

    def test_create_device_counter_with_custom_value(self):
        counter = DeviceCounter.objects.get(pk=1)

        counter.next_value = 100
        counter.save(update_fields=["next_value"])

        counter.refresh_from_db()

        self.assertEqual(counter.next_value, 100)

    def test_update_device_counter(self):
        counter = DeviceCounter.objects.get(pk=1)

        counter.next_value = 10
        counter.save(update_fields=["next_value"])

        counter.refresh_from_db()

        self.assertEqual(counter.next_value, 10)

    def test_device_counter_cannot_have_negative_value(self):
        counter = DeviceCounter.objects.get(pk=1)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DeviceCounter.objects.filter(pk=1).update(next_value=-1)

    def test_device_counter_field_configuration(self):
        field = DeviceCounter._meta.get_field("next_value")

        self.assertIsInstance(field, models.PositiveBigIntegerField)
        self.assertEqual(field.default, 0)
        self.assertFalse(field.null)
        self.assertFalse(field.blank)

    def test_device_counter_primary_key_configuration(self):
        field = DeviceCounter._meta.pk

        self.assertIsInstance(field, models.BigAutoField)
        self.assertTrue(field.primary_key)

    def test_device_counter_model_configuration(self):
        self.assertEqual(
            DeviceCounter._meta.object_name,
            "DeviceCounter",
        )
        self.assertEqual(
            DeviceCounter._meta.db_table,
            "inventory_devicecounter",
                )
        self.assertEqual(DeviceCounter._meta.verbose_name, "device counter")
        self.assertEqual(
            DeviceCounter._meta.verbose_name_plural,
            "device counters",
        )
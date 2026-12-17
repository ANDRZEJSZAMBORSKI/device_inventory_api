
import pytest

from datetime import datetime, timedelta
from unittest.mock import patch

from django.db import IntegrityError
from django.utils import timezone
from django.db import connection

from inventory.models import (
    Device,
    DeviceCounter,
    DeviceStatus,
    Manufacturer,
    Category,
)

from tests.factory_boy_factories import (
    DeviceFactory,
    ManufacturerFactory,
    CategoryFactory,
)


pytestmark = pytest.mark.django_db


class TestDeviceFactoryBoy:

    def test_create_device(self):
        device = DeviceFactory.create()

        assert isinstance(device, Device)
        assert device.pk is not None
        assert device.device_id.startswith("device-")
        assert isinstance(device.manufacturer, Manufacturer)
        assert isinstance(device.category, Category)

    def test_create_device_with_default_values(self):
        device = DeviceFactory.create()

        assert device.firmware_version == "1.0.0"
        assert device.state == DeviceStatus.OFFLINE
        assert device.last_seen_at is None

    def test_create_device_with_existing_manufacturer(self):
        manufacturer = ManufacturerFactory.create()

        device = DeviceFactory.create(manufacturer=manufacturer)

        assert device.manufacturer == manufacturer
        assert Manufacturer.objects.filter(pk=manufacturer.pk).count() == 1

    def test_create_device_with_existing_category(self):
        category = CategoryFactory.create()

        device = DeviceFactory.create(category=category)

        assert device.category == category
        assert Category.objects.filter(pk=category.pk).count() == 1

    def test_create_device_with_both_existing_foreign_keys(self):
        manufacturer = ManufacturerFactory.create()
        category = CategoryFactory.create()

        device = DeviceFactory.create(
            manufacturer=manufacturer,
            category=category,
        )

        assert device.manufacturer == manufacturer
        assert device.category == category

    def test_create_device_with_none_manufacturer(self):
        device = DeviceFactory.create(manufacturer=None)

        assert isinstance(device.manufacturer, Manufacturer)

    def test_create_device_with_none_category(self):
        device = DeviceFactory.create(category=None)

        assert isinstance(device.category, Category)

    def test_create_device_with_wrong_manufacturer_type(self):
        device = DeviceFactory.create(manufacturer="invalid")

        assert isinstance(device.manufacturer, Manufacturer)

    def test_create_device_with_wrong_category_type(self):
        device = DeviceFactory.create(category="invalid")

        assert isinstance(device.category, Category)

    def test_create_device_with_all_valid_states(self):
        for state in DeviceStatus.values:
            device = DeviceFactory.create(state=state)

            assert device.state == state

    @pytest.mark.parametrize(
        "state",
        [
            None,
            "",
            "invalid",
            "ONLINE",
            123,
            [],
            {},
        ],
    )
    def test_invalid_state_becomes_offline(self, state):
        device = DeviceFactory.create(state=state)

        assert device.state == DeviceStatus.OFFLINE

    def test_default_firmware_version(self):
        device = DeviceFactory.create()

        assert device.firmware_version == "1.0.0"

    @pytest.mark.parametrize(
        "firmware_version",
        [
            None,
            "",
            " ",
            "          ",
            "12345678901",
            123,
            [],
            {},
        ],
    )
    def test_invalid_firmware_version_becomes_default(
        self,
        firmware_version,
    ):
        device = DeviceFactory.create(
            firmware_version=firmware_version,
        )

        assert device.firmware_version == "1.0.0"

    @pytest.mark.parametrize(
        "firmware_version",
        [
            "1",
            "1.0",
            "1.0.0",
            "1234567890",
            " 1.2.3 ",
        ],
    )
    def test_valid_firmware_version_is_preserved(
        self,
        firmware_version,
    ):
        device = DeviceFactory.create(
            firmware_version=firmware_version,
        )

        assert device.firmware_version == firmware_version.strip()

    def test_last_seen_at_defaults_to_none(self):
        device = DeviceFactory.create()

        assert device.last_seen_at is None

    def test_last_seen_at_explicit_none(self):
        device = DeviceFactory.create(last_seen_at=None)

        assert device.last_seen_at is None

    def test_last_seen_at_valid_datetime_is_preserved(self):
        value = timezone.now()

        device = DeviceFactory.create(last_seen_at=value)

        assert device.last_seen_at == value

    @pytest.mark.parametrize(
        "value",
        [
            "not-a-date",
            123,
            [],
            {},
            object(),
        ],
    )
    def test_invalid_last_seen_at_becomes_datetime(self, value):
        before = timezone.now()

        device = DeviceFactory.create(last_seen_at=value)

        after = timezone.now()

        assert isinstance(device.last_seen_at, datetime)
        assert before <= device.last_seen_at <= after

    def test_device_is_saved_in_database(self):
        device = DeviceFactory.create()

        assert Device.objects.filter(pk=device.pk).exists()

    def test_device_counter_exists(self):
        assert DeviceCounter.objects.filter(pk=1).exists()

    def test_device_counter_initial_value(self):
        counter = DeviceCounter.objects.get(pk=1)

        assert counter.next_value >= 0

    def test_device_id_is_unique(self):
        first = DeviceFactory.create()
        second = DeviceFactory.create()

        assert first.device_id != second.device_id

    def test_device_id_is_generated_by_model(self):
        device = DeviceFactory.create()

        assert device.device_id.startswith("device-")
        assert device.device_id == device.pk

    def test_factory_create_batch(self):
        devices = DeviceFactory.create_batch(5)

        assert len(devices) == 5
        assert len({device.device_id for device in devices}) == 5
        assert Device.objects.count() == 5

    def test_factory_create_batch_with_shared_foreign_keys(self):
        manufacturer = ManufacturerFactory.create()
        category = CategoryFactory.create()

        devices = DeviceFactory.create_batch(
            5,
            manufacturer=manufacturer,
            category=category,
        )

        assert len(devices) == 5
        assert all(device.manufacturer == manufacturer for device in devices)
        assert all(device.category == category for device in devices)

    def test_factory_create_batch_increments_device_counter(self):
        before = DeviceCounter.objects.get(pk=1).next_value

        DeviceFactory.create_batch(5)

        after = DeviceCounter.objects.get(pk=1).next_value

        if connection.vendor == "postgresql":
            assert after == before + 5
        else:
            assert after == before

    def test_factory_retries_after_integrity_error(self):
        real_create = Device.objects.create

        with patch.object(
            Device.objects,
            "create",
            side_effect=[
                IntegrityError("Simulated integrity error"),
                real_create,
            ],
        ) as mocked_create:
            device = DeviceFactory.create()

        assert isinstance(device, Device)
        assert device.pk is not None
        assert mocked_create.call_count == 2

    def test_factory_retries_after_integrity_error(self):
        real_create = Device.objects.create
        call_count = 0

        def create_with_retry(*args, **kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 1:
                raise IntegrityError("Simulated integrity error")

            return real_create(*args, **kwargs)

        with patch.object(
            Device.objects,
            "create",
            side_effect=create_with_retry,
        ) as mocked_create:
            device = DeviceFactory.create()

        assert isinstance(device, Device)
        assert device.pk is not None
        assert mocked_create.call_count == 2


    def test_factory_recreates_foreign_keys_after_integrity_error(self):
        manufacturer_count_before = Manufacturer.objects.count()
        category_count_before = Category.objects.count()

        real_create = Device.objects.create
        call_count = 0

        def create_with_retry(*args, **kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 1:
                raise IntegrityError("Simulated integrity error")

            return real_create(*args, **kwargs)

        with patch.object(
            Device.objects,
            "create",
            side_effect=create_with_retry,
        ):
            device = DeviceFactory.create()

        assert isinstance(device, Device)
        assert device.pk is not None

        assert Manufacturer.objects.count() == manufacturer_count_before + 2
        assert Category.objects.count() == category_count_before + 2


    @pytest.mark.parametrize(
        "state",
        DeviceStatus.values,
    )
    def test_factory_preserves_valid_state(self, state):
        device = DeviceFactory.create(state=state)

        device.refresh_from_db()

        assert device.state == state


    @pytest.mark.parametrize(
        "firmware_version",
        [
            "1",
            "2.0",
            "3.1.5",
            "1234567890",
        ],
    )
    def test_factory_preserves_valid_firmware_version(self, firmware_version):
        device = DeviceFactory.create(
            firmware_version=firmware_version,
        )

        device.refresh_from_db()

        assert device.firmware_version == firmware_version


    def test_factory_preserves_manufacturer_and_category(self):
        manufacturer = ManufacturerFactory.create()
        category = CategoryFactory.create()

        device = DeviceFactory.create(
            manufacturer=manufacturer,
            category=category,
        )

        device.refresh_from_db()

        assert device.manufacturer_id == manufacturer.pk
        assert device.category_id == category.pk


    @pytest.mark.parametrize("batch_size", [1, 2, 5, 10])
    def test_factory_create_batch_generates_unique_ids(self, batch_size):
        devices = DeviceFactory.create_batch(batch_size)

        device_ids = [device.device_id for device in devices]

        assert len(device_ids) == batch_size
        assert len(set(device_ids)) == batch_size
        assert Device.objects.count() == batch_size


    def test_factory_create_batch_preserves_individual_values(self):
        devices = DeviceFactory.create_batch(
            3,
            state=DeviceStatus.ONLINE,
            firmware_version="2.0.0",
        )

        assert all(device.state == DeviceStatus.ONLINE for device in devices)
        assert all(device.firmware_version == "2.0.0" for device in devices)

    def test_create_batch_zero_raises_error(self, factory_boy_factories):
        with pytest.raises((ValueError, AssertionError)):
            factory_boy_factories[Device].create_batch(0)
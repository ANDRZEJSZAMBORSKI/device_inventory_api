
import pytest
from django.utils import timezone

from inventory.models import (
    DeviceHistory,
    Device,
    Employee,
    EventType,
    Manufacturer,
)


@pytest.mark.django_db
class TestDeviceHistoryFactoryBoy:

    def test_create_device_history(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create()

        assert isinstance(history, DeviceHistory)
        assert history.pk is not None
        assert isinstance(history.device, Device)
        assert isinstance(history.actor, Employee)
        assert history.event_type == EventType.ADD_NEW_DEVICE
        assert history.description == "Description"
        assert history.details == {}
        assert history.created_at is not None

    def test_create_with_valid_data(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        device = factory_boy_factories[Device].create()
        actor = factory_boy_factories[Employee].create()

        details = {
            "source": "test",
            "previous_value": "offline",
            "new_value": "online",
        }

        history = factory.create(
            device=device,
            actor=actor,
            event_type=EventType.SET_ONLINE,
            description="Device status changed",
            details=details,
        )

        assert history.device == device
        assert history.actor == actor
        assert history.event_type == EventType.SET_ONLINE
        assert history.description == "Device status changed"
        assert history.details == details

    def test_create_with_every_valid_event_type(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        device = factory_boy_factories[Device].create()
        actor = factory_boy_factories[Employee].create()

        for event_type in EventType.values:
            history = factory.create(
                device=device,
                actor=actor,
                event_type=event_type,
            )

            assert history.event_type == event_type

    @pytest.mark.parametrize(
        "event_type",
        [
            None,
            "",
            "invalid_event",
            "ADD_NEW_DEVICE",
            123,
            [],
            {},
        ],
    )
    def test_invalid_event_type_uses_default(
        self,
        factory_boy_factories,
        event_type,
    ):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create(event_type=event_type)

        assert history.event_type == EventType.ADD_NEW_DEVICE

    def test_missing_event_type_uses_default(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create()

        assert history.event_type == EventType.ADD_NEW_DEVICE

    def test_none_device_creates_device(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create(device=None)

        assert isinstance(history.device, Device)
        assert history.device_id is not None

    def test_missing_device_creates_device(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create()

        assert isinstance(history.device, Device)

    def test_invalid_device_creates_device(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        invalid_device = factory_boy_factories[Employee].create()

        history = factory.create(device=invalid_device)

        assert isinstance(history.device, Device)
        assert history.device_id != invalid_device.pk

    def test_none_actor_creates_employee(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create(actor=None)

        assert isinstance(history.actor, Employee)
        assert history.actor_id is not None

    def test_missing_actor_creates_employee(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create()

        assert isinstance(history.actor, Employee)

    def test_invalid_actor_creates_employee(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        invalid_actor = factory_boy_factories[Device].create()

        history = factory.create(actor=invalid_actor)

        assert isinstance(history.actor, Employee)
        assert history.actor_id != invalid_actor.pk

    def test_valid_description_is_preserved(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        description = "Firmware update started"

        history = factory.create(description=description)

        assert history.description == description

    def test_description_is_stripped(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create(
            description="  Firmware update started  "
        )

        assert history.description == "Firmware update started"

    @pytest.mark.parametrize(
        "description",
        [
            None,
            "",
            "   ",
            123,
            [],
            {},
        ],
    )
    def test_invalid_description_uses_default(
        self,
        factory_boy_factories,
        description,
    ):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create(description=description)

        assert history.description == "Description"

    def test_missing_description_uses_default(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create()

        assert history.description == "Description"

    def test_description_with_max_length_is_preserved(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[DeviceHistory]

        description = "A" * 1000

        history = factory.create(description=description)

        assert history.description == description
        assert len(history.description) == 1000

    def test_description_exceeding_max_length_uses_default(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create(description="A" * 1001)

        assert history.description == "Description"

    def test_valid_details_are_preserved(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        details = {
            "old_status": "offline",
            "new_status": "online",
            "changed_by": "admin",
            "metadata": {
                "source": "test",
                "version": 1,
            },
        }

        history = factory.create(details=details)

        assert history.details == details

    def test_empty_details_are_preserved(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create(details={})

        assert history.details == {}

    @pytest.mark.parametrize(
        "details",
        [
            None,
            [],
            (),
            "invalid",
            123,
            True,
        ],
    )
    def test_invalid_details_use_default(
        self,
        factory_boy_factories,
        details,
    ):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create(details=details)

        assert history.details == {}

    def test_missing_details_uses_default(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create()

        assert history.details == {}

    def test_created_at_is_set_automatically(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        before_creation = timezone.now()
        history = factory.create()
        after_creation = timezone.now()

        assert before_creation <= history.created_at <= after_creation

    def test_created_record_exists_in_database(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        history = factory.create()

        assert DeviceHistory.objects.filter(pk=history.pk).exists()

    def test_create_batch(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        histories = factory.create_batch(5)

        assert len(histories) == 5

        for history in histories:
            assert isinstance(history, DeviceHistory)
            assert history.pk is not None
            assert isinstance(history.device, Device)
            assert isinstance(history.actor, Employee)
            assert history.event_type == EventType.ADD_NEW_DEVICE
            assert history.description == "Description"
            assert history.details == {}

        assert DeviceHistory.objects.filter(
            pk__in=[history.pk for history in histories]
        ).count() == 5

    def test_create_batch_with_overrides(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        device = factory_boy_factories[Device].create()
        actor = factory_boy_factories[Employee].create()

        histories = factory.create_batch(
            3,
            device=device,
            actor=actor,
            event_type=EventType.SET_OFFLINE,
            description="Device went offline",
            details={"source": "batch"},
        )

        assert len(histories) == 3

        for history in histories:
            assert history.device == device
            assert history.actor == actor
            assert history.event_type == EventType.SET_OFFLINE
            assert history.description == "Device went offline"
            assert history.details == {"source": "batch"}

    def test_create_batch_with_different_devices(self, factory_boy_factories):
        factory = factory_boy_factories[DeviceHistory]

        devices = [
            factory_boy_factories[Device].create()
            for _ in range(3)
        ]

        histories = [
            factory.create(device=device)
            for device in devices
        ]

        assert len(histories) == 3

        assert {
            history.device_id for history in histories
        } == {
            device.pk for device in devices
        }

    def test_multiple_history_records_can_use_same_device(
        self,
        factory_boy_factories,
    ):
        factory = factory_boy_factories[DeviceHistory]

        device = factory_boy_factories[Device].create()
        actor = factory_boy_factories[Employee].create()

        histories = [
            factory.create(
                device=device,
                actor=actor,
                event_type=event_type,
            )
            for event_type in EventType.values
        ]

        assert len(histories) == len(EventType.values)

        assert all(
            history.device_id == device.pk
            for history in histories
        )

        assert all(
            history.actor_id == actor.pk
            for history in histories
        )

        assert DeviceHistory.objects.filter(
            device=device
        ).count() == len(EventType.values)

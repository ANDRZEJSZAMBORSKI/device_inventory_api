
import unicodedata
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from django.test import TransactionTestCase

from core.normalization import normalize_text_re
from inventory.models import Device, FirmwareUpdate, FirmwareUpdateStatus
from tests.factory_boy_factories.firmware_update_factory import (
    FirmwareUpdateFactory,
)


class TestFirmwareUpdateFactory:

    # ---------------------------------------------------------
    # Version generation
    # ---------------------------------------------------------

    @pytest.mark.parametrize(
        ("current_version", "expected"),
        [
            ("v1", "v2"),
            ("v9", "vA"),
            ("A", "B"),
            ("Я", "а"),
        ],
    )
    def test_get_next_version_returns_expected_value(
        self,
        current_version,
        expected,
    ):
        result = FirmwareUpdateFactory.get_next_version(current_version)
        assert result == expected

    @pytest.mark.parametrize(
        "current_version",
        ["v1", "v9", "A", "Я", "123456789"],
    )
    def test_get_next_version_returns_valid_character(self, current_version):
        result = FirmwareUpdateFactory.get_next_version(current_version)

        assert len(result) == len(current_version)
        assert normalize_text_re(result) != normalize_text_re(current_version)
        assert unicodedata.category(result[-1]).startswith(("L", "N"))

    def test_get_next_version_skips_surrogate_characters(self):
        result = FirmwareUpdateFactory.get_next_version(chr(0xD7FF))

        assert ord(result[-1]) > 0xDFFF
        assert not 0xD800 <= ord(result[-1]) <= 0xDFFF

    def test_get_next_version_with_empty_string_raises_error(self):
        with pytest.raises(IndexError):
            FirmwareUpdateFactory.get_next_version("")

    # ---------------------------------------------------------
    # Basic creation
    # ---------------------------------------------------------

    def test_create_returns_saved_instance(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create()

        assert isinstance(firmware_update, FirmwareUpdate)
        assert firmware_update.pk is not None
        assert FirmwareUpdate.objects.filter(pk=firmware_update.pk).exists()

    def test_create_with_device_none(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            device=None,
        )

        assert firmware_update.device_id is not None
        assert Device.objects.filter(pk=firmware_update.device_id).exists()

    def test_create_with_invalid_device(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            device="invalid",
        )

        assert firmware_update.device_id is not None
        assert Device.objects.filter(pk=firmware_update.device_id).exists()

    def test_create_uses_device_firmware_version(self, factory_boy_factories):
        device = factory_boy_factories[Device].create()

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            device=device,
            current_version="ignored",
        )

        assert firmware_update.current_version == device.firmware_version

    def test_create_preserves_valid_target_version(self, factory_boy_factories):
        device = factory_boy_factories[Device].create()

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            device=device,
            target_version="custom-2",
        )

        assert firmware_update.target_version == "custom-2"

    def test_create_strips_target_version(self, factory_boy_factories):
        device = factory_boy_factories[Device].create()

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            device=device,
            target_version="  custom-2  ",
        )

        assert firmware_update.target_version == "custom-2"

    @pytest.mark.parametrize(
        "target_version",
        [None, "", "   ", "12345678901"],
    )
    def test_create_replaces_invalid_target_version(
        self,
        factory_boy_factories,
        target_version,
    ):
        device = factory_boy_factories[Device].create()

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            device=device,
            target_version=target_version,
        )

        assert firmware_update.target_version
        assert len(firmware_update.target_version) <= 10
        assert normalize_text_re(firmware_update.current_version) != (
            normalize_text_re(firmware_update.target_version)
        )

    def test_create_replaces_target_version_equal_to_current(
        self,
        factory_boy_factories,
    ):
        device = factory_boy_factories[Device].create()

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            device=device,
            target_version=device.firmware_version,
        )

        assert normalize_text_re(firmware_update.current_version) != (
            normalize_text_re(firmware_update.target_version)
        )

    # ---------------------------------------------------------
    # Status handling
    # ---------------------------------------------------------

    def test_default_status_is_pending(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create()

        assert firmware_update.status == FirmwareUpdateStatus.PENDING

    def test_invalid_status_becomes_pending(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status="invalid_status",
        )

        assert firmware_update.status == FirmwareUpdateStatus.PENDING

    def test_none_status_becomes_pending(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=None,
        )

        assert firmware_update.status == FirmwareUpdateStatus.PENDING

    def test_pending_status_has_no_timestamps(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.PENDING,
        )

        assert firmware_update.started_at is None
        assert firmware_update.completed_at is None

    def test_pending_status_clears_supplied_timestamps(
        self,
        factory_boy_factories,
    ):
        now = timezone.now()

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.PENDING,
            started_at=now,
            completed_at=now,
        )

        assert firmware_update.started_at is None
        assert firmware_update.completed_at is None

    def test_in_progress_status_has_started_at(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.IN_PROGRESS,
        )

        assert firmware_update.started_at is not None
        assert firmware_update.completed_at is None

    def test_in_progress_status_clears_completed_at(
        self,
        factory_boy_factories,
    ):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.IN_PROGRESS,
            completed_at=timezone.now(),
        )

        assert firmware_update.completed_at is None

    @pytest.mark.parametrize(
        "status",
        [
            FirmwareUpdateStatus.COMPLETED,
            FirmwareUpdateStatus.FAILED,
        ],
    )
    def test_terminal_statuses_have_both_timestamps(
        self,
        factory_boy_factories,
        status,
    ):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=status,
        )

        assert firmware_update.started_at is not None
        assert firmware_update.completed_at is not None
        assert firmware_update.completed_at >= firmware_update.started_at

    def test_cancelled_status_without_started_at(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.CANCELLED,
        )

        assert firmware_update.started_at is None
        assert firmware_update.completed_at is not None

    def test_cancelled_status_with_started_at(self, factory_boy_factories):
        started_at = timezone.now()

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.CANCELLED,
            started_at=started_at,
        )

        assert firmware_update.started_at == started_at
        assert firmware_update.completed_at >= firmware_update.started_at

    def test_existing_in_progress_update_causes_pending_fallback(
        self,
        factory_boy_factories,
    ):
        device = factory_boy_factories[Device].create()

        first = factory_boy_factories[FirmwareUpdate].create(
            device=device,
            status=FirmwareUpdateStatus.IN_PROGRESS,
        )

        second = factory_boy_factories[FirmwareUpdate].create(
            device=device,
            status=FirmwareUpdateStatus.IN_PROGRESS,
        )

        assert first.status == FirmwareUpdateStatus.IN_PROGRESS
        assert second.status == FirmwareUpdateStatus.PENDING

    # ---------------------------------------------------------
    # Timestamp handling
    # ---------------------------------------------------------

    def test_naive_started_at_becomes_aware(self, factory_boy_factories):
        started_at = timezone.now().replace(tzinfo=None)

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.IN_PROGRESS,
            started_at=started_at,
        )

        assert timezone.is_aware(firmware_update.started_at)

    def test_naive_completed_at_becomes_aware(self, factory_boy_factories):
        started_at = timezone.now()
        completed_at = started_at + timedelta(hours=1)

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.COMPLETED,
            started_at=started_at.replace(tzinfo=None),
            completed_at=completed_at.replace(tzinfo=None),
        )

        assert timezone.is_aware(firmware_update.started_at)
        assert timezone.is_aware(firmware_update.completed_at)

    def test_completed_at_before_started_at_is_corrected(
        self,
        factory_boy_factories,
    ):
        started_at = timezone.now() + timedelta(days=10)
        completed_at = started_at - timedelta(days=1)

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.COMPLETED,
            started_at=started_at,
            completed_at=completed_at,
        )

        assert firmware_update.completed_at >= firmware_update.started_at

    def test_invalid_started_at_is_replaced(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.IN_PROGRESS,
            started_at="invalid",
        )

        assert firmware_update.started_at is not None
        assert timezone.is_aware(firmware_update.started_at)

    def test_invalid_completed_at_is_replaced(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.COMPLETED,
            completed_at="invalid",
        )

        assert firmware_update.completed_at is not None
        assert firmware_update.completed_at >= firmware_update.started_at

    # ---------------------------------------------------------
    # Error message handling
    # ---------------------------------------------------------

    def test_failed_status_has_default_error_message(self, factory_boy_factories):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.FAILED,
        )

        assert firmware_update.error_message == "Error"

    def test_failed_status_preserves_valid_error_message(
        self,
        factory_boy_factories,
    ):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.FAILED,
            error_message="  Update failed  ",
        )

        assert firmware_update.error_message == "Update failed"

    @pytest.mark.parametrize(
        "error_message",
        [None, "", "   ", "x" * 1001],
    )
    def test_failed_status_replaces_invalid_error_message(
        self,
        factory_boy_factories,
        error_message,
    ):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.FAILED,
            error_message=error_message,
        )

        assert firmware_update.error_message == "Error"

    @pytest.mark.parametrize(
        "status",
        [
            FirmwareUpdateStatus.PENDING,
            FirmwareUpdateStatus.IN_PROGRESS,
            FirmwareUpdateStatus.COMPLETED,
            FirmwareUpdateStatus.CANCELLED,
        ],
    )
    def test_non_failed_status_clears_error_message(
        self,
        factory_boy_factories,
        status,
    ):
        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=status,
            error_message="Some error",
        )

        assert firmware_update.error_message == ""

    def test_failed_status_accepts_maximum_error_message_length(
        self,
        factory_boy_factories,
    ):
        error_message = "x" * 1000

        firmware_update = factory_boy_factories[FirmwareUpdate].create(
            status=FirmwareUpdateStatus.FAILED,
            error_message=error_message,
        )

        assert firmware_update.error_message == error_message

    # ---------------------------------------------------------
    # Batch creation
    # ---------------------------------------------------------

    def test_create_batch_creates_requested_number_of_records(
        self,
        factory_boy_factories,
    ):
        firmware_updates = factory_boy_factories[FirmwareUpdate].create_batch(3)

        assert len(firmware_updates) == 3
        assert all(item.pk is not None for item in firmware_updates)
        assert FirmwareUpdate.objects.count() == 3

    def test_create_batch_zero_raises_error(self, factory_boy_factories):
        with pytest.raises((ValueError, AssertionError)):
            factory_boy_factories[FirmwareUpdate].create_batch(0)

    def test_create_batch_one_creates_one_record(self, factory_boy_factories):
        firmware_updates = factory_boy_factories[FirmwareUpdate].create_batch(1)

        assert len(firmware_updates) == 1
        assert firmware_updates[0].pk is not None

    # ---------------------------------------------------------
    # IntegrityError retry
    # ---------------------------------------------------------

    def test_create_retries_after_integrity_error(
        self,
        factory_boy_factories,
    ):
        original_create = FirmwareUpdate.objects.create
        calls = 0

        def create_with_one_failure(**kwargs):
            nonlocal calls
            calls += 1

            if calls == 1:
                raise IntegrityError("Simulated integrity error")

            return original_create(**kwargs)

        with patch.object(
            FirmwareUpdate.objects,
            "create",
            side_effect=create_with_one_failure,
        ):
            firmware_update = factory_boy_factories[FirmwareUpdate].create()

        assert firmware_update.pk is not None
        assert calls == 2


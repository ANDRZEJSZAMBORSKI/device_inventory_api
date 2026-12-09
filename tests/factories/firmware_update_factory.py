from inventory.models import Device, FirmwareUpdate, FirmwareUpdateStatus
from tests.factories.device_factory import DeviceFactory
from .base import BaseFactory
from django.utils import timezone as t_zone
from datetime import timedelta, datetime
import unicodedata
from core.normalization import normalize_text_re

class FirmwareUpdateFactory(BaseFactory):
    
    def __init__(self):
        super().__init__(FirmwareUpdate)
        self.device = DeviceFactory()

    def get_next_version(self, current_version):
        last_char = current_version[-1]
        start = ord(last_char)

        for offset in range(1, 0x110001):
            code = (start + offset) % 0x110000

        
            if 0xD800 <= code <= 0xDFFF:
                continue

            char = chr(code)
            category = unicodedata.category(char)

            
            if not (category.startswith("L") or category.startswith("N")):
                continue

            candidate = current_version[:-1] + char

            
            if normalize_text_re(candidate) != normalize_text_re(current_version):
                return candidate
        raise ValueError("No suitable Unicode character found")
    
    def create(self, **kwargs):
        self.now = t_zone.now() + timedelta(days=1)
        self.end = t_zone.now() + timedelta(days=2)
        if "device" not in kwargs or kwargs["device"] is None or not isinstance(kwargs["device"], Device):
            kwargs["device"] = self.device.create()
        kwargs["current_version"] = kwargs["device"].firmware_version
        if "target_version" in kwargs and isinstance(kwargs["target_version"], str):
            kwargs["target_version"] = kwargs["target_version"].strip()
        if "target_version" not in kwargs or kwargs["target_version"] is None or not isinstance(kwargs["target_version"], str) or kwargs["target_version"].strip() == "" or len(kwargs["target_version"]) > 10 or normalize_text_re(kwargs["target_version"]) == normalize_text_re(kwargs["current_version"]):
            kwargs["target_version"] = self.get_next_version(kwargs["current_version"])
        
        if "status" not in kwargs or kwargs["status"] is None or kwargs["status"] not in FirmwareUpdateStatus.values:

            kwargs["status"] = FirmwareUpdateStatus.PENDING
        if kwargs["status"] == FirmwareUpdateStatus.IN_PROGRESS:
            if self.model.objects.filter(
                                            device=kwargs["device"],
                                            status='in_progress',
                                                    ).exists():
                kwargs["status"] = FirmwareUpdateStatus.PENDING

        if kwargs["status"] in (
            FirmwareUpdateStatus.IN_PROGRESS, 
            FirmwareUpdateStatus.COMPLETED, 
            FirmwareUpdateStatus.CANCELLED, 
            FirmwareUpdateStatus.FAILED
            ):
            if kwargs["status"] == FirmwareUpdateStatus.CANCELLED:
                if "started_at" not in kwargs or kwargs["started_at"] is None:
                    kwargs["started_at"] = None
                elif not isinstance(kwargs["started_at"], datetime):
                    kwargs["started_at"] = self.now
                else:
                    if t_zone.is_naive(kwargs["started_at"]):
                        kwargs["started_at"] = t_zone.make_aware(kwargs["started_at"])

                    #if kwargs["started_at"] < t_zone.now() + timedelta(seconds=60):
                    #    kwargs["started_at"] = self.now

            elif (
                "started_at" not in kwargs
                or kwargs["started_at"] is None
                or not isinstance(kwargs["started_at"], datetime)
            ):
                kwargs["started_at"] = self.now
            else:
                if t_zone.is_naive(kwargs["started_at"]):
                    kwargs["started_at"] = t_zone.make_aware(kwargs["started_at"])

                #if kwargs["started_at"] < t_zone.now() + timedelta(seconds=60):
                #    kwargs["started_at"] = self.now
        else:
            kwargs["started_at"] = None
        
        if kwargs["status"] not in (FirmwareUpdateStatus.PENDING, FirmwareUpdateStatus.IN_PROGRESS):
             
            if (
                "completed_at" not in kwargs
                or kwargs["completed_at"] is None
                or not isinstance(kwargs["completed_at"], datetime)
            ):
                if kwargs["started_at"] is not None:
                    kwargs["completed_at"] = max(
                                                    self.end,
                                                    kwargs["started_at"] + timedelta(seconds=60),
                                                )
                else:
                    kwargs["completed_at"] = self.end
            else:
                if t_zone.is_naive(kwargs["completed_at"]):
                    kwargs["completed_at"] = t_zone.make_aware(kwargs["completed_at"])

                if kwargs["started_at"] is not None and kwargs["completed_at"] < kwargs["started_at"]:
                    kwargs["completed_at"] = max(
                                                    self.end,
                                                    kwargs["started_at"] + timedelta(seconds=60),
                                                )
        else:
            kwargs["completed_at"] = None
        if "error_message" in kwargs and isinstance(kwargs["error_message"], str):
            kwargs["error_message"] = kwargs["error_message"].strip()
        if kwargs["status"] == FirmwareUpdateStatus.FAILED:
            if ("error_message" not in kwargs or 
                kwargs["error_message"] is None or 
                 not isinstance(kwargs["error_message"], str) 
                 or kwargs["error_message"] == "" 
                 or len(kwargs["error_message"]) > 1000):
                kwargs["error_message"] = "Error"
            
        else:
            kwargs["error_message"] = ""

        return self.model.objects.create(**kwargs)
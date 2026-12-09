from django.db import models
from django.db.models.functions import Cast, Substr
from django.db.models import IntegerField
from django.db import transaction
from django.db import connection
from django.db.models import F
from django.db.models.functions import Lower, Trim, Upper
from django.db.models.lookups import GreaterThan
from django.db.models.functions import Length
from django.db.models import Q
from django.db.models import Value
from django.db.models.functions import Replace
from django.db.models import Expression
from core.models import BaseModel

def replace_space(text: str) -> Expression:
    return Replace(
            Replace(
                Replace(
                    Replace(
                        Replace(
                            Replace(
                                text,
                                Value(" "),
                                Value(""),
                            ),
                            Value("\t"),
                            Value(""),
                        ),
                        Value("\n"),
                        Value(""),
                    ),
                    Value("\r"),
                    Value(""),
                ),
                Value("\f"),
                Value(""),
            ),
            Value("\v"),
            Value(""),
        )

class DeviceStatus(models.TextChoices):
    ONLINE = "online", "Online"
    OFFLINE = "offline", "Offline"
    DFU_IN_PROGRESS = "dfu_in_progress", "Dfu_in_progress"
    UNDER_MAINTENANCE = "under_maintenance", "Under_maintenance"
    RETIRED = "retired", "Retired"

class FirmwareUpdateStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    IN_PROGRESS = "in_progress", "In_progress"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"
    
class DeviceQuerySet(models.QuerySet):
    def ordered_by_device_number(self):
        return (
            self.annotate(
                device_number=Cast(
                    Substr("device_id", 8),
                    IntegerField(),
                )
            )
            .order_by("device_number")
        )

class Manufacturer(BaseModel):
    name = models.CharField(max_length=100, blank=False)
    website = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
            verbose_name = "Manufacturer"
            verbose_name_plural = "Manufacturers"
            ordering = [
                            Lower(Trim("name")).asc()
                        ]
            constraints = [
                models.CheckConstraint(
                    condition=GreaterThan(
                        Length(replace_space("name")),
                        0,
                                    ),
                    name="manufacturer_name_not_blank",
                                            ),
                models.UniqueConstraint(
                    Lower(Trim("name")),
                    name="unique_manufacturer_name_ci",
                                            ),
                                        ]

class Category(BaseModel):
    name = models.CharField(max_length=100, blank=False)
    description = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Category"
        verbose_name_plural = "Categories"
        ordering = [
                            Lower(Trim("name")).asc()
                        ]
        constraints = [
                            models.UniqueConstraint(
                                Lower(Trim("name")),
                                name="unique_category_name_ci",
                            ),
                            models.CheckConstraint(
                                condition=GreaterThan(
                                    Length(replace_space("name")),
                                    0,
                                ),
                                name="category_name_not_blank",
                            ),
                        models.CheckConstraint(
                            condition=Q(description="") | GreaterThan(
                                Length(replace_space("description")),
                                0,
                                                    ),
                                name="category_description_valid",
                                                ),
                        ]
    
class Office(BaseModel):
    code = models.CharField(max_length=20, blank=False)
    name = models.CharField(max_length=100, blank=False)
    address = models.CharField(max_length=255, blank=False)
    city = models.CharField(max_length=100, blank=False)
    country = models.CharField(max_length=100, blank=False)
    is_active = models.BooleanField(blank=False, default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Office:\nName: {self.name}\nCode: {self.code}"

    class Meta:
        verbose_name = "Office"
        verbose_name_plural = "Offices"
        ordering = [
                            Upper(Trim("code")).asc()
                        ]

        constraints = [
                                    models.UniqueConstraint(
                                        Lower(Trim("code")),
                                        name="unique_office_code_ci",
                                    ),
                                    models.CheckConstraint(
                                        condition=GreaterThan(
                                            Length(replace_space("code")),
                                            0,
                                        ),
                                        name="office_code_not_blank",
                                    ),
                                    models.CheckConstraint(
                                        condition=GreaterThan(
                                            Length(replace_space("name")),
                                            0,
                                        ),
                                        name="office_name_not_blank",
                                    ),
                                    models.CheckConstraint(
                                        condition=GreaterThan(
                                            Length(replace_space("address")),
                                            0,
                                        ),
                                        name="office_address_not_blank",
                                    ),
                                    models.CheckConstraint(
                                        condition=GreaterThan(
                                            Length(replace_space("city")),
                                            0,
                                        ),
                                        name="office_city_not_blank",
                                    ),
                                    models.CheckConstraint(
                                        condition=GreaterThan(
                                            Length(replace_space("country")),
                                            0,
                                        ),
                                        name="office_country_not_blank",
                                    ),
                                ]
        
class Department(BaseModel):
    code = models.CharField(max_length=20, blank=False)
    name = models.CharField(max_length=100, blank=False)
    is_active = models.BooleanField(blank=False, default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Department:\nName: {self.name}\nCode: {self.code}"

    class Meta:
        verbose_name = "Department"
        verbose_name_plural = "Departments"
        ordering = [
                            Upper(Trim("code")).asc()
                        ]
        constraints = [
                                            models.UniqueConstraint(
                                                Lower(Trim("code")),
                                                name="unique_department_code_ci",
                                            ),
                                            models.CheckConstraint(
                                                condition=GreaterThan(
                                                    Length(replace_space("code")),
                                                    0,
                                                ),
                                                name="department_code_not_blank",
                                            ),
                                            models.CheckConstraint(
                                                condition=GreaterThan(
                                                    Length(replace_space("name")),
                                                    0,
                                                ),
                                                name="department_name_not_blank",
                                            )
                                ]
        
class Employee(BaseModel):
    employee_id = models.CharField(max_length=20, blank=False)
    first_name = models.CharField(max_length=100, blank=False)
    last_name = models.CharField(max_length=100, blank=False)
    email = models.EmailField(blank=False)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="employees", blank=False, null=False)
    job_title = models.CharField(max_length=100, blank=False)
    office = models.ForeignKey(Office, on_delete=models.PROTECT, related_name="employees", blank=False, null=False)
    is_active = models.BooleanField(blank=False, default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"""
Employee:
ID: {self.employee_id}
First name: {self.first_name}
Last name: {self.last_name}
Office: {self.office}
Department: {self.department}
Active: {'YES' if self.is_active else 'NO'}
"""

    class Meta:
        verbose_name = "Employee"
        verbose_name_plural = "Employees"
        ordering = [
                            Upper(Trim("first_name")).asc(), 
                            Upper(Trim("last_name")).asc(), 
                            Upper(Trim("employee_id")).asc()
                        ]

        constraints = [
                                                    models.UniqueConstraint(
                                                        Lower(Trim("employee_id")),
                                                        name="unique_employee_id_ci",
                                                    ),
                                                    models.CheckConstraint(
                                                        condition=GreaterThan(
                                                            Length(replace_space("employee_id")),
                                                            0,
                                                        ),
                                                        name="employee_id_not_blank",
                                                    ),
                                                    models.UniqueConstraint(
                                                        Lower(Trim("email")),
                                                        name="unique_email_ci",
                                                    ),
                                                    models.CheckConstraint(
                                                        condition=GreaterThan(
                                                            Length(replace_space("email")),
                                                            0,
                                                        ),
                                                        name="email_not_blank",
                                                    ),
                                                    models.CheckConstraint(
                                                        condition=GreaterThan(
                                                            Length(replace_space("first_name")),
                                                            0,
                                                        ),
                                                        name="first_name_not_blank",
                                                    ),
                                                    models.CheckConstraint(
                                                        condition=GreaterThan(
                                                            Length(replace_space("last_name")),
                                                            0,
                                                        ),
                                                        name="last_name_not_blank",
                                                    ),
                                                    models.CheckConstraint(
                                                        condition=GreaterThan(
                                                            Length(replace_space("job_title")),
                                                            0,
                                                        ),
                                                        name="job_title_not_blank",
                                                    ),
                                                                ]

class DeviceCounter(models.Model):
    next_value = models.PositiveBigIntegerField(default=0)

class Device(BaseModel):
    device_id = models.CharField(
                                    max_length=20,
                                    primary_key=True,
                                    editable=False,
                                )
    manufacturer = models.ForeignKey(Manufacturer, on_delete=models.SET_NULL, related_name="devices", blank=True, null=True, default=None)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="devices", blank=False, null=False)
    firmware_version = models.CharField(max_length=10, default="1.0.0") 
    state = models.CharField(
                                max_length=20,
                                choices=DeviceStatus.choices,
                                default=DeviceStatus.OFFLINE,
                            )
    last_seen_at = models.DateTimeField(auto_now_add=False, null=True, blank=True, default=None)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Device"
        verbose_name_plural = "Devices"
        ordering = [
            Cast(Substr("device_id", 8), IntegerField()).asc()
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                                state__in=DeviceStatus.values
                            ),
                name="device_state_valid"
                                    ),
            models.CheckConstraint(
                condition=GreaterThan(
                    Length(replace_space("firmware_version")),
                    0,
                                        ),
                    name="firmware_version_not_blank",
                                    ),
                        ]

    def __str__(self):
        return f"Device:\nid: {self.device_id}\nversion: {self.firmware_version}\nstate: {self.get_state_display()}"

    def save(self, *args, **kwargs):

        def scal(number: int) -> int:
            number_ = number
            k = 3
            c = 1
            while (number_:= number_ // 10) > 0:
                c += 1
            if c > k:
                k = c 
            return k
                            
        
        with transaction.atomic():
            if not self.device_id:
                if connection.vendor == "sqlite":
                
                    last_device = (
                                        Device.objects
                                        .annotate(
                                            device_number=Cast(Substr("device_id", 8), IntegerField())
                                        )
                                        .order_by("-device_number")
                                        .first()
                                    ) #Device.objects.order_by("-device_id").first()
                    number = last_device.device_number + 1 if last_device else 1 #int(last_device.device_id.split("-")[1]) + 1 if last_device else 1
                    
                elif connection.vendor == "postgresql":
                    counter = DeviceCounter.objects.select_for_update().get(pk=1)
                    counter.next_value += 1
                    counter.save(update_fields=["next_value"])
                    number = counter.next_value
            
                k = scal(number)   
                self.device_id = f"device-{number:0{k}d}"   
            super().save(*args, **kwargs)

class Assignment(BaseModel):
    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name="assignments", blank=False, null=False)
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="assignments", blank=False, null=False)
    assigned_by = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="assigned_by", blank=False, null=False)
    returned_by = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="returned_by", blank=True, null=True, default=None)
    assigned_at = models.DateTimeField(auto_now_add=True)
    returned_at = models.DateTimeField(auto_now_add=False, null=True, blank=True, default=None)
    notes = models.CharField(max_length=1000, blank=True)
    
    def __str__(self):
            return f"""
Assignment:
{self.device}
Assigned: 
{self.employee}
Assigned by:
{self.assigned_by}
Assigned at: {self.assigned_at}
Returned by:
{self.returned_by}
Returned at: {self.returned_at}
"""
    
    class Meta:
        verbose_name = "Assignment"
        verbose_name_plural = "Assignments"
        ordering = [
                       
                        Cast(Substr("device__device_id", 8), IntegerField()).asc(),
                        F("assigned_at").asc(),
                        F("id").asc()    
                    ]

        constraints = [
                        models.UniqueConstraint(
                            fields=["device"],
                            condition=Q(returned_at__isnull=True),
                            name="unique_active_assignment_per_device",
                                                ),
                        models.CheckConstraint(
                            condition=(
                                            Q(returned_by__isnull=True) & Q(returned_at__isnull=True)
                                        ) | (
                                            Q(returned_by__isnull=False) & Q(returned_at__isnull=False)
                                        ),
                            name="assignment_return_fields_consistent"
                                                ),
                        models.CheckConstraint(
                            condition=(
                                Q(returned_at__isnull=True)
                                | Q(returned_at__gte=F("assigned_at"))
                            ),
                            name="assignment_return_after_assign",
                                        ),
                        models.CheckConstraint(
                            condition=Q(notes="") | GreaterThan(
                                Length(replace_space("notes")),
                                0,
                                                    ),
                                name="assignment_notes_valid",
                                                ),
                        ]

class FirmwareUpdate(BaseModel):
    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name="firmwareupdates", blank=False, null=False)
    current_version = models.CharField(max_length=10, blank=False, null=False)
    target_version = models.CharField(max_length=10, blank=False, null=False)
    status = models.CharField(
                                    max_length=20,
                                    choices=FirmwareUpdateStatus.choices,
                                    default=FirmwareUpdateStatus.PENDING,
                                )
    started_at = models.DateTimeField(auto_now_add=False, null=True, blank=True, default=None)
    completed_at = models.DateTimeField(auto_now_add=False, null=True, blank=True, default=None)
    created_at = models.DateTimeField(auto_now_add=True)
    error_message = models.CharField(max_length=1000, blank=True)
       
    def __str__(self):
            return f"""
FirmwareUpdate:
{self.device}
Old version: {self.current_version}
New version: {self.target_version}
Status: {self.status}
Completed at: {self.completed_at}
"""
    
    class Meta:
        verbose_name = "FirmwareUpdate"
        verbose_name_plural = "FirmwareUpdates"
        ordering = [

                        Cast(Substr("device__device_id", 8), IntegerField()).asc(),
                        F("created_at").asc(),
                        F("id").asc()    
                    ] 

        constraints = [
                        models.CheckConstraint(
                            condition=(
                                           Q(status="pending") & Q(started_at__isnull=True) & Q(completed_at__isnull=True)
                                        ) | (
                                           Q(status="in_progress") & Q(started_at__isnull=False) & Q(completed_at__isnull=True)
                                        ) | (
                                           Q(status="completed") & Q(started_at__isnull=False) & Q(completed_at__isnull=False)
                                        ) | (
                                           Q(status="failed") & Q(started_at__isnull=False) & Q(completed_at__isnull=False)
                                        ) | (
                                           Q(status="cancelled") & Q(started_at__isnull=False) & Q(completed_at__isnull=False)
                                        ) | (
                                           Q(status="cancelled") & Q(started_at__isnull=True) & Q(completed_at__isnull=False)
                                                                                     
                                        ),
                            name="firmware_update_status"
                                                ),
                        models.CheckConstraint(
                            condition=(
                                Q(started_at__isnull=True)
                                | Q(completed_at__gte=F("started_at"))
                            ),
                            name="firmware_update_completed_after_started",                            
                                                ),
                        models.CheckConstraint(
                            condition=(
                                (
                                    Q(status="failed")
                                    & GreaterThan(Length(replace_space("error_message")), 0)
                                ) | (
                                    ~Q(status="failed")
                                    & Q(error_message="")
                                )
                            ),
                            name="firmware_update_error_status",
                                                ),
                        models.CheckConstraint(
                            condition=( 
                                ~Q(current_version=F("target_version"))
                            ),
                            name = "firmware_update_eqv_version"
                        ),
                        models.CheckConstraint(
                            condition=GreaterThan(
                                Length(replace_space("current_version")),
                                0,
                                                    ),
                                name="firmware_current_version_not_blank",
                                                ),
                        models.CheckConstraint(
                            condition=GreaterThan(
                                Length(replace_space("target_version")),
                                0,
                                                    ),
                                name="firmware_target_version_not_blank",
                                                ),
                        models.UniqueConstraint(
                                                fields=["device"],
                                                condition=Q(status="in_progress"),
                                                name="unique_in_progress_firmware_update_per_device",
                                            ),
                        ]

class MaintenanceType(models.TextChoices):
    HARDWARE_REPAIR = "hardware_repair", "Hardware_repair"
    DIAGNOSTICS = "diagnostics", "Diagnostics"
    CLEANING = "cleaning", "Cleaning"
    PREVENTIVE_MAINTENANCE = "preventive_maintenance", "Preventive maintenance"

class MaintenanceStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    IN_PROGRESS = "in_progress", "In progress"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"

class Maintenance(BaseModel):
    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name="maintenances", blank=False, null=False)
    reported_by = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="maintenance_reported_by", blank=False, null=False)
    assigned_to = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="maintenance_assigned_to", blank=False, null=False)
    maintenance_type = models.CharField(max_length=30, 
                                        choices=MaintenanceType.choices,
                                        blank=False,
                                        )
    status = models.CharField(
                                        max_length=20,
                                        choices=MaintenanceStatus.choices,
                                        default=MaintenanceStatus.PENDING,
                                    )
    description = models.CharField(max_length=1000, blank=True)
    resolution = models.CharField(max_length=1000, blank=True)
    reported_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(auto_now_add=False, null=True, blank=True, default=None)
    completed_at = models.DateTimeField(auto_now_add=False, null=True, blank=True, default=None)
    
    def __str__(self):
            return f"""
Maintenance:
{self.device}
Reported: 
{self.reported_by}
Assigned to:
{self.assigned_to}
Reported at: {self.reported_at}
Maintenance_type: 
{self.maintenance_type}
Status: {self.status}
"""
    class Meta:
        verbose_name = "Maintenance"
        verbose_name_plural = "Maintenances"
        ordering = [
                       
                        Cast(Substr("device__device_id", 8), IntegerField()).asc(),
                        F("reported_at").asc(),
                        F("id").asc(),    
                    ]

        constraints = [
                        models.CheckConstraint(
                            condition=(
                                           Q(status="pending") & Q(started_at__isnull=True) & Q(completed_at__isnull=True)
                                        ) | (
                                           Q(status="in_progress") & Q(started_at__isnull=False) & Q(completed_at__isnull=True)
                                        ) | (
                                           Q(status="completed") & Q(started_at__isnull=False) & Q(completed_at__isnull=False)
                                        ) | (
                                           Q(status="failed") & Q(started_at__isnull=False) & Q(completed_at__isnull=False)
                                        ) | (
                                           Q(status="cancelled") & Q(started_at__isnull=False) & Q(completed_at__isnull=False)
                                        ) | (
                                           Q(status="cancelled") & Q(started_at__isnull=True) & Q(completed_at__isnull=False)
                                                                                     
                                        ),
                            name="maintenance_status_timestamps"
                                                ),
                        models.CheckConstraint(
                            condition=(
                                Q(started_at__isnull=True)
                                | Q(completed_at__gte=F("started_at"))
                            ),
                            name="maintenance_completed_after_started",                            
                                                ),
                        models.CheckConstraint(
                            condition=(
                                (
                                    (Q(status="completed") | Q(status="failed") | Q(status="cancelled")) 
                                    & GreaterThan(Length(replace_space("resolution")), 0)
                                ) | (
                                    Q(status="cancelled")
                                    & Q(resolution="")
                                ) | ( 
                                    (Q(status="pending") | Q(status="in_progress")) 
                                    & Q(resolution="")
                                )
                            ),
                            name="maintenance_resolution",
                                                ),
                        models.CheckConstraint(
                            condition=Q(
                                maintenance_type__in=MaintenanceType.values
                                                    ),
                            name="maintenance_type_valid"
                                                            ),
                        models.CheckConstraint(
                            condition=Q(description="") | GreaterThan(
                                Length(replace_space("description")),
                                0,
                                                    ),
                                name="maintenance_description_valid",
                                                ),
                        ]
        

class EventType(models.TextChoices):
    ADD_NEW_DEVICE = "add_new_device", "Add_new_device"
    UPDATE_PENDING = "update_pending", "Update_pending"
    UPDATE_IN_PROGRESS = "update_in_progress", "Update_in_progress"
    UPDATE_COMPLETED = "update_completed", "Update_completed"
    UPDATE_FAILED = "update_failed", "Update_failed"
    UPDATE_CANCELLED = "update_cancelled", "Update_cancelled"
    MAINTENANCE_PENDING = "maintenance_pending", "Maintenance_pending"
    MAINTENANCE_IN_PROGRESS = "maintenance_in_progress", "Maintenance_in_progress"
    MAINTENANCE_COMPLETED = "maintenance_completed", "Maintenance_completed"
    MAINTENANCE_FAILED = "maintenance_failed", "Maintenance_failed"
    MAINTENANCE_CANCELLED = "maintenance_cancelled", "Maintenance_cancelled"
    SET_ONLINE = "set_online", "Set_online"
    SET_OFFLINE = "set_offline", "Set_offline"
    SET_DFU_IN_PROGRESS = "set_dfu_in_progress", "Set_dfu_in_progress"
    #SET_UNDER_MAINTENANCE = "set_under_maintenance", "Set_under_maintenance" 
    #SET_RETIRED = "set_retired", "Set_retired"
    ASSIGNED_DEVICE = "assigned_device", "Assigned_device"
    RETURNED_DEVICE = "returned_device", "Returned_device"
    DELETE_DEVICE = "delete_device", "Delete_device"
        
class DeviceHistory(BaseModel):
    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name="history_events", blank=False, null=False)
    event_type = models.CharField(max_length=50,
                                  choices=EventType.choices,
                                  blank=False)
    actor = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="device_history_events", blank=False, null=False)
    description = models.CharField(max_length=1000, blank=False)
    details = models.JSONField(blank=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
            return f"""
DeviceHistory:
{self.device}
Event type: 
{self.event_type}
"""

    class Meta:
        verbose_name = "DeviceHistory"
        verbose_name_plural = "DeviceHistories"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                                    condition=Q(
                                        event_type__in=EventType.values
                                                            ),
                                    name="device_history_event_type_valid"
                                    ),
            models.CheckConstraint(
                            condition=GreaterThan(
                                Length(replace_space("description")),
                                0,
                            ),
                            name="device_history_description_valid",
                                        ),
                        ]

class EmployeeHistoryEventType(models.TextChoices):
    CREATED = "created", "Created"
    DEPARTMENT_CHANGED = "department_changed", "Department_changed"
    OFFICE_CHANGED = "office_changed", "Office_changed"
    JOB_TITLE_CHANGED = "job_title_changed", "Job_title_changed"
    PROFILE_UPDATED = "profile_updated", "Profile_updated"
    DEACTIVATED = "deactivated", "Deactivated"
    REACTIVATED = "reactivated", "Reactivated"

class EmployeeHistory(BaseModel):
    employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="history_entries",
        blank=False,
        null=False,
    )

    event_type = models.CharField(
        max_length=30,
        choices=EmployeeHistoryEventType.choices,
        blank=False,
        null=False,
    )

    actor = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="employee_history_actions",
        blank=False,
        null=False,
    )

    description = models.CharField(
        max_length=1000,
        blank=False,
        null=False,
    )

    details = models.JSONField(
        blank=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    def __str__(self):
        return (
            f"{self.employee.employee_id} | "
            f"{self.event_type} | "
            f"{self.created_at}"
        )

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                                    condition=Q(
                                        event_type__in=EmployeeHistoryEventType.values
                                                            ),
                                    name="employee_history_event_type_valid"
                                    ),
            models.CheckConstraint(
                            condition=GreaterThan(
                                Length(replace_space("description")),
                                0,
                            ),
                            name="employee_history_description_valid",
                                        ),
                        ]
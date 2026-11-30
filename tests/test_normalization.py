from core.normalization import normalize_text_re
from django.test import TestCase
from core.normalization import (
    UNICODE_WHITESPACE,
    WHITESPACE_PATTERN,
    normalize_text_re,
    normalize_text_re_split_join,
)
from django.db.models import F, Value, CharField, TextField, JSONField, DateField
from django.db.models.functions import Concat
from django.db import IntegrityError
from django.db import transaction
from django.utils import timezone as t_zone
from django.core.exceptions import FieldDoesNotExist
from django.db import connection
from django.test import SimpleTestCase
from django.test import TransactionTestCase
from core.sqlite_triggers import get_normalized_text_fields
from inventory.models import (
    Manufacturer,
    Category,
    Office,
    Department,
    Employee,
    Device,
    Assignment,
    FirmwareUpdate,
    Maintenance,
    DeviceHistory,
    EmployeeHistory,
    DeviceStatus,
    FirmwareUpdateStatus,
    MaintenanceType,
    MaintenanceStatus,
    EventType,
    EmployeeHistoryEventType,
    DeviceCounter,
)
from django.db.models import (
    F,
    Value,
    Case,
    When,
    Q,
    ExpressionWrapper,
    Func,
    CharField,
    TextField,
)
from django.db.models.functions import (
    Concat,
    Lower,
    Upper,
    Trim,
    LTrim,
    RTrim,
    Replace,
    Substr,
    Coalesce,
    NullIf,
    Cast,
    Collate,
    Greatest,
    Least,
)
from django.db.models.functions import (
    Cast,
    Coalesce,
    Collate,
    Concat,
    Greatest,
    Least,
    Left,
    Lower,
    LPad,
    LTrim,
    MD5,
    NullIf,
    Repeat,
    Replace,
    Reverse,
    Right,
    RPad,
    RTrim,
    SHA1,
    SHA224,
    SHA256,
    SHA384,
    SHA512,
    Substr,
    Trim,
    Upper,
)
from django.db.models.expressions import RawSQL
import inspect
import django.db.models as django_models
import django.db.models.functions as django_functions
from django.db.models import Expression
from inspect import isabstract
from django.db.models.expressions import BaseExpression
from django.utils.functional import cached_property
from django.apps import apps
from core.models import BaseModel
import random
from dataclasses import field as field_dataclasses
from dataclasses import dataclass

def discover_expression_classes(module):
    expression_classes = set()

    for _, cls in inspect.getmembers(module, inspect.isclass):
        if cls.__module__.startswith("django.db.models"):
            if issubclass(cls, Expression):
                expression_classes.add(cls)

    return expression_classes

def discover_all_expression_classes():
    expression_classes = (
        discover_expression_classes(django_models)
        | discover_expression_classes(django_functions)
    )

    expression_classes.update({
        F,
        RawSQL,
    })

    return tuple(
        sorted(
            expression_classes,
            key=lambda cls: (cls.__module__, cls.__name__),
        )
    )

def get_expression_signature(cls):
    return inspect.signature(cls.__init__)

def get_expression_parameters(cls):
    signature = inspect.signature(cls.__init__)

    return {
        name: parameter
        for name, parameter in signature.parameters.items()
        if name != "self"
    }

def classify_parameters(cls):
    parameters = get_expression_parameters(cls)

    result = {
        "required": [],
        "optional": [],
        "variadic": [],
        "keyword": [],
    }

    for name, parameter in parameters.items():

        if parameter.kind == inspect.Parameter.VAR_POSITIONAL:
            result["variadic"].append(name)

        elif parameter.kind == inspect.Parameter.VAR_KEYWORD:
            result["keyword"].append(name)

        elif parameter.default is inspect.Parameter.empty:
            result["required"].append(name)

        else:
            result["optional"].append(name)

    return result

def get_expression_metadata(cls):
    parameters = get_expression_parameters(cls)

    metadata = {}

    for name, parameter in parameters.items():
        metadata[name] = {
            "kind": parameter.kind.name,
            "required": (
                            parameter.default is inspect.Parameter.empty
                            and parameter.kind not in (
                                inspect.Parameter.VAR_POSITIONAL,
                                inspect.Parameter.VAR_KEYWORD,
                            )
                        ),
            "default": (
                            None
                            if parameter.default is inspect.Parameter.empty
                            else parameter.default
                        ),
            "annotation": parameter.annotation,
        }

    return metadata

def get_expression_source(cls):
    return inspect.getsource(cls.__init__)

def get_expression_mro(cls):
    return cls.__mro__

def get_expression_class_attributes(cls):
    return {
        "arity": getattr(cls, "arity", None),
        "output_field": getattr(cls, "output_field", None),
        "allowed_default": getattr(cls, "allowed_default", None),
    }

def inspect_class_attribute(cls, attribute_name):
    try:
        attribute = inspect.getattr_static(cls, attribute_name)

    except AttributeError:
        attribute = inspect.Parameter.empty
    
    owner = next(
                        (
                            parent
                            for parent in cls.__mro__
                            if attribute_name in vars(parent)
                        ),
                        None,
                    )
    return {
        "exists": attribute is not inspect.Parameter.empty,
        "type": (
            type(attribute).__name__
            if attribute is not inspect.Parameter.empty
            else None
        ),
        "module": (
            type(attribute).__module__
            if attribute is not inspect.Parameter.empty
            else None
        ),
        "value": (
            attribute
            if attribute is not inspect.Parameter.empty
            else None
        ),
        "owner": (
            f"{owner.__module__}.{owner.__name__}"
            if owner is not None
            else None
        ),
    }

def discover_django_functions():
    return tuple(
        sorted(
            {
                cls
                for _, cls in inspect.getmembers(
                    django_functions,
                    inspect.isclass,
                )
                if cls.__module__.startswith(
                    "django.db.models.functions"
                )
            },
            key=lambda cls: (cls.__module__, cls.__name__),
        )
    )

def discover_dynamic_text_functions():
    candidates = []

    for cls in discover_django_functions():

        if cls is F:
            continue

        if not cls.__module__.endswith(".text"):
            continue

        output_field = inspect_class_attribute(
            cls,
            "output_field",
        )

        if output_field["type"] in ("text", "cached_property"):
            candidates.append(cls)

    return tuple(candidates)

def discover_expression_classes_all(module):
    expression_classes = set()

    for _, cls in inspect.getmembers(module, inspect.isclass):
        if cls.__module__.startswith("django.db.models"):
            if issubclass(cls, Expression) or hasattr(cls, "resolve_expression"):
                expression_classes.add(cls)

    return expression_classes

def discover_all_expression_classes_all():
    expression_classes = (
        discover_expression_classes_all(django_models)
        | discover_expression_classes_all(django_functions)
    )

    expression_classes.update({
        F,
        RawSQL,
    })

    return expression_classes

def has_text_output_field(cls):
    output_field = inspect_class_attribute(
        cls,
        "output_field",
    )

    if output_field["type"] == "cached_property":
        return True

    if isinstance(output_field["value"], (CharField, TextField)):
        return True

    return False

def has_text_or_dynamic_output_field(cls):
    output_field = inspect_class_attribute(
        cls,
        "output_field",
    )

    value = output_field["value"]

    return (
        isinstance(value, (CharField, TextField))
        or isinstance(value, cached_property)
    )

def has_dynamic_output_field(cls):
    output_field = inspect_class_attribute(
        cls,
        "output_field",
    )

    return isinstance(output_field["value"], cached_property)

def has_expression_argument(cls):
    parameters = get_expression_parameters(cls)

    if not parameters:
        return False

    return True

def get_first_expression_parameter(cls):
    parameters = get_expression_parameters(cls)

    if not parameters:
        return None

    return next(iter(parameters.items()))


def discover_text_function_candidates_all():
    candidates = []

    for cls in discover_all_expression_classes_all():

        if cls is F or cls is RawSQL:
            continue
        
        if not has_expression_argument(cls):
            continue

        if has_text_or_dynamic_output_field(cls):
            candidates.append(cls)

    return tuple(candidates)

def discover_dynamic_output_field_candidates_all():
    return tuple(
        cls
        for cls in discover_text_function_candidates_all()
        if has_dynamic_output_field(cls)
    )

def inspect_output_field_resolvers_all():
    results = []

    for cls in discover_dynamic_output_field_candidates_all():

        owner = next(
            (
                parent
                for parent in cls.__mro__
                if "_resolve_output_field" in vars(parent)
            ),
            None,
        )

        resolver = (
            vars(owner)["_resolve_output_field"]
            if owner is not None
            else None
        )

        results.append({
            "class": cls.__name__,
            "class_module": cls.__module__,
            "owner": (
                owner.__name__
                if owner is not None
                else None
            ),
            "owner_module": (
                owner.__module__
                if owner is not None
                else None
            ),
            "own_implementation": owner is cls,
            "resolver_type": (
                type(resolver).__name__
                if resolver is not None
                else None
            ),
        })

    return tuple(results)

def get_output_field_resolver_sources_all():
    sources = {}

    for cls in discover_dynamic_output_field_candidates_all():

        owner = next(
            (
                parent
                for parent in cls.__mro__
                if "_resolve_output_field" in vars(parent)
            ),
            None,
        )

        if owner is None:
            continue

        owner_name = (
            f"{owner.__module__}.{owner.__name__}"
        )

        if owner_name in sources:
            continue

        resolver = vars(owner)["_resolve_output_field"]

        try:
            source = inspect.getsource(resolver)
        except (OSError, TypeError):
            source = None

        sources[owner_name] = source

    return sources

class NormalizationModelFieldCoverageTest(SimpleTestCase):

    def test_all_base_models_have_expected_text_fields(self):
        expected_fields = {
            Manufacturer: ["name", "website"],
            Category: ["name", "description"],
            Office: ["code", "name", "address", "city", "country"],
            Department: ["code", "name"],
            Employee: [
                "employee_id",
                "first_name",
                "last_name",
                "email",
                "job_title",
            ],
            Device: ["device_id", "firmware_version", "state"],
            Assignment: ["notes"],
            FirmwareUpdate: [
                "current_version",
                "target_version",
                "status",
                "error_message",
            ],
            Maintenance: [
                "maintenance_type",
                "status",
                "description",
                "resolution",
            ],
            DeviceHistory: ["event_type", "description"],
            EmployeeHistory: ["event_type", "description"],
        }

        for model, expected in expected_fields.items():
            with self.subTest(model=model.__name__):
                self.assertEqual(
                    get_normalized_text_fields(model),
                    expected,
                )

    def test_device_counter_is_excluded(self):
        self.assertEqual(
            get_normalized_text_fields(DeviceCounter),
            [],
        )

class NormalizeTextTest(TestCase):
    def test_normalize_text_re(self):
        assert normalize_text_re("   Dell   Inc.   ") == "Dell Inc."
        assert normalize_text_re("Dell\t\tInc.") == "Dell Inc."
        assert normalize_text_re("\u00A0Dell\u3000") == "Dell"
        assert normalize_text_re(None) is None
        assert normalize_text_re("") == ""
        assert normalize_text_re("\u001cDell\u001c") == "\u001cDell\u001c"
        assert normalize_text_re("\uFEFFDell\uFEFF") == "\uFEFFDell\uFEFF"
        value = "  Dell\u00A0\tInc.\u3000"
        normalized = normalize_text_re(value)

        assert normalize_text_re(normalized) == normalized

    def test_unicode_whitespace_contains_25_unique_characters(self):
        self.assertEqual(len(UNICODE_WHITESPACE), 25)
        self.assertEqual(len(set(UNICODE_WHITESPACE)), 25)

    def test_unicode_whitespace_contains_exact_expected_characters(self):
        expected_codepoints = (
            *range(0x0009, 0x000E),
            0x0020,
            0x0085,
            0x00A0,
            0x1680,
            *range(0x2000, 0x200B),
            0x2028,
            0x2029,
            0x202F,
            0x205F,
            0x3000,
        )

        expected = {chr(codepoint) for codepoint in expected_codepoints}

        self.assertEqual(set(UNICODE_WHITESPACE), expected)

    def test_each_unicode_whitespace_character_is_normalized(self):
        for character in UNICODE_WHITESPACE:
            with self.subTest(codepoint=f"U+{ord(character):04X}"):
                self.assertEqual(
                    normalize_text_re(f"{character}Dell{character}"),
                    "Dell",
                )

                self.assertEqual(
                    normalize_text_re(f"Dell{character}Inc."),
                    "Dell Inc.",
                )

    def test_repeated_whitespace_is_replaced_with_single_space(self):
        self.assertEqual(
            normalize_text_re("Dell     Inc."),
            "Dell Inc.",
        )
        self.assertEqual(
            normalize_text_re("Dell\t\t\tInc."),
            "Dell Inc.",
        )
        self.assertEqual(
            normalize_text_re("Dell\n\n\nInc."),
            "Dell Inc.",
        )

    def test_mixed_whitespace_is_replaced_with_single_space(self):
        value = "Dell \t\n\u00A0\u3000 Inc."
        self.assertEqual(
            normalize_text_re(value),
            "Dell Inc.",
        )

    def test_multiple_words_are_separated_by_single_spaces(self):
        value = "  Dell\tInc.\nLatitude\u00A05510   "
        self.assertEqual(
            normalize_text_re(value),
            "Dell Inc. Latitude 5510",
            )

    def test_empty_string_remains_empty(self):
        self.assertEqual(normalize_text_re(""), "")

    def test_none_remains_none(self):
        self.assertIsNone(normalize_text_re(None))

    def test_single_whitespace_character_becomes_empty_string(self):
        for character in UNICODE_WHITESPACE:
            with self.subTest(codepoint=f"U+{ord(character):04X}"):
                self.assertEqual(normalize_text_re(character), "")

    def test_whitespace_only_string_becomes_empty_string(self):
        value = " \t\n\u00A0\u3000\u2003 "
        self.assertEqual(normalize_text_re(value), "")

    def test_string_without_whitespace_remains_unchanged(self):
        value = "DellIncLatitude5510"
        self.assertEqual(normalize_text_re(value), value)

    def test_information_separators_are_preserved(self):
        excluded_characters = "\u001c\u001d\u001e\u001f"

        for character in excluded_characters:
            with self.subTest(codepoint=f"U+{ord(character):04X}"):
                value = f"{character}Dell{character}"

                self.assertEqual(
                    normalize_text_re(value),
                    value,
                )

    def test_bom_character_is_preserved(self):
        value = "\uFEFFDell\uFEFF"

        self.assertEqual(
            normalize_text_re(value),
            value,
        )

    def test_zero_width_space_is_preserved(self):
        value = "Dell\u200BInc."

        self.assertEqual(
            normalize_text_re(value),
            value,
        )

    def test_word_joiner_is_preserved(self):
        value = "Dell\u2060Inc."

        self.assertEqual(
            normalize_text_re(value),
            value,
        )

    def test_letter_case_is_preserved(self):
        value = "  dELL   Inc.  "
        self.assertEqual(normalize_text_re(value), "dELL Inc.")

    def test_digits_are_preserved(self):
        value = "  Device   00123  "
        self.assertEqual(normalize_text_re(value), "Device 00123")

    def test_punctuation_is_preserved(self):
        value = "  Dell,   Inc.   (USA)!  "
        self.assertEqual(
            normalize_text_re(value),
            "Dell, Inc. (USA)!",
        )

    def test_emoji_are_preserved(self):
        value = "  Device   💻   🖥️  "
        self.assertEqual(
            normalize_text_re(value),
            "Device 💻 🖥️",
        )

    def test_non_latin_scripts_are_preserved(self):
        value = "  Привет   мир   東京   مرحبا  "
        self.assertEqual(
            normalize_text_re(value),
            "Привет мир 東京 مرحبا",
        )

    def test_normalization_is_idempotent(self):
        test_values = (
            "   Dell   Inc.   ",
            "\tDell\nInc.\u00A0",
            "Привет   мир",
            "Device   00123",
            "\u200BDell\uFEFF",
            "",
            "Dell",
        )

        for value in test_values:
            with self.subTest(value=repr(value)):
                normalized = normalize_text_re(value)

                self.assertEqual(
                    normalize_text_re(normalized),
                    normalized,
                )

    def test_whitespace_pattern_matches_all_25_characters(self):
        for character in UNICODE_WHITESPACE:
            with self.subTest(codepoint=f"U+{ord(character):04X}"):
                self.assertIsNotNone(
                    WHITESPACE_PATTERN.fullmatch(character)
                )

    def test_whitespace_pattern_does_not_match_excluded_characters(self):
        excluded_characters = (
            "\u001c\u001d\u001e\u001f"
            "\uFEFF"
            "\u200B"
            "\u2060"
            "\u180E"
            "\u034F"
        )

        for character in excluded_characters:
            with self.subTest(codepoint=f"U+{ord(character):04X}"):
                self.assertIsNone(
                    WHITESPACE_PATTERN.fullmatch(character)
                )

    def test_whitespace_pattern_matches_repeated_whitespace(self):
        value = " \t\n\u00A0\u3000"

        self.assertIsNotNone(
            WHITESPACE_PATTERN.fullmatch(value)
        )

    def test_large_whitespace_sequence_is_collapsed(self):
        value = "Dell" + ("\t\n\u00A0\u3000" * 10000) + "Inc."

        self.assertEqual(
            normalize_text_re(value),
            "Dell Inc.",
        )

    def test_large_text_with_repeated_whitespace(self):
        value = ("Dell   Inc.\tLatitude\n5510  " * 1000)

        expected = "Dell Inc. Latitude 5510 " * 1000
        expected = expected.rstrip()

        self.assertEqual(
            normalize_text_re(value),
            expected,
        )

    def test_large_leading_and_trailing_whitespace(self):
        value = ("\u00A0\u3000\t" * 10000) + "Dell" + ("\n\u00A0 " * 10000)

        self.assertEqual(
            normalize_text_re(value),
            "Dell",
        )

    def test_nfc_unicode_representation_is_preserved(self):
        value = "\u00E9"

        normalized = normalize_text_re(value)

        self.assertEqual(normalized, value)
        self.assertEqual(len(normalized), 1)
        self.assertEqual(ord(normalized[0]), 0x00E9)

    def test_nfd_unicode_representation_is_preserved(self):
        value = "e\u0301"

        normalized = normalize_text_re(value)

        self.assertEqual(normalized, value)
        self.assertEqual(len(normalized), 2)
        self.assertEqual(ord(normalized[0]), 0x0065)
        self.assertEqual(ord(normalized[1]), 0x0301)

    def test_integer_input_raises_type_error(self):
        with self.assertRaises(TypeError):
            normalize_text_re(123)

    def test_list_input_raises_type_error(self):
        with self.assertRaises(TypeError):
            normalize_text_re(["Dell", "Inc."])

    def test_dictionary_input_raises_type_error(self):
        with self.assertRaises(TypeError):
            normalize_text_re({"name": "Dell"})

    def test_both_implementations_normalize_ascii_whitespace_equally(self):
        value = "  Dell\t\tInc.\nLatitude   5510  "

        expected = "Dell Inc. Latitude 5510"

        self.assertEqual(normalize_text_re(value), expected)
        self.assertEqual(normalize_text_re_split_join(value), expected)

    def test_both_implementations_normalize_unicode_whitespace_equally(self):
        value = "\u00A0Dell\u3000Inc.\u2003Latitude\u202F5510\u00A0"

        expected = "Dell Inc. Latitude 5510"

        self.assertEqual(normalize_text_re(value), expected)
        self.assertEqual(normalize_text_re_split_join(value), expected)

    def test_implementations_differ_for_information_separator(self):
        value = "\u001cDell\u001c"

        self.assertEqual(
            normalize_text_re(value),
            value,
        )

        self.assertEqual(
            normalize_text_re_split_join(value),
            "Dell",
        )

    def test_implementations_preserve_bom_equally(self):
        value = "\uFEFFDell\uFEFF"

        self.assertEqual(normalize_text_re(value), value)
        self.assertEqual(normalize_text_re_split_join(value), value)

    def test_whitespace_pattern_does_not_match_adjacent_codepoints(self):
        excluded_codepoints = (
            0x0008,
            0x000E,
            0x001C,
            0x001F,
            0x0021,
            0x0084,
            0x0086,
            0x009F,
            0x00A1,
            0x167F,
            0x1681,
            0x1FFF,
            0x200B,
            0x200C,
            0x200F,
            0x2027,
            0x202A,
            0x202E,
            0x2030,
            0x205E,
            0x2060,
            0x2FFF,
            0x3001,
        )

        for codepoint in excluded_codepoints:
            character = chr(codepoint)

            with self.subTest(codepoint=f"U+{codepoint:04X}"):
                self.assertIsNone(
                    WHITESPACE_PATTERN.fullmatch(character)
                )

    def test_normalization_preserves_adjacent_codepoints(self):
        excluded_codepoints = (
            0x0008,
            0x000E,
            0x0084,
            0x0086,
            0x009F,
            0x00A1,
            0x167F,
            0x1681,
            0x1FFF,
            0x200B,
            0x200C,
            0x200F,
            0x2027,
            0x202A,
            0x202E,
            0x2030,
            0x205E,
            0x2060,
            0x2FFF,
            0x3001,
        )

        for codepoint in excluded_codepoints:
            character = chr(codepoint)
            value = f"{character}Dell{character}"

            with self.subTest(codepoint=f"U+{codepoint:04X}"):
                self.assertEqual(
                    normalize_text_re(value),
                    value,
                )

class ManufacturerNormalizationTest(TestCase):

    def test_save_normalizes_text_fields(self):
        manufacturer = Manufacturer.objects.create(
            name="  Hewlett   Packard  ",
            website="  https://www.hp.com  ",
        )

        self.assertEqual(manufacturer.name, "Hewlett Packard")
        self.assertEqual(manufacturer.website, "https://www.hp.com")
        manufacturers = list(Manufacturer.objects.all())
        self.assertEqual(manufacturers[0].name, "Hewlett Packard")
        self.assertEqual(manufacturers[0].website, "https://www.hp.com")
                
    def test_full_clean_normalizes_text_fields(self):
        manufacturer = Manufacturer(
            name="  Hewlett   Packard  ",
            website="  https://www.hp.com  ",
        )

        manufacturer.full_clean()

        self.assertEqual(manufacturer.name, "Hewlett Packard")
        self.assertEqual(manufacturer.website, "https://www.hp.com")
        manufacturers = list(Manufacturer.objects.all())
        self.assertEqual(manufacturers, [])

    def test_queryset_update_normalizes_text_fields(self):
        manufacturer = Manufacturer.objects.create(
            name="HP",
            website="https://www.hp.com",
        )

        Manufacturer.objects.filter(pk=manufacturer.pk).update(
            name="  Hewlett   Packard  ",
            website="  https://www.hp.com  ",
        )

        manufacturer.refresh_from_db()

        self.assertEqual(manufacturer.name, "Hewlett Packard")
        self.assertEqual(manufacturer.website, "https://www.hp.com")

    def test_update_normalizes_concat_expression(self):
        manufacturer = Manufacturer.objects.create(
                    name="Hewlett     Packard",
                    website="https://www.hp.com",
                )
        Manufacturer.objects.filter(pk=manufacturer.pk).update(name=Concat(F("name"), Value("   HP   ")))
        manufacturer.refresh_from_db()
        self.assertEqual(manufacturer.name, "Hewlett Packard HP") 

    def test_update_normalizes_literal_string(self):
        manufacturer = Manufacturer.objects.create(
                    name="Hewlett     Packard",
                    website="https://www.hp.com",
                )
        Manufacturer.objects.filter(pk=manufacturer.pk).update(name="  Hewlett     Packard   ")
        manufacturer.refresh_from_db()
        self.assertEqual(manufacturer.name, "Hewlett Packard")

    def test_update_rejects_none_for_non_nullable_field(self):
        manufacturer = Manufacturer.objects.create(
                            name="Hewlett Packard",
                            website="https://www.hp.com",
                        )
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Manufacturer.objects.filter(pk=manufacturer.pk).update(name=None)

    def test_update_normalizes_multiple_text_fields(self):
        manufacturer = Manufacturer.objects.create(
                    name = "Hewlett     Packard",
                    website = "  https://www.hp.com  ",
                )
        Manufacturer.objects.filter(pk=manufacturer.pk).update(name="  Hewlett     Packard   ", 
                                                               website = "  https://www.hp.com  ")
        manufacturer.refresh_from_db()
        self.assertEqual(manufacturer.name, "Hewlett Packard")
        self.assertEqual(manufacturer.website, "https://www.hp.com")

    def test_update_does_not_normalize_non_text_fields(self):
        timestamp = t_zone.now()
        manufacturer = Manufacturer.objects.create(
                            name = "Hewlett     Packard",
                            website = "  https://www.hp.com  ",
                        )
        Manufacturer.objects.filter(pk=manufacturer.pk).update(
                                        updated_at=timestamp
                                    )
        manufacturer.refresh_from_db()
        self.assertEqual(manufacturer.name, "Hewlett Packard")
        self.assertEqual(manufacturer.website, "https://www.hp.com")
        self.assertEqual(manufacturer.updated_at, timestamp)

    def test_update_skips_normalization_for_unknown_field(self):
        manufacturer = Manufacturer.objects.create(
                                    name="Hewlett Packard",
                                    website="https://www.hp.com",
                                )
        with self.assertRaises(FieldDoesNotExist):
            Manufacturer.objects.filter(pk=manufacturer.pk).update(
                unknown_field="  test  "
            )

    def test_update_normalizes_f_expression(self):
        manufacturer = Manufacturer.objects.create(
                                    name = "Hewlett     Packard",
                                    website = "  https://www.hp.com  ",
                                )
        Manufacturer.objects.filter(pk=manufacturer.pk).update(
                                                                    name=F("name")
                                                                )
        manufacturer.refresh_from_db()
        self.assertEqual(manufacturer.name, "Hewlett Packard")

class NormalizeTextSQLTest(TestCase):

    def test_sql_function_normalizes_whitespace(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        test_cases = [
            ("   HP   Inc   ", "HP Inc"),
            ("Hewlett       Packard", "Hewlett Packard"),
            ("  HP    Inc   Ltd  ", "HP Inc Ltd"),
            ("HP\tInc", "HP Inc"),
            ("HP\nInc", "HP Inc"),
            ("HP\r\nInc", "HP Inc"),
            ("", ""),
        ]

        with connection.cursor() as cursor:
            for input_text, expected in test_cases:
                with self.subTest(input_text=repr(input_text)):
                    cursor.execute(
                        "SELECT normalize_text(%s)",
                        [input_text],
                    )
                    result = cursor.fetchone()[0]

                    self.assertEqual(result, expected)

    def test_sql_function_normalizes_all_unicode_whitespace(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        whitespace_codes = [
            9, 10, 11, 12, 13,
            32, 133, 160, 5760,
            8192, 8193, 8194, 8195, 8196,
            8197, 8198, 8199, 8200, 8201,
            8202, 8232, 8233, 8239, 8287,
            12288,
        ]

        with connection.cursor() as cursor:
            for code in whitespace_codes:
                with self.subTest(code=code):
                    whitespace = chr(code)
                    input_text = f"HP{whitespace}Inc"

                    cursor.execute(
                        "SELECT normalize_text(%s)",
                        [input_text],
                    )
                    result = cursor.fetchone()[0]

                    self.assertEqual(result, "HP Inc")

    def test_sql_function_returns_none_for_null(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [None],
            )
            result = cursor.fetchone()[0]

        self.assertIsNone(result)

    def test_sql_function_returns_empty_string_for_empty_input(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [""],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "")

    def test_sql_function_returns_empty_string_for_whitespace_only_input(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        whitespace = (
            "\t\n\v\f\r "
            "\u0085\u00a0\u1680"
            "\u2000\u2001\u2002\u2003\u2004\u2005"
            "\u2006\u2007\u2008\u2009\u200a"
            "\u2028\u2029\u202f\u205f\u3000"
        )

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [whitespace],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "")

    def test_sql_function_preserves_non_whitespace_characters(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        source = "  Łódź—HP/EliteBook_840!  "

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [source],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "Łódź—HP/EliteBook_840!")

    def test_sql_function_is_idempotent(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        source = "\t  HP\u00a0\u00a0EliteBook   840 \n"

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [source],
            )
            first_result = cursor.fetchone()[0]

            cursor.execute(
                "SELECT normalize_text(%s)",
                [first_result],
            )
            second_result = cursor.fetchone()[0]

        self.assertEqual(first_result, "HP EliteBook 840")
        self.assertEqual(second_result, first_result)

    def test_sql_function_normalizes_long_input(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        source = ("HP\u00a0EliteBook\t840   " * 1000).strip()

        expected = " ".join(["HP EliteBook 840"] * 1000)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [source],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, expected)

    def test_sql_function_preserves_word_boundaries(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        source = "Device\u00a0Inventory\tManagement\nSystem"

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [source],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(
            result,
            "Device Inventory Management System",
        )

    def test_sql_function_normalizes_mixed_adjacent_whitespace(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        source = "HP \t\n\u00a0\u2003\r\n Inc"

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [source],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "HP Inc")

    def test_sql_function_removes_mixed_whitespace_at_boundaries(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        source = "\t\u00a0\u2003HP EliteBook 840 \u2002\r\n"

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [source],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "HP EliteBook 840")

    def test_sql_function_preserves_input_without_whitespace(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        source = "HP—EliteBook_840/Pro!"

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [source],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, source)

    def test_sql_function_preserves_whitespace_around_punctuation(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        source = "(\t HP\u00a0)"

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [source],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "( HP )")

    def test_sql_function_has_expected_postgresql_properties(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    p.provolatile,
                    p.proparallel,
                    p.prorettype::regtype::text
                FROM pg_proc AS p
                JOIN pg_namespace AS n
                    ON n.oid = p.pronamespace
                WHERE n.nspname = current_schema()
                    AND p.proname = 'normalize_text'
                    AND p.pronargs = 1
                    AND p.proargtypes[0] = 'text'::regtype
                """
            )
            result = cursor.fetchone()

        self.assertIsNotNone(result)
        self.assertEqual(result, ("i", "s", "text"))

class NormalizeTextSQLiteTest(SimpleTestCase):
    databases = {"default"}

    def test_normalize_text_function_is_registered(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        self.assertEqual(connection.vendor, "sqlite")

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                ["  Hello   World  "],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "Hello World")

    def test_normalize_text_returns_null_for_null_input(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(NULL)")
            result = cursor.fetchone()[0]

        self.assertIsNone(result)


    def test_normalize_text_preserves_empty_string(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [""])
            result = cursor.fetchone()[0]

        self.assertEqual(result, "")


    def test_normalize_text_returns_empty_string_for_whitespace_only(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [" \t\n\r "])
            result = cursor.fetchone()[0]

        self.assertEqual(result, "")

    def test_normalize_text_collapses_multiple_spaces(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                ["Hello     World"],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "Hello World")


    def test_normalize_text_removes_leading_and_trailing_whitespace(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                ["   Hello World   "],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "Hello World")

    def test_normalize_text_preserves_non_whitespace_characters(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "Zażółć gęślą jaźń! 123, ABC."

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT normalize_text(%s)",
                [source],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, source)

    def test_normalize_text_is_idempotent(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "  Hello\t\tWorld\n Django  "

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT normalize_text(normalize_text(%s))
                """,
                [source],
            )
            result = cursor.fetchone()[0]

        self.assertEqual(result, "Hello World Django")

    def test_normalize_text_handles_all_unicode_whitespace_characters(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        from core.normalization import UNICODE_WHITESPACE

        for whitespace in UNICODE_WHITESPACE:
            with self.subTest(whitespace=hex(ord(whitespace))):
                source = f"Hello{whitespace}World"

                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT normalize_text(%s)",
                        [source],
                    )
                    result = cursor.fetchone()[0]

                self.assertEqual(result, "Hello World")


    def test_normalize_text_handles_mixed_adjacent_whitespace(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "Hello \t\n\r\u00A0\u2003 World"

        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [source])
            result = cursor.fetchone()[0]

        self.assertEqual(result, "Hello World")

    def test_normalize_text_handles_whitespace_at_both_boundaries(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "\u00A0\u2003 Hello World \t\u3000"

        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [source])
            result = cursor.fetchone()[0]

        self.assertEqual(result, "Hello World")

    def test_normalize_text_preserves_word_boundaries(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "First   Second\tThird\nFourth"

        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [source])
            result = cursor.fetchone()[0]

        self.assertEqual(result, "First Second Third Fourth")

    def test_normalize_text_preserves_punctuation(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "Hello,   world!  (Django)  [Python]."

        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [source])
            result = cursor.fetchone()[0]

        self.assertEqual(result, "Hello, world! (Django) [Python].")

    def test_normalize_text_does_not_change_text_without_whitespace(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "Hello,World!Django_2026"

        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [source])
            result = cursor.fetchone()[0]

        self.assertEqual(result, source)

    def test_normalize_text_handles_long_input(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "Hello   World " * 1000
        expected = "Hello World " * 999 + "Hello World"

        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [source])
            result = cursor.fetchone()[0]

        self.assertEqual(result, expected)

    def test_normalize_text_preserves_case_and_polish_characters(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "Zażółć GĘŚLĄ JAŹŃ — Łódź"

        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [source])
            result = cursor.fetchone()[0]

        self.assertEqual(result, source)

    def test_normalize_text_preserves_internal_single_spaces(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "First Second Third"

        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [source])
            result = cursor.fetchone()[0]

        self.assertEqual(result, source)

    def test_normalize_text_preserves_non_ascii_characters(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")
        source = "Привет 世界 مرحبا"

        with connection.cursor() as cursor:
            cursor.execute("SELECT normalize_text(%s)", [source])
            result = cursor.fetchone()[0]

        self.assertEqual(result, source)

class ManufacturerTriggerNormalizationTest(TransactionTestCase):

    def test_insert_normalizes_text_fields(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO inventory_manufacturer (name, website, created_at, updated_at)
                VALUES (%s, %s, NOW(), NOW())
                RETURNING name, website;
            """, ["  Hewlett   Packard  ", "  https://www.hp.com  "])

            name, website = cursor.fetchone()

        self.assertEqual(name, "Hewlett Packard")
        self.assertEqual(website, "https://www.hp.com")

    def test_update_normalizes_text_fields(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        manufacturer = Manufacturer.objects.create(
            name="Dell",
            website="https://www.dell.com",
        )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET name = %s,
                    website = %s
                WHERE id = %s
                RETURNING name, website;
                """,
                ["  Hewlett   Packard  ", "  https://www.hp.com  ", manufacturer.pk],
            )

            name, website = cursor.fetchone()

        self.assertEqual(name, "Hewlett Packard")
        self.assertEqual(website, "https://www.hp.com")

    def test_insert_preserves_null_text_fields(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory_manufacturer
                    (name, website, created_at, updated_at)
                VALUES (%s, %s, NOW(), NOW())
                RETURNING name, website;
                """,
                ["  Lenovo   Group  ", ""],
            )

            name, website = cursor.fetchone()

        self.assertEqual(name, "Lenovo Group")
        self.assertEqual(website, "")

    def test_update_preserves_null_text_fields(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        manufacturer = Manufacturer.objects.create(
            name="Dell",
            website="https://www.dell.com",
        )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET website = %s
                WHERE id = %s
                RETURNING name, website;
                """,
                ["", manufacturer.pk],
            )

            name, website = cursor.fetchone()

        self.assertEqual(name, "Dell")
        self.assertEqual(website, "")


    def test_insert_does_not_modify_non_text_fields(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory_manufacturer
                    (name, website, created_at, updated_at)
                VALUES (%s, %s, NOW(), NOW())
                RETURNING created_at, updated_at;
                """,
                ["  Lenovo   Group  ", ""],
            )

            created_at, updated_at = cursor.fetchone()

        self.assertIsNotNone(created_at)
        self.assertIsNotNone(updated_at)
        self.assertEqual(created_at, updated_at)

    def test_insert_normalizes_unicode_whitespace(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory_manufacturer
                    (name, website, created_at, updated_at)
                VALUES (%s, %s, NOW(), NOW())
                RETURNING name;
                """,
                [" Hewlett\u00A0\u2003Packard\u3000 ", ""],
            )

            name = cursor.fetchone()[0]

        self.assertEqual(name, "Hewlett Packard")

    def test_update_normalizes_unicode_whitespace(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        manufacturer = Manufacturer.objects.create(
            name="Dell",
            website="https://www.dell.com",
        )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET name = %s
                WHERE id = %s
                RETURNING name;
                """,
                [" Hewlett\u00A0\u2003Packard\u3000 ", manufacturer.pk],
            )

            name = cursor.fetchone()[0]

        self.assertEqual(name, "Hewlett Packard")

    def test_update_preserves_text_fields(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        manufacturer = Manufacturer.objects.create(
            name="Hewlett Packard",
            website="https://www.hp.com",
        )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET created_at = NOW()
                WHERE id = %s
                RETURNING name, website;
                """,
                [manufacturer.pk],
            )

            name, website = cursor.fetchone()

        self.assertEqual(name, "Hewlett Packard")
        self.assertEqual(website, "https://www.hp.com")

    def test_insert_preserves_empty_text_fields(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory_manufacturer
                    (name, website, created_at, updated_at)
                VALUES (%s, %s, NOW(), NOW())
                RETURNING name, website;
                """,
                ["Lenovo", ""],
            )

            name, website = cursor.fetchone()

        self.assertEqual(name, "Lenovo")
        self.assertEqual(website, "")

    def test_update_normalization_is_idempotent(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        manufacturer = Manufacturer.objects.create(
            name="Hewlett Packard",
            website="https://www.hp.com",
        )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET name = %s
                WHERE id = %s
                RETURNING name;
                """,
                ["Hewlett Packard", manufacturer.pk],
            )

            first_result = cursor.fetchone()[0]

            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET name = %s
                WHERE id = %s
                RETURNING name;
                """,
                [first_result, manufacturer.pk],
            )

            second_result = cursor.fetchone()[0]

        self.assertEqual(first_result, second_result)

class ManufacturerSQLiteTriggerNormalizationTest(TransactionTestCase):

    def setUp(self):
        super().setUp()

        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")

    def test_insert_and_update_triggers_exist(self):
        table = Manufacturer._meta.db_table

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'trigger'
                  AND tbl_name = %s
                """,
                [table],
            )

            trigger_names = {
                row[0]
                for row in cursor.fetchall()
            }

        self.assertIn(
            f"{table}_normalize_insert",
            trigger_names,
        )
        self.assertIn(
            f"{table}_normalize_update",
            trigger_names,
        )

    def test_insert_normalizes_text_fields(self):
        table = connection.ops.quote_name(
            Manufacturer._meta.db_table
        )

        now = t_zone.now()

        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                INSERT INTO {table}
                    (name, website, created_at, updated_at)
                VALUES (%s, %s, %s, %s)
                """,
                [
                    "  Hewlett   Packard  ",
                    "  https://www.hp.com  ",
                    now,
                    now,
                ],
            )

            manufacturer_id = cursor.lastrowid

            cursor.execute(
                f"""
                SELECT name, website
                FROM {table}
                WHERE id = %s
                """,
                [manufacturer_id],
            )

            name, website = cursor.fetchone()

        self.assertEqual(name, "Hewlett Packard")
        self.assertEqual(website, "https://www.hp.com")

    def test_update_normalizes_text_fields(self):
        manufacturer = Manufacturer.objects.create(
            name="Dell",
            website="https://www.dell.com",
        )

        table = connection.ops.quote_name(
            Manufacturer._meta.db_table
        )

        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                UPDATE {table}
                SET name = %s,
                    website = %s
                WHERE id = %s
                """,
                [
                    "  Hewlett   Packard  ",
                    "  https://www.hp.com  ",
                    manufacturer.pk,
                ],
            )

            cursor.execute(
                f"""
                SELECT name, website
                FROM {table}
                WHERE id = %s
                """,
                [manufacturer.pk],
            )

            name, website = cursor.fetchone()

        self.assertEqual(name, "Hewlett Packard")
        self.assertEqual(website, "https://www.hp.com")


    def test_insert_and_update_normalize_unicode_whitespace(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")

        timestamp = t_zone.now()

        with connection.cursor() as cursor:
        
            cursor.execute(
                """
                INSERT INTO inventory_manufacturer (
                    name,
                    website,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, %s)
                """,
                [
                    "  Hewlett\u00A0\u2003Packard\u3000 ",
                    "  https://www.hp.com\u0085 ",
                    timestamp,
                    timestamp,
                ],
            )

            inserted_pk = cursor.lastrowid

            cursor.execute(
                """
                SELECT name, website
                FROM inventory_manufacturer
                WHERE id = %s
                """,
                [inserted_pk],
            )

            result = cursor.fetchone()

            self.assertEqual(
                result,
                (
                    "Hewlett Packard",
                    "https://www.hp.com",
                ),
            )

        
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET
                    name = %s,
                    website = %s
                WHERE id = %s
                """,
                [
                    "\u3000Lenovo\u2009\u2002Group\u00A0",
                    "\u202Fhttps://www.lenovo.com\u2005",
                    inserted_pk,
                ],
            )

            cursor.execute(
                """
                SELECT name, website
                FROM inventory_manufacturer
                WHERE id = %s
                """,
                [inserted_pk],
            )

            result = cursor.fetchone()

        self.assertEqual(
            result,
            (
                "Lenovo Group",
                "https://www.lenovo.com",
            ),
        )

class ManufacturerSQLiteTriggerTest(TransactionTestCase):
    databases = {"default"}

    def setUp(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific trigger test")

    def test_normalization_triggers_exist(self):
        table = Manufacturer._meta.db_table

        expected_triggers = {
            f"{table}_normalize_insert",
            f"{table}_normalize_update",
        }

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'trigger'
                  AND tbl_name = %s
                """,
                [table],
            )
            actual_triggers = {
                row[0] for row in cursor.fetchall()
            }

        self.assertTrue(expected_triggers.issubset(actual_triggers))

    def test_insert_normalizes_text_fields(self):
        value = "  Apple\u00A0\u2003Inc  "
        now = t_zone.now()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory_manufacturer
                    (name, website, created_at, updated_at)
                VALUES (%s, %s, %s, %s)
                """,
                [value, "", now, now],
            )

            cursor.execute(
                """
                SELECT name
                FROM inventory_manufacturer
                WHERE name = %s
                """,
                ["Apple Inc"],
            )

            result = cursor.fetchone()

        self.assertIsNotNone(result)
        self.assertEqual(result[0], "Apple Inc")

    def test_update_normalizes_text_fields(self):
        manufacturer = Manufacturer.objects.create(
            name="Apple",
            website="",
        )

        value = "  Dell\u00A0\u2003Inc  "

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET name = %s
                WHERE id = %s
                """,
                [value, manufacturer.pk],
            )

            cursor.execute(
                """
                SELECT name
                FROM inventory_manufacturer
                WHERE id = %s
                """,
                [manufacturer.pk],
            )

            result = cursor.fetchone()

        self.assertEqual(result[0], "Dell Inc")

    def test_update_does_not_change_unrelated_fields(self):
        manufacturer = Manufacturer.objects.create(
            name="Apple",
            website="",
        )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT created_at, updated_at
                FROM inventory_manufacturer
                WHERE id = %s
                """,
                [manufacturer.pk],
            )
            before = cursor.fetchone()

            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET name = %s
                WHERE id = %s
                """,
                ["  Dell  ", manufacturer.pk],
            )

            cursor.execute(
                """
                SELECT created_at, updated_at
                FROM inventory_manufacturer
                WHERE id = %s
                """,
                [manufacturer.pk],
            )
            after = cursor.fetchone()

        self.assertEqual(before, after)

    def test_insert_normalizes_website_field(self):
        name = "Apple"
        website = "  https://example.com/\u00A0docs  "
        now = t_zone.now()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory_manufacturer
                    (name, website, created_at, updated_at)
                VALUES (%s, %s, %s, %s)
                """,
                [name, website, now, now],
            )

            cursor.execute(
                """
                SELECT website
                FROM inventory_manufacturer
                WHERE name = %s
                """,
                [name],
            )

            result = cursor.fetchone()

        self.assertIsNotNone(result)
        self.assertEqual(result[0], "https://example.com/ docs")


    def test_update_normalizes_website_field(self):
        manufacturer = Manufacturer.objects.create(
            name="Apple",
            website="https://example.com",
        )

        value = "  https://example.com/\u00A0docs  "

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET website = %s
                WHERE id = %s
                """,
                [value, manufacturer.pk],
            )

            cursor.execute(
                """
                SELECT website
                FROM inventory_manufacturer
                WHERE id = %s
                """,
                [manufacturer.pk],
            )

            result = cursor.fetchone()

        self.assertEqual(result[0], "https://example.com/ docs")


    def test_insert_with_already_normalized_text(self):
        now = t_zone.now()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory_manufacturer
                    (name, website, created_at, updated_at)
                VALUES (%s, %s, %s, %s)
                """,
                ["Apple Inc", "https://apple.com", now, now],
            )

            cursor.execute(
                """
                SELECT name, website
                FROM inventory_manufacturer
                WHERE name = %s
                """,
                ["Apple Inc"],
            )

            result = cursor.fetchone()

        self.assertEqual(
            result,
            ("Apple Inc", "https://apple.com"),
        )


    def test_update_with_already_normalized_text(self):
        manufacturer = Manufacturer.objects.create(
            name="Apple",
            website="https://apple.com",
        )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET name = %s
                WHERE id = %s
                """,
                ["Dell Inc", manufacturer.pk],
            )

            cursor.execute(
                """
                SELECT name
                FROM inventory_manufacturer
                WHERE id = %s
                """,
                [manufacturer.pk],
            )

            result = cursor.fetchone()

        self.assertEqual(result[0], "Dell Inc")


    def test_update_only_one_text_field(self):
        manufacturer = Manufacturer.objects.create(
            name="Apple",
            website="https://apple.com",
        )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory_manufacturer
                SET name = %s
                WHERE id = %s
                """,
                ["  Dell   Inc  ", manufacturer.pk],
            )

            cursor.execute(
                """
                SELECT name, website
                FROM inventory_manufacturer
                WHERE id = %s
                """,
                [manufacturer.pk],
            )

            result = cursor.fetchone()

        self.assertEqual(result[0], "Dell Inc")
        self.assertEqual(result[1], "https://apple.com")


    def test_multiple_updates_normalize_text_fields(self):
        manufacturer = Manufacturer.objects.create(
            name="Apple",
            website="https://apple.com",
        )

        values = [
            "  Dell\u00A0Inc  ",
            "  Lenovo\u2003Group  ",
            "  Microsoft\tCorporation  ",
        ]

        expected = [
            "Dell Inc",
            "Lenovo Group",
            "Microsoft Corporation",
        ]

        with connection.cursor() as cursor:
            for value in values:
                cursor.execute(
                    """
                    UPDATE inventory_manufacturer
                    SET name = %s
                    WHERE id = %s
                    """,
                    [value, manufacturer.pk],
                )

                cursor.execute(
                    """
                    SELECT name
                    FROM inventory_manufacturer
                    WHERE id = %s
                    """,
                    [manufacturer.pk],
                )

                result = cursor.fetchone()
                self.assertEqual(result[0], expected[values.index(value)])

    def test_get_normalized_text_fields_for_manufacturer(self):
        fields = get_normalized_text_fields(Manufacturer)

        self.assertEqual(
            fields,
            ["name", "website"],
        )

class NormalizationSQLiteTriggerCoverageTest(TransactionTestCase):

    def test_all_base_models_have_insert_and_update_triggers(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")

        models = [
            Manufacturer,
            Category,
            Office,
            Department,
            Employee,
            Device,
            Assignment,
            FirmwareUpdate,
            Maintenance,
            DeviceHistory,
            EmployeeHistory,
        ]

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'trigger';
            """)
            triggers = {row[0] for row in cursor.fetchall()}

        for model in models:
            table = model._meta.db_table

            with self.subTest(model=model.__name__):
                self.assertIn(
                    f"{table}_normalize_insert",
                    triggers,
                )
                self.assertIn(
                    f"{table}_normalize_update",
                    triggers,
                )

class NormalizationPostgreSQLTriggerCoverageTest(TransactionTestCase):

    def test_all_base_models_have_before_insert_and_update_triggers(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        models = [
            Manufacturer,
            Category,
            Office,
            Department,
            Employee,
            Device,
            Assignment,
            FirmwareUpdate,
            Maintenance,
            DeviceHistory,
            EmployeeHistory,
        ]

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    c.relname,
                    p.proname,
                    t.tgtype
                FROM pg_trigger AS t
                JOIN pg_class AS c
                    ON c.oid = t.tgrelid
                JOIN pg_namespace AS n
                    ON n.oid = c.relnamespace
                JOIN pg_proc AS p
                    ON p.oid = t.tgfoid
                WHERE
                    n.nspname = current_schema()
                    AND NOT t.tgisinternal
                    AND p.proname = 'normalize_table_text_fields';
            """)

            triggers = cursor.fetchall()

        trigger_map = {}

        for table_name, function_name, trigger_type in triggers:
            trigger_map.setdefault(table_name, []).append(
                (function_name, trigger_type)
            )

        for model in models:
            table = model._meta.db_table

            with self.subTest(model=model.__name__):
                self.assertIn(table, trigger_map)

                table_triggers = trigger_map[table]

                self.assertEqual(len(table_triggers), 1)

                function_name, trigger_type = table_triggers[0]

                self.assertEqual(
                    function_name,
                    "normalize_table_text_fields",
                )

                self.assertEqual(
                    trigger_type & 23,
                    23,
                )

def get_normalization_test_value(value):
    return f"  {value}   normalization   test  "

class NormalizationPostgreSQLDataTest(TransactionTestCase):

    def test_manufacturer_insert_is_normalized_by_trigger(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        value = get_normalization_test_value("Manufacturer")
        timestamp = t_zone.now()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory_manufacturer (
                    name,
                    website,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, %s);
                """,
                [
                    value,
                    "",
                    timestamp,
                    timestamp,
                ],
            )

            cursor.execute(
                """
                SELECT name
                FROM inventory_manufacturer
                WHERE name = %s;
                """,
                ["Manufacturer normalization test"],
            )

            result = cursor.fetchone()

        self.assertIsNotNone(result)
        self.assertEqual(
            result[0],
            "Manufacturer normalization test",
        )

class NormalizationPostgreSQLAllModelsTest(TransactionTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        if connection.vendor != "postgresql":
            return

    def test_all_base_models_normalize_all_text_fields_on_update(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        model_classes = [
            Manufacturer,
            Category,
            Office,
            Department,
            Employee,
            Device,
            Assignment,
            FirmwareUpdate,
            Maintenance,
            DeviceHistory,
            EmployeeHistory,
        ]

        instances = []

        manufacturer = Manufacturer.objects.create(
            name="Manufacturer",
            website="https://example.com",
        )
        instances.append(manufacturer)

        category = Category.objects.create(
            name="Category",
            description="Description",
        )
        instances.append(category)

        office = Office.objects.create(
            code="WAR01",
            name="Office",
            address="Address",
            city="Warsaw",
            country="Poland",
        )
        instances.append(office)

        department = Department.objects.create(
            code="IT01",
            name="Department",
        )
        instances.append(department)

        employee = Employee.objects.create(
            employee_id="EMP001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            department=department,
            job_title="Engineer",
            office=office,
        )
        instances.append(employee)

        device = Device.objects.create(
            device_id="device-9001",
            category=category,
            manufacturer=manufacturer,
            firmware_version="1.0.0",
            state=Device._meta.get_field("state").choices[0][0],
        )
        instances.append(device)

        assignment = Assignment.objects.create(
            device=device,
            employee=employee,
            assigned_by=employee,
            notes="Assignment notes",
        )
        instances.append(assignment)

        firmware_update = FirmwareUpdate.objects.create(
            device=device,
            current_version="1.0.0",
            target_version="2.0.0",
            status=FirmwareUpdate._meta.get_field(
                "status"
            ).choices[0][0],
        )
        instances.append(firmware_update)

        maintenance = Maintenance.objects.create(
            device=device,
            reported_by=employee,
            assigned_to=employee,
            maintenance_type=Maintenance._meta.get_field(
                "maintenance_type"
            ).choices[0][0],
            status=Maintenance._meta.get_field(
                "status"
            ).choices[0][0],
            description="Maintenance description",
        )
        instances.append(maintenance)

        device_history = DeviceHistory.objects.create(
            device=device,
            event_type=DeviceHistory._meta.get_field(
                "event_type"
            ).choices[0][0],
            actor=employee,
            description="Device history description",
            details={},
        )
        instances.append(device_history)

        employee_history = EmployeeHistory.objects.create(
            employee=employee,
            event_type=EmployeeHistory._meta.get_field(
                "event_type"
            ).choices[0][0],
            actor=employee,
            description="Employee history description",
            details={},
        )
        instances.append(employee_history)

        self.assertEqual(len(instances), len(model_classes))

        for model, instance in zip(model_classes, instances):
            table = connection.ops.quote_name(model._meta.db_table)
            pk_field = model._meta.pk
            pk_column = connection.ops.quote_name(pk_field.column)

            with self.subTest(model=model.__name__):
                text_fields = [
                    field
                    for field in model._meta.concrete_fields
                    if isinstance(
                        field,
                        (CharField, TextField),
                    )
                    and not field.primary_key
                ]

                self.assertTrue(text_fields)

                for field in text_fields:
                    column = connection.ops.quote_name(field.column)

                    original_value = getattr(
                        instance,
                        field.attname,
                    )

                    if original_value is None:
                        continue

                    malformed_value = f"  {original_value}   "

                    with connection.cursor() as cursor:
                        cursor.execute(
                            f"""
                            UPDATE {table}
                            SET {column} = %s
                            WHERE {pk_column} = %s;
                            """,
                            [
                                malformed_value,
                                instance.pk,
                            ],
                        )

                        cursor.execute(
                            f"""
                            SELECT {column}
                            FROM {table}
                            WHERE {pk_column} = %s;
                            """,
                            [instance.pk],
                        )

                        result = cursor.fetchone()

                    self.assertIsNotNone(result)

                    self.assertEqual(
                        result[0],
                        str(original_value),
                        msg=(
                            f"{model.__name__}.{field.name}: "
                            f"expected normalized value "
                            f"{str(original_value)!r}, "
                            f"got {result[0]!r}"
                        ),
                    )


class NormalizationPostgreSQLAllModelsInsertTest(TransactionTestCase):

    def setUp(self):
        self.manufacturer = Manufacturer.objects.create(
            name="Manufacturer",
            website="https://example.com",
        )

        self.category = Category.objects.create(
            name="Category",
            description="Description",
        )

        self.office = Office.objects.create(
            code="WAR01",
            name="Office",
            address="Address",
            city="Warsaw",
            country="Poland",
        )

        self.department = Department.objects.create(
            code="IT01",
            name="Department",
        )

        self.employee = Employee.objects.create(
            employee_id="EMP001",
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            department=self.department,
            job_title="Engineer",
            office=self.office,
        )

        self.device = Device.objects.create(
            device_id="device-9001",
            category=self.category,
            manufacturer=self.manufacturer,
            firmware_version="1.0.0",
            state=Device._meta.get_field("state").choices[0][0],
        )

        self.insert_device = Device.objects.create(
            device_id="device-9002",
            category=self.category,
            manufacturer=self.manufacturer,
            firmware_version="1.0.0",
            state=Device._meta.get_field("state").choices[0][0],
        )

        self.instances = [
            (Manufacturer, self.manufacturer),
            (Category, self.category),
            (Office, self.office),
            (Department, self.department),
            (Employee, self.employee),
            (Device, self.device),
        ]

        self.assignment = Assignment.objects.create(
            device=self.device,
            employee=self.employee,
            assigned_by=self.employee,
            notes="Assignment notes",
        )

        self.firmware_update = FirmwareUpdate.objects.create(
            device=self.device,
            current_version="1.0.0",
            target_version="2.0.0",
            status=FirmwareUpdate._meta.get_field(
                "status"
            ).choices[0][0],
        )

        self.maintenance = Maintenance.objects.create(
            device=self.device,
            reported_by=self.employee,
            assigned_to=self.employee,
            maintenance_type=Maintenance._meta.get_field(
                "maintenance_type"
            ).choices[0][0],
            status=Maintenance._meta.get_field(
                "status"
            ).choices[0][0],
            description="Maintenance description",
        )

        self.device_history = DeviceHistory.objects.create(
            device=self.device,
            event_type=DeviceHistory._meta.get_field(
                "event_type"
            ).choices[0][0],
            actor=self.employee,
            description="Device history description",
            details={},
        )

        self.employee_history = EmployeeHistory.objects.create(
            employee=self.employee,
            event_type=EmployeeHistory._meta.get_field(
                "event_type"
            ).choices[0][0],
            actor=self.employee,
            description="Employee history description",
            details={},
        )

        self.instances.extend([
            (Assignment, self.assignment),
            (FirmwareUpdate, self.firmware_update),
            (Maintenance, self.maintenance),
            (DeviceHistory, self.device_history),
            (EmployeeHistory, self.employee_history),
        ])

    def test_all_base_models_normalize_all_text_fields_on_insert(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        unique_values = {
            (Manufacturer, "name"): "Manufacturer SQL",
            (Category, "name"): "Category SQL",
            (Office, "code"): "WAR02",
            (Department, "code"): "IT02",
            (Employee, "employee_id"): "EMP002",
            (Employee, "email"): "john.sql@example.com",
            (Device, "device_id"): "device-9003",
        }

        for model, instance in self.instances:
            with self.subTest(model=model.__name__):
                fields = [
                    field
                    for field in model._meta.concrete_fields
                    if not field.generated
                    and not (
                        field.primary_key
                        and field.auto_created
                    )
                ]

                columns = []
                values = []
                expected = {}

                text_index = 0

                for field in fields:
                    columns.append(
                        connection.ops.quote_name(field.column)
                    )

                    value = getattr(instance, field.attname)

                    if model is Assignment and field.name == "device":
                        value = self.insert_device.pk

                    if isinstance(
                        field,
                        (CharField, TextField),
                    ):
                        if value is None:
                            expected[field.column] = None
                        else:
                            value = unique_values.get(
                                (model, field.name),
                                value,
                            )

                            expected[field.column] = str(value)
                            value = f"  {value}   "

                        text_index += 1

                    elif isinstance(field, JSONField):
                        value = connection.ops.adapt_json_value(
                            value,
                            field.encoder,
                        )

                    values.append(value)

                table = connection.ops.quote_name(
                    model._meta.db_table
                )

                pk_column = connection.ops.quote_name(
                    model._meta.pk.column
                )

                placeholders = ", ".join(
                    ["%s"] * len(columns)
                )

                column_list = ", ".join(columns)

                with connection.cursor() as cursor:
                    cursor.execute(
                        f"""
                        INSERT INTO {table} ({column_list})
                        VALUES ({placeholders})
                        RETURNING {pk_column};
                        """,
                        values,
                    )

                    inserted_pk = cursor.fetchone()[0]

                    text_columns = [
                        field
                        for field in model._meta.concrete_fields
                        if isinstance(
                            field,
                            (CharField, TextField),
                        )
                    ]

                    select_columns = ", ".join(
                        connection.ops.quote_name(field.column)
                        for field in text_columns
                    )

                    cursor.execute(
                        f"""
                        SELECT {select_columns}
                        FROM {table}
                        WHERE {pk_column} = %s;
                        """,
                        [inserted_pk],
                    )

                    result = cursor.fetchone()

                self.assertIsNotNone(result)

                for index, field in enumerate(text_columns):
                    with self.subTest(field=field.name):
                        self.assertEqual(
                            result[index],
                            expected[field.column],
                            msg=(
                                f"{model.__name__}.{field.name}: "
                                f"expected normalized value "
                                f"{expected[field.column]!r}, "
                                f"got {result[index]!r}"
                            ),
                        )

    def test_get_model_fields(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")
        fields = Manufacturer._meta.concrete_fields
        #table = Manufacturer._meta.db_table
        table = connection.ops.quote_name(Manufacturer._meta.db_table)
        pk_column = connection.ops.quote_name(
                            Manufacturer._meta.pk.column
                        )
        columns = []
        expected = {}
        values = []
        for field in fields:
            if not field.generated and not (field.primary_key and field.auto_created):
                columns.append(field.column)
                value = getattr(self.manufacturer, field.name)
                if isinstance(field, (CharField, TextField)):
                    value = f"{value} + 1"
                    values.append(f"            {value}               "              )
                    expected[field.column] = str(value) 
                    
                else:
                    values.append(value)
                
        placeholders = ", ".join(["%s"] * len(columns))
        #quoted_columns = [
        #                    connection.ops.quote_name(column)
        #                    for column in columns
        #                ]
        quoted_columns = ", ".join(
                                        connection.ops.quote_name(column)
                                        for column in columns
                                    )
        with connection.cursor() as cursor:
            cursor.execute(
                        f"""
                        INSERT INTO {table} ({quoted_columns})
                        VALUES ({placeholders})
                        RETURNING {pk_column};
                        """,
                        values,
                    )
            inserted_pk = cursor.fetchone()[0]

            text_columns = [
                        field
                        for field in Manufacturer._meta.concrete_fields
                        if isinstance(
                            field,
                            (CharField, TextField),
                        )
                    ]

            select_columns = ", ".join(
                        connection.ops.quote_name(field.column)
                        for field in text_columns
                    )

            cursor.execute(
                        f"""
                        SELECT {select_columns}
                        FROM {table}
                        WHERE {pk_column} = %s;
                        """,
                        [inserted_pk],
                    )

            result = cursor.fetchone()
            self.assertIsNotNone(result)

            for index, field in enumerate(text_columns):
                with self.subTest(field=field.name):
                    self.assertEqual(
                        result[index],
                        expected[field.column],
                        msg=(
                            f"{Manufacturer.__name__}.{field.name}: "
                            f"expected normalized value "
                            f"{expected[field.column]!r}, "
                            f"got {result[index]!r}"
                        ),
                    )

class BaseModelSaveNormalizationTest(TestCase):

    def test_save_normalizes_all_base_models(self):
        manufacturer = Manufacturer.objects.create(
            name="Test Manufacturer",
        )

        category = Category.objects.create(
            name="Test Category",
        )

        office = Office.objects.create(
            code="TEST-OFFICE",
            name="Test Office",
            address="Test Address",
            city="Warsaw",
            country="Poland",
        )

        department = Department.objects.create(
            code="TEST-DEPT",
            name="Test Department",
        )

        employee = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.test",
            department=department,
            job_title="IT Specialist",
            office=office,
        )

        device = Device(
            device_id="device-test-001",
            manufacturer=manufacturer,
            category=category,
            firmware_version="1.0.0",
            state=DeviceStatus.OFFLINE,
        )

        instances = [
            Manufacturer(
                name="Another Manufacturer",
                website="https://example.test",
            ),
            Category(
                name="Another Category",
                description="Test description",
            ),
            Office(
                code="OFFICE-002",
                name="Another Office",
                address="Another Address",
                city="Gdansk",
                country="Poland",
            ),
            Department(
                code="DEPT-002",
                name="Another Department",
            ),
            Employee(
                employee_id="EMP-002",
                first_name="Jane",
                last_name="Brown",
                email="jane@example.test",
                department=department,
                job_title="QA Engineer",
                office=office,
            ),
            device,
            Assignment(
                device=device,
                employee=employee,
                assigned_by=employee,
                notes="Assignment notes",
            ),
            FirmwareUpdate(
                device=device,
                current_version="1.0.0",
                target_version="2.0.0",
                status=FirmwareUpdateStatus.PENDING,
            ),
            Maintenance(
                device=device,
                reported_by=employee,
                assigned_to=employee,
                maintenance_type=MaintenanceType.DIAGNOSTICS,
                status=MaintenanceStatus.PENDING,
                description="Maintenance description",
            ),
            DeviceHistory(
                device=device,
                event_type=EventType.ADD_NEW_DEVICE,
                actor=employee,
                description="Device history description",
                details={},
            ),
            EmployeeHistory(
                employee=employee,
                event_type=EmployeeHistoryEventType.CREATED,
                actor=employee,
                description="Employee history description",
                details={},
            ),
        ]

        for instance in instances:
            expected = {}

            for field in instance._meta.concrete_fields:
                if isinstance(field, (CharField, TextField)):
                    value = getattr(instance, field.attname)

                    if value:
                        normalized_value = value.strip()
                        setattr(
                            instance,
                            field.attname,
                            f"  {value}   ",
                        )
                        expected[field.attname] = normalized_value

            instance.save()

            for field_name, expected_value in expected.items():
                with self.subTest(
                    model=instance.__class__.__name__,
                    field=field_name,
                    stage="instance",
                ):
                    self.assertEqual(
                        getattr(instance, field_name),
                        expected_value,
                    )

            saved_instance = instance.__class__.objects.get(
                pk=instance.pk,
            )

            for field_name, expected_value in expected.items():
                with self.subTest(
                    model=instance.__class__.__name__,
                    field=field_name,
                    stage="database",
                ):
                    self.assertEqual(
                        getattr(saved_instance, field_name),
                        expected_value,
                    )

    def test_full_clean_normalizes_all_base_models(self):
        manufacturer = Manufacturer.objects.create(
            name="Test Manufacturer",
        )

        category = Category.objects.create(
            name="Test Category",
        )

        office = Office.objects.create(
            code="TEST-OFFICE",
            name="Test Office",
            address="Test Address",
            city="Warsaw",
            country="Poland",
        )

        department = Department.objects.create(
            code="TEST-DEPT",
            name="Test Department",
        )

        employee = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.test",
            department=department,
            job_title="IT Specialist",
            office=office,
        )

        device = Device.objects.create(
            device_id="device-001",
            manufacturer=manufacturer,
            category=category,
            firmware_version="1.0.0",
            state=DeviceStatus.OFFLINE,
        )

        instances = [
            Manufacturer(
                name="Another Manufacturer",
                website="https://example.test",
            ),
            Category(
                name="Another Category",
                description="Test description",
            ),
            Office(
                code="OFFICE-002",
                name="Another Office",
                address="Another Address",
                city="Gdansk",
                country="Poland",
            ),
            Department(
                code="DEPT-002",
                name="Another Department",
            ),
            Employee(
                employee_id="EMP-002",
                first_name="Jane",
                last_name="Brown",
                email="jane@example.test",
                department=department,
                job_title="QA Engineer",
                office=office,
            ),
            Device(
                device_id="device-002",
                manufacturer=manufacturer,
                category=category,
                firmware_version="1.0.0",
                state=DeviceStatus.OFFLINE,
            ),
            Assignment(
                device=device,
                employee=employee,
                assigned_by=employee,
                notes="Assignment notes",
            ),
            FirmwareUpdate(
                device=device,
                current_version="1.0.0",
                target_version="2.0.0",
                status=FirmwareUpdateStatus.PENDING,
            ),
            Maintenance(
                device=device,
                reported_by=employee,
                assigned_to=employee,
                maintenance_type=MaintenanceType.DIAGNOSTICS,
                status=MaintenanceStatus.PENDING,
                description="Maintenance description",
            ),
            DeviceHistory(
                device=device,
                event_type=EventType.ADD_NEW_DEVICE,
                actor=employee,
                description="Device history description",
                details={"source": "test"},
            ),
            EmployeeHistory(
                employee=employee,
                event_type=EmployeeHistoryEventType.CREATED,
                actor=employee,
                description="Employee history description",
                details={"source": "test"},
            ),
        ]

        for instance in instances:
            expected = {}

            for field in instance._meta.concrete_fields:
                if isinstance(field, (CharField, TextField)):
                    value = getattr(instance, field.attname)

                    if value:
                        normalized_value = value.strip()
                        setattr(
                            instance,
                            field.attname,
                            f"  {value}   ",
                        )
                        expected[field.attname] = normalized_value

            instance.full_clean()

            for field_name, expected_value in expected.items():
                with self.subTest(
                    model=instance.__class__.__name__,
                    field=field_name,
                    stage="instance",
                ):
                    self.assertEqual(
                        getattr(instance, field_name),
                        expected_value,
                    )

class BaseModelQuerySetUpdateNormalizationTest(TestCase):
    def test_queryset_update_normalizes_all_base_models(self):
        manufacturer = Manufacturer.objects.create(name="Test Manufacturer")

        category = Category.objects.create(name="Test Category")

        office = Office.objects.create(
            code="TEST-OFFICE",
            name="Test Office",
            address="Test Address",
            city="Warsaw",
            country="Poland",
        )

        department = Department.objects.create(
            code="TEST-DEPT",
            name="Test Department",
        )

        employee = Employee.objects.create(
            employee_id="EMP-001",
            first_name="John",
            last_name="Smith",
            email="john@example.test",
            department=department,
            job_title="IT Specialist",
            office=office,
        )

        device = Device.objects.create(
            device_id="device-test-001",
            manufacturer=manufacturer,
            category=category,
            firmware_version="1.0.0",
            state=DeviceStatus.OFFLINE,
        )

        instances = [
            Manufacturer.objects.create(
                name="Another Manufacturer",
                website="https://example.test",
            ),
            Category.objects.create(
                name="Another Category",
                description="Test description",
            ),
            Office.objects.create(
                code="OFFICE-002",
                name="Another Office",
                address="Another Address",
                city="Gdansk",
                country="Poland",
            ),
            Department.objects.create(
                code="DEPT-002",
                name="Another Department",
            ),
            Employee.objects.create(
                employee_id="EMP-002",
                first_name="Jane",
                last_name="Brown",
                email="jane@example.test",
                department=department,
                job_title="QA Engineer",
                office=office,
            ),
            device,
            Assignment.objects.create(
                device=device,
                employee=employee,
                assigned_by=employee,
                notes="Assignment notes",
            ),
            FirmwareUpdate.objects.create(
                device=device,
                current_version="1.0.0",
                target_version="2.0.0",
                status=FirmwareUpdateStatus.PENDING,
            ),
            Maintenance.objects.create(
                device=device,
                reported_by=employee,
                assigned_to=employee,
                maintenance_type=MaintenanceType.DIAGNOSTICS,
                status=MaintenanceStatus.PENDING,
                description="Maintenance description",
            ),
            DeviceHistory.objects.create(
                device=device,
                event_type=EventType.ADD_NEW_DEVICE,
                actor=employee,
                description="Device history description",
                details={},
            ),
            EmployeeHistory.objects.create(
                employee=employee,
                event_type=EmployeeHistoryEventType.CREATED,
                actor=employee,
                description="Employee history description",
                details={},
            ),
        ]

        for instance in instances:
            updates = {}
            expected = {}

            for field in instance._meta.concrete_fields:
                if isinstance(field, (CharField, TextField)):
                    value = getattr(instance, field.attname)

                    if value:
                        normalized_value = value.strip()

                        updates[field.attname] = f"  {value}   "
                        expected[field.attname] = normalized_value

            updated_count = instance.__class__.objects.filter(
                pk=instance.pk,
            ).update(**updates)

            self.assertEqual(updated_count, 1)

            updated_instance = instance.__class__.objects.get(
                pk=instance.pk,
            )

            for field_name, expected_value in expected.items():
                with self.subTest(
                    model=instance.__class__.__name__,
                    field=field_name,
                ):
                    self.assertEqual(
                        getattr(updated_instance, field_name),
                        expected_value,
                    )

    def test_text_expression_normalization_all_fields(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")
        def discover_base_model_subclasses_all():
            inventory_config = apps.get_app_config("inventory")

            return {
                model
                for model in inventory_config.get_models()
                if model is not BaseModel and issubclass(model, BaseModel)
            }

        self.assertEqual(discover_base_model_subclasses_all(),
                        {
                            Device,
                            FirmwareUpdate,
                            Employee,
                            Office,
                            Department,
                            DeviceHistory,
                            EmployeeHistory,
                            Category,
                            Manufacturer,
                            Maintenance,
                            Assignment,
                        }
                                )
        def discover_text_fields_all():
            text_field_types = (CharField, TextField)

            return {
                (model, field)
                for model in discover_base_model_subclasses_all()
                for field in model._meta.get_fields()
                if (isinstance(field, text_field_types) and 
                (not field.generated and not (field.primary_key and field.auto_created)))
            }
        
        self.assertEqual(len(discover_text_fields_all()), 32)

        def discover_concrete_fields_all():
            return {
                (model, field)
                for model in discover_base_model_subclasses_all()
                for field in model._meta.get_fields()
                if (field.concrete and 
                (not field.generated and not (field.primary_key and field.auto_created)))
            }

        datasetup = {
                        Manufacturer: Manufacturer.objects.create(
                                                                    name="  Lenovo  ",
                                                                    website="https://www.lenovo.com"
                                                                    ),
                        Category: Category.objects.create(
                                                                    name="  Laptop  ",
                                                                    description="Business   laptops"
                                                                    ),
                        Department: Department.objects.create(
                                                                    code="IT-001",
                                                                    name="  IT Department  ",
                                                                    is_active=True
                                                                    ),
                        Office: Office.objects.create(
                                                                    code="WAW-001",
                                                                    name="  Warsaw Main Office  ",
                                                                    address="Prosta 20",
                                                                    city="Warsaw",
                                                                    country="Poland",
                                                                    is_active=True
                                                                    ),
        }
        datasetup[Employee] = Employee.objects.create(
                                                                    employee_id="EMP-001",
                                                                    first_name="  John  ",
                                                                    last_name="  Smith  ",
                                                                    email="john.smith@example.com",
                                                                    job_title="  IT   Specialist  ",
                                                                    department=datasetup[Department],
                                                                    office=datasetup[Office],
                                                                    is_active=True,
                                                                    )

        datasetup[Device] = Device.objects.create(
                                                                    category=datasetup[Category],
                                                                    manufacturer=datasetup[Manufacturer],
                                                                    firmware_version="1.0.0",
                                                                    state="offline",
                                                                    )
        datasetup[Assignment] = Assignment.objects.create(
                                                                    device=datasetup[Device],
                                                                    employee=datasetup[Employee],
                                                                    assigned_by=datasetup[Employee],
                                                                    notes="  Assigned   for testing  ",
                                                                    )

        datasetup[FirmwareUpdate] = FirmwareUpdate.objects.create(
                                                                    device=datasetup[Device],
                                                                    current_version="1.0.0",
                                                                    target_version="2.0.0",
                                                                    status="pending",
                                                                    error_message="",
                                                                    )

        datasetup[Maintenance] = Maintenance.objects.create(
                                                                    device=datasetup[Device],
                                                                    assigned_to=datasetup[Employee],
                                                                    reported_by=datasetup[Employee],
                                                                    maintenance_type=MaintenanceType.PREVENTIVE_MAINTENANCE,
                                                                    status="pending",
                                                                    description="  Scheduled   maintenance  ",
                                                                    resolution="",
                                                                    )
        datasetup[DeviceHistory] = DeviceHistory.objects.create(
                                                                    device=datasetup[Device],
                                                                    event_type=EventType.ADD_NEW_DEVICE,
                                                                    actor=datasetup[Employee],
                                                                    description="  New   device registered  ",
                                                                    details={
                                                                        "source": "normalization_test",
                                                                        "action": "device_created",
                                                                    },
                                                                    )

        datasetup[EmployeeHistory] = EmployeeHistory.objects.create(
                                                                    employee=datasetup[Employee],
                                                                    event_type=EmployeeHistoryEventType.CREATED,
                                                                    actor=datasetup[Employee],
                                                                    description="  Employee   profile created  ",
                                                                    details={
                                                                        "source": "normalization_test",
                                                                        "action": "employee_created",
                                                                    },
                                                                    )
                                                               
        
        self.assertEqual(
            set(datasetup),
            discover_base_model_subclasses_all(),
        )

        for model, obj in datasetup.items():
            self.assertFalse(obj._state.adding)
            self.assertTrue(
                model.objects.filter(pk=obj.pk).exists()
            )
        
        for model, obj in datasetup.items():
            for field in model._meta.concrete_fields:
                if field.many_to_one:
                    related_pk = getattr(obj, field.attname)

                    if related_pk is None:
                        self.assertTrue(
                            field.null,
                            f"{model.__name__}.{field.name} cannot be NULL",
                        )
                        continue

                    self.assertTrue(
                        field.related_model.objects.filter(
                            pk=related_pk
                        ).exists(),
                        f"{model.__name__}.{field.name} references missing object",
                    )

                    if field.related_model in datasetup:
                        self.assertEqual(
                            related_pk,
                            datasetup[field.related_model].pk,
                        )


        text_fields_count = 0
        null_fields = []
        for model, obj in datasetup.items():
            for field in model._meta.concrete_fields:
                if field.get_internal_type() in ("CharField", "TextField"):
                    value = getattr(obj, field.attname)
                    text_fields_count += 1
                    if value is None:
                        null_fields.append(
                            f"{model.__name__}.{field.name}"
                        )

        self.assertEqual(text_fields_count, 32)
        self.assertEqual(null_fields, [])
        def sstrip(s: str) -> str:
            return s.strip(' ')
        def llstrip(s: str) -> str:
            return s.lstrip(' ')
        def rrstrip(s: str) -> str:
            return s.rstrip(' ')
        def rreverse(s: str) -> str:
            return s[::-1]
        def ssubstr(s: str, pos: int, length: int | None = None) -> str:
            start = pos - 1
            if length is None:
                return s[start:]
            return s[start:start + length]
        def lleft(s: str, length: int) -> str:
            return s[:length]
        def rright(s: str, length: int) -> str:
            if length == 0:
                return ""
            return s[-length:]
        def rrepeat(s: str, count: int) -> str:
            return s * count
        def cconcat(*args: str) -> str:
            return "".join(args)

        TEXT_EXPRESSIONS_ALL = {
            "Lower": {
                "python": str.lower,
                "class": Lower,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "Upper": {
                "python": str.upper,
                "class": Upper,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "Trim": {
                "python": sstrip,
                "class": Trim,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "LTrim": {
                "python": llstrip,
                "class": LTrim,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "RTrim": {
                "python": rrstrip,
                "class": RTrim,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "Reverse": {
                "python": rreverse,
                "class": Reverse,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "Replace": {
                "python": str.replace,
                "class": Replace,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "old": {
                        "type": "text",
                        "required": True,
                    },
                    "new": {
                        "type": "text",
                        "required": True,
                    },
                },
                
            },

            "Substr": {
                "python": ssubstr,
                "class": Substr,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "pos": {
                        "type": "integer",
                        "required": True,
                        "values": [1, 2, 3],
                    },
                    "length": {
                        "type": "integer",
                        "required": False,
                        "default": None,
                        "values": [2, 3, 5],
                    },
                },
            },

            "Left": {
                "python": lleft,
                "class": Left,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "length": {
                        "type": "integer",
                        "required": True,
                        "values": [1, 2, 5],
                    },
                },
            },

            "Right": {
                "python": rright,
                "class": Right,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "length": {
                        "type": "integer",
                        "required": True,
                        "values": [1, 2, 5],
                    },
                },
            },

            "Repeat": {
                "python": rrepeat,
                "class": Repeat,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "count": {
                        "type": "integer",
                        "required": True,
                        "values": [2, 3],
                    },
                },
            },

            "Concat": {
                "python": cconcat,
                "class": Concat,
                "arguments": {
                    "*": {
                        "type": "text",
                        "required": True,
                        "min_count": 2,
                    },
                },
            },
        }
        @dataclass
        class RootArguments():
            def __init__(self, name: str | None, value: list[object] | None = None, next: RootArguments | None = None):
                self.name: str | None = name
                self.value: list[object] | object | None = value
                self.variants: list[RootArguments] = []
                self.next: RootArguments | None = next

        def build_tree_arg_func(func: str, text_expression: object) -> RootArguments:
            if func == 'F':
                root = RootArguments('F')
                new_root = RootArguments(None)
                root.variants.append(RootArguments('F.arg', text_expression, new_root))
                root.next = new_root
                return root

            expression_data = TEXT_EXPRESSIONS_ALL.get(func, None)
            assert expression_data is not None, f"{func}() don't exist"
            func_arg = expression_data["arguments"]
            rt = root = RootArguments(func)
            
            for arg in func_arg:
                arg_count = 1
                if arg == '*':
                    arg_count = random.randint(func_arg[arg].get("min_count", 2), 10) 
                for _ in range(arg_count):
                    rt.name = f"{func}.{arg}"
                    new_root = RootArguments(None)
                        
                    if func_arg[arg]['required']:
                        if func_arg[arg]["type"] == 'text':
                            rt.variants.append(RootArguments(arg, [text_expression], new_root))
                        else:
                            for v in func_arg[arg]["values"]:
                                rt.variants.append(RootArguments(arg, [v], new_root))                           
                    else:
                        rt.variants.append(RootArguments(arg, None, new_root))
                        if func_arg[arg]["type"] == 'text':
                            rt.variants.append(RootArguments(arg, [text_expression], new_root))
                        if "values" in func_arg[arg]:
                            for v in func_arg[arg]["values"]:
                                rt.variants.append(RootArguments(arg, [v], new_root))
                        if "default"  in func_arg[arg]:
                            rt.variants.append(RootArguments(arg, [func_arg[arg]["default"]], new_root))
                    rt.next = new_root
                    rt = new_root
            return root

        @dataclass
        class ExpressionNode:
            def __init__(self, name: str, text_expression: object):
                self.name = name
                self.arguments = build_tree_arg_func(name, text_expression)

        def build_tree_expressions(expressions: list[str]) -> ExpressionNode:
            outer = inner = ExpressionNode('F', 'text_field')
            if len(expressions) > 0:
                for i in range(len(expressions) - 1, -1, -1):
                    outer =  ExpressionNode(expressions[i], inner)
                    inner = outer
            return outer

        @dataclass
        class ArgumentVariant:
            name: str
            value: object
            is_expression: bool

        @dataclass
        class ExpressionVariant:
            function: str
            arguments: list[ArgumentVariant]

        def build_expressionvariant(node: RootArguments) -> list[ExpressionVariant]:
            def get_arg_lists(node: RootArguments) -> list[object]:
                def get_one_arg_(node: RootArguments) -> list[object]:
                                
                    if node.name == 'F':
                        return [ExpressionVariant('F', 
                                                    [ArgumentVariant(
                                                    node.variants[0].name,
                                                    node.variants[0].value,
                                                    False
                                                    )
                                                    ]
                                                )]
                    
                    res_arg_ = []
                    for child in node.variants:
                        
                        if child.value is None:
                            res_arg_.append(ArgumentVariant(child.name, "_", False))
                        else:
                            
                            for item_child in child.value:
                                if isinstance(item_child, ExpressionNode):
                                    for child_var in build_expressionvariant(item_child.arguments):
                                        res_arg_.append(
                                                        ArgumentVariant(
                                                        child.name,
                                                        child_var,
                                                        True)
                                                    )
                                else:
                                    res_arg_.append(
                                                        ArgumentVariant(
                                                        child.name,
                                                        item_child,
                                                        False)
                                                    )                       
                    return res_arg_

                if node.name is None:
                    return [[]]
                res_arg = []
                res_arg.append(get_one_arg_(node))
                res_arg.extend(get_arg_lists(node.next))
                return res_arg

            def decart(res_arg: list[list[object]]) -> list[list[object]]:
                
                n = len(res_arg) 
                part = [[]]
                for i in range(n):
                    tmp = []
                    for a in res_arg[i]:
                        for p in part:
                            tmp.append(p + [a])
                    part = tmp
                return part
            
            expressions_arg = decart(get_arg_lists(node))
            res_expr = []
            for arg in expressions_arg:
                res_expr.append(ExpressionVariant(node.name.split('.')[0], arg))

            return res_expr

        def create_django_query(expr: ExpressionVariant, maping: dict[object, object]) -> object:
            if expr.function == 'F':
                return F(maping[expr.arguments[0].value])
            args = []
            for arg in expr.arguments:
                if arg.is_expression:
                    args.append(create_django_query(arg.value, maping))
                elif arg.value == '_':
                    continue
                else:
                    args.append(arg.value)
            return TEXT_EXPRESSIONS_ALL[expr.function]["class"](*args)

        def create_django_query_lr(expr: ExpressionVariant, maping: dict[object, object], sp: str) -> object:
            if expr.function == 'F':
                return Concat(Value(sp), F(maping[expr.arguments[0].value]), Value(sp))
            args = []
            for arg in expr.arguments:
                if arg.is_expression:
                    args.append(create_django_query(arg.value, maping))
                elif arg.value == '_':
                    continue
                else:
                    args.append(arg.value)
            return TEXT_EXPRESSIONS_ALL[expr.function]["class"](*args)

        def create_django_query_without_F(expr: ExpressionVariant, maping: dict[object, object]) -> object:
                    if expr.function == 'F':
                        return maping[expr.arguments[0].value]
                    args = []
                    for arg in expr.arguments:
                        if arg.is_expression:
                            args.append(create_django_query(arg.value, maping))
                        elif arg.value == '_':
                            continue
                        else:
                            args.append(arg.value)
                    return TEXT_EXPRESSIONS_ALL[expr.function]["class"](*args)

        def create_python_query(expr: ExpressionVariant, maping: dict[object, object]) -> object:
            if expr.function == 'F':
                return maping[expr.arguments[0].value]
            args = []
            for arg in expr.arguments:
                if arg.is_expression:
                    args.append(create_python_query(arg.value, maping))
                elif arg.value == '_':
                    continue
                else:
                    args.append(arg.value)
            return TEXT_EXPRESSIONS_ALL[expr.function]["python"](*args)

        def combinations(set_expr: list[str], level: int | None = None) -> list[list[str]]:
            part = [[],]
            n = len(set_expr)
            for i in range(n):
                tmp = []
                for p in part:
                    if level is not None:
                        if len(p) >= level:
                            continue
                    tmp.append(p + [set_expr[i]])
                part.extend(tmp)
            return part
        
        expression_names = list(TEXT_EXPRESSIONS_ALL.keys())
        
        expression_combinations = combinations(
            set_expr=expression_names,
            level=3,
        )
        
        expression_combinations_node_list_expressionVariant = [
            build_expressionvariant(
                build_tree_expressions(expressions).arguments)
                for expressions in expression_combinations
        ]
        
        def space_variants_big():
            space = ''.join(UNICODE_WHITESPACE)
            spaces = list(space)
            space_variants = [
                                char * count
                                for char in spaces
                                for count in (1, 2, 3, 5)
                            ]
            spaces += space_variants
            space_comb = combinations(list(spaces), 3) + [[space]]
            space_comb_unique = list(dict.fromkeys(
                                                    ''.join(s_c) for s_c in space_comb
                                                ))
            return space_comb_unique


        def space_variants():
            spaces = tuple(UNICODE_WHITESPACE)

            single_spaces = list(spaces)

            repeated_spaces = [
                char * count
                for char in spaces
                for count in (2, 3, 5)
            ]

            mixed_pairs = [
                first + second
                for first in spaces
                for second in spaces
                if first != second
            ]

            mixed_triples = [
                "\u0020\u0009\u00A0",
                "\u0009\u00A0\u0020",
                "\u00A0\u0020\u0009",
                "\u000A\u0020\u2007",
                "\u2007\u000A\u0020",
                "\u0020\u2007\u000A",
                "\u000D\u000A\u2028",
                "\u2028\u000D\u000A",
                "\u000A\u2028\u000D",
                "\u1680\u2000\u3000",
                "\u3000\u1680\u2000",
                "\u2000\u3000\u1680",
                "\u2001\u2005\u200A",
                "\u200A\u2001\u2005",
                "\u2005\u200A\u2001",
                "\u2002\u2006\u2009",
                "\u2009\u2002\u2006",
                "\u2006\u2009\u2002",
                "\u2003\u2004\u205F",
                "\u205F\u2003\u2004",
                "\u2004\u205F\u2003",
                "\u000B\u000C\u0085",
                "\u0085\u000B\u000C",
                "\u000C\u0085\u000B",
                "\u2029\u202F\u3000",
            ]

            return list(dict.fromkeys(
                single_spaces
                + repeated_spaces
                + mixed_pairs
                + mixed_triples
            ))



        space_comb_unique = space_variants()
        
        def generate_missing_text(s: str, sp: str) -> str:
        
            s_list = s.split(' ')
            s_l = [(sp + s + sp) for s in s_list]
            return ' '.join(s_l)

        def generate_missing_text_left_right(s: str, sp: str) -> str:
            return sp + s + sp
            
        def generate_missing_text_sql(model, field, obj, sp):
            table_name = connection.ops.quote_name(model._meta.db_table)
            column_name = connection.ops.quote_name(field.column)
            pk_column = connection.ops.quote_name(model._meta.pk.column)

            sql = f"""
                SELECT COALESCE(string_agg(
                    %s || words.word || %s,
                    ' '
                    ORDER BY words.position), ''
                )
                FROM {table_name} AS source
                CROSS JOIN LATERAL
                    unnest(regexp_split_to_array(source.{column_name}, ' '))
                    WITH ORDINALITY AS words(word, position)
                WHERE source.{pk_column} = %s
            """

            with connection.cursor() as cursor:
                cursor.execute(sql, [sp, sp, obj.pk])
                return cursor.fetchone()[0]

        def generate_missing_text_sql_left_right(model, field, obj, sp):
            table_name = connection.ops.quote_name(model._meta.db_table)
            column_name = connection.ops.quote_name(field.column)
            pk_column = connection.ops.quote_name(model._meta.pk.column)

            sql = f"""
                SELECT COALESCE(
                    %s || source.{column_name} || %s,
                    ''
                )
                FROM {table_name} AS source 
                WHERE source.{pk_column} = %s
            """

            with connection.cursor() as cursor:
                cursor.execute(sql, [sp, sp, obj.pk])
                return cursor.fetchone()[0]

        for model, field in discover_text_fields_all():
            data = model.objects.first()
            assert data is not None, f"No records found in {model.__name__}"
            field_data_original = getattr(data, field.name)
            try:
                for sp in space_comb_unique:
                    missing_text_python = generate_missing_text(field_data_original, sp)
                    missing_text_django = generate_missing_text_sql(model, field, data, sp)
                    #self.assertEqual(missing_text_python, missing_text_django)
                    missing_text_python_lr = generate_missing_text_left_right(field_data_original, sp)
                    missing_text_django_lr = generate_missing_text_sql_left_right(model, field, data, sp)
                    self.assertEqual(
                        missing_text_python,
                        missing_text_django,
                        msg=(
                            f"Model: {model.__name__}, "
                            f"field: {field.name}, "
                            f"original: {field_data_original!r}, "
                            f"sp: {sp!r}, "
                            f"Python: {missing_text_python!r}, "
                            f"PostgreSQL: {missing_text_django!r}"
                        )
                    )

                    self.assertEqual(
                        missing_text_python_lr,
                        missing_text_django_lr,
                        msg=(
                            f"Model: {model.__name__}, "
                            f"field: {field.name}, "
                            f"original: {field_data_original!r}, "
                            f"sp: {sp!r}, "
                            f"Python: {missing_text_python_lr!r}, "
                            f"PostgreSQL: {missing_text_django_lr!r}"
                        )
                    )


                    django_mapping = {
                                            "text_field": Value(missing_text_django),
                                        }

                    python_mapping = {
                                            "text_field": missing_text_python,
                                        }

                    django_mapping_lr = {
                                            "text_field": field.name,
                                        }
                    
                    python_mapping_lr = {
                                            "text_field": missing_text_python,
                                        }

                    django_mapping_2 = {
                                            "text_field": Value(missing_text_django),
                                        }
                    
                    python_mapping_2 = {
                                            "text_field": field_data_original,
                                        }

                    django_mapping_2_lr = {
                                            "text_field": field.name,
                                        }
                    
                    python_mapping_2_lr = {
                                            "text_field": field_data_original,
                                        }

                    for expression_variants in expression_combinations_node_list_expressionVariant:
                        for expression_variant in expression_variants:

                            django_expression = create_django_query_without_F(
                                                                        expression_variant,
                                                                        django_mapping,
                                                                    )
                            python_expression = create_python_query(
                                                                        expression_variant,
                                                                        python_mapping,
                                                                    )

                            django_result = (
                                                model.objects
                                                .filter(pk=data.pk)
                                                .annotate(result=django_expression)
                                                .values_list("result", flat=True)
                                                .get()
                                            )
                            python_result = python_expression
                            self.assertEqual(
                                                python_result,
                                                django_result,
                                                msg=f"Expression: {expression_variant.function}",
                                            )

                            django_expression_lr = create_django_query_lr(
                                                                        expression_variant,
                                                                        django_mapping_lr,
                                                                        sp
                                                                    )
                            python_expression_lr = create_python_query(
                                                                        expression_variant,
                                                                        python_mapping_lr,
                                                                    )

                            django_result_lr = (
                                                model.objects
                                                .filter(pk=data.pk)
                                                .annotate(result=django_expression_lr)
                                                .values_list("result", flat=True)
                                                .get()
                                            )
                            python_result_lr = python_expression_lr
                            self.assertEqual(
                                                python_result_lr,
                                                django_result_lr,
                                                msg=f"Expression: {expression_variant.function}",
                                            )

                            django_expression_2 = create_django_query_without_F(
                                                                        expression_variant,
                                                                        django_mapping_2,
                                                                    )
                            python_expression_2 = create_python_query(
                                                                        expression_variant,
                                                                        python_mapping_2,
                                                                    )

                            model.objects.filter(pk=data.pk).update(
                                                                        **{field.name: django_expression_2}
                                                                    )
                                                                                        
                            django_result_2 = (
                                                model.objects
                                                .filter(pk=data.pk)
                                                .values_list(field.name, flat=True)
                                                .get()
                                            )
                            python_result_2 = python_expression_2
                            self.assertEqual(
                                                python_result_2,
                                                django_result_2,
                                                msg=(
                                                    f"Model: {model.__name__}, "
                                                    f"field: {field.name}, "
                                                    f"original: {field_data_original!r}, "
                                                    f"sp: {sp!r}, "
                                                    f"Expression: {expression_variant.function}, "
                                                    f"Python: {python_result_2!r}, "
                                                    f"PostgreSQL after UPDATE and trigger: {django_result_2!r}"
                                                ),
                                            )

                            model.objects.filter(pk=data.pk).update(
                                                                        **{field.name: field_data_original}
                                                                    )

                            django_expression_2_lr = create_django_query_lr(
                                                                        expression_variant,
                                                                        django_mapping_2_lr,
                                                                    )
                            python_expression_2_lr = create_python_query(
                                                                        expression_variant,
                                                                        python_mapping_2_lr,
                                                                    )

                            model.objects.filter(pk=data.pk).update(
                                                                        **{field.name: django_expression_2_lr}
                                                                    )
                                                                                        
                            django_result_2_lr = (
                                                model.objects
                                                .filter(pk=data.pk)
                                                .values_list(field.name, flat=True)
                                                .get()
                                            )
                            python_result_2_lr = python_expression_2_lr
                            self.assertEqual(
                                                python_result_2_lr,
                                                django_result_2_lr,
                                                msg=(
                                                    f"Model: {model.__name__}, "
                                                    f"field: {field.name}, "
                                                    f"original: {field_data_original!r}, "
                                                    f"sp: {sp!r}, "
                                                    f"Expression: {expression_variant.function}, "
                                                    f"Python: {python_result_2_lr!r}, "
                                                    f"PostgreSQL after UPDATE and trigger: {django_result_2_lr!r}"
                                                ),
                                            )

                            model.objects.filter(pk=data.pk).update(
                                                                        **{field.name: field_data_original}
                                                                    )

            finally:
                model.objects.filter(pk=data.pk).update(
                                                            **{field.name: field_data_original}
                                                        )

    def test_text_expression_normalization_all_fields_sqlite(self):
        if connection.vendor != "sqlite":
            self.skipTest("SqliteSQL-specific test")
        def discover_base_model_subclasses_all():
            inventory_config = apps.get_app_config("inventory")

            return {
                model
                for model in inventory_config.get_models()
                if model is not BaseModel and issubclass(model, BaseModel)
            }

        self.assertEqual(discover_base_model_subclasses_all(),
                        {
                            Device,
                            FirmwareUpdate,
                            Employee,
                            Office,
                            Department,
                            DeviceHistory,
                            EmployeeHistory,
                            Category,
                            Manufacturer,
                            Maintenance,
                            Assignment,
                        }
                                )
        def discover_text_fields_all():
            text_field_types = (CharField, TextField)

            return {
                (model, field)
                for model in discover_base_model_subclasses_all()
                for field in model._meta.get_fields()
                if (isinstance(field, text_field_types) and 
                (not field.generated and not (field.primary_key and field.auto_created)))
            }
        
        self.assertEqual(len(discover_text_fields_all()), 32)

        def discover_concrete_fields_all():
            return {
                (model, field)
                for model in discover_base_model_subclasses_all()
                for field in model._meta.get_fields()
                if (field.concrete and 
                (not field.generated and not (field.primary_key and field.auto_created)))
            }

        datasetup = {
                        Manufacturer: Manufacturer.objects.create(
                                                                    name="  Lenovo  ",
                                                                    website="https://www.lenovo.com"
                                                                    ),
                        Category: Category.objects.create(
                                                                    name="  Laptop  ",
                                                                    description="Business   laptops"
                                                                    ),
                        Department: Department.objects.create(
                                                                    code="IT-001",
                                                                    name="  IT Department  ",
                                                                    is_active=True
                                                                    ),
                        Office: Office.objects.create(
                                                                    code="WAW-001",
                                                                    name="  Warsaw Main Office  ",
                                                                    address="Prosta 20",
                                                                    city="Warsaw",
                                                                    country="Poland",
                                                                    is_active=True
                                                                    ),
        }
        datasetup[Employee] = Employee.objects.create(
                                                                    employee_id="EMP-001",
                                                                    first_name="  John  ",
                                                                    last_name="  Smith  ",
                                                                    email="john.smith@example.com",
                                                                    job_title="  IT   Specialist  ",
                                                                    department=datasetup[Department],
                                                                    office=datasetup[Office],
                                                                    is_active=True,
                                                                    )

        datasetup[Device] = Device.objects.create(
                                                                    category=datasetup[Category],
                                                                    manufacturer=datasetup[Manufacturer],
                                                                    firmware_version="1.0.0",
                                                                    state="offline",
                                                                    )
        datasetup[Assignment] = Assignment.objects.create(
                                                                    device=datasetup[Device],
                                                                    employee=datasetup[Employee],
                                                                    assigned_by=datasetup[Employee],
                                                                    notes="  Assigned   for testing  ",
                                                                    )

        datasetup[FirmwareUpdate] = FirmwareUpdate.objects.create(
                                                                    device=datasetup[Device],
                                                                    current_version="1.0.0",
                                                                    target_version="2.0.0",
                                                                    status="pending",
                                                                    error_message="",
                                                                    )

        datasetup[Maintenance] = Maintenance.objects.create(
                                                                    device=datasetup[Device],
                                                                    assigned_to=datasetup[Employee],
                                                                    reported_by=datasetup[Employee],
                                                                    maintenance_type=MaintenanceType.PREVENTIVE_MAINTENANCE,
                                                                    status="pending",
                                                                    description="  Scheduled   maintenance  ",
                                                                    resolution="",
                                                                    )
        datasetup[DeviceHistory] = DeviceHistory.objects.create(
                                                                    device=datasetup[Device],
                                                                    event_type=EventType.ADD_NEW_DEVICE,
                                                                    actor=datasetup[Employee],
                                                                    description="  New   device registered  ",
                                                                    details={
                                                                        "source": "normalization_test",
                                                                        "action": "device_created",
                                                                    },
                                                                    )

        datasetup[EmployeeHistory] = EmployeeHistory.objects.create(
                                                                    employee=datasetup[Employee],
                                                                    event_type=EmployeeHistoryEventType.CREATED,
                                                                    actor=datasetup[Employee],
                                                                    description="  Employee   profile created  ",
                                                                    details={
                                                                        "source": "normalization_test",
                                                                        "action": "employee_created",
                                                                    },
                                                                    )
                                                               
        
        self.assertEqual(
            set(datasetup),
            discover_base_model_subclasses_all(),
        )

        for model, obj in datasetup.items():
            self.assertFalse(obj._state.adding)
            self.assertTrue(
                model.objects.filter(pk=obj.pk).exists()
            )
        
        for model, obj in datasetup.items():
            for field in model._meta.concrete_fields:
                if field.many_to_one:
                    related_pk = getattr(obj, field.attname)

                    if related_pk is None:
                        self.assertTrue(
                            field.null,
                            f"{model.__name__}.{field.name} cannot be NULL",
                        )
                        continue

                    self.assertTrue(
                        field.related_model.objects.filter(
                            pk=related_pk
                        ).exists(),
                        f"{model.__name__}.{field.name} references missing object",
                    )

                    if field.related_model in datasetup:
                        self.assertEqual(
                            related_pk,
                            datasetup[field.related_model].pk,
                        )


        text_fields_count = 0
        null_fields = []
        for model, obj in datasetup.items():
            for field in model._meta.concrete_fields:
                if field.get_internal_type() in ("CharField", "TextField"):
                    value = getattr(obj, field.attname)
                    text_fields_count += 1
                    if value is None:
                        null_fields.append(
                            f"{model.__name__}.{field.name}"
                        )

        self.assertEqual(text_fields_count, 32)
        self.assertEqual(null_fields, [])
        def sstrip(s: str) -> str:
            return s.strip(' ')
        def llstrip(s: str) -> str:
            return s.lstrip(' ')
        def rrstrip(s: str) -> str:
            return s.rstrip(' ')
        def rreverse(s: str) -> str:
            return s[::-1]
        def ssubstr(s: str, pos: int, length: int | None = None) -> str:
            start = pos - 1
            if length is None:
                return s[start:]
            return s[start:start + length]
        def lleft(s: str, length: int) -> str:
            return s[:length]
        def rright(s: str, length: int) -> str:
            if length == 0:
                return ""
            return s[-length:]
        def rrepeat(s: str, count: int) -> str:
            return s * count
        def cconcat(*args: str) -> str:
            return "".join(args)

        TEXT_EXPRESSIONS_ALL = {
            "Lower": {
                "python": str.lower,
                "class": Lower,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "Upper": {
                "python": str.upper,
                "class": Upper,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "Trim": {
                "python": sstrip,
                "class": Trim,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "LTrim": {
                "python": llstrip,
                "class": LTrim,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "RTrim": {
                "python": rrstrip,
                "class": RTrim,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "Reverse": {
                "python": rreverse,
                "class": Reverse,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                },
            },

            "Replace": {
                "python": str.replace,
                "class": Replace,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "old": {
                        "type": "text",
                        "required": True,
                    },
                    "new": {
                        "type": "text",
                        "required": True,
                    },
                },
                
            },

            "Substr": {
                "python": ssubstr,
                "class": Substr,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "pos": {
                        "type": "integer",
                        "required": True,
                        "values": [1, 2, 3],
                    },
                    "length": {
                        "type": "integer",
                        "required": False,
                        "default": None,
                        "values": [2, 3, 5],
                    },
                },
            },

            "Left": {
                "python": lleft,
                "class": Left,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "length": {
                        "type": "integer",
                        "required": True,
                        "values": [1, 2, 5],
                    },
                },
            },

            "Right": {
                "python": rright,
                "class": Right,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "length": {
                        "type": "integer",
                        "required": True,
                        "values": [1, 2, 5],
                    },
                },
            },

            "Repeat": {
                "python": rrepeat,
                "class": Repeat,
                "arguments": {
                    "input": {
                        "type": "text",
                        "required": True,
                    },
                    "count": {
                        "type": "integer",
                        "required": True,
                        "values": [2, 3],
                    },
                },
            },

            "Concat": {
                "python": cconcat,
                "class": Concat,
                "arguments": {
                    "*": {
                        "type": "text",
                        "required": True,
                        "min_count": 2,
                    },
                },
            },
        }
        @dataclass
        class RootArguments():
            def __init__(self, name: str | None, value: list[object] | None = None, next: RootArguments | None = None):
                self.name: str | None = name
                self.value: list[object] | object | None = value
                self.variants: list[RootArguments] = []
                self.next: RootArguments | None = next

        def build_tree_arg_func(func: str, text_expression: object) -> RootArguments:
            if func == 'F':
                root = RootArguments('F')
                new_root = RootArguments(None)
                root.variants.append(RootArguments('F.arg', text_expression, new_root))
                root.next = new_root
                return root

            expression_data = TEXT_EXPRESSIONS_ALL.get(func, None)
            assert expression_data is not None, f"{func}() don't exist"
            func_arg = expression_data["arguments"]
            rt = root = RootArguments(func)
            
            for arg in func_arg:
                arg_count = 1
                if arg == '*':
                    arg_count = random.randint(func_arg[arg].get("min_count", 2), 10) 
                for _ in range(arg_count):
                    rt.name = f"{func}.{arg}"
                    new_root = RootArguments(None)
                        
                    if func_arg[arg]['required']:
                        if func_arg[arg]["type"] == 'text':
                            rt.variants.append(RootArguments(arg, [text_expression], new_root))
                        else:
                            for v in func_arg[arg]["values"]:
                                rt.variants.append(RootArguments(arg, [v], new_root))                           
                    else:
                        rt.variants.append(RootArguments(arg, None, new_root))
                        if func_arg[arg]["type"] == 'text':
                            rt.variants.append(RootArguments(arg, [text_expression], new_root))
                        if "values" in func_arg[arg]:
                            for v in func_arg[arg]["values"]:
                                rt.variants.append(RootArguments(arg, [v], new_root))
                        if "default"  in func_arg[arg]:
                            rt.variants.append(RootArguments(arg, [func_arg[arg]["default"]], new_root))
                    rt.next = new_root
                    rt = new_root
            return root

        @dataclass
        class ExpressionNode:
            def __init__(self, name: str, text_expression: object):
                self.name = name
                self.arguments = build_tree_arg_func(name, text_expression)

        def build_tree_expressions(expressions: list[str]) -> ExpressionNode:
            outer = inner = ExpressionNode('F', 'text_field')
            if len(expressions) > 0:
                for i in range(len(expressions) - 1, -1, -1):
                    outer =  ExpressionNode(expressions[i], inner)
                    inner = outer
            return outer

        @dataclass
        class ArgumentVariant:
            name: str
            value: object
            is_expression: bool

        @dataclass
        class ExpressionVariant:
            function: str
            arguments: list[ArgumentVariant]

        def build_expressionvariant(node: RootArguments) -> list[ExpressionVariant]:
            def get_arg_lists(node: RootArguments) -> list[object]:
                def get_one_arg_(node: RootArguments) -> list[object]:
                                
                    if node.name == 'F':
                        return [ExpressionVariant('F', 
                                                    [ArgumentVariant(
                                                    node.variants[0].name,
                                                    node.variants[0].value,
                                                    False
                                                    )
                                                    ]
                                                )]
                    
                    res_arg_ = []
                    for child in node.variants:
                        
                        if child.value is None:
                            res_arg_.append(ArgumentVariant(child.name, "_", False))
                        else:
                            
                            for item_child in child.value:
                                if isinstance(item_child, ExpressionNode):
                                    for child_var in build_expressionvariant(item_child.arguments):
                                        res_arg_.append(
                                                        ArgumentVariant(
                                                        child.name,
                                                        child_var,
                                                        True)
                                                    )
                                else:
                                    res_arg_.append(
                                                        ArgumentVariant(
                                                        child.name,
                                                        item_child,
                                                        False)
                                                    )                       
                    return res_arg_

                if node.name is None:
                    return [[]]
                res_arg = []
                res_arg.append(get_one_arg_(node))
                res_arg.extend(get_arg_lists(node.next))
                return res_arg

            def decart(res_arg: list[list[object]]) -> list[list[object]]:
                
                n = len(res_arg) 
                part = [[]]
                for i in range(n):
                    tmp = []
                    for a in res_arg[i]:
                        for p in part:
                            tmp.append(p + [a])
                    part = tmp
                return part
            
            expressions_arg = decart(get_arg_lists(node))
            res_expr = []
            for arg in expressions_arg:
                res_expr.append(ExpressionVariant(node.name.split('.')[0], arg))

            return res_expr

        def create_django_query(expr: ExpressionVariant, maping: dict[object, object]) -> object:
            if expr.function == 'F':
                return F(maping[expr.arguments[0].value])
            args = []
            for arg in expr.arguments:
                if arg.is_expression:
                    args.append(create_django_query(arg.value, maping))
                elif arg.value == '_':
                    continue
                else:
                    args.append(arg.value)
            return TEXT_EXPRESSIONS_ALL[expr.function]["class"](*args)

        def create_django_query_lr(expr: ExpressionVariant, maping: dict[object, object], sp: str) -> object:
            if expr.function == 'F':
                return Concat(Value(sp), F(maping[expr.arguments[0].value]), Value(sp))
            args = []
            for arg in expr.arguments:
                if arg.is_expression:
                    args.append(create_django_query(arg.value, maping))
                elif arg.value == '_':
                    continue
                else:
                    args.append(arg.value)
            return TEXT_EXPRESSIONS_ALL[expr.function]["class"](*args)

        def create_django_query_without_F(expr: ExpressionVariant, maping: dict[object, object]) -> object:
                    if expr.function == 'F':
                        return maping[expr.arguments[0].value]
                    args = []
                    for arg in expr.arguments:
                        if arg.is_expression:
                            args.append(create_django_query(arg.value, maping))
                        elif arg.value == '_':
                            continue
                        else:
                            args.append(arg.value)
                    return TEXT_EXPRESSIONS_ALL[expr.function]["class"](*args)

        def create_python_query(expr: ExpressionVariant, maping: dict[object, object]) -> object:
            if expr.function == 'F':
                return maping[expr.arguments[0].value]
            args = []
            for arg in expr.arguments:
                if arg.is_expression:
                    args.append(create_python_query(arg.value, maping))
                elif arg.value == '_':
                    continue
                else:
                    args.append(arg.value)
            return TEXT_EXPRESSIONS_ALL[expr.function]["python"](*args)

        def combinations(set_expr: list[str], level: int | None = None) -> list[list[str]]:
            part = [[],]
            n = len(set_expr)
            for i in range(n):
                tmp = []
                for p in part:
                    if level is not None:
                        if len(p) >= level:
                            continue
                    tmp.append(p + [set_expr[i]])
                part.extend(tmp)
            return part
        
        expression_names = list(TEXT_EXPRESSIONS_ALL.keys())
        
        expression_combinations = combinations(
            set_expr=expression_names,
            level=3,
        )
        
        expression_combinations_node_list_expressionVariant = [
            build_expressionvariant(
                build_tree_expressions(expressions).arguments)
                for expressions in expression_combinations
        ]
        
        def space_variants_big():
            space = ''.join(UNICODE_WHITESPACE)
            spaces = list(space)
            space_variants = [
                                char * count
                                for char in spaces
                                for count in (1, 2, 3, 5)
                            ]
            spaces += space_variants
            space_comb = combinations(list(spaces), 3) + [[space]]
            space_comb_unique = list(dict.fromkeys(
                                                    ''.join(s_c) for s_c in space_comb
                                                ))
            return space_comb_unique


        def space_variants():
            spaces = tuple(UNICODE_WHITESPACE)

            single_spaces = list(spaces)

            repeated_spaces = [
                char * count
                for char in spaces
                for count in (2, 3, 5)
            ]

            mixed_pairs = [
                first + second
                for first in spaces
                for second in spaces
                if first != second
            ]

            mixed_triples = [
                "\u0020\u0009\u00A0",
                "\u0009\u00A0\u0020",
                "\u00A0\u0020\u0009",
                "\u000A\u0020\u2007",
                "\u2007\u000A\u0020",
                "\u0020\u2007\u000A",
                "\u000D\u000A\u2028",
                "\u2028\u000D\u000A",
                "\u000A\u2028\u000D",
                "\u1680\u2000\u3000",
                "\u3000\u1680\u2000",
                "\u2000\u3000\u1680",
                "\u2001\u2005\u200A",
                "\u200A\u2001\u2005",
                "\u2005\u200A\u2001",
                "\u2002\u2006\u2009",
                "\u2009\u2002\u2006",
                "\u2006\u2009\u2002",
                "\u2003\u2004\u205F",
                "\u205F\u2003\u2004",
                "\u2004\u205F\u2003",
                "\u000B\u000C\u0085",
                "\u0085\u000B\u000C",
                "\u000C\u0085\u000B",
                "\u2029\u202F\u3000",
            ]

            return list(dict.fromkeys(
                single_spaces
                + repeated_spaces
                + mixed_pairs
                + mixed_triples
            ))



        space_comb_unique = space_variants()
        
        def generate_missing_text(s: str, sp: str) -> str:
        
            s_list = s.split(' ')
            s_l = [(sp + s + sp) for s in s_list]
            return ' '.join(s_l)

        def generate_missing_text_left_right(s: str, sp: str) -> str:
            return sp + s + sp
            
        def generate_missing_text_sql(model, field, obj, sp):
            table_name = connection.ops.quote_name(model._meta.db_table)
            column_name = connection.ops.quote_name(field.column)
            pk_column = connection.ops.quote_name(model._meta.pk.column)

            sql = f"""
                    WITH RECURSIVE split(position, word, remaining) AS (
                        SELECT
                            1,
                            substr(
                                {column_name} || ' ',
                                1,
                                instr({column_name} || ' ', ' ') - 1
                            ),
                            substr(
                                {column_name} || ' ',
                                instr({column_name} || ' ', ' ') + 1
                            )
                        FROM {table_name}
                        WHERE {pk_column} = %s

                        UNION ALL

                        SELECT
                            position + 1,
                            substr(remaining, 1, instr(remaining, ' ') - 1),
                            substr(remaining, instr(remaining, ' ') + 1)
                        FROM split
                        WHERE instr(remaining, ' ') > 0
                    )
                    SELECT word
                    FROM split
                    ORDER BY position
                """

            with connection.cursor() as cursor:
                cursor.execute(sql, [obj.pk])
                words = [row[0] for row in cursor.fetchall()]

            return " ".join(sp + word + sp for word in words)

        def generate_missing_text_sql_left_right(model, field, obj, sp):
            table_name = connection.ops.quote_name(model._meta.db_table)
            column_name = connection.ops.quote_name(field.column)
            pk_column = connection.ops.quote_name(model._meta.pk.column)

            sql = f"""
                SELECT COALESCE(
                    %s || source.{column_name} || %s,
                    ''
                )
                FROM {table_name} AS source 
                WHERE source.{pk_column} = %s
            """

            with connection.cursor() as cursor:
                cursor.execute(sql, [sp, sp, obj.pk])
                return cursor.fetchone()[0]

        for model, field in discover_text_fields_all():
            data = model.objects.first()
            assert data is not None, f"No records found in {model.__name__}"
            field_data_original = getattr(data, field.name)
            try:
                for sp in space_comb_unique:
                    missing_text_python = generate_missing_text(field_data_original, sp)
                    missing_text_django = generate_missing_text_sql(model, field, data, sp)
                    #self.assertEqual(missing_text_python, missing_text_django)
                    missing_text_python_lr = generate_missing_text_left_right(field_data_original, sp)
                    missing_text_django_lr = generate_missing_text_sql_left_right(model, field, data, sp)
                    self.assertEqual(
                        missing_text_python,
                        missing_text_django,
                        msg=(
                            f"Model: {model.__name__}, "
                            f"field: {field.name}, "
                            f"original: {field_data_original!r}, "
                            f"sp: {sp!r}, "
                            f"Python: {missing_text_python!r}, "
                            f"SqliteSQL: {missing_text_django!r}"
                        )
                    )

                    self.assertEqual(
                        missing_text_python_lr,
                        missing_text_django_lr,
                        msg=(
                            f"Model: {model.__name__}, "
                            f"field: {field.name}, "
                            f"original: {field_data_original!r}, "
                            f"sp: {sp!r}, "
                            f"Python: {missing_text_python_lr!r}, "
                            f"PostgreSQL: {missing_text_django_lr!r}"
                        )
                    )


                    django_mapping = {
                                            "text_field": Value(missing_text_django),
                                        }

                    python_mapping = {
                                            "text_field": missing_text_python,
                                        }

                    django_mapping_lr = {
                                            "text_field": field.name,
                                        }
                    
                    python_mapping_lr = {
                                            "text_field": missing_text_python,
                                        }

                    django_mapping_2 = {
                                            "text_field": Value(missing_text_django),
                                        }
                    
                    python_mapping_2 = {
                                            "text_field": field_data_original,
                                        }

                    django_mapping_2_lr = {
                                            "text_field": field.name,
                                        }
                    
                    python_mapping_2_lr = {
                                            "text_field": field_data_original,
                                        }

                    for expression_variants in expression_combinations_node_list_expressionVariant:
                        for expression_variant in expression_variants:

                            django_expression = create_django_query_without_F(
                                                                        expression_variant,
                                                                        django_mapping,
                                                                    )
                            python_expression = create_python_query(
                                                                        expression_variant,
                                                                        python_mapping,
                                                                    )

                            django_result = (
                                                model.objects
                                                .filter(pk=data.pk)
                                                .annotate(result=django_expression)
                                                .values_list("result", flat=True)
                                                .get()
                                            )
                            python_result = python_expression
                            self.assertEqual(
                                                python_result,
                                                django_result,
                                                msg=f"Expression: {expression_variant.function}",
                                            )

                            django_expression_lr = create_django_query_lr(
                                                                        expression_variant,
                                                                        django_mapping_lr,
                                                                        sp
                                                                    )
                            python_expression_lr = create_python_query(
                                                                        expression_variant,
                                                                        python_mapping_lr,
                                                                    )

                            django_result_lr = (
                                                model.objects
                                                .filter(pk=data.pk)
                                                .annotate(result=django_expression_lr)
                                                .values_list("result", flat=True)
                                                .get()
                                            )
                            python_result_lr = python_expression_lr
                            self.assertEqual(
                                                python_result_lr,
                                                django_result_lr,
                                                msg=f"Expression: {expression_variant.function}",
                                            )

                            django_expression_2 = create_django_query_without_F(
                                                                        expression_variant,
                                                                        django_mapping_2,
                                                                    )
                            python_expression_2 = create_python_query(
                                                                        expression_variant,
                                                                        python_mapping_2,
                                                                    )

                            model.objects.filter(pk=data.pk).update(
                                                                        **{field.name: django_expression_2}
                                                                    )
                                                                                        
                            django_result_2 = (
                                                model.objects
                                                .filter(pk=data.pk)
                                                .values_list(field.name, flat=True)
                                                .get()
                                            )
                            python_result_2 = python_expression_2
                            self.assertEqual(
                                                python_result_2,
                                                django_result_2,
                                                msg=(
                                                    f"Model: {model.__name__}, "
                                                    f"field: {field.name}, "
                                                    f"original: {field_data_original!r}, "
                                                    f"sp: {sp!r}, "
                                                    f"Expression: {expression_variant.function}, "
                                                    f"Python: {python_result_2!r}, "
                                                    f"SqliteSQL after UPDATE and trigger: {django_result_2!r}"
                                                ),
                                            )

                            model.objects.filter(pk=data.pk).update(
                                                                        **{field.name: field_data_original}
                                                                    )

                            django_expression_2_lr = create_django_query_lr(
                                                                        expression_variant,
                                                                        django_mapping_2_lr,
                                                                    )
                            python_expression_2_lr = create_python_query(
                                                                        expression_variant,
                                                                        python_mapping_2_lr,
                                                                    )

                            model.objects.filter(pk=data.pk).update(
                                                                        **{field.name: django_expression_2_lr}
                                                                    )
                                                                                        
                            django_result_2_lr = (
                                                model.objects
                                                .filter(pk=data.pk)
                                                .values_list(field.name, flat=True)
                                                .get()
                                            )
                            python_result_2_lr = python_expression_2_lr
                            self.assertEqual(
                                                python_result_2_lr,
                                                django_result_2_lr,
                                                msg=(
                                                    f"Model: {model.__name__}, "
                                                    f"field: {field.name}, "
                                                    f"original: {field_data_original!r}, "
                                                    f"sp: {sp!r}, "
                                                    f"Expression: {expression_variant.function}, "
                                                    f"Python: {python_result_2_lr!r}, "
                                                    f"PostgreSQL after UPDATE and trigger: {django_result_2_lr!r}"
                                                ),
                                            )

                            model.objects.filter(pk=data.pk).update(
                                                                        **{field.name: field_data_original}
                                                                    )

            finally:
                model.objects.filter(pk=data.pk).update(
                                                            **{field.name: field_data_original}
                                                        )


    def test_queryset_update_normalizes_multiple_filtered_objects(self):
        manufacturers = [
            Manufacturer.objects.create(name=f"Bulk Manufacturer {i}")
            for i in range(3)
        ]

        excluded = Manufacturer.objects.create(
            name="Excluded Manufacturer",
            website="https://excluded.example.com",
        )

        updated_count = Manufacturer.objects.filter(
            name__startswith="Bulk Manufacturer"
        ).update(
            website="  \t https://example.com/manufacturer \n  "
        )

        self.assertEqual(updated_count, 3)

        for manufacturer in manufacturers:
            manufacturer.refresh_from_db()
            self.assertEqual(
                manufacturer.website,
                "https://example.com/manufacturer",
            )

        excluded.refresh_from_db()
        self.assertEqual(
            excluded.website,
            "https://excluded.example.com",
        )  

    def test_queryset_update_uses_f_expression_from_another_text_field(self):
        manufacturer = Manufacturer.objects.create(
            name="Source Manufacturer",
            website="https://old.example.com",
        )

        updated_count = Manufacturer.objects.filter(
            pk=manufacturer.pk
        ).update(
            website=F("name")
        )

        self.assertEqual(updated_count, 1)

        manufacturer.refresh_from_db()

        self.assertEqual(
            manufacturer.website,
            "Source Manufacturer",
        )  

class BaseModelBulkCreateNormalizationTest(TestCase):

    def test_bulk_create_normalizes_text_fields(self):
        manufacturers = [
            Manufacturer(
                name="  Dell     Inc.  ",
                website="  https://www.dell.com  ",
            ),
            Manufacturer(
                name="  Hewlett   Packard  ",
                website="  https://www.hp.com  ",
            ),
            Manufacturer(
                name="  Lenovo   Group  ",
                website="  https://www.lenovo.com  ",
            ),
        ]

        created_manufacturers = Manufacturer.objects.bulk_create(
            manufacturers
        )

        self.assertEqual(len(created_manufacturers), 3)

        for manufacturer in created_manufacturers:
            manufacturer.refresh_from_db()

        expected = [
            ("Dell Inc.", "https://www.dell.com"),
            ("Hewlett Packard", "https://www.hp.com"),
            ("Lenovo Group", "https://www.lenovo.com"),
        ]

        actual = list(
            Manufacturer.objects.order_by("pk").values_list(
                "name",
                "website",
            )
        )

        self.assertEqual(actual, expected)

class ManufacturerGetOrCreateNormalizationTest(TestCase):

    def test_get_or_create_normalizes_text_fields(self):
        manufacturer, created = Manufacturer.objects.get_or_create(
            name="  Dell     Inc.  ",
            defaults={
                "website": "  https://www.dell.com  ",
            },
        )

        self.assertTrue(created)
        self.assertEqual(manufacturer.name, "Dell Inc.")
        self.assertEqual(
            manufacturer.website,
            "https://www.dell.com",
        )

        manufacturer_from_db = Manufacturer.objects.get(
            pk=manufacturer.pk
        )

        self.assertEqual(manufacturer_from_db.name, "Dell Inc.")
        self.assertEqual(
            manufacturer_from_db.website,
            "https://www.dell.com",
        )

        manufacturer_2, created_2 = Manufacturer.objects.get_or_create(
            name="Dell Inc.",
            defaults={
                "website": "https://another-example.com",
            },
        )

        self.assertFalse(created_2)
        self.assertEqual(manufacturer_2.pk, manufacturer.pk)
        self.assertEqual(manufacturer_2.name, "Dell Inc.")
        self.assertEqual(
            manufacturer_2.website,
            "https://www.dell.com",
        )

        self.assertEqual(
            Manufacturer.objects.count(),
            1,
        )

class ManufacturerUpdateOrCreateNormalizationTest(TestCase):

    def test_update_or_create_normalizes_text_fields(self):
        manufacturer, created = Manufacturer.objects.update_or_create(
            name="  Dell     Inc.  ",
            defaults={
                "website": "  https://www.dell.com  ",
            },
        )

        self.assertTrue(created)
        self.assertEqual(manufacturer.name, "Dell Inc.")
        self.assertEqual(
            manufacturer.website,
            "https://www.dell.com",
        )

        manufacturer, created = Manufacturer.objects.update_or_create(
            name="Dell Inc.",
            defaults={
                "website": "  https://www.dell.com/support  ",
            },
        )

        self.assertFalse(created)
        self.assertEqual(manufacturer.name, "Dell Inc.")
        self.assertEqual(
            manufacturer.website,
            "https://www.dell.com/support",
        )

        manufacturer.refresh_from_db()

        self.assertEqual(manufacturer.name, "Dell Inc.")
        self.assertEqual(
            manufacturer.website,
            "https://www.dell.com/support",
        )

        self.assertEqual(Manufacturer.objects.count(), 1)


class BaseModelBulkCreateNormalizationTest(TransactionTestCase):

    def test_bulk_create_normalizes_all_base_models(self):

        # 1. Manufacturer
        Manufacturer.objects.bulk_create([
            Manufacturer(
                name="  Bulk   Manufacturer  ",
                website="  https://example.com/bulk  ",
            ),
        ])

        manufacturer = Manufacturer.objects.get(
            name="Bulk Manufacturer",
        )

        # 2. Category
        Category.objects.bulk_create([
            Category(
                name="  Bulk   Category  ",
                description="  Bulk   category   description  ",
            ),
        ])

        category = Category.objects.get(
            name="Bulk Category",
        )

        # 3. Department
        Department.objects.bulk_create([
            Department(
                code="  BULK-IT-001  ",
                name="  Bulk   IT  ",
            ),
        ])

        department = Department.objects.get(
            code="BULK-IT-001",
        )

        # 4. Office
        Office.objects.bulk_create([
            Office(
                code="  BULK-WAW-001  ",
                name="  Bulk   Office  ",
                address="  Main   Street  ",
                city="  Warsaw  ",
                country="  Poland  ",
            ),
        ])

        office = Office.objects.get(
            code="BULK-WAW-001",
        )

        # 5. Employee
        Employee.objects.bulk_create([
            Employee(
                employee_id="  BULK-EMP-001  ",
                first_name="  Bulk   John  ",
                last_name="  Bulk   Smith  ",
                email="  bulk.employee@example.com  ",
                department=department,
                job_title="  Bulk   Engineer  ",
                office=office,
            ),
        ])

        employee = Employee.objects.get(
            employee_id="BULK-EMP-001",
        )

        # 6. Device
        Device.objects.bulk_create([
            Device(
                device_id="  device-901  ",
                category=category,
                manufacturer=manufacturer,
                firmware_version="  1.0.0  ",
                state=DeviceStatus.OFFLINE,
            ),
        ])

        device = Device.objects.get(
            pk="device-901",
        )

        # 7. Assignment
        Assignment.objects.bulk_create([
            Assignment(
                device=device,
                employee=employee,
                assigned_by=employee,
                notes="  Bulk   assignment   notes  ",
            ),
        ])

        # 8. FirmwareUpdate
        FirmwareUpdate.objects.bulk_create([
            FirmwareUpdate(
                device=device,
                current_version="  1.0.0  ",
                target_version="  2.0.0  ",
                status=FirmwareUpdateStatus.PENDING,
                error_message="",
            ),
        ])

        # 9. Maintenance
        Maintenance.objects.bulk_create([
            Maintenance(
                device=device,
                assigned_to=employee,
                reported_by=employee,
                maintenance_type=MaintenanceType.PREVENTIVE_MAINTENANCE,
                status=MaintenanceStatus.PENDING,
                description="  Bulk   maintenance   description  ",
                resolution="",
            ),
        ])

        # 10. DeviceHistory
        DeviceHistory.objects.bulk_create([
            DeviceHistory(
                device=device,
                event_type=EventType.ADD_NEW_DEVICE,
                actor=employee,
                description="  Bulk   device   history  ",
                details={},
            ),
        ])

        # 11. EmployeeHistory
        EmployeeHistory.objects.bulk_create([
            EmployeeHistory(
                employee=employee,
                event_type=EmployeeHistoryEventType.CREATED,
                actor=employee,
                description="  Bulk   employee   history  ",
                details={},
            ),
        ])

        # Expected normalized values for all 32 text fields.
        expected = {
            Manufacturer: {
                "name": "Bulk Manufacturer",
                "website": "https://example.com/bulk",
            },
            Category: {
                "name": "Bulk Category",
                "description": "Bulk category description",
            },
            Department: {
                "code": "BULK-IT-001",
                "name": "Bulk IT",
            },
            Office: {
                "code": "BULK-WAW-001",
                "name": "Bulk Office",
                "address": "Main Street",
                "city": "Warsaw",
                "country": "Poland",
            },
            Employee: {
                "employee_id": "BULK-EMP-001",
                "first_name": "Bulk John",
                "last_name": "Bulk Smith",
                "email": "bulk.employee@example.com",
                "job_title": "Bulk Engineer",
            },
            Device: {
                "device_id": "device-901",
                "firmware_version": "1.0.0",
                "state": DeviceStatus.OFFLINE,
            },
            Assignment: {
                "notes": "Bulk assignment notes",
            },
            FirmwareUpdate: {
                "current_version": "1.0.0",
                "target_version": "2.0.0",
                "status": FirmwareUpdateStatus.PENDING,
                "error_message": "",
            },
            Maintenance: {
                "maintenance_type": MaintenanceType.PREVENTIVE_MAINTENANCE,
                "status": MaintenanceStatus.PENDING,
                "description": "Bulk maintenance description",
                "resolution": "",
            },
            DeviceHistory: {
                "event_type": EventType.ADD_NEW_DEVICE,
                "description": "Bulk device history",
            },
            EmployeeHistory: {
                "event_type": EmployeeHistoryEventType.CREATED,
                "description": "Bulk employee history",
            },
        }

        # Retrieve the exact records created by bulk_create().
        instances = {
            Manufacturer: manufacturer,
            Category: category,
            Department: department,
            Office: office,
            Employee: employee,
            Device: device,
            Assignment: Assignment.objects.get(device=device),
            FirmwareUpdate: FirmwareUpdate.objects.get(
                device=device,
                target_version="2.0.0",
            ),
            Maintenance: Maintenance.objects.get(
                device=device,
                description="Bulk maintenance description",
            ),
            DeviceHistory: DeviceHistory.objects.get(
                device=device,
                event_type=EventType.ADD_NEW_DEVICE,
            ),
            EmployeeHistory: EmployeeHistory.objects.get(
                employee=employee,
                event_type=EmployeeHistoryEventType.CREATED,
            ),
        }

        self.assertEqual(len(expected), 11)
        self.assertEqual(set(expected), set(instances))

        # Verify all 32 text fields.
        total_fields = 0

        for model, fields in expected.items():
            instance = instances[model]

            with self.subTest(model=model.__name__):

                for field_name, expected_value in fields.items():

                    with self.subTest(field=field_name):

                        self.assertEqual(
                            getattr(instance, field_name),
                            expected_value,
                        )

                    total_fields += 1

        self.assertEqual(total_fields, 32)

    def test_bulk_create_ignore_conflicts(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL-specific test")

        Manufacturer.objects.create(
            name="Dell Inc.",
            website="https://www.dell.com",
        )

        manufacturers = [
            Manufacturer(
                name="  DELL   INC.  ",
                website="https://duplicate.example.com",
            ),
            Manufacturer(
                name="  Lenovo   Group  ",
                website="  https://www.lenovo.com  ",
            ),
        ]

        Manufacturer.objects.bulk_create(
            manufacturers,
            ignore_conflicts=True,
            )

        self.assertEqual(
            Manufacturer.objects.count(),
            2,
        )

        dell = Manufacturer.objects.get(name="Dell Inc.")

        self.assertEqual(
            dell.website,
            "https://www.dell.com",
        )

        lenovo = Manufacturer.objects.get(name="Lenovo Group")

        self.assertEqual(
            lenovo.website,
            "https://www.lenovo.com",
        )

    def test_bulk_create_ignore_conflicts_sqlite(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific test")

        Manufacturer.objects.create(
            name="Dell Inc.",
            website="https://www.dell.com",
        )

        manufacturers = [
            Manufacturer(
                name="  DELL   INC.  ",
                website="https://duplicate.example.com",
            ),
            Manufacturer(
                name="  Lenovo   Group  ",
                website="  https://www.lenovo.com  ",
            ),
        ]

        with self.assertRaisesRegex(IntegrityError, "Normalization failed"):
            Manufacturer.objects.bulk_create(
                manufacturers,
                ignore_conflicts=True,
            )

        self.assertEqual(
            Manufacturer.objects.count(),
            1,
        )

        dell = Manufacturer.objects.get(name="Dell Inc.")

        self.assertEqual(
            dell.website,
            "https://www.dell.com",
        )


class ManufacturerBulkCreateBatchSizeTest(TransactionTestCase):

    def test_bulk_create_with_batch_size(self):

        manufacturers = [
            Manufacturer(
                name=f"  Batch   Manufacturer {number}  ",
                website=f"  https://example.com/{number}  ",
            )
            for number in range(1, 6)
        ]

        created = Manufacturer.objects.bulk_create(
            manufacturers,
            batch_size=2,
        )

        self.assertEqual(len(created), 5)

        self.assertEqual(
            Manufacturer.objects.count(),
            5,
        )

        actual = list(
            Manufacturer.objects.order_by("pk").values_list(
                "name",
                "website",
            )
        )

        expected = [
            (f"Batch Manufacturer {number}", f"https://example.com/{number}")
            for number in range(1, 6)
        ]

        self.assertEqual(actual, expected)

class DeviceBulkCreateUpdateConflictsTest(TransactionTestCase):

    def test_bulk_create_updates_conflicts_and_inserts_new_devices(self):

        category = Category.objects.create(
            name="Bulk UPSERT Category",
            description="Category for UPSERT test",
        )

        Device.objects.bulk_create([
            Device(
                device_id="device-901",
                category=category,
                firmware_version="1.0.0",
                state=DeviceStatus.OFFLINE,
            ),
        ])

        Device.objects.bulk_create(
            [
                Device(
                    device_id="device-901",
                    category=category,
                    firmware_version="  2.0.0  ",
                    state=DeviceStatus.OFFLINE,
                ),
                Device(
                    device_id="device-902",
                    category=category,
                    firmware_version="  3.0.0  ",
                    state=DeviceStatus.OFFLINE,
                ),
            ],
            update_conflicts=True,
            update_fields=["firmware_version"],
            unique_fields=["device_id"],
        )

        device_901 = Device.objects.get(pk="device-901")
        device_902 = Device.objects.get(pk="device-902")

        self.assertEqual(device_901.firmware_version, "2.0.0")
        self.assertEqual(device_902.firmware_version, "3.0.0")

        self.assertEqual(
            Device.objects.count(),
            2,
        )

        self.assertEqual(device_901.device_id, "device-901")
        self.assertEqual(device_902.device_id, "device-902")

class BaseModelBulkUpdateNormalizationTest(TransactionTestCase):

    def test_bulk_update_normalizes_all_base_models(self):

        # 1. Create two independent sets of related objects.

        records = {
            Manufacturer: [],
            Category: [],
            Department: [],
            Office: [],
            Employee: [],
            Device: [],
            Assignment: [],
            FirmwareUpdate: [],
            Maintenance: [],
            DeviceHistory: [],
            EmployeeHistory: [],
        }

        for i in (1, 2):

            manufacturer = Manufacturer.objects.create(
                name=f"Initial Manufacturer {i}",
                website=f"https://initial-{i}.example.com",
            )

            category = Category.objects.create(
                name=f"Initial Category {i}",
                description=f"Initial description {i}",
            )

            department = Department.objects.create(
                code=f"INITIAL-DEPT-{i}",
                name=f"Initial Department {i}",
            )

            office = Office.objects.create(
                code=f"INITIAL-OFFICE-{i}",
                name=f"Initial Office {i}",
                address=f"Initial Address {i}",
                city="Warsaw",
                country="Poland",
            )

            employee = Employee.objects.create(
                employee_id=f"INITIAL-EMP-{i}",
                first_name=f"Initial First {i}",
                last_name=f"Initial Last {i}",
                email=f"initial-{i}@example.test",
                department=department,
                job_title="Initial Engineer",
                office=office,
            )

            # Preserve the device-NNN identifier format.
            device = Device.objects.create(
                device_id=f"device-91{i}",
                category=category,
                manufacturer=manufacturer,
                firmware_version="1.0.0",
                state=DeviceStatus.OFFLINE,
            )

            assignment = Assignment.objects.create(
                device=device,
                employee=employee,
                assigned_by=employee,
                notes=f"Initial assignment {i}",
            )

            firmware_update = FirmwareUpdate.objects.create(
                device=device,
                current_version="1.0.0",
                target_version="2.0.0",
                status=FirmwareUpdateStatus.PENDING,
                error_message="",
            )

            maintenance = Maintenance.objects.create(
                device=device,
                assigned_to=employee,
                reported_by=employee,
                maintenance_type=MaintenanceType.PREVENTIVE_MAINTENANCE,
                status=MaintenanceStatus.PENDING,
                description=f"Initial maintenance {i}",
                resolution="",
            )

            device_history = DeviceHistory.objects.create(
                device=device,
                event_type=EventType.ADD_NEW_DEVICE,
                actor=employee,
                description=f"Initial device history {i}",
                details={},
            )

            employee_history = EmployeeHistory.objects.create(
                employee=employee,
                event_type=EmployeeHistoryEventType.CREATED,
                actor=employee,
                description=f"Initial employee history {i}",
                details={},
            )

            records[Manufacturer].append(manufacturer)
            records[Category].append(category)
            records[Department].append(department)
            records[Office].append(office)
            records[Employee].append(employee)
            records[Device].append(device)
            records[Assignment].append(assignment)
            records[FirmwareUpdate].append(firmware_update)
            records[Maintenance].append(maintenance)
            records[DeviceHistory].append(device_history)
            records[EmployeeHistory].append(employee_history)

        # 2. Prepare new values for all text fields.
        #    Free-text fields contain surrounding and repeated whitespace.
        #    Choice fields retain valid canonical values.

        updates = {
            Manufacturer: [
                {
                    "name": "  Updated   Manufacturer 1  ",
                    "website": "  https://bulk-1.example.com  ",
                },
                {
                    "name": "  Updated   Manufacturer 2  ",
                    "website": "  https://bulk-2.example.com  ",
                },
            ],

            Category: [
                {
                    "name": "  Updated   Category 1  ",
                    "description": "  Updated   category   description 1  ",
                },
                {
                    "name": "  Updated   Category 2  ",
                    "description": "  Updated   category   description 2  ",
                },
            ],

            Department: [
                {
                    "code": "  UPDATED-DEPT-1  ",
                    "name": "  Updated   Department 1  ",
                },
                {
                    "code": "  UPDATED-DEPT-2  ",
                    "name": "  Updated   Department 2  ",
                },
            ],

            Office: [
                {
                    "code": "  UPDATED-OFFICE-1  ",
                    "name": "  Updated   Office 1  ",
                    "address": "  Updated   Address 1  ",
                    "city": "  Warsaw  ",
                    "country": "  Poland  ",
                },
                {
                    "code": "  UPDATED-OFFICE-2  ",
                    "name": "  Updated   Office 2  ",
                    "address": "  Updated   Address 2  ",
                    "city": "  Warsaw  ",
                    "country": "  Poland  ",
                },
            ],

            Employee: [
                {
                    "employee_id": "  UPDATED-EMP-1  ",
                    "first_name": "  Updated   First 1  ",
                    "last_name": "  Updated   Last 1  ",
                    "email": "  updated-1@example.test  ",
                    "job_title": "  Updated   Engineer 1  ",
                },
                {
                    "employee_id": "  UPDATED-EMP-2  ",
                    "first_name": "  Updated   First 2  ",
                    "last_name": "  Updated   Last 2  ",
                    "email": "  updated-2@example.test  ",
                    "job_title": "  Updated   Engineer 2  ",
                },
            ],

            Device: [
                {
                    "firmware_version": "  2.0.0  ",
                    "state": DeviceStatus.OFFLINE,
                },
                {
                    "firmware_version": "  3.0.0  ",
                    "state": DeviceStatus.OFFLINE,
                },
            ],

            Assignment: [
                {
                    "notes": "  Updated   assignment   notes 1  ",
                },
                {
                    "notes": "  Updated   assignment   notes 2  ",
                },
            ],

            FirmwareUpdate: [
                {
                    "current_version": "  1.0.0  ",
                    "target_version": "  2.0.0  ",
                    "status": FirmwareUpdateStatus.PENDING,
                    "error_message": "",
                },
                {
                    "current_version": "  2.0.0  ",
                    "target_version": "  3.0.0  ",
                    "status": FirmwareUpdateStatus.PENDING,
                    "error_message": "",
                },
            ],

            Maintenance: [
                {
                    "maintenance_type": MaintenanceType.PREVENTIVE_MAINTENANCE,
                    "status": MaintenanceStatus.PENDING,
                    "description": "  Updated   maintenance   description 1  ",
                    "resolution": "",
                },
                {
                    "maintenance_type": MaintenanceType.PREVENTIVE_MAINTENANCE,
                    "status": MaintenanceStatus.PENDING,
                    "description": "  Updated   maintenance   description 2  ",
                    "resolution": "",
                },
            ],

            DeviceHistory: [
                {
                    "event_type": EventType.ADD_NEW_DEVICE,
                    "description": "  Updated   device   history 1  ",
                },
                {
                    "event_type": EventType.ADD_NEW_DEVICE,
                    "description": "  Updated   device   history 2  ",
                },
            ],

            EmployeeHistory: [
                {
                    "event_type": EmployeeHistoryEventType.CREATED,
                    "description": "  Updated   employee   history 1  ",
                },
                {
                    "event_type": EmployeeHistoryEventType.CREATED,
                    "description": "  Updated   employee   history 2  ",
                },
            ],
        }

        # 3. Expected normalized values.

        expected = {
            Manufacturer: [
                {
                    "name": "Updated Manufacturer 1",
                    "website": "https://bulk-1.example.com",
                },
                {
                    "name": "Updated Manufacturer 2",
                    "website": "https://bulk-2.example.com",
                },
            ],

            Category: [
                {
                    "name": "Updated Category 1",
                    "description": "Updated category description 1",
                },
                {
                    "name": "Updated Category 2",
                    "description": "Updated category description 2",
                },
            ],

            Department: [
                {
                    "code": "UPDATED-DEPT-1",
                    "name": "Updated Department 1",
                },
                {
                    "code": "UPDATED-DEPT-2",
                    "name": "Updated Department 2",
                },
            ],

            Office: [
                {
                    "code": "UPDATED-OFFICE-1",
                    "name": "Updated Office 1",
                    "address": "Updated Address 1",
                    "city": "Warsaw",
                    "country": "Poland",
                },
                {
                    "code": "UPDATED-OFFICE-2",
                    "name": "Updated Office 2",
                    "address": "Updated Address 2",
                    "city": "Warsaw",
                    "country": "Poland",
                },
            ],

            Employee: [
                {
                    "employee_id": "UPDATED-EMP-1",
                    "first_name": "Updated First 1",
                    "last_name": "Updated Last 1",
                    "email": "updated-1@example.test",
                    "job_title": "Updated Engineer 1",
                },
                {
                    "employee_id": "UPDATED-EMP-2",
                    "first_name": "Updated First 2",
                    "last_name": "Updated Last 2",
                    "email": "updated-2@example.test",
                    "job_title": "Updated Engineer 2",
                },
            ],

            Device: [
                {
                    "firmware_version": "2.0.0",
                    "state": DeviceStatus.OFFLINE,
                },
                {
                    "firmware_version": "3.0.0",
                    "state": DeviceStatus.OFFLINE,
                },
            ],

            Assignment: [
                {"notes": "Updated assignment notes 1"},
                {"notes": "Updated assignment notes 2"},
            ],

            FirmwareUpdate: [
                {
                    "current_version": "1.0.0",
                    "target_version": "2.0.0",
                    "status": FirmwareUpdateStatus.PENDING,
                    "error_message": "",
                },
                {
                    "current_version": "2.0.0",
                    "target_version": "3.0.0",
                    "status": FirmwareUpdateStatus.PENDING,
                    "error_message": "",
                },
            ],

            Maintenance: [
                {
                    "maintenance_type": MaintenanceType.PREVENTIVE_MAINTENANCE,
                    "status": MaintenanceStatus.PENDING,
                    "description": "Updated maintenance description 1",
                    "resolution": "",
                },
                {
                    "maintenance_type": MaintenanceType.PREVENTIVE_MAINTENANCE,
                    "status": MaintenanceStatus.PENDING,
                    "description": "Updated maintenance description 2",
                    "resolution": "",
                },
            ],

            DeviceHistory: [
                {
                    "event_type": EventType.ADD_NEW_DEVICE,
                    "description": "Updated device history 1",
                },
                {
                    "event_type": EventType.ADD_NEW_DEVICE,
                    "description": "Updated device history 2",
                },
            ],

            EmployeeHistory: [
                {
                    "event_type": EmployeeHistoryEventType.CREATED,
                    "description": "Updated employee history 1",
                },
                {
                    "event_type": EmployeeHistoryEventType.CREATED,
                    "description": "Updated employee history 2",
                },
            ],
        }

        # 4. Execute bulk_update() for every model.

        total_fields = 0

        for model, objects in records.items():

            with self.subTest(model=model.__name__):

                model_updates = updates[model]

                for instance, values in zip(objects, model_updates):
                    for field_name, value in values.items():
                        setattr(instance, field_name, value)

                update_fields = list(model_updates[0])

                updated_count = model.objects.bulk_update(
                    objects,
                    update_fields,
                )

                self.assertEqual(updated_count, 2)

                # 5. Read the actual values from the database.

                for index, instance in enumerate(objects):

                    instance.refresh_from_db()

                    with self.subTest(
                        model=model.__name__,
                        instance=index,
                    ):

                        for field_name, expected_value in expected[model][index].items():

                            with self.subTest(field=field_name):

                                self.assertEqual(
                                    getattr(instance, field_name),
                                    expected_value,
                                )

                            total_fields += 1

        # Device.device_id is a primary key and cannot be bulk_updated.
        self.assertEqual(total_fields, 62)

        self.assertEqual(
            [obj.device_id for obj in records[Device]],
            ["device-911", "device-912"],
        )

class QuerySetUpdateMultipleRecordsNormalizationTest(TransactionTestCase):

    def test_queryset_update_normalizes_multiple_records(self):

        records = {
            Manufacturer: [],
            Category: [],
            Department: [],
            Office: [],
            Employee: [],
            Device: [],
            Assignment: [],
            FirmwareUpdate: [],
            Maintenance: [],
            DeviceHistory: [],
            EmployeeHistory: [],
        }

        for i in (1, 2):

            manufacturer = Manufacturer.objects.create(
                name=f"Multi Manufacturer {i}",
                website=f"https://initial-{i}.example.com",
            )

            category = Category.objects.create(
                name=f"Multi Category {i}",
                description=f"Initial category {i}",
            )

            department = Department.objects.create(
                code=f"MULTI-DEPT-{i}",
                name=f"Initial Department {i}",
            )

            office = Office.objects.create(
                code=f"MULTI-OFFICE-{i}",
                name=f"Initial Office {i}",
                address=f"Initial Address {i}",
                city="Warsaw",
                country="Poland",
            )

            employee = Employee.objects.create(
                employee_id=f"MULTI-EMP-{i}",
                first_name=f"First {i}",
                last_name=f"Last {i}",
                email=f"multi-{i}@example.test",
                department=department,
                job_title="Initial Engineer",
                office=office,
            )

            device = Device.objects.create(
                device_id=f"device-92{i}",
                category=category,
                manufacturer=manufacturer,
                firmware_version="1.0.0",
                state=DeviceStatus.OFFLINE,
            )

            assignment = Assignment.objects.create(
                device=device,
                employee=employee,
                assigned_by=employee,
                notes=f"Initial notes {i}",
            )

            firmware_update = FirmwareUpdate.objects.create(
                device=device,
                current_version="1.0.0",
                target_version="2.0.0",
                status=FirmwareUpdateStatus.PENDING,
                error_message="",
            )

            maintenance = Maintenance.objects.create(
                device=device,
                assigned_to=employee,
                reported_by=employee,
                maintenance_type=MaintenanceType.PREVENTIVE_MAINTENANCE,
                status=MaintenanceStatus.PENDING,
                description=f"Initial maintenance {i}",
                resolution="",
            )

            device_history = DeviceHistory.objects.create(
                device=device,
                event_type=EventType.ADD_NEW_DEVICE,
                actor=employee,
                description=f"Initial device history {i}",
                details={},
            )

            employee_history = EmployeeHistory.objects.create(
                employee=employee,
                event_type=EmployeeHistoryEventType.CREATED,
                actor=employee,
                description=f"Initial employee history {i}",
                details={},
            )

            records[Manufacturer].append(manufacturer)
            records[Category].append(category)
            records[Department].append(department)
            records[Office].append(office)
            records[Employee].append(employee)
            records[Device].append(device)
            records[Assignment].append(assignment)
            records[FirmwareUpdate].append(firmware_update)
            records[Maintenance].append(maintenance)
            records[DeviceHistory].append(device_history)
            records[EmployeeHistory].append(employee_history)

        updates = {
            Manufacturer: {
                "website": [
                    ("  https://updated-1.example.com  ",
                     "https://updated-1.example.com"),
                    ("  https://updated-2.example.com  ",
                     "https://updated-2.example.com"),
                ],
            },

            Category: {
                "name": [
                    ("  Updated   Category 1  ", "Updated Category 1"),
                    ("  Updated   Category 2  ", "Updated Category 2"),
                ],
            },

            Department: {
                "name": [
                    ("  Updated   Department 1  ", "Updated Department 1"),
                    ("  Updated   Department 2  ", "Updated Department 2"),
                ],
            },

            Office: {
                "address": [
                    ("  Updated   Address 1  ", "Updated Address 1"),
                    ("  Updated   Address 2  ", "Updated Address 2"),
                ],
            },

            Employee: {
                "job_title": [
                    ("  Updated   Engineer 1  ", "Updated Engineer 1"),
                    ("  Updated   Engineer 2  ", "Updated Engineer 2"),
                ],
            },

            Device: {
                "firmware_version": [
                    ("  2.0.0  ", "2.0.0"),
                    ("  3.0.0  ", "3.0.0"),
                ],
            },

            Assignment: {
                "notes": [
                    ("  Updated   Assignment 1  ", "Updated Assignment 1"),
                    ("  Updated   Assignment 2  ", "Updated Assignment 2"),
                ],
            },

            FirmwareUpdate: {
                "current_version": [
                    ("  1.1.0  ", "1.1.0"),
                    ("  1.2.0  ", "1.2.0"),
                ],
            },

            Maintenance: {
                "description": [
                    ("  Updated   Maintenance 1  ", "Updated Maintenance 1"),
                    ("  Updated   Maintenance 2  ", "Updated Maintenance 2"),
                ],
            },

            DeviceHistory: {
                "description": [
                    ("  Updated   Device History 1  ", "Updated Device History 1"),
                    ("  Updated   Device History 2  ", "Updated Device History 2"),
                ],
            },

            EmployeeHistory: {
                "description": [
                    ("  Updated   Employee History 1  ", "Updated Employee History 1"),
                    ("  Updated   Employee History 2  ", "Updated Employee History 2"),
                ],
            },
        }

        total_fields = 0

        for model, objects in records.items():

            with self.subTest(model=model.__name__):

                model_updates = updates[model]

                for field_name, values in model_updates.items():

                    raw_values = [
                        raw_value
                        for raw_value, expected_value in values
                    ]

                    expected_values = {
                        obj.pk: expected_value
                        for obj, (raw_value, expected_value)
                        in zip(objects, values)
                    }

                    updated_count = model.objects.filter(
                        pk__in=[obj.pk for obj in objects]
                    ).update(
                        **{
                            field_name: Case(
                                *[
                                    When(
                                        pk=obj.pk,
                                        then=Value(raw_value),
                                    )
                                    for obj, raw_value in zip(
                                        objects,
                                        raw_values,
                                    )
                                ],
                                output_field=CharField(),
                            )
                        }
                    )

                    self.assertEqual(updated_count, 2)

                    actual_values = dict(
                        model.objects.filter(
                            pk__in=[obj.pk for obj in objects]
                        ).values_list(
                            "pk",
                            field_name,
                        )
                    )

                    self.assertEqual(
                        actual_values,
                        expected_values,
                    )

                    total_fields += 1

        self.assertEqual(total_fields, 11)

class QuerySetUpdateCrossFieldNormalizationTest(TestCase):

    def test_queryset_update_uses_f_from_another_text_field(self):

        manufacturer = Manufacturer.objects.create(
            name="Dell Inc.",
            website="https://initial.example.com",
        )

        updated_count = Manufacturer.objects.filter(
            pk=manufacturer.pk,
        ).update(
            website=F("name"),
        )

        self.assertEqual(updated_count, 1)

        manufacturer.refresh_from_db()

        self.assertEqual(manufacturer.name, "Dell Inc.")
        self.assertEqual(manufacturer.website, "Dell Inc.")


class QuerySetUpdateCrossFieldNormalizationTest(TestCase):

    def test_queryset_update_normalizes_values_from_other_text_fields(self):

        manufacturer = Manufacturer.objects.create(
            name="Dell Inc.",
            website="https://initial.example.com",
        )

        category = Category.objects.create(
            name="Computers",
            description="Initial description",
        )

        department = Department.objects.create(
            code="IT",
            name="Initial department",
        )

        office = Office.objects.create(
            code="WAR",
            name="Initial office",
            address="Initial address",
            city="Warsaw",
            country="Poland",
        )

        employee = Employee.objects.create(
            employee_id="EMP-CROSS-001",
            first_name="Andrzej",
            last_name="Test",
            email="cross@example.test",
            department=department,
            job_title="Initial engineer",
            office=office,
        )

        device = Device.objects.create(
            device_id="device-931",
            firmware_version="1.0.0",
            state=DeviceStatus.OFFLINE,
            category=category,
            manufacturer=manufacturer,
        )

        assignment = Assignment.objects.create(
            device=device,
            employee=employee,
            assigned_by=employee,
            notes="Initial notes",
        )
        now = t_zone.now()
        firmware_update = FirmwareUpdate.objects.create(
            device=device,
            current_version="1.0.0",
            target_version="2.0.0",
            status=FirmwareUpdateStatus.FAILED,
            error_message="Initial error",
            started_at=now,
            completed_at=now,
        )

        maintenance = Maintenance.objects.create(
            device=device,
            assigned_to=employee,
            reported_by=employee,
            maintenance_type=MaintenanceType.PREVENTIVE_MAINTENANCE,
            status=MaintenanceStatus.COMPLETED,
            description="Initial description",
            started_at=now,
            completed_at=now,
            resolution="Initial resolution",

        )

        device_history = DeviceHistory.objects.create(
            device=device,
            event_type=EventType.ADD_NEW_DEVICE,
            actor=employee,
            description="Initial description",
            details={},
        )

        employee_history = EmployeeHistory.objects.create(
            employee=employee,
            event_type=EmployeeHistoryEventType.CREATED,
            actor=employee,
            description="Initial description",
            details={},
        )

        test_cases = [
            (manufacturer, "website", "name", "Dell Inc."),
            (category, "description", "name", "Computers"),
            (department, "name", "code", "IT"),
            (office, "address", "name", "Initial office"),
            (employee, "job_title", "first_name", "Andrzej"),
            (device, "firmware_version", "device_id", "device-931"),
            (firmware_update, "error_message", "current_version", "1.0.0"),
            (maintenance, "resolution", "description", "Initial description"),
            (device_history, "description", "event_type", EventType.ADD_NEW_DEVICE),
            (employee_history, "description", "event_type", EmployeeHistoryEventType.CREATED),
        ]

        total_fields = 0

        for obj, target_field, source_field, expected_value in test_cases:

            with self.subTest(model=obj.__class__.__name__):

                updated_count = obj.__class__.objects.filter(
                    pk=obj.pk,
                ).update(
                    **{
                        target_field: F(source_field),
                    }
                )

                self.assertEqual(updated_count, 1)

                obj.refresh_from_db()

                self.assertEqual(
                    getattr(obj, target_field),
                    expected_value,
                )

                self.assertEqual(
                    getattr(obj, source_field),
                    expected_value,
                )

                total_fields += 1

        self.assertEqual(total_fields, 10)




import re
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import TestCase

from inventory.models import Office
from tests.factory_boy_factories import OfficeFactory as OfficeFactoryBoy


class TestOfficeFactoryBoy(TestCase):

    def setUp(self):
        self.factory = OfficeFactoryBoy

    # Basic creation

    def test_create_office(self):
        office = self.factory.create()

        self.assertIsInstance(office, Office)
        self.assertIsNotNone(office.pk)
        self.assertEqual(office.code, "OFFICE-1")
        self.assertEqual(office.name, "Office 1")
        self.assertEqual(office.address, "Test address 1")
        self.assertEqual(office.city, "Warsaw")
        self.assertEqual(office.country, "Poland")
        self.assertTrue(office.is_active)

    def test_create_office_with_custom_data(self):
        office = self.factory.create(
            code="HQ-WARSAW",
            name="Head Office",
            address="Main Street 1",
            city="Warsaw",
            country="Poland",
            is_active=False,
        )

        self.assertEqual(office.code, "HQ-WARSAW")
        self.assertEqual(office.name, "Head Office")
        self.assertEqual(office.address, "Main Street 1")
        self.assertEqual(office.city, "Warsaw")
        self.assertEqual(office.country, "Poland")
        self.assertFalse(office.is_active)

    def test_create_office_with_custom_code(self):
        office = self.factory.create(code="HQ")

        self.assertEqual(office.code, "HQ")
        self.assertEqual(office.name, "Office HQ")

    def test_create_office_with_custom_name(self):
        office = self.factory.create(name="Head Office")

        self.assertEqual(office.code, "OFFICE-1")
        self.assertEqual(office.name, "Head Office")

    def test_create_office_with_custom_address(self):
        office = self.factory.create(address="Main Street 1")

        self.assertEqual(office.address, "Main Street 1")

    def test_create_office_with_custom_city(self):
        office = self.factory.create(city="Krakow")

        self.assertEqual(office.city, "Krakow")

    def test_create_office_with_custom_country(self):
        office = self.factory.create(country="Germany")

        self.assertEqual(office.country, "Germany")

    def test_create_office_with_false_is_active(self):
        office = self.factory.create(is_active=False)

        self.assertFalse(office.is_active)

    def test_create_office_with_true_is_active(self):
        office = self.factory.create(is_active=True)

        self.assertTrue(office.is_active)

    # Invalid code values

    def test_invalid_code_generates_default_code(self):
        invalid_values = [
            None, "", " ", "\t", "\n",
            123, 1.5, [], {}, False,
        ]

        for value in invalid_values:
            with self.subTest(code=value):
                office = self.factory.create(code=value)

                self.assertRegex(
                    office.code,
                    r"^OFFICE-[0-9]+$",
                )

    def test_missing_code_generates_default_code(self):
        office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-1")

    def test_code_with_maximum_length(self):
        code = "A" * 20

        office = self.factory.create(code=code)

        self.assertEqual(office.code, code)

    def test_code_exceeding_maximum_length_generates_default(self):
        invalid_codes = [
            "A" * 21,
            "A" * 50,
            "A" * 100,
        ]

        for code in invalid_codes:
            with self.subTest(code_length=len(code)):
                office = self.factory.create(code=code)

                self.assertRegex(
                    office.code,
                    r"^OFFICE-[0-9]+$",
                )

    # Generated code numbering

    def test_generated_code_starts_at_one(self):
        office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-1")

    def test_generated_code_increments(self):
        first = self.factory.create()
        second = self.factory.create()

        self.assertEqual(first.code, "OFFICE-1")
        self.assertEqual(second.code, "OFFICE-2")

    def test_generated_code_uses_next_available_number(self):
        Office.objects.create(
            code="OFFICE-1",
            name="Existing office",
            address="Address 1",
            city="Warsaw",
            country="Poland",
        )
        Office.objects.create(
            code="OFFICE-2",
            name="Existing office 2",
            address="Address 2",
            city="Warsaw",
            country="Poland",
        )

        office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-3")

    def test_explicit_free_generated_code_is_preserved(self):
        office = self.factory.create(code="OFFICE-15")

        self.assertEqual(office.code, "OFFICE-15")

    def test_explicit_generated_code_updates_counter(self):
        self.factory.create(code="OFFICE-15")

        office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-16")

    def test_conflicting_generated_code_gets_next_number(self):
        Office.objects.create(
            code="OFFICE-5",
            name="Existing office",
            address="Address",
            city="Warsaw",
            country="Poland",
        )

        office = self.factory.create(code="OFFICE-5")

        self.assertEqual(office.code, "OFFICE-6")

    def test_generated_code_skips_existing_numbers(self):
        Office.objects.create(
            code="OFFICE-1",
            name="Existing 1",
            address="Address 1",
            city="Warsaw",
            country="Poland",
        )
        Office.objects.create(
            code="OFFICE-3",
            name="Existing 3",
            address="Address 3",
            city="Warsaw",
            country="Poland",
        )

        office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-4")

    def test_generated_code_after_prepopulated_database(self):
        Office.objects.create(
            code="OFFICE-50",
            name="Existing office",
            address="Address",
            city="Warsaw",
            country="Poland",
        )

        office = self.factory.create()

        self.assertEqual(office.code, "OFFICE-51")

    # Code uniqueness

    def test_duplicate_custom_code_generates_new_code(self):
        self.factory.create(code="BRANCH-01")

        office = self.factory.create(code="BRANCH-01")

        self.assertRegex(office.code, r"^OFFICE-[0-9]+$")
        self.assertNotEqual(office.code, "BRANCH-01")

    def test_code_uniqueness_is_case_insensitive(self):
        self.factory.create(code="Laptop")

        office = self.factory.create(code="laptop")

        self.assertRegex(office.code, r"^OFFICE-[0-9]+$")

    def test_case_and_whitespace_code_collisions(self):
        cases = [
            ("Laptop", "laptop"),
            ("Laptop", " LAPTOP "),
            (" LAPTOP ", "Laptop"),
            ("Android", " android "),
        ]

        for existing_code, new_code in cases:
            with self.subTest(
                existing_code=existing_code,
                new_code=new_code,
            ):
                Office.objects.all().delete()

                Office.objects.create(
                    code=existing_code,
                    name="Existing office",
                    address="Address",
                    city="Warsaw",
                    country="Poland",
                )

                office = self.factory.create(code=new_code)

                self.assertRegex(
                    office.code,
                    r"^OFFICE-[0-9]+$",
                )

    def test_generated_code_is_unique(self):
        offices = self.factory.create_batch(20)

        codes = [office.code for office in offices]

        self.assertEqual(len(codes), len(set(codes)))

    def test_repeated_creation_generates_unique_codes(self):
        offices = [
            self.factory.create()
            for _ in range(20)
        ]

        codes = [office.code for office in offices]

        self.assertEqual(len(codes), len(set(codes)))

    # Name validation

    def test_missing_name_uses_default_name(self):
        office = self.factory.create()

        self.assertEqual(office.name, "Office 1")

    def test_name_none_uses_code_based_name(self):
        office = self.factory.create(name=None)

        self.assertEqual(
            office.name,
            f"Office {office.code}",
        )

    def test_invalid_name_uses_code_based_name(self):
        invalid_values = [
            "", " ", "\t", "\n",
            123, 1.5, [], {}, False,
        ]

        for value in invalid_values:
            with self.subTest(name=value):
                office = self.factory.create(name=value)

                self.assertEqual(
                    office.name,
                    f"Office {office.code}",
                )

    def test_name_with_maximum_length(self):
        name = "N" * 100

        office = self.factory.create(name=name)

        self.assertEqual(office.name, name)

    def test_name_exceeding_maximum_length_uses_default(self):
        for length in (101, 150, 200):
            with self.subTest(length=length):
                office = self.factory.create(name="N" * length)

                self.assertEqual(
                    office.name,
                    f"Office {office.code}",
                )

    def test_invalid_name_with_custom_code(self):
        office = self.factory.create(
            code="HQ",
            name=None,
        )

        self.assertEqual(office.code, "HQ")
        self.assertEqual(office.name, "Office HQ")

    # Address validation

    def test_missing_address_uses_default_address(self):
        office = self.factory.create()

        self.assertEqual(office.address, "Test address 1")

    def test_address_none_uses_code_based_address(self):
        office = self.factory.create(address=None)

        self.assertEqual(
            office.address,
            f"Test address {office.code}",
        )

    def test_invalid_address_uses_code_based_address(self):
        invalid_values = [
            "", " ", "\t", "\n",
            123, [], {}, False,
        ]

        for value in invalid_values:
            with self.subTest(address=value):
                office = self.factory.create(address=value)

                self.assertEqual(
                    office.address,
                    f"Test address {office.code}",
                )

    def test_address_with_maximum_length(self):
        address = "A" * 255

        office = self.factory.create(address=address)

        self.assertEqual(office.address, address)

    def test_address_exceeding_maximum_length_uses_default(self):
        for length in (256, 300, 500):
            with self.subTest(length=length):
                office = self.factory.create(address="A" * length)

                self.assertEqual(
                    office.address,
                    f"Test address {office.code}",
                )

    # City validation

    def test_missing_city_uses_default_city(self):
        office = self.factory.create()

        self.assertEqual(office.city, "Warsaw")

    def test_city_none_uses_default_city(self):
        office = self.factory.create(city=None)

        self.assertEqual(office.city, "Warsaw")

    def test_invalid_city_uses_default_city(self):
        invalid_values = [
            "", " ", "\t", "\n",
            123, [], {}, False,
        ]

        for value in invalid_values:
            with self.subTest(city=value):
                office = self.factory.create(city=value)

                self.assertEqual(office.city, "Warsaw")

    def test_city_with_maximum_length(self):
        city = "C" * 100

        office = self.factory.create(city=city)

        self.assertEqual(office.city, city)

    def test_city_exceeding_maximum_length_uses_default(self):
        for length in (101, 150, 200):
            with self.subTest(length=length):
                office = self.factory.create(city="C" * length)

                self.assertEqual(office.city, "Warsaw")

    # Country validation

    def test_missing_country_uses_default_country(self):
        office = self.factory.create()

        self.assertEqual(office.country, "Poland")

    def test_country_none_uses_default_country(self):
        office = self.factory.create(country=None)

        self.assertEqual(office.country, "Poland")

    def test_invalid_country_uses_default_country(self):
        invalid_values = [
            "", " ", "\t", "\n",
            123, [], {}, False,
        ]

        for value in invalid_values:
            with self.subTest(country=value):
                office = self.factory.create(country=value)

                self.assertEqual(office.country, "Poland")

    def test_country_with_maximum_length(self):
        country = "P" * 100

        office = self.factory.create(country=country)

        self.assertEqual(office.country, country)

    def test_country_exceeding_maximum_length_uses_default(self):
        for length in (101, 150, 200):
            with self.subTest(length=length):
                office = self.factory.create(country="P" * length)

                self.assertEqual(office.country, "Poland")

    # is_active validation

    def test_invalid_is_active_uses_true(self):
        invalid_values = [
            None, 0, 1, "", "True", "False", [], {},
        ]

        for value in invalid_values:
            with self.subTest(is_active=value):
                office = self.factory.create(is_active=value)

                self.assertTrue(office.is_active)

    def test_false_is_active_is_preserved(self):
        office = self.factory.create(is_active=False)

        self.assertFalse(office.is_active)

    def test_true_is_active_is_preserved(self):
        office = self.factory.create(is_active=True)

        self.assertTrue(office.is_active)

    # Batch creation

    def test_create_batch(self):
        for size in (1, 2, 5, 10, 25):
            with self.subTest(size=size):
                Office.objects.all().delete()

                offices = self.factory.create_batch(size)

                self.assertEqual(len(offices), size)
                self.assertTrue(
                    all(isinstance(office, Office) for office in offices)
                )
                self.assertTrue(
                    all(office.pk is not None for office in offices)
                )

                codes = [office.code for office in offices]

                self.assertEqual(len(codes), len(set(codes)))

    def test_create_batch_with_custom_fields(self):
        offices = self.factory.create_batch(
            3,
            is_active=False,
            city="Gdansk",
            country="Poland",
        )

        self.assertEqual(len(offices), 3)
        self.assertTrue(
            all(not office.is_active for office in offices)
        )
        self.assertTrue(
            all(office.city == "Gdansk" for office in offices)
        )

    def test_create_batch_preserves_database_records(self):
        existing = self.factory.create()

        created = self.factory.create_batch(5)

        self.assertEqual(Office.objects.count(), 6)
        self.assertTrue(
            Office.objects.filter(pk=existing.pk).exists()
        )
        self.assertEqual(len(created), 5)

    # Database constraints

    def test_database_rejects_duplicate_code(self):
        Office.objects.create(
            code="Laptop",
            name="First",
            address="Address 1",
            city="Warsaw",
            country="Poland",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Office.objects.create(
                    code="laptop",
                    name="Second",
                    address="Address 2",
                    city="Warsaw",
                    country="Poland",
                )

    def test_database_rejects_empty_code(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Office.objects.create(
                    code="",
                    name="Office",
                    address="Address",
                    city="Warsaw",
                    country="Poland",
                )

    def test_database_rejects_empty_name(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Office.objects.create(
                    code="VALID-1",
                    name="",
                    address="Address",
                    city="Warsaw",
                    country="Poland",
                )

    def test_database_rejects_empty_address(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Office.objects.create(
                    code="VALID-2",
                    name="Office",
                    address="",
                    city="Warsaw",
                    country="Poland",
                )

    def test_database_rejects_empty_city(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Office.objects.create(
                    code="VALID-3",
                    name="Office",
                    address="Address",
                    city="",
                    country="Poland",
                )

    def test_database_rejects_empty_country(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Office.objects.create(
                    code="VALID-4",
                    name="Office",
                    address="Address",
                    city="Warsaw",
                    country="",
                )

    # Retry behavior

    def test_factory_retries_after_integrity_error(self):
        original_create = Office.objects.create
        calls = 0

        def create_with_one_failure(*args, **kwargs):
            nonlocal calls
            calls += 1

            if calls == 1:
                raise IntegrityError("Simulated integrity error")

            return original_create(*args, **kwargs)

        with patch.object(
            Office.objects,
            "create",
            side_effect=create_with_one_failure,
        ):
            office = self.factory.create(
                code="CUSTOM",
                name="Custom office",
                address="Custom address",
                city="Warsaw",
                country="Poland",
            )

        self.assertEqual(calls, 2)
        self.assertEqual(office.code, "CUSTOM")
        self.assertEqual(office.name, "Custom office")

    def test_factory_recomputes_data_after_integrity_error(self):
        original_prepare = self.factory._prepare_office_data
        calls = 0

        def prepare_with_competing_insert(
            model_class,
            *args,
            **kwargs,
        ):
            nonlocal calls
            calls += 1

            prepared = original_prepare(
                model_class,
                *args,
                **kwargs,
            )

            if calls == 1:
                model_class.objects.create(
                    code=prepared["code"],
                    name="Competing office",
                    address="Competing address",
                    city="Warsaw",
                    country="Poland",
                )

            return prepared

        with patch.object(
            self.factory,
            "_prepare_office_data",
            side_effect=prepare_with_competing_insert,
        ):
            office = self.factory.create(code="OFFICE-1")

        self.assertGreaterEqual(calls, 2)
        self.assertNotEqual(office.code, "OFFICE-1")
        self.assertTrue(
            Office.objects.filter(code="OFFICE-1").exists()
        )

    # Database persistence

    def test_created_office_is_saved(self):
        office = self.factory.create()

        self.assertTrue(
            Office.objects.filter(pk=office.pk).exists()
        )

    def test_created_office_can_be_reloaded(self):
        office = self.factory.create(
            code="RELOAD",
            name="Reload test",
            address="Reload address",
            city="Warsaw",
            country="Poland",
            is_active=False,
        )

        reloaded = Office.objects.get(pk=office.pk)

        self.assertEqual(reloaded.code, "RELOAD")
        self.assertEqual(reloaded.name, "Reload test")
        self.assertEqual(reloaded.address, "Reload address")
        self.assertEqual(reloaded.city, "Warsaw")
        self.assertEqual(reloaded.country, "Poland")
        self.assertFalse(reloaded.is_active)

    def test_factory_creates_expected_number_of_records(self):
        self.factory.create_batch(10)

        self.assertEqual(Office.objects.count(), 10)

    def test_custom_fields_are_preserved(self):
        values = {
            "code": "CUSTOM-1",
            "name": "Custom Office",
            "address": "Custom Address",
            "city": "Gdansk",
            "country": "Poland",
            "is_active": False,
        }

        office = self.factory.create(**values)

        for field, expected in values.items():
            with self.subTest(field=field):
                self.assertEqual(
                    getattr(office, field),
                    expected,
                )

    def test_create_batch_zero_raises_error(self):
        with self.assertRaises((ValueError, AssertionError)):
            OfficeFactoryBoy.create_batch(0)
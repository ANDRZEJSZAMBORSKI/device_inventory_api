
import re
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import TestCase

from inventory.models import Manufacturer
from tests.factory_boy_factories import ManufacturerFactory


class TestManufacturerFactoryBoy(TestCase):

    # --------------------------------------------------
    # Basic creation
    # --------------------------------------------------

    def test_create_default(self):
        manufacturer = ManufacturerFactory.create()

        self.assertIsInstance(manufacturer, Manufacturer)
        self.assertTrue(manufacturer.name)
        self.assertEqual(manufacturer.website, "")

    def test_create_custom_name(self):
        manufacturer = ManufacturerFactory.create(name="Lenovo")

        self.assertEqual(manufacturer.name, "Lenovo")

    def test_create_custom_website(self):
        manufacturer = ManufacturerFactory.create(
            name="Lenovo",
            website="https://www.lenovo.com",
        )

        self.assertEqual(
            manufacturer.website,
            "https://www.lenovo.com",
        )

    # --------------------------------------------------
    # Invalid or missing names
    # --------------------------------------------------

    def test_create_with_invalid_names(self):
        invalid_names = [
            None,
            "",
            " ",
            "     ",
            123,
            12.5,
            [],
            {},
            True,
        ]

        for value in invalid_names:
            with self.subTest(value=value):
                manufacturer = ManufacturerFactory.create(name=value)

                self.assertTrue(manufacturer.name)
                self.assertRegex(
                    manufacturer.name,
                    r"^Manufacturer [0-9]+$",
                )

    def test_create_without_name(self):
        manufacturer = ManufacturerFactory.create()

        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )

    # --------------------------------------------------
    # Website handling
    # --------------------------------------------------

    def test_invalid_websites_are_replaced_with_empty_string(self):
        invalid_websites = [
            None,
            123,
            12.5,
            [],
            {},
            True,
        ]

        for value in invalid_websites:
            with self.subTest(value=value):
                manufacturer = ManufacturerFactory.create(
                    website=value,
                )

                self.assertEqual(manufacturer.website, "")

    def test_valid_website_is_preserved(self):
        website = "https://example.com"

        manufacturer = ManufacturerFactory.create(
            name="Lenovo",
            website=website,
        )

        self.assertEqual(manufacturer.website, website)

    # --------------------------------------------------
    # Name uniqueness
    # --------------------------------------------------

    def test_unique_custom_name_is_preserved(self):
        manufacturer = ManufacturerFactory.create(name="Lenovo")

        self.assertEqual(manufacturer.name, "Lenovo")

    def test_existing_name_generates_new_name(self):
        Manufacturer.objects.create(name="Lenovo")

        manufacturer = ManufacturerFactory.create(name="Lenovo")

        self.assertNotEqual(manufacturer.name, "Lenovo")
        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )

    def test_case_insensitive_collision_generates_new_name(self):
        Manufacturer.objects.create(name="Lenovo")

        manufacturer = ManufacturerFactory.create(name="LENOVO")

        self.assertNotEqual(manufacturer.name.lower(), "lenovo")
        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )

    def test_trimmed_name_collision_generates_new_name(self):
        Manufacturer.objects.create(name="Lenovo")

        manufacturer = ManufacturerFactory.create(name=" Lenovo ")

        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )

    # --------------------------------------------------
    # Generated name numbering
    # --------------------------------------------------

    def test_generated_name_starts_from_one(self):
        manufacturer = ManufacturerFactory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 1")

    def test_generated_name_uses_next_available_number(self):
        Manufacturer.objects.create(name="Manufacturer 1")
        Manufacturer.objects.create(name="Manufacturer 2")
        Manufacturer.objects.create(name="Manufacturer 3")

        manufacturer = ManufacturerFactory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 4")

    def test_free_explicit_manufacturer_number_is_preserved(self):
        manufacturer = ManufacturerFactory.create(
            name="Manufacturer 15",
        )

        self.assertEqual(manufacturer.name, "Manufacturer 15")

    def test_conflicting_explicit_number_uses_next_number(self):
        Manufacturer.objects.create(name="Manufacturer 15")

        manufacturer = ManufacturerFactory.create(
            name="Manufacturer 15",
        )

        self.assertEqual(manufacturer.name, "Manufacturer 16")

    def test_numbering_skips_existing_names(self):
        Manufacturer.objects.create(name="Manufacturer 1")
        Manufacturer.objects.create(name="Manufacturer 2")
        Manufacturer.objects.create(name="Manufacturer 4")

        manufacturer = ManufacturerFactory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 5")

    # --------------------------------------------------
    # Batch creation
    # --------------------------------------------------

    def test_create_batch(self):
        manufacturers = ManufacturerFactory.create_batch(10)

        self.assertEqual(len(manufacturers), 10)

        names = [item.name for item in manufacturers]

        self.assertEqual(len(names), len(set(names)))

        for manufacturer in manufacturers:
            self.assertIsInstance(manufacturer, Manufacturer)

    def test_multiple_individual_creations_have_unique_names(self):
        manufacturers = [
            ManufacturerFactory.create()
            for _ in range(20)
        ]

        names = [item.name for item in manufacturers]

        self.assertEqual(len(names), len(set(names)))

    # --------------------------------------------------
    # Database uniqueness constraint
    # --------------------------------------------------

    def test_database_rejects_case_insensitive_duplicate(self):
        Manufacturer.objects.create(name="Lenovo")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Manufacturer.objects.bulk_create([
                    Manufacturer(name="LENOVO"),
                ])

    def test_database_rejects_trimmed_duplicate(self):
        Manufacturer.objects.create(name="Lenovo")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Manufacturer.objects.bulk_create([
                    Manufacturer(name=" Lenovo "),
                ])

    # --------------------------------------------------
    # IntegrityError retry
    # --------------------------------------------------

    def test_factory_retries_after_name_collision(self):
        original_prepare = (
            ManufacturerFactory._prepare_manufacturer_data
        )

        calls = 0

        def prepare_with_competing_insert(
            cls,
            model_class,
            *args,
            **kwargs,
        ):
            nonlocal calls

            prepared = original_prepare(
                model_class,
                *args,
                **kwargs,
            )

            calls += 1

            if calls == 1:
                # Simulate another transaction occupying the name
                # after the availability check but before insertion.
                model_class.objects.create(**prepared)

            return prepared

        with patch.object(
            ManufacturerFactory,
            "_prepare_manufacturer_data",
            classmethod(prepare_with_competing_insert),
        ):
            manufacturer = ManufacturerFactory.create(
                name="Lenovo",
            )

        self.assertEqual(calls, 2)
        self.assertNotEqual(manufacturer.name, "Lenovo")
        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )

        self.assertTrue(
            Manufacturer.objects.filter(name="Lenovo").exists()
        )

    def test_create_default(self):
        manufacturer = ManufacturerFactory.create()

        self.assertIsInstance(manufacturer, Manufacturer)
        self.assertIsNotNone(manufacturer.pk)
        self.assertTrue(manufacturer.name)
        self.assertEqual(manufacturer.website, "")
        self.assertTrue(
            Manufacturer.objects.filter(pk=manufacturer.pk).exists()
        )

    def test_create_custom_name(self):
        manufacturer = ManufacturerFactory.create(name="Lenovo")

        self.assertEqual(manufacturer.name, "Lenovo")

    def test_create_custom_website(self):
        manufacturer = ManufacturerFactory.create(
            name="Lenovo",
            website="https://www.lenovo.com",
        )

        self.assertEqual(
            manufacturer.website,
            "https://www.lenovo.com",
        )

    # --------------------------------------------------
    # Invalid or missing names
    # --------------------------------------------------

    def test_create_with_invalid_names(self):
        invalid_names = [
            None,
            "",
            " ",
            "     ",
            123,
            12.5,
            [],
            {},
            True,
        ]

        for value in invalid_names:
            with self.subTest(value=value):
                manufacturer = ManufacturerFactory.create(name=value)

                self.assertTrue(manufacturer.name)
                self.assertRegex(
                    manufacturer.name,
                    r"^Manufacturer [0-9]+$",
                )

    def test_create_without_name(self):
        manufacturer = ManufacturerFactory.create()

        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )

    # --------------------------------------------------
    # Website handling
    # --------------------------------------------------

    def test_invalid_websites_are_replaced_with_empty_string(self):
        invalid_websites = [
            None,
            123,
            12.5,
            [],
            {},
            True,
        ]

        for value in invalid_websites:
            with self.subTest(value=value):
                manufacturer = ManufacturerFactory.create(
                    website=value,
                )

                self.assertEqual(manufacturer.website, "")

    def test_valid_website_is_preserved(self):
        website = "https://example.com"

        manufacturer = ManufacturerFactory.create(
            name="Lenovo",
            website=website,
        )

        self.assertEqual(manufacturer.website, website)

    # --------------------------------------------------
    # Name uniqueness
    # --------------------------------------------------

    def test_unique_custom_name_is_preserved(self):
        manufacturer = ManufacturerFactory.create(name="Lenovo")

        self.assertEqual(manufacturer.name, "Lenovo")

    def test_different_custom_names_are_preserved(self):
        first = ManufacturerFactory.create(name="Lenovo")
        second = ManufacturerFactory.create(name="Apple")

        self.assertEqual(first.name, "Lenovo")
        self.assertEqual(second.name, "Apple")

    def test_existing_name_generates_new_name(self):
        Manufacturer.objects.create(name="Lenovo")

        manufacturer = ManufacturerFactory.create(name="Lenovo")

        self.assertNotEqual(manufacturer.name, "Lenovo")
        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )

    def test_case_insensitive_collision_generates_new_name(self):
        Manufacturer.objects.create(name="Lenovo")

        manufacturer = ManufacturerFactory.create(name="LENOVO")

        self.assertNotEqual(manufacturer.name.lower(), "lenovo")
        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )

    def test_trimmed_name_collision_generates_new_name(self):
        Manufacturer.objects.create(name="Lenovo")

        manufacturer = ManufacturerFactory.create(name=" Lenovo ")

        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )


    def test_case_and_whitespace_collisions(self):
        cases = [
            ("Lenovo", "lenovo"),
            ("Lenovo", " LENOVO "),
            (" LENOVO ", "Lenovo"),
            ("Apple", " apple "),
        ]

        for existing_name, new_name in cases:
            with self.subTest(
                existing_name=existing_name,
                new_name=new_name,
            ):
                with self.subTest(name="isolated_database_state"):
                    Manufacturer.objects.all().delete()

                Manufacturer.objects.create(name=existing_name)

                manufacturer = ManufacturerFactory.create(
                    name=new_name,
                )

                self.assertRegex(
                    manufacturer.name,
                    r"^Manufacturer [0-9]+$",
                )
                self.assertNotEqual(
                    manufacturer.name.strip().casefold(),
                    new_name.strip().casefold(),
                )


    # --------------------------------------------------
    # Generated name numbering
    # --------------------------------------------------

    def test_generated_name_starts_from_one(self):
        manufacturer = ManufacturerFactory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 1")

    def test_generated_name_uses_next_available_number(self):
        Manufacturer.objects.create(name="Manufacturer 1")
        Manufacturer.objects.create(name="Manufacturer 2")
        Manufacturer.objects.create(name="Manufacturer 3")

        manufacturer = ManufacturerFactory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 4")

    def test_generated_name_uses_existing_maximum_number(self):
        Manufacturer.objects.create(name="Manufacturer 2")
        Manufacturer.objects.create(name="Manufacturer 15")
        Manufacturer.objects.create(name="Manufacturer 8")

        manufacturer = ManufacturerFactory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 16")

    def test_free_explicit_manufacturer_number_is_preserved(self):
        manufacturer = ManufacturerFactory.create(
            name="Manufacturer 15",
        )

        self.assertEqual(manufacturer.name, "Manufacturer 15")

    def test_next_generated_name_uses_custom_number(self):
        first = ManufacturerFactory.create(name="Manufacturer 15")
        second = ManufacturerFactory.create()

        self.assertEqual(first.name, "Manufacturer 15")
        self.assertEqual(second.name, "Manufacturer 16")

    def test_conflicting_explicit_number_uses_next_number(self):
        Manufacturer.objects.create(name="Manufacturer 15")

        manufacturer = ManufacturerFactory.create(
            name="Manufacturer 15",
        )

        self.assertEqual(manufacturer.name, "Manufacturer 16")

    def test_numbering_skips_existing_names(self):
        Manufacturer.objects.create(name="Manufacturer 1")
        Manufacturer.objects.create(name="Manufacturer 2")
        Manufacturer.objects.create(name="Manufacturer 4")

        manufacturer = ManufacturerFactory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 5")

    # --------------------------------------------------
    # Batch creation
    # --------------------------------------------------

    def test_create_batch(self):
        manufacturers = ManufacturerFactory.create_batch(10)

        self.assertEqual(len(manufacturers), 10)

        names = [item.name for item in manufacturers]

        self.assertEqual(len(names), len(set(names)))

        for manufacturer in manufacturers:
            self.assertIsInstance(manufacturer, Manufacturer)

    def test_create_batch_generates_unique_names_for_different_sizes(self):
        for size in [1, 2, 5, 10, 25]:
            with self.subTest(size=size):
                manufacturers = ManufacturerFactory.create_batch(size)

                names = [item.name for item in manufacturers]

                self.assertEqual(len(manufacturers), size)
                self.assertEqual(len(set(names)), size)
                self.assertTrue(
                    all(
                        name.startswith("Manufacturer ")
                        for name in names
                    )
                )

    def test_create_batch_returns_saved_objects(self):
        manufacturers = ManufacturerFactory.create_batch(5)

        self.assertTrue(
            all(item.pk is not None for item in manufacturers)
        )
        self.assertEqual(Manufacturer.objects.count(), 5)

    def test_create_batch_after_existing_records(self):
        Manufacturer.objects.create(name="Manufacturer 20")

        manufacturers = ManufacturerFactory.create_batch(3)

        self.assertEqual(
            [item.name for item in manufacturers],
            [
                "Manufacturer 21",
                "Manufacturer 22",
                "Manufacturer 23",
            ],
        )

    def test_multiple_individual_creations_have_unique_names(self):
        manufacturers = [
            ManufacturerFactory.create()
            for _ in range(20)
        ]

        names = [item.name for item in manufacturers]

        self.assertEqual(len(names), len(set(names)))

    # --------------------------------------------------
    # Existing database records
    # --------------------------------------------------

    def test_factory_works_with_prepopulated_database(self):
        Manufacturer.objects.create(name="Lenovo")
        Manufacturer.objects.create(name="Apple")
        Manufacturer.objects.create(name="Manufacturer 50")

        manufacturer = ManufacturerFactory.create()

        self.assertEqual(manufacturer.name, "Manufacturer 51")

    # --------------------------------------------------
    # Database uniqueness constraint
    # --------------------------------------------------

    def test_database_rejects_case_insensitive_duplicate(self):
        Manufacturer.objects.create(name="Lenovo")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Manufacturer.objects.bulk_create([
                    Manufacturer(name="LENOVO"),
                ])

    def test_database_rejects_trimmed_duplicate(self):
        Manufacturer.objects.create(name="Lenovo")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Manufacturer.objects.bulk_create([
                    Manufacturer(name=" Lenovo "),
                ])

    # --------------------------------------------------
    # IntegrityError retry
    # --------------------------------------------------

    def test_create_retries_after_integrity_error(self):
        original_create = Manufacturer.objects.create
        calls = 0

        def create_with_one_failure(**kwargs):
            nonlocal calls
            calls += 1

            if calls == 1:
                raise IntegrityError("Simulated database conflict")

            return original_create(**kwargs)

        with patch.object(
            Manufacturer.objects,
            "create",
            side_effect=create_with_one_failure,
        ):
            manufacturer = ManufacturerFactory.create(name="Lenovo")

        self.assertEqual(calls, 2)
        self.assertEqual(manufacturer.name, "Lenovo")
        self.assertTrue(
            Manufacturer.objects.filter(name="Lenovo").exists()
        )

    def test_factory_retries_after_name_collision(self):
        original_prepare = (
            ManufacturerFactory._prepare_manufacturer_data
        )

        calls = 0

        def prepare_with_competing_insert(
            cls,
            model_class,
            *args,
            **kwargs,
        ):
            nonlocal calls

            prepared = original_prepare(
                model_class,
                *args,
                **kwargs,
            )

            calls += 1

            if calls == 1:
                model_class.objects.create(**prepared)

            return prepared

        with patch.object(
            ManufacturerFactory,
            "_prepare_manufacturer_data",
            classmethod(prepare_with_competing_insert),
        ):
            manufacturer = ManufacturerFactory.create(
                name="Lenovo",
            )

        self.assertEqual(calls, 2)
        self.assertNotEqual(manufacturer.name, "Lenovo")
        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )

        self.assertTrue(
            Manufacturer.objects.filter(name="Lenovo").exists()
        )


    # Name length

    def test_name_with_exactly_100_characters_is_preserved(self):
        name = "A" * 100

        manufacturer = ManufacturerFactory.create(name=name)

        self.assertEqual(manufacturer.name, name)
        self.assertEqual(len(manufacturer.name), 100)

    def test_name_with_101_characters_generates_default(self):
        name = "A" * 101

        manufacturer = ManufacturerFactory.create(name=name)

        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )
        self.assertNotEqual(manufacturer.name, name)
        self.assertLessEqual(len(manufacturer.name), 100)

    def test_name_with_200_characters_generates_default(self):
        name = "A" * 200

        manufacturer = ManufacturerFactory.create(name=name)

        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )
        self.assertLessEqual(len(manufacturer.name), 100)

    def test_name_with_100_characters_and_duplicate_generates_default(self):
        name = "A" * 100
        Manufacturer.objects.create(name=name)

        manufacturer = ManufacturerFactory.create(name=name)

        self.assertRegex(
            manufacturer.name,
            r"^Manufacturer [0-9]+$",
        )
        self.assertNotEqual(manufacturer.name, name)
        self.assertLessEqual(len(manufacturer.name), 100)

    def test_create_batch_zero_raises_error(self):
        with self.assertRaises((ValueError, AssertionError)):
            ManufacturerFactory.create_batch(0)
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import TestCase

from inventory.models import Category
from tests.factory_boy_factories import CategoryFactory


class TestCategoryFactoryBoy(TestCase):

    # --------------------------------------------------
    # Basic creation
    # --------------------------------------------------

    def test_create_default(self):
        category = CategoryFactory.create()

        self.assertIsInstance(category, Category)
        self.assertTrue(category.name)
        self.assertEqual(category.description, "")

    def test_create_custom_name(self):
        category = CategoryFactory.create(name="Laptop")

        self.assertEqual(category.name, "Laptop")

    def test_create_custom_description(self):
        category = CategoryFactory.create(
            name="Laptop",
            description="description",
        )

        self.assertEqual(
            category.description,
            "description",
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
                category = CategoryFactory.create(name=value)

                self.assertTrue(category.name)
                self.assertRegex(
                    category.name,
                    r"^Category [0-9]+$",
                )

    def test_create_without_name(self):
        category = CategoryFactory.create()

        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )

    # --------------------------------------------------
    # Description handling
    # --------------------------------------------------

    def test_invalid_descriptions_are_replaced_with_empty_string(self):
        invalid_description = [
            None,
            123,
            12.5,
            [],
            {},
            True,
        ]

        for value in invalid_description:
            with self.subTest(value=value):
                category = CategoryFactory.create(
                    description=value,
                )

                self.assertEqual(category.description, "")

    def test_valid_description_is_preserved(self):
        description = "description"

        category = CategoryFactory.create(
            name="Laptop",
            description=description,
        )

        self.assertEqual(category.description, description)

    # --------------------------------------------------
    # Name uniqueness
    # --------------------------------------------------

    def test_unique_custom_name_is_preserved(self):
        category = CategoryFactory.create(name="Laptop")

        self.assertEqual(category.name, "Laptop")

    def test_existing_name_generates_new_name(self):
        Category.objects.create(name="Laptop")

        category = CategoryFactory.create(name="Laptop")

        self.assertNotEqual(category.name, "Laptop")
        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )

    def test_case_insensitive_collision_generates_new_name(self):
        Category.objects.create(name="Laptop")

        category = CategoryFactory.create(name="LAPTOP")

        self.assertNotEqual(category.name.lower(), "laptop")
        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )

    def test_trimmed_name_collision_generates_new_name(self):
        Category.objects.create(name="Laptop")

        category = CategoryFactory.create(name=" Laptop ")

        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )

    # --------------------------------------------------
    # Generated name numbering
    # --------------------------------------------------

    def test_generated_name_starts_from_one(self):
        category = CategoryFactory.create()

        self.assertEqual(category.name, "Category 1")

    def test_generated_name_uses_next_available_number(self):
        Category.objects.create(name="Category 1")
        Category.objects.create(name="Category 2")
        Category.objects.create(name="Category 3")

        category = CategoryFactory.create()

        self.assertEqual(category.name, "Category 4")

    def test_free_explicit_category_number_is_preserved(self):
        category = CategoryFactory.create(
            name="Category 15",
        )

        self.assertEqual(category.name, "Category 15")

    def test_conflicting_explicit_number_uses_next_number(self):
        Category.objects.create(name="Category 15")

        category = CategoryFactory.create(
            name="Category 15",
        )

        self.assertEqual(category.name, "Category 16")

    def test_numbering_skips_existing_names(self):
        Category.objects.create(name="Category 1")
        Category.objects.create(name="Category 2")
        Category.objects.create(name="Category 4")

        category = CategoryFactory.create()

        self.assertEqual(category.name, "Category 5")

    # --------------------------------------------------
    # Batch creation
    # --------------------------------------------------

    def test_create_batch(self):
        categories = CategoryFactory.create_batch(10)

        self.assertEqual(len(categories), 10)

        names = [item.name for item in categories]

        self.assertEqual(len(names), len(set(names)))

        for category in categories:
            self.assertIsInstance(category, Category)

    def test_multiple_individual_creations_have_unique_names(self):
        categories = [
            CategoryFactory.create()
            for _ in range(20)
        ]

        names = [item.name for item in categories]

        self.assertEqual(len(names), len(set(names)))

    # --------------------------------------------------
    # Database uniqueness constraint
    # --------------------------------------------------

    def test_database_rejects_case_insensitive_duplicate(self):
        Category.objects.create(name="Laptop")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Category.objects.bulk_create([
                    Category(name="LAPTOP"),
                ])

    def test_database_rejects_trimmed_duplicate(self):
        Category.objects.create(name="Laptop")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Category.objects.bulk_create([
                    Category(name=" Laptop "),
                ])

    # --------------------------------------------------
    # IntegrityError retry
    # --------------------------------------------------

    def test_factory_retries_after_name_collision(self):
        original_prepare = (
            CategoryFactory._prepare_category_data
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
            CategoryFactory,
            "_prepare_category_data",
            classmethod(prepare_with_competing_insert),
        ):
            category = CategoryFactory.create(
                name="Laptop",
            )

        self.assertEqual(calls, 2)
        self.assertNotEqual(category.name, "Laptop")
        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )

        self.assertTrue(
            Category.objects.filter(name="Laptop").exists()
        )

    def test_create_default_2(self):
        category = CategoryFactory.create()

        self.assertIsInstance(category, Category)
        self.assertIsNotNone(category.pk)
        self.assertTrue(category.name)
        self.assertEqual(category.description, "")
        self.assertTrue(
            Category.objects.filter(pk=category.pk).exists()
        )

    def test_create_custom_name_2(self):
        category = CategoryFactory.create(name="Laptop")

        self.assertEqual(category.name, "Laptop")

    def test_create_custom_description_2(self):
        category = CategoryFactory.create(
            name="Laptop",
            description="description",
        )

        self.assertEqual(
            category.description,
            "description",
        )

    # --------------------------------------------------
    # Invalid or missing names
    # --------------------------------------------------

    def test_create_with_invalid_names_2(self):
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
                category = CategoryFactory.create(name=value)

                self.assertTrue(category.name)
                self.assertRegex(
                    category.name,
                    r"^Category [0-9]+$",
                )

    def test_create_without_name_2(self):
        category = CategoryFactory.create()

        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )

    # --------------------------------------------------
    # Description handling
    # --------------------------------------------------

    def test_invalid_descriptions_are_replaced_with_empty_string_2(self):
        invalid_descriptions = [
            None,
            123,
            12.5,
            [],
            {},
            True,
        ]

        for value in invalid_descriptions:
            with self.subTest(value=value):
                category = CategoryFactory.create(
                    description=value,
                )

                self.assertEqual(category.description, "")

    def test_valid_description_is_preserved(self):
        description = "description"

        category = CategoryFactory.create(
            name="Laptop",
            description=description,
        )

        self.assertEqual(category.description, description)

    # --------------------------------------------------
    # Name uniqueness
    # --------------------------------------------------

    def test_unique_custom_name_is_preserved_2(self):
        category = CategoryFactory.create(name="Laptop")

        self.assertEqual(category.name, "Laptop")

    def test_different_custom_names_are_preserved_2(self):
        first = CategoryFactory.create(name="Laptop_1")
        second = CategoryFactory.create(name="Laptop_2")

        self.assertEqual(first.name, "Laptop_1")
        self.assertEqual(second.name, "Laptop_2")

    def test_existing_name_generates_new_name_2(self):
        Category.objects.create(name="Laptop")

        category = CategoryFactory.create(name="Laptop")

        self.assertNotEqual(category.name, "Laptop")
        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )

    def test_case_insensitive_collision_generates_new_name_2(self):
        Category.objects.create(name="Laptop")

        category = CategoryFactory.create(name="LAPTOP")

        self.assertNotEqual(category.name.lower(), "laptop")
        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )

    def test_trimmed_name_collision_generates_new_name_2(self):
        Category.objects.create(name="Laptop")

        category = CategoryFactory.create(name=" Laptop ")

        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )


    def test_case_and_whitespace_collisions_2(self):
        cases = [
            ("Laptop", "laptop"),
            ("Laptop", " LAPTOP "),
            (" LAPTOP ", "Laptop"),
            ("Android", " android "),
        ]

        for existing_name, new_name in cases:
            with self.subTest(
                existing_name=existing_name,
                new_name=new_name,
            ):
                with self.subTest(name="isolated_database_state"):
                    Category.objects.all().delete()

                Category.objects.create(name=existing_name)

                category = CategoryFactory.create(
                    name=new_name,
                )

                self.assertRegex(
                    category.name,
                    r"^Category [0-9]+$",
                )
                self.assertNotEqual(
                    category.name.strip().casefold(),
                    new_name.strip().casefold(),
                )


    # --------------------------------------------------
    # Generated name numbering
    # --------------------------------------------------

    def test_generated_name_starts_from_one_2(self):
        category = CategoryFactory.create()

        self.assertEqual(category.name, "Category 1")

    def test_generated_name_uses_next_available_number_2(self):
        Category.objects.create(name="Category 1")
        Category.objects.create(name="Category 2")
        Category.objects.create(name="Category 3")

        category = CategoryFactory.create()

        self.assertEqual(category.name, "Category 4")

    def test_generated_name_uses_existing_maximum_number_2(self):
        Category.objects.create(name="Category 2")
        Category.objects.create(name="Category 15")
        Category.objects.create(name="Category 8")

        category = CategoryFactory.create()

        self.assertEqual(category.name, "Category 16")

    def test_free_explicit_category_number_is_preserved_2(self):
        category = CategoryFactory.create(
            name="Category 15",
        )

        self.assertEqual(category.name, "Category 15")

    def test_next_generated_name_uses_custom_number_2(self):
        first = CategoryFactory.create(name="Category 15")
        second = CategoryFactory.create()

        self.assertEqual(first.name, "Category 15")
        self.assertEqual(second.name, "Category 16")

    def test_conflicting_explicit_number_uses_next_number_2(self):
        Category.objects.create(name="Category 15")

        category = CategoryFactory.create(
            name="Category 15",
        )

        self.assertEqual(category.name, "Category 16")

    def test_numbering_skips_existing_names_2(self):
        Category.objects.create(name="Category 1")
        Category.objects.create(name="Category 2")
        Category.objects.create(name="Category 4")

        category = CategoryFactory.create()

        self.assertEqual(category.name, "Category 5")

    # --------------------------------------------------
    # Batch creation
    # --------------------------------------------------

    def test_create_batch_2(self):
        categories = CategoryFactory.create_batch(10)

        self.assertEqual(len(categories), 10)

        names = [item.name for item in categories]

        self.assertEqual(len(names), len(set(names)))

        for category in categories:
            self.assertIsInstance(category, Category)

    def test_create_batch_generates_unique_names_for_different_sizes(self):
        for size in [1, 2, 5, 10, 25]:
            with self.subTest(size=size):
                categories = CategoryFactory.create_batch(size)

                names = [item.name for item in categories]

                self.assertEqual(len(categories), size)
                self.assertEqual(len(set(names)), size)
                self.assertTrue(
                    all(
                        name.startswith("Category ")
                        for name in names
                    )
                )

    def test_create_batch_returns_saved_objects(self):
        categories = CategoryFactory.create_batch(5)

        self.assertTrue(
            all(item.pk is not None for item in categories)
        )
        self.assertEqual(Category.objects.count(), 5)

    def test_create_batch_after_existing_records(self):
        Category.objects.create(name="Category 20")

        categories = CategoryFactory.create_batch(3)

        self.assertEqual(
            [item.name for item in categories],
            [
                "Category 21",
                "Category 22",
                "Category 23",
            ],
        )

    def test_multiple_individual_creations_have_unique_names_2(self):
        categories = [
            CategoryFactory.create()
            for _ in range(20)
        ]

        names = [item.name for item in categories]

        self.assertEqual(len(names), len(set(names)))

    # --------------------------------------------------
    # Existing database records
    # --------------------------------------------------

    def test_factory_works_with_prepopulated_database_2(self):
        Category.objects.create(name="Laptop_1")
        Category.objects.create(name="Laptop_2")
        Category.objects.create(name="Category 50")

        category = CategoryFactory.create()

        self.assertEqual(category.name, "Category 51")

    # --------------------------------------------------
    # Database uniqueness constraint
    # --------------------------------------------------

    def test_database_rejects_case_insensitive_duplicate_2(self):
        Category.objects.create(name="Laptop")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Category.objects.bulk_create([
                    Category(name="LAPTOP"),
                ])

    def test_database_rejects_trimmed_duplicate_2(self):
        Category.objects.create(name="Laptop")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Category.objects.bulk_create([
                    Category(name=" Laptop "),
                ])

    # --------------------------------------------------
    # IntegrityError retry
    # --------------------------------------------------

    def test_create_retries_after_integrity_error_2(self):
        original_create = Category.objects.create
        calls = 0

        def create_with_one_failure(**kwargs):
            nonlocal calls
            calls += 1

            if calls == 1:
                raise IntegrityError("Simulated database conflict")

            return original_create(**kwargs)

        with patch.object(
            Category.objects,
            "create",
            side_effect=create_with_one_failure,
        ):
            category = CategoryFactory.create(name="Laptop")

        self.assertEqual(calls, 2)
        self.assertEqual(category.name, "Laptop")
        self.assertTrue(
            Category.objects.filter(name="Laptop").exists()
        )

    def test_factory_retries_after_name_collision_2(self):
        original_prepare = (
            CategoryFactory._prepare_category_data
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
            CategoryFactory,
            "_prepare_category_data",
            classmethod(prepare_with_competing_insert),
        ):
            category = CategoryFactory.create(
                name="Laptop",
            )

        self.assertEqual(calls, 2)
        self.assertNotEqual(category.name, "Laptop")
        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )

        self.assertTrue(
            Category.objects.filter(name="Laptop").exists()
        )


    # Name length

    def test_name_with_exactly_100_characters_is_preserved(self):
        name = "A" * 100

        category = CategoryFactory.create(name=name)

        self.assertEqual(category.name, name)
        self.assertEqual(len(category.name), 100)

    def test_name_with_101_characters_generates_default(self):
        name = "A" * 101

        category = CategoryFactory.create(name=name)

        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )
        self.assertNotEqual(category.name, name)
        self.assertLessEqual(len(category.name), 100)

    def test_name_with_200_characters_generates_default(self):
        name = "A" * 200

        category = CategoryFactory.create(name=name)

        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )
        self.assertLessEqual(len(category.name), 100)

    def test_name_with_100_characters_and_duplicate_generates_default(self):
        name = "A" * 100
        Category.objects.create(name=name)

        category = CategoryFactory.create(name=name)

        self.assertRegex(
            category.name,
            r"^Category [0-9]+$",
        )
        self.assertNotEqual(category.name, name)
        self.assertLessEqual(len(category.name), 100)

    # Description length

    def test_description_with_exactly_1000_characters_is_preserved(self):
        description = "A" * 1000

        category = CategoryFactory.create(description=description)

        self.assertEqual(category.description, description)
        self.assertEqual(len(category.description), 1000)

    def test_description_with_1001_characters_becomes_empty(self):
        description = "A" * 1001

        category = CategoryFactory.create(description=description)

        self.assertEqual(category.description, "")

    def test_create_batch_zero_raises_error(self):
        with self.assertRaises((ValueError, AssertionError)):
            CategoryFactory.create_batch(0)
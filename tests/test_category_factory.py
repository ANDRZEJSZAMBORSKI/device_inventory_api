
import pytest

from django.db import IntegrityError, transaction

from inventory.models import Category



@pytest.fixture
def category_factory(factory_boy_factories):
    return factory_boy_factories[Category]

@pytest.mark.django_db
class TestCategoryFactory:

    # Basic creation

    def test_create_default(self, category_factory):
        category = category_factory.create()

        assert isinstance(category, Category)
        assert category.pk is not None
        assert category.name
        assert category.description == ""
        assert Category.objects.filter(pk=category.pk).exists()

    def test_create_with_custom_name(self, category_factory):
        category = category_factory.create(name="Laptop")

        assert category.name == "Laptop"

    def test_create_with_custom_description(self, category_factory):
        category = category_factory.create(
            name="Laptop",
            description="description",
        )

        assert category.description == "description"

    # Invalid or missing names

    @pytest.mark.parametrize(
        "name",
        [
            None,
            "",
            " ",
            "     ",
            123,
            12.5,
            [],
            {},
        ],
    )
    def test_invalid_name_generates_default(self, category_factory, name):
        category = category_factory.create(name=name)

        assert category.name.startswith("Category ")
        assert category.name != ""

    def test_missing_name_generates_default(self, category_factory):
        category = category_factory.create()

        assert category.name.startswith("Category ")

    # Description preparation

    @pytest.mark.parametrize(
        "description",
        [
            None,
            123,
            12.5,
            [],
            {},
        ],
    )
    def test_invalid_description_becomes_empty_string(
        self,
        category_factory,
        description,
    ):
        category = category_factory.create(description=description)

        assert category.description == ""

    def test_missing_description_becomes_empty_string(self, category_factory):
        category = category_factory.create()

        assert category.description == ""

    def test_custom_description_is_preserved(self, category_factory):
        description = "description"

        category = category_factory.create(description=description)

        assert category.description == description

    # Unique names

    def test_duplicate_name_generates_default(self, category_factory):
        Category.objects.create(name="Laptop")

        category = category_factory.create(name="Laptop")

        assert category.name != "Laptop"
        assert category.name.startswith("Category ")

    @pytest.mark.parametrize(
        "existing_name,new_name",
        [
            ("Laptop", "laptop"),
            ("Laptop", " LAPTOP "),
            (" LAPTOP ", "Laptop"),
            ("Android", " android "),
        ],
    )
    def test_case_and_whitespace_collision_generates_default(
        self,
        category_factory,
        existing_name,
        new_name,
    ):
        Category.objects.create(name=existing_name)

        category = category_factory.create(name=new_name)

        assert category.name.startswith("Category ")
        assert category.name.strip().lower() != new_name.strip().lower()

    def test_different_custom_names_are_preserved(self, category_factory):
        first = category_factory.create(name="Laptop_1")
        second = category_factory.create(name="Laptop_2")

        assert first.name == "Laptop_1"
        assert second.name == "Laptop_2"

    # Generated numeric names

    def test_generated_name_starts_from_one(self, category_factory):
        category = category_factory.create()

        assert category.name == "Category 1"

    def test_generated_name_uses_existing_maximum_number(
        self,
        category_factory,
    ):
        Category.objects.create(name="Category 2")
        Category.objects.create(name="Category 15")
        Category.objects.create(name="Category 8")

        category = category_factory.create()

        assert category.name == "Category 16"

    def test_existing_custom_number_is_preserved(self, category_factory):
        category = category_factory.create(name="Category 15")

        assert category.name == "Category 15"

    def test_next_generated_name_uses_custom_number(
        self,
        category_factory,
    ):
        first = category_factory.create(name="Category 15")
        second = category_factory.create()

        assert first.name == "Category 15"
        assert second.name == "Category 16"

    def test_conflicting_custom_number_generates_next_free_number(
        self,
        category_factory,
    ):
        Category.objects.create(name="Category 15")

        category = category_factory.create(name="Category 15")

        assert category.name == "Category 16"

    def test_number_generation_skips_existing_names(
        self,
        category_factory,
    ):
        Category.objects.create(name="Category 1")
        Category.objects.create(name="Category 2")
        Category.objects.create(name="Category 3")

        category = category_factory.create()

        assert category.name == "Category 4"

    # Batch creation

    @pytest.mark.parametrize("size", [1, 2, 5, 10, 25])
    def test_create_batch_generates_unique_names(
        self,
        category_factory,
        size,
    ):
        categories = category_factory.create_batch(size)

        names = [category.name for category in categories]

        assert len(categories) == size
        assert len(set(names)) == size
        assert all(name.startswith("Category ") for name in names)

    def test_create_batch_returns_saved_objects(self, category_factory):
        categories = category_factory.create_batch(5)

        assert all(category.pk is not None for category in categories)
        assert Category.objects.count() == 5

    def test_create_batch_after_existing_records(self, category_factory):
        Category.objects.create(name="Category 20")

        categories = category_factory.create_batch(3)

        assert [item.name for item in categories] == [
            "Category 21",
            "Category 22",
            "Category 23",
        ]

    # Existing database records

    def test_factory_works_with_prepopulated_database(
        self,
        category_factory,
    ):
        Category.objects.create(name="Laptop_1")
        Category.objects.create(name="Laptop_2")
        Category.objects.create(name="Category 50")

        category = category_factory.create()

        assert category.name == "Category 51"

    def test_repeated_creation_generates_unique_names(
        self,
        category_factory,
    ):
        categories = [
            category_factory.create()
            for _ in range(20)
        ]

        names = [category.name for category in categories]

        assert len(names) == len(set(names))

    # IntegrityError retry

    def test_create_retries_after_integrity_error(
        self,
        category_factory,
        monkeypatch,
    ):
        original_create = Category.objects.create
        calls = 0

        def create_with_one_failure(**kwargs):
            nonlocal calls
            calls += 1

            if calls == 1:
                raise IntegrityError("Simulated database conflict")

            return original_create(**kwargs)

        monkeypatch.setattr(
            Category.objects,
            "create",
            create_with_one_failure,
        )

        category = category_factory.create(name="Laptop")

        assert calls == 2
        assert category.name == "Laptop"
        assert Category.objects.filter(name="Laptop").exists()

    # Database constraints

    def test_database_rejects_case_insensitive_duplicate(self):
        Category.objects.create(name="Laptop")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Category.objects.create(name="laptop")

    def test_database_rejects_whitespace_duplicate(self):
        Category.objects.create(name="Laptop")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Category.objects.create(name=" Laptop ")


    # Name length

    def test_name_with_exactly_100_characters_is_preserved(
        self,
        category_factory,
    ):
        name = "A" * 100

        category = category_factory.create(name=name)

        assert category.name == name
        assert len(category.name) == 100

    def test_name_with_101_characters_generates_default(
        self,
        category_factory,
    ):
        name = "A" * 101

        category = category_factory.create(name=name)

        assert category.name.startswith("Category ")
        assert category.name != name
        assert len(category.name) <= 100

    def test_name_with_more_than_100_characters_generates_default(
        self,
        category_factory,
    ):
        name = "A" * 200

        category = category_factory.create(name=name)

        assert category.name.startswith("Category ")
        assert len(category.name) <= 100

    def test_name_with_100_characters_and_duplicate_generates_default(
        self,
        category_factory,
    ):
        name = "A" * 100
        Category.objects.create(name=name)

        category = category_factory.create(name=name)

        assert category.name.startswith("Category ")
        assert category.name != name
        assert len(category.name) <= 100
        assert Category.objects.filter(name=name).exists()

    # Description length

    def test_description_with_exactly_1000_characters_is_preserved(
        self,
        category_factory,
    ):
        description = "A" * 1000

        category = category_factory.create(description=description)

        assert category.description == description
        assert len(category.description) == 1000

    def test_description_with_more_than_1000_characters_becomes_empty(
        self,
        category_factory,
    ):
        description = "A" * 1001

        category = category_factory.create(description=description)

        assert category.description == ""

    def test_create_batch_zero_raises_error(self, category_factory):
        with pytest.raises((ValueError, AssertionError)):
            category_factory.create_batch(0)
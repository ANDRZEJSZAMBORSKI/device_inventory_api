
import pytest

from django.db import IntegrityError, transaction

from inventory.models import Manufacturer



@pytest.fixture
def manufacturer_factory(factory_boy_factories):
    return factory_boy_factories[Manufacturer]

@pytest.mark.django_db
class TestManufacturerFactory:

    # Basic creation

    def test_create_default(self, manufacturer_factory):
        manufacturer = manufacturer_factory.create()

        assert isinstance(manufacturer, Manufacturer)
        assert manufacturer.pk is not None
        assert manufacturer.name
        assert manufacturer.website == ""
        assert Manufacturer.objects.filter(pk=manufacturer.pk).exists()

    def test_create_with_custom_name(self, manufacturer_factory):
        manufacturer = manufacturer_factory.create(name="Lenovo")

        assert manufacturer.name == "Lenovo"

    def test_create_with_custom_website(self, manufacturer_factory):
        manufacturer = manufacturer_factory.create(
            name="Lenovo",
            website="https://www.lenovo.com",
        )

        assert manufacturer.website == "https://www.lenovo.com"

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
    def test_invalid_name_generates_default(self, manufacturer_factory, name):
        manufacturer = manufacturer_factory.create(name=name)

        assert manufacturer.name.startswith("Manufacturer ")
        assert manufacturer.name != ""

    def test_missing_name_generates_default(self, manufacturer_factory):
        manufacturer = manufacturer_factory.create()

        assert manufacturer.name.startswith("Manufacturer ")

    # Website preparation

    @pytest.mark.parametrize(
        "website",
        [
            None,
            123,
            12.5,
            [],
            {},
        ],
    )
    def test_invalid_website_becomes_empty_string(
        self,
        manufacturer_factory,
        website,
    ):
        manufacturer = manufacturer_factory.create(website=website)

        assert manufacturer.website == ""

    def test_missing_website_becomes_empty_string(self, manufacturer_factory):
        manufacturer = manufacturer_factory.create()

        assert manufacturer.website == ""

    def test_custom_website_is_preserved(self, manufacturer_factory):
        website = "https://example.com"

        manufacturer = manufacturer_factory.create(website=website)

        assert manufacturer.website == website

    # Unique names

    def test_duplicate_name_generates_default(self, manufacturer_factory):
        Manufacturer.objects.create(name="Lenovo")

        manufacturer = manufacturer_factory.create(name="Lenovo")

        assert manufacturer.name != "Lenovo"
        assert manufacturer.name.startswith("Manufacturer ")

    @pytest.mark.parametrize(
        "existing_name,new_name",
        [
            ("Lenovo", "lenovo"),
            ("Lenovo", " LENOVO "),
            (" LENOVO ", "Lenovo"),
            ("Apple", " apple "),
        ],
    )
    def test_case_and_whitespace_collision_generates_default(
        self,
        manufacturer_factory,
        existing_name,
        new_name,
    ):
        Manufacturer.objects.create(name=existing_name)

        manufacturer = manufacturer_factory.create(name=new_name)

        assert manufacturer.name.startswith("Manufacturer ")
        assert manufacturer.name.strip().lower() != new_name.strip().lower()

    def test_different_custom_names_are_preserved(self, manufacturer_factory):
        first = manufacturer_factory.create(name="Lenovo")
        second = manufacturer_factory.create(name="Apple")

        assert first.name == "Lenovo"
        assert second.name == "Apple"

    # Generated numeric names

    def test_generated_name_starts_from_one(self, manufacturer_factory):
        manufacturer = manufacturer_factory.create()

        assert manufacturer.name == "Manufacturer 1"

    def test_generated_name_uses_existing_maximum_number(
        self,
        manufacturer_factory,
    ):
        Manufacturer.objects.create(name="Manufacturer 2")
        Manufacturer.objects.create(name="Manufacturer 15")
        Manufacturer.objects.create(name="Manufacturer 8")

        manufacturer = manufacturer_factory.create()

        assert manufacturer.name == "Manufacturer 16"

    def test_existing_custom_number_is_preserved(self, manufacturer_factory):
        manufacturer = manufacturer_factory.create(name="Manufacturer 15")

        assert manufacturer.name == "Manufacturer 15"

    def test_next_generated_name_uses_custom_number(
        self,
        manufacturer_factory,
    ):
        first = manufacturer_factory.create(name="Manufacturer 15")
        second = manufacturer_factory.create()

        assert first.name == "Manufacturer 15"
        assert second.name == "Manufacturer 16"

    def test_conflicting_custom_number_generates_next_free_number(
        self,
        manufacturer_factory,
    ):
        Manufacturer.objects.create(name="Manufacturer 15")

        manufacturer = manufacturer_factory.create(name="Manufacturer 15")

        assert manufacturer.name == "Manufacturer 16"

    def test_number_generation_skips_existing_names(
        self,
        manufacturer_factory,
    ):
        Manufacturer.objects.create(name="Manufacturer 1")
        Manufacturer.objects.create(name="Manufacturer 2")
        Manufacturer.objects.create(name="Manufacturer 3")

        manufacturer = manufacturer_factory.create()

        assert manufacturer.name == "Manufacturer 4"

    # Batch creation

    @pytest.mark.parametrize("size", [1, 2, 5, 10, 25])
    def test_create_batch_generates_unique_names(
        self,
        manufacturer_factory,
        size,
    ):
        manufacturers = manufacturer_factory.create_batch(size)

        names = [manufacturer.name for manufacturer in manufacturers]

        assert len(manufacturers) == size
        assert len(set(names)) == size
        assert all(name.startswith("Manufacturer ") for name in names)

    def test_create_batch_returns_saved_objects(self, manufacturer_factory):
        manufacturers = manufacturer_factory.create_batch(5)

        assert all(manufacturer.pk is not None for manufacturer in manufacturers)
        assert Manufacturer.objects.count() == 5

    def test_create_batch_after_existing_records(self, manufacturer_factory):
        Manufacturer.objects.create(name="Manufacturer 20")

        manufacturers = manufacturer_factory.create_batch(3)

        assert [item.name for item in manufacturers] == [
            "Manufacturer 21",
            "Manufacturer 22",
            "Manufacturer 23",
        ]

    # Existing database records

    def test_factory_works_with_prepopulated_database(
        self,
        manufacturer_factory,
    ):
        Manufacturer.objects.create(name="Lenovo")
        Manufacturer.objects.create(name="Apple")
        Manufacturer.objects.create(name="Manufacturer 50")

        manufacturer = manufacturer_factory.create()

        assert manufacturer.name == "Manufacturer 51"

    def test_repeated_creation_generates_unique_names(
        self,
        manufacturer_factory,
    ):
        manufacturers = [
            manufacturer_factory.create()
            for _ in range(20)
        ]

        names = [manufacturer.name for manufacturer in manufacturers]

        assert len(names) == len(set(names))

    # IntegrityError retry

    def test_create_retries_after_integrity_error(
        self,
        manufacturer_factory,
        monkeypatch,
    ):
        original_create = Manufacturer.objects.create
        calls = 0

        def create_with_one_failure(**kwargs):
            nonlocal calls
            calls += 1

            if calls == 1:
                raise IntegrityError("Simulated database conflict")

            return original_create(**kwargs)

        monkeypatch.setattr(
            Manufacturer.objects,
            "create",
            create_with_one_failure,
        )

        manufacturer = manufacturer_factory.create(name="Lenovo")

        assert calls == 2
        assert manufacturer.name == "Lenovo"
        assert Manufacturer.objects.filter(name="Lenovo").exists()

    # Database constraints

    def test_database_rejects_case_insensitive_duplicate(self):
        Manufacturer.objects.create(name="Lenovo")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Manufacturer.objects.create(name="lenovo")

    def test_database_rejects_whitespace_duplicate(self):
        Manufacturer.objects.create(name="Lenovo")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Manufacturer.objects.create(name=" Lenovo ")


    # Name length

    def test_name_with_exactly_100_characters_is_preserved(
        self,
        manufacturer_factory,
    ):
        name = "A" * 100

        manufacturer = manufacturer_factory.create(name=name)

        assert manufacturer.name == name
        assert len(manufacturer.name) == 100

    def test_name_with_101_characters_generates_default(
        self,
        manufacturer_factory,
    ):
        name = "A" * 101

        manufacturer = manufacturer_factory.create(name=name)

        assert manufacturer.name.startswith("Manufacturer ")
        assert manufacturer.name != name
        assert len(manufacturer.name) <= 100

    def test_name_with_more_than_100_characters_generates_default(
        self,
        manufacturer_factory,
    ):
        name = "A" * 200

        manufacturer = manufacturer_factory.create(name=name)

        assert manufacturer.name.startswith("Manufacturer ")
        assert len(manufacturer.name) <= 100

    def test_name_with_100_characters_and_duplicate_generates_default(
        self,
        manufacturer_factory,
    ):
        name = "A" * 100
        Manufacturer.objects.create(name=name)

        manufacturer = manufacturer_factory.create(name=name)

        assert manufacturer.name.startswith("Manufacturer ")
        assert manufacturer.name != name
        assert len(manufacturer.name) <= 100

    def test_create_batch_zero_raises_error(self, factory_boy_factories):
        with pytest.raises((ValueError, AssertionError)):
            factory_boy_factories[Manufacturer].create_batch(0)
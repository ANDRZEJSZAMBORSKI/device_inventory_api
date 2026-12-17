import pytest

from inventory.models import Office


@pytest.fixture
def office_factory(factory_boy_factories):
    return factory_boy_factories[Office]


@pytest.mark.django_db
class TestOfficeFactory:

    def test_create_office_with_default_data(self, office_factory):
        office = office_factory.create()

        assert isinstance(office, Office)
        assert office.pk is not None
        assert office.code.startswith("OFFICE-")
        assert office.name
        assert office.address
        assert office.city
        assert office.country
        assert office.is_active is True

    def test_create_multiple_offices(self, office_factory):
        offices = office_factory.create_batch(10)

        assert len(offices) == 10
        assert len({office.pk for office in offices}) == 10
        assert len({office.code.casefold() for office in offices}) == 10

    def test_generated_codes_are_sequential(self, office_factory):
        offices = office_factory.create_batch(5)

        numbers = [
            int(office.code.split("-")[1])
            for office in offices
        ]

        assert numbers == sorted(numbers)
        assert len(set(numbers)) == 5

    def test_custom_code_is_preserved(self, office_factory):
        office = office_factory.create(
            code="HQ-WARSAW",
            name="Head Office",
            address="Main Street 1",
            city="Warsaw",
            country="Poland",
        )

        assert office.code == "HQ-WARSAW"

    def test_custom_code_is_case_insensitive_unique(self, office_factory):
        first = office_factory.create(code="HQ-WARSAW")
        second = office_factory.create(code="hq-warsaw")

        assert first.code == "HQ-WARSAW"
        assert second.code != first.code
        assert second.code.startswith("OFFICE-")

    def test_custom_code_with_surrounding_spaces(self, office_factory):
        office = office_factory.create(code="  HQ-WARSAW  ")

        assert office.code == "HQ-WARSAW"

    def test_duplicate_custom_code_generates_new_code(self, office_factory):
        first = office_factory.create(code="BRANCH-01")
        second = office_factory.create(code="BRANCH-01")

        assert first.code == "BRANCH-01"
        assert second.code != first.code
        assert second.code.startswith("OFFICE-")

    @pytest.mark.parametrize(
        "invalid_code",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            12.5,
            [],
            {},
            "X" * 21,
        ],
    )
    def test_invalid_code_generates_default_code(
        self,
        office_factory,
        invalid_code,
    ):
        office = office_factory.create(code=invalid_code)

        assert office.code.startswith("OFFICE-")
        assert len(office.code) <= 20

    def test_numeric_code_counter_uses_existing_maximum(
        self,
        office_factory,
    ):
        office_factory.create(code="OFFICE-10")
        office_factory.create(code="OFFICE-25")

        office = office_factory.create()

        assert int(office.code.split("-")[1]) > 25

    def test_custom_office_data_is_preserved(self, office_factory):
        office = office_factory.create(
            code="CUSTOM-01",
            name="Regional Office",
            address="Long Street 10",
            city="Krakow",
            country="Poland",
            is_active=False,
        )

        assert office.code == "CUSTOM-01"
        assert office.name == "Regional Office"
        assert office.address == "Long Street 10"
        assert office.city == "Krakow"
        assert office.country == "Poland"
        assert office.is_active is False

    @pytest.mark.parametrize(
        "invalid_name",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            [],
            {},
            "N" * 101,
        ],
    )
    def test_invalid_name_uses_fallback(
        self,
        office_factory,
        invalid_name,
    ):
        office = office_factory.create(
            code="NAME-TEST",
            name=invalid_name,
        )

        assert office.name == "Office NAME-TEST"

    @pytest.mark.parametrize(
        "invalid_address",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            [],
            {},
            "A" * 256,
        ],
    )
    def test_invalid_address_uses_fallback(
        self,
        office_factory,
        invalid_address,
    ):
        office = office_factory.create(
            code="ADDRESS-TEST",
            address=invalid_address,
        )

        assert office.address == "Test address ADDRESS-TEST"

    @pytest.mark.parametrize(
        "invalid_city",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            [],
            {},
            "C" * 101,
        ],
    )
    def test_invalid_city_uses_fallback(
        self,
        office_factory,
        invalid_city,
    ):
        office = office_factory.create(
            code="CITY-TEST",
            city=invalid_city,
        )

        assert office.city == "Warsaw"

    @pytest.mark.parametrize(
        "invalid_country",
        [
            None,
            "",
            " ",
            "\t",
            "\n",
            123,
            [],
            {},
            "C" * 101,
        ],
    )
    def test_invalid_country_uses_fallback(
        self,
        office_factory,
        invalid_country,
    ):
        office = office_factory.create(
            code="COUNTRY-TEST",
            country=invalid_country,
        )

        assert office.country == "Poland"

    @pytest.mark.parametrize(
        "invalid_is_active",
        [
            None,
            "true",
            "false",
            1,
            0,
            [],
            {},
        ],
    )
    def test_invalid_is_active_uses_true(
        self,
        office_factory,
        invalid_is_active,
    ):
        office = office_factory.create(is_active=invalid_is_active)

        assert office.is_active is True

    def test_false_is_active_is_preserved(self, office_factory):
        office = office_factory.create(is_active=False)

        assert office.is_active is False

    def test_all_required_fields_are_populated(self, office_factory):
        office = office_factory.create()

        required_fields = [
            office.code,
            office.name,
            office.address,
            office.city,
            office.country,
        ]

        assert all(
            isinstance(value, str) and value
            for value in required_fields
        )

    def test_field_max_lengths(self, office_factory):
        office = office_factory.create()

        assert len(office.code) <= 20
        assert len(office.name) <= 100
        assert len(office.address) <= 255
        assert len(office.city) <= 100
        assert len(office.country) <= 100

    def test_custom_values_at_maximum_lengths(self, office_factory):
        office = office_factory.create(
            code="C" * 20,
            name="N" * 100,
            address="A" * 255,
            city="Y" * 100,
            country="P" * 100,
        )

        assert len(office.code) == 20
        assert len(office.name) == 100
        assert len(office.address) == 255
        assert len(office.city) == 100
        assert len(office.country) == 100

    def test_custom_code_does_not_change_other_custom_fields(
        self,
        office_factory,
    ):
        office = office_factory.create(
            code="BRANCH-99",
            name="Custom Name",
            address="Custom Address",
            city="Gdansk",
            country="Poland",
        )

        assert office.code == "BRANCH-99"
        assert office.name == "Custom Name"
        assert office.address == "Custom Address"
        assert office.city == "Gdansk"
        assert office.country == "Poland"

    def test_create_after_existing_generated_codes(self, office_factory):
        first = office_factory.create()
        second = office_factory.create()
        third = office_factory.create()

        numbers = [
            int(item.code.split("-")[1])
            for item in (first, second, third)
        ]

        assert len(set(numbers)) == 3

    def test_generated_code_does_not_collide_with_custom_code(
        self,
        office_factory,
    ):
        office_factory.create(code="OFFICE-1")

        office = office_factory.create()

        assert office.code != "OFFICE-1"
        assert office.code.startswith("OFFICE-")

    def test_custom_code_with_lowercase_generated_pattern(
        self,
        office_factory,
    ):
        office = office_factory.create(code="office-50")

        assert office.code == "office-50"

    def test_created_and_updated_timestamps(self, office_factory):
        office = office_factory.create()

        assert office.created_at is not None
        assert office.updated_at is not None

    def test_create_batch_zero_raises_error(self, factory_boy_factories):
        with pytest.raises((ValueError, AssertionError)):
            factory_boy_factories[Office].create_batch(0)
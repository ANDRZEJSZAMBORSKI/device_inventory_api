
import pytest

from tests.factories.base import BaseFactory


class DummyFactory(BaseFactory):

    def __init__(self):
        super().__init__(dict)

    def create(self, **kwargs):
        return kwargs


class TestBaseFactory:

    @pytest.fixture(autouse=True)
    def setup_factory(self):
        self.factory = DummyFactory()

    @pytest.mark.parametrize(
        "size",
        ["3", 3.5, True, False, None],
    )
    def test_create_batch_invalid_size_type(self, size):
        with pytest.raises(TypeError):
            self.factory.create_batch(size=size)

    @pytest.mark.parametrize("size", [0, -1, -5])
    def test_create_batch_invalid_size_value(self, size):
        with pytest.raises(ValueError):
            self.factory.create_batch(size=size)

    @pytest.mark.parametrize(
        "names",
        [
            ["Lenovo", "Dell"],
            ["Lenovo", "Dell", "HP", "Acer"],
        ],
    )
    def test_create_batch_invalid_list_length(self, names):
        with pytest.raises(ValueError):
            self.factory.create_batch(
                size=3,
                name=names,
            )

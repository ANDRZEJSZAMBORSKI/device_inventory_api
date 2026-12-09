
from django.test import TestCase

from tests.factories.base import BaseFactory


class DummyFactory(BaseFactory):

    def __init__(self):
        super().__init__(dict)

    def create(self, **kwargs):
        return kwargs


class TestBaseFactory(TestCase):

    def setUp(self):
        self.factory = DummyFactory()

    def test_create_batch_invalid_size_type_string(self):
        with self.assertRaises(TypeError):
            self.factory.create_batch(size="3")

    def test_create_batch_invalid_size_type_float(self):
        with self.assertRaises(TypeError):
            self.factory.create_batch(size=3.5)

    def test_create_batch_invalid_size_type_true(self):
        with self.assertRaises(TypeError):
            self.factory.create_batch(size=True)

    def test_create_batch_invalid_size_type_false(self):
        with self.assertRaises(TypeError):
            self.factory.create_batch(size=False)

    def test_create_batch_invalid_size_type_none(self):
        with self.assertRaises(TypeError):
            self.factory.create_batch(size=None)

    def test_create_batch_invalid_size_zero(self):
        with self.assertRaises(ValueError):
            self.factory.create_batch(size=0)

    def test_create_batch_invalid_size_minus_one(self):
        with self.assertRaises(ValueError):
            self.factory.create_batch(size=-1)

    def test_create_batch_invalid_size_minus_five(self):
        with self.assertRaises(ValueError):
            self.factory.create_batch(size=-5)

    def test_create_batch_invalid_list_length_two(self):
        with self.assertRaises(ValueError):
            self.factory.create_batch(
                size=3,
                name=["Lenovo", "Dell"],
            )

    def test_create_batch_invalid_list_length_four(self):
        with self.assertRaises(ValueError):
            self.factory.create_batch(
                size=3,
                name=["Lenovo", "Dell", "HP", "Acer"],
            )

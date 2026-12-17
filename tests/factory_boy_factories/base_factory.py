import factory

class FactoryBoyBaseFactory(factory.django.DjangoModelFactory):

    @classmethod
    def create_batch(cls, size, **kwargs):
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            raise ValueError("Batch size must be a positive integer.")

        return super().create_batch(size, **kwargs)
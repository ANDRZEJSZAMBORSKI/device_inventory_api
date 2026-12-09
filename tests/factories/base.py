class BaseFactory:

    def __init__(self, model):
        self.model = model

    def create(self, **kwargs):
        raise NotImplementedError

    def create_batch(self, size=1, **kwargs):
        if isinstance(size, bool) or not isinstance(size, int):
            raise TypeError("size must be an integer")
        if size <= 0:
            raise ValueError("size must be positive")

        for field, value in kwargs.items():
            if isinstance(value, list) and len(value) != size:
                raise ValueError(
                    f"Field '{field}' must contain exactly {size} values."
                )

        objects = []

        for index in range(size):
            fields = {
                field: value[index] if isinstance(value, list) else value
                for field, value in kwargs.items()
            }

            objects.append(self.create(**fields))

        return objects

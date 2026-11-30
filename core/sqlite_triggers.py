from django.db import models
from django.db import connections
from django.db.models.signals import post_migrate
from core.models import BaseModel


def get_normalized_text_fields(model):
    if not issubclass(model, BaseModel):
        return []

    return [
        field.column
        for field in model._meta.concrete_fields
        if isinstance(field, (models.CharField, models.TextField))
    ]

def create_normalization_triggers(model, connection):
    if connection.vendor != "sqlite":
        return

    text_fields = get_normalized_text_fields(model)

    if not text_fields:
        return

    table = connection.ops.quote_name(model._meta.db_table)
    pk_column = connection.ops.quote_name(model._meta.pk.column)

    assignments = ", ".join(
        f"{connection.ops.quote_name(field)} = "
        f"normalize_text(NEW.{connection.ops.quote_name(field)})"
        for field in text_fields
    )

    condition = " OR ".join(
        f"NEW.{connection.ops.quote_name(field)} IS NOT "
        f"normalize_text(NEW.{connection.ops.quote_name(field)})"
        for field in text_fields
    )

    verification_condition = " OR ".join(
        f"{connection.ops.quote_name(field)} IS NOT "
        f"normalize_text({connection.ops.quote_name(field)})"
        for field in text_fields
    )

    trigger_events = ("INSERT", "UPDATE")

    with connection.cursor() as cursor:
        for event in trigger_events:
            trigger_name = connection.ops.quote_name(
                f"{model._meta.db_table}_normalize_{event.lower()}"
            )

            cursor.execute(
                f"""
                CREATE TRIGGER IF NOT EXISTS {trigger_name}
                AFTER {event} ON {table}
                FOR EACH ROW
                WHEN {condition}
                BEGIN
                    UPDATE {table}
                    SET {assignments}
                    WHERE {pk_column} = NEW.{pk_column};
                    SELECT CASE
                        WHEN EXISTS (
                            SELECT 1
                            FROM {table}
                            WHERE {pk_column} = NEW.{pk_column}
                            AND ({verification_condition})
                        )
                        THEN RAISE(ABORT, 'Normalization failed')
                    END;
                END;
                """
            )

def create_normalization_triggers_after_migrate(sender, using, **kwargs):
    connection = connections[using]

    if connection.vendor != "sqlite":
        return

    for model in sender.get_models():
        if model._meta.abstract:
            continue

        if issubclass(model, BaseModel):
            create_normalization_triggers(model, connection)



from django.db import migrations


def create_normalize_text(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("""
        CREATE OR REPLACE FUNCTION normalize_text(input_text TEXT)
        RETURNS TEXT
        LANGUAGE SQL
        IMMUTABLE
        PARALLEL SAFE
        AS $$
            SELECT CASE
                WHEN input_text IS NULL THEN NULL
                ELSE btrim(
                    regexp_replace(
                        translate(
                            input_text,
                            concat(
                                chr(9), chr(10), chr(11), chr(12), chr(13),
                                chr(32), chr(133), chr(160), chr(5760),
                                chr(8192), chr(8193), chr(8194), chr(8195),
                                chr(8196), chr(8197), chr(8198), chr(8199),
                                chr(8200), chr(8201), chr(8202),
                                chr(8232), chr(8233), chr(8239), chr(8287),
                                chr(12288)
                            ),
                            repeat(' ', 25)
                        ),
                        ' +',
                        ' ',
                        'g'
                    ),
                    ' '
                )
            END;
        $$;
    """)


def drop_normalize_text(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute(
        "DROP FUNCTION IF EXISTS normalize_text(TEXT);"
    )


class Migration(migrations.Migration):

    dependencies = [
        ('inventory', '0002_create_device_counter'),
    ]

    operations = [
        migrations.RunPython(
            create_normalize_text,
            drop_normalize_text,
        ),
    ]

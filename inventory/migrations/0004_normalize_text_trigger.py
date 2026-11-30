from django.db import migrations


def create_normalize_text_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("""
                            CREATE OR REPLACE FUNCTION normalize_table_text_fields()
                            RETURNS TRIGGER
                            LANGUAGE plpgsql
                            AS $$
                            DECLARE
                                row_data JSONB;
                                column_info RECORD;
                            BEGIN
                                row_data := to_jsonb(NEW);

                                FOR column_info IN
                                    SELECT
                                        a.attname,
                                        t.typname
                                    FROM pg_attribute AS a
                                    JOIN pg_type AS t
                                        ON t.oid = a.atttypid
                                    WHERE a.attrelid = TG_RELID
                                    AND a.attnum > 0
                                    AND NOT a.attisdropped
                                    AND t.typname IN ('varchar', 'text')
                                LOOP
                                    row_data := jsonb_set(
                                        row_data,
                                        ARRAY[column_info.attname],
                                        COALESCE(
                                            to_jsonb(
                                                normalize_text(
                                                    row_data ->> column_info.attname
                                                )
                                            ),
                                            'null'::jsonb
                                        )
                                    );
                                END LOOP;

                                RETURN jsonb_populate_record(NEW, row_data);
                            END;
                            $$;
                            """
                            )

def drop_normalize_text_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute(
        "DROP FUNCTION IF EXISTS normalize_table_text_fields();"
    )


def create_manufacturer_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("""
        CREATE TRIGGER manufacturer_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_manufacturer
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

def drop_manufacturer_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS manufacturer_normalize_text
        ON inventory_manufacturer;
    """)

class Migration(migrations.Migration):

    dependencies = [
        ('inventory', '0003_create_normalize_text_function'),
    ]

    operations = [
        migrations.RunPython(
            create_normalize_text_trigger,
            drop_normalize_text_trigger,
        ),

  
        migrations.RunPython(
            create_manufacturer_trigger,
            drop_manufacturer_trigger,
        ),
    
    ]

    
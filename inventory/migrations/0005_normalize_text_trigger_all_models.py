from django.db import migrations

def create_all_models_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("""
        CREATE TRIGGER category_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_category
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

    schema_editor.execute("""
        CREATE TRIGGER office_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_office
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

    schema_editor.execute("""
        CREATE TRIGGER department_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_department
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

    schema_editor.execute("""
        CREATE TRIGGER employee_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_employee
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

    schema_editor.execute("""
        CREATE TRIGGER device_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_device
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

    schema_editor.execute("""
        CREATE TRIGGER assignment_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_assignment
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

    schema_editor.execute("""
        CREATE TRIGGER firmwareupdate_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_firmwareupdate
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

    schema_editor.execute("""
        CREATE TRIGGER maintenance_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_maintenance
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

    schema_editor.execute("""
        CREATE TRIGGER devicehistory_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_devicehistory
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

    schema_editor.execute("""
        CREATE TRIGGER employeehistory_normalize_text
        BEFORE INSERT OR UPDATE
        ON inventory_employeehistory
        FOR EACH ROW
        EXECUTE FUNCTION normalize_table_text_fields();
    """)

def drop_all_models_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS category_normalize_text
        ON inventory_category;
    """)

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS office_normalize_text
        ON inventory_office;
    """)

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS department_normalize_text
        ON inventory_department;
    """)

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS employee_normalize_text
        ON inventory_employee;
    """)

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS device_normalize_text
        ON inventory_device;
    """)

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS assignment_normalize_text
        ON inventory_assignment;
    """)

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS firmwareupdate_normalize_text
        ON inventory_firmwareupdate;
    """)

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS maintenance_normalize_text
        ON inventory_maintenance;
    """)

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS devicehistory_normalize_text
        ON inventory_devicehistory;
    """)

    schema_editor.execute("""
        DROP TRIGGER IF EXISTS employeehistory_normalize_text
        ON inventory_employeehistory;
    """)


class Migration(migrations.Migration):

    dependencies = [
        ('inventory', '0004_normalize_text_trigger'),
    ]

    operations = [
        
        migrations.RunPython(
            create_all_models_trigger,
            drop_all_models_trigger,
        ),
    
    ]

    
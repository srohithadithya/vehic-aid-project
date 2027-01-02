from django.db import migrations, models


def normalise_language(apps, schema_editor):
    ServiceBooker = apps.get_model("users", "ServiceBooker")
    ServiceBooker.objects.filter(preferred_language__in=["en-in", "en-IN", ""]).update(preferred_language="en")


class Migration(migrations.Migration):

    dependencies = [("users", "0004_customuser_role")]

    operations = [
        migrations.AlterField(
            model_name="servicebooker",
            name="preferred_language",
            field=models.CharField(default="en", max_length=5),
        ),
        migrations.RunPython(normalise_language, migrations.RunPython.noop),
    ]

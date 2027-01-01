from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounting", "0011_company_singleton_key"),
    ]

    operations = [
        migrations.AddField(
            model_name="unit",
            name="active",
            field=models.BooleanField(default=True),
        ),
    ]

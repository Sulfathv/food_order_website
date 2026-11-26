from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('management_app', '0004_foodcategory_category_image'),
    ]

    operations = [
        migrations.AddField(
            model_name='fooditem',
            name='is_chef_signature',
            field=models.BooleanField(default=False),
        ),
    ]

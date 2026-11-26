from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('management_app', '0003_restauranttable_description_restauranttable_location_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='foodcategory',
            name='category_image',
            field=models.ImageField(blank=True, null=True, upload_to='food_categories/'),
        ),
    ]

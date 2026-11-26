from django.db import models

# Create your models here.



class FoodCategory(models.Model):
    category_name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    category_image = models.ImageField(
        upload_to='food_categories/',
        blank=True,
        null=True
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['category_name']
        verbose_name_plural = 'Food Categories'

    def __str__(self):
        return self.category_name


class FoodItem(models.Model):
    category = models.ForeignKey(
        FoodCategory,
        on_delete=models.PROTECT,
        related_name='food_items'
    )
    food_name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    food_image = models.ImageField(
        upload_to='food_items/',
        blank=True,
        null=True
    )
    price = models.DecimalField(max_digits=10, decimal_places=2,blank=True,null=True)
    is_available = models.BooleanField(default=True)
    is_chef_signature = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['food_name']

    def __str__(self):
        return self.food_name
    
class FoodVariant(models.Model):
    PORTION_CHOICES = [
        ('Quarter', 'Quarter'),
        ('Half', 'Half'),
        ('Full', 'Full'),
        ('Regular', 'Regular'),
    ]

    food_item = models.ForeignKey(
        FoodItem,
        on_delete=models.CASCADE,
        related_name='variants'
    )
    portion = models.CharField(
        max_length=20,
        choices=PORTION_CHOICES
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    class Meta:
        ordering = ['id']
        unique_together = ('food_item', 'portion')

    def __str__(self):
        return f"{self.food_item.food_name} - {self.portion}"




class RestaurantTable(models.Model):

    LOCATION_CHOICES = [
        ('Indoor', 'Indoor'),
        ('Outdoor', 'Outdoor'),
        ('AC', 'AC'),
        ('Non-AC', 'Non-AC'),
    ]

    STATUS_CHOICES = [
        ('Available', 'Available'),
        ('Occupied', 'Occupied'),
        ('Reserved', 'Reserved'),
        ('Maintenance', 'Maintenance'),
    ]

    table_number = models.PositiveIntegerField(
        unique=True
    )

    capacity = models.PositiveIntegerField(
        default=4
    )

    location = models.CharField(
        max_length=20,
        choices=LOCATION_CHOICES,
        default='Indoor'
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Available'
    )

    description = models.TextField(
        blank=True,
        null=True
    )

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ['table_number']

    def __str__(self):
        return f"Table {self.table_number}"

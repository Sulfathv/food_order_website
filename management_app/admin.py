from django.contrib import admin
from .models import FoodCategory,FoodItem,RestaurantTable,FoodVariant

# Register your models here.
admin.site.register(FoodCategory)
admin.site.register(FoodItem)
admin.site.register(RestaurantTable)
admin.site.register(FoodVariant)
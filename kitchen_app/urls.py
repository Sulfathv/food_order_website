from django.urls import path
from . import views

app_name = 'kitchen_app'

urlpatterns = [

    path(
        '',
        views.kitchen_orders,
        name='kitchen_orders'
    ),

    path(
        'kitchen-orders/update/<int:order_id>/',
        views.update_kitchen_order_status,
        name='update_kitchen_order_status'
    ),


]
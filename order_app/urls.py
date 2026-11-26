from django.urls import path
from . import views

app_name = 'order_app'

urlpatterns = [
    path('', views.all_orders, name='all_orders'),
    path(
    'bill/<int:order_id>/',
    views.customer_bill,
    name='customer_bill'
),
path(
    'my-orders/',
    views.customer_my_orders,
    name='customer_my_orders'
),
path(
    'menu/',
    views.customer_food_order,
    name='customer_food_order'
),
path('payments/', views.payment_list, name='payment_list'),

path(
    'payments/record/<int:order_id>/',
    views.record_manual_payment,
    name='record_manual_payment'
),
]

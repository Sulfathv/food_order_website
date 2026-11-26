from django.urls import path
from django.urls import reverse_lazy
from django.contrib.auth import views as auth_views
from . import views
from django.contrib.auth.tokens import default_token_generator
app_name= 'management_app'

urlpatterns = [
    path('staff-login/', views.staff_login, name='staff_login'),
    path('staff-setup/', views.initial_staff_setup, name='staff_setup'),
    path('staff-setup/welcome/', views.staff_signup, name='staff_signup'),
    path('staff-logout/', views.staff_logout, name='staff_logout'),
    path('staff-profile/', views.staff_profile, name='staff_profile'),
    path('staff-password-reset/', auth_views.PasswordResetView.as_view(
        template_name='management_app/password_reset_form.html',
        email_template_name='management_app/password_reset_email.html',
        subject_template_name='management_app/password_reset_subject.txt',
        success_url=reverse_lazy('management_app:staff_password_reset_done'),
    ), name='staff_password_reset'),
    path('staff-password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='management_app/password_reset_done.html',
    ), name='staff_password_reset_done'),
   path(
    'staff-password-reset/confirm/<uidb64>/<token>/',
    auth_views.PasswordResetConfirmView.as_view(
        template_name='management_app/password_reset_confirm.html',
        success_url=reverse_lazy(
            'management_app:staff_password_reset_complete'
        ),
        token_generator=default_token_generator,
    ),
    name='staff_password_reset_confirm'
),
    path('staff-password-reset/complete/', auth_views.PasswordResetCompleteView.as_view(
        template_name='management_app/password_reset_complete.html',
    ), name='staff_password_reset_complete'),
    path('', views.dashboard, name='dashboard'),
    path('foods/', views.food_management, name='food_management'),
    path( 'foods/edit/<int:food_id>/',views.edit_food,name='edit_food'),
    path('foods/delete/<int:food_id>/', views.delete_food, name='delete_food'),
    path('foods/availability/<int:food_id>/', views.toggle_food_availability, name='toggle_food_availability'),
    path('foods/add/', views.add_food, name='add_food'),
    path('food-categories/', views.food_categories,name='food_categories'),
    path(
    'categories/toggle/<int:category_id>/',
    views.toggle_category_status,
    name='toggle_category_status'
),
    path(
    'restaurant-tables/',
    views.restaurant_tables,
    name='restaurant_tables'
),

path(
    'restaurant-tables/add/',
    views.add_restaurant_table,
    name='add_restaurant_table'
),

path(
    'restaurant-tables/edit/<int:table_id>/',
    views.edit_restaurant_table,
    name='edit_restaurant_table'
),

path(
    'restaurant-tables/delete/<int:table_id>/',
    views.delete_restaurant_table,
    name='delete_restaurant_table'
),

path(
    'restaurant-tables/status/<int:table_id>/',
    views.update_table_status,
    name='update_table_status'
),
path('reports/', views.sales_report, name='sales_report'),

]

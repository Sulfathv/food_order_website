from datetime import datetime, time, timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.contrib import messages
from django.db import transaction
from django.db.models import Sum, Count, Q
from django.conf import settings
from django.contrib.auth import (
    get_user_model,
    login,
    logout,
    update_session_auth_hash,
)
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.admin.views.decorators import staff_member_required
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.cache import never_cache

from .forms import (
    RestaurantTableForm,
    StaffCredentialsForm,
    InitialStaffSetupForm,
)
from .models import FoodCategory, FoodItem, RestaurantTable, FoodVariant
from order_app.models import Order
from collections import defaultdict
from decimal import Decimal

@never_cache
@ensure_csrf_cookie
def staff_login(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('management_app:dashboard')
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.get_user()
        if user.is_staff:
            login(request, user)
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
                return redirect(next_url)
            return redirect('management_app:dashboard')
        form.add_error(None, 'This account does not have staff access.')
    elif request.method == 'POST':
        User = get_user_model()
        submitted_username = request.POST.get(User.USERNAME_FIELD, '').strip()
        submitted_password = request.POST.get('password', '')
        no_staff_account = not User.objects.filter(is_staff=True).exists()
        matches_default = (
            submitted_username == settings.DEFAULT_STAFF_USERNAME
            and submitted_password == settings.DEFAULT_STAFF_PASSWORD
        )
        matching_user = User.objects.filter(
            **{User.USERNAME_FIELD: submitted_username}
        ).first() if submitted_username else None
        if no_staff_account and matches_default:
            if matching_user:
                form.add_error(None, 'The configured default username is already in use. Change FOOD_ORDER_DEFAULT_USERNAME in settings or create a staff account.')
            else:
                with transaction.atomic():
                    user = User.objects.create_superuser(
                        username=settings.DEFAULT_STAFF_USERNAME,
                        email='',
                        password=settings.DEFAULT_STAFF_PASSWORD,
                    )
                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                messages.info(request, 'You are using the default staff credentials. Set your own username and password now.')
                return redirect('management_app:staff_profile')
        elif (
            matching_user
            and matching_user.is_staff
            and submitted_username == settings.DEFAULT_STAFF_USERNAME
            and submitted_password == settings.DEFAULT_STAFF_PASSWORD
            and matching_user.check_password(settings.LEGACY_DEFAULT_STAFF_PASSWORD)
        ):
            matching_user.set_password(settings.DEFAULT_STAFF_PASSWORD)
            matching_user.save(update_fields=['password'])
            login(request, matching_user, backend='django.contrib.auth.backends.ModelBackend')
            messages.info(request, 'You are using the default staff credentials. Set your own username and password now.')
            return redirect('management_app:staff_profile')
    return render(request, 'management_app/staff_login.html', {
        'form': form,
    })


@never_cache
@ensure_csrf_cookie
def initial_staff_setup(request):
    User = get_user_model()
    if User.objects.filter(is_staff=True).exists():
        messages.info(request, 'Staff setup is closed because a staff account already exists.')
        return redirect('management_app:staff_login')
    return render(request, 'management_app/staff_signup_start.html')


@never_cache
@ensure_csrf_cookie
def staff_signup(request):
    User = get_user_model()
    if User.objects.filter(is_staff=True).exists():
        messages.info(request, 'Staff setup is closed because a staff account already exists.')
        return redirect('management_app:staff_login')
    form = InitialStaffSetupForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        if User.objects.filter(is_staff=True).exists():
            messages.info(request, 'Staff setup is closed because a staff account already exists.')
            return redirect('management_app:staff_login')
        user = form.save(commit=False)
        user.is_staff = True
        user.is_superuser = True
        user.save()
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        messages.success(request, 'Welcome! Your staff account is ready.')
        return redirect('management_app:dashboard')
    return render(request, 'management_app/staff_setup.html', {'form': form})


@staff_member_required(login_url='management_app:staff_login')
@never_cache
@ensure_csrf_cookie
def staff_logout(request):
    if request.method == 'POST':
        if request.user.check_password(request.POST.get('password', '')):
            logout(request)
            return redirect('management_app:staff_login')
        messages.error(request, 'Password is incorrect. You are still signed in.')
    return render(request, 'management_app/staff_logout_confirm.html')


@staff_member_required(login_url='management_app:staff_login')
def staff_profile(request):
    form = StaffCredentialsForm(request.POST or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        request.user.username = form.cleaned_data['username']
        request.user.email = form.cleaned_data['email']
        request.user.set_password(form.cleaned_data['new_password'])
        request.user.save(update_fields=['username', 'email', 'password'])
        update_session_auth_hash(request, request.user)
        messages.success(request, 'Your username and password have been updated.')
        return redirect('management_app:dashboard')
    return render(request, 'management_app/staff_profile.html', {'form': form})



@staff_member_required(login_url='management_app:staff_login')
def dashboard(request):

    today = timezone.localdate()
    today_orders = Order.objects.filter(order_date__date=today)
    live_orders = Order.objects.exclude(
        status__in=['Served', 'Cancelled']
    )
    recent_orders = Order.objects.select_related(
        'customer', 'table'
    ).order_by('-order_date')[:6]
    sales_today = today_orders.exclude(status='Cancelled').aggregate(
        total=Sum('total_amount')
    )['total'] or 0

    order_trend = []
    for days_ago in range(6, -1, -1):
        trend_day = today - timedelta(days=days_ago)
        order_trend.append({
            'label': trend_day.strftime('%a'),
            'date': trend_day,
            'count': Order.objects.filter(
                order_date__date=trend_day
            ).exclude(status='Cancelled').count(),
        })
    trend_max = max((day['count'] for day in order_trend), default=0)
    for day in order_trend:
        day['height'] = round(day['count'] / trend_max * 100) if trend_max else 0

    context = {
        'total_foods': FoodItem.objects.count(),
        'available_foods': FoodItem.objects.filter(
            is_available=True
        ).count(),
        'unavailable_foods': FoodItem.objects.filter(
            is_available=False
        ).count(),
        'total_categories': FoodCategory.objects.count(),
        'total_tables': RestaurantTable.objects.filter(
            is_active=True
        ).count(),
        'occupied_tables': RestaurantTable.objects.filter(
            is_active=True, status='Occupied'
        ).count(),
        'total_orders': Order.objects.count(),
        'today_orders': today_orders.count(),
        'pending_orders': Order.objects.filter(status='Pending').count(),
        'preparing_orders': Order.objects.filter(status='Preparing').count(),
        'ready_orders': Order.objects.filter(status='Ready').count(),
        'served_orders': Order.objects.filter(status='Served').count(),
        'active_orders': live_orders.count(),
        'sales_today': sales_today,
        'recent_orders': recent_orders,
        'order_trend': order_trend,
        'today': today,
    }

    return render(
        request,
        'management_app/dashbord.html',
        context
    )

@staff_member_required(login_url='management_app:staff_login')
def food_management(request):

    if request.method == 'POST':

        action = request.POST.get('action')

        # Add Category
        if action == 'add_category':
            category_name = request.POST.get(
                'category_name', ''
            ).strip()
            category_image = request.FILES.get('category_image')
            category_description = request.POST.get('category_description', '').strip()

            if category_name:
                category, created = FoodCategory.objects.get_or_create(
                    category_name=category_name,
                    defaults={
                        'category_image': category_image,
                        'description': category_description,
                    }
                )
                if created:
                    messages.success(request, 'Category added successfully!')
                else:
                    messages.warning(request, 'This category already exists!')
            else:
                messages.error(
                    request, 'Please enter category name.'
                )

            return redirect('management_app:food_management')

        # Add Food
        elif action == 'add_food':

            food_name = request.POST.get('food_name', '').strip()
            category_id = request.POST.get('category')
            description = request.POST.get('description', '')
            food_image = request.FILES.get('food_image')

            category = FoodCategory.objects.filter(
                id=category_id,
                is_active=True
            ).first()

            if not food_name or not category:
                messages.error(
                    request, 'Enter food name and select category.'
                )
                return redirect('management_app:food_management')

            single_price = request.POST.get('single_price') or None
            is_chef_signature = request.POST.get('is_chef_signature') == 'on'

            if is_chef_signature and (not description.strip() or not food_image or not single_price):
                messages.error(
                    request,
                    'A Chef’s Signature dish needs a photo, description and price.'
                )
                return redirect('management_app:food_management')

            food = FoodItem.objects.create(
                food_name=food_name,
                category=category,
                description=description,
                food_image=food_image,
                price=single_price,
                is_available=True,
                is_chef_signature=is_chef_signature,
            )
            if is_chef_signature:
                FoodItem.objects.exclude(pk=food.pk).update(is_chef_signature=False)

            # Save portion prices
            portion_fields = {
                'quarter_price': 'Quarter',
                'half_price': 'Half',
                'full_price': 'Full',
                'single_price': 'Regular',
                
            }

            for field, portion in portion_fields.items():
                price = request.POST.get(field)

                if price:
                    FoodVariant.objects.create(
                        food_item=food,
                        portion=portion,
                        price=price
                    )

            messages.success(request, 'Food added successfully!')
            return redirect('management_app:food_management')

    foods = FoodItem.objects.select_related(
        'category'
    ).prefetch_related('variants')

    categories = FoodCategory.objects.filter(is_active=True)
    filter_categories = FoodCategory.objects.all()

    return render(
        request,
        'management_app/food_management.html',
        {
            'foods': foods,
            'categories': categories,
            'filter_categories': filter_categories,
            'available_foods': foods.filter(is_available=True).count(),
        }
    )


# Edit Food
@staff_member_required(login_url='management_app:staff_login')
def edit_food(request, food_id):

    food = get_object_or_404(FoodItem, id=food_id)

    if request.method == 'POST':

        food_name = request.POST.get('food_name', '').strip()
        category_id = request.POST.get('category')

        category = FoodCategory.objects.filter(
            id=category_id,
            is_active=True
        ).first()

        if not food_name or not category:
            messages.error(request, 'Please enter valid food details.')
            return redirect('management_app:food_management')

        food.food_name = food_name
        food.category = category
        food.description = request.POST.get('description', '')

        if request.FILES.get('food_image'):
            food.food_image = request.FILES['food_image']

        single_price = request.POST.get('single_price') or None
        food.price = single_price
        food.is_chef_signature = request.POST.get('is_chef_signature') == 'on'

        if food.is_chef_signature and (
            not food.description.strip() or not food.food_image or not single_price
        ):
            messages.error(
                request,
                'A Chef’s Signature dish needs a photo, description and price.'
            )
            return redirect('management_app:food_management')

        if food.is_chef_signature:
            FoodItem.objects.exclude(pk=food.pk).update(is_chef_signature=False)

        food.save()

        portion_fields = {
            'quarter_price': 'Quarter',
            'half_price': 'Half',
            'full_price': 'Full',
            'single_price': 'Regular',
        }

        for field, portion in portion_fields.items():

            price = request.POST.get(field)

            if price:
                FoodVariant.objects.update_or_create(
                    food_item=food,
                    portion=portion,
                    defaults={'price': price}
                )
            else:
                FoodVariant.objects.filter(
                    food_item=food,
                    portion=portion
                ).delete()

        messages.success(request, 'Food updated successfully!')

    return redirect('management_app:food_management')


# Delete Food
@staff_member_required(login_url='management_app:staff_login')
def delete_food(request, food_id):

    if request.method == 'POST':

        food = get_object_or_404(FoodItem, id=food_id)
        food.delete()

        messages.success(request, 'Food deleted successfully!')

    return redirect('management_app:food_management')


@staff_member_required(login_url='management_app:staff_login')
def toggle_food_availability(request, food_id):
    if request.method == 'POST':
        food = get_object_or_404(FoodItem, id=food_id)
        food.is_available = not food.is_available
        food.save(update_fields=['is_available', 'updated_at'])
        state = 'available' if food.is_available else 'unavailable'
        messages.success(request, f'{food.food_name} is now {state}.')

    return redirect('management_app:food_management')

@staff_member_required(login_url='management_app:staff_login')
def add_food(request):

    categories = FoodCategory.objects.filter(is_active=True)

    if request.method == 'POST':

        action = request.POST.get('action')

        # ADD CATEGORY
        if action == 'add_category':

            category_name = request.POST.get(
                'category_name', ''
            ).strip()
            category_image = request.FILES.get('category_image')
            category_description = request.POST.get('category_description', '').strip()

            if category_name:
                category, created = FoodCategory.objects.get_or_create(
                    category_name=category_name,
                    defaults={
                        'category_image': category_image,
                        'description': category_description,
                    }
                )
                if created:
                    messages.success(request, 'Category added successfully!')
                else:
                    messages.warning(request, 'This category already exists!')
            else:
                messages.error(
                    request,
                    'Enter category name.'
                )

            return redirect('management_app:add_food')

        # ADD FOOD
        elif action == 'add_food':

            food_name = request.POST.get(
                'food_name', ''
            ).strip()

            category_id = request.POST.get('category')
            description = request.POST.get('description', '')
            food_image = request.FILES.get('food_image')

            category = FoodCategory.objects.filter(
                id=category_id,
                is_active=True
            ).first()

            if not food_name or not category:
                messages.error(
                    request,
                    'Enter food name and select category.'
                )
                return redirect('management_app:add_food')

            single_price = request.POST.get('single_price') or None
            is_chef_signature = request.POST.get('is_chef_signature') == 'on'

            if is_chef_signature and (not description.strip() or not food_image or not single_price):
                messages.error(
                    request,
                    'A Chef’s Signature dish needs a photo, description and price.'
                )
                return redirect('management_app:add_food')

            food = FoodItem.objects.create(
                food_name=food_name,
                category=category,
                description=description,
                food_image=food_image,
                price=single_price,
                is_available=True,
                is_chef_signature=is_chef_signature,
            )
            if is_chef_signature:
                FoodItem.objects.exclude(pk=food.pk).update(is_chef_signature=False)

            # SAVE FOOD VARIANTS
            portion_fields = {
                'quarter_price': 'Quarter',
                'half_price': 'Half',
                'full_price': 'Full',
                'single_price': 'Regular',
            }

            for field, portion in portion_fields.items():

                price = request.POST.get(field)

                if price:
                    FoodVariant.objects.create(
                        food_item=food,
                        portion=portion,
                        price=price
                    )

            messages.success(
                request,
                'Food added successfully!'
            )

            return redirect('management_app:food_management')

    return render(
        request,
        'management_app/add_food.html',
        {'categories': categories}
    )


@staff_member_required(login_url='management_app:staff_login')
def food_categories(request):

    if request.method == 'POST':

        category_name = request.POST.get(
            'category_name', ''
        ).strip()
        category_image = request.FILES.get('category_image')
        category_description = request.POST.get('category_description', '').strip()

        if category_name:

            category, created = FoodCategory.objects.get_or_create(
                category_name=category_name,
                defaults={
                    'category_image': category_image,
                    'description': category_description,
                }
            )

            if created:
                messages.success(
                    request,
                    'Category added successfully!'
                )
            else:
                messages.warning(
                    request,
                    'This category already exists!'
                )

        else:
            messages.error(
                request,
                'Please enter category name.'
            )

        return redirect('management_app:food_categories')

    categories = FoodCategory.objects.annotate(
    food_count=Count('food_items')
).order_by('id')
    context = {
        'categories': categories,
        'total_categories': categories.count(),
        'active_categories': categories.filter(
            is_active=True
        ).count(),
        'inactive_categories': categories.filter(
            is_active=False
        ).count(),
    }

    return render(
        request,
        'management_app/food_categories.html',
        context
    )
@staff_member_required(login_url='management_app:staff_login')
def toggle_category_status(request, category_id):
    category = get_object_or_404(FoodCategory, id=category_id)

    category.is_active = not category.is_active
    category.save()

    return redirect('management_app:food_categories')
# Restaurant Tables List
@staff_member_required(login_url='management_app:staff_login')
def restaurant_tables(request):

    tables = RestaurantTable.objects.filter(
        is_active=True
    ).order_by('table_number')

    context = {
        'tables': tables,
        'total_tables': tables.count(),
        'available_tables': tables.filter(status='Available').count(),
        'occupied_tables': tables.filter(status='Occupied').count(),
        'reserved_tables': tables.filter(status='Reserved').count(),
        'maintenance_tables': tables.filter(status='Maintenance').count(),
    }

    return render(
        request,
        'management_app/restaurant_tables.html',
        context
    )


# Add Restaurant Table
@staff_member_required(login_url='management_app:staff_login')
def add_restaurant_table(request):

    if request.method == 'POST':
        form = RestaurantTableForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, 'Table added successfully!')
            return redirect('management_app:restaurant_tables')

        messages.error(request, 'Please correct the errors.')

    else:
        form = RestaurantTableForm()

    return render(
        request,
        'management_app/table_form.html',
        {
            'form': form,
            'title': 'Add Restaurant Table',
        }
    )


# Edit Restaurant Table
@staff_member_required(login_url='management_app:staff_login')
def edit_restaurant_table(request, table_id):

    table = get_object_or_404(
        RestaurantTable,
        id=table_id,
        is_active=True
    )

    if request.method == 'POST':
        form = RestaurantTableForm(
            request.POST,
            instance=table
        )

        if form.is_valid():
            form.save()
            messages.success(request, 'Table updated successfully!')
            return redirect('management_app:restaurant_tables')

        messages.error(request, 'Please correct the errors.')

    else:
        form = RestaurantTableForm(instance=table)

    return render(
        request,
        'management_app/table_form.html',
        {
            'form': form,
            'title': 'Edit Restaurant Table',
        }
    )


# Delete Restaurant Table
@staff_member_required(login_url='management_app:staff_login')
def delete_restaurant_table(request, table_id):

    table = get_object_or_404(
        RestaurantTable,
        id=table_id,
        is_active=True
    )

    if request.method == 'POST':
        table.is_active = False
        table.save(update_fields=['is_active'])

        messages.success(request, 'Table deleted successfully!')

    return redirect('management_app:restaurant_tables')


# Update Table Status
@staff_member_required(login_url='management_app:staff_login')
def update_table_status(request, table_id):

    table = get_object_or_404(
        RestaurantTable,
        id=table_id,
        is_active=True
    )

    if request.method == 'POST':
        new_status = request.POST.get('status')

        valid_statuses = dict(
            RestaurantTable.STATUS_CHOICES
        )

        if new_status in valid_statuses:
            table.status = new_status
            table.save(update_fields=['status'])
            messages.success(request, 'Table status updated!')
        else:
            messages.error(request, 'Invalid table status.')

    return redirect('management_app:restaurant_tables')

#sales report view
@staff_member_required(login_url='management_app:staff_login')
def sales_report(request):
    today = timezone.localdate()

    start_date = request.GET.get(
        'start_date',
        today.replace(day=1).strftime('%Y-%m-%d')
    )
    end_date = request.GET.get(
        'end_date',
        today.strftime('%Y-%m-%d')
    )

    start = datetime.combine(
        datetime.strptime(start_date, '%Y-%m-%d').date(),
        time.min
    )
    end = datetime.combine(
        datetime.strptime(end_date, '%Y-%m-%d').date(),
        time.max
    )

    start = timezone.make_aware(start)
    end = timezone.make_aware(end)

    orders = Order.objects.filter(
        order_date__gte=start,
        order_date__lte=end
    ).exclude(status='Cancelled')

    total_orders = orders.count()

    total_revenue = orders.aggregate(
        total=Sum('total_amount')
    )['total'] or 0

    paid_orders = orders.filter(
        payment_status='Paid'
    ).count()

    pending_orders = orders.filter(
        Q(payment_status='Pending') |
        Q(payment_status='Partial')
    ).count()

    # Daily sales calculation
    daily_sales_data = defaultdict(
        lambda: {
            'total_sales': Decimal('0.00'),
            'order_count': 0
        }
    )

    for order in orders.only('order_date', 'total_amount'):
        sale_date = timezone.localtime(order.order_date).date()

        daily_sales_data[sale_date]['total_sales'] += (
            order.total_amount or Decimal('0.00')
        )

        daily_sales_data[sale_date]['order_count'] += 1

    daily_sales = [
        {
            'sale_date': sale_date,
            'total_sales': data['total_sales'],
            'order_count': data['order_count']
        }
        for sale_date, data in sorted(daily_sales_data.items())
    ]

    context = {
        'start_date': start_date,
        'end_date': end_date,
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'paid_orders': paid_orders,
        'pending_orders': pending_orders,
        'daily_sales': daily_sales,
    }

    return render(
        request,
        'management_app/sales_report.html',
        context
    )

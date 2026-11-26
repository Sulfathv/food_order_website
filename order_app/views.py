

# Create your views here.

from django.shortcuts import render,redirect, get_object_or_404
from django.db.models import Q
from django.db import models
from django.contrib import messages
from django.db import transaction
from decimal import Decimal
import uuid
from datetime import timedelta
from django.utils import timezone
from management_app.models import FoodItem, FoodCategory, RestaurantTable
from .models import Order,OrderItem, Customer,Payment
from django.contrib.admin.views.decorators import staff_member_required


def customer_food_order(request):

    categories = FoodCategory.objects.filter(
        is_active=True
    )

    foods = FoodItem.objects.filter(
        category__is_active=True
    ).select_related('category')

    chef_signature = FoodItem.objects.filter(
        is_chef_signature=True,
        is_available=True,
        category__is_active=True,
    ).select_related('category').first()

    tables = RestaurantTable.objects.all()

    context = {
        'categories': categories,
        'foods': foods,
        'chef_signature': chef_signature,
        'tables': tables,
    }

    if request.method == 'POST':

        customer_name = request.POST.get('customer_name', '').strip()
        phone = request.POST.get('phone', '').strip()
        table_id = request.POST.get('table')
        food_ids = request.POST.getlist('food_id')
        
        if not customer_name or not phone or not food_ids:
            messages.error(request, 'Please complete customer details and select food.')
            return render(request, 'orders_app/customer_food_order.html', context)

        try:
            with transaction.atomic():

                customer, created = Customer.objects.get_or_create(
                    phone=phone,
                    defaults={'customer_name': customer_name}
                )

                if not created and customer.customer_name != customer_name:
                    customer.customer_name = customer_name
                    customer.save(update_fields=['customer_name'])

                table = None
                if table_id:
                    table = RestaurantTable.objects.get(id=table_id)

                order = Order.objects.create(
                    order_number='ORD-' + uuid.uuid4().hex[:10].upper(),
                    customer=customer,
                    table=table,
                    status='Pending',
                    payment_status='Pending',
                    total_amount=Decimal('0.00')
                )

                total = Decimal('0.00')

                for food_id in food_ids:

                    food = FoodItem.objects.get(
                        id=food_id,
                        category__is_active=True
                    )

                    quantity = int(
                        request.POST.get(f'quantity_{food_id}', 1)
                    )

                    if quantity < 1:
                        raise ValueError('Invalid food quantity.')

                    if food.price is None or food.price <= 0:
                        raise ValueError('Invalid food price.')

                    subtotal = food.price * quantity

                    OrderItem.objects.create(
                        order=order,
                        food_item=food,
                        quantity=quantity,
                        unit_price=food.price,
                        subtotal=subtotal
                    )

                    total += subtotal

                order.total_amount = total
                order.save(update_fields=['total_amount'])

            return redirect(
                'order_app:customer_bill',
                order_id=order.id
            )

        except (FoodItem.DoesNotExist, RestaurantTable.DoesNotExist, ValueError):
            messages.error(request, 'Invalid food, quantity or table selection.')
            return render(request, 'orders_app/customer_food_order.html', context)

    return render(
        request,
        'orders_app/customer_food_order.html',
        context
    )



@staff_member_required(login_url='management_app:staff_login')
def all_orders(request):
    search = request.GET.get('search', '').strip()

    orders = Order.objects.select_related(
        'customer',
        'table'
    ).prefetch_related(
        'items__food_item'
    ).order_by('-order_date')

    if search:
        orders = orders.filter(
            Q(order_number__icontains=search) |
            Q(customer__customer_name__icontains=search) |
            Q(customer__phone__icontains=search)
        )

    context = {
        'orders': orders,
        'search': search,
        'total_orders': orders.count(),
    }

    return render(
        request,
        'orders_app/all_order.html',
        context
    )
#billing
def customer_bill(request, order_id):

  order = get_object_or_404(
        Order.objects.select_related(
            'customer',
            'table'
        ).prefetch_related(
            'items__food_item'
        ),
        id=order_id
    )
  now = timezone.now()

    # Pending -> Preparing (5 minutes)
  if (
        order.status == 'Pending'
        and order.status_updated_at <= now - timedelta(minutes=5)
    ):
        order.status = 'Preparing'
        order.status_updated_at = now

        order.save(update_fields=[
            'status',
            'status_updated_at'
        ])

    # Preparing -> Ready (4 minutes)
  elif (
        order.status == 'Preparing'
        and order.status_updated_at <= now - timedelta(minutes=4)
    ):
        order.status = 'Ready'
        order.status_updated_at = now

        order.save(update_fields=[
            'status',
            'status_updated_at'
        ])

  context = {
        'order': order,
        'items': order.items.all(),
        'total_amount': order.total_amount,
    }

  return render(
        request,
        'orders_app/customer_bill.html',
        context
    )

#customer_order_veiw

def customer_my_orders(request):

    orders = Order.objects.none()
    phone = ''
    cancel_message = ''

    if request.method == 'POST':

        phone = request.POST.get('phone', '').strip()

        # Cancel order
        if request.POST.get('action') == 'cancel':

            order_id = request.POST.get('order_id')

            if phone and order_id:

                with transaction.atomic():

                    order = Order.objects.select_for_update().filter(
                        id=order_id,
                        customer__phone=phone
                    ).first()

                    if order:

                        if order.status == 'Pending':
                            order.status = 'Cancelled'
                            order.save(update_fields=['status'])

                            cancel_message = 'Your order has been cancelled successfully.'

                        else:
                            cancel_message = 'Sorry! Only pending orders can be cancelled.'

                    else:
                        cancel_message = 'Order not found.'

        # Search orders using phone number
        if phone:

            orders = Order.objects.filter(
                customer__phone=phone
            ).select_related(
                'customer',
                'table'
            ).prefetch_related(
                'items__food_item'
            ).order_by('-order_date')

    context = {
        'orders': orders,
        'phone': phone,
        'cancel_message': cancel_message,
    }

    return render(
        request,
        'orders_app/customer_my_orders.html',
        context
    )




@staff_member_required(login_url='management_app:staff_login')
def payment_list(request):

    orders = Order.objects.select_related(
        'customer',
        'table'
    ).prefetch_related(
        'items__food_item',
        'payments'
    ).order_by('-order_date')

    total_orders = orders.count()

    total_collected = Payment.objects.filter(
        payment_status='Success'
    ).aggregate(
        total=models.Sum('amount')
    )['total'] or Decimal('0.00')

    pending_amount = Decimal('0.00')

    for order in orders:

        order.paid_amount = order.payments.filter(
            payment_status='Success'
        ).aggregate(
            total=models.Sum('amount')
        )['total'] or Decimal('0.00')

        order.balance_amount = max(
            order.total_amount - order.paid_amount,
            Decimal('0.00')
        )

        pending_amount += order.balance_amount

    context = {
        'orders': orders,
        'total_orders': total_orders,
        'total_collected': total_collected,
        'pending_amount': pending_amount,
    }

    return render(
        request,
        'orders_app/payment_list.html',
        context
    )

#payment method
@staff_member_required(login_url='management_app:staff_login')
def record_manual_payment(request, order_id):

    if request.method != 'POST':
        return redirect('order_app:payment_list')

    try:
        with transaction.atomic():

            order = get_object_or_404(
                Order.objects.select_for_update(),
                id=order_id
            )

            paid_amount = Payment.objects.filter(
                order=order,
                payment_status='Success'
            ).aggregate(
                total=models.Sum('amount')
            )['total'] or Decimal('0.00')

            balance = order.total_amount - paid_amount

            amount = Decimal(
                request.POST.get('amount', '0')
            )

            method = request.POST.get('payment_method', '')

            allowed_methods = ['Cash', 'UPI', 'Card']

            if amount <= 0 or amount > balance:
                messages.error(
                    request,
                    'Invalid payment amount.'
                )
                return redirect('order_app:payment_list')

            if method not in allowed_methods:
                messages.error(
                    request,
                    'Please select a valid payment method.'
                )
                return redirect('order_app:payment_list')

            Payment.objects.create(
                order=order,
                amount=amount,
                payment_method=method,
                payment_status='Success',
                paid_at=timezone.now()
            )

            new_paid_amount = paid_amount + amount

            if new_paid_amount >= order.total_amount:
                order.payment_status = 'Paid'
            elif new_paid_amount > 0:
                order.payment_status = 'Partial'
            else:
                order.payment_status = 'Pending'

            order.save(update_fields=['payment_status'])

        messages.success(
            request,
            'Payment recorded successfully!'
        )

    except (ValueError, TypeError, ArithmeticError):
        messages.error(
            request,
            'Invalid payment details.'
        )

    return redirect('order_app:payment_list')


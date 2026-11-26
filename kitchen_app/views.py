
from datetime import timedelta

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils import timezone

from order_app.models import Order
from django.contrib.admin.views.decorators import staff_member_required


@staff_member_required(login_url='management_app:staff_login')
def kitchen_orders(request):

    now = timezone.now()

    # Pending -> Preparing after 2 minutes
    Order.objects.filter(
        status='Pending',
        status_updated_at__lte=now - timedelta(minutes=2)
    ).update(
        status='Preparing',
        status_updated_at=now
    )

    # Preparing -> Ready after 2 minutes
    Order.objects.filter(
        status='Preparing',
        status_updated_at__lte=now - timedelta(minutes=2)
    ).update(
        status='Ready',
        status_updated_at=now
    )

    Order.objects.filter(
            status='Ready',
            status_updated_at__lte=now - timedelta(minutes=1)
        ).update(
            status='Served',
            status_updated_at=now
        )

    # Ready stays Ready until staff clicks Serve

    orders = Order.objects.exclude(
        status='Cancelled'
    ).select_related(
        'customer',
        'table'
    ).prefetch_related(
        'items__food_item'
    ).order_by('-order_date')

    context = {
        'orders': orders,
        'total_orders': orders.count(),
        'pending_orders': orders.filter(status='Pending').count(),
        'preparing_orders': orders.filter(status='Preparing').count(),
        'ready_orders': orders.filter(status='Ready').count(),
        'served_orders': orders.filter(status='Served').count(),
    }

    return render(
        request,
        'kitchen_app/kitchen_orders.html',
        context
    )



@require_POST
@staff_member_required(login_url='management_app:staff_login')
def update_kitchen_order_status(request, order_id):

    order = get_object_or_404(Order, id=order_id)

    new_status = request.POST.get('status')

    # Serve button only when order is Ready
    if new_status == 'Served' and order.status == 'Ready':

        order.status = 'Served'
        order.status_updated_at = timezone.now()

        order.save(update_fields=[
            'status',
            'status_updated_at'
        ])

        messages.success(
            request,
            f'Order {order.order_number} successfully served!'
        )

    else:
        messages.error(
            request,
            'Only Ready orders can be served.'
        )

    return redirect('kitchen_app:kitchen_orders')

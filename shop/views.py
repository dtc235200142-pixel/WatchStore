from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import (
    UserCreationForm, AuthenticationForm
)
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Sum, F, Count, Q
from django.db.models.functions import TruncDate, TruncMonth
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator

from .models import Product, Category, Brand, Order, OrderDetail


# ======================================
# TRANG CHỦ - TÌM KIẾM - PHÂN TRANG
# ======================================

def home(request):

    products = Product.objects.all().order_by('id')
    categories = Category.objects.all()
    brands = Brand.objects.all()

    keyword = request.GET.get('q', '')
    category = request.GET.get('category', '')
    brand = request.GET.get('brand', '')

    # Tìm kiếm sản phẩm
    if keyword:
        products = products.filter(
            name__icontains=keyword
        )

    # Lọc theo danh mục
    if category.isdigit():
        products = products.filter(
            category_id=category
        )

    # Lọc theo thương hiệu
    if brand.isdigit():
        products = products.filter(
            brand_id=brand
        )

    # Phân trang: 8 sản phẩm mỗi trang
    paginator = Paginator(products, 8)

    page_number = request.GET.get('page')

    page_obj = paginator.get_page(page_number)

    # Giữ nguyên điều kiện tìm kiếm
    query_params = request.GET.copy()
    query_params.pop('page', None)

    context = {
        'products': page_obj,
        'page_obj': page_obj,
        'query_params': query_params.urlencode(),
        'categories': categories,
        'brands': brands,
        'keyword': keyword,
        'selected_category': category,
        'selected_brand': brand,
    }

    return render(request, 'home.html', context)


# ======================================
# ĐĂNG KÝ TÀI KHOẢN
# ======================================

def register_view(request):

    if request.method == 'POST':

        form = UserCreationForm(request.POST)

        if form.is_valid():

            form.save()

            messages.success(
                request,
                'Đăng ký thành công!'
            )

            return redirect('login')

    else:

        form = UserCreationForm()

    return render(request, 'register.html', {
        'form': form
    })


# ======================================
# ĐĂNG NHẬP
# ======================================

def login_view(request):

    if request.method == 'POST':

        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():

            user = form.get_user()

            login(request, user)

            # Đăng nhập để tiếp tục thanh toán
            if request.session.pop(
                'checkout_after_login', False
            ):

                return redirect('checkout')

            return redirect('home')

    else:

        form = AuthenticationForm()

    return render(request, 'login.html', {
        'form': form
    })


# ======================================
# ĐĂNG XUẤT
# ======================================

@require_POST
def logout_view(request):

    logout(request)

    return redirect('home')


# ======================================
# THÊM VÀO GIỎ HÀNG - MUA NGAY
# ======================================

@require_POST
def add_to_cart(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id
    )

    action = request.POST.get(
        'action',
        'add_to_cart'
    )

    try:

        quantity = int(
            request.POST.get('quantity', 1)
        )

    except (ValueError, TypeError):

        messages.error(
            request,
            'Số lượng không hợp lệ!'
        )

        return redirect(
            'product_detail',
            product_id=product.id
        )

    if quantity < 1:

        messages.error(
            request,
            'Số lượng phải lớn hơn 0!'
        )

        return redirect(
            'product_detail',
            product_id=product.id
        )

    cart = request.session.get('cart', {})

    key = str(product_id)

    current_quantity = cart.get(key, 0)

    new_quantity = current_quantity + quantity

    # Kiểm tra tồn kho
    if new_quantity > product.stock:

        messages.error(
            request,
            'Số lượng sản phẩm vượt quá tồn kho!'
        )

        return redirect('cart')

    cart[key] = new_quantity

    request.session['cart'] = cart

    messages.success(
        request,
        f'Đã thêm {quantity} sản phẩm '
        f'{product.name} vào giỏ hàng!'
    )

    # Xử lý mua ngay
    if action == 'buy_now':

        if not request.user.is_authenticated:

            request.session[
                'checkout_after_login'
            ] = True

            messages.info(
                request,
                'Vui lòng đăng nhập để tiếp tục thanh toán!'
            )

            return redirect('login')

        return redirect('checkout')

    return redirect('cart')


# ======================================
# HIỂN THỊ GIỎ HÀNG
# ======================================

def cart_view(request):

    cart = request.session.get('cart', {})

    items = []
    total = 0

    for product_id, quantity in cart.items():

        product = Product.objects.filter(
            id=product_id
        ).first()

        if product:

            subtotal = product.price * quantity

            total += subtotal

            items.append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal,
            })

    return render(request, 'cart.html', {
        'items': items,
        'total': total,
    })


# ======================================
# XÓA SẢN PHẨM KHỎI GIỎ HÀNG
# ======================================

@require_POST
def remove_from_cart(request, product_id):

    cart = request.session.get('cart', {})

    key = str(product_id)

    if key in cart:

        del cart[key]

    request.session['cart'] = cart

    return redirect('cart')


# ======================================
# CẬP NHẬT SỐ LƯỢNG SẢN PHẨM
# ======================================

@require_POST
def update_cart(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id
    )

    cart = request.session.get('cart', {})

    key = str(product_id)

    if key not in cart:

        return redirect('cart')

    try:

        quantity = int(
            request.POST.get('quantity', 1)
        )

    except (ValueError, TypeError):

        messages.error(
            request,
            'Số lượng không hợp lệ!'
        )

        return redirect('cart')

    if 1 <= quantity <= product.stock:

        cart[key] = quantity

        request.session['cart'] = cart

    else:

        messages.error(
            request,
            'Số lượng không hợp lệ!'
        )

    return redirect('cart')


# ======================================
# ĐẶT HÀNG - THANH TOÁN
# ======================================

@login_required(login_url='login')
def checkout(request):

    cart = request.session.get('cart', {})

    if not cart:

        messages.error(
            request,
            'Giỏ hàng đang trống!'
        )

        return redirect('cart')

    items = []
    total = 0

    for product_id, quantity in cart.items():

        product = Product.objects.filter(
            id=product_id
        ).first()

        if not product:

            messages.error(
                request,
                'Sản phẩm không còn tồn tại!'
            )

            return redirect('cart')

        subtotal = product.price * quantity

        total += subtotal

        items.append({
            'product': product,
            'quantity': quantity,
            'subtotal': subtotal,
        })

    if request.method == 'POST':

        full_name = request.POST.get(
            'full_name', ''
        ).strip()

        phone = request.POST.get(
            'phone', ''
        ).strip()

        address = request.POST.get(
            'address', ''
        ).strip()

        if not full_name or not phone or not address:

            messages.error(
                request,
                'Vui lòng nhập đầy đủ thông tin!'
            )

            return redirect('checkout')

        try:

            with transaction.atomic():

                order = Order.objects.create(
                    user=request.user,
                    full_name=full_name,
                    phone=phone,
                    address=address,
                    total_amount=0
                )

                total = 0

                for product_id, quantity in sorted(
                    cart.items()
                ):

                    product = (
                        Product.objects
                        .select_for_update()
                        .get(id=product_id)
                    )

                    if quantity < 1 or quantity > product.stock:

                        raise ValueError(
                            f'{product.name} không đủ tồn kho!'
                        )

                    OrderDetail.objects.create(
                        order=order,
                        product=product,
                        quantity=quantity,
                        price=product.price
                    )

                    total += product.price * quantity

                    # Giảm số lượng tồn kho
                    product.stock -= quantity

                    product.save(
                        update_fields=['stock']
                    )

                order.total_amount = total

                order.save(
                    update_fields=['total_amount']
                )

        except (ValueError, Product.DoesNotExist):

            messages.error(
                request,
                'Sản phẩm không còn hoặc không đủ tồn kho!'
            )

            return redirect('cart')

        # Xóa giỏ hàng sau khi đặt hàng
        request.session['cart'] = {}

        messages.success(
            request,
            'Đặt hàng thành công!'
        )

        return redirect(
            'order_success',
            order_id=order.id
        )

    return render(request, 'checkout.html', {
        'items': items,
        'total': total
    })


# ======================================
# ĐẶT HÀNG THÀNH CÔNG
# ======================================

@login_required(login_url='login')
def order_success(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    return render(request, 'order_success.html', {
        'order': order
    })


# ======================================
# LỊCH SỬ ĐƠN HÀNG
# ======================================

@login_required(login_url='login')
def order_history(request):

    orders = Order.objects.filter(
        user=request.user
    ).order_by('-created_at')

    return render(request, 'orders.html', {
        'orders': orders
    })


# ======================================
# HỦY ĐƠN HÀNG - HOÀN LẠI TỒN KHO
# ======================================

@login_required(login_url='login')
@require_POST
def cancel_order(request, order_id):

    with transaction.atomic():

        # Kiểm tra đơn hàng thuộc khách hàng
        order = get_object_or_404(
            Order,
            id=order_id,
            user=request.user
        )

        # Chỉ cập nhật nếu đơn đang chờ xác nhận
        updated = Order.objects.filter(
            id=order.id,
            user=request.user,
            status='pending'
        ).update(
            status='cancelled'
        )

        # Ngăn hủy đơn nhiều lần
        if updated == 0:

            messages.error(
                request,
                'Đơn hàng này không thể hủy!'
            )

            return redirect('orders')

        # Lấy danh sách sản phẩm trong đơn
        order_details = order.details.all().order_by(
            'product_id'
        )

        # Hoàn lại số lượng tồn kho
        for detail in order_details:

            Product.objects.filter(
                id=detail.product_id
            ).update(
                stock=F('stock') + detail.quantity
            )

    messages.success(
        request,
        f'Đã hủy đơn hàng #{order.id} thành công!'
    )

    return redirect('orders')

# ======================================
# DASHBOARD THỐNG KÊ ADMIN
# ======================================

@staff_member_required
def dashboard(request):

    # ==================================
    # 1. DỮ LIỆU ĐƠN HÀNG
    # ==================================

    valid_orders = Order.objects.exclude(
        status='cancelled'
    )

    valid_details = OrderDetail.objects.exclude(
        order__status='cancelled'
    )

    completed_order_list = Order.objects.filter(
        status='completed'
    )

    # ==================================
    # 2. THỐNG KÊ TỔNG QUAN
    # ==================================

    total_products = Product.objects.count()

    total_orders = Order.objects.count()

    total_revenue = valid_orders.aggregate(
        total=Sum('total_amount')
    )['total'] or 0

    completed_revenue = completed_order_list.aggregate(
        total=Sum('total_amount')
    )['total'] or 0

    total_sold = valid_details.aggregate(
        total=Sum('quantity')
    )['total'] or 0

    total_stock = Product.objects.aggregate(
        total=Sum('stock')
    )['total'] or 0

    User = get_user_model()

    total_customers = User.objects.filter(
        is_staff=False,
        is_superuser=False
    ).count()

    # ==================================
    # 3. THỐNG KÊ TRẠNG THÁI ĐƠN HÀNG
    # ==================================

    status_counts = Order.objects.aggregate(

        pending=Count(
            'id',
            filter=Q(status='pending')
        ),

        confirmed=Count(
            'id',
            filter=Q(status='confirmed')
        ),

        shipping=Count(
            'id',
            filter=Q(status='shipping')
        ),

        completed=Count(
            'id',
            filter=Q(status='completed')
        ),

        cancelled=Count(
            'id',
            filter=Q(status='cancelled')
        )
    )

    pending_orders = status_counts['pending']

    confirmed_orders = status_counts['confirmed']

    shipping_orders = status_counts['shipping']

    completed_orders = status_counts['completed']

    cancelled_orders = status_counts['cancelled']

    # ==================================
    # 4. THỐNG KÊ TỒN KHO
    # ==================================

    products = Product.objects.select_related(
        'brand',
        'category'
    ).order_by('id')

    sold_data = valid_details.values(
        'product_id'
    ).annotate(
        total=Sum('quantity')
    )

    sold_map = {
        item['product_id']: item['total']
        for item in sold_data
    }

    inventory = []

    for product in products:

        sold = sold_map.get(product.id, 0)

        stock = product.stock

        initial_stock = stock + sold

        if initial_stock > 0:

            stock_percent = round(
                stock / initial_stock * 100, 1
            )

            sold_percent = round(
                sold / initial_stock * 100, 1
            )

        else:

            stock_percent = 0

            sold_percent = 0

        inventory.append({

            'id': product.id,

            'name': product.name,

            'brand': product.brand.name,

            'image': product.image,

            'initial_stock': initial_stock,

            'sold': sold,

            'stock': stock,

            'stock_percent': stock_percent,

            'sold_percent': sold_percent,

        })

    # ==================================
    # 5. CẢNH BÁO TỒN KHO
    # ==================================

    low_stock_products = Product.objects.filter(
        stock__gt=0,
        stock__lte=5
    ).select_related(
        'brand'
    ).order_by('stock')

    out_of_stock_products = Product.objects.filter(
        stock=0
    ).select_related('brand')

    low_stock_count = low_stock_products.count()

    out_of_stock_count = out_of_stock_products.count()

    # ==================================
    # 6. TOP 5 SẢN PHẨM BÁN CHẠY
    # Chỉ tính đơn đã hoàn thành
    # ==================================

    best_sellers = list(

        OrderDetail.objects.filter(
            order__status='completed'
        ).values(

            'product_id',

            'product__name',

            'product__image',

            'product__brand__name'

        ).annotate(

            total_sold=Sum('quantity'),

            total_revenue=Sum(
                F('quantity') * F('price')
            )

        ).order_by(
            '-total_sold',
            'product_id'
        )[:5]

    )

    best_seller_labels = [
        item['product__name']
        for item in best_sellers
    ]

    best_seller_data = [
        item['total_sold']
        for item in best_sellers
    ]

    # ==================================
    # 7. DOANH THU 7 NGÀY GẦN NHẤT
    # ==================================

    today = timezone.localdate()

    start_date = today - timedelta(days=6)

    daily_revenue = completed_order_list.filter(

        created_at__date__gte=start_date,

        created_at__date__lte=today

    ).annotate(

        day=TruncDate('created_at')

    ).values('day').annotate(

        total=Sum('total_amount')

    ).order_by('day')

    daily_map = {
        item['day']: item['total']
        for item in daily_revenue
    }

    revenue_day_labels = []

    revenue_day_data = []

    for i in range(7):

        day = start_date + timedelta(days=i)

        revenue_day_labels.append(
            day.strftime('%d/%m')
        )

        revenue_day_data.append(
            int(daily_map.get(day, 0))
        )

    # ==================================
    # 8. DOANH THU 12 THÁNG TRONG NĂM
    # ==================================

    monthly_revenue = completed_order_list.filter(

        created_at__year=today.year

    ).annotate(

        month=TruncMonth('created_at')

    ).values('month').annotate(

        total=Sum('total_amount')

    ).order_by('month')

    monthly_map = {

        item['month'].month: item['total']

        for item in monthly_revenue

    }

    revenue_month_labels = [
        f'Tháng {month}'
        for month in range(1, 13)
    ]

    revenue_month_data = [

        int(monthly_map.get(month, 0))

        for month in range(1, 13)

    ]

    # ==================================
    # 9. ĐƠN HÀNG GẦN ĐÂY
    # ==================================

    recent_orders = Order.objects.select_related(
        'user'
    ).order_by('-created_at')[:5]

    # ==================================
    # 10. DỮ LIỆU BIỂU ĐỒ TỒN KHO
    # ==================================

    chart_labels = [
        item['name']
        for item in inventory
    ]

    chart_stock = [
        item['stock']
        for item in inventory
    ]

    chart_sold = [
        item['sold']
        for item in inventory
    ]

    # Giữ tương thích với giao diện cũ

    status_data = [

        pending_orders,

        confirmed_orders,

        shipping_orders,

        completed_orders

    ]

    # Dữ liệu đầy đủ gồm đơn đã hủy

    all_status_data = [

        pending_orders,

        confirmed_orders,

        shipping_orders,

        completed_orders,

        cancelled_orders

    ]

    # ==================================
    # 11. TRUYỀN DỮ LIỆU SANG HTML
    # ==================================

    context = {

        # Tổng quan

        'total_products': total_products,

        'total_orders': total_orders,

        'total_revenue': total_revenue,

        'completed_revenue': completed_revenue,

        'total_sold': total_sold,

        'total_stock': total_stock,

        'total_customers': total_customers,

        # Trạng thái đơn hàng

        'pending_orders': pending_orders,

        'confirmed_orders': confirmed_orders,

        'shipping_orders': shipping_orders,

        'completed_orders': completed_orders,

        'cancelled_orders': cancelled_orders,

        # Tồn kho

        'inventory': inventory,

        'low_stock_products': low_stock_products,

        'out_of_stock_products': out_of_stock_products,

        'low_stock_count': low_stock_count,

        'out_of_stock_count': out_of_stock_count,

        # Sản phẩm bán chạy

        'best_sellers': best_sellers,

        'best_seller_labels': best_seller_labels,

        'best_seller_data': best_seller_data,

        # Doanh thu theo ngày

        'revenue_day_labels': revenue_day_labels,

        'revenue_day_data': revenue_day_data,

        # Doanh thu theo tháng

        'revenue_month_labels': revenue_month_labels,

        'revenue_month_data': revenue_month_data,

        'current_year': today.year,

        # Biểu đồ cũ

        'chart_labels': chart_labels,

        'chart_stock': chart_stock,

        'chart_sold': chart_sold,

        'status_data': status_data,

        'all_status_data': all_status_data,

        # Đơn hàng gần đây

        'recent_orders': recent_orders,

    }

    return render(
        request,
        'dashboard.html',
        context
    )

# ======================================
# XEM CHI TIẾT SẢN PHẨM
# ======================================

def product_detail(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id
    )

    # Lấy 4 sản phẩm liên quan
    related_products = Product.objects.filter(
        category=product.category
    ).exclude(
        id=product.id
    ).order_by('id')[:4]

    context = {
        'product': product,
        'related_products': related_products,
    }

    return render(
        request,
        'product_detail.html',
        context
    )
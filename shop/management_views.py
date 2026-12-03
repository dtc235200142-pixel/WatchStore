from functools import wraps

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Count, F
from django.db.models.deletion import ProtectedError
from django.forms import ModelForm
from django.views.decorators.http import require_POST

from .models import Category, Brand, Product, Order


User = get_user_model()


# ==================================================
# 1. KIỂM TRA QUYỀN ADMIN
# ==================================================

def admin_required(view_func):

    @wraps(view_func)
    @login_required(login_url='login')
    def wrapper(request, *args, **kwargs):

        if not request.user.is_active or not request.user.is_staff:
            raise PermissionDenied

        return view_func(request, *args, **kwargs)

    return wrapper


# ==================================================
# 2. FORM KIỂM TRA DỮ LIỆU
# ==================================================

class ProductForm(ModelForm):

    class Meta:

        model = Product

        fields = [
            'name',
            'category',
            'brand',
            'price',
            'stock',
            'description',
            'image',
        ]

    def clean_price(self):

        price = self.cleaned_data['price']

        if price <= 0:
            from django.core.exceptions import ValidationError
            raise ValidationError('Giá sản phẩm phải lớn hơn 0.')

        return price


# ==================================================
# 3. QUẢN LÝ SẢN PHẨM
# ==================================================

@admin_required
def management_products(request):

    keyword = request.GET.get('q', '').strip()
    selected_category = request.GET.get('category', '')
    selected_brand = request.GET.get('brand', '')

    all_products = Product.objects.all()

    products = all_products.select_related(
        'category',
        'brand'
    ).order_by('-id')

    # Tìm kiếm sản phẩm

    if keyword:

        products = products.filter(
            Q(name__icontains=keyword) |
            Q(category__name__icontains=keyword) |
            Q(brand__name__icontains=keyword)
        )

    # Lọc danh mục

    if selected_category.isdigit():

        products = products.filter(
            category_id=selected_category
        )

    # Lọc thương hiệu

    if selected_brand.isdigit():

        products = products.filter(
            brand_id=selected_brand
        )

    # Phân trang

    paginator = Paginator(products, 10)

    page_number = request.GET.get('page')

    products = paginator.get_page(page_number)

    context = {

        'products': products,

        'categories': Category.objects.all().order_by('name'),

        'brands': Brand.objects.all().order_by('name'),

        'keyword': keyword,

        'selected_category': selected_category,

        'selected_brand': selected_brand,

        'total_products': all_products.count(),

        'available_products': all_products.filter(
            stock__gt=5
        ).count(),

        'low_stock_products': all_products.filter(
            stock__gt=0,
            stock__lte=5
        ).count(),

        'out_of_stock_products': all_products.filter(
            stock=0
        ).count(),

    }

    return render(
        request,
        'management/products.html',
        context
    )


# ==================================================
# 4. THÊM SẢN PHẨM
# ==================================================

@admin_required
def management_product_add(request):

    product = None

    if request.method == 'POST':

        form = ProductForm(request.POST)

        if form.is_valid():

            product = form.save()

            messages.success(
                request,
                f'Thêm sản phẩm "{product.name}" thành công!'
            )

            return redirect('management_products')

        else:

            for field, errors in form.errors.items():

                for error in errors:

                    messages.error(
                        request,
                        f'{field}: {error}'
                    )

            product = request.POST.copy()
            product['category_id'] = request.POST.get('category')
            product['brand_id'] = request.POST.get('brand')

    context = {

        'product': product,

        'categories': Category.objects.all().order_by('name'),

        'brands': Brand.objects.all().order_by('name'),

    }

    return render(
        request,
        'management/product_form.html',
        context
    )


# ==================================================
# 5. SỬA SẢN PHẨM
# ==================================================

@admin_required
def management_product_edit(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id
    )

    if request.method == 'POST':

        form = ProductForm(
            request.POST,
            instance=product
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                'Cập nhật sản phẩm thành công!'
            )

            return redirect('management_products')

        else:

            for field, errors in form.errors.items():

                for error in errors:

                    messages.error(
                        request,
                        f'{field}: {error}'
                    )

    context = {

        'product': product,

        'categories': Category.objects.all().order_by('name'),

        'brands': Brand.objects.all().order_by('name'),

    }

    return render(
        request,
        'management/product_form.html',
        context
    )


# ==================================================
# 6. XÓA SẢN PHẨM
# ==================================================

@admin_required
@require_POST
def management_product_delete(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id
    )

    product_name = product.name

    try:

        product.delete()

        messages.success(
            request,
            f'Đã xóa sản phẩm "{product_name}"!'
        )

    except ProtectedError:

        messages.error(
            request,
            'Không thể xóa sản phẩm đã xuất hiện trong đơn hàng!'
        )

    return redirect('management_products')


# ==================================================
# 7. QUẢN LÝ DANH MỤC
# ==================================================

@admin_required
def management_categories(request):

    categories = Category.objects.all().order_by('name')

    context = {

        'categories': categories,

        'total_categories': categories.count(),

        'total_products': Product.objects.count(),

    }

    return render(
        request,
        'management/categories.html',
        context
    )


# ==================================================
# 8. THÊM DANH MỤC
# ==================================================

@admin_required
@require_POST
def management_category_add(request):

    name = request.POST.get('name', '').strip()

    if not name or len(name) > 100:

        messages.error(
            request,
            'Tên danh mục phải có từ 1 đến 100 ký tự!'
        )

    elif Category.objects.filter(
        name__iexact=name
    ).exists():

        messages.error(
            request,
            'Danh mục này đã tồn tại!'
        )

    else:

        Category.objects.create(name=name)

        messages.success(
            request,
            'Thêm danh mục thành công!'
        )

    return redirect('management_categories')


# ==================================================
# 9. SỬA DANH MỤC
# ==================================================

@admin_required
@require_POST
def management_category_edit(request, category_id):

    category = get_object_or_404(
        Category,
        id=category_id
    )

    name = request.POST.get('name', '').strip()

    if not name or len(name) > 100:

        messages.error(
            request,
            'Tên danh mục phải có từ 1 đến 100 ký tự!'
        )

    elif Category.objects.filter(
        name__iexact=name
    ).exclude(
        id=category_id
    ).exists():

        messages.error(
            request,
            'Tên danh mục đã tồn tại!'
        )

    else:

        category.name = name

        category.save(update_fields=['name'])

        messages.success(
            request,
            'Cập nhật danh mục thành công!'
        )

    return redirect('management_categories')


# ==================================================
# 10. XÓA DANH MỤC
# ==================================================

@admin_required
@require_POST
def management_category_delete(request, category_id):

    category = get_object_or_404(
        Category,
        id=category_id
    )

    try:

        category.delete()

        messages.success(
            request,
            'Xóa danh mục thành công!'
        )

    except ProtectedError:

        messages.error(
            request,
            'Không thể xóa danh mục đang chứa sản phẩm!'
        )

    return redirect('management_categories')


# ==================================================
# 11. QUẢN LÝ THƯƠNG HIỆU
# ==================================================

@admin_required
def management_brands(request):

    brands = Brand.objects.all().order_by('name')

    context = {

        'brands': brands,

        'total_brands': brands.count(),

        'total_products': Product.objects.count(),

    }

    return render(
        request,
        'management/brands.html',
        context
    )


# ==================================================
# 12. THÊM THƯƠNG HIỆU
# ==================================================

@admin_required
@require_POST
def management_brand_add(request):

    name = request.POST.get('name', '').strip()

    if not name or len(name) > 100:

        messages.error(
            request,
            'Tên thương hiệu phải có từ 1 đến 100 ký tự!'
        )

    elif Brand.objects.filter(
        name__iexact=name
    ).exists():

        messages.error(
            request,
            'Thương hiệu này đã tồn tại!'
        )

    else:

        Brand.objects.create(name=name)

        messages.success(
            request,
            'Thêm thương hiệu thành công!'
        )

    return redirect('management_brands')


# ==================================================
# 13. SỬA THƯƠNG HIỆU
# ==================================================

@admin_required
@require_POST
def management_brand_edit(request, brand_id):

    brand = get_object_or_404(
        Brand,
        id=brand_id
    )

    name = request.POST.get('name', '').strip()

    if not name or len(name) > 100:

        messages.error(
            request,
            'Tên thương hiệu phải có từ 1 đến 100 ký tự!'
        )

    elif Brand.objects.filter(
        name__iexact=name
    ).exclude(
        id=brand_id
    ).exists():

        messages.error(
            request,
            'Tên thương hiệu đã tồn tại!'
        )

    else:

        brand.name = name

        brand.save(update_fields=['name'])

        messages.success(
            request,
            'Cập nhật thương hiệu thành công!'
        )

    return redirect('management_brands')


# ==================================================
# 14. XÓA THƯƠNG HIỆU
# ==================================================

@admin_required
@require_POST
def management_brand_delete(request, brand_id):

    brand = get_object_or_404(
        Brand,
        id=brand_id
    )

    try:

        brand.delete()

        messages.success(
            request,
            'Xóa thương hiệu thành công!'
        )

    except ProtectedError:

        messages.error(
            request,
            'Không thể xóa thương hiệu đang chứa sản phẩm!'
        )

    return redirect('management_brands')


# ==================================================
# 15. QUẢN LÝ ĐƠN HÀNG
# ==================================================

@admin_required
def management_orders(request):

    keyword = request.GET.get('q', '').strip()

    selected_status = request.GET.get('status', '')

    selected_sort = request.GET.get('sort', 'newest')

    all_orders = Order.objects.all()

    orders = all_orders.select_related('user')

    # Tìm kiếm đơn hàng

    if keyword:

        search_query = (

            Q(full_name__icontains=keyword) |

            Q(phone__icontains=keyword) |

            Q(user__username__icontains=keyword)

        )

        order_id = keyword.lstrip('#')

        if order_id.isdigit():

            search_query |= Q(id=int(order_id))

        orders = orders.filter(search_query)

    # Lọc trạng thái

    valid_statuses = dict(Order.STATUS_CHOICES)

    if selected_status in valid_statuses:

        orders = orders.filter(
            status=selected_status
        )

    # Sắp xếp

    sort_options = {

        'newest': '-created_at',

        'oldest': 'created_at',

        'price_high': '-total_amount',

        'price_low': 'total_amount',

    }

    orders = orders.order_by(
        sort_options.get(
            selected_sort,
            '-created_at'
        ),
        '-id'
    )

    # Phân trang

    paginator = Paginator(orders, 10)

    orders = paginator.get_page(
        request.GET.get('page')
    )

    context = {

        'orders': orders,

        'keyword': keyword,

        'selected_status': selected_status,

        'selected_sort': selected_sort,

        'status_choices': Order.STATUS_CHOICES,

        'total_orders': all_orders.count(),

        'pending_orders': all_orders.filter(
            status='pending'
        ).count(),

        'confirmed_orders': all_orders.filter(
            status='confirmed'
        ).count(),

        'shipping_orders': all_orders.filter(
            status='shipping'
        ).count(),

        'completed_orders': all_orders.filter(
            status='completed'
        ).count(),

        'cancelled_orders': all_orders.filter(
            status='cancelled'
        ).count(),

    }

    return render(
        request,
        'management/orders.html',
        context
    )


# ==================================================
# 16. CHI TIẾT ĐƠN HÀNG
# ==================================================

@admin_required
def management_order_detail(request, order_id):

    order = get_object_or_404(
        Order.objects.select_related('user'),
        id=order_id
    )

    details = order.details.select_related(
        'product',
        'product__brand'
    )

    # Tính thành tiền từng sản phẩm

    for detail in details:

        detail.subtotal = (
            detail.price * detail.quantity
        )

    context = {

        'order': order,

        'details': details,

    }

    return render(
        request,
        'management/order_detail.html',
        context
    )


# ==================================================
# 17. CẬP NHẬT TRẠNG THÁI ĐƠN HÀNG
# ==================================================

@admin_required
@require_POST
def management_order_update(request, order_id):

    new_status = request.POST.get('status', '')

    with transaction.atomic():

        order = get_object_or_404(
            Order.objects.select_for_update(),
            id=order_id
        )

        # Các trạng thái được phép chuyển đổi

        allowed_transitions = {

            'pending': [
                'confirmed',
                'cancelled'
            ],

            'confirmed': [
                'shipping'
            ],

            'shipping': [
                'completed'
            ],

            'completed': [],

            'cancelled': [],

        }

        old_status = order.status

        allowed_statuses = allowed_transitions.get(
            old_status,
            []
        )

        # Kiểm tra trạng thái hợp lệ

        if new_status not in allowed_statuses:

            messages.error(
                request,
                'Không thể chuyển sang trạng thái này!'
            )

            return redirect(
                'management_order_detail',
                order_id=order.id
            )

        # Cập nhật có điều kiện để tránh xử lý trùng

        updated = Order.objects.filter(
            id=order.id,
            status=old_status
        ).update(
            status=new_status
        )

        if updated == 0:

            messages.error(
                request,
                'Đơn hàng đã được xử lý trước đó!'
            )

            return redirect(
                'management_order_detail',
                order_id=order.id
            )

        # Nếu hủy đơn thì hoàn lại tồn kho

        if new_status == 'cancelled':

            for detail in order.details.all():

                Product.objects.filter(
                    id=detail.product_id
                ).update(
                    stock=F('stock') + detail.quantity
                )

            messages.success(
                request,
                'Hủy đơn hàng thành công! Đã hoàn lại tồn kho.'
            )

        elif new_status == 'confirmed':

            messages.success(
                request,
                'Xác nhận đơn hàng thành công!'
            )

        elif new_status == 'shipping':

            messages.success(
                request,
                'Đơn hàng đã chuyển sang giao hàng!'
            )

        elif new_status == 'completed':

            messages.success(
                request,
                'Đơn hàng đã hoàn thành!'
            )

    return redirect(
        'management_order_detail',
        order_id=order.id
    )


# ==================================================
# 18. QUẢN LÝ NGƯỜI DÙNG
# ==================================================

@admin_required
def management_users(request):

    keyword = request.GET.get('q', '').strip()

    selected_role = request.GET.get('role', '')

    selected_status = request.GET.get('status', '')

    all_users = User.objects.all()

    users = all_users.annotate(
        order_count=Count('order')
    ).order_by('-date_joined', '-id')

    # Tìm kiếm người dùng

    if keyword:

        users = users.filter(

            Q(username__icontains=keyword) |

            Q(email__icontains=keyword) |

            Q(first_name__icontains=keyword) |

            Q(last_name__icontains=keyword)

        )

    # Lọc vai trò

    if selected_role == 'admin':

        users = users.filter(

            Q(is_staff=True) |

            Q(is_superuser=True)

        )

    elif selected_role == 'customer':

        users = users.filter(
            is_staff=False,
            is_superuser=False
        )

    # Lọc trạng thái

    if selected_status == 'active':

        users = users.filter(
            is_active=True
        )

    elif selected_status == 'inactive':

        users = users.filter(
            is_active=False
        )

    # Phân trang

    paginator = Paginator(users, 10)

    users = paginator.get_page(
        request.GET.get('page')
    )

    context = {

        'users': users,

        'keyword': keyword,

        'selected_role': selected_role,

        'selected_status': selected_status,

        'total_users': all_users.count(),

        'customer_users': all_users.filter(
            is_staff=False,
            is_superuser=False
        ).count(),

        'active_users': all_users.filter(
            is_active=True
        ).count(),

        'inactive_users': all_users.filter(
            is_active=False
        ).count(),

    }

    return render(
        request,
        'management/users.html',
        context
    )


# ==================================================
# 19. KHÓA VÀ MỞ KHÓA TÀI KHOẢN
# ==================================================

@admin_required
@require_POST
def management_user_status(request, user_id):

    action = request.POST.get('action', '')

    with transaction.atomic():

        account = get_object_or_404(
            User.objects.select_for_update(),
            id=user_id
        )

        # Không cho phép tự khóa tài khoản

        if account.id == request.user.id:

            messages.error(
                request,
                'Bạn không thể khóa tài khoản của chính mình!'
            )

            return redirect('management_users')

        # Bảo vệ tài khoản quản trị viên

        if account.is_staff or account.is_superuser:

            messages.error(
                request,
                'Không thể thay đổi trạng thái tài khoản Admin!'
            )

            return redirect('management_users')

        # Khóa tài khoản

        if action == 'lock':

            account.is_active = False

            account.save(update_fields=['is_active'])

            messages.success(
                request,
                f'Đã khóa tài khoản "{account.username}"!'
            )

        # Mở khóa tài khoản

        elif action == 'unlock':

            account.is_active = True

            account.save(update_fields=['is_active'])

            messages.success(
                request,
                f'Đã mở khóa tài khoản "{account.username}"!'
            )

        else:

            messages.error(
                request,
                'Thao tác không hợp lệ!'
            )

    return redirect('management_users')
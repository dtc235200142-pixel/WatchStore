from django.urls import path
from . import views
from . import management_views

urlpatterns = [

    # ==========================================
    # 1. TRANG CHỦ VÀ DASHBOARD
    # ==========================================

    path('dashboard/', views.dashboard, name='dashboard'),

    path('', views.home, name='home'),

    path(
        'product/<int:product_id>/',
        views.product_detail,
        name='product_detail'
    ),


    # ==========================================
    # 2. ĐĂNG KÝ - ĐĂNG NHẬP - ĐĂNG XUẤT
    # ==========================================

    path('register/', views.register_view, name='register'),

    path('login/', views.login_view, name='login'),

    path('logout/', views.logout_view, name='logout'),


    # ==========================================
    # 3. GIỎ HÀNG
    # ==========================================

    path('cart/', views.cart_view, name='cart'),

    path(
        'cart/add/<int:product_id>/',
        views.add_to_cart,
        name='add_to_cart'
    ),

    path(
        'cart/remove/<int:product_id>/',
        views.remove_from_cart,
        name='remove_from_cart'
    ),

    path(
        'cart/update/<int:product_id>/',
        views.update_cart,
        name='update_cart'
    ),


    # ==========================================
    # 4. THANH TOÁN VÀ ĐƠN HÀNG KHÁCH HÀNG
    # ==========================================

    path('checkout/', views.checkout, name='checkout'),

    path(
        'order-success/<int:order_id>/',
        views.order_success,
        name='order_success'
    ),

    path('orders/', views.order_history, name='orders'),

    path(
        'orders/cancel/<int:order_id>/',
        views.cancel_order,
        name='cancel_order'
    ),


    # ==========================================
    # 5. ADMIN - QUẢN LÝ SẢN PHẨM
    # ==========================================

    path(
        'management/products/',
        management_views.management_products,
        name='management_products'
    ),

    path(
        'management/products/add/',
        management_views.management_product_add,
        name='management_product_add'
    ),

    path(
        'management/products/edit/<int:product_id>/',
        management_views.management_product_edit,
        name='management_product_edit'
    ),

    path(
        'management/products/delete/<int:product_id>/',
        management_views.management_product_delete,
        name='management_product_delete'
    ),


    # ==========================================
    # 6. ADMIN - QUẢN LÝ DANH MỤC
    # ==========================================

    path(
        'management/categories/',
        management_views.management_categories,
        name='management_categories'
    ),

    path(
        'management/categories/add/',
        management_views.management_category_add,
        name='management_category_add'
    ),

    path(
        'management/categories/edit/<int:category_id>/',
        management_views.management_category_edit,
        name='management_category_edit'
    ),

    path(
        'management/categories/delete/<int:category_id>/',
        management_views.management_category_delete,
        name='management_category_delete'
    ),


    # ==========================================
    # 7. ADMIN - QUẢN LÝ THƯƠNG HIỆU
    # ==========================================

    path(
        'management/brands/',
        management_views.management_brands,
        name='management_brands'
    ),

    path(
        'management/brands/add/',
        management_views.management_brand_add,
        name='management_brand_add'
    ),

    path(
        'management/brands/edit/<int:brand_id>/',
        management_views.management_brand_edit,
        name='management_brand_edit'
    ),

    path(
        'management/brands/delete/<int:brand_id>/',
        management_views.management_brand_delete,
        name='management_brand_delete'
    ),


    # ==========================================
    # 8. ADMIN - QUẢN LÝ ĐƠN HÀNG
    # ==========================================

    path(
        'management/orders/',
        management_views.management_orders,
        name='management_orders'
    ),

    path(
        'management/orders/<int:order_id>/',
        management_views.management_order_detail,
        name='management_order_detail'
    ),

    path(
        'management/orders/<int:order_id>/update/',
        management_views.management_order_update,
        name='management_order_update'
    ),


    # ==========================================
    # 9. ADMIN - QUẢN LÝ NGƯỜI DÙNG
    # ==========================================

    path(
        'management/users/',
        management_views.management_users,
        name='management_users'
    ),

    path(
        'management/users/<int:user_id>/status/',
        management_views.management_user_status,
        name='management_user_status'
    ),

]
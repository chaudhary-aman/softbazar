from django.urls import path

from .views import UpdateCartItemView, AddToCartView, CartView, DeleteCartItemView


urlpatterns=[
   path('items/<int:item_id>/',UpdateCartItemView.as_view(),name='update_cart_item'),
   path('adds/',AddToCartView.as_view(),name='add_to_cart'),
   path('views/',CartView.as_view(),name='cart'),
   path('delete/<int:item_id>/',DeleteCartItemView.as_view(),name='delete_cart_item'),
]
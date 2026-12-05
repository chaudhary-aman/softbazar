from django.urls import path
from .views import Category, ProductListCreateView, ProductDetailView, ProductImageUploadView, CategoryDetailView
urlpatterns = [
    path('createproducts/', ProductListCreateView.as_view(), name='product-list'),
    path('categories/', Category.as_view(), name='category-list'),
    path('categories/<int:pk>/', CategoryDetailView.as_view(), name='category-detail'),
    path('products/<int:pk>/', ProductDetailView.as_view(), name='product-detail'),
    path('images/', ProductImageUploadView.as_view(), name='product-image-upload'),
]
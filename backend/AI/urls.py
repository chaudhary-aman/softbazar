from django.urls import path
from .views import ProductSummaryView

urlpatterns=[
    path('product/<int:product_id>/summary/',ProductSummaryView.as_view(),name='product-summary'),
]

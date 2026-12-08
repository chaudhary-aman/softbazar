from .views import CheckOutView
from django.urls import path
urlpatterns=[
    path('checkout/',CheckOutView.as_view(),name='checkout'),
]
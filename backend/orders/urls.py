from .views import CheckOutView, PaymentInitiationView,OrderListView,PaymentSuccessView,PaymentFailureView
from django.urls import path
urlpatterns=[
    path('checkout/',CheckOutView.as_view(),name='checkout'),
    path('payment/initiate/',PaymentInitiationView.as_view(),name='payment_initiate'),
    path('my-orders/', OrderListView.as_view(), name='my_orders'),
    path(
    'payment/success/',
    PaymentSuccessView.as_view(),
    name='payment_success'
),
path(
    'payment/failure/',
    PaymentFailureView.as_view(),
    name='payment_failure'
),
]
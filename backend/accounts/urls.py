from django.urls import path
from .views import RegisterView, loginView, profiles
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns=[
    path('registers/',RegisterView.as_view(),name='registers'),
    path('logins/',loginView.as_view(),name='login'),
    path('refreshs/', TokenRefreshView.as_view(), name='token_refresh'),
    path('profiles/',profiles.as_view(),name='profiles'),
]


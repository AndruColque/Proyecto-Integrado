from django.urls import path
from .views import login_view, logout_view, verify_email_view

urlpatterns = [
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path(
        'verify-email/<uidb64>/<token>/',
        verify_email_view,
        name='verify_email',
    ),
]

from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path("language/", views.language_view, name="language_view"),
    path('profile/', views.profile_view, name='profile'),
    path('profile/photo/', views.profile_photo, name='profile_photo'),
    path('profile/password/', views.ProfilePasswordChangeView.as_view(template_name='service/password.html',success_url='/profile/'), name='password_change'),
    path("audit/", views.audit_list, name="audit_list"),
    path("notifications/", views.notifications, name="notifications"),
    path("history/<int:pk>/correct/", views.correct_history, name="correct_history"),
    path("assets/<int:pk>/qr/", views.asset_qr, name="asset_qr"),
    path('calendar/', views.calendar_view, name='calendar_view'),
    path('analytics/', views.analytics_view, name='analytics_view'),
    path('login/', auth_views.LoginView.as_view(template_name='service/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('register/', views.register_view, name='register'),

    path('', views.dashboard, name='dashboard'),
    path('assets/', views.asset_list, name='asset_list'),
    path('assets/new/', views.asset_create, name='asset_create'),
    path('assets/<int:pk>/', views.asset_detail, name='asset_detail'),
    path('assets/<int:pk>/edit/', views.asset_edit, name='asset_edit'),
    path('assets/<int:pk>/archive/', views.asset_archive_toggle, name='asset_archive'),

    path('schedules/', views.schedule_list, name='schedule_list'),
    path('schedules/new/', views.schedule_create, name='schedule_create'),
    path('schedules/<int:pk>/complete/', views.complete_schedule, name='complete_schedule'),
    path('history/', views.history_list, name='history_list'),

    path('orders/', views.order_list, name='order_list'),
    path('orders/new/', views.order_create, name='order_create'),
    path('orders/<int:pk>/decide/', views.order_decide, name='order_decide'),
]

from django.urls import path

from . import views

urlpatterns = [
    path("auth/login", views.login),
    path("auth/logout", views.logout),
    path("auth/me", views.me),
    path("auth/password", views.change_password),
    path("auth/wecom/status", views.wecom_status),
    path("auth/wecom/authorize", views.wecom_authorize),
    path("auth/wecom/callback", views.wecom_callback),
    path("auth/wecom/session", views.wecom_session),
    path("admin/users", views.UsersView.as_view()),
    path("admin/users/<int:user_id>/status", views.user_status),
    path("admin/users/<int:user_id>/password", views.user_reset_password),
    path("admin/users/<int:user_id>", views.user_update),
    path("admin/roles", views.RolesView.as_view()),
    path("admin/roles/<int:role_id>/permissions", views.RolePermsView.as_view()),
    path("admin/roles/<int:role_id>", views.RoleDetailView.as_view()),
    path("admin/audit-logs", views.AuditLogsView.as_view()),
]

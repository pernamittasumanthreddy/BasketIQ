from django.urls import path

from administration import views

app_name = "administration"

urlpatterns = [
    path("", views.settings_console_view, name="index"),
    path("users/<int:pk>/role/", views.update_user_role_view, name="update_user_role"),
    path("users/<int:pk>/toggle/", views.toggle_user_active_view, name="toggle_user_active"),
    path("categories/create/", views.create_category_view, name="create_category"),
    path("categories/<int:pk>/delete/", views.delete_category_view, name="delete_category"),
    path("config/save/", views.update_settings_view, name="save_config"),
]

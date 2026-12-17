from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import LocalPasswordResetToken, User, UserProfile


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_active", "date_joined")
    list_filter = ("role", "is_active")
    fieldsets = UserAdmin.fieldsets + (("BasketIQ Role", {"fields": ("role",)}),)


admin.site.register(UserProfile)
admin.site.register(LocalPasswordResetToken)

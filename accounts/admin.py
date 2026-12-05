from django.contrib import admin
from .models import User
from django.contrib.auth.admin import UserAdmin

admin.site.register(User , UserAdmin)

class CustomeUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Mine access" , {"fields" : ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Mine access" , {"fields": ("role",)}),)
    list_display = ("username" , "email" , "role" , "is_active")
    list_filter = ("role" , "is_active")
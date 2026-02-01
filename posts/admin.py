from django.contrib import admin
from .models import Post  # استدعاء جدول المقالات

# تسجيل الجدول عشان يظهر
admin.site.register(Post)
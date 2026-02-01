from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

# استدعاء كل الدوال (بما فيها الشات والإنبوكس)
from posts.views import (
    post_list, 
    post_detail, 
    create_post, 
    edit_post, 
    delete_post, 
    signup, 
    profile_view,
    edit_profile,
    like_post,
    like_comment,
    delete_comment,
    follow_unfollow,
    activate,
    notifications_view,
    chat_view,   # 👈 ضفنا دي
    inbox_view   # 👈 وضفنا دي
)

urlpatterns = [
    # 1. لوحة التحكم والحسابات
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    
    # 2. التسجيل والتفعيل
    path('signup/', signup, name='signup'),
    path('activate/<uidb64>/<token>/', activate, name='activate'),

    # 3. الإشعارات والرسائل (الجديد) 💌
    path('notifications/', notifications_view, name='notifications'),
    path('chat/inbox/', inbox_view, name='inbox'),               # 👈 رابط صندوق الوارد
    path('chat/<str:username>/', chat_view, name='chat'),         # 👈 رابط الشات (اللي كان ناقص)

    # 4. الصفحة الرئيسية وإنشاء مقال
    path('', post_list, name='post_list'),
    path('post/new/', create_post, name='create_post'),

    # 5. البروفايل والمتابعة
    path('profile/edit/', edit_profile, name='edit_profile'),
    path('user/<str:username>/', profile_view, name='profile'),
    path('profile/<str:username>/follow/', follow_unfollow, name='follow_unfollow'),

    # 6. التفاعل
    path('like/<slug:slug>/', like_post, name='like_post'),
    path('like/comment/<int:comment_id>/', like_comment, name='like_comment'),
    path('comment/<int:comment_id>/delete/', delete_comment, name='delete_comment'),

    # 7. تفاصيل المقال (دايماً في الآخر)
    path('<slug:slug>/', post_detail, name='post_detail'),
    path('<slug:slug>/edit/', edit_post, name='edit_post'),
    path('<slug:slug>/delete/', delete_post, name='delete_post'),
]

# إعدادات الصور
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
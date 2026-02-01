from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify # 👈 عشان يعمل الرابط اوتوماتيك
import uuid

# 1. جدول التصنيفات
class Category(models.Model):
    name = models.CharField(max_length=100)
    def __str__(self): return self.name

# 2. بروفايل المستخدم
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    bio = models.TextField(max_length=500, blank=True)
    follows = models.ManyToManyField('self', related_name='followed_by', symmetrical=False, blank=True)
    is_vip = models.BooleanField(default=False)
    followers_hidden = models.BooleanField(default=False, verbose_name="إخفاء قائمة المتابعين")
    def __str__(self): return self.user.username

# 3. المقال (هنا التعديل المهم)
class Post(models.Model):
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posts')
    title = models.CharField(max_length=200)
    
    # 👇 ده الحقل اللي كان ناقص وعامل المشكلة
    slug = models.SlugField(unique=True, blank=True, null=True)
    
    content = models.TextField()
    video = models.FileField(upload_to='videos/', null=True, blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    active = models.BooleanField(default=True)
    likes = models.ManyToManyField(User, related_name='liked_posts', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # دالة الحفظ الأوتوماتيك للرابط
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
            if not self.slug: self.slug = str(uuid.uuid4())[:8]
        super(Post, self).save(*args, **kwargs)

    def __str__(self): return self.title

# 4. صور المقال
class PostImage(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='posts/')

# 5. التعليقات
class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    active = models.BooleanField(default=True)
    # 👇 الحقل الجديد للردود الشجرية
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='replies')

    def __str__(self):
        return f'Comment by {self.author.username} on {self.post}'

# 6. الإشعارات
class Notification(models.Model):
    NOTIFICATION_TYPES = (('like', 'إعجاب'), ('comment', 'تعليق'), ('follow', 'متابعة'))
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_notifications')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

# 7. الرسائل
class Message(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
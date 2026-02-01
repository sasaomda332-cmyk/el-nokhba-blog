from django import forms
from .models import Post, Comment, Profile, Message
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm


# 🔥 الحل السحري: أداة مخصصة تسمح باختيار ملفات متعددة
class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True

# 1. فورم المقال
class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ['title', 'content', 'video', 'category']
    
    # استخدام الأداة المخصصة هنا
    images = forms.FileField(
        widget=MultipleFileInput(attrs={'multiple': True, 'class': 'form-control'}), 
        label='صور المقال (يمكنك اختيار أكثر من صورة)',
        required=False
    )

# 2. فورم التعليق
class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['content'] # اتأكدنا إنه موجود في الموديل
        widgets = {
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'اكتب تعليقك هنا...'})
        }

# 3. فورم التسجيل
class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True, label='البريد الإلكتروني')

    class Meta:
        model = User
        fields = ('username', 'email')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user

# تعديل المستخدم (الاسم والإيميل)
class UserUpdateForm(forms.ModelForm):
    username = forms.CharField(label="اسم المستخدم", widget=forms.TextInput(attrs={'class': 'form-control-luxury'}))
    email = forms.EmailField(label="البريد الإلكتروني", widget=forms.EmailInput(attrs={'class': 'form-control-luxury'}))

    class Meta:
        model = User
        fields = ['username', 'email']

class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['avatar', 'bio', 'followers_hidden'] # ضفنا followers_hidden هنا
# 5. فورم الرسائل
class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'اكتب رسالتك...'})
        }
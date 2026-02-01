from django.shortcuts import render, redirect, get_object_or_404
from .models import Post, Comment, Profile, Notification, Message, PostImage, Category
from .forms import PostForm, CommentForm, SignUpForm, MessageForm, UserUpdateForm, ProfileUpdateForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.utils import timezone
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Count, Case, When, BooleanField, Q
from django.http import JsonResponse
from django.core.mail import EmailMessage
from django.contrib.sites.shortcuts import get_current_site
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.contrib.auth.tokens import default_token_generator
from django.template.loader import render_to_string
from django.db.models import Q
from django.contrib.auth.models import User
# --- 1. عرض المقالات + البحث عن أشخاص ---
def post_list(request):
    # بنجيب كل البوستات النشطة الأول
    all_posts = Post.objects.filter(active=True).order_by('-created_at')
    people_results = [] # وعاء للأشخاص اللي هيطلعوا في البحث
    
    query = request.GET.get('q')
    
    if query:
        # 1. ابحث في المقالات (العنوان أو المحتوى)
        all_posts = all_posts.filter(
            Q(title__icontains=query) | Q(content__icontains=query)
        )
        
        # 2. ابحث في المستخدمين 👥 
        # بنبحث في الـ username وبنستبعد المستخدم الحالي وبناخد أول 10 نتايج
        people_results = User.objects.filter(
            username__icontains=query
        ).exclude(pk=request.user.pk)[:10]

    # فلتر المتابعة (لو عايز يعرض بوستات الناس اللي متابعهم بس)
    if request.GET.get('filter') == 'following' and request.user.is_authenticated:
        following_profiles = request.user.profile.follows.all()
        following_users = [p.user for p in following_profiles]
        all_posts = all_posts.filter(author__in=following_users)
    
    # اقتراحات المتابعة (للسيدبار أو القائمة الجانبية)
    suggestions = []
    if request.user.is_authenticated:
        # بنجيب ناس مش متابعهم ومش أنا
        my_follows = request.user.profile.follows.values_list('id', flat=True)
        suggestions = Profile.objects.exclude(id__in=my_follows).exclude(user=request.user).order_by('?')[:3]

    # لو الطلب AJAX (عشان البحث اللحظي أو التحميل اللانهائي)
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return render(request, 'includes/post_cards.html', {'data': all_posts})
    
    # نبعت كل البيانات للـ Template
    return render(request, 'post_list.html', {
        'data': all_posts, 
        'people_results': people_results, # قائمة الناس اللي ظهرت في البحث
        'suggestions': suggestions # الاقتراحات
    })
# --- 2. تفاصيل المقال ---
def post_detail(request, slug):
    post = get_object_or_404(Post, slug=slug)
    # بنجيب التعليقات الأساسية بس (اللي ملهاش أب)
    comments = post.comments.filter(active=True, parent__isnull=True).order_by('-created_at')

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f'/accounts/login/?next={request.path}')
        
        comment_form = CommentForm(request.POST)
        if comment_form.is_valid():
            new_comment = comment_form.save(commit=False)
            new_comment.post = post
            new_comment.author = request.user
            
            # لو ده رد على تعليق (فيه parent_id جاي من الفورم المخفي)
            parent_id = request.POST.get('parent_id')
            if parent_id:
                parent_comment = Comment.objects.get(id=parent_id)
                new_comment.parent = parent_comment
            
            new_comment.save()
            
            if request.user != post.author:
                Notification.objects.create(sender=request.user, receiver=post.author, notification_type='comment', post=post)
            
            # لو بنستخدم AJAX عشان الصفحة متعملش ريفريش (هنظبطها ف الـ Template)
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'status': 'success', 'msg': 'تم نشر التعليق'})

            messages.success(request, "تم نشر تعليقك بنجاح 💬")
            return redirect('post_detail', slug=post.slug)
    else:
        comment_form = CommentForm()
    
    return render(request, 'post_detail.html', {
        'post': post,
        'comments': comments,
        'comment_form': comment_form
    })
# --- 3. البروفايل (معدلة) ---
def profile_view(request, username):
    user_obj = get_object_or_404(User, username=username)
    try: profile = user_obj.profile
    except Profile.DoesNotExist: profile = Profile.objects.create(user=user_obj)
    user_posts = Post.objects.filter(author=user_obj).order_by('-created_at')
    
    # التحقق من إمكانية الشات (متابعة متبادلة)
    can_chat = False
    if request.user.is_authenticated and request.user != user_obj:
        is_following_me = user_obj.profile.follows.filter(id=request.user.profile.id).exists()
        am_following_him = request.user.profile.follows.filter(id=user_obj.profile.id).exists()
        can_chat = is_following_me and am_following_him

    return render(request, 'profile.html', {'profile_user': user_obj, 'profile': profile, 'posts': user_posts, 'can_chat': can_chat})

# --- 4. إنشاء مقال (معدلة) ---
@login_required
def create_post(request):
    user_is_vip = request.user.profile.is_vip
    IMAGE_LIMIT = 12 if user_is_vip else 5
    VIDEO_LIMIT_WEEKLY = 3 if user_is_vip else 1
    
    one_week_ago = timezone.now() - timedelta(days=7)
    videos_posted = Post.objects.filter(author=request.user, created_at__gte=one_week_ago).exclude(video='').count()

    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        files = request.FILES.getlist('images')
        
        if len(files) > IMAGE_LIMIT:
            messages.error(request, f"الحد الأقصى للصور هو {IMAGE_LIMIT}")
            return render(request, 'create_post.html', {'form': form})
        
        if request.FILES.get('video') and videos_posted >= VIDEO_LIMIT_WEEKLY:
            messages.warning(request, f"وصلت للحد الأقصى للفيديوهات هذا الأسبوع ({VIDEO_LIMIT_WEEKLY})")
            return redirect('/')

        if form.is_valid():
            my_post = form.save(commit=False)
            my_post.author = request.user
            my_post.save()
            for f in files: PostImage.objects.create(post=my_post, image=f)
            messages.success(request, "تم النشر! 🎉")
            return redirect('/')
    else: form = PostForm()
    return render(request, 'create_post.html', {'form': form})

# --- 5. تعديل مقال ---
@login_required
def edit_post(request, slug):
    post = get_object_or_404(Post, slug=slug)
    if request.user != post.author: return redirect('/')
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid(): form.save(); messages.success(request, "تم التعديل ✅"); return redirect('post_detail', slug=post.slug)
    else: form = PostForm(instance=post)
    return render(request, 'edit_post.html', {'form': form})

# --- 6. حذف مقال ---
@login_required
def delete_post(request, slug):
    post = get_object_or_404(Post, slug=slug)
    if request.user != post.author: return redirect('post_detail', slug=post.slug)
    if request.method == 'POST': post.delete(); messages.success(request, "تم الحذف 🗑️"); return redirect('/')
    return render(request, 'delete_post.html', {'post': post})

# --- 7. لايك للمقال ---
@login_required
def like_post(request, slug):
    post = get_object_or_404(Post, slug=slug)
    if post.likes.filter(id=request.user.id).exists(): post.likes.remove(request.user); liked=False
    else:
        post.likes.add(request.user); liked=True
        if request.user != post.author: Notification.objects.create(sender=request.user, receiver=post.author, notification_type='like', post=post)
    if request.headers.get('x-requested-with') == 'XMLHttpRequest': return JsonResponse({'liked': liked, 'count': post.likes.count()})
    return redirect('post_detail', slug=slug)

# --- 8. لايك للتعليق ---
@login_required
def like_comment(request, comment_id):
    comment = get_object_or_404(Comment, id=comment_id)
    if comment.likes.filter(id=request.user.id).exists(): comment.likes.remove(request.user); liked=False
    else: comment.likes.add(request.user); liked=True
    if request.headers.get('x-requested-with') == 'XMLHttpRequest': return JsonResponse({'liked': liked, 'count': comment.likes.count()})
    return redirect('post_detail', slug=comment.post.slug)

# --- 9. حذف تعليق ---
@login_required
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment, id=comment_id)
    if request.user == comment.author or request.user == comment.post.author:
        comment.delete()
        if request.headers.get('x-requested-with') == 'XMLHttpRequest': return JsonResponse({'deleted': True})
    return redirect('post_detail', slug=comment.post.slug)

# --- 10. تسجيل ---
def signup(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False); user.is_active = False; user.save()
            if not hasattr(user, 'profile'): Profile.objects.create(user=user)
            current_site = get_current_site(request)
            message = render_to_string('registration/acc_active_email.html', {'user': user, 'domain': current_site.domain, 'uid': urlsafe_base64_encode(force_bytes(user.pk)), 'token': default_token_generator.make_token(user)})
            email = EmailMessage('تفعيل الحساب', message, to=[form.cleaned_data.get('email')])
            email.send()
            messages.success(request, "تم التسجيل! راجع إيميلك."); return redirect('login')
    else: form = SignUpForm()
    return render(request, 'registration/signup.html', {'form': form})

# --- 11. تفعيل ---
def activate(request, uidb64, token):
    try: uid = force_str(urlsafe_base64_decode(uidb64)); user = User.objects.get(pk=uid)
    except: user = None
    if user and default_token_generator.check_token(user, token):
        user.is_active = True; user.save(); login(request, user); messages.success(request, "تم التفعيل 🎉"); return redirect('/')
    else: messages.error(request, "رابط غير صالح"); return redirect('signup')

# --- 12. المتابعة ---
@login_required
def follow_unfollow(request, username):
    target_user = get_object_or_404(User, username=username)
    my_profile = request.user.profile
    if my_profile.follows.filter(pk=target_user.profile.pk).exists():
        my_profile.follows.remove(target_user.profile); is_following = False
    else:
        my_profile.follows.add(target_user.profile); is_following = True
        if request.user != target_user: Notification.objects.create(sender=request.user, receiver=target_user, notification_type='follow')
    if request.headers.get('x-requested-with') == 'XMLHttpRequest': return JsonResponse({'is_following': is_following, 'followers_count': target_user.profile.followed_by.count()})
    return redirect('profile', username=username)

# --- 13. تعديل البروفايل ---
@login_required
def edit_profile(request):
    if request.method == 'POST':
        u_form = UserUpdateForm(request.POST, instance=request.user)
        p_form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user.profile)
        
        if u_form.is_valid() and p_form.is_valid():
            u_form.save()
            p_form.save()
            messages.success(request, "تم تحديث بياناتك بنجاح 🌟")
            return redirect('profile', username=request.user.username)
    else:
        u_form = UserUpdateForm(instance=request.user)
        p_form = ProfileUpdateForm(instance=request.user.profile)

    return render(request, 'edit_profile.html', {
        'u_form': u_form,
        'p_form': p_form
    })

# --- 14. الإشعارات (هنا التعديل: تصفير العداد) ---
@login_required
def notifications_view(request):
    notifications = request.user.notifications.all().order_by('-created_at')
    # 👇 السطر ده هو اللي بيخلي الإشعارات "مقروءة" واللون الأحمر يختفي
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return render(request, 'notifications.html', {'notifications': notifications})

# --- 15. الشات ---
@login_required
def chat_view(request, username):
    target_user = get_object_or_404(User, username=username)
    # التأكد من المتابعة المتبادلة
    my_profile = request.user.profile
    target_profile = target_user.profile
    
    is_following_me = target_profile.follows.filter(id=my_profile.id).exists()
    am_following_him = my_profile.follows.filter(id=target_profile.id).exists()

    if not (is_following_me and am_following_him):
        messages.error(request, "يجب أن تتابعا بعضكما لبدء المحادثة 🔒")
        return redirect('profile', username=username)

    if request.method == 'POST':
        form = MessageForm(request.POST)
        if form.is_valid():
            msg = form.save(commit=False)
            msg.sender = request.user
            msg.receiver = target_user
            msg.save()
            return redirect('chat', username=username)
    else: form = MessageForm()

    messages_list = Message.objects.filter(Q(sender=request.user, receiver=target_user) | Q(sender=target_user, receiver=request.user)).order_by('timestamp')
    return render(request, 'chat.html', {'target_user': target_user, 'messages_list': messages_list, 'form': form})

# --- 16. صندوق الوارد ---
@login_required
def inbox_view(request):
    msgs = Message.objects.filter(receiver=request.user).order_by('-timestamp')
    return render(request, 'inbox.html', {'msgs': msgs})
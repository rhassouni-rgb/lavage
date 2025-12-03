from django.contrib import admin
from django.urls import path, include
from django.conf.urls.i18n import i18n_patterns # 👈 استيراد مهم
from django.conf import settings
from django.conf.urls.static import static
# 👇 أضفنا job_detail هنا في قائمة الاستيراد
from bookings.views import home, pos_dashboard, finish_wash, get_notifications, mark_read_and_redirect, job_detail

# 1. الروابط التي لا تتغير بتغير اللغة (مثل ملفات الترجمة نفسها)
urlpatterns = [
    path('i18n/', include('django.conf.urls.i18n')),
]

# 2. الروابط التي تتغير بتغير اللغة (الأدمن والموقع)
urlpatterns += i18n_patterns(
    path('admin/', admin.site.urls),
    path('', home, name='home'), # الصفحة الرئيسية
    path('pos/', pos_dashboard, name='pos_dashboard'), # الكاشير
    path('finish/<int:job_id>/', finish_wash, name='finish_wash'), # إنهاء الغسيل
    
    # 👇👇👇 الرابط الجديد لصفحة تفاصيل الزبون 👇👇👇
    path('job/<int:job_id>/', job_detail, name='job_detail'),

    # روابط نظام الإشعارات (الجرس)
    path('api/notifications/', get_notifications, name='get_notifications'),
    path('notifications/read/<int:notif_id>/', mark_read_and_redirect, name='mark_notification_read'),
    
    # ضروري لكي لا تظهر بادئة اللغة في الصفحة الرئيسية الافتراضية
    prefix_default_language=False 
)

# 3. روابط الميديا (للصور)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
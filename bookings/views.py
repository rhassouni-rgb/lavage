from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.urls import reverse
from django.contrib import messages
from .models import Service, Job, Notification
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.models import User

def home(request):
    """ مسؤولة عن عرض صفحة الحجز (الموقع الإلكتروني) وحفظ الحجز. """
    if request.method == 'POST':
        # حفظ البيانات القادمة من الفورم
        Job.objects.create( 
            client_name=request.POST.get('name'),
            phone=request.POST.get('phone'),
            car_plate=request.POST.get('plate'),
            service_id=request.POST.get('service'),
            source='website',
            status='pending', # قيد الانتظار حتى يأتي الزبون
            car_type="غير محدد"
        )
        return render(request, 'home.html', {'success': True})

    services = Service.objects.all()
    return render(request, 'home.html', {'services': services})

@staff_member_required
def pos_dashboard(request):
    """ لوحة تحكم الكاشير/المدير (نقطة البيع) """
    if request.method == 'POST':
        service_id = request.POST.get('service')
        worker_id = request.POST.get('worker')
        plate = request.POST.get('plate') or "بدون لوحة"
        
        # إنشاء الطلب فوراً
        Job.objects.create(
            car_plate=plate,
            service_id=service_id,
            worker_id=worker_id,
            source='manual',
            status='processing' # جاري العمل مباشرة
        )
        return redirect('pos_dashboard')

    services = Service.objects.all()
    workers = User.objects.filter(is_staff=True).order_by('first_name')
    
    # جلب الطلبات قيد التنفيذ (التي تغسل حالياً)
    current_jobs = Job.objects.filter(status='processing').order_by('-created_at')
    
    # جلب الطلبات التي تنتظر عاملاً (حجوزات الموقع)
    pending_jobs = Job.objects.filter(status='pending').order_by('created_at')

    context = {
        'services': services,
        'workers': workers,
        'current_jobs': current_jobs,
        'pending_jobs': pending_jobs,
    }

    return render(request, 'pos.html', context)

@staff_member_required
def finish_wash(request, job_id):
    """ تغيير حالة الطلب إلى 'مكتملة' لحساب العمولة. """
    try:
        job = Job.objects.get(id=job_id)
        job.status = 'completed' 
        job.save() # دالة save() ستحسب العمولة
    except Job.DoesNotExist:
        pass 
        
    return redirect('pos_dashboard')

# ========================================================
# 👇👇👇 الدوال الجديدة لنظام الإشعارات وتفاصيل الزبون 👇👇👇
# ========================================================

# 🆕 دالة عرض صفحة التفاصيل (بطاقة الزبون)
@staff_member_required
def job_detail(request, job_id):
    # جلب الحجز أو إظهار خطأ 404 إذا لم يكن موجوداً
    job = get_object_or_404(Job, id=job_id)
    return render(request, 'job_detail.html', {'job': job})

@staff_member_required
def get_notifications(request):
    """ API يرجع عدد الإشعارات غير المقروءة للجرس الأحمر """
    count = Notification.objects.filter(is_read=False).count()
    # نجلب آخر 5 إشعارات فقط للقائمة المنسدلة
    latest = Notification.objects.filter(is_read=False)[:5].values('id', 'message', 'created_at')
    return JsonResponse({'count': count, 'notifications': list(latest)})

@staff_member_required
def mark_read_and_redirect(request, notif_id):
    """ عند الضغط على الإشعار: نجعله مقروءاً ونوجه المدير للصفحة الجديدة """
    
    # 1. جلب الإشعار
    notif = get_object_or_404(Notification, id=notif_id)
    
    # 2. تعليمه كمقروء
    notif.is_read = True
    notif.save()
    
    # 3. التحقق الآمن والتوجيه لصفحة job_detail
    if notif.job_id and Job.objects.filter(id=notif.job_id).exists():
        # ✅ التوجيه للصفحة الجديدة (عرض التفاصيل فقط)
        return redirect('job_detail', job_id=notif.job_id)
    else:
        # ❌ الحجز محذوف -> تنظيف
        notif.delete()
        messages.warning(request, "⚠️ عذراً، هذا الحجز تم حذفه مسبقاً.")
        return redirect('/admin/')
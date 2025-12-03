import json
from django.contrib import admin
from django.contrib.auth.models import User, Group
from django.db.models import Sum
from django.db.models.functions import TruncDay
from django.utils import timezone
from datetime import timedelta
from django.shortcuts import redirect
from django.contrib import messages
from django.utils.html import format_html
from django.core.serializers.json import DjangoJSONEncoder
from .models import Service, Job, Booking, Advance 

# تنظيف الواجهة وتخصيص العناوين
admin.site.unregister(Group)
admin.site.unregister(User)
admin.site.site_header = "نظام TurboWash المتكامل 🚿"
admin.site.index_title = "لوحة القيادة"

# =================================================
# 1. إدارة الخدمات (الأسعار)
# =================================================
@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'worker_commission', 'icon')
    list_editable = ('price', 'worker_commission', 'icon')
    ordering = ('name',)

# =================================================
# 2. سجل العمليات (الكاشير + الإحصائيات + التفاصيل المنظمة)
# =================================================
@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    
    # 🔥 التعديل هنا: استخدام fieldsets لترتيب صفحة التفاصيل بشكل مربعات جميلة
    fieldsets = (
        ('👤 بيانات الزبون', {
            'fields': (('client_name', 'phone'), ('car_plate', 'car_type'))
        }),
        ('🧼 تفاصيل الخدمة', {
            'fields': ('service', 'worker', 'status', 'source')
        }),
        ('💰 الحسابات والوقت', {
            'fields': (('final_price', 'final_commission'), 'created_at')
        }),
    )
    
    list_display = (
        'car_plate',     
        'status',        
        'service',       
        'worker',        
        'created_at',    
        'final_price',   
        'final_commission',
        'net_profit_display'
    )
    
    list_editable = ('status', 'worker',) 
    list_filter = ('status', 'worker', 'service', 'created_at') 
    search_fields = ('car_plate', 'client_name', 'worker__username')
    ordering = ('-created_at',)
    readonly_fields = ('final_price', 'final_commission', 'created_at')
    
    change_list_template = "admin/bookings/job/change_list_jazzmin.html"

    def net_profit_display(self, obj):
        profit = obj.final_price - obj.final_commission
        return format_html('<span style="color: green;">+{} DA</span>', profit)
    net_profit_display.short_description = "💰 فائدة المدير"

    def get_queryset(self, request):
        return super().get_queryset(request).filter(source='manual')
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "worker":
            kwargs["queryset"] = User.objects.filter(is_staff=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    # دالة الحسابات الكاملة (يوم، شهر، سنة)
    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        today = timezone.now().date()
        
        # 1. حسابات اليوم (Daily)
        today_jobs = Job.objects.filter(source='manual', created_at__date=today)
        total_revenue = today_jobs.filter(status='completed').aggregate(Sum('final_price'))['final_price__sum'] or 0
        total_commission = today_jobs.filter(status='completed').aggregate(Sum('final_commission'))['final_commission__sum'] or 0
        net_profit = total_revenue - total_commission

        # 2. حسابات الشهر (Monthly)
        month_jobs = Job.objects.filter(source='manual', status='completed', created_at__month=today.month, created_at__year=today.year)
        month_rev = month_jobs.aggregate(Sum('final_price'))['final_price__sum'] or 0
        month_comm = month_jobs.aggregate(Sum('final_commission'))['final_commission__sum'] or 0
        profit_month = month_rev - month_comm

        # 3. حسابات السنة (Yearly)
        year_jobs = Job.objects.filter(source='manual', status='completed', created_at__year=today.year)
        year_rev = year_jobs.aggregate(Sum('final_price'))['final_price__sum'] or 0
        year_comm = year_jobs.aggregate(Sum('final_commission'))['final_commission__sum'] or 0
        profit_year = year_rev - year_comm

        pending_jobs = today_jobs.filter(status='processing').count()

        # الشارت
        last_7_days = timezone.now() - timedelta(days=6)
        chart_data = Job.objects.filter(source='manual', status='completed', created_at__gte=last_7_days)\
            .annotate(day=TruncDay('created_at'))\
            .values('day')\
            .annotate(rev=Sum('final_price'), comm=Sum('final_commission'))\
            .order_by('day')

        dates, profits, revenues = [], [], []
        data_dict = {item['day'].date(): item for item in chart_data}
        
        for i in range(7):
            d = (last_7_days + timedelta(days=i)).date()
            dates.append(d.strftime('%Y-%m-%d'))
            val = data_dict.get(d, {'rev': 0, 'comm': 0})
            rev = val['rev'] or 0
            comm = val['comm'] or 0
            revenues.append(rev)
            profits.append(rev - comm)

        extra_context['services'] = Service.objects.all()
        extra_context['workers'] = User.objects.filter(is_staff=True)
        extra_context['stats'] = {
            'total_revenue': total_revenue,
            'total_commission': total_commission,
            'profit': net_profit,         # ربح اليوم
            'profit_month': profit_month, # ربح الشهر
            'profit_year': profit_year,   # ربح السنة
            'pending_jobs': pending_jobs,
            'jobs_count': today_jobs.count(),
            'chart_dates': json.dumps(dates, cls=DjangoJSONEncoder),
            'chart_profits': json.dumps(profits, cls=DjangoJSONEncoder),
            'chart_revenues': json.dumps(revenues, cls=DjangoJSONEncoder),
        }
        
        if request.method == "POST" and 'quick_add' in request.POST:
            try:
                service_id = request.POST.get('service')
                worker_id = request.POST.get('worker')
                plate = request.POST.get('plate') or "زبون مباشر 🚶"
                
                Job.objects.create(
                    source='manual',
                    car_plate=plate, 
                    service_id=service_id,
                    worker_id=worker_id,
                    status='processing'
                )
                self.message_user(request, "✅ تم التسجيل بنجاح!", level=messages.SUCCESS)
                return redirect(request.get_full_path())
            except Exception as e:
                self.message_user(request, f"❌ خطأ: {e}", level=messages.ERROR)

        return super().changelist_view(request, extra_context=extra_context)

# =================================================
# 3. إدارة المصروفات
# =================================================
@admin.register(Advance)
class AdvanceAdmin(admin.ModelAdmin):
    list_display = ('worker', 'amount_display', 'date', 'note')
    list_filter = ('worker', 'date')
    search_fields = ('worker__username',)
    
    def amount_display(self, obj):
        return format_html('<b style="color:red;">- {} د.ج</b>', obj.amount)
    amount_display.short_description = "المبلغ المسحوب"

# =================================================
# 4. تقرير الرواتب المطور
# =================================================
class Payroll(User):
    class Meta:
        proxy = True
        verbose_name = '💰 تقرير الرواتب'
        verbose_name_plural = '💰 تقارير الرواتب'

@admin.register(Payroll)
class PayrollAdmin(admin.ModelAdmin):
    list_display = ('get_full_name_custom', 'month_earnings', 'month_advances', 'net_salary')
    def has_add_permission(self, request): return False

    def get_full_name_custom(self, obj):
        return obj.first_name or obj.username
    get_full_name_custom.short_description = "العامل"

    def month_earnings(self, obj):
        start_month = timezone.now().replace(day=1)
        total = Job.objects.filter(worker=obj, created_at__gte=start_month, status='completed').aggregate(Sum('final_commission'))['final_commission__sum'] or 0
        return format_html('<span style="color:blue;">{} د.ج</span>', total)
    month_earnings.short_description = "إجمالي العمل (شهر)"

    def month_advances(self, obj):
        start_month = timezone.now().replace(day=1)
        total = Advance.objects.filter(worker=obj, date__gte=start_month).aggregate(Sum('amount'))['amount__sum'] or 0
        return format_html('<span style="color:red; font-weight:bold;">- {} د.ج</span>', total)
    month_advances.short_description = "المسحوبات (مصروف)"

    def net_salary(self, obj):
        start_month = timezone.now().replace(day=1)
        earned = Job.objects.filter(worker=obj, created_at__gte=start_month, status='completed').aggregate(Sum('final_commission'))['final_commission__sum'] or 0
        taken = Advance.objects.filter(worker=obj, date__gte=start_month).aggregate(Sum('amount'))['amount__sum'] or 0
        
        net = earned - taken
        color = "green" if net >= 0 else "red"
        return format_html('<b style="color:{}; background:#e8f5e9; padding:5px;">= {} د.ج</b>', color, net)
    net_salary.short_description = "✅ الصافي للدفع"

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_staff=True)

# =================================================
# 5. إدارة العمال
# =================================================
try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass

class WorkerProxy(User):
    class Meta: proxy = True; verbose_name = "إضافة عامل"; verbose_name_plural = "3. فريق العمل 👷"

@admin.register(WorkerProxy)
class WorkerAdmin(admin.ModelAdmin):
    fields = ('username', 'first_name', 'password', 'is_active')
    list_display = ('username', 'first_name', 'is_active')
    
    def save_model(self, request, obj, form, change):
        obj.is_staff = True
        if 'password' in form.changed_data:
            obj.set_password(obj.password)
        obj.save()
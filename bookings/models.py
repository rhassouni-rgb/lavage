from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

# تعريف خيارات الحالة
STATUS_CHOICES = [
    ('pending', '⏳ قيد الانتظار'), 
    ('processing', '🧼 جاري العمل'), 
    ('completed', '✅ مكتملة'),
    ('canceled', '❌ ملغاة'),
]

# تعريف خيارات المصدر
SOURCE_CHOICES = [
    ('website', '🌍 حجز من الموقع'),
    ('manual', '👋 زبون مباشر (كاشير)'),
]

# 1. قائمة الخدمات والأسعار
class Service(models.Model):
    name = models.CharField(max_length=100, verbose_name="نوع الغسيل")
    price = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="سعر الزبون")
    worker_commission = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="أجر العامل")
    icon = models.CharField(max_length=50, default='🚗', verbose_name="أيقونة الخدمة")

    def __str__(self):
        return f"{self.name} ({self.price} د.ج)"
    
    class Meta:
        verbose_name = "خدمة"
        verbose_name_plural = "1. قائمة الخدمات 📋"

# 2. سجل العمليات الأساسي
class Job(models.Model): 
    
    # بيانات الزبون
    client_name = models.CharField(max_length=100, default='زبون مباشر', verbose_name="اسم الزبون")
    phone = models.CharField(max_length=15, default='-', verbose_name="رقم الهاتف")
    car_plate = models.CharField(max_length=20, default='بدون لوحة', verbose_name="لوحة السيارة")

    # مصدر الطلب
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default='manual', verbose_name="المصدر")
    
    # بيانات الغسيل
    car_type = models.CharField(max_length=50, default='غير محدد', verbose_name="نوع السيارة")
    service = models.ForeignKey(Service, on_delete=models.CASCADE, verbose_name="الخدمة")
    
    # العامل
    worker = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, limit_choices_to={'is_staff': True}, verbose_name="👨‍🔧 العامل المنفذ")
    
    # الحالة
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='processing', verbose_name="الحالة")
    
    # التوقيت
    created_at = models.DateTimeField(default=timezone.now, verbose_name="وقت التسجيل")

    # الحسابات المالية
    final_price = models.DecimalField(max_digits=8, decimal_places=2, editable=False, default=0)
    final_commission = models.DecimalField(max_digits=8, decimal_places=2, editable=False, default=0)

    def save(self, *args, **kwargs):
        # حساب السعر والعمولة
        if not self.pk:
            self.final_price = self.service.price
        
        if self.worker and self.status == 'completed':
            self.final_commission = self.service.worker_commission
        elif self.status != 'completed':
            self.final_commission = 0

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.car_plate} - {self.service} ({self.status})"

    class Meta:
        verbose_name = "عملية"
        verbose_name_plural = "2. سجل العمليات (الكاشير) 🚘"

# 3. نموذج وهمي للحجوزات (لإدارة Admin فقط)
class Booking(Job):
    """يستخدم لفصل عرض حجوزات الموقع عن عمليات الكاشير."""
    class Meta:
        proxy = True
        verbose_name = "محجوزة قادمة"
        verbose_name_plural = "3. المحجوزات (الطلبات من الموقع) 🗓️"

# ==========================================
# 4. جدول المصروفات
# ==========================================
class Advance(models.Model):
    worker = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'is_staff': True}, verbose_name="العامل")
    amount = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="قيمة المصروف (د.ج)")
    date = models.DateTimeField(default=timezone.now, verbose_name="تاريخ السحب")
    note = models.CharField(max_length=200, blank=True, null=True, verbose_name="ملاحظة / سبب")

    def __str__(self):
        return f"{self.worker} - {self.amount}"

    class Meta:
        verbose_name = "خصم / سلفة"
        verbose_name_plural = "4. سجل المصروفات والسلف 💸"

# ==========================================
# 5. جدول الإشعارات (الجديد) 🔔
# ==========================================
class Notification(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, verbose_name="العملية المرتبطة")
    message = models.CharField(max_length=255, verbose_name="نص الإشعار")
    is_read = models.BooleanField(default=False, verbose_name="تمت القراءة؟")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="وقت الإشعار")

    class Meta:
        ordering = ['-created_at'] # الأحدث يظهر أولاً
        verbose_name = "إشعار"
        verbose_name_plural = "5. سجل التنبيهات 🔔"

    def __str__(self):
        return self.message
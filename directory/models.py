from datetime import timedelta
import uuid

from django.db import models
from django.db.models.functions import Lower
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.validators import MinValueValidator
from django.utils import timezone
from django.utils.text import slugify
from taggit.managers import TaggableManager
from .storage import private_media_storage
from .countries import COUNTRY_CHOICES


class AdvertisingScript(models.Model):
    script_text = models.TextField(
        'اسکریپت تبلیغاتی',
        blank=True,
        default='',
    )
    index_inline_script = models.TextField(
        'اسکریپت جایگاه میان‌صفحهٔ خانه',
        blank=True,
        default='',
    )
    detail_inline_script = models.TextField(
        'اسکریپت جایگاه میان‌صفحهٔ جزئیات',
        blank=True,
        default='',
    )
    detail_sidebar_script = models.TextField(
        'اسکریپت جایگاه کنار جزئیات',
        blank=True,
        default='',
    )
    footer_inline_script = models.TextField(
        'اسکریپت جایگاه پایین صفحه',
        blank=True,
        default='',
    )
    is_enabled = models.BooleanField(
        'بارگذاری تبلیغ فعال باشد',
        default=True,
    )
    is_index_inline_enabled = models.BooleanField('تبلیغ میان‌صفحهٔ خانه فعال باشد', default=True)
    is_detail_inline_enabled = models.BooleanField('تبلیغ میان‌صفحهٔ جزئیات فعال باشد', default=True)
    is_detail_sidebar_enabled = models.BooleanField('تبلیغ کنار جزئیات فعال باشد', default=True)
    is_footer_inline_enabled = models.BooleanField('تبلیغ پایین صفحه فعال باشد', default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'اسکریپت تبلیغاتی'
        verbose_name_plural = 'اسکریپت تبلیغاتی'

    def __str__(self):
        return 'تنظیمات اسکریپت تبلیغاتی'

    @classmethod
    def get_configuration(cls):
        configuration = cache.get('advertising_script_configuration')
        if configuration is not None:
            return configuration
        configuration, _created = cls.objects.get_or_create(
            pk=1,
            defaults={
                'script_text': '',
                'is_enabled': True,
            },
        )
        HomepageSuggestionSettings.get_configuration()
        cache.set('advertising_script_configuration', configuration, timeout=300)
        return configuration

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.set('advertising_script_configuration', self, timeout=300)


class HomepageSuggestionSettings(models.Model):
    use_curated_suggestions = models.BooleanField(
        'استفاده از پیشنهادهای گزینش‌شده',
        default=False,
    )

    class Meta:
        verbose_name = 'تنظیم پیشنهادهای صفحهٔ خانه'
        verbose_name_plural = 'تنظیم پیشنهادهای صفحهٔ خانه'

    def __str__(self):
        return 'تنظیم پیشنهادهای صفحهٔ خانه'

    @classmethod
    def get_configuration(cls):
        configuration = cache.get('homepage_suggestion_settings_configuration')
        if configuration is None:
            configuration, _created = cls.objects.get_or_create(
                pk=1,
                defaults={'use_curated_suggestions': False},
            )
            cache.set(
                'homepage_suggestion_settings_configuration',
                configuration,
                timeout=300,
            )
        return configuration

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.set('homepage_suggestion_settings_configuration', self, timeout=300)


class HomepageSuggestion(models.Model):
    website = models.ForeignKey(
        'Website',
        on_delete=models.CASCADE,
        related_name='homepage_suggestions',
        verbose_name='وب‌سایت',
    )
    duration_hours = models.PositiveIntegerField(
        'مدت نمایش به ساعت',
        default=720,
        validators=[MinValueValidator(1)],
    )
    included_at = models.DateTimeField('زمان افزودن', default=timezone.now)
    expires_at = models.DateTimeField('زمان پایان نمایش', editable=False, db_index=True)
    is_active = models.BooleanField('در فهرست پیشنهادها فعال باشد', default=True)

    class Meta:
        verbose_name = 'پیشنهاد صفحهٔ خانه'
        verbose_name_plural = 'پیشنهادهای صفحهٔ خانه'
        ordering = ['-included_at']
        constraints = [
            models.UniqueConstraint(
                fields=('website',),
                name='unique_homepage_suggestion_website',
            ),
        ]

    def __str__(self):
        return f'پیشنهاد صفحهٔ خانه: {self.website}'

    def save(self, *args, **kwargs):
        self.expires_at = self.included_at + timedelta(hours=self.duration_hours)
        update_fields = kwargs.get('update_fields')
        if update_fields is not None:
            kwargs['update_fields'] = set(update_fields) | {'expires_at'}
        super().save(*args, **kwargs)


class HomepageSuggestionPeriod(models.Model):
    suggestion = models.ForeignKey(
        HomepageSuggestion,
        on_delete=models.CASCADE,
        related_name='periods',
        verbose_name='پیشنهاد صفحهٔ خانه',
    )
    duration_hours = models.PositiveIntegerField(
        'مدت نمایش به ساعت',
        validators=[MinValueValidator(1)],
    )
    started_at = models.DateTimeField('زمان آغاز')
    expires_at = models.DateTimeField('زمان پایان')
    ended_at = models.DateTimeField('زمان پایان زودهنگام', null=True, blank=True)

    class Meta:
        verbose_name = 'دورهٔ پیشنهاد صفحهٔ خانه'
        verbose_name_plural = 'دوره‌های پیشنهاد صفحهٔ خانه'
        ordering = ['-started_at']

    def __str__(self):
        return f'دورهٔ پیشنهاد صفحهٔ خانه: {self.suggestion.website}'


class HomepageSuggestionDailyMetric(models.Model):
    period = models.ForeignKey(
        HomepageSuggestionPeriod,
        on_delete=models.CASCADE,
        related_name='daily_metrics',
        verbose_name='دورهٔ پیشنهاد',
    )
    date = models.DateField('روز')
    suggestion_impressions = models.PositiveBigIntegerField('نمایش پیشنهاد', default=0)
    suggestion_clicks = models.PositiveBigIntegerField('کلیک روی پیشنهاد', default=0)
    detail_views = models.PositiveBigIntegerField('بازدید صفحهٔ جزئیات', default=0)
    approved_review_delta = models.IntegerField('خالص تغییر دیدگاه‌های تأییدشده', default=0)
    rating_submissions = models.PositiveBigIntegerField('ثبت امتیاز', default=0)
    rating_changes = models.PositiveBigIntegerField('تغییر امتیاز', default=0)
    rating_points_added = models.PositiveBigIntegerField('مجموع امتیازهای ثبت‌شده', default=0)
    rating_points_delta = models.IntegerField('خالص تغییر امتیازها', default=0)
    favorite_additions = models.PositiveBigIntegerField('افزودن علاقه‌مندی', default=0)
    favorite_removals = models.PositiveBigIntegerField('حذف علاقه‌مندی', default=0)

    class Meta:
        verbose_name = 'آمار روزانهٔ پیشنهاد صفحهٔ خانه'
        verbose_name_plural = 'آمار روزانهٔ پیشنهادهای صفحهٔ خانه'
        ordering = ['-date']
        constraints = [
            models.UniqueConstraint(
                fields=('period', 'date'),
                name='unique_homepage_suggestion_daily_metric',
            ),
        ]


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, default='bi-folder', blank=True)  # Bootstrap icon

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['name']

    def __str__(self):
        return self.name

    def get_website_count(self):
        return self.websites.filter(
            status=Website.STATUS_APPROVED,
            is_deleted=False,
        ).count()

class Website(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار بررسی"),
        (STATUS_APPROVED, "تأیید شده"),
        (STATUS_REJECTED, "رد شده"),
    ]
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    url = models.URLField()
    description = models.TextField(blank=True, null=True)
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='websites'
    )

    # Use taggit's TaggableManager
    # Note: related_name='websites_tagged' is fine, but ensure it doesn't clash with other reverse relations
    tags = TaggableManager(blank=True, related_name='websites_tagged')

    # Owner info
    owner_name = models.CharField(max_length=100, blank=True, null=True)
    owner_email = models.EmailField(blank=True, null=True)
    hide_owner_info = models.BooleanField(default=False, verbose_name="مخفی کردن اطلاعات")

    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='deleted_websites',
    )
    deletion_reason = models.TextField(blank=True, default='')

    # Status
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    rejection_reason = models.TextField(blank=True, default='')
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='submitted_websites'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Rating
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    total_ratings = models.PositiveIntegerField(default=0)
    view_count = models.PositiveBigIntegerField(default=0)
    country_code = models.CharField(
        'کشور',
        max_length=2,
        choices=COUNTRY_CHOICES,
        blank=True,
    )
    country_source = models.CharField(
        'منبع کشور',
        max_length=8,
        choices=(
            ('domain', 'پیشنهاد دامنه'),
            ('owner', 'پیشنهاد ثبت‌کننده'),
            ('staff', 'تأیید کارکنان'),
        ),
        blank=True,
    )
    country_confirmed = models.BooleanField('کشور تأیید شده', default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title, allow_unicode=True)
            slug = base_slug
            # Avoid infinite loop if base_slug is empty
            if not slug:
                slug = f"website-{uuid.uuid4().hex[:8]}"
            if Website.objects.filter(slug=slug).exists():
                slug = f"{slug}-{uuid.uuid4().hex[:8]}"
            self.slug = slug
        else:
            # If slug is provided, ensure it's valid and unique
            base_slug = slugify(self.slug, allow_unicode=True)
            if not base_slug:
                base_slug = f"website-{uuid.uuid4().hex[:8]}"
            if Website.objects.exclude(pk=self.pk).filter(slug=base_slug).exists():
                self.slug = f"{base_slug}-{uuid.uuid4().hex[:8]}"
            else:
                self.slug = base_slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('website_detail', kwargs={'slug': self.slug})

    def update_rating(self):
        ratings = self.ratings.all()
        if ratings.exists():
            total = sum(r.rating for r in ratings)
            self.average_rating = total / ratings.count()
            self.total_ratings = ratings.count()
        else:
            self.average_rating = 0
            self.total_ratings = 0
        self.save(update_fields=['average_rating', 'total_ratings'])


class WebsiteFavorite(models.Model):
    collections = models.ManyToManyField(
        'WebsiteCollection',
        through='WebsiteCollectionMembership',
        related_name='website_favorites',
        blank=True,
    )
    website = models.ForeignKey(
        Website,
        on_delete=models.CASCADE,
        related_name='favorites',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='website_favorites',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=('website', 'user'),
                name='unique_website_favorite',
            ),
        ]

    def __str__(self):
        return f'{self.user.username} — {self.website.title}'


class WebsiteCollection(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='website_collections',
    )
    name = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'pk']
        constraints = [
            models.UniqueConstraint(
                Lower('name'),
                'user',
                name='unique_user_collection_name',
            ),
        ]
        verbose_name = 'مجموعهٔ وب‌سایت'
        verbose_name_plural = 'مجموعه‌های وب‌سایت'

    def __str__(self):
        return f'{self.name} — {self.user.username}'


class WebsiteCollectionMembership(models.Model):
    collection = models.ForeignKey(
        WebsiteCollection,
        on_delete=models.CASCADE,
        related_name='memberships',
    )
    favorite = models.ForeignKey(
        WebsiteFavorite,
        on_delete=models.CASCADE,
        related_name='collection_memberships',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'pk']
        constraints = [
            models.UniqueConstraint(
                fields=('collection', 'favorite'),
                name='unique_collection_favorite',
            ),
        ]
        verbose_name = 'عضویت وب‌سایت در مجموعه'
        verbose_name_plural = 'عضویت‌های وب‌سایت در مجموعه'

    def __str__(self):
        return f'{self.favorite.website.title} — {self.collection.name}'


class WebsiteMedia(models.Model):
    TYPE_THUMBNAIL = 'thumbnail'
    TYPE_SCREENSHOT = 'screenshot'
    TYPE_FAVICON = 'favicon'
    TYPE_CHOICES = (
        (TYPE_THUMBNAIL, 'تصویر بندانگشتی'),
        (TYPE_SCREENSHOT, 'تصویر صفحه'),
        (TYPE_FAVICON, 'آیکون وب‌سایت'),
    )

    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_CHOICES = (
        (STATUS_PENDING, 'در انتظار بررسی'),
        (STATUS_APPROVED, 'تأییدشده'),
        (STATUS_REJECTED, 'ردشده'),
    )

    SOURCE_OWNER_UPLOAD = 'owner_upload'
    SOURCE_STAFF_UPLOAD = 'staff_upload'
    SOURCE_SCREENSHOT_CAPTURE = 'screenshot_capture'
    SOURCE_FAVICON_FETCH = 'favicon_fetch'
    SOURCE_CHOICES = (
        (SOURCE_OWNER_UPLOAD, 'بارگذاری ثبت‌کننده'),
        (SOURCE_STAFF_UPLOAD, 'بارگذاری کارکنان'),
        (SOURCE_SCREENSHOT_CAPTURE, 'گرفتن تصویر خودکار'),
        (SOURCE_FAVICON_FETCH, 'دریافت آیکون'),
    )

    website = models.ForeignKey(
        Website,
        on_delete=models.CASCADE,
        related_name='media_assets',
    )
    asset_type = models.CharField(max_length=16, choices=TYPE_CHOICES)
    source = models.CharField(
        max_length=24,
        choices=SOURCE_CHOICES,
        default=SOURCE_OWNER_UPLOAD,
    )
    status = models.CharField(
        max_length=12,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    is_current = models.BooleanField(default=True)
    candidate_image = models.ImageField(
        storage=private_media_storage,
        upload_to='website-media/pending/',
        blank=True,
    )
    approved_image = models.ImageField(
        storage=private_media_storage,
        upload_to='website-media/approved/',
        blank=True,
    )
    submitted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='submitted_website_media',
    )
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_website_media',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_asset_type_display()} — {self.website.title}'

class Rating(models.Model):
    website = models.ForeignKey(Website, on_delete=models.CASCADE, related_name='ratings')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 6)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['website', 'user']

    def __str__(self):
        return f"{self.website.title} - {self.rating} stars"

class Review(models.Model):
    website = models.ForeignKey(Website, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField()
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Review by {self.user.username} on {self.website.title}"

class Report(models.Model):
    REPORT_CHOICES = [
        ('broken', 'لینک خراب'),
        ('shutdown', 'وب‌سایت غیرفعال'),
        ('inappropriate', 'محتوای نامناسب'),
        ('scam', 'کلاهبرداری/فیشینگ'),
        ('other', 'دیگر'),
    ]
    website = models.ForeignKey(Website, on_delete=models.CASCADE, related_name='reports')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    report_type = models.CharField(max_length=20, choices=REPORT_CHOICES)
    description = models.TextField(blank=True)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Report on {self.website.title}"
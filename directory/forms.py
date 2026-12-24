# directory/forms.py
"""
Forms for WebJin directory app.

Phase 0 fix:
- WebsiteSubmitForm: full model fields restored (edit / full submit)
- QuickSubmitForm: Meta.fields = ['title', 'url'] only; captcha is an extra field
- tags.set() runs only after the Website row has a primary key
"""

from datetime import timedelta
import re

from django import forms
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.utils import timezone
from django.utils.text import slugify
from django.core.files.base import ContentFile
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import AdvertisingScript, Website, WebsiteCollection
from .countries import suggest_country_code
from taggit.models import Tag
from captcha.fields import CaptchaField


def _contains_script_element(value):
    return bool(re.search(r'<\s*/?\s*script\b', value, re.IGNORECASE))


class AdvertisingScriptForm(forms.ModelForm):
    SLOT_SCRIPT_FIELDS = (
        'index_inline_script',
        'detail_inline_script',
        'detail_sidebar_script',
        'footer_inline_script',
    )

    class Meta:
        model = AdvertisingScript
        fields = [
            'script_text',
            'index_inline_script',
            'detail_inline_script',
            'detail_sidebar_script',
            'footer_inline_script',
            'is_enabled',
            'is_index_inline_enabled',
            'is_detail_inline_enabled',
            'is_detail_sidebar_enabled',
            'is_footer_inline_enabled',
        ]
        labels = {
            'script_text': 'اسکریپت بارگذاری سراسری Yektanet',
            'index_inline_script': 'اسکریپت میان‌صفحهٔ خانه',
            'detail_inline_script': 'اسکریپت میان‌صفحهٔ جزئیات',
            'detail_sidebar_script': 'اسکریپت کنار جزئیات',
            'footer_inline_script': 'اسکریپت پایین صفحه',
            'is_enabled': 'بارگذاری تبلیغات',
            'is_index_inline_enabled': 'تبلیغ میان‌صفحهٔ خانه',
            'is_detail_inline_enabled': 'تبلیغ میان‌صفحهٔ جزئیات',
            'is_detail_sidebar_enabled': 'تبلیغ کنار جزئیات',
            'is_footer_inline_enabled': 'تبلیغ پایین صفحه',
        }
        widgets = {
            'script_text': forms.Textarea(
                attrs={
                    'class': 'form-control font-monospace',
                    'rows': 8,
                    'dir': 'ltr',
                    'spellcheck': 'false',
                }
            ),
            'index_inline_script': forms.Textarea(
                attrs={
                    'class': 'form-control font-monospace',
                    'rows': 5,
                    'dir': 'ltr',
                    'spellcheck': 'false',
                }
            ),
            'detail_inline_script': forms.Textarea(
                attrs={
                    'class': 'form-control font-monospace',
                    'rows': 5,
                    'dir': 'ltr',
                    'spellcheck': 'false',
                }
            ),
            'detail_sidebar_script': forms.Textarea(
                attrs={
                    'class': 'form-control font-monospace',
                    'rows': 5,
                    'dir': 'ltr',
                    'spellcheck': 'false',
                }
            ),
            'footer_inline_script': forms.Textarea(
                attrs={
                    'class': 'form-control font-monospace',
                    'rows': 5,
                    'dir': 'ltr',
                    'spellcheck': 'false',
                }
            ),
            'is_enabled': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_index_inline_enabled': forms.CheckboxInput(
                attrs={'class': 'form-check-input'}
            ),
            'is_detail_inline_enabled': forms.CheckboxInput(
                attrs={'class': 'form-check-input'}
            ),
            'is_detail_sidebar_enabled': forms.CheckboxInput(
                attrs={'class': 'form-check-input'}
            ),
            'is_footer_inline_enabled': forms.CheckboxInput(
                attrs={'class': 'form-check-input'}
            ),
        }

    def clean_script_text(self):
        script_text = self.cleaned_data['script_text'].strip()
        if _contains_script_element(script_text):
            raise ValidationError(
                'تگ‌های <script> را وارد نکنید؛ فقط کد جاوااسکریپت داخل تگ را درج کنید.'
            )
        return script_text

    def clean(self):
        cleaned_data = super().clean()
        for field_name in self.SLOT_SCRIPT_FIELDS:
            script_text = cleaned_data.get(field_name, '').strip()
            if _contains_script_element(script_text):
                self.add_error(
                    field_name,
                    ValidationError(
                        'تگ‌های <script> را وارد نکنید؛ فقط کد جاوااسکریپت داخل تگ را درج کنید.'
                    ),
                )
            else:
                cleaned_data[field_name] = script_text
        return cleaned_data


class HomepageSuggestionForm(forms.Form):
    website = forms.ModelChoiceField(
        queryset=Website.objects.filter(
            status=Website.STATUS_APPROVED,
            is_deleted=False,
        ).order_by('title'),
        label='وب‌سایت',
        empty_label='یک وب‌سایت تأییدشده انتخاب کنید',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    duration_hours = forms.IntegerField(
        min_value=1,
        initial=720,
        label='مدت نمایش (ساعت)',
        help_text='مدت نمایش از زمان افزودن یا تمدید پیشنهاد محاسبه می‌شود.',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
    )

    def clean_duration_hours(self):
        duration_hours = self.cleaned_data['duration_hours']
        try:
            timezone.now() + timedelta(hours=duration_hours)
        except OverflowError as error:
            raise ValidationError(
                'مدت نمایش از محدودهٔ زمانی قابل پشتیبانی بیشتر است.'
            ) from error
        return duration_hours


class WebsiteCollectionForm(forms.ModelForm):
    class Meta:
        model = WebsiteCollection
        fields = ['name']
        labels = {'name': 'نام مجموعه'}
        widgets = {
            'name': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'id': 'createCollectionName',
                    'maxlength': '80',
                    'autocomplete': 'off',
                }
            ),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if not name:
            raise ValidationError('نام مجموعه را وارد کنید.')
        collections = WebsiteCollection.objects.filter(
            user=self.user,
            name__iexact=name,
        )
        if self.instance.pk:
            collections = collections.exclude(pk=self.instance.pk)
        if collections.exists():
            raise ValidationError('مجموعه‌ای با این نام از قبل وجود دارد.')
        return name


class FavoriteCollectionsForm(forms.Form):
    collections = forms.ModelMultipleChoiceField(
        queryset=WebsiteCollection.objects.none(),
        required=False,
        label='مجموعه‌ها',
        widget=forms.SelectMultiple(attrs={'class': 'form-select'}),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['collections'].queryset = WebsiteCollection.objects.filter(
            user=user,
        )


def _compress_uploaded_image(uploaded_image, max_dimensions):
    if uploaded_image.size > 12 * 1024 * 1024:
        raise ValidationError('حجم تصویر نباید بیشتر از ۱۲ مگابایت باشد.')
    try:
        uploaded_image.seek(0)
        with Image.open(uploaded_image) as source:
            image = ImageOps.exif_transpose(source)
            image.thumbnail(max_dimensions, Image.Resampling.LANCZOS)
            if image.mode not in ('RGB', 'RGBA'):
                image = image.convert('RGBA' if 'A' in image.getbands() else 'RGB')
            output = BytesIO()
            image.save(output, format='WEBP', quality=82, method=6)
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ) as error:
        raise ValidationError('فایل بارگذاری‌شده تصویر معتبر نیست.') from error
    return ContentFile(
        output.getvalue(),
        name=f'{Path(uploaded_image.name).stem}.webp',
    )


class WebsiteSubmitForm(forms.ModelForm):
    """
    Full submit / edit form.
    Model fields via Meta; custom_slug and tags_input are extra non-model fields.
    """

    custom_slug = forms.SlugField(
        required=False,
        label='اسلاگ سفارشی',
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'my-website'}
        ),
    )
    tags_input = forms.CharField(
        required=False,
        label='برچسب‌ها',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'برچسب را تایپ کنید... (با کاما جدا کنید)',
                'id': 'tagInput',
                'autocomplete': 'off',
            }
        ),
    )
    thumbnail_upload = forms.ImageField(
        required=False,
        label='تصویر بندانگشتی',
        help_text='تصویر پس از بررسی کارکنان نمایش داده می‌شود.',
    )
    screenshot_upload = forms.ImageField(
        required=False,
        label='تصویر صفحهٔ وب‌سایت',
        help_text='تصویر پس از بررسی کارکنان نمایش داده می‌شود.',
    )
    favicon_upload = forms.ImageField(
        required=False,
        label='آیکون وب‌سایت',
        help_text='آیکون پس از بررسی کارکنان نمایش داده می‌شود.',
    )

    class Meta:
        model = Website
        labels = {'country_code': 'کشور پیشنهادی'}
        help_texts = {
            'country_code': 'کشور پیشنهادی تا زمان تأیید کارکنان نمایش داده نمی‌شود.'
        }
        fields = [
            'title',
            'url',
            'description',
            'category',
            'country_code',
            'owner_name',
            'owner_email',
            'hide_owner_info',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        widgets = {
            'title': {'class': 'form-control', 'placeholder': 'عنوان وب‌سایت'},
            'url': {'class': 'form-control', 'placeholder': 'example.com'},
            'description': {
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'توضیحات...',
            },
            'category': {'class': 'form-control'},
            'country_code': {'class': 'form-select'},
            'owner_name': {'class': 'form-control', 'placeholder': 'نام شما'},
            'owner_email': {'class': 'form-control', 'placeholder': 'ایمیل شما'},
            'hide_owner_info': {'class': 'form-check-input mt-2'},
        }
        for name, attrs in widgets.items():
            if name in self.fields:
                self.fields[name].widget.attrs.update(attrs)
        for field_name in ('thumbnail_upload', 'screenshot_upload', 'favicon_upload'):
            self.fields[field_name].widget.attrs.update(
                {'class': 'form-control', 'accept': 'image/*'}
            )

    def clean_thumbnail_upload(self):
        image = self.cleaned_data.get('thumbnail_upload')
        return _compress_uploaded_image(image, (640, 480)) if image else image

    def clean_screenshot_upload(self):
        image = self.cleaned_data.get('screenshot_upload')
        return _compress_uploaded_image(image, (1600, 1000)) if image else image

    def clean_favicon_upload(self):
        image = self.cleaned_data.get('favicon_upload')
        return _compress_uploaded_image(image, (256, 256)) if image else image

    def clean(self):
        cleaned_data = super().clean()
        total_size = sum(
            image.size
            for field_name in (
                'thumbnail_upload',
                'screenshot_upload',
                'favicon_upload',
            )
            if (image := self.files.get(field_name))
        )
        if total_size > 20 * 1024 * 1024:
            raise ValidationError('حجم مجموع تصاویر نباید بیشتر از ۲۰ مگابایت باشد.')
        return cleaned_data

    def clean_url(self):
        url = self.cleaned_data.get('url', '').strip()
        if not url:
            raise ValidationError('آدرس وب‌سایت الزامی است.')
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
        try:
            validator = URLValidator(schemes=['http', 'https'])
            validator(url)
        except ValidationError:
            raise ValidationError('آدرس وب‌سایت معتبر نیست.')
        return url

    def clean_custom_slug(self):
        slug = self.cleaned_data.get('custom_slug', '').strip()
        if slug:
            slug = slugify(slug, allow_unicode=True)
            qs = Website.objects.filter(slug=slug)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError('این اسلاگ قبلاً استفاده شده است.')
        return slug

    def save(self, commit=True):
        prior_country_code = self.instance.country_code if self.instance.pk else ''
        prior_country_confirmed = (
            self.instance.country_confirmed if self.instance.pk else False
        )
        website = super().save(commit=False)

        country_code = self.cleaned_data.get('country_code', '')
        if country_code and country_code != prior_country_code:
            website.country_source = 'owner'
            website.country_confirmed = False
        elif not country_code:
            if prior_country_confirmed:
                website.country_source = ''
                website.country_confirmed = False
            else:
                website.country_code = suggest_country_code(website.url)
                website.country_source = 'domain' if website.country_code else ''
                website.country_confirmed = False

        custom_slug = self.cleaned_data.get('custom_slug')
        if custom_slug:
            website.slug = slugify(custom_slug, allow_unicode=True)
            base_slug = website.slug
            if (
                Website.objects.exclude(pk=website.pk or 0)
                .filter(slug=base_slug)
                .exists()
            ):
                import uuid

                website.slug = f'{base_slug}-{uuid.uuid4().hex[:8]}'

        tags_input = self.cleaned_data.get('tags_input', '') or ''
        tag_names = [t.strip() for t in tags_input.split(',') if t.strip()]

        if commit:
            website.save()
            # taggit requires a saved instance (pk) before .set()
            if tag_names:
                website.tags.set(tag_names)
            elif tags_input == '' and self.instance and self.instance.pk:
                # empty string from edit form can clear tags if UI sends empty
                pass
        else:
            # caller must save then apply tags
            self._pending_tags = tag_names

        return website


def tag_suggestions(request):
    query = request.GET.get('q', '')
    if len(query) < 1:
        return JsonResponse({'tags': []})

    tags = Tag.objects.filter(name__icontains=query)[:10]
    return JsonResponse(
        {
            'tags': [
                {'id': t.id, 'name': t.name, 'slug': t.slug} for t in tags
            ]
        }
    )


class RatingForm(forms.Form):
    rating = forms.ChoiceField(
        choices=[(i, '⭐' * i) for i in range(1, 6)],
        widget=forms.RadioSelect(attrs={'class': 'rating-star'}),
        label='امتیاز شما',
    )


class ReviewForm(forms.Form):
    content = forms.CharField(
        widget=forms.Textarea(
            attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'دیدگاه خود را بنویسید...',
            }
        ),
        label='دیدگاه شما',
    )


class ReportForm(forms.Form):
    REPORT_CHOICES = [
        ('broken', 'لینک خراب'),
        ('shutdown', 'وب‌سایت غیرفعال'),
        ('inappropriate', 'محتوای نامناسب'),
        ('scam', 'کلاهبرداری/فیشینگ'),
        ('other', 'دیگر'),
    ]
    report_type = forms.ChoiceField(
        choices=REPORT_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        label='نوع گزارش',
    )
    description = forms.CharField(
        widget=forms.Textarea(
            attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'توضیحات بیشتر',
            }
        ),
        required=False,
        label='توضیحات',
    )


class QuickSubmitForm(forms.ModelForm):
    """
    Minimal public submit form for guests: title + url + captcha.
    View builds the Website instance manually from cleaned_data.
    """

    title = forms.CharField(
        max_length=200,
        label='عنوان وب‌سایت',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'مثال: فروشگاه آنلاین دیجی‌کالا',
            }
        ),
    )
    url = forms.CharField(
        label='آدرس وب‌سایت',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'example.com',
            }
        ),
    )
    captcha = CaptchaField(label='کد امنیتی')

    class Meta:
        model = Website
        fields = ['title', 'url']

    def clean_url(self):
        url = self.cleaned_data.get('url', '').strip()
        if not url:
            raise ValidationError('آدرس وب‌سایت الزامی است.')
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
        try:
            validator = URLValidator(schemes=['http', 'https'])
            validator(url)
        except ValidationError:
            raise ValidationError('آدرس وب‌سایت معتبر نیست.')
        return url

    def clean_title(self):
        title = self.cleaned_data.get('title', '').strip()
        if not title:
            raise ValidationError('عنوان وب‌سایت الزامی است.')
        return title


class PublicWebsiteSubmitForm(WebsiteSubmitForm):
    """Public submit: full optional details + captcha (AJAX or classic POST)."""

    captcha = CaptchaField(
        label='کد امنیتی',
        error_messages={
            'invalid': 'کد امنیتی نادرست است.',
            'required': 'کد امنیتی الزامی است.',
        },
    )

    class Meta(WebsiteSubmitForm.Meta):
        fields = [
            'title',
            'url',
            'description',
            'category',
            'owner_name',
            'owner_email',
            'hide_owner_info',
        ]


from functools import wraps
import mimetypes
from urllib.parse import urlencode

from django.urls import reverse
from django.db.models.manager import BaseManager
from django.shortcuts import render, get_object_or_404, redirect
from django.http import FileResponse, Http404, HttpResponseForbidden, JsonResponse
from django.contrib import messages
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login, logout, authenticate
from django.db import transaction
from django.db.models import Exists, F, OuterRef, Q, Count, Prefetch
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django_ratelimit.decorators import ratelimit
import json
from django.views.decorators.http import require_GET, require_POST
from django.contrib.admin.views.decorators import staff_member_required
from .models import (
    AdvertisingScript,
    HomepageSuggestion,
    HomepageSuggestionDailyMetric,
    HomepageSuggestionPeriod,
    HomepageSuggestionSettings,
    Website,
    WebsiteCollection,
    WebsiteCollectionMembership,
    WebsiteFavorite,
    WebsiteMedia,
    Category,
    Rating,
    Review,
    Report,
)
from contact.models import Contact
from .forms import (
    AdvertisingScriptForm,
    FavoriteCollectionsForm,
    HomepageSuggestionForm,
    WebsiteCollectionForm,
    WebsiteSubmitForm,
    PublicWebsiteSubmitForm,
    RatingForm,
    ReviewForm,
    ReportForm,
    QuickSubmitForm,
)
from taggit.models import Tag
import random

def is_admin(user):
    return user.is_staff


def staff_ajax_required(view_func):
    protected_view = staff_member_required(view_func)

    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            return JsonResponse(
                {'status': 'error', 'message': 'شما اجازه انجام این عملیات را ندارید.'},
                status=403,
            )
        return protected_view(request, *args, **kwargs)

    return wrapped_view


def _soft_delete_website(website, actor, reason):
    website.is_deleted = True
    website.deleted_at = timezone.now()
    website.deleted_by = actor
    website.deletion_reason = (reason or '').strip()
    website.save(
        update_fields=('is_deleted', 'deleted_at', 'deleted_by', 'deletion_reason', 'updated_at')
    )


def _save_website_media(website, form, request):
    source = (
        WebsiteMedia.SOURCE_STAFF_UPLOAD
        if request.user.is_authenticated and request.user.is_staff
        else WebsiteMedia.SOURCE_OWNER_UPLOAD
    )
    for form_field, asset_type in (
        ('thumbnail_upload', WebsiteMedia.TYPE_THUMBNAIL),
        ('screenshot_upload', WebsiteMedia.TYPE_SCREENSHOT),
        ('favicon_upload', WebsiteMedia.TYPE_FAVICON),
    ):
        image = form.cleaned_data.get(form_field)
        if image:
            WebsiteMedia.objects.create(
                website=website,
                asset_type=asset_type,
                source=source,
                candidate_image=image,
                submitted_by=request.user if request.user.is_authenticated else None,
            )


def _approved_media_prefetch():
    return Prefetch(
        'media_assets',
        queryset=WebsiteMedia.objects.filter(
            status=WebsiteMedia.STATUS_APPROVED,
            is_current=True,
        ),
        to_attr='approved_media_assets',
    )


# ==================== Home Page ====================
HOMEPAGE_SUGGESTION_METRIC_FIELDS = frozenset({
    'suggestion_impressions',
    'suggestion_clicks',
    'detail_views',
    'approved_review_delta',
    'rating_submissions',
    'rating_changes',
    'rating_points_added',
    'rating_points_delta',
    'favorite_additions',
    'favorite_removals',
})


def _record_homepage_suggestion_metric(period, metric_name, amount=1):
    return _record_homepage_suggestion_metrics(
        period,
        {metric_name: amount},
    )


def _record_homepage_suggestion_metrics(period, metric_increments):
    unsupported_fields = set(metric_increments) - HOMEPAGE_SUGGESTION_METRIC_FIELDS
    if unsupported_fields:
        raise ValueError(
            f'Unsupported homepage suggestion metrics: {sorted(unsupported_fields)}'
        )
    now = timezone.now()
    website = period.suggestion.website
    if (
        not HomepageSuggestionSettings.get_configuration().use_curated_suggestions
        or
        period.ended_at is not None
        or not period.started_at <= now < period.expires_at
        or not period.suggestion.is_active
        or website.status != Website.STATUS_APPROVED
        or website.is_deleted
    ):
        return False

    daily_metric, _created = HomepageSuggestionDailyMetric.objects.get_or_create(
        period=period,
        date=timezone.localdate(now),
    )
    HomepageSuggestionDailyMetric.objects.filter(pk=daily_metric.pk).update(
        **{
            metric_name: F(metric_name) + amount
            for metric_name, amount in metric_increments.items()
        }
    )
    return True


def _record_current_homepage_suggestion_metric(website, metric_name, amount=1):
    return _record_current_homepage_suggestion_metrics(
        website,
        {metric_name: amount},
    )


def _record_current_homepage_suggestion_metrics(website, metric_increments):
    now = timezone.now()
    period = HomepageSuggestionPeriod.objects.select_related(
        'suggestion',
        'suggestion__website',
    ).filter(
        suggestion__website=website,
        suggestion__is_active=True,
        suggestion__website__status=Website.STATUS_APPROVED,
        suggestion__website__is_deleted=False,
        ended_at__isnull=True,
        started_at__lte=now,
        expires_at__gt=now,
    ).first()
    if period is None:
        return False
    return _record_homepage_suggestion_metrics(period, metric_increments)


def _attach_user_favorites(request, websites):
    websites = list(websites)
    for website in websites:
        website.user_favorite = None
        website.collection_picker_open = False

    if not request.user.is_authenticated:
        return []

    website_collections = list(
        WebsiteCollection.objects.filter(user=request.user)
    )
    website_ids = {website.pk for website in websites}
    if not website_ids:
        return website_collections

    favorites = WebsiteFavorite.objects.filter(
        user=request.user,
        website_id__in=website_ids,
    ).prefetch_related(
        Prefetch(
            'collections',
            queryset=WebsiteCollection.objects.filter(user=request.user),
        ),
    )
    favorites_by_website = {
        favorite.website_id: favorite for favorite in favorites
    }
    for website in websites:
        favorite = favorites_by_website.get(website.pk)
        website.user_favorite = favorite
        website.collection_picker_open = bool(
            favorite
            and request.GET.get('open_collection') == str(favorite.pk)
        )
    return website_collections


def index(request):
    websites = Website.objects.filter(
        status=Website.STATUS_APPROVED,
        is_deleted=False,
    ).select_related('category')
    categories = Category.objects.annotate(
        website_count=Count(
            'websites',
            filter=Q(
                websites__status=Website.STATUS_APPROVED,
                websites__is_deleted=False,
            ),
        )
    )
    all_tags = Tag.objects.annotate(
        website_count=Count(
            'websites_tagged',
            filter=Q(
                websites_tagged__status=Website.STATUS_APPROVED,
                websites_tagged__is_deleted=False,
            ),
        )
    ).order_by('-website_count')[:10]

    category_slug = request.GET.get('category')
    selected_category = None
    if category_slug:
        # Soft filter: unknown slug → empty list (200), not 404
        selected_category = Category.objects.filter(slug=category_slug).first()
        if selected_category:
            websites = websites.filter(category=selected_category)
        else:
            websites = websites.none()

    tag_slug = request.GET.get('tag')
    selected_tag = None
    if tag_slug:
        selected_tag = Tag.objects.filter(slug=tag_slug).first()
        if selected_tag:
            websites = websites.filter(tags__slug=tag_slug)
        else:
            websites = websites.none()

    search = request.GET.get('search')
    if search:
        websites = websites.filter(
            Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(tags__name__icontains=search)
        ).distinct()

    featured_websites = []
    is_curated_suggestions = False
    if not (category_slug or tag_slug or search):
        suggestion_settings = HomepageSuggestionSettings.get_configuration()
        if suggestion_settings.use_curated_suggestions:
            is_curated_suggestions = True
            now = timezone.now()
            featured_suggestions = list(
                HomepageSuggestionPeriod.objects.filter(
                    suggestion__is_active=True,
                    ended_at__isnull=True,
                    started_at__lte=now,
                    expires_at__gt=now,
                    suggestion__website__status=Website.STATUS_APPROVED,
                    suggestion__website__is_deleted=False,
                )
                .select_related(
                    'suggestion',
                    'suggestion__website',
                    'suggestion__website__category',
                )
                .order_by('-started_at')[:6]
            )
            for suggestion_period in featured_suggestions:
                website = suggestion_period.suggestion.website
                website.suggestion_click_url = reverse(
                    'record_homepage_suggestion_click_ajax',
                    args=(suggestion_period.pk,),
                )
                featured_websites.append(website)
                _record_homepage_suggestion_metric(
                    suggestion_period,
                    'suggestion_impressions',
                )
        else:
            eligible_websites = Website.objects.filter(
                status=Website.STATUS_APPROVED,
                is_deleted=False,
            ).select_related('category')
            recent_candidates = list(eligible_websites.order_by('-created_at')[:24])
            random.shuffle(recent_candidates)
            random_websites = recent_candidates[:2]
            recent_websites = sorted(
                recent_candidates,
                key=lambda website: website.created_at,
                reverse=True,
            )[:2]
            rated_websites = list(
                eligible_websites.filter(total_ratings__gt=0).order_by(
                    '-average_rating',
                    '-total_ratings',
                    '-created_at',
                )[:2]
            )

            selected_ids = set()
            for website_pool in (
                random_websites,
                recent_websites,
                rated_websites,
                recent_candidates,
            ):
                for website in website_pool:
                    if website.pk not in selected_ids:
                        featured_websites.append(website)
                        selected_ids.add(website.pk)
                        if len(featured_websites) == 6:
                            break
                if len(featured_websites) == 6:
                    break

    paginator = Paginator(websites, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    page_websites = list(page_obj.object_list)
    media_website_ids = {
        website.pk for website in (*featured_websites, *page_websites)
    }
    approved_media_by_website = {}
    if media_website_ids:
        for asset in WebsiteMedia.objects.filter(
            website_id__in=media_website_ids,
            status=WebsiteMedia.STATUS_APPROVED,
            is_current=True,
        ):
            approved_media_by_website.setdefault(asset.website_id, []).append(asset)
    for website in (*featured_websites, *page_websites):
        website.approved_media_assets = approved_media_by_website.get(website.pk, [])
    website_collections = _attach_user_favorites(
        request,
        (*featured_websites, *page_websites),
    )

    is_search_page = bool(search)
    has_unknown_filter = bool(
        (category_slug and selected_category is None)
        or (tag_slug and selected_tag is None)
    )
    is_noindex = is_search_page or has_unknown_filter or page_obj.number > 1
    canonical_url = request.build_absolute_uri(request.path)

    if selected_category:
        seo_title = f"{selected_category.name} - راهنمای وب ایران"
        seo_description = (
            selected_category.description.strip()
            or f"وب‌سایت‌های دسته‌بندی {selected_category.name} در وب‌جین"
        )
    elif selected_tag:
        seo_title = f"{selected_tag.name} - راهنمای وب ایران"
        seo_description = f"وب‌سایت‌های دارای برچسب {selected_tag.name} در وب‌جین"
    elif search:
        seo_title = f"نتیجه جستجو برای {search} - وب‌جین"
        seo_description = f"نتایج جستجو برای «{search}» در فهرست وب‌سایت‌های ایرانی"
    else:
        seo_title = "وب‌جین | فهرست وب‌سایت‌های ایرانی و فارسی"
        seo_description = (
            "فهرست وب‌سایت‌های ایرانی و فارسی؛ جستجو، دسته‌بندی و معرفی "
            "وب‌سایت‌ها بر اساس برچسب"
        )

    context = {
        'page_obj': page_obj,
        'categories': categories,
        'all_tags': all_tags,
        'featured_websites': featured_websites,
        'website_collections': website_collections,
        'is_curated_suggestions': is_curated_suggestions,
        'page_range': paginator.get_elided_page_range(page_obj.number),
        'category_slug': category_slug,
        'selected_category': selected_category,
        'tag_slug': tag_slug,
        'selected_tag': selected_tag,
        'seo_title': seo_title,
        'seo_description': seo_description[:160],
        'canonical_url': canonical_url,
        'is_noindex': is_noindex,
    }
    return render(request, 'directory/index.html', context)

def search_suggestions(request):
    query = request.GET.get('q', '')
    if len(query) < 2:
        return JsonResponse({'suggestions': []})

    websites = Website.objects.filter(
        status=Website.STATUS_APPROVED,
        is_deleted=False,
        title__icontains=query
    )[:5]

    tags = Tag.objects.filter(name__icontains=query)[:5]

    suggestions = []
    for w in websites:
        suggestions.append({
            'type': 'website',
            'title': w.title,
            'url': w.get_absolute_url(),
            'icon': 'bi-globe'
        })
    for t in tags:
        suggestions.append({
            'type': 'tag',
            'title': t.name,
            'url': f'?tag={t.slug}',
            'icon': 'bi-tag'
        })

    return JsonResponse({'suggestions': suggestions[:10]})

def website_detail(request, slug):
    now = timezone.now()
    active_suggestion_periods = HomepageSuggestionPeriod.objects.filter(
        suggestion__website_id=OuterRef('pk'),
        suggestion__is_active=True,
        suggestion__website__status=Website.STATUS_APPROVED,
        suggestion__website__is_deleted=False,
        ended_at__isnull=True,
        started_at__lte=now,
        expires_at__gt=now,
    ).filter(
        Exists(
            HomepageSuggestionSettings.objects.filter(
                pk=1,
                use_curated_suggestions=True,
            )
        )
    )
    website = get_object_or_404(
        Website.objects.select_related('category')
        .annotate(
            has_active_homepage_suggestion=Exists(active_suggestion_periods),
            approved_review_count=Count(
                'reviews',
                filter=Q(reviews__is_approved=True),
                distinct=True,
            )
        )
        .prefetch_related('tags', _approved_media_prefetch()),
        slug=slug,
    )
    is_owner = request.user.is_authenticated and website.created_by_id == request.user.id
    can_edit_website = is_owner or request.user.is_staff
    if website.is_deleted:
        if not can_edit_website:
            raise Http404
    elif website.status != Website.STATUS_APPROVED:
        raise Http404
    elif (
        request.method == 'GET'
        and not request.user.is_staff
        and not is_owner
    ):
        updated_count = Website.objects.filter(
            pk=website.pk,
            status=Website.STATUS_APPROVED,
            is_deleted=False,
        ).update(view_count=F('view_count') + 1)
        if updated_count:
            website.view_count += 1
            if website.has_active_homepage_suggestion:
                _record_current_homepage_suggestion_metric(website, 'detail_views')

    # Prefer shared tags (prefetch avoids extra tag-id query); fill with category
    tag_ids = [t.id for t in website.tags.all()]
    related_list = []
    if tag_ids and not website.is_deleted:
        related_list = list(
            Website.objects.filter(
                status=Website.STATUS_APPROVED,
                is_deleted=False,
                tags__id__in=tag_ids,
            )
            .exclude(id=website.id)
            .distinct()
            .select_related('category')[:4]
        )
    if len(related_list) < 4 and website.category_id:
        need = 4 - len(related_list)
        exclude_ids = [website.id] + [w.id for w in related_list]
        related_list.extend(
            list(
                Website.objects.filter(
                    status=Website.STATUS_APPROVED,
                    is_deleted=False,
                    category_id=website.category_id,
                )
                .exclude(id__in=exclude_ids)
                .select_related('category')[:need]
            )
        )
    related_websites = related_list

    reviews = website.reviews.filter(is_approved=True)[:10] if not website.is_deleted else []
    approved_review_count = (
        website.approved_review_count if not website.is_deleted else 0
    )

    user_rating = None
    user_review = None
    user_report = None
    is_favorite = False
    user_favorite = None
    website_collections = []

    if request.user.is_authenticated and not website.is_deleted:
        user_rating = website.ratings.filter(user=request.user).first()
        user_review = website.reviews.filter(user=request.user).first()
        user_report = website.reports.filter(user=request.user).first()
        website_collections = _attach_user_favorites(request, [website])
        user_favorite = website.user_favorite
        is_favorite = user_favorite is not None

    rating_form = RatingForm()
    review_form = ReviewForm()
    report_form = ReportForm()
    can_restore_website = (
        request.user.is_staff
        or (is_owner and website.deleted_by_id == request.user.id)
    )
    seo_description = (
        (website.description or '').strip()
        or f"{website.title} در فهرست وب‌سایت‌های ایرانی وب‌جین"
    )

    context = {
        'website': website,
        'related_websites': related_websites,
        'reviews': reviews,
        'approved_review_count': approved_review_count,
        'rating_form': rating_form,
        'review_form': review_form,
        'report_form': report_form,
        'user_rating': user_rating,
        'user_review': user_review,
        'user_report': user_report,
        'is_favorite': is_favorite,
        'user_favorite': user_favorite,
        'website_collections': website_collections,
        'is_owner': is_owner,
        'can_edit_website': can_edit_website and not website.is_deleted,
        'can_restore_website': can_restore_website,
        'seo_title': f"{website.title} - راهنمای وب ایران",
        'seo_description': seo_description[:160],
        'canonical_url': request.build_absolute_uri(
            reverse('website_detail', kwargs={'slug': website.slug})
        ),
        'is_noindex': website.is_deleted or website.status != Website.STATUS_APPROVED,
    }
    return render(request, 'directory/detail.html', context)

# ==================== Rating, Review, Report ====================
@login_required
@require_POST
@ratelimit(key='user', rate='20/m', method='POST', block=False)
def rate_website(request, slug):
    """Record 1–5 star rating. Ratelimit is advisory (block=False) so tests/dev never drop writes."""
    website = get_object_or_404(
        Website, slug=slug, status=Website.STATUS_APPROVED, is_deleted=False
    )
    rating_value = request.POST.get('rating')
    try:
        score = int(rating_value)
    except (TypeError, ValueError):
        messages.error(request, 'امتیاز نامعتبر است.')
        return redirect('website_detail', slug=slug)
    if score < 1 or score > 5:
        messages.error(request, 'امتیاز باید بین ۱ تا ۵ باشد.')
        return redirect('website_detail', slug=slug)

    previous_rating = Rating.objects.filter(
        website=website,
        user=request.user,
    ).values_list('rating', flat=True).first()
    _rating, created = Rating.objects.update_or_create(
        website=website,
        user=request.user,
        defaults={'rating': score},
    )
    if created:
        _record_current_homepage_suggestion_metrics(
            website,
            {
                'rating_submissions': 1,
                'rating_points_added': score,
                'rating_points_delta': score,
            },
        )
    elif previous_rating != score:
        _record_current_homepage_suggestion_metrics(
            website,
            {
                'rating_changes': 1,
                'rating_points_delta': score - previous_rating,
            },
        )
    website.update_rating()
    messages.success(request, 'امتیاز شما ثبت شد!')
    return redirect('website_detail', slug=slug)

@login_required
@require_POST
def review_website(request, slug):
    website = get_object_or_404(
        Website, slug=slug, status=Website.STATUS_APPROVED, is_deleted=False
    )
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            Review.objects.create(
                website=website,
                user=request.user,
                content=form.cleaned_data['content'],
            )
            messages.success(request, 'دیدگاه شما پس از تأیید مدیر منتشر می‌شود.')
        else:
            messages.error(request, 'دیدگاه شما ثبت نشد. لطفاً متن را بررسی کنید.')
    return redirect('website_detail', slug=slug)

@login_required
@require_POST
def report_website(request, slug):
    website = get_object_or_404(
        Website, slug=slug, status=Website.STATUS_APPROVED, is_deleted=False
    )
    existing_report = website.reports.filter(user=request.user).exists()
    if existing_report:
        messages.warning(request, 'شما قبلاً این وب‌سایت را گزارش کرده‌اید.')
        return redirect('website_detail', slug=slug)

    if request.method == 'POST':
        form = ReportForm(request.POST)
        if form.is_valid():
            Report.objects.create(
                website=website,
                user=request.user,
                report_type=form.cleaned_data['report_type'],
                description=form.cleaned_data.get('description', '')
            )
            messages.success(request, 'گزارش شما ثبت شد. متشکریم!')
        else:
            messages.error(request, 'گزارش شما ثبت نشد. لطفاً اطلاعات را بررسی کنید.')
    return redirect('website_detail', slug=slug)

def _wants_json(request):
    """True for AJAX / fetch clients."""
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return True
    accept = request.headers.get('Accept', '')
    return 'application/json' in accept and 'text/html' not in accept.split(',')[0]


def submit_website(request):
    """
    Public website submission.
    - Progressive enhancement: classic POST works without JS.
    - AJAX (fetch + X-Requested-With / Accept JSON): returns JSON.
    Uses PublicWebsiteSubmitForm (full fields + django-simple-captcha).
    """
    categories = Category.objects.all()

    if request.method == 'POST':
        form_data = request.POST
        if request.user.is_authenticated:
            form_data = request.POST.copy()
            form_data.pop('owner_name', None)
            form_data.pop('owner_email', None)
        form = PublicWebsiteSubmitForm(form_data, request.FILES)
        if form.is_valid():
            website = form.save(commit=False)
            website.status = Website.STATUS_PENDING
            if not website.description:
                website.description = 'ثبت شده توسط کاربر'
            if request.user.is_authenticated:
                website.created_by = request.user
                website.owner_name = (
                    request.user.get_full_name() or request.user.username
                )
                website.owner_email = request.user.email or ''
            else:
                if not website.owner_name:
                    website.owner_name = 'ناشناس'
            website.save()
            # Apply tags from form helper fields
            tags_input = form.cleaned_data.get('tags_input', '') or ''
            tag_names = [t.strip() for t in tags_input.split(',') if t.strip()]
            if tag_names:
                website.tags.set(tag_names)
            _save_website_media(website, form, request)

            if _wants_json(request):
                return JsonResponse(
                    {
                        'status': 'success',
                        'message': 'وب‌سایت شما با موفقیت ثبت شد و در انتظار تأیید است.',
                        'redirect': reverse('success'),
                    }
                )
            messages.success(
                request, 'وب‌سایت شما با موفقیت ثبت شد و در انتظار تأیید است.'
            )
            return redirect('success')

        if _wants_json(request):
            return JsonResponse(
                {
                    'status': 'error',
                    'message': 'لطفاً اطلاعات را به درستی وارد کنید.',
                    'errors': {
                        f: [str(e) for e in errs] for f, errs in form.errors.items()
                    },
                },
                status=400,
            )
        messages.error(request, 'لطفا اطلاعات را به درستی وارد کنید.')
    else:
        form = PublicWebsiteSubmitForm()

    return render(
        request,
        'directory/submit.html',
        {
            'form': form,
            'categories': categories,
            'is_noindex': True,
            'seo_title': 'ثبت وب‌سایت',
        },
    )


# ==================== Edit Website ====================

# ==================== Edit Website ====================
@login_required
def edit_website(request, slug):
    website = get_object_or_404(Website, slug=slug, is_deleted=False)
    if website.created_by != request.user and not request.user.is_staff:
        messages.error(request, 'شما اجازه ویرایش این وب‌سایت را ندارید.')
        return redirect('website_detail', slug=slug)

    if request.method == 'POST':
        form = WebsiteSubmitForm(request.POST, request.FILES, instance=website)
        if form.is_valid():
            prior_status = website.status
            updated = form.save(commit=False)
            if prior_status == Website.STATUS_APPROVED:
                updated.status = Website.STATUS_PENDING
                msg = (
                    'وب‌سایت با موفقیت ویرایش شد و برای بررسی دوباره '
                    'در انتظار تأیید قرار گرفت.'
                )
            else:
                updated.status = Website.STATUS_PENDING
                msg = 'وب‌سایت با موفقیت ویرایش شد و در انتظار تأیید است.'

            updated.save()
            tags_input = form.cleaned_data.get('tags_input', '') or ''
            tag_names = [t.strip() for t in tags_input.split(',') if t.strip()]
            if tag_names:
                updated.tags.set(tag_names)
            _save_website_media(updated, form, request)

            messages.success(request, msg)
            return redirect('user_dashboard')
    else:
        form = WebsiteSubmitForm(instance=website)

    categories = Category.objects.all()
    current_tags = ', '.join([tag.name for tag in website.tags.all()])

    return render(
        request,
        'directory/edit_website.html',
        {
            'form': form,
            'categories': categories,
            'website': website,
            'current_tags': current_tags,
            'current_tag_names': [tag.name for tag in website.tags.all()],
            'is_noindex': True,
            'seo_title': f'ویرایش {website.title}',
        },
    )

def success(request):
    return render(
        request,
        'directory/success.html',
        {'is_noindex': True, 'seo_title': 'ثبت درخواست وب‌سایت'},
    )

# ==================== Auth ====================
def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            message = 'حساب کاربری شما ایجاد شد!'
            messages.success(request, message)
            if _wants_json(request):
                return JsonResponse({
                    'status': 'success',
                    'message': message,
                    'redirect': reverse('index'),
                })
            return redirect('index')
        if _wants_json(request):
            return JsonResponse(
                {
                    'status': 'error',
                    'message': 'لطفاً اطلاعات را به درستی وارد کنید.',
                    'errors': {
                        field: [str(error) for error in errors]
                        for field, errors in form.errors.items()
                    },
                },
                status=400,
            )
    else:
        form = UserCreationForm()
    return render(
        request,
        'directory/register.html',
        {'form': form, 'is_noindex': True, 'seo_title': 'ثبت‌نام'},
    )

def user_login(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                message = 'خوش آمدید!'
                messages.success(request, message)
                if _wants_json(request):
                    return JsonResponse({
                        'status': 'success',
                        'message': message,
                        'redirect': reverse('index'),
                    })
                return redirect('index')
        if _wants_json(request):
            return JsonResponse(
                {
                    'status': 'error',
                    'message': 'لطفاً اطلاعات را به درستی وارد کنید.',
                    'errors': {
                        field: [str(error) for error in errors]
                        for field, errors in form.errors.items()
                    },
                },
                status=400,
            )
    else:
        form = AuthenticationForm()
    return render(
        request,
        'directory/login.html',
        {'form': form, 'is_noindex': True, 'seo_title': 'ورود'},
    )

@require_POST
def user_logout(request):
    logout(request)
    messages.info(request, 'از حساب خود خارج شدید.')
    return redirect('index')

# ==================== User Dashboard ====================
def _user_favorites_redirect(request, collection_id=None):
    collection_id = (
        request.POST.get('collection_id', 'all')
        if collection_id is None
        else str(collection_id)
    )
    if collection_id not in {'all', 'unassigned'}:
        if (
            not collection_id.isdecimal()
            or not WebsiteCollection.objects.filter(
                user=request.user,
                pk=collection_id,
            ).exists()
        ):
            collection_id = 'all'
    query = urlencode({'collection_id': collection_id})
    return redirect(f"{reverse('user_dashboard')}?{query}#favoritesPane")


def _safe_post_redirect(request, fallback_response):
    next_url = request.POST.get('next_url')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return fallback_response


@login_required
def user_dashboard(request):
    my_websites = Website.objects.filter(
        created_by=request.user,
        is_deleted=False,
    ).annotate(
        approved_review_count=Count(
            'reviews',
            filter=Q(reviews__is_approved=True),
            distinct=True,
        )
    )
    deleted_websites = Website.objects.filter(
        created_by=request.user,
        is_deleted=True,
    ).select_related('deleted_by')
    my_ratings = Rating.objects.filter(user=request.user)
    my_reviews = Review.objects.filter(user=request.user)
    favorite_collection_filter = request.GET.get('collection_id') or 'all'
    show_favorites = 'collection_id' in request.GET
    website_collections = WebsiteCollection.objects.filter(
        user=request.user,
    )
    favorite_websites = WebsiteFavorite.objects.filter(
        user=request.user,
    ).select_related('website').prefetch_related(
        Prefetch(
            'collections',
            queryset=website_collections,
        ),
    )
    favorite_count = favorite_websites.count()
    selected_collection = None
    if favorite_collection_filter == 'unassigned':
        user_collection_memberships = WebsiteCollectionMembership.objects.filter(
            favorite=OuterRef('pk'),
            collection__user=request.user,
        )
        favorite_websites = favorite_websites.annotate(
            has_user_collection=Exists(user_collection_memberships),
        ).filter(has_user_collection=False)
    elif favorite_collection_filter != 'all':
        if not favorite_collection_filter.isdecimal():
            raise Http404
        selected_collection = get_object_or_404(
            website_collections,
            pk=favorite_collection_filter,
        )
        favorite_websites = favorite_websites.filter(
            collections=selected_collection,
        )

    context = {
        'my_websites': my_websites,
        'deleted_websites': deleted_websites,
        'my_ratings': my_ratings,
        'my_reviews': my_reviews,
        'favorite_websites': favorite_websites,
        'favorite_count': favorite_count,
        'website_collections': website_collections,
        'collection_form': WebsiteCollectionForm(user=request.user),
        'collection_filter': favorite_collection_filter,
        'selected_collection': selected_collection,
        'show_favorites': show_favorites,
        'is_noindex': True,
        'seo_title': 'پنل کاربری',
    }
    return render(request, 'directory/user_dashboard.html', context)


@login_required
@require_POST
def create_website_collection(request):
    form = WebsiteCollectionForm(request.POST, user=request.user)
    if not form.is_valid():
        messages.error(
            request,
            form.errors.get('name', ['اطلاعات مجموعه معتبر نیست.'])[0],
        )
        return _user_favorites_redirect(request)

    try:
        with transaction.atomic():
            collection = form.save(commit=False)
            collection.user = request.user
            collection.save()
    except IntegrityError:
        messages.error(request, 'مجموعه‌ای با این نام از قبل وجود دارد.')
        return _user_favorites_redirect(request)

    messages.success(request, 'مجموعه ساخته شد.')
    return _user_favorites_redirect(request, collection.pk)


@login_required
@require_POST
def update_website_collection(request, pk):
    collection = get_object_or_404(
        WebsiteCollection,
        pk=pk,
        user=request.user,
    )
    form = WebsiteCollectionForm(
        request.POST,
        instance=collection,
        user=request.user,
    )
    if not form.is_valid():
        messages.error(
            request,
            form.errors.get('name', ['اطلاعات مجموعه معتبر نیست.'])[0],
        )
        return _user_favorites_redirect(request)

    try:
        with transaction.atomic():
            form.save()
    except IntegrityError:
        messages.error(request, 'مجموعه‌ای با این نام از قبل وجود دارد.')
        return _user_favorites_redirect(request)

    messages.success(request, 'نام مجموعه تغییر کرد.')
    return _user_favorites_redirect(request)


@login_required
@require_POST
def delete_website_collection(request, pk):
    collection = get_object_or_404(
        WebsiteCollection,
        pk=pk,
        user=request.user,
    )
    collection.delete()
    messages.success(
        request,
        'مجموعه حذف شد؛ وب‌سایت‌های ذخیره‌شدهٔ شما باقی ماندند.',
    )
    return _user_favorites_redirect(request, 'all')


@login_required
@require_POST
def update_favorite_collections(request, pk):
    favorite = get_object_or_404(
        WebsiteFavorite,
        pk=pk,
        user=request.user,
    )
    form = FavoriteCollectionsForm(request.POST, user=request.user)
    if not form.is_valid():
        messages.error(request, 'انتخاب مجموعه‌ها معتبر نیست.')
        return _safe_post_redirect(
            request,
            _user_favorites_redirect(request),
        )

    favorite.collections.set(form.cleaned_data['collections'])
    messages.success(request, 'مجموعه‌های وب‌سایت ذخیره شد.')
    return _safe_post_redirect(
        request,
        _user_favorites_redirect(request),
    )


@login_required
@require_POST
def toggle_favorite_website(request, slug):
    return_to_dashboard = request.POST.get('return_to') == 'dashboard'
    favorite = WebsiteFavorite.objects.filter(
        user=request.user,
        website__slug=slug,
    ).select_related('website').first()

    if favorite:
        website = favorite.website
        _record_current_homepage_suggestion_metric(
            website,
            'favorite_removals',
        )
        favorite.delete()
        messages.success(request, 'وب‌سایت از علاقه‌مندی‌های شما حذف شد.')
        if (
            return_to_dashboard
            or website.status != Website.STATUS_APPROVED
            or website.is_deleted
        ):
            return _user_favorites_redirect(request)
        return _safe_post_redirect(
            request,
            redirect('website_detail', slug=website.slug),
        )

    website = get_object_or_404(
        Website,
        slug=slug,
        status=Website.STATUS_APPROVED,
        is_deleted=False,
    )
    _favorite, created = WebsiteFavorite.objects.get_or_create(
        user=request.user,
        website=website,
    )
    if created:
        _record_current_homepage_suggestion_metric(
            website,
            'favorite_additions',
        )
    extra_tags = (
        f'favorite_saved_{_favorite.pk}'
        if created and not return_to_dashboard
        else ''
    )
    messages.success(
        request,
        'وب‌سایت به علاقه‌مندی‌های شما افزوده شد.',
        extra_tags=extra_tags,
    )
    if return_to_dashboard:
        return _user_favorites_redirect(request)
    return _safe_post_redirect(
        request,
        redirect('website_detail', slug=website.slug),
    )


@login_required
@require_POST
def delete_my_website(request, pk):
    website = get_object_or_404(
        Website,
        pk=pk,
        created_by=request.user,
        is_deleted=False,
    )
    _soft_delete_website(website, request.user, request.POST.get('deletion_reason'))
    messages.success(request, 'وب‌سایت از فهرست اصلی شما حذف شد.')
    return redirect('user_dashboard')


@login_required
@require_POST
def restore_my_website(request, pk):
    website = get_object_or_404(
        Website,
        pk=pk,
        created_by=request.user,
        is_deleted=True,
    )
    if website.deleted_by_id != request.user.id:
        return HttpResponseForbidden('شما اجازه بازگردانی این وب‌سایت را ندارید.')
    website.is_deleted = False
    website.save(update_fields=('is_deleted', 'updated_at'))
    messages.success(request, 'وب‌سایت به فهرست شما بازگردانده شد.')
    return redirect('user_dashboard')


@login_required
@require_POST
def delete_my_review(request, pk):
    review = get_object_or_404(Review, pk=pk, user=request.user)
    review.delete()
    messages.success(request, 'دیدگاه حذف شد.')
    return redirect('user_dashboard')

# ==================== Static Pages ====================
def about(request):
    return render(request, 'directory/about.html')


def faq(request):
    return render(request, 'directory/faq.html')


def terms(request):
    return render(request, 'directory/terms.html')

# ==================== Admin Dashboard ====================
@user_passes_test(is_admin)
def admin_dashboard(request):
    website_query = (request.GET.get('website_query') or '').strip()
    category_slug = (request.GET.get('category_slug') or '').strip()
    website_filters = Q(is_deleted=False)
    if website_query:
        website_filters &= (
            Q(title__icontains=website_query)
            | Q(url__icontains=website_query)
            | Q(owner_name__icontains=website_query)
            | Q(owner_email__icontains=website_query)
            | Q(created_by__username__icontains=website_query)
        )
    if category_slug:
        website_filters &= Q(category__slug=category_slug)
    current_time = timezone.now()
    current_homepage_suggestions = Prefetch(
        'homepage_suggestions',
        queryset=HomepageSuggestion.objects.filter(
            is_active=True,
            included_at__lte=current_time,
            expires_at__gt=current_time,
        ),
    )

    pending_websites = Website.objects.select_related('category').filter(
        status=Website.STATUS_PENDING,
        is_deleted=False,
    ).filter(website_filters).annotate(
        report_count=Count(
            'reports',
            filter=Q(reports__is_resolved=False),
            distinct=True,
        ),
        approved_review_count=Count(
            'reviews',
            filter=Q(reviews__is_approved=True),
            distinct=True,
        ),
    )
    approved_websites = Website.objects.select_related('category').prefetch_related(
        current_homepage_suggestions,
    ).filter(
        status=Website.STATUS_APPROVED,
        is_deleted=False,
    ).filter(website_filters).annotate(
        report_count=Count(
            'reports',
            filter=Q(reports__is_resolved=False),
            distinct=True,
        ),
        approved_review_count=Count(
            'reviews',
            filter=Q(reviews__is_approved=True),
            distinct=True,
        ),
    )
    rejected_websites = Website.objects.select_related('category').filter(
        status=Website.STATUS_REJECTED,
        is_deleted=False,
    ).filter(website_filters).annotate(
        report_count=Count(
            'reports',
            filter=Q(reports__is_resolved=False),
            distinct=True,
        ),
        approved_review_count=Count(
            'reviews',
            filter=Q(reviews__is_approved=True),
            distinct=True,
        ),
    )
    reports = Report.objects.select_related('website', 'user').filter(is_resolved=False)
    deleted_websites = Website.objects.filter(is_deleted=True).select_related(
        'category',
        'created_by',
        'deleted_by',
    )
    categories = Category.objects.annotate(
        website_count=Count('websites', filter=Q(websites__is_deleted=False))
    )
    tags = Tag.objects.annotate(
        website_count=Count(
            'websites_tagged',
            filter=Q(websites_tagged__is_deleted=False),
        )
    )
    users = User.objects.annotate(
        website_count=Count(
            'submitted_websites',
            filter=Q(submitted_websites__is_deleted=False),
            distinct=True,
        ),
        review_count=Count('review', distinct=True),
    ).order_by('-date_joined')[:5]
    managed_users = User.objects.annotate(
        website_count=Count(
            'submitted_websites',
            filter=Q(submitted_websites__is_deleted=False),
            distinct=True,
        ),
        review_count=Count('review', distinct=True),
    ).order_by('-date_joined', '-pk')
    user_query = (request.GET.get('user_query') or '').strip()
    user_status_filter = request.GET.get('user_status', '')
    user_role_filter = request.GET.get('user_role', '')
    if user_query:
        managed_users = managed_users.filter(
            Q(username__icontains=user_query)
            | Q(email__icontains=user_query)
            | Q(first_name__icontains=user_query)
            | Q(last_name__icontains=user_query)
        )
    if user_status_filter in {'active', 'inactive'}:
        managed_users = managed_users.filter(
            is_active=user_status_filter == 'active',
        )
    else:
        user_status_filter = ''
    if user_role_filter == 'regular':
        managed_users = managed_users.filter(is_staff=False, is_superuser=False)
    elif user_role_filter == 'staff':
        managed_users = managed_users.filter(is_staff=True, is_superuser=False)
    elif user_role_filter == 'superuser':
        managed_users = managed_users.filter(is_superuser=True)
    else:
        user_role_filter = ''
    user_page_obj = Paginator(
        managed_users,
        25,
    ).get_page(request.GET.get('user_page'))
    selected_user = None
    selected_user_id = request.GET.get('user')
    if selected_user_id and selected_user_id.isdecimal():
        selected_user = User.objects.annotate(
            website_count=Count(
                'submitted_websites',
                filter=Q(submitted_websites__is_deleted=False),
                distinct=True,
            ),
            review_count=Count('review', distinct=True),
        ).filter(pk=int(selected_user_id)).first()
    user_status_choices = (
        ('active', 'فعال'),
        ('inactive', 'غیرفعال'),
    )
    user_role_choices = (
        ('regular', 'کاربر عادی'),
        ('staff', 'کارمند'),
        ('superuser', 'مدیر کل'),
    )
    recent_reviews = Review.objects.select_related('user', 'website').order_by(
        '-created_at'
    )[:10]
    review_query = (request.GET.get('review_query') or '').strip()
    review_status_filter = request.GET.get('review_status', '')
    reviews = Review.objects.select_related('user', 'website').order_by('-created_at')
    if review_query:
        reviews = reviews.filter(
            Q(content__icontains=review_query)
            | Q(user__username__icontains=review_query)
            | Q(website__title__icontains=review_query)
        )
    if review_status_filter in {'0', '1'}:
        reviews = reviews.filter(is_approved=review_status_filter == '1')
    else:
        review_status_filter = ''
    review_page_obj = Paginator(reviews, 25).get_page(request.GET.get('review_page'))
    selected_review = None
    selected_review_id = request.GET.get('review')
    if selected_review_id and selected_review_id.isdecimal():
        selected_review = Review.objects.select_related(
            'user',
            'website',
        ).filter(pk=int(selected_review_id)).first()
    pending_review_count = Review.objects.filter(is_approved=False).count()
    review_status_choices = (
        ('1', 'تأییدشده'),
        ('0', 'در انتظار تأیید'),
    )
    pending_media_assets = WebsiteMedia.objects.select_related(
        'website',
        'submitted_by',
    ).filter(status=WebsiteMedia.STATUS_PENDING)
    approved_media_assets = WebsiteMedia.objects.select_related(
        'website',
    ).filter(
        status=WebsiteMedia.STATUS_APPROVED,
        is_current=True,
    )
    contact_query = (request.GET.get('contact_query') or '').strip()
    contact_status_filter = request.GET.get('contact_status', '')
    contact_subject_filter = request.GET.get('contact_subject', '')
    contacts = Contact.objects.all().order_by('-datetime_created')
    if contact_query:
        contacts = contacts.filter(
            Q(name__icontains=contact_query)
            | Q(email__icontains=contact_query)
            | Q(message__icontains=contact_query)
        )
    if contact_status_filter in {'-1', '0', '1'}:
        contacts = contacts.filter(spam_status=int(contact_status_filter))
    else:
        contact_status_filter = ''
    subject_values = {str(value) for value, _label in Contact._meta.get_field('subject').choices}
    if contact_subject_filter in subject_values:
        contacts = contacts.filter(subject=int(contact_subject_filter))
    else:
        contact_subject_filter = ''
    contact_page_obj = Paginator(contacts, 25).get_page(request.GET.get('contact_page'))
    selected_contact = None
    selected_contact_id = request.GET.get('contact')
    if selected_contact_id and selected_contact_id.isdecimal():
        selected_contact = Contact.objects.filter(pk=int(selected_contact_id)).first()
    active_section = request.GET.get('section')
    if active_section not in {
        'manage-sites',
        'manage-content',
        'manage-contacts',
        'manage-users',
        'manage-media',
        'manage-advertising',
        'manage-suggestions',
    }:
        active_section = 'dashboard-overview'
    is_dashboard_overview = active_section == 'dashboard-overview'
    advertising_script = AdvertisingScript.get_configuration()
    advertising_script_form = AdvertisingScriptForm(instance=advertising_script)
    homepage_suggestion_settings = HomepageSuggestionSettings.get_configuration()
    homepage_suggestion_form = HomepageSuggestionForm()
    homepage_suggestion_periods = list(
        HomepageSuggestionPeriod.objects.select_related(
            'suggestion',
            'suggestion__website',
        ).prefetch_related(
            Prefetch(
                'daily_metrics',
                queryset=HomepageSuggestionDailyMetric.objects.order_by('-date'),
                to_attr='daily_metric_rows',
            )
        ).order_by('-started_at')
    )
    for period in homepage_suggestion_periods:
        period.is_active = (
            period.ended_at is None
            and period.expires_at > current_time
            and period.suggestion.is_active
            and period.suggestion.website.status == Website.STATUS_APPROVED
            and not period.suggestion.website.is_deleted
        )
        period.metric_totals = {
            metric_name: sum(
                getattr(daily_metric, metric_name)
                for daily_metric in period.daily_metric_rows
            )
            for metric_name in HOMEPAGE_SUGGESTION_METRIC_FIELDS
            if metric_name != 'rating_points_delta'
        }
        period.metric_totals['rating_points_delta'] = sum(
            daily_metric.rating_points_delta
            for daily_metric in period.daily_metric_rows
        )

    # For the dashboard, we might want to count websites per tag
    # taggit handles this, but we can annotate if needed
    context = {
        'pending': pending_websites,
        'approved': approved_websites,
        'rejected': rejected_websites,
        'reports': reports,
        'categories': categories,
        'tags': tags,
        'deleted_websites': deleted_websites,
        'pending_count': pending_websites.count(),
        'report_count': reports.count(),
        'users': users,
        'user_page_obj': user_page_obj,
        'user_query': user_query,
        'user_status_filter': user_status_filter,
        'user_status_choices': user_status_choices,
        'user_role_filter': user_role_filter,
        'user_role_choices': user_role_choices,
        'selected_user': selected_user,
        'recent_reviews': recent_reviews,
        'review_page_obj': review_page_obj,
        'review_query': review_query,
        'review_status_filter': review_status_filter,
        'review_status_choices': review_status_choices,
        'selected_review': selected_review,
        'pending_review_count': pending_review_count,
        'pending_media_assets': pending_media_assets,
        'approved_media_assets': approved_media_assets,
        'contact_page_obj': contact_page_obj,
        'contact_query': contact_query,
        'contact_status_filter': contact_status_filter,
        'contact_subject_filter': contact_subject_filter,
        'contact_status_choices': Contact._meta.get_field('spam_status').choices,
        'contact_subject_choices': Contact._meta.get_field('subject').choices,
        'selected_contact': selected_contact,
        'active_section': active_section,
        'is_dashboard_overview': is_dashboard_overview,
        'website_query': website_query,
        'category_slug': category_slug,
        'advertising_script_form': advertising_script_form,
        'advertising_script': advertising_script,
        'homepage_suggestion_settings': homepage_suggestion_settings,
        'homepage_suggestion_form': homepage_suggestion_form,
        'homepage_suggestion_periods': homepage_suggestion_periods,
        'is_noindex': True,
        'seo_title': 'پنل مدیریت',
    }
    return render(request, 'directory/admin_dashboard.html', context)


@user_passes_test(is_admin)
@require_GET
def website_media_preview(request, pk):
    media = get_object_or_404(
        WebsiteMedia,
        pk=pk,
    )
    if media.status == WebsiteMedia.STATUS_PENDING and media.candidate_image:
        image_field = media.candidate_image
    elif (
        media.status == WebsiteMedia.STATUS_APPROVED
        and media.is_current
        and media.approved_image
    ):
        image_field = media.approved_image
    else:
        raise Http404
    image = image_field.open('rb')
    content_type = mimetypes.guess_type(image_field.name)[0]
    return FileResponse(image, content_type=content_type or 'application/octet-stream')


@require_GET
def public_website_media(request, pk):
    media = get_object_or_404(
        WebsiteMedia.objects.select_related('website'),
        pk=pk,
        status=WebsiteMedia.STATUS_APPROVED,
        is_current=True,
        website__status=Website.STATUS_APPROVED,
        website__is_deleted=False,
    )
    if not media.approved_image:
        raise Http404
    image = media.approved_image.open('rb')
    content_type = mimetypes.guess_type(media.approved_image.name)[0]
    return FileResponse(image, content_type=content_type or 'application/octet-stream')


@require_POST
@user_passes_test(is_admin)
def review_website_media(request, pk):
    media = get_object_or_404(WebsiteMedia, pk=pk)
    action = request.POST.get('action')
    if action not in {'approve', 'reject', 'remove'}:
        messages.error(request, 'عملیات انتخاب‌شده معتبر نیست.')
        return redirect(
            f"{reverse('admin_dashboard')}?section=manage-media#manage-media"
        )

    if action == 'approve':
        candidate_name = ''
        candidate_storage = None
        approved = False
        with transaction.atomic():
            Website.objects.select_for_update().get(pk=media.website_id)
            media.refresh_from_db()
            if media.status == WebsiteMedia.STATUS_PENDING and media.candidate_image:
                candidate_name = media.candidate_image.name
                candidate_storage = media.candidate_image.storage
                media.candidate_image.open('rb')
                image_content = ContentFile(media.candidate_image.read())
                image_name = candidate_name.rsplit('/', 1)[-1]
                media.candidate_image.close()
                WebsiteMedia.objects.select_for_update().filter(
                    website=media.website,
                    asset_type=media.asset_type,
                    status=WebsiteMedia.STATUS_APPROVED,
                    is_current=True,
                ).update(is_current=False)
                media.approved_image.save(image_name, image_content, save=False)
                media.candidate_image = ''
                media.status = WebsiteMedia.STATUS_APPROVED
                media.is_current = True
                media.reviewed_by = request.user
                media.reviewed_at = timezone.now()
                media.save(
                    update_fields=(
                        'approved_image',
                        'candidate_image',
                        'status',
                        'reviewed_by',
                        'reviewed_at',
                    )
                )
                approved = True
        if not approved:
            messages.error(request, 'فایل رسانه برای بررسی پیدا نشد یا قبلاً بررسی شده است.')
        else:
            candidate_storage.delete(candidate_name)
            messages.success(request, 'رسانهٔ وب‌سایت تأیید شد.')
    elif action == 'reject' and media.status == WebsiteMedia.STATUS_PENDING:
        media.candidate_image.delete(save=False)
        media.candidate_image = ''
        media.status = WebsiteMedia.STATUS_REJECTED
        media.reviewed_by = request.user
        media.reviewed_at = timezone.now()
        media.save(
            update_fields=('candidate_image', 'status', 'reviewed_by', 'reviewed_at')
        )
        messages.success(request, 'رسانهٔ پیشنهادی رد شد.')
    elif (
        action == 'remove'
        and media.status == WebsiteMedia.STATUS_APPROVED
        and media.is_current
    ):
        media.approved_image.delete(save=False)
        media.delete()
        messages.success(request, 'رسانه از وب‌سایت حذف شد.')
    else:
        messages.error(request, 'وضعیت این رسانه با عملیات انتخاب‌شده سازگار نیست.')

    return redirect(
        f"{reverse('admin_dashboard')}?section=manage-media#manage-media"
    )


def _contact_dashboard_redirect():
    return redirect(
        f"{reverse('admin_dashboard')}?section=manage-contacts#manage-contacts"
    )


def _user_dashboard_redirect(request):
    query = urlencode({
        'section': 'manage-users',
        'user_query': (request.POST.get('user_query') or '').strip(),
        'user_status': request.POST.get('user_status', ''),
        'user_role': request.POST.get('user_role', ''),
        'user_page': request.POST.get('user_page') or '1',
        'user': request.POST.get('user', ''),
    })
    return redirect(f"{reverse('admin_dashboard')}?{query}#manage-users")


@require_POST
@user_passes_test(is_admin)
def update_user_status(request, pk):
    managed_user = get_object_or_404(User, pk=pk)
    if (
        managed_user.pk == request.user.pk
        or managed_user.is_staff
        or managed_user.is_superuser
    ):
        messages.error(request, 'وضعیت حساب مدیران از این بخش قابل تغییر نیست.')
        return _user_dashboard_redirect(request)

    active_status = request.POST.get('is_active')
    if active_status not in {'0', '1'}:
        messages.error(request, 'وضعیت انتخاب‌شده معتبر نیست.')
        return _user_dashboard_redirect(request)

    managed_user.is_active = active_status == '1'
    managed_user.save(update_fields=('is_active',))
    if managed_user.is_active:
        messages.success(request, 'حساب کاربر فعال شد.')
    else:
        messages.success(request, 'حساب کاربر غیرفعال شد.')
    return _user_dashboard_redirect(request)


@require_POST
@user_passes_test(is_admin)
def update_advertising_script(request):
    advertising_script = AdvertisingScript.get_configuration()
    form = AdvertisingScriptForm(request.POST, instance=advertising_script)
    if form.is_valid():
        form.save()
        messages.success(request, 'اسکریپت تبلیغاتی به‌روزرسانی شد.')
    else:
        for error in form.errors.values():
            messages.error(request, ' '.join(error))
    return redirect(
        f"{reverse('admin_dashboard')}?section=manage-advertising#manage-advertising"
    )


def _homepage_suggestions_redirect():
    return redirect(
        f"{reverse('admin_dashboard')}?section=manage-suggestions#manage-suggestions"
    )


@require_POST
@user_passes_test(is_admin)
def manage_homepage_suggestions(request):
    setting = HomepageSuggestionSettings.get_configuration()
    submitted_value = request.POST.get('use_curated_suggestions')
    if submitted_value not in (None, 'on'):
        messages.error(request, 'وضعیت انتخاب‌شده معتبر نیست.')
        return _homepage_suggestions_redirect()

    setting.use_curated_suggestions = submitted_value == 'on'
    setting.save(update_fields=('use_curated_suggestions',))
    messages.success(request, 'شیوهٔ نمایش پیشنهادهای صفحهٔ خانه ذخیره شد.')
    return _homepage_suggestions_redirect()


@require_POST
@user_passes_test(is_admin)
def add_homepage_suggestion(request):
    form = HomepageSuggestionForm(request.POST)
    if form.is_valid():
        website = form.cleaned_data['website']
        duration_hours = form.cleaned_data['duration_hours']
        now = timezone.now()
        with transaction.atomic():
            suggestion = HomepageSuggestion.objects.select_for_update().filter(
                website=website,
            ).first()
            if suggestion is None:
                suggestion = HomepageSuggestion.objects.create(
                    website=website,
                    duration_hours=duration_hours,
                    included_at=now,
                )
            else:
                HomepageSuggestionPeriod.objects.filter(
                    suggestion=suggestion,
                    ended_at__isnull=True,
                ).update(ended_at=now)
                suggestion.duration_hours = duration_hours
                suggestion.included_at = now
                suggestion.is_active = True
                suggestion.save(
                    update_fields=('duration_hours', 'included_at', 'is_active'),
                )
            HomepageSuggestionPeriod.objects.create(
                suggestion=suggestion,
                duration_hours=duration_hours,
                started_at=now,
                expires_at=suggestion.expires_at,
            )
        messages.success(request, 'پیشنهاد وب‌سایت به‌روزرسانی شد.')
    else:
        for error in form.errors.values():
            messages.error(request, ' '.join(error))
    return _homepage_suggestions_redirect()


@require_POST
@user_passes_test(is_admin)
def remove_homepage_suggestion(request, pk):
    suggestion = get_object_or_404(HomepageSuggestion, pk=pk)
    now = timezone.now()
    HomepageSuggestionPeriod.objects.filter(
        suggestion=suggestion,
        ended_at__isnull=True,
    ).update(ended_at=now)
    suggestion.is_active = False
    suggestion.save(update_fields=('is_active',))
    messages.success(request, 'وب‌سایت از پیشنهادهای صفحهٔ خانه حذف شد.')
    return _homepage_suggestions_redirect()


@require_POST
def record_homepage_suggestion_click_ajax(request, pk):
    now = timezone.now()
    period = get_object_or_404(
        HomepageSuggestionPeriod.objects.select_related(
            'suggestion',
            'suggestion__website',
        ).filter(
            suggestion__is_active=True,
            suggestion__website__status=Website.STATUS_APPROVED,
            suggestion__website__is_deleted=False,
            ended_at__isnull=True,
            started_at__lte=now,
            expires_at__gt=now,
        ),
        pk=pk,
    )
    if not _record_homepage_suggestion_metric(period, 'suggestion_clicks'):
        return JsonResponse(
            {'status': 'error', 'message': 'این دورهٔ پیشنهاد فعال نیست.'},
            status=404,
        )
    return JsonResponse({
        'status': 'success',
        'message': 'کلیک پیشنهاد ثبت شد.',
    })


def _review_dashboard_redirect(request):
    query = urlencode({
        'section': 'manage-content',
        'review_query': (request.POST.get('review_query') or '').strip(),
        'review_status': request.POST.get('review_status', ''),
        'review_page': request.POST.get('review_page') or '1',
    })
    return redirect(f"{reverse('admin_dashboard')}?{query}#manage-content")


@require_POST
@user_passes_test(is_admin)
def update_contact_spam_status(request, pk):
    contact = get_object_or_404(Contact, pk=pk)
    spam_status = request.POST.get('spam_status')
    if spam_status not in {'0', '1'}:
        messages.error(request, 'وضعیت انتخاب‌شده معتبر نیست.')
        return _contact_dashboard_redirect()
    contact.spam_status = int(spam_status)
    contact.save(update_fields=('spam_status',))
    messages.success(request, 'وضعیت پیام به‌روزرسانی شد.')
    return _contact_dashboard_redirect()


@require_POST
@user_passes_test(is_admin)
def delete_contact_message(request, pk):
    contact = get_object_or_404(Contact, pk=pk)
    contact.delete()
    messages.success(request, 'پیام حذف شد.')
    return _contact_dashboard_redirect()


@require_POST
@user_passes_test(is_admin)
def update_review_approval(request, pk):
    review = get_object_or_404(Review, pk=pk)
    approval_status = request.POST.get('is_approved')
    if approval_status not in {'0', '1'}:
        messages.error(request, 'وضعیت انتخاب‌شده معتبر نیست.')
        return _review_dashboard_redirect(request)
    was_approved = review.is_approved
    review.is_approved = approval_status == '1'
    review.save(update_fields=('is_approved', 'updated_at'))
    if review.is_approved != was_approved:
        _record_current_homepage_suggestion_metric(
            review.website,
            'approved_review_delta',
            1 if review.is_approved else -1,
        )
    if review.is_approved:
        messages.success(request, 'دیدگاه تأیید شد.')
    else:
        messages.success(request, 'نمایش دیدگاه متوقف شد.')
    return _review_dashboard_redirect(request)


@require_POST
@user_passes_test(is_admin)
def delete_review(request, pk):
    review = get_object_or_404(Review, pk=pk)
    if review.is_approved:
        _record_current_homepage_suggestion_metric(
            review.website,
            'approved_review_delta',
            -1,
        )
    review.delete()
    messages.success(request, 'دیدگاه حذف شد.')
    return _review_dashboard_redirect(request)


@require_POST
@staff_ajax_required
def approve_website_ajax(request, pk):
    website = get_object_or_404(Website, pk=pk, is_deleted=False)
    website.status = Website.STATUS_APPROVED
    website.rejection_reason = ''
    website.save(update_fields=('status', 'rejection_reason', 'updated_at'))
    return JsonResponse({
        'status': 'success',
        'message': f'{website.title} تأیید شد!',
        'new_status': Website.STATUS_APPROVED,
    })

@require_POST
@staff_ajax_required
def reject_website_ajax(request, pk):
    website = get_object_or_404(Website, pk=pk, is_deleted=False)
    rejection_reason = (request.POST.get('rejection_reason') or '').strip()
    website.status = Website.STATUS_REJECTED
    website.rejection_reason = rejection_reason
    website.save(update_fields=('status', 'rejection_reason', 'updated_at'))
    return JsonResponse({
        'status': 'success',
        'message': f'{website.title} رد شد.',
        'new_status': Website.STATUS_REJECTED
    })

@require_POST
@staff_ajax_required
def delete_website_ajax(request, pk):
    website = get_object_or_404(Website, pk=pk, is_deleted=False)
    website_title = website.title
    _soft_delete_website(website, request.user, request.POST.get('deletion_reason'))
    return JsonResponse(
        {
            'status': 'success',
            'message': f'{website_title} به بخش حذف‌شده‌ها منتقل شد.',
            'deleted': True,
        }
    )

@require_POST
@staff_ajax_required
def restore_website_ajax(request, pk):
    website = get_object_or_404(Website, pk=pk, is_deleted=True)
    website.is_deleted = False
    website.save(update_fields=('is_deleted', 'updated_at'))
    return JsonResponse({
        'status': 'success',
        'message': f'{website.title} به فهرست وب‌سایت‌ها بازگردانده شد.',
        'restored': True,
    })

@require_POST
@staff_ajax_required
def update_website_status_ajax(request, pk):
    website = get_object_or_404(Website, pk=pk, is_deleted=False)
    new_status = request.POST.get('status')
    if new_status in {
        Website.STATUS_PENDING,
        Website.STATUS_APPROVED,
        Website.STATUS_REJECTED,
    }:
        if new_status == Website.STATUS_REJECTED:
            rejection_reason = (request.POST.get('rejection_reason') or '').strip()
            website.rejection_reason = rejection_reason
        else:
            website.rejection_reason = ''
        website.status = new_status
        website.save(update_fields=('status', 'rejection_reason', 'updated_at'))
        return JsonResponse({
            'status': 'success',
            'message': f"وضعیت {website.title} به {website.get_status_display()} تغییر کرد.",
            'new_status': new_status,
        })
    return JsonResponse({
        'status': 'error',
        'message': 'وضعیت انتخاب‌شده معتبر نیست.',
    }, status=400)


@require_POST
@staff_ajax_required
def bulk_update_website_status_ajax(request):
    raw_website_ids = request.POST.getlist('website_ids')
    if not raw_website_ids:
        return JsonResponse({
            'status': 'error',
            'message': 'حداقل یک وب‌سایت را انتخاب کنید.',
        }, status=400)

    try:
        website_ids = [int(website_id) for website_id in raw_website_ids]
    except (TypeError, ValueError):
        return JsonResponse({
            'status': 'error',
            'message': 'شناسه‌های انتخاب‌شده معتبر نیستند.',
        }, status=400)

    new_status = request.POST.get('status')
    if new_status not in {
        Website.STATUS_APPROVED,
        Website.STATUS_REJECTED,
    }:
        return JsonResponse({
            'status': 'error',
            'message': 'وضعیت انتخاب‌شده معتبر نیست.',
        }, status=400)

    rejection_reason = (request.POST.get('rejection_reason') or '').strip()

    websites = Website.objects.filter(
        pk__in=set(website_ids),
        is_deleted=False,
    )
    updated_count = 0
    with transaction.atomic():
        for website in websites:
            website.status = new_status
            website.rejection_reason = rejection_reason if new_status == Website.STATUS_REJECTED else ''
            website.save(update_fields=('status', 'rejection_reason', 'updated_at'))
            updated_count += 1

    if not updated_count:
        return JsonResponse({
            'status': 'error',
            'message': 'هیچ وب‌سایت قابل به‌روزرسانی یافت نشد.',
        }, status=404)

    return JsonResponse({
        'status': 'success',
        'message': f'وضعیت {updated_count} وب‌سایت به‌روزرسانی شد.',
        'updated_count': updated_count,
        'new_status': new_status,
    })

@require_POST
@staff_ajax_required
def edit_website_ajax(request, pk):
    website = get_object_or_404(Website, pk=pk, is_deleted=False)
    title = request.POST.get('title')
    url = request.POST.get('url')
    description = request.POST.get('description')
    category_id = request.POST.get('category')

    if not title or not url:
        return JsonResponse({'status': 'error', 'message': 'Title and URL are required'}, status=400)

    website.title = title
    website.url = url
    website.description = description
    if category_id:
        website.category_id = category_id
    website.save()
    return JsonResponse({
        'status': 'success',
        'message': 'وب‌سایت ویرایش شد.',
        'updated_title': website.title,
        'updated_url': website.url
    })

@require_POST
@staff_ajax_required
def resolve_report_ajax(request, pk):
    report = get_object_or_404(Report, pk=pk)
    report.is_resolved = True
    report.save()
    return JsonResponse({'status': 'success', 'message': "گزارش حل شد.", "resolved": True})

@require_POST
@staff_ajax_required
def add_category_ajax(request):
    name = request.POST.get('name')
    description = request.POST.get('description', '')
    icon = request.POST.get('icon', 'bi-folder')

    if not name:
        return JsonResponse(
            {'status': 'error', 'message': "نام دسته‌بندی الزامی است."}, status=400
        )

    from django.utils.text import slugify
    slug = slugify(name)
    if Category.objects.filter(slug=slug).exists():
        return JsonResponse(
            {'status': 'error', 'message': "این دسته‌بندی قبلاً وجود دارد."}, status=400
        )

    Category.objects.create(name=name, description=description, icon=icon)
    return JsonResponse({
        'status': 'success',
        'message': "دسته‌بندی اضافه شد!",
        "id": Category.objects.last().pk,
    })

@require_POST
@staff_ajax_required
def edit_category_ajax(request, pk):
    category = get_object_or_404(Category, pk=pk)
    name = request.POST.get('name')
    description = request.POST.get('description', '')
    icon = request.POST.get('icon', 'bi-folder')

    if not name:
        return JsonResponse({'status': 'error', 'message': "نام دسته‌بندی الزامی است."}, status=400)

    category.name = name
    category.description = description
    category.icon = icon
    category.save()
    return JsonResponse({
        'status': 'success',
        'message': "دسته‌بندی ویرایش شد.",
        'updated_name': category.name,
        'updated_icon': category.icon,
        'updated_id': category.pk,
    })

@require_POST
@staff_ajax_required
def delete_category_ajax(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if category.websites.exists():
        return JsonResponse({
            'status': 'error',
            'message': f"این دسته‌بندی شامل {category.websites.count()} وب‌سایت است.",
        }, status=400)
    category.delete()
    return JsonResponse({'status': 'success', 'message': "دسته‌بندی حذف شد."})

# Tag management is now mostly handled by taggit's admin or the form logic.
# We can keep a simple AJAX endpoint if needed, but often not required.
# If you still want to add tags via AJAX in admin:
@require_POST
@staff_ajax_required
def add_tag_ajax(request):
    """Handles creation of a new global tag"""
    tag_name = request.POST.get('tag_name')

    if not tag_name:
        return JsonResponse({'status': 'error', 'message': "نام برچسب الزامی است."}, status=400)

    # Create or get the tag
    tag, created = Tag.objects.get_or_create(name=tag_name)

    if created:
        return JsonResponse(
            {'status': 'success', 'message': f"برچسب '{tag.name}' ایجاد شد.", "id": tag.pk}
        )
    return JsonResponse(
        {'status': 'success', 'message': f"برچسب '{tag.name}' از قبل وجود داشت.", "id": tag.pk}
    )

@require_POST
@staff_ajax_required
def delete_tag_ajax(request, pk):
    """Handles deletion of a tag via AJAX"""
    tag = get_object_or_404(Tag, pk=pk)

    # Check if tag is in use
    # taggit: no reverse manager on Tag; query through Website.tags
    if Website.objects.filter(tags=tag).exists():
        count = Website.objects.filter(tags=tag).count()
        return JsonResponse(
            {
                'status': 'error',
                'message': (
                    f"این برچسب شامل {count} وب‌سایت است. "
                    "لطفاً ابتدا وب‌سایت‌ها را تغییر دهید."
                ),
            },
            status=400,
        )

    tag.delete()
    return JsonResponse({'status': 'success', 'message': "برچسب حذف شد."})


@require_POST
@staff_ajax_required
def edit_tag_ajax(request, pk):
    """Handles editing a tag via AJAX"""
    tag = get_object_or_404(Tag, pk=pk)
    name = request.POST.get('name')

    if not name:
        return JsonResponse({'status': 'error', 'message': "نام برچسب الزامی است."}, status=400)

    # Check for duplicate names (excluding current tag)
    if Tag.objects.filter(name=name).exclude(pk=pk).exists():
        return JsonResponse({'status': 'error', 'message': "این نام برچسب تکراری است."}, status=400)

    tag.name = name
    tag.save()

    return JsonResponse(
        {'status': 'success', 'message': "برچسب ویرایش شد.", "updated_name": tag.name}
    )

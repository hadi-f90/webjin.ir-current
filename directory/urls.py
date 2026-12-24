from django.urls import path, register_converter
from . import views
from django.http import JsonResponse
from .forms import tag_suggestions
from .converters import PersianSlugConverter

register_converter(PersianSlugConverter, "persian_slug")

urlpatterns = [
    # Home
    path('', views.index, name='index'),
    path('search/suggestions/', views.search_suggestions, name='search_suggestions'),

    # Auth
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('dashboard/', views.user_dashboard, name='user_dashboard'),
    path(
        'dashboard/collections/',
        views.create_website_collection,
        name='create_website_collection',
    ),
    path(
        'dashboard/collections/<int:pk>/update/',
        views.update_website_collection,
        name='update_website_collection',
    ),
    path(
        'dashboard/collections/<int:pk>/delete/',
        views.delete_website_collection,
        name='delete_website_collection',
    ),
    path(
        'dashboard/favorites/<int:pk>/collections/',
        views.update_favorite_collections,
        name='update_favorite_collections',
    ),

    # Website
    path('submit/', views.submit_website, name='submit_website'),
    path('success/', views.success, name='success'),
    path('website/<persian_slug:slug>/', views.website_detail, name='website_detail'),
    path('website/<persian_slug:slug>/edit/', views.edit_website, name='edit_website'),
    path(
        'website/<persian_slug:slug>/favorite/',
        views.toggle_favorite_website,
        name='toggle_favorite_website',
    ),
    path(
        'ajax/homepage-suggestions/<int:pk>/click/',
        views.record_homepage_suggestion_click_ajax,
        name='record_homepage_suggestion_click_ajax',
    ),

    # Actions
    path(
        'website/<persian_slug:slug>/rate/',
        views.rate_website,
        name='rate_website',
    ),
    path(
        'website/<persian_slug:slug>/review/',
        views.review_website,
        name='review_website',
    ),
    path(
        'website/<persian_slug:slug>/report/',
        views.report_website,
        name='report_website',
    ),

    # User actions
    path('website/delete/<int:pk>/', views.delete_my_website, name='delete_my_website'),
    path('website/restore/<int:pk>/', views.restore_my_website, name='restore_my_website'),
    path('review/delete/<int:pk>/', views.delete_my_review, name='delete_my_review'),

    # Static pages
    path('about/', views.about, name='about'),
    path('faq/', views.faq, name='faq'),
    path('terms/', views.terms, name='terms'),

    # Admin
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path(
        'admin-dashboard/advertising-script/',
        views.update_advertising_script,
        name='update_advertising_script',
    ),
    path(
        'admin-dashboard/homepage-suggestions/',
        views.manage_homepage_suggestions,
        name='manage_homepage_suggestions',
    ),
    path(
        'admin-dashboard/homepage-suggestions/add/',
        views.add_homepage_suggestion,
        name='add_homepage_suggestion',
    ),
    path(
        'admin-dashboard/homepage-suggestions/<int:pk>/remove/',
        views.remove_homepage_suggestion,
        name='remove_homepage_suggestion',
    ),
    path(
        'admin-dashboard/contact/<int:pk>/status/',
        views.update_contact_spam_status,
        name='update_contact_spam_status',
    ),
    path(
        'admin-dashboard/contact/<int:pk>/delete/',
        views.delete_contact_message,
        name='delete_contact_message',
    ),
    path(
        'admin-dashboard/user/<int:pk>/status/',
        views.update_user_status,
        name='update_user_status',
    ),
    path(
        'admin-dashboard/review/<int:pk>/approval/',
        views.update_review_approval,
        name='update_review_approval',
    ),
    path(
        'admin-dashboard/review/<int:pk>/delete/',
        views.delete_review,
        name='delete_review',
    ),
    path(
        'admin-dashboard/media/<int:pk>/preview/',
        views.website_media_preview,
        name='website_media_preview',
    ),
    path(
        'admin-dashboard/media/<int:pk>/review/',
        views.review_website_media,
        name='review_website_media',
    ),
    path(
        'website-media/<int:pk>/',
        views.public_website_media,
        name='public_website_media',
    ),
    path('approve/<int:pk>/', views.approve_website_ajax, name='approve_website'),
    path('ajax/reject/<int:pk>/', views.reject_website_ajax, name='reject_website_ajax'),
    path('ajax/delete/<int:pk>/', views.delete_website_ajax, name='delete_website_ajax'),
    path('ajax/restore-website/<int:pk>/', views.restore_website_ajax, name='restore_website_ajax'),
    path(
        'ajax/update-status/<int:pk>/',
        views.update_website_status_ajax,
        name='update_website_status_ajax',
    ),
    path(
        'ajax/bulk-update-status/',
        views.bulk_update_website_status_ajax,
        name='bulk_update_website_status_ajax',
    ),
    path('ajax/edit-website/<int:pk>/', views.edit_website_ajax, name='edit_website_ajax'),
    path('resolve-report/<int:pk>/', views.resolve_report_ajax, name='resolve_report_ajax'),
    # Category AJAX URLs
    path('ajax/add-category/', views.add_category_ajax, name='add_category_ajax'),
    path('ajax/edit-category/<int:pk>/', views.edit_category_ajax, name='edit_category_ajax'),
    path('ajax/delete-category/<int:pk>/', views.delete_category_ajax, name='delete_category_ajax'),
        # Tag AJAX URLs
    path('ajax/add-tag/', views.add_tag_ajax, name='add_tag_ajax'),     # Note: This redirects, maybe make it AJAX too? For now keeping as is.
    path('ajax/edit-tag/<int:pk>/', views.edit_tag_ajax, name='edit_tag_ajax'),
    path('ajax/delete-tag/<int:pk>/', views.delete_tag_ajax, name='delete_tag_ajax'),
    path('add-tag/', views.add_tag_ajax, name='add_tag'),
    path('tags/suggestions/', tag_suggestions, name='tag_suggestions'),
]

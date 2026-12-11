from django.contrib import admin
from .models import AdvertisingScript, Category, Rating, Report, Review, Website


@admin.register(AdvertisingScript)
class AdvertisingScriptAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'is_enabled', 'updated_at']
    readonly_fields = ['updated_at']
    fields = ['script_text', 'is_enabled', 'updated_at']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Website)
class WebsiteAdmin(admin.ModelAdmin):
    list_display = [
        'title',
        'slug',
        'category',
        'status',
        'is_deleted',
        'country_code',
        'country_confirmed',
        'country_source',
        'average_rating',
        'total_ratings',
        'created_at',
    ]
    list_filter = ['status', 'is_deleted', 'category', 'created_at']
    search_fields = ['title', 'url', 'description']
    list_editable = ['status']
    readonly_fields = [
        'created_at',
        'updated_at',
        'average_rating',
        'total_ratings',
        'is_deleted',
        'deleted_at',
        'deleted_by',
        'deletion_reason',
    ]
    # taggit provides a widget automatically in admin if installed correctly

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not obj.country_code:
            obj.country_source = ''
            obj.country_confirmed = False
        elif {'country_code', 'country_confirmed'} & set(form.changed_data):
            obj.country_source = 'staff'
        super().save_model(request, obj, form, change)


@admin.register(Rating)
class RatingAdmin(admin.ModelAdmin):
    list_display = ['website', 'user', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['website__title', 'user__username']

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['website', 'user', 'is_approved', 'created_at']
    list_filter = ['is_approved', 'created_at']
    search_fields = ['website__title', 'user__username', 'content']
    list_editable = ['is_approved']

@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ['website', 'user', 'report_type', 'is_resolved', 'created_at']
    list_filter = ['report_type', 'is_resolved', 'created_at']
    search_fields = ['website__title', 'user__username']
    list_editable = ['is_resolved']
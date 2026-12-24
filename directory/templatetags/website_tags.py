from django import template
from django.urls import reverse
from django.utils.html import format_html

from directory.countries import COUNTRY_NAMES, country_flag_emoji
from directory.models import AdvertisingScript, WebsiteMedia

register = template.Library()

ADVERTISING_SLOT_FIELDS = {
    'index-inline': ('is_index_inline_enabled', 'index_inline_script'),
    'detail-inline': ('is_detail_inline_enabled', 'detail_inline_script'),
    'detail-sidebar': ('is_detail_sidebar_enabled', 'detail_sidebar_script'),
    'footer-inline': ('is_footer_inline_enabled', 'footer_inline_script'),
}


@register.simple_tag
def advertising_script():
    configuration = AdvertisingScript.get_configuration()
    if not configuration.is_enabled:
        return ''
    return configuration.script_text


@register.simple_tag
def advertising_slot_enabled(slot_name):
    slot_fields = ADVERTISING_SLOT_FIELDS.get(slot_name)
    if not slot_fields:
        return False
    enabled_field, _script_field = slot_fields
    return getattr(AdvertisingScript.get_configuration(), enabled_field)


@register.simple_tag
def advertising_slot_script(slot_name):
    slot_fields = ADVERTISING_SLOT_FIELDS.get(slot_name)
    if not slot_fields:
        return ''
    configuration = AdvertisingScript.get_configuration()
    enabled_field, script_field = slot_fields
    if not configuration.is_enabled or not getattr(configuration, enabled_field):
        return ''
    return getattr(configuration, script_field)


@register.filter
def website_icon(website, size=32):
    if not website:
        return format_html(
            '<span class="website-icon-fallback" aria-hidden="true">🌐</span>'
        )
    favicon = website_asset(website, WebsiteMedia.TYPE_FAVICON)
    if favicon and favicon.approved_image:
        return format_html(
            '<img class="website-icon" src="{}" alt="" width="{}" height="{}" loading="lazy" data-fallback-text="{}" data-fallback-label="{}">',
            reverse('public_website_media', kwargs={'pk': favicon.pk}),
            size,
            size,
            website.title[:1] if website.title else '?',
            'آیکون وب‌سایت در دسترس نیست',
        )
    initial = website.title[:1] if website.title else '?'
    size_class = ' website-icon-fallback-large' if size >= 48 else ''
    return format_html(
        '<span class="website-icon-fallback{}" aria-hidden="true">{}</span>',
        size_class,
        initial,
    )


@register.simple_tag
def website_asset(website, asset_type):
    if not website:
        return None
    approved_assets = getattr(website, 'approved_media_assets', None)
    if approved_assets is not None:
        return next(
            (
                asset
                for asset in approved_assets
                if asset.asset_type == asset_type and asset.is_current
            ),
            None,
        )
    return website.media_assets.filter(
        asset_type=asset_type,
        status=WebsiteMedia.STATUS_APPROVED,
        is_current=True,
    ).first()


@register.simple_tag
def website_country(website):
    if not website or not website.country_confirmed:
        return ''
    country_name = COUNTRY_NAMES.get(website.country_code, '')
    if not country_name:
        return ''
    return format_html(
        '<span class="website-country"><span aria-hidden="true">{}</span> {}</span>',
        country_flag_emoji(website.country_code),
        country_name,
    )

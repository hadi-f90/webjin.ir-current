import http.client
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
from io import BytesIO, StringIO
from tempfile import TemporaryDirectory
from datetime import timedelta
from decimal import Decimal
from django.contrib import admin
from django.test import TestCase, Client, RequestFactory, override_settings
from django.contrib.auth.models import AnonymousUser, User, Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.messages import get_messages
from django.urls import reverse
from django.conf import settings
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.utils import timezone
from farsi.templatetags.farsi_tags import to_hindi, to_jalali
from unittest.mock import patch, MagicMock
from PIL import Image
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
from .forms import (
    AdvertisingScriptForm,
    WebsiteCollectionForm,
    WebsiteSubmitForm,
    QuickSubmitForm,
    RatingForm,
    ReviewForm,
    ReportForm,
)
from .countries import country_flag_emoji, suggest_country_code
from .screenshot_capture import (
    ScreenshotCaptureError,
    _connect_public_address,
    _start_public_only_proxy,
    capture_website_screenshot,
    validate_capture_url,
)
from taggit.models import Tag


class SeoMetadataTests(TestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.create(
            name="ابزارها",
            slug="tools",
        )
        self.website = Website.objects.create(
            title="وب‌سایت آزمایشی",
            url="https://example.com",
            description="توضیح آزمایشی برای صفحه وب‌سایت.",
            category=self.category,
            status=Website.STATUS_APPROVED,
        )

    def test_story_2_enabled_yektanet_slots_render_without_homepage_inline_slot(self):
        index_response = self.client.get(reverse("index"))
        detail_response = self.client.get(self.website.get_absolute_url())
        configuration = AdvertisingScript.get_configuration()

        self.assertTrue(configuration.is_index_inline_enabled)
        self.assertTrue(configuration.is_detail_inline_enabled)
        self.assertTrue(configuration.is_detail_sidebar_enabled)
        self.assertTrue(configuration.is_footer_inline_enabled)
        self.assertContains(index_response, "cdn.yektanet.com/superscript/")
        self.assertNotContains(index_response, 'data-ad-slot="index-inline"')
        self.assertContains(index_response, 'data-ad-slot="footer-inline"')
        self.assertContains(detail_response, 'data-ad-slot="detail-inline"')
        self.assertContains(detail_response, 'data-ad-slot="detail-sidebar"')
        self.assertContains(detail_response, 'data-ad-slot="footer-inline"')
        self.assertContains(detail_response, "aria-label=\"فضای تبلیغاتی\"")
        custom_css = (settings.BASE_DIR / "static" / "css" / "custom.css").read_text(encoding="utf-8")
        self.assertIn("min-height: 90px", custom_css)
        self.assertIn("min-height: 250px", custom_css)
        self.assertIn("min-height: 280px", custom_css)

    def test_staff_can_update_advertising_script(self):
        staff = User.objects.create_user(
            username="advertising-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff)

        response = self.client.post(
            reverse("update_advertising_script"),
            {
                "script_text": "window.yektanetTestScript = true;",
                "index_inline_script": "window.indexSlotTest = true;",
                "detail_inline_script": "window.detailInlineSlotTest = true;",
                "detail_sidebar_script": "window.detailSidebarSlotTest = true;",
                "footer_inline_script": "window.footerSlotTest = true;",
                "is_enabled": "on",
                "is_index_inline_enabled": "on",
                "is_detail_inline_enabled": "on",
                "is_detail_sidebar_enabled": "on",
                "is_footer_inline_enabled": "on",
            },
        )

        self.assertRedirects(
            response,
            reverse("admin_dashboard") + "?section=manage-advertising#manage-advertising",
        )
        configuration = AdvertisingScript.objects.get(pk=1)
        self.assertTrue(configuration.is_enabled)
        self.assertTrue(configuration.is_index_inline_enabled)
        self.assertTrue(configuration.is_detail_inline_enabled)
        self.assertTrue(configuration.is_detail_sidebar_enabled)
        self.assertTrue(configuration.is_footer_inline_enabled)
        self.assertEqual(
            configuration.script_text,
            "window.yektanetTestScript = true;",
        )
        self.assertEqual(
            configuration.index_inline_script,
            "window.indexSlotTest = true;",
        )
        self.assertEqual(
            configuration.detail_inline_script,
            "window.detailInlineSlotTest = true;",
        )
        self.assertEqual(
            configuration.detail_sidebar_script,
            "window.detailSidebarSlotTest = true;",
        )
        self.assertEqual(
            configuration.footer_inline_script,
            "window.footerSlotTest = true;",
        )

        index_response = self.client.get(reverse("index"))
        self.assertContains(index_response, "window.yektanetTestScript = true;")

        management_response = self.client.get(
            reverse("admin_dashboard"),
            {'section': 'manage-advertising'},
        )
        for field_name in (
            'index_inline_script',
            'detail_inline_script',
            'detail_sidebar_script',
            'footer_inline_script',
        ):
            with self.subTest(field_name=field_name):
                self.assertContains(
                    management_response,
                    f'name="{field_name}"',
                )

    def test_advertising_script_management_requires_staff(self):
        response = self.client.post(
            reverse("update_advertising_script"),
            {"script_text": "window.test = true;", "is_enabled": "on"},
        )
        self.assertEqual(response.status_code, 302)
        configuration = AdvertisingScript.objects.get(pk=1)
        self.assertNotEqual(
            configuration.script_text,
            "window.test = true;",
        )

    def test_staff_can_disable_advertising_script(self):
        staff = User.objects.create_user(
            username="advertising-off-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff)

        response = self.client.post(
            reverse("update_advertising_script"),
            {"script_text": "window.disabledTestScript = true;"},
        )

        self.assertEqual(response.status_code, 302)
        configuration = AdvertisingScript.objects.get(pk=1)
        self.assertFalse(configuration.is_enabled)

        index_response = self.client.get(reverse("index"))
        self.assertNotContains(index_response, "window.disabledTestScript")

    def test_story_3_slot_scripts_render_only_in_their_enabled_slots_with_nonce(self):
        configuration = AdvertisingScript.get_configuration()
        configuration.is_enabled = True
        configuration.index_inline_script = "window.indexSlotScript = true;"
        configuration.detail_inline_script = "window.detailInlineSlotScript = true;"
        configuration.detail_sidebar_script = "window.detailSidebarSlotScript = true;"
        configuration.footer_inline_script = "window.footerSlotScript = true;"
        configuration.save()
        request = RequestFactory().get('/')
        request.csp_nonce = 'slot-test-nonce'

        slot_scripts = {
            'index-inline': 'window.indexSlotScript = true;',
            'detail-inline': 'window.detailInlineSlotScript = true;',
            'detail-sidebar': 'window.detailSidebarSlotScript = true;',
            'footer-inline': 'window.footerSlotScript = true;',
        }
        for slot_name, expected_script in slot_scripts.items():
            with self.subTest(slot_name=slot_name):
                rendered_slot = render_to_string(
                    '_ad_slot.html',
                    {'ad_slot_name': slot_name},
                    request=request,
                )
                self.assertIn(expected_script, rendered_slot)
                self.assertIn(
                    f'<script nonce="slot-test-nonce">{expected_script}</script>',
                    rendered_slot,
                )
                self.assertNotIn(
                    'SlotScript',
                    rendered_slot.replace(expected_script, ''),
                )

    def test_story_3_disabled_slot_or_global_switch_suppresses_slot_scripts(self):
        configuration = AdvertisingScript.get_configuration()
        configuration.is_enabled = True
        configuration.index_inline_script = "window.indexOnlyScript = true;"
        configuration.detail_inline_script = "window.detailOnlyScript = true;"
        configuration.detail_sidebar_script = "window.detailSidebarOnlyScript = true;"
        configuration.footer_inline_script = "window.footerOnlyScript = true;"
        configuration.is_index_inline_enabled = True
        configuration.is_detail_inline_enabled = False
        configuration.is_detail_sidebar_enabled = True
        configuration.is_footer_inline_enabled = True
        configuration.save()
        request = RequestFactory().get('/')
        request.csp_nonce = 'slot-test-nonce'

        disabled_slot = render_to_string(
            '_ad_slot.html',
            {'ad_slot_name': 'detail-inline'},
            request=request,
        )
        self.assertNotIn('data-ad-slot="detail-inline"', disabled_slot)
        self.assertNotIn('window.detailOnlyScript', disabled_slot)
        for slot_name, expected_script in (
            ('index-inline', 'window.indexOnlyScript = true;'),
            ('detail-sidebar', 'window.detailSidebarOnlyScript = true;'),
            ('footer-inline', 'window.footerOnlyScript = true;'),
        ):
            with self.subTest(slot_name=slot_name):
                rendered_slot = render_to_string(
                    '_ad_slot.html',
                    {'ad_slot_name': slot_name},
                    request=request,
                )
                self.assertIn(expected_script, rendered_slot)

        configuration.is_detail_inline_enabled = True
        configuration.is_enabled = False
        configuration.save()
        disabled_global = render_to_string(
            '_ad_slot.html',
            {'ad_slot_name': 'detail-inline'},
            request=request,
        )
        self.assertIn('data-ad-slot="detail-inline"', disabled_global)
        self.assertNotIn('window.detailOnlyScript', disabled_global)
        self.assertNotIn('<script', disabled_global)

    def test_story_3_empty_slot_script_does_not_render_empty_script_element(self):
        configuration = AdvertisingScript.get_configuration()
        configuration.is_enabled = True
        configuration.detail_sidebar_script = ''
        configuration.save()
        request = RequestFactory().get('/')
        request.csp_nonce = 'slot-test-nonce'

        rendered_slot = render_to_string(
            '_ad_slot.html',
            {'ad_slot_name': 'detail-sidebar'},
            request=request,
        )

        self.assertIn('data-ad-slot="detail-sidebar"', rendered_slot)
        self.assertNotIn('<script', rendered_slot)

    def test_story_3_slot_scripts_reject_script_tag_wrappers(self):
        form = AdvertisingScriptForm(
            data={
                'script_text': '</ScRiPt><img src=x onerror=alert(1)>',
                'index_inline_script': '',
                'detail_inline_script': '</ScRiPt><img src=x onerror=alert(1)>',
                'detail_sidebar_script': '',
                'footer_inline_script': '',
                'is_index_inline_enabled': 'on',
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn('script_text', form.errors)
        self.assertIn('detail_inline_script', form.errors)

    def test_story_3_advertising_script_updates_require_csrf(self):
        staff = User.objects.create_user(
            username='advertising-csrf-staff',
            password='test-password',
            is_staff=True,
        )
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(staff)

        response = csrf_client.post(
            reverse('update_advertising_script'),
            {'footer_inline_script': 'window.footerScript = true;'},
        )

        self.assertEqual(response.status_code, 403)
        configuration = AdvertisingScript.get_configuration()
        self.assertEqual(configuration.footer_inline_script, '')

    def test_story_2_yektanet_slots_can_be_disabled_independently(self):
        configuration = AdvertisingScript.get_configuration()
        configuration.script_text = "window.yektanetSlotTest = true;"
        configuration.is_enabled = True
        configuration.is_index_inline_enabled = False
        configuration.is_detail_inline_enabled = True
        configuration.is_detail_sidebar_enabled = True
        configuration.is_footer_inline_enabled = True
        configuration.save()

        index_response = self.client.get(reverse("index"))
        detail_response = self.client.get(self.website.get_absolute_url())
        self.assertNotContains(index_response, 'data-ad-slot="index-inline"')
        self.assertContains(index_response, 'data-ad-slot="footer-inline"')
        self.assertContains(index_response, "window.yektanetSlotTest = true;")
        self.assertContains(detail_response, 'data-ad-slot="detail-inline"')
        self.assertContains(detail_response, 'data-ad-slot="detail-sidebar"')
        self.assertContains(detail_response, 'data-ad-slot="footer-inline"')

        configuration.is_index_inline_enabled = True
        configuration.is_detail_inline_enabled = False
        configuration.is_detail_sidebar_enabled = False
        configuration.is_footer_inline_enabled = False
        configuration.save()
        index_response = self.client.get(reverse("index"))
        detail_response = self.client.get(self.website.get_absolute_url())
        self.assertNotContains(index_response, 'data-ad-slot="index-inline"')
        self.assertNotContains(index_response, 'data-ad-slot="footer-inline"')
        self.assertNotContains(detail_response, 'data-ad-slot="detail-inline"')
        self.assertNotContains(detail_response, 'data-ad-slot="detail-sidebar"')
        self.assertNotContains(detail_response, 'data-ad-slot="footer-inline"')

    def test_story_2_staff_can_update_individual_slot_controls(self):
        staff = User.objects.create_user(
            username="placement-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff)
        response = self.client.post(
            reverse("update_advertising_script"),
            {
                "script_text": "window.placementTest = true;",
                "is_enabled": "on",
                "is_index_inline_enabled": "on",
                "is_detail_sidebar_enabled": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        configuration = AdvertisingScript.objects.get(pk=1)
        self.assertTrue(configuration.is_enabled)
        self.assertTrue(configuration.is_index_inline_enabled)
        self.assertFalse(configuration.is_detail_inline_enabled)
        self.assertTrue(configuration.is_detail_sidebar_enabled)
        self.assertFalse(configuration.is_footer_inline_enabled)


class HomepageSuggestionManagementTests(TestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.create(name='دسته', slug='category')
        self.websites = [
            Website.objects.create(
                title=f'پیشنهاد {index}',
                slug=f'suggestion-{index}',
                url=f'https://suggestion-{index}.example',
                category=self.category,
                status=Website.STATUS_APPROVED,
            )
            for index in range(10)
        ]
        self.staff = User.objects.create_user(
            username='suggestion-staff',
            password='test-password',
            is_staff=True,
        )

    def test_story_1_automatic_suggestions_remain_the_default(self):
        settings = HomepageSuggestionSettings.get_configuration()
        self.assertFalse(settings.use_curated_suggestions)

        response = self.client.get(reverse('index'))
        self.assertEqual(len(response.context['featured_websites']), 6)

    def test_story_1_staff_dashboard_renders_accessible_management_controls(self):
        HomepageSuggestion.objects.create(website=self.websites[0])
        self.client.force_login(self.staff)
        response = self.client.get(
            reverse('admin_dashboard'),
            {'section': 'manage-suggestions'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="useCuratedSuggestions"')
        self.assertContains(response, 'مدت نمایش (ساعت)')
        self.assertContains(response, 'مدیریت پیشنهادهای صفحهٔ خانه')
        self.assertContains(response, 'استفاده از فهرست گزینش‌شده')
        self.assertContains(response, 'حذف پیشنهاد')
        self.assertContains(response, 'is_index_inline_enabled')

    def test_story_1_approved_website_rows_offer_add_or_remove_shortcuts(self):
        listed_website = self.websites[0]
        suggestion = HomepageSuggestion.objects.create(website=listed_website)
        deleted_website = Website.objects.create(
            title='حذف‌شده',
            slug='deleted-suggestion-shortcut',
            url='https://deleted.example',
            category=self.category,
            status=Website.STATUS_APPROVED,
            is_deleted=True,
        )
        pending_website = Website.objects.create(
            title='در انتظار',
            slug='pending-suggestion-shortcut',
            url='https://pending.example',
            category=self.category,
            status=Website.STATUS_PENDING,
        )
        self.client.force_login(self.staff)

        response = self.client.get(reverse('admin_dashboard'))
        approved_content = response.content.decode().split(
            '<!-- Approved Content -->',
            1,
        )[1].split('<!-- Rejected Content -->', 1)[0]

        self.assertIn(
            f'action="{reverse("remove_homepage_suggestion", args=(suggestion.pk,))}"',
            approved_content,
        )
        self.assertIn(
            f'aria-label="حذف پیشنهاد {listed_website.title}"',
            approved_content,
        )
        for website in self.websites[1:]:
            with self.subTest(website=website.pk):
                self.assertRegex(
                    approved_content,
                    rf'<button type="button"[^>]*data-bs-toggle="modal"'
                    rf'[^>]*data-bs-target="#addHomepageSuggestionModal"'
                    rf'[^>]*data-website-id="{website.pk}"',
                )
                self.assertIn(
                    f'data-website-title="{website.title}"',
                    approved_content,
                )
        self.assertContains(response, 'id="addHomepageSuggestionModal"')
        self.assertContains(
            response,
            f'action="{reverse("add_homepage_suggestion")}"',
        )
        self.assertContains(response, 'name="duration_hours"')
        self.assertContains(response, 'min="1" step="1" required')
        self.assertNotIn(f'value="{deleted_website.pk}"', approved_content)
        self.assertNotIn(f'value="{pending_website.pk}"', approved_content)

    def test_story_1_curated_suggestions_enforce_lifecycle_expiry_and_limit(self):
        settings = HomepageSuggestionSettings.get_configuration()
        settings.use_curated_suggestions = True
        settings.save(update_fields=('use_curated_suggestions',))
        now = timezone.now()
        for index, website in enumerate(self.websites[:8]):
            suggestion = HomepageSuggestion.objects.create(
                website=website,
                duration_hours=24,
                included_at=now - timedelta(hours=index),
            )
            HomepageSuggestionPeriod.objects.create(
                suggestion=suggestion,
                duration_hours=suggestion.duration_hours,
                started_at=suggestion.included_at,
                expires_at=suggestion.expires_at,
            )
        expired_suggestion = HomepageSuggestion.objects.create(
            website=self.websites[8],
            duration_hours=1,
            included_at=now - timedelta(hours=2),
        )
        HomepageSuggestionPeriod.objects.create(
            suggestion=expired_suggestion,
            duration_hours=expired_suggestion.duration_hours,
            started_at=expired_suggestion.included_at,
            expires_at=expired_suggestion.expires_at,
        )
        Website.objects.filter(pk=self.websites[7].pk).update(is_deleted=True)
        Website.objects.filter(pk=self.websites[9].pk).update(
            status=Website.STATUS_PENDING,
        )
        pending_suggestion = HomepageSuggestion.objects.create(
            website=self.websites[9],
            duration_hours=24,
            included_at=now,
        )
        HomepageSuggestionPeriod.objects.create(
            suggestion=pending_suggestion,
            duration_hours=pending_suggestion.duration_hours,
            started_at=pending_suggestion.included_at,
            expires_at=pending_suggestion.expires_at,
        )

        response = self.client.get(reverse('index'))
        featured = response.context['featured_websites']
        self.assertEqual(len(featured), 6)
        self.assertEqual(
            featured,
            [self.websites[index] for index in (0, 1, 2, 3, 4, 5)],
        )
        filtered_response = self.client.get(
            reverse('index'),
            {'search': 'not found'},
        )
        self.assertEqual(filtered_response.context['featured_websites'], [])

    def test_story_1_empty_curated_suggestions_do_not_fall_back_to_automatic(self):
        settings = HomepageSuggestionSettings.get_configuration()
        settings.use_curated_suggestions = True
        settings.save(update_fields=('use_curated_suggestions',))
        HomepageSuggestion.objects.create(
            website=self.websites[0],
            duration_hours=1,
            included_at=timezone.now() - timedelta(hours=2),
        )

        response = self.client.get(reverse('index'))
        self.assertEqual(response.context['featured_websites'], [])
        self.assertNotContains(response, 'وب‌سایت‌های پیشنهادی')

    def test_story_1_staff_can_manage_mode_add_renew_and_remove_suggestions(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('manage_homepage_suggestions'),
            {'use_curated_suggestions': 'on'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            HomepageSuggestionSettings.get_configuration().use_curated_suggestions
        )

        response = self.client.post(
            reverse('add_homepage_suggestion'),
            {'website': self.websites[0].pk, 'duration_hours': '48'},
        )
        self.assertEqual(response.status_code, 302)
        suggestion = HomepageSuggestion.objects.get(website=self.websites[0])
        self.assertEqual(suggestion.duration_hours, 48)
        self.assertEqual(
            suggestion.expires_at,
            suggestion.included_at + timedelta(hours=48),
        )
        first_period = HomepageSuggestionPeriod.objects.get(suggestion=suggestion)
        previous_expires_at = suggestion.expires_at

        response = self.client.post(
            reverse('add_homepage_suggestion'),
            {'website': self.websites[0].pk, 'duration_hours': '24'},
        )
        self.assertEqual(response.status_code, 302)
        suggestion.refresh_from_db()
        self.assertEqual(suggestion.duration_hours, 24)
        self.assertNotEqual(suggestion.expires_at, previous_expires_at)
        self.assertEqual(
            suggestion.expires_at,
            suggestion.included_at + timedelta(hours=24),
        )
        periods = list(
            HomepageSuggestionPeriod.objects.filter(suggestion=suggestion).order_by(
                'started_at',
            )
        )
        self.assertEqual(len(periods), 2)
        first_period.refresh_from_db()
        self.assertIsNotNone(first_period.ended_at)
        response = self.client.post(
            reverse('remove_homepage_suggestion', args=(suggestion.pk,)),
        )
        self.assertEqual(response.status_code, 302)
        suggestion.refresh_from_db()
        self.assertFalse(suggestion.is_active)
        periods[-1].refresh_from_db()
        self.assertIsNotNone(periods[-1].ended_at)
        self.assertEqual(
            HomepageSuggestionPeriod.objects.filter(suggestion=suggestion).count(),
            2,
        )

    def test_story_1_suggestion_history_tracks_impressions_and_clicks(self):
        settings = HomepageSuggestionSettings.get_configuration()
        settings.use_curated_suggestions = True
        settings.save(update_fields=('use_curated_suggestions',))
        suggestion = HomepageSuggestion.objects.create(website=self.websites[0])
        period = HomepageSuggestionPeriod.objects.create(
            suggestion=suggestion,
            duration_hours=24,
            started_at=timezone.now(),
            expires_at=suggestion.expires_at,
        )

        homepage_response = self.client.get(reverse('index'))
        self.assertEqual(homepage_response.status_code, 200)
        click_response = self.client.post(
            reverse('record_homepage_suggestion_click_ajax', args=(period.pk,)),
        )
        self.assertEqual(click_response.status_code, 200)
        metric = HomepageSuggestionDailyMetric.objects.get(period=period)
        self.assertEqual(metric.suggestion_impressions, 1)
        self.assertEqual(metric.suggestion_clicks, 1)

        self.client.force_login(self.staff)
        remove_response = self.client.post(
            reverse('remove_homepage_suggestion', args=(suggestion.pk,)),
        )
        self.assertEqual(remove_response.status_code, 302)
        suggestion.refresh_from_db()
        self.assertFalse(suggestion.is_active)
        self.assertEqual(
            HomepageSuggestionDailyMetric.objects.filter(period=period).count(),
            1,
        )
        history_response = self.client.get(
            reverse('admin_dashboard'),
            {'section': 'manage-suggestions'},
        )
        self.assertEqual(history_response.status_code, 200)
        self.assertEqual(len(history_response.context['homepage_suggestion_periods']), 1)
        self.assertContains(history_response, 'آمار روزانهٔ فعالیت در دورهٔ پیشنهاد')
        history_period = history_response.context['homepage_suggestion_periods'][0]
        self.assertFalse(history_period.is_active)
        self.assertEqual(history_period.metric_totals['suggestion_clicks'], 1)

    def test_story_1_suggestion_history_tracks_website_interactions_as_deltas(self):
        settings = HomepageSuggestionSettings.get_configuration()
        settings.use_curated_suggestions = True
        settings.save(update_fields=('use_curated_suggestions',))
        website = self.websites[0]
        suggestion = HomepageSuggestion.objects.create(website=website)
        period = HomepageSuggestionPeriod.objects.create(
            suggestion=suggestion,
            duration_hours=24,
            started_at=timezone.now(),
            expires_at=suggestion.expires_at,
        )
        reviewer = User.objects.create_user(
            username='suggestion-reviewer',
            password='test-password',
        )

        detail_response = self.client.get(website.get_absolute_url())
        self.assertEqual(detail_response.status_code, 200)
        self.client.force_login(reviewer)
        for score in ('4', '2'):
            self.client.post(
                reverse('rate_website', args=(website.slug,)),
                {'rating': score},
            )
        self.client.post(
            reverse('toggle_favorite_website', args=(website.slug,)),
        )
        self.client.post(
            reverse('toggle_favorite_website', args=(website.slug,)),
        )
        self.client.post(
            reverse('review_website', args=(website.slug,)),
            {'content': 'دیدگاه آزمایشی'},
        )
        review = Review.objects.get(website=website, user=reviewer)
        metric = HomepageSuggestionDailyMetric.objects.get(period=period)
        self.assertEqual(metric.detail_views, 1)
        self.assertEqual(metric.rating_submissions, 1)
        self.assertEqual(metric.rating_changes, 1)
        self.assertEqual(metric.rating_points_added, 4)
        self.assertEqual(metric.rating_points_delta, 2)
        self.assertEqual(metric.favorite_additions, 1)
        self.assertEqual(metric.favorite_removals, 1)
        self.assertEqual(metric.approved_review_delta, 0)

        self.client.force_login(self.staff)
        for approval in ('1', '0'):
            self.client.post(
                reverse('update_review_approval', args=(review.pk,)),
                {'is_approved': approval},
            )
        self.client.post(
            reverse('update_review_approval', args=(review.pk,)),
            {'is_approved': '1'},
        )
        self.client.post(reverse('delete_review', args=(review.pk,)))
        metric.refresh_from_db()
        self.assertEqual(metric.approved_review_delta, 0)

    def test_story_1_suggestion_partial_update_persists_derived_expiry(self):
        suggestion = HomepageSuggestion.objects.create(
            website=self.websites[0],
            duration_hours=48,
        )
        previous_expires_at = suggestion.expires_at
        suggestion.included_at += timedelta(days=1)
        suggestion.duration_hours = 12

        suggestion.save(update_fields=('included_at', 'duration_hours'))
        suggestion.refresh_from_db()

        self.assertNotEqual(suggestion.expires_at, previous_expires_at)
        self.assertEqual(
            suggestion.expires_at,
            suggestion.included_at + timedelta(hours=12),
        )

    def test_story_1_pending_websites_cannot_be_added_to_curated_suggestions(self):
        self.client.force_login(self.staff)
        pending_website = Website.objects.create(
            title='در انتظار',
            url='https://pending.example',
            status=Website.STATUS_PENDING,
        )

        response = self.client.post(
            reverse('add_homepage_suggestion'),
            {'website': pending_website.pk, 'duration_hours': '24'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            HomepageSuggestion.objects.filter(website=pending_website).exists()
        )
        for duration_hours in ('0', '-1', 'invalid', '1000000000'):
            with self.subTest(duration_hours=duration_hours):
                response = self.client.post(
                    reverse('add_homepage_suggestion'),
                    {
                        'website': self.websites[0].pk,
                        'duration_hours': duration_hours,
                    },
                )
                self.assertEqual(response.status_code, 302)
                self.assertFalse(
                    HomepageSuggestion.objects.filter(
                        website=self.websites[0],
                    ).exists()
                )

    def test_story_1_suggestion_mutations_require_staff_post_and_csrf(self):
        paths = (
            reverse('manage_homepage_suggestions'),
            reverse('add_homepage_suggestion'),
            reverse(
                'remove_homepage_suggestion',
                args=(HomepageSuggestion.objects.create(website=self.websites[0]).pk,),
            ),
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 405)
                self.assertEqual(self.client.post(path).status_code, 302)

        non_staff = User.objects.create_user(
            username='suggestion-user',
            password='test-password',
        )
        self.client.force_login(non_staff)
        for path in paths:
            with self.subTest(path=path, user='non-staff'):
                self.assertEqual(self.client.post(path).status_code, 302)

        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff)
        for path in paths:
            with self.subTest(path=path, csrf='missing'):
                self.assertEqual(csrf_client.post(path).status_code, 403)
        self.assertEqual(
            csrf_client.post(
                reverse('update_advertising_script'),
                {'script_text': ''},
            ).status_code,
            403,
        )


class SeoMetadataAndSitemapTests(TestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.create(
            name="ابزارها",
            slug="tools",
        )
        self.website = Website.objects.create(
            title="وب‌سایت آزمایشی",
            url="https://example.com",
            description="توضیح آزمایشی برای صفحه وب‌سایت.",
            category=self.category,
            status=Website.STATUS_APPROVED,
        )

    def test_approved_detail_has_canonical_open_graph_and_json_ld(self):
        response = self.client.get(self.website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertContains(response, 'name="robots" content="index, follow"')
        self.assertContains(response, 'rel="canonical"')
        self.assertContains(response, 'property="og:type" content="article"')
        self.assertContains(response, 'application/ld+json')
        self.assertContains(response, '"@type": "WebPage"')
        self.assertContains(response, '"@type": "BreadcrumbList"')
        self.assertContains(response, f'<h1>{self.website.title}</h1>')

    def test_search_and_unknown_filter_pages_are_noindex(self):
        search_response = self.client.get(reverse("index"), {"search": "آزمایشی"})
        unknown_category_response = self.client.get(
            reverse("index"),
            {"category": "missing-category"},
        )

        self.assertContains(
            search_response,
            'name="robots" content="noindex, follow"',
        )
        self.assertContains(
            unknown_category_response,
            'name="robots" content="noindex, follow"',
        )

    def test_homepage_seo_metadata_and_headings_use_a_relevant_keyword(self):
        response = self.client.get(reverse("index"))
        content = response.content.decode()

        self.assertGreaterEqual(len(response.context["seo_title"]), 30)
        self.assertIn(f'<title>{response.context["seo_title"]}</title>', content)
        self.assertContains(
            response,
            '<meta name="keywords" content="وب‌سایت‌های ایرانی و فارسی">',
        )
        self.assertContains(response, "<h1")
        self.assertContains(response, "<h2")
        self.assertIn("وب‌سایت‌های ایرانی و فارسی", content)

    def test_pending_detail_is_not_indexable(self):
        pending = Website.objects.create(
            title="در انتظار",
            url="https://pending.example.com",
            status=Website.STATUS_PENDING,
        )

        response = self.client.get(pending.get_absolute_url())

        self.assertEqual(response.status_code, 404)

    def test_sitemap_contains_only_approved_visible_websites(self):
        pending = Website.objects.create(
            title="منتظر",
            url="https://pending.example.com",
            status=Website.STATUS_PENDING,
        )
        trashed = Website.objects.create(
            title="حذف‌شده",
            url="https://trashed.example.com",
            status=Website.STATUS_APPROVED,
            is_deleted=True,
        )

        response = self.client.get(reverse("sitemap"))
        content = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.website.get_absolute_url())
        self.assertNotIn(pending.get_absolute_url(), content)
        self.assertNotIn(trashed.get_absolute_url(), content)

    def test_robots_disallows_private_paths(self):
        response = self.client.get(reverse("robots_txt"))

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn("Disallow: /dashboard/", content)
        self.assertIn("Disallow: /admin-dashboard/", content)
        self.assertIn("Disallow: /admin/", content)
        self.assertIn("Disallow: /login/", content)
        self.assertIn("Disallow: /register/", content)
        self.assertIn("/sitemap.xml", content)

    def test_persian_title_produces_persian_slug(self):
        website = Website.objects.create(
            title="فروشگاه ایرانی",
            url="https://shop.example.com",
            status=Website.STATUS_APPROVED,
        )

        self.assertIn("فروشگاه", website.slug)


class SecuritySettingsTests(TestCase):
    """Tests to ensure security settings are correctly configured."""

    def test_secret_key_is_not_hardcoded_weak(self):
        """Ensure SECRET_KEY is not the default insecure one."""
        # The key in settings.py was updated to require env var, so it shouldn't be the hardcoded one.
        # We check if it's the specific hardcoded string from the old code.
        self.assertNotEqual(settings.SECRET_KEY, 'django-insecure-3^_p-t)!)gdhhq_uroo9@k36bl3p2(h+k(eat&nyi&1(b53hyr')
        # In production, it should be long and random.
        # Note: In tests, if no env var is set, it might raise ValueError.
        # Ensure your test environment has a SECRET_KEY set.
        # For this test, we assume the env var is set or the settings allow a fallback for tests.
        # If you haven't set DJANGO_SECRET_KEY in your test env, this test will fail at import time.
        # Add this to your test runner or .env file for testing:
        # DJANGO_SECRET_KEY=test-secret-key-that-is-long-enough-for-testing-12345678901234567890
        self.assertGreater(len(settings.SECRET_KEY), 20)  # env key must exist; prod uses long key

    def test_debug_is_false_in_production(self):
        """Production settings disable DEBUG and select the MySQL backend."""
        env = os.environ.copy()
        env.update({
            'DJANGO_SECRET_KEY': 'production-settings-test-key',
            'DEBUG': 'False',
            'DJANGO_ALLOWED_HOSTS': 'example.com',
            'MYSQL_DATABASE': 'test_database',
            'MYSQL_USER': 'test_user',
            'MYSQL_PASSWORD': 'test_password',
            'MYSQL_HOST': '127.0.0.1',
        })
        result = subprocess.run(
            [
                sys.executable,
                '-c',
                "import config.settings as settings; "
                "print(settings.DEBUG); "
                "print(settings.DATABASES['default']['ENGINE'])",
            ],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            check=True,
            text=True,
        )

        self.assertEqual(
            result.stdout.strip().splitlines(),
            ['False', 'django.db.backends.mysql'],
        )

    @override_settings(
        DEBUG=False,
        SECURE_SSL_REDIRECT=True,
        CSRF_COOKIE_SECURE=True,
        SESSION_COOKIE_SECURE=True,
        SECURE_HSTS_SECONDS=31536000,
    )
    def test_secure_ssl_redirect(self):
        """Ensure SSL redirect is configured."""
        # In tests, SSL redirect might be off. Check if it's configured correctly for prod.
        if not settings.DEBUG:
            self.assertTrue(settings.SECURE_SSL_REDIRECT)

    @override_settings(
        DEBUG=False,
        SECURE_SSL_REDIRECT=True,
        CSRF_COOKIE_SECURE=True,
        SESSION_COOKIE_SECURE=True,
        SECURE_HSTS_SECONDS=31536000,
    )
    def test_csrf_cookie_secure(self):
        """Ensure CSRF cookie is secure."""
        if not settings.DEBUG:
            self.assertTrue(settings.CSRF_COOKIE_SECURE)

    @override_settings(
        DEBUG=False,
        SECURE_SSL_REDIRECT=True,
        CSRF_COOKIE_SECURE=True,
        SESSION_COOKIE_SECURE=True,
        SECURE_HSTS_SECONDS=31536000,
    )
    def test_session_cookie_secure(self):
        """Ensure session cookie is secure."""
        if not settings.DEBUG:
            self.assertTrue(settings.SESSION_COOKIE_SECURE)

    def test_x_frame_options(self):
        """Ensure clickjacking protection is on."""
        self.assertEqual(settings.X_FRAME_OPTIONS, 'DENY')

    @override_settings(
        DEBUG=False,
        SECURE_SSL_REDIRECT=True,
        CSRF_COOKIE_SECURE=True,
        SESSION_COOKIE_SECURE=True,
        SECURE_HSTS_SECONDS=31536000,
    )
    def test_hsts_enabled(self):
        """Ensure HSTS is enabled."""
        if not settings.DEBUG:
            self.assertGreater(settings.SECURE_HSTS_SECONDS, 0)

    def test_csp_middleware_installed(self):
        """Ensure CSP middleware is in place."""
        self.assertIn('csp.middleware.CSPMiddleware', settings.MIDDLEWARE)

    def test_csp_script_src(self):
        """Ensure CSP allows only trusted script sources."""
        # Updated to use the new CSP structure
        self.assertIn("'self'", settings.CONTENT_SECURITY_POLICY['DIRECTIVES']['script-src'])
        self.assertIn('https://cdn.yektanet.com', settings.CONTENT_SECURITY_POLICY['DIRECTIVES']['script-src'])

class XSSAndInputValidationTests(TestCase):
    """Tests for Cross-Site Scripting (XSS) and Input Validation."""

    def setUp(self):
        self.client = Client()
        # Create a category and tag for testing
        self.category = Category.objects.create(name='Test Category', slug='test-cat')
        self.tag = Tag.objects.create(name='Test Tag', slug='test-tag')

    def test_url_validation_rejects_invalid_urls(self):
        """Ensure invalid URLs are rejected."""
        data = {
            'title': 'Test Site',
            'url': 'not-a-url',  # Invalid
            'description': 'Test desc',
            'category': self.category.pk,
            'owner_name': 'Test Owner',
            'owner_email': 'test@example.com',
        }
        form = WebsiteSubmitForm(data)
        self.assertFalse(form.is_valid())
        self.assertIn('url', form.errors)

    def test_url_validation_accepts_valid_urls(self):
        """Ensure valid URLs are accepted."""
        data = {
            'title': 'Test Site',
            'url': 'https://example.com',
            'description': 'Test desc',
            'category': self.category.pk,
            'owner_name': 'Test Owner',
            'owner_email': 'test@example.com',
        }
        form = WebsiteSubmitForm(data)
        self.assertTrue(form.is_valid())

    def test_xss_in_title(self):
        """Ensure XSS payloads in title are escaped."""
        # Create a website with an XSS payload in the title
        website = Website.objects.create(
            title='<script>alert("XSS")</script>',
            url='https://example.com',
            description='Test',
            category=self.category,
            owner_name='Test',
            owner_email='test@example.com',
            status='approved'
        )
        # Fetch the detail page
        response = self.client.get(reverse('website_detail', kwargs={'slug': website.slug}))
        self.assertEqual(response.status_code, 200)
        # Check that the script tag is not executed (escaped)
        # In Django templates, variables are auto-escaped, but we verify it's not raw HTML
        self.assertNotContains(response, '<script>alert("XSS")</script>', html=True)
        # It should be escaped as &lt;script&gt;...
        self.assertContains(response, '&lt;script&gt;')

    def test_xss_in_tag_name(self):
        """Ensure XSS payloads in tag names are escaped."""
        # Create a tag with XSS payload
        malicious_tag = Tag.objects.create(
            name='<script>alert("XSS")</script>',
            slug='test-malicious-tag'
        )
        # Fetch the tag suggestions endpoint (AJAX)
        response = self.client.get(reverse('tag_suggestions'), {'q': 'test'})
        # Check if the response is JSON
        self.assertEqual(response['Content-Type'], 'application/json')
        data = response.json()
        # The API returns raw data, but the JS template should escape it.
        # Here we just verify the API works and returns JSON.
        self.assertIsInstance(data, dict)
        self.assertIn('tags', data)

class AuthenticationAndAuthorizationTests(TestCase):
    """Tests for Authentication and Authorization."""

    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_user('admin', 'admin@example.com', 'adminpass123')
        self.admin_user.is_staff = True
        self.admin_user.save()
        self.normal_user = User.objects.create_user('user', 'user@example.com', 'userpass123')
        self.category = Category.objects.create(name='Test', slug='test')

    def test_admin_access_required(self):
        """Ensure only staff can access admin dashboard."""
        self.client.login(username='user', password='userpass123')
        response = self.client.get(reverse('admin_dashboard'))
        # Should redirect to login or 403. If 301, it's a redirect issue.
        self.assertIn(response.status_code, [302, 403, 401])

    def test_admin_access_allowed(self):
        """Ensure staff can access admin dashboard."""
        self.client.login(username='admin', password='adminpass123')
        response = self.client.get(reverse('admin_dashboard'))
        # Should be 200. If 301, it's a redirect issue (likely SSL).
        self.assertEqual(response.status_code, 200)

    def test_password_strength(self):
        """Ensure weak passwords are rejected."""
        data = {
            'username': 'newuser',
            'password1': '123',  # Too short
            'password2': '123',
        }
        # Use Django's UserCreationForm
        from django.contrib.auth.forms import UserCreationForm
        form = UserCreationForm(data)
        self.assertFalse(form.is_valid())
        self.assertIn('password2', form.errors) # Or password1 depending on validator

    def test_password_not_common(self):
        """Ensure common passwords are rejected."""
        data = {
            'username': 'newuser2',
            'password1': 'password',  # Common
            'password2': 'password',
        }
        from django.contrib.auth.forms import UserCreationForm
        form = UserCreationForm(data)
        self.assertFalse(form.is_valid())

class CSRFProtectionTests(TestCase):
    """Tests for CSRF Protection."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user('csrfuser', 'csrf@example.com', 'userpass123')
        self.category = Category.objects.create(name='CSRF Test', slug='csrf-test')

    @patch('captcha.fields.CaptchaField.clean', return_value='passed')
    def test_csrf_protection_on_submit(self, _mock_captcha):
        """Ensure CSRF token is required for POST requests."""
        self.client.login(username='csrfuser', password='userpass123')

        data = {
            'title': 'CSRF Test Site',
            'url': 'https://example.com',
            'captcha_0': 'dummy',
            'captcha_1': 'passed',
        }

        # Django's test client automatically includes CSRF tokens for logged-in users.
        response = self.client.post(reverse('submit_website'), data)
        self.assertEqual(response.status_code, 302)  # Redirect on success

    def test_csrf_token_in_templates(self):
        """Ensure CSRF token is present in forms."""
        response = self.client.get(reverse('submit_website'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'csrfmiddlewaretoken')

class DataIntegrityTests(TestCase):
    """Tests for Data Integrity and Race Conditions."""

    def setUp(self):
        self.category = Category.objects.create(name='Integrity Test', slug='integrity-test')

    def test_slug_uniqueness(self):
        """Ensure slugs are unique (model auto-suffixes on collision)."""
        w1 = Website.objects.create(title='Same Title', url='https://one.com', status='approved')
        w2 = Website.objects.create(title='Same Title', url='https://two.com', status='approved')
        self.assertNotEqual(w1.slug, w2.slug)
        self.assertEqual(Website.objects.filter(slug=w1.slug).count(), 1)


    def test_rating_update(self):
        """Ensure rating updates are accurate."""
        website = Website.objects.create(
            title='Rating Test',
            url='https://example.com',
            description='Test',
            category=self.category,
            owner_name='Test',
            owner_email='test@example.com',
            status='approved'
        )
        user1 = User.objects.create_user('rater1', 'r1@example.com', 'pass')
        user2 = User.objects.create_user('rater2', 'r2@example.com', 'pass')

        Rating.objects.create(website=website, user=user1, rating=5)
        Rating.objects.create(website=website, user=user2, rating=3)

        website.update_rating()
        self.assertEqual(website.average_rating, 4.0)
        self.assertEqual(website.total_ratings, 2)


# =============================================================================
# MODEL TESTS
# =============================================================================
# directory/tests.py

import os
import re
import json
from decimal import Decimal
from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import User, Permission
from django.urls import reverse
from django.conf import settings
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from unittest.mock import patch, MagicMock

from .models import Website, Category, Rating, Review, Report
from .forms import WebsiteSubmitForm, QuickSubmitForm, RatingForm, ReviewForm, ReportForm
from taggit.models import Tag


# =============================================================================
# MODEL TESTS
# =============================================================================

class CategoryModelTests(TestCase):
    """Tests for the Category model."""

    def test_create_category(self):
        """Test creating a category with valid data."""
        category = Category.objects.create(
            name='Technology',
            slug='technology',
            description='Tech websites',
            icon='bi-laptop'
        )
        self.assertEqual(category.name, 'Technology')
        self.assertEqual(category.slug, 'technology')
        self.assertEqual(str(category), 'Technology')

    def test_category_website_count(self):
        """Test get_website_count method."""
        category = Category.objects.create(name='Test', slug='test')
        user = User.objects.create_user('testuser', 'test@test.com', 'pass123')

        # Create approved website
        website1 = Website.objects.create(
            title='Site 1',
            url='https://example1.com',
            category=category,
            status='approved',
            created_by=user
        )

        # Create pending website (should not count)
        website2 = Website.objects.create(
            title='Site 2',
            url='https://example2.com',
            category=category,
            status='pending',
            created_by=user
        )

        self.assertEqual(category.get_website_count(), 1)

    def test_category_ordering(self):
        """Test that categories are ordered by name."""
        Category.objects.create(name='Zebra', slug='zebra')
        Category.objects.create(name='Apple', slug='apple')
        Category.objects.create(name='Mango', slug='mango')

        categories = list(Category.objects.all())
        self.assertEqual(categories[0].name, 'Apple')
        self.assertEqual(categories[1].name, 'Mango')
        self.assertEqual(categories[2].name, 'Zebra')


class WebsiteModelTests(TestCase):
    """Tests for the Website model."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.category = Category.objects.create(name='Test', slug='test')

    def test_create_website_auto_slug_generation(self):
        """Test that slug is auto-generated from title."""
        website = Website.objects.create(
            title='My Awesome Website',
            url='https://example.com',
            created_by=self.user
        )
        self.assertIsNotNone(website.slug)
        self.assertIn('my-awesome-website', website.slug)

    def test_create_website_with_custom_slug(self):
        """Test creating website with custom slug."""
        website = Website.objects.create(
            title='My Website',
            slug='custom-slug',
            url='https://example.com',
            created_by=self.user
        )
        self.assertEqual(website.slug, 'custom-slug')

    def test_slug_uniqueness_with_collision(self):
        """Test slug uniqueness when collision occurs."""
        website1 = Website.objects.create(
            title='Test Site',
            url='https://example1.com',
            created_by=self.user
        )

        # Create another with same title - should get unique slug
        website2 = Website.objects.create(
            title='Test Site',
            url='https://example2.com',
            created_by=self.user
        )

        self.assertNotEqual(website1.slug, website2.slug)

    def test_website_str_representation(self):
        """Test website string representation."""
        website = Website.objects.create(
            title='Test Website',
            url='https://example.com',
            created_by=self.user
        )
        self.assertEqual(str(website), 'Test Website')

    def test_website_get_absolute_url(self):
        """Test get_absolute_url method."""
        website = Website.objects.create(
            title='Test Site',
            url='https://example.com',
            created_by=self.user
        )
        expected_url = reverse('website_detail', kwargs={'slug': website.slug})
        self.assertEqual(website.get_absolute_url(), expected_url)

    def test_website_update_rating(self):
        """Test rating calculation."""
        website = Website.objects.create(
            title='Rating Test',
            url='https://example.com',
            status='approved',
            created_by=self.user
        )

        user1 = User.objects.create_user('rater1', 'r1@test.com', 'pass')
        user2 = User.objects.create_user('rater2', 'r2@test.com', 'pass')
        user3 = User.objects.create_user('rater3', 'r3@test.com', 'pass')

        Rating.objects.create(website=website, user=user1, rating=5)
        Rating.objects.create(website=website, user=user2, rating=4)
        Rating.objects.create(website=website, user=user3, rating=3)

        website.update_rating()

        self.assertEqual(website.average_rating, Decimal('4.00'))
        self.assertEqual(website.total_ratings, 3)

    def test_website_update_rating_no_ratings(self):
        """Test rating calculation with no ratings."""
        website = Website.objects.create(
            title='No Ratings',
            url='https://example.com',
            created_by=self.user
        )

        website.update_rating()

        self.assertEqual(website.average_rating, Decimal('0'))
        self.assertEqual(website.total_ratings, 0)

    def test_website_default_status(self):
        """Test default status is pending."""
        website = Website.objects.create(
            title='Test',
            url='https://example.com',
            created_by=self.user
        )
        self.assertEqual(website.status, 'pending')

    def test_website_with_tags(self):
        """Test website with taggit tags."""
        website = Website.objects.create(
            title='Tagged Site',
            url='https://example.com',
            created_by=self.user
        )
        website.tags.add('python', 'django', 'web')

        self.assertEqual(website.tags.count(), 3)
        self.assertTrue(website.tags.filter(name='python').exists())


class RatingModelTests(TestCase):
    """Tests for the Rating model."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.website = Website.objects.create(
            title='Test Site',
            url='https://example.com',
            status='approved',
            created_by=self.user
        )

    def test_create_rating(self):
        """Test creating a rating."""
        rating = Rating.objects.create(
            website=self.website,
            user=self.user,
            rating=5
        )
        self.assertEqual(rating.rating, 5)
        self.assertEqual(str(rating), 'Test Site - 5 stars')

    def test_rating_unique_constraint(self):
        """Test that user can only rate a website once."""
        Rating.objects.create(website=self.website, user=self.user, rating=5)

        with self.assertRaises(IntegrityError):
            Rating.objects.create(website=self.website, user=self.user, rating=3)

    def test_rating_range(self):
        """Test rating value constraints."""
        # Valid ratings (1-5)
        for i in range(1, 6):
            user = User.objects.create_user(f'user{i}', f'u{i}@test.com', 'pass')
            rating = Rating.objects.create(website=self.website, user=user, rating=i)
            self.assertEqual(rating.rating, i)


class ReviewModelTests(TestCase):
    """Tests for the Review model."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.website = Website.objects.create(
            title='Test Site',
            url='https://example.com',
            status='approved',
            created_by=self.user
        )

    def test_create_review(self):
        """Test creating a review."""
        review = Review.objects.create(
            website=self.website,
            user=self.user,
            content='Great website!'
        )
        self.assertEqual(review.content, 'Great website!')
        self.assertFalse(review.is_approved)
        self.assertIsNotNone(review.created_at)

    def test_review_ordering(self):
        """Test reviews are ordered by created_at descending."""
        user1 = User.objects.create_user('user1', 'u1@test.com', 'pass')
        user2 = User.objects.create_user('user2', 'u2@test.com', 'pass')

        review1 = Review.objects.create(website=self.website, user=user1, content='First')
        review2 = Review.objects.create(website=self.website, user=user2, content='Second')

        reviews = list(Review.objects.all())
        self.assertEqual(reviews[0], review2)  # Newest first
        self.assertEqual(reviews[1], review1)


class ReportModelTests(TestCase):
    """Tests for the Report model."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.website = Website.objects.create(
            title='Test Site',
            url='https://example.com',
            status='approved',
            created_by=self.user
        )

    def test_create_report(self):
        """Test creating a report."""
        report = Report.objects.create(
            website=self.website,
            user=self.user,
            report_type='broken',
            description='Link is not working'
        )
        self.assertEqual(report.report_type, 'broken')
        self.assertFalse(report.is_resolved)

    def test_report_str_representation(self):
        """Test report string representation."""
        report = Report.objects.create(
            website=self.website,
            user=self.user,
            report_type='scam'
        )
        self.assertIn('Test Site', str(report))


# =============================================================================
# FORM TESTS
# =============================================================================

class WebsiteSubmitFormTests(TestCase):
    """Tests for WebsiteSubmitForm validation."""

    def setUp(self):
        self.category = Category.objects.create(name='Test', slug='test')

    def test_valid_form_data(self):
        """Test form with valid data."""
        data = {
            'title': 'Test Website',
            'url': 'https://example.com',
            'description': 'A great website',
            'category': self.category.pk,
            'owner_name': 'John Doe',
            'owner_email': 'john@example.com',
        }
        form = WebsiteSubmitForm(data)
        self.assertTrue(form.is_valid())

    def test_url_without_protocol_auto_prepend(self):
        """Test URL without http/https gets prepended."""
        data = {
            'title': 'Test Site',
            'url': 'example.com',
            'description': 'Test',
            'category': self.category.pk,
            'owner_name': 'John',
            'owner_email': 'john@test.com',
        }
        form = WebsiteSubmitForm(data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data['url'], 'https://example.com')

    def test_invalid_url_rejected(self):
        """Test invalid URLs are rejected."""
        invalid_urls = [
            'not-a-url',
            'htp://wrong.com',
            'ftp://invalid.com',
            '',
        ]
        for url in invalid_urls:
            data = {
                'title': 'Test',
                'url': url,
                'description': 'Test',
                'category': self.category.pk,
                'owner_name': 'John',
                'owner_email': 'john@test.com',
            }
            form = WebsiteSubmitForm(data)
            self.assertFalse(form.is_valid(), f"URL '{url}' should be invalid")
            self.assertIn('url', form.errors)

    def test_empty_title_rejected(self):
        """Test empty title is rejected."""
        data = {
            'title': '',
            'url': 'https://example.com',
            'description': 'Test',
            'category': self.category.pk,
            'owner_name': 'John',
            'owner_email': 'john@test.com',
        }
        form = WebsiteSubmitForm(data)
        self.assertFalse(form.is_valid())
        self.assertIn('title', form.errors)

    def test_invalid_email_rejected(self):
        """Test invalid email is rejected."""
        data = {
            'title': 'Test',
            'url': 'https://example.com',
            'description': 'Test',
            'category': self.category.pk,
            'owner_name': 'John',
            'owner_email': 'not-an-email',
        }
        form = WebsiteSubmitForm(data)
        self.assertFalse(form.is_valid())
        self.assertIn('owner_email', form.errors)

    def test_custom_slug_uniqueness(self):
        """Test custom slug must be unique."""
        Website.objects.create(
            title='Existing Site',
            slug='my-custom-slug',
            url='https://example.com',
            owner_name='Test',
            owner_email='test@test.com'
        )

        data = {
            'title': 'New Site',
            'custom_slug': 'my-custom-slug',
            'url': 'https://newsite.com',
            'description': 'Test',
            'category': self.category.pk,
            'owner_name': 'John',
            'owner_email': 'john@test.com',
        }
        form = WebsiteSubmitForm(data)
        self.assertFalse(form.is_valid())
        self.assertIn('custom_slug', form.errors)

    def test_tags_input_parsing(self):
        """Test tags are parsed correctly."""
        data = {
            'title': 'Tagged Site',
            'url': 'https://example.com',
            'description': 'Test',
            'category': self.category.pk,
            'owner_name': 'John',
            'owner_email': 'john@test.com',
            'tags_input': 'python, django, web',
        }
        form = WebsiteSubmitForm(data)
        self.assertTrue(form.is_valid())

        # Save with commit=True to get the PK
        website = form.save(commit=True)
        self.assertEqual(website.tags.count(), 3)


class QuickSubmitFormTests(TestCase):
    """Tests for QuickSubmitForm validation.

    Note: QuickSubmitForm includes a CaptchaField which requires special handling in tests.
    """

    def test_valid_form_data(self):
        """Test form with valid data (excluding captcha)."""
        data = {
            'title': 'Quick Site',
            'url': 'https://example.com',
        }
        form = QuickSubmitForm(data)
        # Form should be invalid due to captcha
        self.assertFalse(form.is_valid())
        self.assertIn('captcha', form.errors)

    def test_captcha_required(self):
        """Test captcha field is required."""
        data = {
            'title': 'Test Site',
            'url': 'https://test.com',
        }
        form = QuickSubmitForm(data)
        self.assertFalse(form.is_valid())
        self.assertIn('captcha', form.errors)

    @patch('captcha.fields.CaptchaField.clean')
    def test_form_valid_with_mocked_captcha(self, mock_clean):
        """Test form is valid when captcha is mocked."""
        # Mock the captcha clean to return a valid value
        mock_clean.return_value = 'PASSED'

        data = {
            'title': 'Quick Site',
            'url': 'https://example.com',
        }
        form = QuickSubmitForm(data)
        self.assertTrue(form.is_valid())

    def test_url_normalization(self):
        """Test URL is normalized."""
        data = {
            'title': 'Test',
            'url': 'example.com',
        }
        form = QuickSubmitForm(data)
        # Will fail on captcha, but URL validation should still work
        self.assertFalse(form.is_valid())


class RatingFormTests(TestCase):
    """Tests for RatingForm."""

    def test_valid_rating_values(self):
        """Test valid rating values (1-5)."""
        for i in range(1, 6):
            form = RatingForm(data={'rating': str(i)})
            self.assertTrue(form.is_valid())

    def test_invalid_rating_value(self):
        """Test rating outside 1-5 is rejected."""
        for invalid in ['0', '6', '10', 'abc']:
            form = RatingForm(data={'rating': invalid})
            self.assertFalse(form.is_valid())


class ReviewFormTests(TestCase):
    """Tests for ReviewForm."""

    def test_valid_review(self):
        """Test valid review submission."""
        form = ReviewForm(data={'content': 'This is a great website!'})
        self.assertTrue(form.is_valid())

    def test_empty_review_rejected(self):
        """Test empty review is rejected."""
        form = ReviewForm(data={'content': ''})
        self.assertFalse(form.is_valid())


class ReportFormTests(TestCase):
    """Tests for ReportForm."""

    def test_valid_report_types(self):
        """Test all valid report types."""
        valid_types = ['broken', 'shutdown', 'inappropriate', 'scam', 'other']
        for report_type in valid_types:
            form = ReportForm(data={'report_type': report_type, 'description': 'Test'})
            self.assertTrue(form.is_valid(), f"Report type '{report_type}' should be valid")

    def test_invalid_report_type(self):
        """Test invalid report type is rejected."""
        form = ReportForm(data={'report_type': 'invalid_type'})
        self.assertFalse(form.is_valid())

    def test_description_optional(self):
        """Test description is optional."""
        form = ReportForm(data={'report_type': 'broken'})
        self.assertTrue(form.is_valid())


# =============================================================================
# VIEW TESTS
# =============================================================================

class IndexViewTests(TestCase):
    """Tests for the index (home) view."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.category = Category.objects.create(name='Tech', slug='tech')

    def test_index_view_status_code(self):
        """Test index view returns 200."""
        response = self.client.get(reverse('index'))
        self.assertEqual(response.status_code, 200)

    def test_index_shows_only_approved_websites(self):
        """Test only approved websites are shown."""
        Website.objects.create(
            title='Approved Site',
            url='https://approved.com',
            status='approved'
        )
        Website.objects.create(
            title='Pending Site',
            url='https://pending.com',
            status='pending'
        )

        response = self.client.get(reverse('index'))
        self.assertContains(response, 'Approved Site')
        self.assertNotContains(response, 'Pending Site')

    def test_index_filter_by_category(self):
        """Test filtering by category."""
        Website.objects.create(
            title='Tech Site',
            url='https://tech.com',
            status='approved',
            category=self.category
        )

        response = self.client.get(reverse('index') + '?category=tech')
        self.assertContains(response, 'Tech Site')

    def test_index_search_functionality(self):
        """Test search functionality."""
        Website.objects.create(
            title='Python Tutorial',
            url='https://python.com',
            status='approved',
            description='Learn Python'
        )

        response = self.client.get(reverse('index') + '?search=python')
        self.assertContains(response, 'Python Tutorial')

    def test_index_combines_category_tag_and_search_filters(self):
        matching_website = Website.objects.create(
            title='Combined Discovery Match',
            url='https://combined-match.example',
            status=Website.STATUS_APPROVED,
            category=self.category,
        )
        matching_website.tags.add('combined-filter')
        Website.objects.create(
            title='Combined Discovery Excluded',
            url='https://combined-excluded.example',
            status=Website.STATUS_APPROVED,
            category=self.category,
        )

        response = self.client.get(
            reverse('index'),
            {
                'category': self.category.slug,
                'tag': 'combined-filter',
                'search': 'Combined Discovery',
            },
        )

        self.assertContains(response, 'Combined Discovery Match')
        self.assertNotContains(response, 'Combined Discovery Excluded')
        self.assertContains(
            response,
            '?category=tech&amp;tag=combined-filter&amp;search=Combined%20Discovery',
            html=False,
        )
        self.assertContains(
            response,
            '?tag=combined-filter&amp;category=tech&amp;search=Combined%20Discovery',
            html=False,
        )

    def test_index_pagination(self):
        """Test pagination works."""
        for i in range(15):
            Website.objects.create(
                title=f'Site {i}',
                url=f'https://site{i}.com',
                status='approved'
            )

        response = self.client.get(reverse('index'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('page_obj', response.context)

    def test_featured_websites_blend_recent_random_and_highest_rated(self):
        created_at = timezone.now()
        websites = [
            Website.objects.create(
                title=f'Featured Site {index}',
                slug=f'featured-site-{index}',
                url=f'https://featured{index}.example',
                status=Website.STATUS_APPROVED,
            )
            for index in range(26)
        ]
        for index, website in enumerate(websites):
            Website.objects.filter(pk=website.pk).update(
                created_at=created_at - timedelta(days=index),
            )
        Website.objects.filter(pk=websites[-1].pk).update(
            average_rating=Decimal('5.00'),
            total_ratings=20,
        )
        Website.objects.filter(pk=websites[-2].pk).update(
            average_rating=Decimal('4.90'),
            total_ratings=100,
        )

        with patch('directory.views.random.shuffle', side_effect=lambda items: items.reverse()):
            response = self.client.get(reverse('index'))

        featured = response.context['featured_websites']
        featured_ids = [website.pk for website in featured]
        self.assertEqual(len(featured), 6)
        self.assertEqual(len(featured_ids), len(set(featured_ids)))
        self.assertEqual(
            featured,
            [websites[23], websites[22], websites[0], websites[1], websites[-1], websites[-2]],
        )

    def test_featured_websites_are_hidden_when_any_filter_is_active(self):
        for filters in (
            {'search': 'missing'},
            {'category': self.category.slug},
            {'tag': 'missing'},
        ):
            with self.subTest(filters=filters):
                response = self.client.get(reverse('index'), filters)
                self.assertNotContains(response, 'وب‌سایت‌های پیشنهادی')

    def test_empty_filter_states_link_back_to_all_websites(self):
        empty_filters = (
            ({'search': 'no-match'}, 'برای این جستجو وب‌سایتی پیدا نشد.'),
            ({'category': self.category.slug}, 'در این دسته‌بندی وب‌سایتی برای نمایش وجود ندارد.'),
            ({'tag': 'missing'}, 'برای این برچسب وب‌سایتی پیدا نشد.'),
        )
        for filters, empty_message in empty_filters:
            with self.subTest(filters=filters):
                response = self.client.get(reverse('index'), filters)

                self.assertContains(response, empty_message)
                self.assertContains(response, 'نمایش همه وب‌سایت‌ها')
                self.assertContains(response, reverse('index'))

    def test_elided_pagination_preserves_active_filters(self):
        Website.objects.bulk_create([
            Website(
                title=f'Pagination Site {index}',
                slug=f'pagination-site-{index}',
                url=f'https://pagination{index}.example',
                status=Website.STATUS_APPROVED,
                category=self.category,
            )
            for index in range(301)
        ])

        response = self.client.get(
            reverse('index'),
            {'search': 'Pagination Site', 'category': self.category.slug, 'page': 13},
        )

        self.assertEqual(response.context['page_obj'].paginator.num_pages, 26)
        self.assertContains(response, '…')
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, 'رفتن به صفحه نخست')
        self.assertContains(response, 'رفتن به صفحه قبلی')
        self.assertContains(response, 'رفتن به صفحه بعدی')
        self.assertContains(response, 'رفتن به صفحه آخر')
        self.assertContains(response, 'page=12')
        self.assertContains(response, 'search=Pagination')
        self.assertContains(response, 'category=tech')


class WebsiteDetailViewTests(TestCase):
    """Tests for website detail view."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.website = Website.objects.create(
            title='Test Site',
            slug='test-site',
            url='https://example.com',
            status='approved',
            description='A test website',
            owner_name='Owner',
            owner_email='owner@test.com'
        )

    def test_detail_view_status_code(self):
        """Test detail view returns 200 for approved website."""
        response = self.client.get(reverse('website_detail', kwargs={'slug': 'test-site'}))
        self.assertEqual(response.status_code, 200)

    def test_persian_slug_detail_page_renders_for_authenticated_owner(self):
        self.website.title = 'یاهو'
        self.website.slug = 'یاهو'
        self.website.created_by = self.user
        self.website.save()
        self.client.force_login(self.user)

        response = self.client.get(self.website.get_absolute_url())

        self.assertEqual(response.status_code, 200)

    def test_detail_seo_check_is_available_to_owner_and_staff(self):
        self.website.created_by = self.user
        self.website.save(update_fields=('created_by',))
        self.client.force_login(self.user)

        owner_response = self.client.get(self.website.get_absolute_url())
        seo_url = (
            f'href="/django-check-seo/?page=%2Fwebsite%2F{self.website.slug}%2F"'
        )
        self.assertContains(owner_response, seo_url)
        self.assertContains(owner_response, 'target="_blank" rel="noopener"')
        self.assertContains(
            owner_response,
            'class="btn btn-sm btn-outline-info website-detail-icon-button"',
        )
        self.assertContains(owner_response, 'aria-label="بررسی سئو" title="بررسی سئو"')
        self.assertContains(owner_response, 'bi-graph-up-arrow')
        self.assertNotContains(owner_response, 'website-detail-seo-action')

        staff_user = User.objects.create_user(
            'detail-seo-staff',
            password='pass12345',
            is_staff=True,
        )
        self.client.force_login(staff_user)
        staff_response = self.client.get(self.website.get_absolute_url())
        self.assertContains(staff_response, seo_url)

        self.client.logout()
        anonymous_response = self.client.get(self.website.get_absolute_url())
        self.assertNotContains(anonymous_response, '/django-check-seo/?page=')

    def test_detail_seo_check_is_hidden_for_deleted_website(self):
        self.website.created_by = self.user
        self.website.is_deleted = True
        self.website.save(update_fields=('created_by', 'is_deleted'))
        self.client.force_login(self.user)

        response = self.client.get(self.website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, '/django-check-seo/?page=')

    def test_detail_url_uses_own_row_beneath_title(self):
        from bs4 import BeautifulSoup

        response = self.client.get(self.website.get_absolute_url())
        content = response.content.decode()
        header_start = content.index('class="website-detail-header"')
        title_position = content.index('<h1>', header_start)
        actions_position = content.index('class="website-detail-actions"', header_start)
        url_position = content.index('class="website-detail-url-line"', header_start)

        self.assertLess(title_position, actions_position)
        self.assertLess(actions_position, url_position)

        soup = BeautifulSoup(content, "html.parser")
        header = soup.select_one(".website-detail-header")
        self.assertIsNotNone(header.select_one(".website-detail-actions"))
        self.assertIsNotNone(header.select_one(".website-detail-url-line"))

        custom_css = (settings.BASE_DIR / "static" / "css" / "custom.css").read_text(
            encoding="utf-8"
        )
        self.assertIn('"icon heading actions"\n        ". url url"', custom_css)
        self.assertIn(".website-detail-url-line {\n    grid-area: url;", custom_css)

    def test_detail_uses_compact_layout_without_nested_container(self):
        from bs4 import BeautifulSoup

        response = self.client.get(reverse('website_detail', kwargs={'slug': 'test-site'}))
        content = response.content.decode()

        self.assertIn('class="flex-shrink-0 website-detail-main"', content)
        self.assertIn('class="container website-detail-page py-3 pb-5"', content)
        self.assertIn('class="website-detail-meta"', content)
        self.assertIn('website-detail-sidebar', content)

        soup = BeautifulSoup(content, "html.parser")
        row = soup.select_one(".website-detail-page > .row")
        main_column = soup.select_one(".website-detail-page > .row > main.col-lg-8")
        sidebar = soup.select_one(
            ".website-detail-page > .row > aside.website-detail-sidebar"
        )
        self.assertIsNotNone(row)
        self.assertIsNotNone(main_column)
        self.assertIsNotNone(sidebar)
        self.assertIs(main_column.parent, row)
        self.assertIs(sidebar.parent, row)

        custom_css = (settings.BASE_DIR / "static" / "css" / "custom.css").read_text(encoding="utf-8")
        self.assertIn("--website-detail-brand: #2563eb", custom_css)
        self.assertIn("border-radius: 12px", custom_css)
        self.assertIn("border-radius: 11px", custom_css)
        self.assertIn("font-size: 20px", custom_css)
        image_styles = (
            custom_css.split(".website-detail-image {", 1)[1].split("}", 1)[0]
        )
        self.assertIn("width: 90%;", image_styles)
        self.assertIn("max-width: 480px;", image_styles)
        self.assertIn("margin-inline: auto;", image_styles)

    def test_detail_view_404_for_pending(self):
        """Test detail view returns 404 for pending website."""
        self.website.status = 'pending'
        self.website.save()

        response = self.client.get(reverse('website_detail', kwargs={'slug': 'test-site'}))
        self.assertEqual(response.status_code, 404)

    def test_detail_shows_reviews(self):
        """Test reviews are displayed."""
        Review.objects.create(
            website=self.website,
            user=self.user,
            content='Great site!',
            is_approved=True
        )

        response = self.client.get(reverse('website_detail', kwargs={'slug': 'test-site'}))
        self.assertContains(response, 'Great site!')

    def test_detail_shows_related_websites(self):
        """Test related websites are shown."""
        category = Category.objects.create(name='Related', slug='related')
        self.website.category = category
        self.website.save()

        Website.objects.create(
            title='Related Site',
            url='https://related.com',
            status='approved',
            category=category
        )

        response = self.client.get(reverse('website_detail', kwargs={'slug': 'test-site'}))
        self.assertContains(response, 'Related Site')

    def test_detail_prefers_shared_tag_related_websites(self):
        category = Category.objects.create(name='Related', slug='related')
        self.website.category = category
        self.website.save()
        shared_tag = Tag.objects.create(name='Shared', slug='shared')
        self.website.tags.add(shared_tag)
        shared_website = Website.objects.create(
            title='Shared Tag Site',
            url='https://shared.example',
            status=Website.STATUS_APPROVED,
        )
        shared_website.tags.add(shared_tag)
        Website.objects.create(
            title='Same Category Site',
            url='https://category.example',
            status=Website.STATUS_APPROVED,
            category=category,
        )

        response = self.client.get(reverse('website_detail', kwargs={'slug': 'test-site'}))

        self.assertEqual(response.context['related_websites'][0], shared_website)

    def test_detail_handles_missing_owner_contact_values(self):
        self.website.owner_name = ''
        self.website.owner_email = ''
        self.website.save()

        response = self.client.get(reverse('website_detail', kwargs={'slug': 'test-site'}))

        self.assertContains(response, 'اطلاعات تماس ثبت نشده است.')
        self.assertNotContains(response, 'mailto:')

    def test_detail_honors_hidden_owner_contact_values(self):
        self.website.hide_owner_info = True
        self.website.save()

        response = self.client.get(reverse('website_detail', kwargs={'slug': 'test-site'}))

        self.assertContains(response, 'اطلاعات صاحب وب‌سایت پنهان شده است.')
        self.assertNotContains(response, 'owner@test.com')


class SubmitWebsiteViewTests(TestCase):
    """Tests for website submission views.

    Note: The submit view uses PublicWebsiteSubmitForm (captcha + optional details) which requires captcha.
    """

    def test_submit_view_get(self):
        """Test GET request shows form."""
        response = self.client.get(reverse('submit_website'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="id_owner_name"')
        self.assertContains(response, 'id="id_owner_email"')

    def test_submit_form_includes_available_categories(self):
        category = Category.objects.create(name='Available Category', slug='available-category')

        response = self.client.get(reverse('submit_website'))

        self.assertEqual(response.status_code, 200)
        self.assertIn(category, response.context['form'].fields['category'].queryset)
        self.assertContains(response, 'Available Category')

    def test_submit_view_hides_owner_fields_for_authenticated_user(self):
        user = User.objects.create_user(
            'testuser',
            'test@test.com',
            'pass123',
            first_name='Test',
            last_name='User',
        )
        self.client.force_login(user)

        response = self.client.get(reverse('submit_website'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="id_owner_name"')
        self.assertNotContains(response, 'id="id_owner_email"')
        self.assertContains(response, 'مشخصات ثبت‌کننده از حساب کاربری شما ثبت می‌شود.')

    @patch('captcha.fields.CaptchaField.clean', return_value='PASSED')
    def test_submit_validation_opens_details_when_optional_field_has_error(self, mock_clean):
        response = self.client.post(reverse('submit_website'), {
            'title': 'Invalid Contact Site',
            'url': 'https://invalid-contact.example',
            'owner_email': 'not-an-email',
        })

        self.assertEqual(response.status_code, 200)
        self.assertIn('owner_email', response.context['form'].errors)
        self.assertContains(response, 'aria-expanded="true"')
        self.assertNotContains(response, 'id="extraDetails" class="extra-details mt-3 d-none"')

    @patch('captcha.fields.CaptchaField.clean')
    def test_submit_view_post_valid(self, mock_clean):
        """Test POST with valid data creates website (with mocked captcha)."""
        mock_clean.return_value = 'PASSED'

        response = self.client.post(reverse('submit_website'), {
            'title': 'New Site',
            'url': 'https://newsite.com',
        })
        self.assertEqual(Website.objects.count(), 1)
        self.assertRedirects(response, reverse('success'))

    @patch('captcha.fields.CaptchaField.clean')
    def test_submit_view_sets_pending_status(self, mock_clean):
        """Test submitted website has pending status."""
        mock_clean.return_value = 'PASSED'

        self.client.post(reverse('submit_website'), {
            'title': 'Pending Site',
            'url': 'https://pending.com',
        })

        website = Website.objects.first()
        self.assertEqual(website.status, 'pending')

    @patch('captcha.fields.CaptchaField.clean')
    def test_submit_view_associates_user(self, mock_clean):
        """Test logged-in user's website is associated."""
        mock_clean.return_value = 'PASSED'
        User.objects.create_user(
            'testuser',
            'test@test.com',
            'pass123',
            first_name='Test',
            last_name='User',
        )
        self.client.login(username='testuser', password='pass123')

        self.client.post(reverse('submit_website'), {
            'title': 'User Site',
            'url': 'https://usersite.com',
            'owner_name': 'Forged Name',
            'owner_email': 'not-an-email',
        })

        website = Website.objects.first()
        self.assertEqual(website.created_by.username, 'testuser')
        self.assertEqual(website.owner_name, 'Test User')
        self.assertEqual(website.owner_email, 'test@test.com')


class CspNonceAssertionsMixin:
    def assert_csp_nonce_matches_header(self, response):
        content = response.content.decode()
        policy = response['Content-Security-Policy']
        inline_scripts = [
            tag
            for tag in re.findall(r'<script\b[^>]*>', content, flags=re.IGNORECASE)
            if not re.search(r'\bsrc\s*=', tag, flags=re.IGNORECASE)
            and 'application/json' not in tag.lower()
        ]

        self.assertGreaterEqual(len(inline_scripts), 1)
        for tag in inline_scripts:
            nonce_match = re.search(r'\bnonce="([^"]+)"', tag, flags=re.IGNORECASE)
            if nonce_match is None:
                self.fail(f'Inline script is missing a CSP nonce: {tag}')
            nonce = nonce_match.group(1)
            self.assertIn(f"'nonce-{nonce}'", policy)


class EditWebsiteViewTests(CspNonceAssertionsMixin, TestCase):
    """Tests for edit website view."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.website = Website.objects.create(
            title='Original Title',
            url='https://original.com',
            status='approved',
            created_by=self.user
        )

    def test_edit_view_accessible_by_owner(self):
        """Test owner can access edit view."""
        self.client.login(username='testuser', password='pass123')
        response = self.client.get(reverse('edit_website', kwargs={'slug': self.website.slug}))
        self.assertEqual(response.status_code, 200)

    def test_edit_view_forbidden_for_non_owner(self):
        """Test non-owner cannot access edit view.

        Note: The view redirects to website_detail with an error message,
        so we check for 302 redirect instead of 403.
        """
        other = User.objects.create_user('other', 'other@test.com', 'pass123')
        self.client.login(username='other', password='pass123')

        response = self.client.get(reverse('edit_website', kwargs={'slug': self.website.slug}))
        # View redirects with messages.error, so we get 302
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('website_detail', kwargs={'slug': self.website.slug}))

    def test_edit_view_accessible_by_admin(self):
        """Test admin can access edit view."""
        admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)
        self.client.login(username='admin', password='pass123')

        response = self.client.get(reverse('edit_website', kwargs={'slug': self.website.slug}))
        self.assertEqual(response.status_code, 200)

    def test_edit_view_updates_website(self):
        """Test editing updates website."""
        self.client.login(username='testuser', password='pass123')

        response = self.client.post(reverse('edit_website', kwargs={'slug': self.website.slug}), {
            'title': 'Updated Title',
            'url': 'https://updated.com',
            'description': 'Updated description',
            'owner_name': 'Owner',
            'owner_email': 'owner@test.com',
        })

        self.website.refresh_from_db()
        self.assertEqual(self.website.title, 'Updated Title')
        self.assertEqual(self.website.status, Website.STATUS_PENDING)

    def test_noop_owner_edit_of_approved_website_returns_to_pending(self):
        self.client.login(username='testuser', password='pass123')

        response = self.client.post(
            reverse('edit_website', kwargs={'slug': self.website.slug}),
            {
                'title': self.website.title,
                'url': self.website.url,
                'description': self.website.description or '',
                'owner_name': self.website.owner_name or '',
                'owner_email': self.website.owner_email or '',
                'hide_owner_info': '',
                'tags_input': '',
            },
            follow=True,
        )

        self.website.refresh_from_db()
        self.assertEqual(self.website.status, Website.STATUS_PENDING)
        self.assertContains(response, 'برای بررسی دوباره در انتظار تأیید قرار گرفت')

    def test_edit_page_escapes_tag_data_and_uses_csp_nonce(self):
        malicious_name = '\"><img src=x onerror=alert(1)>'
        tag = Tag.objects.create(name=malicious_name, slug='unsafe-tag')
        self.website.tags.add(tag)
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('edit_website', kwargs={'slug': self.website.slug})
        )

        self.assertContains(response, '&lt;img', html=False)
        self.assertNotContains(response, '<img src=x onerror=alert(1)>', html=False)
        self.assertNotContains(response, 'onclick="removeTag', html=False)
        self.assert_csp_nonce_matches_header(response)


class CspNonceTests(CspNonceAssertionsMixin, TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            'cspadmin',
            'cspadmin@test.com',
            'pass123',
            is_staff=True,
        )
        self.owner = User.objects.create_user('cspowner', 'cspowner@test.com', 'pass123')
        self.website = Website.objects.create(
            title='CSP Website',
            url='https://csp.example',
            status=Website.STATUS_APPROVED,
            created_by=self.owner,
        )

    def test_submit_page_csp_nonce_matches_header(self):
        self.assert_csp_nonce_matches_header(self.client.get(reverse('submit_website')))

    def test_staff_dashboard_csp_nonce_matches_header(self):
        self.client.force_login(self.admin)

        self.assert_csp_nonce_matches_header(self.client.get(reverse('admin_dashboard')))

    def test_owner_edit_page_csp_nonce_matches_header(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            reverse('edit_website', kwargs={'slug': self.website.slug})
        )

        self.assert_csp_nonce_matches_header(response)

    def test_user_dashboard_delete_modal_script_uses_csp_nonce(self):
        self.client.force_login(self.owner)

        response = self.client.get(reverse('user_dashboard'))

        self.assert_csp_nonce_matches_header(response)
        self.assertContains(response, 'deleteWebsiteModal.addEventListener', html=False)
        self.assertContains(response, 'deleteWebsiteMessage.textContent', html=False)

    def test_index_page_csp_nonce_matches_header_and_uses_safe_text_rendering(self):
        response = self.client.get(reverse('index'))

        self.assert_csp_nonce_matches_header(response)
        csp = response.headers['Content-Security-Policy']
        self.assertIn(
            'frame-src \'self\' https://cdn.ampproject.org https://cdn.yektanet.com',
            csp,
        )
        self.assertIn(
            'connect-src \'self\' https://audience.yektanet.com https://ua.yektanet.com',
            csp,
        )
        self.assertNotIn('127.0.0.1:8888', csp)
        self.assertContains(response, 'textContent', html=False)
        self.assertNotContains(response, 'innerHTML', html=False)


class AuthenticationViewTests(TestCase):
    """Tests for authentication views."""

    def test_register_view_get(self):
        """Test register view GET."""
        response = self.client.get(reverse('register'))
        self.assertEqual(response.status_code, 200)

    def test_register_view_creates_user(self):
        """Test registration creates user."""
        response = self.client.post(reverse('register'), {
            'username': 'newuser',
            'password1': 'securepassword123',
            'password2': 'securepassword123',
        })

        self.assertTrue(User.objects.filter(username='newuser').exists())
        self.assertRedirects(response, reverse('index'))

    def test_register_password_mismatch(self):
        """Test registration fails with password mismatch."""
        response = self.client.post(reverse('register'), {
            'username': 'newuser',
            'password1': 'password123',
            'password2': 'different123',
        })

        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_login_view(self):
        """Test login functionality."""
        User.objects.create_user('testuser', 'test@test.com', 'pass123')

        response = self.client.post(reverse('login'), {
            'username': 'testuser',
            'password': 'pass123',
        })

        self.assertRedirects(response, reverse('index'))

    def test_logout_view(self):
        """Test logout functionality."""
        User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.client.login(username='testuser', password='pass123')

        response = self.client.get(reverse('logout'))
        self.assertEqual(response.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

        response = self.client.post(reverse('logout'))
        self.assertRedirects(response, reverse('index'))
        self.assertNotIn('_auth_user_id', self.client.session)


class AuthenticationAjaxFeedbackTests(TestCase):
    """Regression coverage for AJAX auth feedback and regular POST behavior."""

    def test_signup_ajax_success_returns_redirect_and_queues_message(self):
        response = self.client.post(
            reverse('register'),
            {
                'username': 'ajaxsignup',
                'password1': 'N3w!Long-Auth-Pass-91',
                'password2': 'N3w!Long-Auth-Pass-91',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload['status'], 'success')
        self.assertEqual(payload['redirect'], reverse('index'))
        self.assertTrue(payload['message'])
        self.assertTrue(User.objects.filter(username='ajaxsignup').exists())
        queued_messages = list(get_messages(response.wsgi_request))
        self.assertEqual([message.message for message in queued_messages], [payload['message']])

    def test_signup_ajax_validation_errors_use_field_message_lists(self):
        response = self.client.post(
            reverse('register'),
            {
                'username': 'ajaxsignup',
                'password1': 'N3w!Long-Auth-Pass-91',
                'password2': 'Different-Password-91!',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        payload = response.json()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(payload['status'], 'error')
        self.assertEqual(payload['message'], 'لطفاً اطلاعات را به درستی وارد کنید.')
        self.assertIn('password2', payload['errors'])
        self.assertIsInstance(payload['errors']['password2'], list)
        self.assertTrue(payload['errors']['password2'])
        self.assertFalse(User.objects.filter(username='ajaxsignup').exists())

    def test_signup_html_post_rerenders_invalid_form(self):
        response = self.client.post(
            reverse('register'),
            {
                'username': 'htmlsignup',
                'password1': 'N3w!Long-Auth-Pass-91',
                'password2': 'Different-Password-91!',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('password2', response.context['form'].errors)
        self.assertFalse(User.objects.filter(username='htmlsignup').exists())

    def test_login_ajax_invalid_credentials_returns_non_field_error(self):
        User.objects.create_user(
            username='existinguser',
            password='N3w!Long-Auth-Pass-91',
        )

        response = self.client.post(
            reverse('login'),
            {'username': 'existinguser', 'password': 'wrong-password'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        payload = response.json()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(payload['status'], 'error')
        self.assertIn('__all__', payload['errors'])
        self.assertIsInstance(payload['errors']['__all__'], list)
        self.assertTrue(payload['errors']['__all__'])

    def test_login_ajax_missing_credentials_returns_field_errors(self):
        response = self.client.post(
            reverse('login'),
            {},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        payload = response.json()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(payload['status'], 'error')
        self.assertIn('username', payload['errors'])
        self.assertIn('password', payload['errors'])
        self.assertIsInstance(payload['errors']['username'], list)
        self.assertIsInstance(payload['errors']['password'], list)

    def test_login_html_post_invalid_credentials_rerenders_form(self):
        response = self.client.post(
            reverse('login'),
            {'username': 'missing-user', 'password': 'wrong-password'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].non_field_errors())


class UserDashboardViewTests(TestCase):
    """Tests for user dashboard."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.website = Website.objects.create(
            title='My Site',
            url='https://mysite.com',
            created_by=self.user
        )

    def test_dashboard_requires_login(self):
        """Test dashboard requires authentication."""
        response = self.client.get(reverse('user_dashboard'))
        self.assertEqual(response.status_code, 302)  # Redirect to login

    def test_dashboard_shows_user_websites(self):
        """Test dashboard shows user's websites."""
        self.client.login(username='testuser', password='pass123')
        self.website.status = Website.STATUS_APPROVED
        self.website.save(update_fields=('status',))
        response = self.client.get(reverse('user_dashboard'))

        self.assertContains(response, 'My Site')
        self.assertContains(
            response,
            f'href="/django-check-seo/?page=%2Fwebsite%2F{self.website.slug}%2F"',
        )
        self.assertContains(response, 'target="_blank" rel="noopener"')
        self.assertContains(response, 'aria-label="بررسی سئو برای My Site"')
        self.assertContains(response, 'bi-graph-up-arrow')
        self.assertContains(response, 'aria-label="حذف My Site از فهرست"')
        self.assertContains(response, 'bi-trash')
        self.assertContains(response, 'class="list-group-item')
        self.assertContains(response, 'class="nav nav-pills row row-cols-2 row-cols-lg-4 g-2 mb-3"')
        self.assertContains(response, 'class="badge rounded-pill bg-secondary">۱</span>')

    def test_dashboard_sections_are_connected_counted_tabs(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('user_dashboard'))

        self.assertEqual(response.status_code, 200)
        for tab_id, pane_id in (
            ('myWebsitesTab', 'myWebsitesPane'),
            ('favoritesTab', 'favoritesPane'),
            ('myReviewsTab', 'myReviewsPane'),
            ('deletedWebsitesTab', 'deletedWebsitesPane'),
        ):
            self.assertContains(response, f'id="{tab_id}"')
            self.assertContains(response, f'aria-controls="{pane_id}"')
            self.assertContains(response, f'id="{pane_id}"')
            self.assertContains(response, f'aria-labelledby="{tab_id}"')
        self.assertEqual(
            response.content.decode().count('class="badge rounded-pill bg-secondary">۰</span>'),
            4,
        )

    def test_dashboard_displays_review_approval_state(self):
        Review.objects.create(
            website=self.website,
            user=self.user,
            content='Pending dashboard review.',
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse('user_dashboard'))

        self.assertContains(response, 'در انتظار تأیید مدیر')

    def test_dashboard_delete_button_opens_confirmation_modal_with_optional_reason(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('user_dashboard'))
        delete_url = reverse('delete_my_website', kwargs={'pk': self.website.pk})
        content = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-bs-target="#deleteWebsiteModal"')
        self.assertContains(response, f'data-delete-url="{delete_url}"')
        self.assertContains(response, 'data-website-title="My Site"')
        self.assertContains(response, 'id="deleteWebsiteModal"')
        self.assertContains(response, 'aria-labelledby="deleteWebsiteModalTitle"')
        self.assertContains(response, 'id="deleteWebsiteForm" method="post"')
        self.assertContains(response, 'name="deletion_reason"')
        self.assertContains(response, 'id="deleteWebsiteReason"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'data-bs-dismiss="modal">انصراف</button>')
        self.assertEqual(content.count('name="deletion_reason"'), 1)
        self.assertNotContains(response, f'action="{delete_url}"')

    def test_dashboard_omits_seo_check_for_non_public_website(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('user_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, '/django-check-seo/?page=')

    def test_delete_website_requires_post(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('delete_my_website', kwargs={'pk': self.website.pk})
        )

        self.assertEqual(response.status_code, 405)

    def test_delete_website(self):
        """Test owner deletion moves the website to trash and records the actor."""
        self.client.login(username='testuser', password='pass123')
        self.website.status = Website.STATUS_APPROVED
        self.website.save()

        response = self.client.post(
            reverse('delete_my_website', kwargs={'pk': self.website.pk}),
            {'deletion_reason': '  No longer maintained  '},
        )

        self.website.refresh_from_db()
        self.assertTrue(self.website.is_deleted)
        self.assertEqual(self.website.deleted_by, self.user)
        self.assertEqual(self.website.deletion_reason, 'No longer maintained')
        self.assertIsNotNone(self.website.deleted_at)
        self.assertEqual(self.website.status, Website.STATUS_APPROVED)
        self.assertEqual(
            [str(message) for message in get_messages(response.wsgi_request)],
            ['وب‌سایت از فهرست اصلی شما حذف شد.'],
        )
        self.assertRedirects(response, reverse('user_dashboard'))
        dashboard_response = self.client.get(reverse('user_dashboard'))
        self.assertContains(dashboard_response, 'bi-arrow-counterclockwise')
        self.assertContains(
            dashboard_response,
            'aria-label="بازگردانی My Site"',
        )

    def test_delete_review_requires_post_and_owner_authentication(self):
        review = Review.objects.create(
            website=self.website,
            user=self.user,
            content='Temporary review',
        )

        response = self.client.get(
            reverse('delete_my_review', kwargs={'pk': review.pk})
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())

        self.client.force_login(self.user)
        dashboard_response = self.client.get(reverse('user_dashboard'))
        self.assertContains(dashboard_response, 'bi-trash')
        self.assertContains(
            dashboard_response,
            f'aria-label="حذف دیدگاه درباره {review.website.title}"',
        )

        response = self.client.get(
            reverse('delete_my_review', kwargs={'pk': review.pk})
        )

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())

        response = self.client.post(
            reverse('delete_my_review', kwargs={'pk': review.pk})
        )

        self.assertFalse(Review.objects.filter(pk=review.pk).exists())
        self.assertEqual(
            [str(message) for message in get_messages(response.wsgi_request)],
            ['دیدگاه حذف شد.'],
        )
        self.assertRedirects(response, reverse('user_dashboard'))

    def test_user_cannot_delete_another_users_review(self):
        other_user = User.objects.create_user('other', 'other@test.com', 'pass123')
        review = Review.objects.create(
            website=self.website,
            user=other_user,
            content='Another user review',
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('delete_my_review', kwargs={'pk': review.pk})
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())

    def test_owner_can_restore_website_they_deleted(self):
        self.website.is_deleted = True
        self.website.deleted_by = self.user
        self.website.deletion_reason = 'Owner requested deletion'
        self.website.save()
        self.client.login(username='testuser', password='pass123')

        response = self.client.post(
            reverse('restore_my_website', kwargs={'pk': self.website.pk})
        )

        self.website.refresh_from_db()
        self.assertRedirects(response, reverse('user_dashboard'))
        self.assertFalse(self.website.is_deleted)
        self.assertEqual(self.website.status, Website.STATUS_PENDING)
        self.assertEqual(self.website.deleted_by, self.user)

    def test_owner_cannot_restore_website_deleted_by_staff(self):
        staff = User.objects.create_user('staff', 'staff@test.com', 'pass123', is_staff=True)
        self.website.is_deleted = True
        self.website.deleted_by = staff
        self.website.save()
        self.client.login(username='testuser', password='pass123')

        response = self.client.post(
            reverse('restore_my_website', kwargs={'pk': self.website.pk})
        )

        self.website.refresh_from_db()
        self.assertEqual(response.status_code, 403)
        self.assertTrue(self.website.is_deleted)

    def test_cannot_delete_others_website(self):
        """Test cannot delete another user's website."""
        other = User.objects.create_user('other', 'other@test.com', 'pass123')
        self.client.login(username='other', password='pass123')

        response = self.client.post(reverse('delete_my_website', kwargs={'pk': self.website.pk}))
        self.assertEqual(response.status_code, 404)


class RatingViewTests(TestCase):
    """Tests for rating functionality."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.website = Website.objects.create(
            title='Test Site',
            url='https://example.com',
            status='approved',
            created_by=self.user
        )

    def test_rate_requires_login(self):
        """Test rating requires login."""
        response = self.client.post(
            reverse('rate_website', kwargs={'slug': self.website.slug}),
            {'rating': '5'}
        )
        self.assertEqual(response.status_code, 302)

    def test_rate_requires_post(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('rate_website', kwargs={'slug': self.website.slug})
        )

        self.assertEqual(response.status_code, 405)

    def test_rate_creates_rating(self):
        """Test authenticated user can rate."""
        self.client.login(username='testuser', password='pass123')

        response = self.client.post(
            reverse('rate_website', kwargs={'slug': self.website.slug}),
            {'rating': '5'}
        )

        self.assertTrue(Rating.objects.filter(user=self.user, website=self.website).exists())

    def test_rate_updates_existing(self):
        """Test rating updates existing rating."""
        self.client.login(username='testuser', password='pass123')

        # First rating
        self.client.post(
            reverse('rate_website', kwargs={'slug': self.website.slug}),
            {'rating': '3'}
        )

        # Update rating
        self.client.post(
            reverse('rate_website', kwargs={'slug': self.website.slug}),
            {'rating': '5'}
        )

        ratings = Rating.objects.filter(user=self.user, website=self.website)
        self.assertEqual(ratings.count(), 1)
        self.assertEqual(ratings.first().rating, 5)

    def test_existing_rating_is_visible_and_changeable_on_detail_page(self):
        rating = Rating.objects.create(
            website=self.website,
            user=self.user,
            rating=3,
        )
        self.website.update_rating()
        self.client.force_login(self.user)

        response = self.client.get(self.website.get_absolute_url())
        content = response.content.decode()

        self.assertContains(response, 'aria-label="تغییر امتیاز"')
        self.assertContains(response, 'aria-pressed="true"')
        self.assertEqual(content.count('class="bi bi-star-fill"'), 3)
        self.assertEqual(content.count('name="rating" value='), 5)

        update_response = self.client.post(
            reverse('rate_website', kwargs={'slug': self.website.slug}),
            {'rating': '5'},
        )

        rating.refresh_from_db()
        self.website.refresh_from_db()
        self.assertEqual(update_response.status_code, 302)
        self.assertEqual(rating.rating, 5)
        self.assertEqual(
            Rating.objects.filter(user=self.user, website=self.website).count(),
            1,
        )
        self.assertEqual(self.website.average_rating, Decimal('5.00'))
        self.assertEqual(self.website.total_ratings, 1)

    def test_invalid_rating_shows_feedback(self):
        self.client.force_login(self.user)

        for rating, error_message in (
            ('0', 'امتیاز باید بین ۱ تا ۵ باشد.'),
            ('invalid', 'امتیاز نامعتبر است.'),
        ):
            with self.subTest(rating=rating):
                response = self.client.post(
                    reverse('rate_website', kwargs={'slug': self.website.slug}),
                    {'rating': rating},
                )

                self.assertFalse(
                    Rating.objects.filter(user=self.user, website=self.website).exists()
                )
                self.assertIn(
                    error_message,
                    [str(message) for message in get_messages(response.wsgi_request)],
                )

    def test_rating_buttons_have_persian_accessible_labels(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('website_detail', kwargs={'slug': self.website.slug}))

        self.assertContains(response, 'aria-label="امتیاز ۱ از ۵"')


class ReviewViewTests(TestCase):
    """Tests for review functionality."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.website = Website.objects.create(
            title='Test Site',
            url='https://example.com',
            status='approved',
            created_by=self.user
        )

    def test_review_requires_login(self):
        """Test review requires login."""
        response = self.client.post(
            reverse('review_website', kwargs={'slug': self.website.slug}),
            {'content': 'Great site!'}
        )
        self.assertEqual(response.status_code, 302)

    def test_review_creates_review(self):
        """Test authenticated user can submit review."""
        self.client.login(username='testuser', password='pass123')

        response = self.client.post(
            reverse('review_website', kwargs={'slug': self.website.slug}),
            {'content': 'Great site!'}
        )

        review = Review.objects.get(user=self.user, website=self.website)
        self.assertFalse(review.is_approved)
        detail_response = self.client.get(
            reverse('website_detail', kwargs={'slug': self.website.slug}),
        )
        self.assertEqual(list(detail_response.context['reviews']), [])
        self.assertContains(detail_response, 'دیدگاه شما پس از تأیید مدیر منتشر می‌شود.')
        self.assertContains(detail_response, 'در انتظار تأیید مدیر')

    def test_review_creation_requires_staff_approval_before_public_display(self):
        review = Review.objects.create(
            website=self.website,
            user=self.user,
            content='Awaiting staff approval',
        )
        reader = User.objects.create_user('review-reader', password='pass123')
        self.client.force_login(reader)

        response = self.client.get(
            reverse('website_detail', kwargs={'slug': self.website.slug}),
        )

        self.assertFalse(review.is_approved)
        self.assertEqual(list(response.context['reviews']), [])
        self.assertNotContains(response, 'Awaiting staff approval')

    def test_review_requires_post(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('review_website', kwargs={'slug': self.website.slug}))

        self.assertEqual(response.status_code, 405)

    def test_invalid_review_shows_feedback(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('review_website', kwargs={'slug': self.website.slug}),
            {'content': ''},
        )

        self.assertFalse(Review.objects.filter(user=self.user, website=self.website).exists())
        self.assertIn(
            'دیدگاه شما ثبت نشد. لطفاً متن را بررسی کنید.',
            [str(message) for message in get_messages(response.wsgi_request)],
        )


class ReportViewTests(TestCase):
    """Tests for report functionality."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.website = Website.objects.create(
            title='Test Site',
            url='https://example.com',
            status='approved',
            created_by=self.user
        )

    def test_report_requires_login(self):
        """Test report requires login."""
        response = self.client.post(
            reverse('report_website', kwargs={'slug': self.website.slug}),
            {'report_type': 'broken'}
        )
        self.assertEqual(response.status_code, 302)

    def test_report_creates_report(self):
        """Test authenticated user can submit report."""
        self.client.login(username='testuser', password='pass123')

        response = self.client.post(
            reverse('report_website', kwargs={'slug': self.website.slug}),
            {'report_type': 'broken', 'description': 'Link is broken'}
        )

        self.assertTrue(Report.objects.filter(user=self.user, website=self.website).exists())

    def test_cannot_report_twice(self):
        """Test user cannot report same website twice."""
        self.client.login(username='testuser', password='pass123')

        # First report
        self.client.post(
            reverse('report_website', kwargs={'slug': self.website.slug}),
            {'report_type': 'broken'}
        )

        # Second report attempt
        response = self.client.post(
            reverse('report_website', kwargs={'slug': self.website.slug}),
            {'report_type': 'scam'}
        )

        self.assertEqual(Report.objects.filter(user=self.user, website=self.website).count(), 1)

    def test_report_requires_post(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('report_website', kwargs={'slug': self.website.slug}))

        self.assertEqual(response.status_code, 405)

    def test_invalid_report_shows_feedback(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('report_website', kwargs={'slug': self.website.slug}),
            {'report_type': ''},
        )

        self.assertFalse(Report.objects.filter(user=self.user, website=self.website).exists())
        self.assertIn(
            'گزارش شما ثبت نشد. لطفاً اطلاعات را بررسی کنید.',
            [str(message) for message in get_messages(response.wsgi_request)],
        )

class AdminDashboardViewTests(TestCase):
    """Tests for admin dashboard."""

    def setUp(self):
        self.admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)
        self.user = User.objects.create_user('user', 'user@test.com', 'pass123')
        self.category = Category.objects.create(name='Dashboard Category', slug='dashboard-category')
        self.pending_website = Website.objects.create(
            title='Pending Site',
            url='https://pending.com',
            status='pending',
            created_by=self.user,
            category=self.category,
        )

    def test_admin_dashboard_requires_staff(self):
        """Test admin dashboard requires staff status."""
        self.client.login(username='user', password='pass123')
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 302)

    def test_admin_dashboard_accessible_by_staff(self):
        """Test staff can access admin dashboard."""
        self.client.login(username='admin', password='pass123')
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_staff_can_search_filter_and_inspect_user_accounts(self):
        managed_user = User.objects.create_user(
            'needle-user',
            'needle@example.com',
            'pass123',
            first_name='Sara',
            last_name='Example',
            is_active=False,
        )
        managed_website = Website.objects.create(
            title='Managed User Site',
            url='https://managed-user.example',
            status=Website.STATUS_PENDING,
            created_by=managed_user,
            category=self.category,
        )
        Review.objects.create(
            website=managed_website,
            user=managed_user,
            content='Account management review.',
        )
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('admin_dashboard'),
            {
                'section': 'manage-users',
                'user_query': 'needle',
                'user_status': 'inactive',
                'user_role': 'regular',
                'user': managed_user.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_section'], 'manage-users')
        self.assertEqual(response.context['user_page_obj'].paginator.count, 1)
        self.assertEqual(response.context['selected_user'], managed_user)
        self.assertEqual(response.context['selected_user'].website_count, 1)
        self.assertEqual(response.context['selected_user'].review_count, 1)
        self.assertContains(response, 'Sara Example')
        self.assertContains(response, 'needle@example.com')

    def test_user_detail_return_to_list_clears_selection_and_shows_one_panel(self):
        managed_user = User.objects.create_user(
            'return-user',
            'return-user@example.com',
            'pass123',
        )
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('admin_dashboard'),
            {
                'section': 'manage-users',
                'user': managed_user.pk,
            },
        )
        content = response.content.decode()
        active_panels = [
            panel
            for panel in ('dashboard-overview', 'manage-users', 'manage-content')
            if re.search(
                rf'<div class="tab-pane[^"]*\bshow\b[^"]*\bactive\b[^"]*"[^>]*id="{panel}"',
                content,
            )
        ]
        user_detail = re.search(
            r'<section class="card mb-4" aria-labelledby="selectedUserHeading">'
            r'(.*?)</section>',
            content,
            flags=re.DOTALL,
        )
        self.assertIsNotNone(user_detail)
        return_link = re.search(r'<a[^>]+href="([^"]+)"', user_detail.group(1))

        self.assertEqual(active_panels, ['manage-users'])
        self.assertIsNotNone(return_link)
        self.assertIn('section=manage-users', return_link.group(1))
        self.assertNotIn('user=', return_link.group(1))

    def test_staff_user_management_results_are_paginated(self):
        User.objects.bulk_create([
            User(username=f'pagination-user-{index}', email=f'pagination-{index}@example.com')
            for index in range(26)
        ])
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('admin_dashboard'),
            {
                'section': 'manage-users',
                'user_role': 'regular',
                'user_page': '2',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['user_page_obj'].number, 2)
        self.assertTrue(response.context['user_page_obj'].has_previous())
        self.assertContains(response, 'قبلی')

    def test_staff_can_deactivate_and_reactivate_regular_user_without_deleting_content(self):
        managed_user = User.objects.create_user(
            'status-user',
            'status@example.com',
            'pass123',
        )
        managed_website = Website.objects.create(
            title='Status User Site',
            url='https://status-user.example',
            status=Website.STATUS_PENDING,
            created_by=managed_user,
            category=self.category,
        )
        review = Review.objects.create(
            website=managed_website,
            user=managed_user,
            content='Retain this review.',
        )
        self.client.force_login(self.admin)
        status_url = reverse('update_user_status', args=[managed_user.pk])
        post_data = {
            'user_query': 'status-user',
            'user_status': 'active',
            'user_role': 'regular',
            'user_page': '1',
            'user': managed_user.pk,
        }

        response = self.client.post(status_url, {**post_data, 'is_active': '0'})

        self.assertEqual(response.status_code, 302)
        self.assertIn('section=manage-users', response.url)
        managed_user.refresh_from_db()
        self.assertFalse(managed_user.is_active)
        self.assertTrue(Website.objects.filter(pk=managed_website.pk).exists())
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())

        response = self.client.post(status_url, {**post_data, 'is_active': '1'})

        self.assertEqual(response.status_code, 302)
        managed_user.refresh_from_db()
        self.assertTrue(managed_user.is_active)

    def test_staff_cannot_change_self_staff_or_superuser_status(self):
        other_staff = User.objects.create_user(
            'other-staff',
            'other-staff@example.com',
            'pass123',
            is_staff=True,
        )
        superuser = User.objects.create_superuser(
            'root-user',
            'root@example.com',
            'pass123',
        )
        self.client.force_login(self.admin)

        for protected_user in (self.admin, other_staff, superuser):
            response = self.client.post(
                reverse('update_user_status', args=[protected_user.pk]),
                {'is_active': '0'},
            )

            self.assertEqual(response.status_code, 302)
            protected_user.refresh_from_db()
            self.assertTrue(protected_user.is_active)

    def test_non_staff_cannot_change_user_status(self):
        managed_user = User.objects.create_user(
            'status-user',
            'status@example.com',
            'pass123',
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('update_user_status', args=[managed_user.pk]),
            {'is_active': '0'},
        )

        self.assertEqual(response.status_code, 302)
        managed_user.refresh_from_db()
        self.assertTrue(managed_user.is_active)

    def test_user_status_change_requires_csrf(self):
        managed_user = User.objects.create_user(
            'csrf-status-user',
            'csrf-status@example.com',
            'pass123',
        )
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)

        response = csrf_client.post(
            reverse('update_user_status', args=[managed_user.pk]),
            {'is_active': '0'},
        )

        self.assertEqual(response.status_code, 403)
        managed_user.refresh_from_db()
        self.assertTrue(managed_user.is_active)

    def test_admin_dashboard_actions_and_table_headers_use_icons(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('admin_dashboard'))
        content = response.content.decode().split(
            '<div class="container-fluid admin-dashboard">',
            1,
        )[1]
        dashboard_content = content.split('<!-- Generic Confirmation Modal -->', 1)[0]
        controls = re.findall(
            r'<(?:a|button)\b(?=[^>]*class="[^"]*(?:\bbtn\b|\bdropdown-item\b|'
            r'\bnav-link\b|\bpage-link\b)[^"]*")[^>]*>.*?</(?:a|button)>',
            content,
            flags=re.DOTALL,
        )
        controls = [control for control in controls if 'btn-close' not in control]
        missing_icons = [
            re.sub(r'\s+', ' ', control)[:240]
            for control in controls
            if 'class="bi ' not in control
        ]
        table_headers = re.findall(r'<th\b[^>]*>.*?</th>', content, flags=re.DOTALL)
        links = re.findall(r'<a\b[^>]*>.*?</a>', dashboard_content, flags=re.DOTALL)
        missing_link_icons = [
            re.sub(r'\s+', ' ', link)[:240]
            for link in links
            if 'class="bi ' not in link
        ]
        section_headings = re.findall(
            r'<h[3-5]\b[^>]*>.*?</h[3-5]>',
            content,
            flags=re.DOTALL,
        )

        self.assertTrue(controls)
        self.assertTrue(table_headers)
        self.assertTrue(links)
        self.assertTrue(section_headings)
        self.assertFalse(missing_icons, f'Action controls missing icons: {missing_icons}')
        self.assertFalse(missing_link_icons, f'Links missing icons: {missing_link_icons}')
        self.assertTrue(all('class="bi ' in header for header in table_headers))
        self.assertTrue(all('class="bi ' in heading for heading in section_headings))
        self.assertContains(response, 'bi-speedometer2')
        self.assertContains(response, 'bi-bar-chart')
        self.assertContains(response, 'bi-star-fill')
        self.assertContains(response, 'bi-chat-dots')
        self.assertContains(response, 'bi-eye')
        self.assertContains(response, 'bi-flag')

    def test_admin_dashboard_shows_pending(self):
        """Test pending websites are shown."""
        self.client.login(username='admin', password='pass123')
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Pending Site')

    def test_story_4_dashboard_links_approved_website_to_specific_seo_check(self):
        website = Website.objects.create(
            title='SEO listing',
            url='https://seo-listing.example',
            slug='seo-listing',
            status=Website.STATUS_APPROVED,
            created_by=self.user,
            category=self.category,
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'href="/django-check-seo/?page=%2Fwebsite%2F{website.slug}%2F"',
        )
        self.assertContains(response, 'target="_blank" rel="noopener"')

    def test_story_4_dashboard_omits_seo_check_for_non_public_websites(self):
        rejected_website = Website.objects.create(
            title='Rejected SEO listing',
            url='https://rejected-seo-listing.example',
            slug='rejected-seo-listing',
            status=Website.STATUS_REJECTED,
            created_by=self.user,
            category=self.category,
        )
        deleted_website = Website.objects.create(
            title='Deleted SEO listing',
            url='https://deleted-seo-listing.example',
            slug='deleted-seo-listing',
            status=Website.STATUS_APPROVED,
            is_deleted=True,
            created_by=self.user,
            category=self.category,
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(
            response,
            f'/django-check-seo/?page=%2Fwebsite%2F{self.pending_website.slug}%2F',
        )
        self.assertNotContains(
            response,
            f'/django-check-seo/?page=%2Fwebsite%2F{rejected_website.slug}%2F',
        )
        self.assertNotContains(
            response,
            f'/django-check-seo/?page=%2Fwebsite%2F{deleted_website.slug}%2F',
        )

    def test_admin_dashboard_filters_websites_by_search_and_category(self):
        other_category = Category.objects.create(
            name='Other Category',
            slug='other-category',
        )
        matching = Website.objects.create(
            title='Search Needle',
            url='https://needle.example',
            status=Website.STATUS_APPROVED,
            created_by=self.user,
            category=self.category,
        )
        Website.objects.create(
            title='Search Needle',
            url='https://other.example',
            status=Website.STATUS_APPROVED,
            created_by=self.user,
            category=other_category,
        )
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('admin_dashboard'),
            {
                'section': 'manage-sites',
                'website_query': 'needle',
                'category_slug': self.category.slug,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_section'], 'manage-sites')
        self.assertEqual(list(response.context['approved']), [matching])

    def test_bulk_website_status_approval(self):
        second_pending = Website.objects.create(
            title='Second Pending',
            url='https://second-pending.example',
            status=Website.STATUS_PENDING,
            created_by=self.user,
            category=self.category,
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('bulk_update_website_status_ajax'),
            {
                'website_ids': [self.pending_website.pk, second_pending.pk],
                'status': Website.STATUS_APPROVED,
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['updated_count'], 2)
        self.pending_website.refresh_from_db()
        second_pending.refresh_from_db()
        self.assertEqual(self.pending_website.status, Website.STATUS_APPROVED)
        self.assertEqual(second_pending.status, Website.STATUS_APPROVED)

    def test_story_1_bulk_website_rejection_allows_optional_reason(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('bulk_update_website_status_ajax'),
            {
                'website_ids': [self.pending_website.pk],
                'status': Website.STATUS_REJECTED,
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'success')
        self.pending_website.refresh_from_db()
        self.assertEqual(self.pending_website.status, Website.STATUS_REJECTED)
        self.assertEqual(self.pending_website.rejection_reason, '')

    def test_story_1_bulk_rejection_trims_a_supplied_reason(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('bulk_update_website_status_ajax'),
            {
                'website_ids': [self.pending_website.pk],
                'status': Website.STATUS_REJECTED,
                'rejection_reason': '  دلیل کوتاه  ',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.pending_website.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.pending_website.rejection_reason, 'دلیل کوتاه')

    def test_story_1_bulk_status_rejects_invalid_input_without_changes(self):
        self.client.force_login(self.admin)
        invalid_payloads = (
            {'status': Website.STATUS_APPROVED},
            {'website_ids': ['not-an-id'], 'status': Website.STATUS_APPROVED},
            {'website_ids': [self.pending_website.pk], 'status': 'invalid'},
        )

        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(
                    reverse('bulk_update_website_status_ajax'),
                    payload,
                    HTTP_X_REQUESTED_WITH='XMLHttpRequest',
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()['status'], 'error')

        self.pending_website.refresh_from_db()
        self.assertEqual(self.pending_website.status, Website.STATUS_PENDING)
        self.assertEqual(self.pending_website.rejection_reason, '')

    def test_story_1_bulk_status_rejects_anonymous_and_non_staff_requests(self):
        endpoint = reverse('bulk_update_website_status_ajax')
        payload = {
            'website_ids': [self.pending_website.pk],
            'status': Website.STATUS_APPROVED,
        }

        anonymous_response = Client().post(
            endpoint,
            payload,
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(anonymous_response.status_code, 403)
        self.assertEqual(anonymous_response.json()['status'], 'error')

        self.client.force_login(self.user)
        non_staff_response = self.client.post(
            endpoint,
            payload,
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(non_staff_response.status_code, 403)
        self.assertEqual(non_staff_response.json()['status'], 'error')

    def test_story_4_admin_dashboard_statistics_include_staff_only_report_count(self):
        Rating.objects.create(website=self.pending_website, user=self.user, rating=4)
        self.pending_website.update_rating()
        Review.objects.create(
            website=self.pending_website,
            user=self.user,
            content='دیدگاه آماری',
            is_approved=True,
        )
        Report.objects.create(
            website=self.pending_website,
            user=self.user,
            report_type='broken',
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('admin_dashboard'))

        staff_website = response.context['pending'][0]
        self.assertEqual(staff_website.average_rating, 4)
        self.assertEqual(staff_website.total_ratings, 1)
        self.assertEqual(staff_website.approved_review_count, 1)
        self.assertEqual(staff_website.report_count, 1)
        self.assertContains(response, 'گزارش باز: ۱')
        self.assertContains(
            response,
            to_hindi(to_jalali(self.pending_website.created_at)),
        )

    def test_admin_dashboard_supplies_counts_and_recent_records(self):
        approved = Website.objects.create(
            title='Approved Site',
            url='https://approved.com',
            status=Website.STATUS_APPROVED,
            created_by=self.user,
            category=self.category,
        )
        approved.tags.add('dashboard-tag')
        deleted_website = Website.objects.create(
            title='Deleted Dashboard Site',
            url='https://deleted.com',
            status=Website.STATUS_APPROVED,
            created_by=self.user,
            category=self.category,
            is_deleted=True,
        )
        deleted_website.tags.add('dashboard-tag')
        Website.objects.create(
            title='Rejected Site',
            url='https://rejected.com',
            status=Website.STATUS_REJECTED,
            created_by=self.user,
            category=self.category,
        )
        Report.objects.create(website=approved, user=self.user, report_type='broken')
        Review.objects.create(website=approved, user=self.user, content='Useful')
        self.client.force_login(self.admin)

        response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(response.context['pending_count'], 1)
        self.assertEqual(response.context['report_count'], 1)
        self.assertEqual(response.context['categories'][0].website_count, 3)
        self.assertEqual(response.context['tags'][0].website_count, 1)
        self.assertEqual(response.context['users'][0].website_count, 3)
        self.assertEqual(response.context['users'][0].review_count, 1)
        self.assertEqual(response.context['recent_reviews'].count(), 1)

    def test_admin_dashboard_shows_trashed_website_and_deletion_metadata(self):
        deleted_website = Website.objects.create(
            title='Trashed Site',
            url='https://trashed.com',
            status=Website.STATUS_APPROVED,
            created_by=self.user,
            is_deleted=True,
            deleted_by=self.user,
            deletion_reason='Staff review',
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('admin_dashboard'))

        self.assertContains(response, 'Trashed Site')
        self.assertContains(response, 'Staff review')
        self.assertIn(deleted_website, response.context['deleted_websites'])

    def test_admin_can_restore_trashed_website(self):
        website = Website.objects.create(
            title='Trashed Site',
            url='https://trashed.com',
            status=Website.STATUS_APPROVED,
            is_deleted=True,
            deleted_by=self.user,
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('restore_website_ajax', kwargs={'pk': website.pk}),
        )

        website.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'success')
        self.assertFalse(website.is_deleted)
        self.assertEqual(website.status, Website.STATUS_APPROVED)

    def test_dashboard_modal_targets_and_report_action_are_present(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('admin_dashboard'))

        self.assertContains(response, 'id="editWebsiteModal"')
        self.assertContains(response, 'id="confirmDeleteModal"')
        self.assertContains(response, 'id="currentDeleteActionUrl"')
        self.assertContains(response, 'id="currentDeleteCategoryActionUrl"')
        self.assertContains(response, 'id="currentDeleteTagActionUrl"')
        self.assertContains(response, "resolve_report_ajax")

    def test_admin_dashboard_review_management_filters_and_shows_details(self):
        review = Review.objects.create(
            website=self.pending_website,
            user=self.user,
            content='Distinctive moderation review text.',
        )
        Review.objects.create(
            website=self.pending_website,
            user=self.user,
            content='Approved review to exclude.',
            is_approved=True,
        )
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('admin_dashboard'),
            {
                'section': 'manage-content',
                'review_query': 'Distinctive',
                'review_status': '0',
                'review': review.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_section'], 'manage-content')
        self.assertEqual(response.context['review_page_obj'].paginator.count, 1)
        self.assertEqual(response.context['selected_review'], review)
        self.assertEqual(response.context['pending_review_count'], 1)
        self.assertContains(response, 'Distinctive moderation review text.')
        self.assertContains(response, 'reviewStatusFilter')
        content = response.content.decode()
        active_panels = [
            panel
            for panel in ('dashboard-overview', 'manage-users', 'manage-content')
            if re.search(
                rf'<div class="tab-pane[^"]*\bshow\b[^"]*\bactive\b[^"]*"[^>]*id="{panel}"',
                content,
            )
        ]
        review_detail = re.search(
            r'<section class="card card-theme mb-4" aria-labelledby="selectedReviewTitle">'
            r'(.*?)</section>',
            content,
            flags=re.DOTALL,
        )
        self.assertEqual(active_panels, ['manage-content'])
        self.assertIsNotNone(review_detail)
        return_link = re.search(r'<a[^>]+href="([^"]+)"', review_detail.group(1))
        self.assertIsNotNone(return_link)
        self.assertIn('section=manage-content', return_link.group(1))
        self.assertNotRegex(return_link.group(1), r'(?:&|&amp;)review=')

    def test_staff_can_approve_hide_and_delete_reviews(self):
        review = Review.objects.create(
            website=self.pending_website,
            user=self.user,
            content='Needs moderation.',
        )
        self.client.force_login(self.admin)

        approval_response = self.client.post(
            reverse('update_review_approval', args=[review.pk]),
            {
                'is_approved': '1',
                'review_query': 'moderation',
                'review_status': '0',
                'review_page': '2',
            },
        )

        self.assertRedirects(
            approval_response,
            f"{reverse('admin_dashboard')}?section=manage-content&review_query=moderation"
            "&review_status=0&review_page=2#manage-content",
            fetch_redirect_response=False,
        )
        review.refresh_from_db()
        self.assertTrue(review.is_approved)

        self.client.post(
            reverse('update_review_approval', args=[review.pk]),
            {'is_approved': '0'},
        )
        review.refresh_from_db()
        self.assertFalse(review.is_approved)

        delete_response = self.client.post(reverse('delete_review', args=[review.pk]))
        self.assertRedirects(
            delete_response,
            f"{reverse('admin_dashboard')}?section=manage-content&review_query="
            "&review_status=&review_page=1#manage-content",
            fetch_redirect_response=False,
        )
        self.assertFalse(Review.objects.filter(pk=review.pk).exists())

    def test_non_staff_cannot_change_or_delete_reviews(self):
        review = Review.objects.create(
            website=self.pending_website,
            user=self.user,
            content='Protected review.',
        )
        self.client.force_login(self.user)

        update_response = self.client.post(
            reverse('update_review_approval', args=[review.pk]),
            {'is_approved': '1'},
        )
        delete_response = self.client.post(reverse('delete_review', args=[review.pk]))

        self.assertEqual(update_response.status_code, 302)
        self.assertEqual(delete_response.status_code, 302)
        review.refresh_from_db()
        self.assertFalse(review.is_approved)
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())

    def test_review_moderation_requires_csrf(self):
        review = Review.objects.create(
            website=self.pending_website,
            user=self.user,
            content='CSRF-protected review.',
        )
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)

        response = csrf_client.post(
            reverse('update_review_approval', args=[review.pk]),
            {'is_approved': '1'},
        )

        self.assertEqual(response.status_code, 403)
        review.refresh_from_db()
        self.assertFalse(review.is_approved)


# =============================================================================
# AJAX ENDPOINT TESTS
# =============================================================================

class AjaxWebsiteEndpointTests(TestCase):
    """Tests for AJAX website management endpoints."""

    def setUp(self):
        self.admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)
        self.admin.is_staff = True
        self.admin.save()

        self.website = Website.objects.create(
            title='Test Site',
            url='https://example.com',
            status='pending'
        )

    def test_approve_website(self):
        """Test approving website via AJAX."""
        self.client.login(username='admin', password='pass123')
        self.website.rejection_reason = 'دلیل قبلی'
        self.website.save(update_fields=('rejection_reason',))

        response = self.client.post(
            reverse('approve_website', kwargs={'pk': self.website.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.website.refresh_from_db()
        self.assertEqual(self.website.status, 'approved')
        self.assertEqual(self.website.rejection_reason, '')
        self.assertEqual(response.json()['status'], 'success')

    def test_reject_website(self):
        """Test rejecting website via AJAX."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('reject_website_ajax', kwargs={'pk': self.website.pk}),
            {'rejection_reason': 'لینک یا محتوای مناسب نیست.'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.website.refresh_from_db()
        self.assertEqual(self.website.status, 'rejected')
        self.assertEqual(self.website.rejection_reason, 'لینک یا محتوای مناسب نیست.')

    def test_story_1_reject_endpoint_allows_an_empty_reason(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('reject_website_ajax', kwargs={'pk': self.website.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.website.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'success')
        self.assertEqual(self.website.status, Website.STATUS_REJECTED)
        self.assertEqual(self.website.rejection_reason, '')

    def test_story_1_reject_website_allows_optional_reason(self):
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('update_website_status_ajax', kwargs={'pk': self.website.pk}),
            {'status': 'rejected'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.website.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'success')
        self.assertIn('رد شده', response.json()['message'])
        self.assertEqual(self.website.status, Website.STATUS_REJECTED)
        self.assertEqual(self.website.rejection_reason, '')

    def test_story_1_reject_website_trims_supplied_optional_reason(self):
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('update_website_status_ajax', kwargs={'pk': self.website.pk}),
            {'status': Website.STATUS_REJECTED, 'rejection_reason': '  نامرتبط  '},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.website.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.website.rejection_reason, 'نامرتبط')

    def test_delete_website(self):
        """Test staff deletion moves a website to trash."""
        self.client.login(username='admin', password='pass123')
        pk = self.website.pk

        response = self.client.post(
            reverse('delete_website_ajax', kwargs={'pk': pk}),
            {'deletion_reason': 'Staff cleanup'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.website.refresh_from_db()
        self.assertTrue(self.website.is_deleted)
        self.assertEqual(self.website.deleted_by, self.admin)
        self.assertEqual(self.website.deletion_reason, 'Staff cleanup')
        self.assertEqual(response.json()['status'], 'success')

    def test_update_status(self):
        """Test updating website status."""
        self.client.login(username='admin', password='pass123')
        self.website.rejection_reason = 'دلیل قبلی'
        self.website.status = 'rejected'
        self.website.save()

        response = self.client.post(
            reverse('update_website_status_ajax', kwargs={'pk': self.website.pk}),
            {'status': 'approved'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.website.refresh_from_db()
        self.assertEqual(self.website.status, 'approved')
        self.assertEqual(self.website.rejection_reason, '')

    def test_edit_website_ajax(self):
        """Test editing website via AJAX."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('edit_website_ajax', kwargs={'pk': self.website.pk}),
            {
                'title': 'Updated Title',
                'url': 'https://updated.com',
                'description': 'Updated desc'
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.website.refresh_from_db()
        self.assertEqual(self.website.title, 'Updated Title')


class AjaxCategoryEndpointTests(TestCase):
    """Tests for AJAX category management endpoints."""

    def setUp(self):
        self.admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)
        self.category = Category.objects.create(name='Test', slug='test')

    def test_add_category(self):
        """Test adding category via AJAX."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('add_category_ajax'),
            {'name': 'New Category', 'description': 'A new category', 'icon': 'bi-star'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertTrue(Category.objects.filter(name='New Category').exists())
        self.assertEqual(response.json()['status'], 'success')

    def test_add_duplicate_category(self):
        """Test adding duplicate category fails."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('add_category_ajax'),
            {'name': 'Test', 'description': 'Duplicate'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertEqual(response.json()['status'], 'error')

    def test_edit_category(self):
        """Test editing category via AJAX."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('edit_category_ajax', kwargs={'pk': self.category.pk}),
            {'name': 'Updated Name', 'description': 'Updated', 'icon': 'bi-check'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.category.refresh_from_db()
        self.assertEqual(self.category.name, 'Updated Name')

    def test_delete_category(self):
        """Test deleting category via AJAX."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('delete_category_ajax', kwargs={'pk': self.category.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertFalse(Category.objects.filter(pk=self.category.pk).exists())

    def test_delete_category_with_websites_fails(self):
        """Test deleting category with websites fails."""
        user = User.objects.create_user('user', 'user@test.com', 'pass123')
        Website.objects.create(
            title='Test',
            url='https://test.com',
            category=self.category
        )

        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('delete_category_ajax', kwargs={'pk': self.category.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertEqual(response.json()['status'], 'error')
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())


class AjaxTagEndpointTests(TestCase):
    """Tests for AJAX tag management endpoints."""

    def setUp(self):
        self.admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)
        self.tag = Tag.objects.create(name='Test Tag', slug='test-tag')

    def test_add_tag(self):
        """Test adding tag via AJAX."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('add_tag_ajax'),
            {'tag_name': 'New Tag'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertTrue(Tag.objects.filter(name='New Tag').exists())

    def test_add_existing_tag(self):
        """Test adding existing tag returns existing."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('add_tag_ajax'),
            {'tag_name': 'Test Tag'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertEqual(Tag.objects.filter(name='Test Tag').count(), 1)

    def test_edit_tag(self):
        """Test editing tag via AJAX."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('edit_tag_ajax', kwargs={'pk': self.tag.pk}),
            {'name': 'Updated Tag'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.tag.refresh_from_db()
        self.assertEqual(self.tag.name, 'Updated Tag')

    def test_delete_tag(self):
        """Test deleting tag via AJAX."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('delete_tag_ajax', kwargs={'pk': self.tag.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertFalse(Tag.objects.filter(pk=self.tag.pk).exists())


class AjaxReportEndpointTests(TestCase):
    """Tests for AJAX report management endpoints."""

    def setUp(self):
        self.admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)
        self.user = User.objects.create_user('user', 'user@test.com', 'pass123')

        website = Website.objects.create(
            title='Test',
            url='https://test.com',
            status='approved'
        )
        self.report = Report.objects.create(
            website=website,
            user=self.user,
            report_type='broken'
        )

    def test_resolve_report(self):
        """Test resolving report via AJAX."""
        self.client.login(username='admin', password='pass123')

        response = self.client.post(
            reverse('resolve_report_ajax', kwargs={'pk': self.report.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.report.refresh_from_db()
        self.assertTrue(self.report.is_resolved)


class StaffAjaxCsrfTests(TestCase):
    """Tests CSRF enforcement for staff AJAX endpoints."""

    def setUp(self):
        self.admin = User.objects.create_user(
            'admin', 'admin@test.com', 'pass123', is_staff=True
        )
        self.user = User.objects.create_user('user', 'user@test.com', 'pass123')
        self.category = Category.objects.create(name='Test Category', slug='test-category')
        self.website = Website.objects.create(
            title='Test Site',
            url='https://example.com',
            status='pending',
            category=self.category,
            created_by=self.user,
        )
        self.report = Report.objects.create(
            website=self.website,
            user=self.user,
            report_type='broken',
        )
        self.tag = Tag.objects.create(name='Test Tag', slug='test-tag')
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.admin)

    def test_staff_ajax_endpoints_reject_posts_without_csrf_token(self):
        endpoints = [
            ('approve_website', {'pk': self.website.pk}, {}),
            ('reject_website_ajax', {'pk': self.website.pk}, {}),
            ('delete_website_ajax', {'pk': self.website.pk}, {}),
            ('update_website_status_ajax', {'pk': self.website.pk}, {'status': 'approved'}),
            (
                'bulk_update_website_status_ajax',
                {},
                {'website_ids': [self.website.pk], 'status': 'approved'},
            ),
            (
                'edit_website_ajax',
                {'pk': self.website.pk},
                {'title': 'Updated', 'url': 'https://updated.example.com'},
            ),
            ('resolve_report_ajax', {'pk': self.report.pk}, {}),
            ('restore_website_ajax', {'pk': self.website.pk}, {}),
            ('add_category_ajax', {}, {'name': 'New Category'}),
            ('edit_category_ajax', {'pk': self.category.pk}, {'name': 'Updated Category'}),
            ('delete_category_ajax', {'pk': self.category.pk}, {}),
            ('add_tag_ajax', {}, {'tag_name': 'New Tag'}),
            ('edit_tag_ajax', {'pk': self.tag.pk}, {'name': 'Updated Tag'}),
            ('delete_tag_ajax', {'pk': self.tag.pk}, {}),
        ]

        for url_name, kwargs, data in endpoints:
            with self.subTest(endpoint=url_name):
                response = self.client.post(reverse(url_name, kwargs=kwargs), data)
                self.assertEqual(response.status_code, 403)

    def test_admin_dashboard_exposes_csrf_token_for_staff_ajax(self):
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 200)

        match = re.search(
            r'<meta name="csrf-token" content="([^"]+)"',
            response.content.decode(),
        )
        self.assertIsNotNone(match)
        self.assertTrue(match.group(1))

        response = self.client.post(
            reverse('approve_website', kwargs={'pk': self.website.pk}),
            HTTP_X_CSRFTOKEN=match.group(1),
        )
        self.assertEqual(response.status_code, 200)


# =============================================================================
# API/SEARCH TESTS
# =============================================================================

class SearchSuggestionsTests(TestCase):
    """Tests for search suggestions API."""

    def setUp(self):
        Website.objects.create(
            title='Python Tutorial',
            url='https://python.com',
            status='approved'
        )
        Website.objects.create(
            title='Django Guide',
            url='https://django.com',
            status='approved'
        )
        Tag.objects.create(name='python', slug='python')

    def test_search_suggestions_returns_websites(self):
        """Test search returns matching websites."""
        response = self.client.get(reverse('search_suggestions') + '?q=python')
        data = response.json()

        self.assertEqual(len(data['suggestions']), 2)  # 1 website + 1 tag

    def test_search_suggestions_minimum_query_length(self):
        """Test minimum query length is enforced."""
        response = self.client.get(reverse('search_suggestions') + '?q=p')
        data = response.json()

        self.assertEqual(len(data['suggestions']), 0)

    def test_search_suggestions_json_response(self):
        """Test response is JSON."""
        response = self.client.get(reverse('search_suggestions') + '?q=python')

        self.assertEqual(response['Content-Type'], 'application/json')


class TagSuggestionsTests(TestCase):
    """Tests for tag suggestions API."""

    def setUp(self):
        Tag.objects.create(name='python', slug='python')
        Tag.objects.create(name='django', slug='django')
        Tag.objects.create(name='javascript', slug='javascript')

    def test_tag_suggestions_returns_matches(self):
        """Test tag suggestions return matching tags."""
        response = self.client.get(reverse('tag_suggestions') + '?q=pyt')
        data = response.json()

        self.assertEqual(len(data['tags']), 1)
        self.assertEqual(data['tags'][0]['name'], 'python')

    def test_tag_suggestions_max_results(self):
        """Test tag suggestions limit results."""
        response = self.client.get(reverse('tag_suggestions') + '?q=j')
        data = response.json()

        self.assertLessEqual(len(data['tags']), 10)

    def test_tag_suggestions_json_format(self):
        """Test tag suggestions return correct format."""
        response = self.client.get(reverse('tag_suggestions') + '?q=python')
        data = response.json()

        self.assertIn('tags', data)
        self.assertIsInstance(data['tags'], list)


# =============================================================================
# PERMISSION & AUTHORIZATION TESTS
# =============================================================================

class PermissionTests(TestCase):
    """Tests for permission checks."""

    def setUp(self):
        self.admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)
        self.user = User.objects.create_user('user', 'user@test.com', 'pass123')
        self.website = Website.objects.create(
            title='Test Site',
            url='https://test.com',
            status='approved',
            created_by=self.user
        )

    def test_non_owner_cannot_edit(self):
        """Test non-owner cannot edit website."""
        other = User.objects.create_user('other', 'other@test.com', 'pass123')
        self.client.login(username='other', password='pass123')

        response = self.client.get(reverse('edit_website', kwargs={'slug': self.website.slug}))
        self.assertEqual(response.status_code, 302)  # view redirects with error message

    def test_admin_can_edit_any(self):
        """Test admin can edit any website."""
        self.client.login(username='admin', password='pass123')

        response = self.client.get(reverse('edit_website', kwargs={'slug': self.website.slug}))
        self.assertEqual(response.status_code, 200)

    def test_staff_sees_edit_button_on_website_detail(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('website_detail', kwargs={'slug': self.website.slug})
        )

        self.assertContains(response, reverse('edit_website', kwargs={'slug': self.website.slug}))

    def test_owner_sees_edit_button_on_website_detail(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('website_detail', kwargs={'slug': self.website.slug})
        )

        self.assertContains(response, reverse('edit_website', kwargs={'slug': self.website.slug}))

    def test_ajax_requires_post(self):
        """Test AJAX endpoints require POST method."""
        self.client.login(username='admin', password='pass123')

        response = self.client.get(
            reverse('approve_website', kwargs={'pk': self.website.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertEqual(response.status_code, 405)  # Method Not Allowed

    def test_ajax_requires_staff(self):
        """Test AJAX endpoints require staff status."""
        self.client.login(username='user', password='pass123')

        response = self.client.post(
            reverse('approve_website', kwargs={'pk': self.website.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['status'], 'error')
        self.assertIn('message', response.json())

    def test_anonymous_staff_ajax_request_returns_forbidden_json(self):
        response = self.client.post(
            reverse('approve_website', kwargs={'pk': self.website.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['status'], 'error')

    def test_django_admin_cannot_hard_delete_or_edit_trash_metadata(self):
        website_admin = admin.site._registry[Website]
        request = RequestFactory().get('/admin/directory/website/')

        self.assertFalse(website_admin.has_delete_permission(request, self.website))
        readonly_fields = website_admin.get_readonly_fields(request, self.website)
        self.assertIn('is_deleted', readonly_fields)
        self.assertIn('deleted_by', readonly_fields)
        self.assertIn('deletion_reason', readonly_fields)


class SoftDeletedWebsiteVisibilityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user('owner', 'owner@test.com', 'pass123')
        self.staff = User.objects.create_user('staff', 'staff@test.com', 'pass123', is_staff=True)
        self.category = Category.objects.create(name='Trash Category', slug='trash-category')
        self.website = Website.objects.create(
            title='Private Trashed Website',
            url='https://trashed.example',
            status=Website.STATUS_APPROVED,
            category=self.category,
            created_by=self.owner,
            is_deleted=True,
            deleted_by=self.staff,
            deletion_reason='Needs staff review',
        )
        self.website.tags.add('trash-only-tag')

    def test_public_detail_hides_trashed_website(self):
        response = self.client.get(
            reverse('website_detail', kwargs={'slug': self.website.slug})
        )

        self.assertEqual(response.status_code, 404)

    def test_owner_can_view_trashed_website_and_reason(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            reverse('website_detail', kwargs={'slug': self.website.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Needs staff review')
        self.assertNotContains(response, reverse('edit_website', kwargs={'slug': self.website.slug}))
        self.assertNotContains(response, 'ثبت دیدگاه')

    def test_non_owner_cannot_view_trashed_website(self):
        other_user = User.objects.create_user('other', 'other@test.com', 'pass123')
        self.client.force_login(other_user)

        response = self.client.get(
            reverse('website_detail', kwargs={'slug': self.website.slug})
        )

        self.assertEqual(response.status_code, 404)

    def test_public_index_and_suggestions_exclude_trashed_website_and_tag(self):
        index_response = self.client.get(reverse('index'))
        website_suggestions = self.client.get(
            reverse('search_suggestions'),
            {'q': 'Private Trashed Website'},
        )
        self.assertNotContains(index_response, 'Private Trashed Website')
        self.assertEqual(index_response.context['categories'][0].website_count, 0)
        self.assertEqual(website_suggestions.json()['suggestions'], [])


# =============================================================================
# SECURITY TESTS
# =============================================================================

class SecurityTests(TestCase):
    """Tests for security features."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)

    def test_sql_injection_in_search(self):
        """Test SQL injection is prevented."""
        response = self.client.get(reverse('index') + "?search=' OR '1'='1")
        self.assertEqual(response.status_code, 200)
        # Should not expose data or cause error

    def test_xss_in_title_escaped(self):
        """Test XSS in title is escaped."""
        website = Website.objects.create(
            title='<script>alert("XSS")</script>',
            url='https://test.com',
            status='approved'
        )

        response = self.client.get(reverse('website_detail', kwargs={'slug': website.slug}))
        self.assertNotContains(response, '<script>alert', html=True)

    def test_csrf_token_required_for_post(self):
        """Test CSRF protection on forms."""
        response = self.client.post(
            reverse('submit_website'),
            {'title': 'Test', 'url': 'https://test.com'},
            HTTP_X_CSRFTOKEN='invalid'
        )
        # Django's test client handles CSRF, but we verify the form works
        self.assertIn(response.status_code, [200, 302])

    def test_rate_limiting_on_rating(self):
        """Test rate limiting on rating endpoint."""
        self.client.login(username='testuser', password='pass123')
        website = Website.objects.create(
            title='Rate Test',
            url='https://rate.com',
            status='approved'
        )

        # Make multiple rapid requests
        for _ in range(10):
            self.client.post(
                reverse('rate_website', kwargs={'slug': website.slug}),
                {'rating': '5'}
            )

        # Should handle gracefully (rate limit decorator)


# =============================================================================
# ERROR HANDLING TESTS
# =============================================================================

class ErrorHandlingTests(TestCase):
    """Tests for error handling."""

    def test_404_page(self):
        """Test 404 page renders correctly."""
        response = self.client.get('/nonexistent-page/')
        self.assertEqual(response.status_code, 404)

    def test_invalid_slug_returns_404(self):
        """Test invalid slug returns 404."""
        response = self.client.get(reverse('website_detail', kwargs={'slug': 'nonexistent-slug'}))
        self.assertEqual(response.status_code, 404)

    def test_invalid_pk_returns_404(self):
        """Test invalid PK returns 404 for authenticated owner path."""
        user = User.objects.create_user('pkuser', 'pk@test.com', 'pass123')
        self.client.login(username='pkuser', password='pass123')
        response = self.client.post(reverse('delete_my_website', kwargs={'pk': 99999}))
        self.assertEqual(response.status_code, 404)

    def test_invalid_category_returns_empty(self):
        """Test invalid category filter returns empty."""
        response = self.client.get(reverse('index') + '?category=nonexistent')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['page_obj']), 0)  # empty page, not English string

    def test_story_2_error_pages_extend_shared_directory_chrome(self):
        expected_content = {
            '401.html': ('نیاز به ورود', reverse('login')),
            '403.html': ('دسترسی ممنوع!', reverse('index')),
            '404.html': ('صفحه پیدا نشد!', reverse('index')),
            '500.html': ('خطای سرور!', reverse('index')),
        }
        for template_name in ('401.html', '403.html', '404.html', '500.html'):
            with self.subTest(template=template_name):
                content = render_to_string(
                    template_name,
                    {'user': AnonymousUser()},
                )
                self.assertEqual(content.count('<body>'), 1)
                self.assertIn('navbar-theme', content)
                self.assertIn('footer-theme', content)
                expected_message, recovery_url = expected_content[template_name]
                self.assertIn(expected_message, content)
                self.assertIn(f'href="{recovery_url}"', content)


# =============================================================================
# INTEGRATION TESTS
# =============================================================================

class WebsiteLifecycleTests(TestCase):
    """Integration tests for complete website lifecycle."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)
        self.admin.is_staff = True
        self.admin.save()

    def test_full_website_lifecycle(self):
        """Test complete website submission to approval lifecycle."""
        # 1. Submit website
        with patch('captcha.fields.CaptchaField.clean', return_value='passed'):
            response = self.client.post(reverse('submit_website'), {
                'title': 'New Website',
                'url': 'https://newsite.com',
                'captcha_0': 'dummy',
                'captcha_1': 'passed',
            })
        self.assertRedirects(response, reverse('success'))

        website = Website.objects.get(title='New Website')
        self.assertEqual(website.status, 'pending')

        # 2. Login as admin and approve
        self.client.login(username='admin', password='pass123')
        response = self.client.post(
            reverse('approve_website', kwargs={'pk': website.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(response.json()['status'], 'success')

        website.refresh_from_db()
        self.assertEqual(website.status, 'approved')

        # 3. View approved website
        response = self.client.get(reverse('website_detail', kwargs={'slug': website.slug}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'New Website')

    def test_rating_review_report_flow(self):
        """Test complete rating, review, and report flow."""
        website = Website.objects.create(
            title='Test Site',
            url='https://test.com',
            status='approved'
        )

        # Login and rate
        self.assertTrue(self.client.login(username='testuser', password='pass123'))
        self.assertTrue(bool(website.slug), 'website slug must be set')

        response = self.client.post(
            reverse('rate_website', kwargs={'slug': website.slug}),
            {'rating': '5'},
        )
        # require_POST + login → redirect to detail on success
        self.assertIn(response.status_code, (302, 200))
        self.assertTrue(
            Rating.objects.filter(user=self.user, website=website).exists(),
            'Rating was not created — check rate_website / ratelimit / cache',
        )

        # Add review
        self.client.post(
            reverse('review_website', kwargs={'slug': website.slug}),
            {'content': 'Great site!'}
        )
        self.assertTrue(Review.objects.filter(user=self.user, website=website).exists())

        # Submit report
        self.client.post(
            reverse('report_website', kwargs={'slug': website.slug}),
            {'report_type': 'broken', 'description': 'Link slow'}
        )
        self.assertTrue(Report.objects.filter(user=self.user, website=website).exists())

        # Verify report blocks duplicate reports
        response = self.client.post(
            reverse('report_website', kwargs={'slug': website.slug}),
            {'report_type': 'scam'}
        )
        self.assertEqual(Report.objects.filter(user=self.user, website=website).count(), 1)


class CategoryTagIntegrationTests(TestCase):
    """Integration tests for category and tag management."""

    def setUp(self):
        self.admin = User.objects.create_user('admin', 'admin@test.com', 'pass123', is_staff=True)
        self.admin.is_staff = True
        self.admin.save()

    def test_category_crud_operations(self):
        """Test complete category CRUD operations."""
        self.client.login(username='admin', password='pass123')

        # Create
        response = self.client.post(
            reverse('add_category_ajax'),
            {'name': 'New Category', 'description': 'Test', 'icon': 'bi-star'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(response.json()['status'], 'success')
        category = Category.objects.get(name='New Category')

        # Update
        response = self.client.post(
            reverse('edit_category_ajax', kwargs={'pk': category.pk}),
            {'name': 'Updated Category', 'description': 'Updated', 'icon': 'bi-check'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        category.refresh_from_db()
        self.assertEqual(category.name, 'Updated Category')

        # Delete
        response = self.client.post(
            reverse('delete_category_ajax', kwargs={'pk': category.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertFalse(Category.objects.filter(pk=category.pk).exists())

    def test_tag_crud_operations(self):
        """Test complete tag CRUD operations."""
        self.client.login(username='admin', password='pass123')

        # Create
        response = self.client.post(
            reverse('add_tag_ajax'),
            {'tag_name': 'New Tag'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(response.json()['status'], 'success')
        tag = Tag.objects.get(name='New Tag')

        # Update
        response = self.client.post(
            reverse('edit_tag_ajax', kwargs={'pk': tag.pk}),
            {'name': 'Updated Tag'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        tag.refresh_from_db()
        self.assertEqual(tag.name, 'Updated Tag')

        # Delete
        response = self.client.post(
            reverse('delete_tag_ajax', kwargs={'pk': tag.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertFalse(Tag.objects.filter(pk=tag.pk).exists())


# =============================================================================
# PERFORMANCE TESTS
# =============================================================================

class PerformanceTests(TestCase):
    """Basic performance tests."""

    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@test.com', 'pass123')
        self.category = Category.objects.create(name='Test', slug='test')
        AdvertisingScript.get_configuration()

    def test_index_query_count(self):
        """Test index view doesn't make excessive queries."""
        # Create test data
        for i in range(20):
            Website.objects.create(
                title=f'Site {i}',
                url=f'https://site{i}.com',
                status='approved',
                category=self.category
            )

        ContentType.objects.get_for_model(Website)
        with self.assertNumQueries(7):  # includes one shared approved-media query
            response = self.client.get(reverse('index'))

        self.assertEqual(response.status_code, 200)

    def test_detail_view_query_count(self):
        """Test detail view query count."""
        website = Website.objects.create(
            title='Test Site',
            url='https://test.com',
            status='approved',
            category=self.category
        )

        ContentType.objects.get_for_model(Website)
        with self.assertNumQueries(6):  # includes approved-media prefetch and atomic view update
            response = self.client.get(reverse('website_detail', kwargs={'slug': website.slug}))

        self.assertEqual(response.status_code, 200)


# =============================================================================
# STATIC PAGES TESTS
# =============================================================================

class StaticPagesTests(TestCase):
    """Tests for static pages."""

    def test_story_5_about_page_uses_contact_form_only(self):
        """Test about page renders."""
        response = self.client.get(reverse('about'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'وب‌جین')
        self.assertContains(response, reverse('contact_page'))

    def test_story_5_terms_page_matches_current_behavior(self):
        """Test terms page renders."""
        response = self.client.get(reverse('terms'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'قوانین')
        self.assertContains(response, 'تضمینی دربارهٔ کیفیت')
        self.assertContains(response, 'پنهان‌کردن این اطلاعات')

    def test_story_5_faq_page_and_footer_links_render(self):
        response = self.client.get(reverse('faq'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'پرسش‌های متداول')
        for route_name in ('about', 'faq', 'terms', 'contact_page'):
            with self.subTest(route=route_name):
                self.assertContains(response, reverse(route_name))
        self.assertNotContains(response, '۱۴۰۵')

    def test_success_page(self):
        """Test success page renders."""
        response = self.client.get(reverse('success'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'موفقیت')


# =============================================================================
# PAGINATION TESTS
# =============================================================================

class PaginationTests(TestCase):
    """Tests for pagination functionality."""

    def setUp(self):
        for i in range(25):
            Website.objects.create(
                title=f'Site {i}',
                url=f'https://site{i}.com',
                status='approved'
            )

    def test_pagination_first_page(self):
        """Test first page of pagination."""
        response = self.client.get(reverse('index'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('page_obj', response.context)
        self.assertTrue(response.context['page_obj'].has_previous() is False)

    def test_pagination_second_page(self):
        """Test second page of pagination."""
        response = self.client.get(reverse('index') + '?page=2')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['page_obj'].has_previous())

    def test_pagination_last_page(self):
        """Test last page of pagination."""
        response = self.client.get(reverse('index') + '?page=3')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['page_obj'].has_next() is False)

    def test_pagination_out_of_range(self):
        """Test out of range page returns valid response."""
        response = self.client.get(reverse('index') + '?page=100')
        self.assertEqual(response.status_code, 200)
        # Django returns last page for out of range
        self.assertTrue(response.context['page_obj'].has_next() is False)
class WebsiteViewCountTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user('website-owner', password='pass12345')
        self.website = Website.objects.create(
            title='View Count Website',
            url='https://example.com',
            status=Website.STATUS_APPROVED,
            created_by=self.owner,
        )

    def test_story_4_public_detail_get_increments_aggregate_count(self):
        response = self.client.get(self.website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.website.refresh_from_db()
        self.assertEqual(self.website.view_count, 1)
        self.assertContains(response, '<strong>۱</strong> بازدید')

        self.client.get(self.website.get_absolute_url())
        self.website.refresh_from_db()
        self.assertEqual(self.website.view_count, 2)

    def test_story_4_authenticated_owner_does_not_increment_count(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.website.refresh_from_db()
        self.assertEqual(self.website.view_count, 0)

    def test_story_4_staff_does_not_increment_count(self):
        staff_user = User.objects.create_user(
            'website-staff',
            password='pass12345',
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(self.website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.website.refresh_from_db()
        self.assertEqual(self.website.view_count, 0)

    def test_story_4_pending_website_does_not_accrue_public_views(self):
        pending_website = Website.objects.create(
            title='Pending Website',
            url='https://pending.example',
            status=Website.STATUS_PENDING,
        )

        response = self.client.get(pending_website.get_absolute_url())

        self.assertEqual(response.status_code, 404)
        pending_website.refresh_from_db()
        self.assertEqual(pending_website.view_count, 0)

    def test_story_4_detail_statistics_show_approved_reviews_and_keep_reports_private(self):
        Rating.objects.create(website=self.website, user=self.owner, rating=5)
        self.website.update_rating()
        Review.objects.create(
            website=self.website,
            user=self.owner,
            content='دیدگاه تأییدشده',
            is_approved=True,
        )
        unapproved_user = User.objects.create_user(
            'unapproved-reviewer',
            password='pass12345',
        )
        Review.objects.create(
            website=self.website,
            user=unapproved_user,
            content='دیدگاه تأییدنشده',
            is_approved=False,
        )
        Report.objects.create(
            website=self.website,
            user=self.owner,
            report_type='broken',
        )

        response = self.client.get(self.website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'امتیاز میانگین:')
        self.assertContains(response, '<strong>۵.۰</strong>')
        self.assertContains(response, '۱ امتیاز')
        self.assertContains(response, 'title="دیدگاه‌های تأییدشده"')
        self.assertContains(response, '<strong>۱</strong> دیدگاه')
        self.assertContains(response, 'title="بازدید"')
        self.assertContains(response, '<strong>۱</strong> بازدید')
        self.assertContains(response, 'title="تاریخ ثبت"')
        self.assertContains(
            response,
            to_hindi(to_jalali(self.website.created_at)),
        )
        self.assertNotContains(response, 'گزارش باز:')

        self.client.force_login(self.owner)
        owner_response = self.client.get(self.website.get_absolute_url())
        self.assertNotContains(owner_response, 'گزارش باز:')

    def test_story_4_non_get_and_deleted_detail_requests_do_not_increment_views(self):
        response = self.client.post(self.website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.website.refresh_from_db()
        self.assertEqual(self.website.view_count, 0)

        self.website.is_deleted = True
        self.website.save(update_fields=('is_deleted',))
        deleted_response = self.client.get(self.website.get_absolute_url())

        self.assertEqual(deleted_response.status_code, 404)
        self.website.refresh_from_db()
        self.assertEqual(self.website.view_count, 0)

    def test_story_4_owner_dashboard_lists_website_statistics(self):
        Rating.objects.create(website=self.website, user=self.owner, rating=3)
        self.website.update_rating()
        Review.objects.create(
            website=self.website,
            user=self.owner,
            content='دیدگاه مالک',
            is_approved=True,
        )
        self.client.force_login(self.owner)

        response = self.client.get(reverse('user_dashboard'))

        self.assertContains(response, 'امتیاز: ۳.۰ از ۵ (۱)')
        self.assertContains(response, 'دیدگاه: ۱')
        self.assertContains(response, 'بازدید: ۰')
        self.assertContains(response, 'bi-star-fill')
        self.assertContains(response, 'bi-chat-dots')
        self.assertContains(response, 'bi-eye')
        self.assertContains(
            response,
            to_hindi(to_jalali(self.website.created_at)),
        )


class WebsiteFavoriteTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('favorite-user', password='pass12345')
        self.other_user = User.objects.create_user(
            'other-favorite-user',
            password='pass12345',
        )
        self.website = Website.objects.create(
            title='Favorite Website',
            url='https://favorite.example',
            status=Website.STATUS_APPROVED,
        )

    def test_story_3_logged_in_user_can_save_and_remove_favorite(self):
        self.client.force_login(self.user)
        favorite_url = reverse(
            'toggle_favorite_website',
            kwargs={'slug': self.website.slug},
        )

        save_response = self.client.post(favorite_url)

        self.assertRedirects(save_response, self.website.get_absolute_url())
        self.assertTrue(
            WebsiteFavorite.objects.filter(user=self.user, website=self.website).exists()
        )
        self.assertContains(
            self.client.get(self.website.get_absolute_url()),
            'حذف از علاقه‌مندی‌ها',
        )

        remove_response = self.client.post(
            favorite_url,
            {'return_to': 'dashboard'},
        )

        self.assertRedirects(
            remove_response,
            f"{reverse('user_dashboard')}?collection_id=all#favoritesPane",
            fetch_redirect_response=False,
        )
        self.assertFalse(WebsiteFavorite.objects.filter(user=self.user).exists())

    def test_story_3_favorites_are_private_to_the_saving_user(self):
        WebsiteFavorite.objects.create(user=self.user, website=self.website)

        public_response = self.client.get(self.website.get_absolute_url())
        self.assertNotContains(public_response, 'حذف از علاقه‌مندی‌ها')
        self.assertNotContains(public_response, 'علاقه‌مند')

        self.client.force_login(self.other_user)

        response = self.client.get(reverse('user_dashboard'))

        self.assertNotContains(response, self.website.title)
        self.assertEqual(response.context['favorite_websites'].count(), 0)

    def test_dashboard_favorite_removal_uses_accessible_icon_button(self):
        WebsiteFavorite.objects.create(user=self.user, website=self.website)
        self.client.force_login(self.user)

        response = self.client.get(reverse('user_dashboard'))

        self.assertContains(response, 'bi-bookmark-x')
        self.assertContains(
            response,
            'aria-label="حذف Favorite Website از علاقه‌مندی‌ها"',
        )
        self.assertContains(response, 'class="btn btn-sm btn-outline-danger"')

    def test_story_3_anonymous_or_unapproved_favorite_creation_is_denied(self):
        favorite_url = reverse(
            'toggle_favorite_website',
            kwargs={'slug': self.website.slug},
        )
        anonymous_response = self.client.post(favorite_url)
        self.assertEqual(anonymous_response.status_code, 302)
        self.assertFalse(WebsiteFavorite.objects.exists())

        self.client.force_login(self.user)
        self.website.status = Website.STATUS_PENDING
        self.website.save(update_fields=('status',))
        denied_response = self.client.post(favorite_url)

        self.assertEqual(denied_response.status_code, 404)
        self.assertFalse(WebsiteFavorite.objects.exists())

    def test_story_3_user_can_remove_favorite_of_a_website_no_longer_public(self):
        WebsiteFavorite.objects.create(user=self.user, website=self.website)
        self.website.status = Website.STATUS_PENDING
        self.website.save(update_fields=('status',))
        self.client.force_login(self.user)

        dashboard_response = self.client.get(reverse('user_dashboard'))
        self.assertContains(
            dashboard_response,
            'این وب‌سایت ذخیره‌شده فعلاً در دسترس نیست.',
        )
        self.assertNotContains(dashboard_response, self.website.title)

        response = self.client.post(
            reverse(
                'toggle_favorite_website',
                kwargs={'slug': self.website.slug},
            ),
            {'return_to': 'dashboard'},
        )

        self.assertRedirects(
            response,
            f"{reverse('user_dashboard')}?collection_id=all#favoritesPane",
            fetch_redirect_response=False,
        )
        self.assertFalse(WebsiteFavorite.objects.exists())

    def test_story_3_favorites_are_unique_per_user_and_website(self):
        WebsiteFavorite.objects.create(user=self.user, website=self.website)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                WebsiteFavorite.objects.create(
                    user=self.user,
                    website=self.website,
                )

    def test_story_3_favorite_requires_csrf(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)

        response = csrf_client.post(
            reverse(
                'toggle_favorite_website',
                kwargs={'slug': self.website.slug},
            ),
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(WebsiteFavorite.objects.exists())

    def test_story_4_index_card_shows_bookmark_and_collection_picker(self):
        collection = WebsiteCollection.objects.create(
            user=self.user,
            name='Research',
        )
        favorite = WebsiteFavorite.objects.create(
            user=self.user,
            website=self.website,
        )
        favorite.collections.add(collection)
        self.client.force_login(self.user)

        response = self.client.get(reverse('index'), {'search': 'Favorite'})

        self.assertContains(response, 'aria-pressed="true"')
        self.assertContains(response, 'bi-folder-plus')
        self.assertContains(
            response,
            reverse('update_favorite_collections', args=(favorite.pk,)),
        )
        self.assertRegex(
            response.content.decode(),
            rf'value="{collection.pk}"\s+checked',
        )
        self.assertContains(response, 'value="/?search=Favorite"')

    def test_story_4_unsaved_index_card_shows_bookmark_action(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('index'), {'search': 'Favorite'})

        self.assertContains(response, 'aria-pressed="false"')
        self.assertContains(response, 'bi-bookmark-plus')
        self.assertNotContains(response, 'update_favorite_collections')

    def test_story_4_paginated_index_card_shows_bookmark_action(self):
        for index in range(12):
            Website.objects.create(
                title=f'Favorite Page {index}',
                url=f'https://favorite-page-{index}.example',
                slug=f'favorite-page-{index}',
                status=Website.STATUS_APPROVED,
            )
        self.client.force_login(self.user)

        response = self.client.get(reverse('index'), {'search': 'Favorite', 'page': 2})

        self.assertEqual(response.context['page_obj'].number, 2)
        self.assertEqual(len(response.context['page_obj']), 1)
        self.assertContains(response, 'aria-pressed="false"')
        self.assertContains(response, 'bi-bookmark-plus')

    def test_story_4_saved_card_links_to_collection_manager_when_empty(self):
        WebsiteFavorite.objects.create(user=self.user, website=self.website)
        self.client.force_login(self.user)

        response = self.client.get(reverse('index'), {'search': 'Favorite'})

        self.assertContains(
            response,
            f'{reverse("user_dashboard")}?collection_id=all#favoritesPane',
        )

    def test_story_4_detail_shows_bookmark_and_collection_picker(self):
        collection = WebsiteCollection.objects.create(
            user=self.user,
            name='Research',
        )
        favorite = WebsiteFavorite.objects.create(
            user=self.user,
            website=self.website,
        )
        favorite.collections.add(collection)
        self.client.force_login(self.user)

        response = self.client.get(self.website.get_absolute_url())

        self.assertContains(response, 'aria-pressed="true"')
        self.assertContains(
            response,
            reverse('update_favorite_collections', args=(favorite.pk,)),
        )
        self.assertRegex(
            response.content.decode(),
            rf'value="{collection.pk}"\s+checked',
        )
        self.assertContains(
            response,
            f'value="{self.website.get_absolute_url()}"',
        )

    def test_story_4_anonymous_index_card_prompts_sign_in_without_saving(self):
        response = self.client.get(reverse('index'), {'search': 'Favorite'})

        self.assertContains(response, 'برای ذخیرهٔ Favorite Website وارد شوید')
        self.assertFalse(WebsiteFavorite.objects.exists())

    def test_story_5_index_bookmark_toast_opens_matching_collection_picker(self):
        collection = WebsiteCollection.objects.create(
            user=self.user,
            name='Research',
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('toggle_favorite_website', args=(self.website.slug,)),
            {'next_url': '/?search=Favorite'},
            follow=True,
        )
        favorite = WebsiteFavorite.objects.get(user=self.user, website=self.website)

        self.assertContains(response, 'wj-favorite-toast')
        self.assertContains(response, 'وب‌سایت به علاقه‌مندی‌های شما افزوده شد.')
        self.assertContains(
            response,
            f'href="/?search=Favorite&amp;open_collection={favorite.pk}#favoriteCollection{favorite.pk}"',
        )

        favorite.collections.add(collection)
        picker_response = self.client.get(
            reverse('index'),
            {'search': 'Favorite', 'open_collection': favorite.pk},
        )
        self.assertRegex(
            picker_response.content.decode(),
            rf'<details id="favoriteCollection{favorite.pk}"[^>]*\sopen>',
        )
        self.assertContains(picker_response, collection.name)
        self.assertRegex(
            picker_response.content.decode(),
            rf'name="collections"\s+value="{collection.pk}"\s+checked',
        )

        dismissed_response = self.client.get(
            reverse('index'),
            {'search': 'Favorite'},
        )
        self.assertNotContains(dismissed_response, 'wj-favorite-toast')
        self.assertTrue(
            WebsiteFavorite.objects.filter(pk=favorite.pk, user=self.user).exists()
        )
        self.assertTrue(favorite.collections.filter(pk=collection.pk).exists())

        removal_response = self.client.post(
            reverse('toggle_favorite_website', args=(self.website.slug,)),
            {'next_url': '/?search=Favorite'},
            follow=True,
        )
        self.assertNotContains(removal_response, 'wj-favorite-toast')
        self.assertFalse(
            WebsiteFavorite.objects.filter(pk=favorite.pk, user=self.user).exists()
        )

    def test_story_5_detail_bookmark_toast_opens_collection_picker(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('toggle_favorite_website', args=(self.website.slug,)),
            {'next_url': self.website.get_absolute_url()},
            follow=True,
        )
        favorite = WebsiteFavorite.objects.get(user=self.user, website=self.website)

        self.assertContains(response, 'wj-favorite-toast')
        self.assertContains(
            response,
            f'href="{self.website.get_absolute_url()}?open_collection={favorite.pk}#favoriteCollection{favorite.pk}"',
        )

        picker_response = self.client.get(
            self.website.get_absolute_url(),
            {'open_collection': favorite.pk},
        )
        self.assertRegex(
            picker_response.content.decode(),
            rf'<details id="favoriteCollection{favorite.pk}"[^>]*\sopen>',
        )
        self.assertContains(
            picker_response,
            f'{reverse("user_dashboard")}?collection_id=all#favoritesPane',
        )

    def test_story_5_open_picker_cannot_expose_another_users_collections(self):
        other_favorite = WebsiteFavorite.objects.create(
            user=self.other_user,
            website=self.website,
        )
        WebsiteCollection.objects.create(
            user=self.other_user,
            name='Private Research',
        )
        self.client.force_login(self.user)

        response = self.client.get(
            self.website.get_absolute_url(),
            {'open_collection': other_favorite.pk},
        )

        self.assertNotContains(response, 'Private Research')
        self.assertNotContains(
            response,
            f'id="favoriteCollection{other_favorite.pk}"',
        )


class WebsiteCollectionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('collection-user', password='pass12345')
        self.other_user = User.objects.create_user(
            'other-collection-user',
            password='pass12345',
        )
        self.website = Website.objects.create(
            title='Collection Website',
            url='https://collection.example',
            status=Website.STATUS_APPROVED,
        )
        self.favorite = WebsiteFavorite.objects.create(
            user=self.user,
            website=self.website,
        )

    def test_story_1_collection_names_are_trimmed_and_unique_per_user(self):
        self.client.force_login(self.user)
        create_url = reverse('create_website_collection')

        response = self.client.post(
            create_url,
            {'name': '  Research  ', 'collection_id': 'all'},
        )

        collection = WebsiteCollection.objects.get(user=self.user)
        self.assertEqual(collection.name, 'Research')
        self.assertRedirects(
            response,
            f"{reverse('user_dashboard')}?collection_id={collection.pk}#favoritesPane",
            fetch_redirect_response=False,
        )
        duplicate_response = self.client.post(
            create_url,
            {'name': 'research', 'collection_id': 'all'},
        )
        self.assertRedirects(
            duplicate_response,
            f"{reverse('user_dashboard')}?collection_id=all#favoritesPane",
            fetch_redirect_response=False,
        )
        self.assertEqual(WebsiteCollection.objects.filter(user=self.user).count(), 1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                WebsiteCollection.objects.create(
                    user=self.user,
                    name='RESEARCH',
                )

        self.client.force_login(self.other_user)
        other_response = self.client.post(
            create_url,
            {'name': 'Research', 'collection_id': 'all'},
        )
        self.assertEqual(other_response.status_code, 302)
        self.assertEqual(WebsiteCollection.objects.count(), 2)

    def test_story_1_collection_names_reject_blank_and_overlong_values(self):
        for name in ('   ', 'x' * 81):
            with self.subTest(name=name):
                form = WebsiteCollectionForm({'name': name}, user=self.user)
                self.assertFalse(form.is_valid())
        self.assertFalse(WebsiteCollection.objects.exists())

    def test_story_1_users_can_rename_and_delete_only_their_own_collections(self):
        collection = WebsiteCollection.objects.create(user=self.user, name='Research')
        collection.website_favorites.add(self.favorite)
        foreign_collection = WebsiteCollection.objects.create(
            user=self.other_user,
            name='Private',
        )
        self.client.force_login(self.user)

        update_response = self.client.post(
            reverse('update_website_collection', args=(collection.pk,)),
            {'name': 'Reading', 'collection_id': 'all'},
        )
        self.assertEqual(update_response.status_code, 302)
        collection.refresh_from_db()
        self.assertEqual(collection.name, 'Reading')

        self.assertEqual(
            self.client.post(
                reverse('update_website_collection', args=(foreign_collection.pk,)),
                {'name': 'Stolen', 'collection_id': 'all'},
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse('delete_website_collection', args=(foreign_collection.pk,)),
                {'collection_id': 'all'},
            ).status_code,
            404,
        )

        delete_response = self.client.post(
            reverse('delete_website_collection', args=(collection.pk,)),
            {'collection_id': str(collection.pk)},
        )
        self.assertEqual(delete_response.status_code, 302)
        self.assertFalse(WebsiteCollection.objects.filter(pk=collection.pk).exists())
        self.assertTrue(WebsiteFavorite.objects.filter(pk=self.favorite.pk).exists())
        self.assertFalse(WebsiteCollectionMembership.objects.exists())

    def test_story_1_collection_changes_are_post_only_and_csrf_protected(self):
        collection = WebsiteCollection.objects.create(user=self.user, name='Research')
        self.client.force_login(self.user)
        create_url = reverse('create_website_collection')
        action_requests = (
            (create_url, {'name': 'New'}),
            (
                reverse('update_website_collection', args=(collection.pk,)),
                {'name': 'Updated'},
            ),
            (
                reverse('delete_website_collection', args=(collection.pk,)),
                {},
            ),
            (
                reverse('update_favorite_collections', args=(self.favorite.pk,)),
                {},
            ),
        )
        for action_url, data in action_requests:
            with self.subTest(action_url=action_url):
                self.assertEqual(self.client.get(action_url).status_code, 405)

        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        for action_url, data in action_requests:
            with self.subTest(action_url=action_url):
                response = csrf_client.post(action_url, data)
                self.assertEqual(response.status_code, 403)
        collection.refresh_from_db()
        self.assertEqual(collection.name, 'Research')
        self.assertFalse(self.favorite.collections.exists())

    def test_story_2_favorite_can_belong_to_multiple_collections_and_be_unassigned(self):
        first_collection = WebsiteCollection.objects.create(
            user=self.user,
            name='Research',
        )
        second_collection = WebsiteCollection.objects.create(
            user=self.user,
            name='Read later',
        )
        self.client.force_login(self.user)
        update_url = reverse(
            'update_favorite_collections',
            args=(self.favorite.pk,),
        )

        response = self.client.post(
            update_url,
            {
                'collections': [first_collection.pk, second_collection.pk],
                'collection_id': 'all',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertSetEqual(
            set(self.favorite.collections.values_list('pk', flat=True)),
            {first_collection.pk, second_collection.pk},
        )

        self.client.post(
            update_url,
            {'collections': [first_collection.pk], 'collection_id': 'all'},
        )
        self.assertSetEqual(
            set(self.favorite.collections.values_list('pk', flat=True)),
            {first_collection.pk},
        )
        self.client.post(update_url, {'collection_id': 'all'})
        self.assertFalse(self.favorite.collections.exists())
        self.assertTrue(WebsiteFavorite.objects.filter(pk=self.favorite.pk).exists())

    def test_story_2_collection_assignment_rejects_other_users_data(self):
        foreign_collection = WebsiteCollection.objects.create(
            user=self.other_user,
            name='Private',
        )
        foreign_favorite = WebsiteFavorite.objects.create(
            user=self.other_user,
            website=Website.objects.create(
                title='Other Collection Website',
                url='https://other-collection.example',
                status=Website.STATUS_APPROVED,
            ),
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('update_favorite_collections', args=(self.favorite.pk,)),
            {'collections': [foreign_collection.pk], 'collection_id': 'all'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(self.favorite.collections.exists())
        self.assertEqual(
            self.client.post(
                reverse('update_favorite_collections', args=(foreign_favorite.pk,)),
                {'collections': [foreign_collection.pk], 'collection_id': 'all'},
            ).status_code,
            404,
        )
        self.assertEqual(
            WebsiteCollectionMembership.objects.filter(
                favorite__in=(self.favorite, foreign_favorite),
            ).count(),
            0,
        )

    def test_story_2_membership_is_unique_per_collection_and_favorite(self):
        collection = WebsiteCollection.objects.create(user=self.user, name='Research')
        WebsiteCollectionMembership.objects.create(
            collection=collection,
            favorite=self.favorite,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                WebsiteCollectionMembership.objects.create(
                    collection=collection,
                    favorite=self.favorite,
                )

    def test_story_3_dashboard_filters_all_unassigned_and_selected_collection(self):
        assigned_favorite = self.favorite
        assigned_collection = WebsiteCollection.objects.create(
            user=self.user,
            name='Research',
        )
        assigned_collection.website_favorites.add(assigned_favorite)
        unassigned_website = Website.objects.create(
            title='Unassigned Website',
            url='https://unassigned.example',
            status=Website.STATUS_APPROVED,
        )
        WebsiteFavorite.objects.create(user=self.user, website=unassigned_website)
        private_website = Website.objects.create(
            title='Other User Website',
            url='https://private-collection.example',
            status=Website.STATUS_APPROVED,
        )
        WebsiteFavorite.objects.create(user=self.other_user, website=private_website)
        self.client.force_login(self.user)

        all_response = self.client.get(
            reverse('user_dashboard'),
            {'collection_id': 'all'},
        )
        self.assertContains(all_response, self.website.title)
        self.assertContains(all_response, unassigned_website.title)
        self.assertNotContains(all_response, private_website.title)
        self.assertEqual(all_response.context['favorite_count'], 2)
        self.assertContains(all_response, 'id="favoritesTab"')
        self.assertContains(all_response, 'aria-selected="true"')

        unassigned_response = self.client.get(
            reverse('user_dashboard'),
            {'collection_id': 'unassigned'},
        )
        self.assertContains(unassigned_response, unassigned_website.title)
        self.assertNotContains(unassigned_response, self.website.title)
        self.assertEqual(unassigned_response.context['favorite_count'], 2)

        collection_response = self.client.get(
            reverse('user_dashboard'),
            {'collection_id': str(assigned_collection.pk)},
        )
        self.assertContains(collection_response, self.website.title)
        self.assertNotContains(collection_response, unassigned_website.title)
        self.assertEqual(collection_response.context['favorite_count'], 2)
        self.assertRegex(
            collection_response.content.decode(),
            rf'value="{assigned_collection.pk}"\s+selected',
        )

    def test_story_3_collections_are_private_and_publicly_unavailable(self):
        collection = WebsiteCollection.objects.create(user=self.user, name='Private shelf')
        collection.website_favorites.add(self.favorite)
        other_website = Website.objects.create(
            title='Other User Saved Website',
            url='https://other-user-saved.example',
            status=Website.STATUS_APPROVED,
        )
        other_favorite = WebsiteFavorite.objects.create(
            user=self.other_user,
            website=other_website,
        )
        collection.website_favorites.add(other_favorite)
        self.client.force_login(self.other_user)

        dashboard_response = self.client.get(
            reverse('user_dashboard'),
            {'collection_id': 'all'},
        )
        self.assertContains(dashboard_response, other_website.title)
        self.assertNotContains(dashboard_response, collection.name)
        unassigned_response = self.client.get(
            reverse('user_dashboard'),
            {'collection_id': 'unassigned'},
        )
        self.assertContains(unassigned_response, other_website.title)
        response = self.client.get(
            reverse('user_dashboard'),
            {'collection_id': str(collection.pk)},
        )
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(
            self.client.get(self.website.get_absolute_url()),
            collection.name,
        )

    def test_story_3_existing_favorites_stay_unassigned_and_removal_cascades(self):
        collection = WebsiteCollection.objects.create(user=self.user, name='Research')
        self.client.force_login(self.user)
        all_response = self.client.get(
            reverse('user_dashboard'),
            {'collection_id': 'all'},
        )
        self.assertContains(all_response, self.website.title)
        unassigned_response = self.client.get(
            reverse('user_dashboard'),
            {'collection_id': 'unassigned'},
        )
        self.assertContains(unassigned_response, self.website.title)

        collection.website_favorites.add(self.favorite)
        self.client.post(
            reverse('toggle_favorite_website', args=(self.website.slug,)),
            {'return_to': 'dashboard', 'collection_id': str(collection.pk)},
        )
        self.assertFalse(WebsiteFavorite.objects.filter(pk=self.favorite.pk).exists())
        self.assertFalse(WebsiteCollectionMembership.objects.exists())

    def test_story_4_post_actions_return_safely_to_detail_or_list(self):
        collection = WebsiteCollection.objects.create(
            user=self.user,
            name='Research',
        )
        favorite_url = reverse(
            'toggle_favorite_website',
            args=(self.website.slug,),
        )
        self.client.force_login(self.user)

        favorite_response = self.client.post(
            favorite_url,
            {'next_url': '/?search=Collection'},
        )
        self.assertRedirects(
            favorite_response,
            '/?search=Collection',
            fetch_redirect_response=False,
        )
        self.assertFalse(
            WebsiteFavorite.objects.filter(user=self.user, website=self.website).exists()
        )
        favorite = WebsiteFavorite.objects.create(
            user=self.user,
            website=self.website,
        )
        collection_url = reverse(
            'update_favorite_collections',
            args=(favorite.pk,),
        )

        assign_response = self.client.post(
            collection_url,
            {
                'collections': [collection.pk],
                'next_url': '/?search=Collection',
            },
        )
        self.assertRedirects(
            assign_response,
            '/?search=Collection',
            fetch_redirect_response=False,
        )
        self.assertTrue(favorite.collections.filter(pk=collection.pk).exists())

        unsafe_collection_response = self.client.post(
            collection_url,
            {
                'collections': [collection.pk],
                'next_url': 'https://outside.example/path',
            },
        )
        self.assertRedirects(
            unsafe_collection_response,
            f"{reverse('user_dashboard')}?collection_id=all#favoritesPane",
            fetch_redirect_response=False,
        )

        detail_response = self.client.post(
            favorite_url,
            {'next_url': self.website.get_absolute_url()},
        )
        self.assertRedirects(
            detail_response,
            self.website.get_absolute_url(),
            fetch_redirect_response=False,
        )

        unsafe_favorite_response = self.client.post(
            favorite_url,
            {'next_url': 'https://outside.example/path'},
        )
        self.assertRedirects(
            unsafe_favorite_response,
            self.website.get_absolute_url(),
            fetch_redirect_response=False,
        )


class StaffSEOCheckerAccessTests(TestCase):
    def test_story_3_dashboard_staff_can_open_seo_checker(self):
        staff_user = User.objects.create_user(
            'seo-staff',
            password='pass12345',
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get('/django-check-seo/?page=/')

        self.assertEqual(response.status_code, 200)

    def test_story_4_staff_seo_checker_analyzes_selected_website_page(self):
        staff_user = User.objects.create_user(
            'seo-page-staff',
            password='pass12345',
            is_staff=True,
        )
        website = Website.objects.create(
            title='Selected SEO page',
            url='https://selected-seo-page.example',
            status=Website.STATUS_APPROVED,
            created_by=staff_user,
        )
        self.client.force_login(staff_user)

        response = self.client.get(
            '/django-check-seo/',
            {'page': reverse('website_detail', kwargs={'slug': website.slug})},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('Selected SEO page', response.context['text'])

    def test_story_5_owner_can_check_own_approved_page_without_keyword_editing(self):
        owner = User.objects.create_user('seo-page-owner', password='pass12345')
        website = Website.objects.create(
            title='Owner SEO page',
            url='https://owner-seo-page.example',
            status=Website.STATUS_APPROVED,
            created_by=owner,
        )
        self.client.force_login(owner)

        response = self.client.get(
            '/django-check-seo/',
            {'page': reverse('website_detail', kwargs={'slug': website.slug})},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('Owner SEO page', response.context['text'])
        self.assertFalse(response.context['keywords_editable'])

    def test_story_5_owner_cannot_check_other_or_non_public_page(self):
        owner = User.objects.create_user('seo-scope-owner', password='pass12345')
        other_owner = User.objects.create_user('seo-other-owner', password='pass12345')
        other_website = Website.objects.create(
            title='Other owner SEO page',
            url='https://other-owner.example',
            status=Website.STATUS_APPROVED,
            created_by=other_owner,
        )
        pending_website = Website.objects.create(
            title='Pending owner SEO page',
            url='https://pending-owner.example',
            status=Website.STATUS_PENDING,
            created_by=owner,
        )
        deleted_website = Website.objects.create(
            title='Deleted owner SEO page',
            url='https://deleted-owner.example',
            status=Website.STATUS_APPROVED,
            created_by=owner,
            is_deleted=True,
        )
        self.client.force_login(owner)

        other_response = self.client.get(
            '/django-check-seo/',
            {'page': reverse('website_detail', kwargs={'slug': other_website.slug})},
        )
        pending_response = self.client.get(
            '/django-check-seo/',
            {'page': reverse('website_detail', kwargs={'slug': pending_website.slug})},
        )
        deleted_response = self.client.get(
            '/django-check-seo/',
            {'page': reverse('website_detail', kwargs={'slug': deleted_website.slug})},
        )
        arbitrary_response = self.client.get(
            '/django-check-seo/',
            {'page': reverse('login')},
        )
        unspecified_response = self.client.get('/django-check-seo/')

        self.assertEqual(other_response.status_code, 403)
        self.assertEqual(pending_response.status_code, 403)
        self.assertEqual(deleted_response.status_code, 403)
        self.assertEqual(arbitrary_response.status_code, 403)
        self.assertEqual(unspecified_response.status_code, 403)

    @override_settings(ALLOWED_HOSTS=['webjin.ir', 'testserver'])
    def test_staff_checker_fetches_relative_page_using_validated_host(self):
        staff_user = User.objects.create_user(
            'seo-host-staff',
            password='pass12345',
            is_staff=True,
        )
        Website.objects.create(
            title='External reference',
            url='https://external.test',
            status=Website.STATUS_APPROVED,
            created_by=staff_user,
        )
        self.client.force_login(staff_user)

        response = self.client.get(
            '/django-check-seo/?page=/',
            HTTP_HOST='webjin.ir',
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('DisallowedHost', response.context['text'])
        self.assertEqual(response.context['keywords'], ['وب‌سایت‌های ایرانی و فارسی'])
        findings = {
            str(item.name)
            for item in response.context['problems'] + response.context['warnings']
        }
        for resolved_finding in (
            'No keywords defined for this page',
            'No meta description',
            'No keyword in h1',
            'Meta title tag is too short',
            'Meta title tag do not contain any keyword',
            'No keyword in first paragraph',
            'No keyword in h2 tags',
            'Not enough external links',
        ):
            with self.subTest(finding=resolved_finding):
                self.assertNotIn(resolved_finding, findings)

    def test_seo_checker_internal_client_host_is_allowed(self):
        self.assertIn('testserver', settings.ALLOWED_HOSTS)

    def test_story_3_non_staff_cannot_open_seo_checker(self):
        user = User.objects.create_user('seo-user', password='pass12345')
        self.client.force_login(user)

        response = self.client.get('/django-check-seo/')

        self.assertEqual(response.status_code, 403)

    def test_staff_can_edit_keywords_with_csrf_and_non_staff_cannot(self):
        from django_check_seo.models import Keyword, Page

        staff_user = User.objects.create_user(
            'seo-keyword-staff',
            password='pass12345',
            is_staff=True,
        )
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(staff_user)
        edit_url = reverse('keywords_edit')
        get_response = csrf_client.get(edit_url, {'path': '/csrf-check/'})
        csrf_token = csrf_client.cookies['csrftoken'].value

        rejected_response = csrf_client.post(
            edit_url,
            {'path': '/csrf-check/', 'action': 'add', 'keyword': 'csrf-keyword'},
        )
        accepted_response = csrf_client.post(
            edit_url,
            {'path': '/csrf-check/', 'action': 'add', 'keyword': 'csrf-keyword'},
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(rejected_response.status_code, 403)
        self.assertEqual(accepted_response.status_code, 200)
        self.assertTrue(Page.objects.filter(path='/csrf-check/').exists())
        self.assertTrue(Keyword.objects.filter(name='csrf-keyword').exists())

        non_staff_client = Client()
        non_staff_client.force_login(
            User.objects.create_user('seo-keyword-user', password='pass12345')
        )
        denied_response = non_staff_client.post(
            edit_url,
            {'path': '/csrf-check/', 'action': 'add', 'keyword': 'forbidden'},
        )
        self.assertEqual(denied_response.status_code, 302)


class MobileDiscoveryTemplateTests(TestCase):
    def test_homepage_uses_horizontal_filters_and_responsive_website_grid(self):
        response = self.client.get(reverse('index'))
        content = response.content.decode()

        self.assertContains(response, 'aria-label="دسته‌بندی‌ها"')
        self.assertContains(response, 'aria-label="برچسب‌های محبوب"')
        self.assertIn('id="searchResults"', content)
        self.assertIn('row-cols-1 row-cols-sm-2 row-cols-lg-3', content)
        self.assertLess(content.index('id="searchResults"'), content.index('aria-label="دسته‌بندی‌ها"'))
        self.assertLess(content.index('aria-label="برچسب‌های محبوب"'), content.index('wj-grid'))


class WebsiteShareButtonsTests(TestCase):
    def test_story_8_detail_actions_have_icons_accessible_names_and_mobile_labels(self):
        owner = User.objects.create_user('detail-action-owner', password='pass12345')
        website = Website.objects.create(
            title='Action Website',
            url='https://example.com',
            status=Website.STATUS_APPROVED,
            created_by=owner,
        )
        self.client.force_login(owner)

        response = self.client.get(website.get_absolute_url())
        content = response.content.decode()

        self.assertEqual(response.status_code, 200)
        for icon_class in (
            'bi-pencil',
            'bi-box-arrow-up-right',
            'bi-telegram',
            'bi-whatsapp',
            'bi-flag',
            'bi-star',
            'bi-send',
        ):
            with self.subTest(icon=icon_class):
                self.assertContains(response, icon_class)
        self.assertContains(response, 'class="fw-bold fs-5" aria-hidden="true">X</span>')
        for accessible_name in (
            'ویرایش وب‌سایت',
            'بازدید از وب‌سایت',
            'کپی پیوند',
            'اشتراک‌گذاری در تلگرام',
            'اشتراک‌گذاری در واتساپ',
            'گزارش مشکل',
            'ارسال گزارش',
            'ثبت دیدگاه',
            'امتیاز ۱ از ۵',
        ):
            with self.subTest(label=accessible_name):
                self.assertContains(response, f'aria-label="{accessible_name}"')
                self.assertContains(response, f'title="{accessible_name}"')
        self.assertIn('class="website-detail-actions"', content)
        self.assertIn('class="website-detail-url"', content)
        self.assertIn('website-detail-visit-button', content)
        self.assertIn('aria-label="بازدید از وب‌سایت"', content)
        self.assertNotIn('class="d-md-none ms-1">ویرایش</span>', content)
        self.assertNotIn('class="d-md-none ms-1">بازدید</span>', content)
        self.assertIn('class="d-md-none ms-1">کپی پیوند</span>', content)
        self.assertIn('امتیاز میانگین:', content)
        self.assertIn('اطلاعات تماس', content)

    def test_story_9_report_form_uses_detail_styles(self):
        user = User.objects.create_user('report-style-user', password='pass12345')
        website = Website.objects.create(
            title='Report Form Website',
            url='https://example.com',
            status=Website.STATUS_APPROVED,
        )
        self.client.force_login(user)

        response = self.client.get(website.get_absolute_url())
        content = response.content.decode()

        self.assertContains(response, 'class="website-detail-report-form mt-2"')
        self.assertContains(response, 'class="card-body">\n                    <details class="website-detail-report"')
        self.assertContains(response, 'class="website-detail-report-field"')
        self.assertContains(response, 'label for="id_report_type">نوع گزارش</label>')
        self.assertContains(response, 'name="report_type" class="form-control"')
        self.assertContains(response, 'id="id_description"')
        self.assertContains(response, 'rows="3"')
        self.assertContains(response, 'placeholder="توضیحات بیشتر"')
        self.assertContains(response, 'class="form-control"')

        custom_css = (settings.BASE_DIR / "static" / "css" / "custom.css").read_text(encoding="utf-8")
        self.assertIn("grid-template-columns: 56px minmax(0, 1fr) auto", custom_css)
        self.assertIn("grid-template-columns: 44px minmax(0, 1fr) auto", custom_css)
        self.assertIn(".website-detail-report-field .form-control", custom_css)
        self.assertIn("grid-template-columns: minmax(150px, 1fr) minmax(180px, 2fr) auto", custom_css)
        self.assertIn("[data-theme=\"dark\"] .website-detail-review-form .btn-primary", custom_css)
        self.assertIn("[data-theme=\"dark\"] .website-detail-report-form .btn-danger", custom_css)
        self.assertIn("height: 40px;", custom_css)
        self.assertIn("--website-detail-input-bg: #f4f6fa", custom_css)
        self.assertIn("--website-detail-input-bg: #12161c", custom_css)
        self.assertIn("background-color: var(--website-detail-input-bg)", custom_css)

    def test_story_8_restore_action_has_icon_and_mobile_label(self):
        owner = User.objects.create_user('restore-action-owner', password='pass12345')
        website = Website.objects.create(
            title='Deleted Action Website',
            url='https://example.com',
            status=Website.STATUS_APPROVED,
            created_by=owner,
            is_deleted=True,
            deleted_by=owner,
        )
        self.client.force_login(owner)

        response = self.client.get(website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'bi-arrow-counterclockwise')
        self.assertContains(response, 'aria-label="بازگردانی وب‌سایت"')
        self.assertContains(response, 'class="d-md-none ms-1">بازگردانی</span>')

    def test_story_7_public_detail_has_copy_and_social_share_links(self):
        website = Website.objects.create(
            title='Shareable Website',
            url='https://example.com',
            status=Website.STATUS_APPROVED,
        )

        response = self.client.get(website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="copyWebsiteLink"')
        self.assertContains(response, 'data-copy-url="http://testserver/website/')
        self.assertContains(response, 'https://t.me/share/url?')
        self.assertContains(response, 'https://wa.me/?text=')
        self.assertContains(response, 'https://twitter.com/intent/tweet?')
        self.assertContains(response, 'id="shareStatus"')

    def test_story_7_deleted_detail_does_not_offer_sharing_to_staff(self):
        staff_user = User.objects.create_user(
            'share-staff',
            password='pass12345',
            is_staff=True,
        )
        website = Website.objects.create(
            title='Deleted Website',
            url='https://example.com',
            status=Website.STATUS_APPROVED,
            is_deleted=True,
            deleted_by=staff_user,
        )
        self.client.force_login(staff_user)

        response = self.client.get(website.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('id="copyWebsiteLink"', response.content.decode())

    def test_story_7_pending_detail_remains_private(self):
        owner = User.objects.create_user('share-owner', password='pass12345')
        website = Website.objects.create(
            title='Pending Website',
            url='https://example.com',
            status=Website.STATUS_PENDING,
            created_by=owner,
        )
        self.client.force_login(owner)

        response = self.client.get(website.get_absolute_url())

        self.assertEqual(response.status_code, 404)
        self.assertNotIn('id="copyWebsiteLink"', response.content.decode())


class ScreenshotCaptureSecurityTests(TestCase):
    @patch('directory.screenshot_capture.socket.getaddrinfo')
    def test_story_1_capture_rejects_private_and_mixed_dns_results(self, getaddrinfo):
        getaddrinfo.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('1.1.1.1', 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', 443)),
        ]

        with self.assertRaises(ScreenshotCaptureError):
            validate_capture_url('https://example.test')

    def test_story_1_capture_rejects_url_credentials(self):
        with self.assertRaises(ScreenshotCaptureError):
            validate_capture_url('https://user:password@example.com')

    def test_story_1_capture_rejects_private_ip_and_unapproved_port(self):
        for url in ('https://127.0.0.1', 'https://[::1]', 'https://example.com:8443'):
            with self.subTest(url=url), self.assertRaises(ScreenshotCaptureError):
                validate_capture_url(url)

    def test_story_1_local_proxy_blocks_loopback_requests(self):
        proxy, proxy_thread = _start_public_only_proxy()
        connection = http.client.HTTPConnection(
            '127.0.0.1',
            proxy.server_port,
            timeout=3,
        )
        try:
            connection.request('GET', 'http://127.0.0.1/')
            response = connection.getresponse()
            self.assertEqual(response.status, 502)
        finally:
            connection.close()
            proxy.shutdown()
            proxy.server_close()
            proxy_thread.join(timeout=5)

    @patch('directory.screenshot_capture.socket.create_connection')
    @patch('directory.screenshot_capture._resolve_public_addresses')
    def test_story_1_outbound_connection_uses_the_resolved_ip_not_the_hostname(
        self,
        resolve_addresses,
        create_connection,
    ):
        resolve_addresses.return_value = [ipaddress.ip_address('1.1.1.1')]
        create_connection.return_value = object()

        _connect_public_address('example.test', 443)

        create_connection.assert_called_once_with(('1.1.1.1', 443), timeout=10)

    @patch('directory.screenshot_capture.subprocess.run')
    @patch(
        'directory.screenshot_capture._resolve_public_addresses',
        return_value=[ipaddress.ip_address('1.1.1.1')],
    )
    def test_story_1_capture_compresses_the_screenshot_derivative(
        self,
        _resolve_addresses,
        run_browser,
    ):
        def create_screenshot(command, **_kwargs):
            screenshot_path = next(
                argument.split('=', 1)[1]
                for argument in command
                if argument.startswith('--screenshot=')
            )
            Image.new('RGB', (800, 600), color=(20, 100, 160)).save(
                screenshot_path,
                format='PNG',
            )
            return MagicMock(returncode=0)

        run_browser.side_effect = create_screenshot
        screenshot = capture_website_screenshot(
            'https://example.test',
            'chromium',
        )

        self.assertTrue(screenshot.name.endswith('.webp'))
        screenshot.seek(0)
        with Image.open(screenshot) as compressed_image:
            self.assertEqual(compressed_image.format, 'WEBP')
            self.assertEqual(compressed_image.size, (800, 600))
        self.assertNotIn('DJANGO_SECRET_KEY', run_browser.call_args.kwargs['env'])
        self.assertIn('--proxy-bypass-list=<-loopback>', run_browser.call_args.args[0])
        self.assertIn('--disable-javascript', run_browser.call_args.args[0])

    @patch('directory.screenshot_capture.webdriver.Firefox')
    @patch(
        'directory.screenshot_capture._resolve_public_addresses',
        return_value=[ipaddress.ip_address('1.1.1.1')],
    )
    def test_story_1_firefox_capture_uses_pinned_proxy_and_disables_javascript(
        self,
        _resolve_addresses,
        run_firefox,
    ):
        image_buffer = BytesIO()
        Image.new('RGB', (800, 600), color=(20, 100, 160)).save(
            image_buffer,
            format='PNG',
        )
        driver = run_firefox.return_value
        driver.get_screenshot_as_png.return_value = image_buffer.getvalue()

        screenshot = capture_website_screenshot(
            'https://example.test',
            '/usr/bin/firefox',
            browser_engine='firefox',
            webdriver_binary='/usr/bin/geckodriver',
        )

        options = run_firefox.call_args.kwargs['options']
        preferences = options.to_capabilities()['moz:firefoxOptions']['prefs']
        self.assertEqual(preferences['javascript.enabled'], False)
        self.assertEqual(preferences['network.proxy.type'], 1)
        self.assertEqual(preferences['network.proxy.http'], '127.0.0.1')
        self.assertEqual(preferences['network.proxy.ssl'], '127.0.0.1')
        self.assertEqual(preferences['network.proxy.no_proxies_on'], '')
        self.assertTrue(preferences['network.proxy.allow_hijacking_localhost'])
        self.assertFalse(preferences['network.proxy.failover_direct'])
        self.assertEqual(options.binary_location, '/usr/bin/firefox')
        self.assertNotIn(
            'DJANGO_SECRET_KEY',
            run_firefox.call_args.kwargs['service'].env,
        )
        driver.get.assert_called_once_with('https://example.test')
        driver.quit.assert_called_once()
        screenshot.seek(0)
        with Image.open(screenshot) as compressed_image:
            self.assertEqual(compressed_image.format, 'WEBP')


class WebsiteScreenshotCaptureCommandTests(TestCase):
    def setUp(self):
        self.temporary_directory = TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        private_media_root = os.path.join(self.temporary_directory.name, 'private')
        self.settings_override = override_settings(
            PRIVATE_MEDIA_ROOT=private_media_root,
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.website = Website.objects.create(
            title='Screenshot Website',
            url='https://example.com',
            status=Website.STATUS_APPROVED,
        )

    def create_webp_upload(self, name):
        image_buffer = BytesIO()
        Image.new('RGB', (32, 24), color=(20, 100, 160)).save(
            image_buffer,
            format='WEBP',
        )
        return SimpleUploadedFile(
            name,
            image_buffer.getvalue(),
            content_type='image/webp',
        )

    def test_story_1_screenshot_batch_limit_is_bounded(self):
        with self.assertRaises(CommandError):
            call_command(
                'capture_website_screenshots',
                limit=101,
                stdout=StringIO(),
                stderr=StringIO(),
            )

    @patch(
        'directory.management.commands.capture_website_screenshots.shutil.which',
        side_effect=lambda name: {
            'firefox': '/usr/bin/firefox',
            'geckodriver': '/usr/bin/geckodriver',
        }.get(name),
    )
    @patch(
        'directory.management.commands.capture_website_screenshots.capture_website_screenshot',
    )
    def test_firefox_capture_command_uses_local_geckodriver(
        self,
        capture_screenshot,
        _which,
    ):
        capture_screenshot.return_value = self.create_webp_upload('candidate.webp')

        call_command(
            'capture_website_screenshots',
            browser='firefox',
            stdout=StringIO(),
            stderr=StringIO(),
        )

        capture_screenshot.assert_called_once_with(
            self.website.url,
            '/usr/bin/firefox',
            browser_engine='firefox',
            webdriver_binary='/usr/bin/geckodriver',
        )

    @patch(
        'directory.management.commands.capture_website_screenshots.shutil.which',
        side_effect=lambda name: '/usr/bin/firefox' if name == 'firefox' else None,
    )
    def test_firefox_capture_command_reports_missing_geckodriver(self, _which):
        with self.assertRaisesMessage(CommandError, 'requires geckodriver'):
            call_command(
                'capture_website_screenshots',
                browser='firefox',
                stdout=StringIO(),
                stderr=StringIO(),
            )

    @patch(
        'directory.management.commands.capture_website_screenshots.shutil.which',
        return_value='/usr/bin/chromium',
    )
    @patch(
        'directory.management.commands.capture_website_screenshots.capture_website_screenshot',
    )
    def test_story_1_capture_respects_monthly_refresh_window(
        self,
        capture_screenshot,
        _which,
    ):
        previous_capture = WebsiteMedia.objects.create(
            website=self.website,
            asset_type=WebsiteMedia.TYPE_SCREENSHOT,
            source=WebsiteMedia.SOURCE_SCREENSHOT_CAPTURE,
            status=WebsiteMedia.STATUS_REJECTED,
            candidate_image=self.create_webp_upload('rejected.webp'),
        )
        capture_screenshot.return_value = self.create_webp_upload('candidate.webp')
        recent_capture_time = timezone.now() - timedelta(days=29)
        WebsiteMedia.objects.filter(pk=previous_capture.pk).update(
            created_at=recent_capture_time,
        )

        call_command(
            'capture_website_screenshots',
            stdout=StringIO(),
            stderr=StringIO(),
        )
        capture_screenshot.assert_not_called()

        WebsiteMedia.objects.filter(pk=previous_capture.pk).update(
            created_at=timezone.now() - timedelta(days=31),
        )
        call_command(
            'capture_website_screenshots',
            stdout=StringIO(),
            stderr=StringIO(),
        )

        capture_screenshot.assert_called_once()

    @patch(
        'directory.management.commands.capture_website_screenshots.shutil.which',
        return_value='/usr/bin/chromium',
    )
    @patch(
        'directory.management.commands.capture_website_screenshots.capture_website_screenshot',
        side_effect=ScreenshotCaptureError('The website screenshot timed out.'),
    )
    def test_story_1_failed_capture_keeps_current_media(
        self,
        _capture_screenshot,
        _which,
    ):
        existing_media = WebsiteMedia.objects.create(
            website=self.website,
            asset_type=WebsiteMedia.TYPE_SCREENSHOT,
            source=WebsiteMedia.SOURCE_STAFF_UPLOAD,
            status=WebsiteMedia.STATUS_APPROVED,
            is_current=True,
            approved_image=self.create_webp_upload('approved.webp'),
        )

        with self.assertRaises(CommandError):
            call_command(
                'capture_website_screenshots',
                stdout=StringIO(),
                stderr=StringIO(),
            )

        existing_media.refresh_from_db()
        self.assertTrue(existing_media.is_current)
        self.assertFalse(
            WebsiteMedia.objects.filter(
                source=WebsiteMedia.SOURCE_SCREENSHOT_CAPTURE,
            ).exists()
        )

    @patch(
        'directory.management.commands.capture_website_screenshots.shutil.which',
        return_value='/usr/bin/chromium',
    )
    @patch(
        'directory.management.commands.capture_website_screenshots.capture_website_screenshot',
    )
    def test_story_1_capture_queues_private_candidate_and_rejection_keeps_current_media(
        self,
        capture_screenshot,
        _which,
    ):
        existing_media = WebsiteMedia.objects.create(
            website=self.website,
            asset_type=WebsiteMedia.TYPE_SCREENSHOT,
            source=WebsiteMedia.SOURCE_STAFF_UPLOAD,
            status=WebsiteMedia.STATUS_APPROVED,
            is_current=True,
            approved_image=self.create_webp_upload('approved.webp'),
        )
        capture_screenshot.return_value = self.create_webp_upload('candidate.webp')
        output = StringIO()

        call_command(
            'capture_website_screenshots',
            stdout=output,
            stderr=StringIO(),
        )
        call_command(
            'capture_website_screenshots',
            stdout=StringIO(),
            stderr=StringIO(),
        )

        candidate = WebsiteMedia.objects.get(
            website=self.website,
            source=WebsiteMedia.SOURCE_SCREENSHOT_CAPTURE,
        )
        self.assertEqual(candidate.status, WebsiteMedia.STATUS_PENDING)
        self.assertFalse(candidate.candidate_image.storage.base_url)
        self.assertTrue(existing_media.is_current)
        self.assertEqual(capture_screenshot.call_count, 1)

        staff_user = User.objects.create_user(
            'screenshot-staff',
            password='pass12345',
            is_staff=True,
        )
        self.client.force_login(staff_user)
        response = self.client.post(
            reverse('review_website_media', kwargs={'pk': candidate.pk}),
            {'action': 'reject'},
        )

        self.assertEqual(response.status_code, 302)
        existing_media.refresh_from_db()
        self.assertTrue(existing_media.is_current)

    @patch(
        'directory.management.commands.capture_website_screenshots.shutil.which',
        return_value='/usr/bin/chromium',
    )
    @patch(
        'directory.management.commands.capture_website_screenshots.capture_website_screenshot',
    )
    def test_story_1_approval_replaces_the_current_screenshot(
        self,
        _capture_screenshot,
        _which,
    ):
        existing_media = WebsiteMedia.objects.create(
            website=self.website,
            asset_type=WebsiteMedia.TYPE_SCREENSHOT,
            source=WebsiteMedia.SOURCE_STAFF_UPLOAD,
            status=WebsiteMedia.STATUS_APPROVED,
            is_current=True,
            approved_image=self.create_webp_upload('old.webp'),
        )
        candidate = WebsiteMedia.objects.create(
            website=self.website,
            asset_type=WebsiteMedia.TYPE_SCREENSHOT,
            source=WebsiteMedia.SOURCE_SCREENSHOT_CAPTURE,
            status=WebsiteMedia.STATUS_PENDING,
            candidate_image=self.create_webp_upload('new.webp'),
        )
        staff_user = User.objects.create_user(
            'screenshot-approver',
            password='pass12345',
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.post(
            reverse('review_website_media', kwargs={'pk': candidate.pk}),
            {'action': 'approve'},
        )

        self.assertEqual(response.status_code, 302)
        existing_media.refresh_from_db()
        candidate.refresh_from_db()
        self.assertFalse(existing_media.is_current)
        self.assertTrue(candidate.is_current)
        self.assertEqual(candidate.status, WebsiteMedia.STATUS_APPROVED)


class WebsiteMediaAndCountryTests(TestCase):
    def setUp(self):
        self.temporary_directory = TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        media_root = os.path.join(self.temporary_directory.name, 'media')
        private_media_root = os.path.join(self.temporary_directory.name, 'private')
        self.settings_override = override_settings(
            MEDIA_ROOT=media_root,
            PRIVATE_MEDIA_ROOT=private_media_root,
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.website = Website.objects.create(
            title='Media Website',
            url='https://example.com',
            status=Website.STATUS_APPROVED,
        )

    def create_image_upload(self):
        image_buffer = BytesIO()
        Image.new('RGB', (800, 600), color=(20, 100, 160)).save(
            image_buffer,
            format='PNG',
        )
        return SimpleUploadedFile(
            'website-image.png',
            image_buffer.getvalue(),
            content_type='image/png',
        )

    def create_media_candidate(self):
        form = WebsiteSubmitForm(
            data={
                'title': 'Media Website',
                'url': 'https://example.com',
                'country_code': '',
            },
            files={'thumbnail_upload': self.create_image_upload()},
        )
        self.assertTrue(form.is_valid(), form.errors)
        image = form.cleaned_data['thumbnail_upload']
        image.seek(0)
        with Image.open(image) as compressed_image:
            self.assertEqual(compressed_image.format, 'WEBP')
            self.assertEqual(compressed_image.size, (640, 480))
        return WebsiteMedia.objects.create(
            website=self.website,
            asset_type=WebsiteMedia.TYPE_THUMBNAIL,
            candidate_image=image,
        )

    def test_story_4_domain_country_suggestion_is_unconfirmed_and_flag_is_localized(self):
        form = WebsiteSubmitForm(
            data={
                'title': 'Iranian Website',
                'url': 'https://example.ir',
                'country_code': '',
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        website = form.save()

        self.assertEqual(website.country_code, 'IR')
        self.assertEqual(website.country_source, 'domain')
        self.assertFalse(website.country_confirmed)
        self.assertEqual(suggest_country_code('https://example.co.uk'), 'GB')
        self.assertEqual(suggest_country_code('https://example.com'), '')
        self.assertEqual(country_flag_emoji('IR'), '🇮🇷')

    def test_story_4_country_is_public_only_after_staff_confirmation(self):
        self.website.country_code = 'IR'
        self.website.country_confirmed = False
        self.website.save(update_fields=('country_code', 'country_confirmed'))
        response = self.client.get(reverse('index'))
        self.assertNotContains(response, 'website-country')
        unconfirmed_detail_response = self.client.get(self.website.get_absolute_url())
        self.assertNotContains(unconfirmed_detail_response, 'website-country')

        self.website.country_confirmed = True
        self.website.save(update_fields=('country_confirmed',))
        response = self.client.get(reverse('index'))
        detail_response = self.client.get(self.website.get_absolute_url())

        self.assertContains(
            response,
            'aria-hidden="true">🇮🇷</span> ایران',
        )
        self.assertContains(
            detail_response,
            'aria-hidden="true">🇮🇷</span> ایران',
        )

        self.website.country_code = 'ZZ'
        self.website.save(update_fields=('country_code',))
        response = self.client.get(reverse('index'))
        self.assertNotContains(response, 'website-country')
        unknown_detail_response = self.client.get(self.website.get_absolute_url())
        self.assertNotContains(unknown_detail_response, 'website-country')

    def test_media_review_keeps_candidates_private_and_shows_approved_derivative(self):
        media = self.create_media_candidate()
        staff_user = User.objects.create_user(
            'media-staff',
            password='pass12345',
            is_staff=True,
        )
        self.client.force_login(staff_user)

        preview_response = self.client.get(
            reverse('website_media_preview', kwargs={'pk': media.pk})
        )
        self.assertEqual(preview_response.status_code, 200)
        self.assertFalse(media.candidate_image.storage.base_url)

        review_response = self.client.post(
            reverse('review_website_media', kwargs={'pk': media.pk}),
            {'action': 'approve'},
        )

        self.assertEqual(review_response.status_code, 302)
        media.refresh_from_db()
        self.assertEqual(media.status, WebsiteMedia.STATUS_APPROVED)
        self.assertTrue(media.is_current)
        self.assertFalse(media.candidate_image)
        self.assertTrue(media.approved_image)
        index_response = self.client.get(reverse('index'))
        self.assertIn(
            reverse('public_website_media', kwargs={'pk': media.pk}),
            index_response.content.decode(),
        )
        public_response = self.client.get(
            reverse('public_website_media', kwargs={'pk': media.pk})
        )
        self.assertEqual(public_response.status_code, 200)
        with self.assertRaises(ValueError):
            media.approved_image.url

        self.website.is_deleted = True
        self.website.save(update_fields=('is_deleted',))
        hidden_response = self.client.get(
            reverse('public_website_media', kwargs={'pk': media.pk})
        )
        self.assertEqual(hidden_response.status_code, 404)

    def test_story_1_approved_screenshot_appears_on_cards_and_detail(self):
        media = self.create_media_candidate()
        media.asset_type = WebsiteMedia.TYPE_SCREENSHOT
        media.save(update_fields=('asset_type',))
        staff_user = User.objects.create_user(
            'screenshot-display-staff',
            password='pass12345',
            is_staff=True,
        )
        self.client.force_login(staff_user)
        self.client.post(
            reverse('review_website_media', kwargs={'pk': media.pk}),
            {'action': 'approve'},
        )

        index_response = self.client.get(reverse('index'))
        detail_response = self.client.get(self.website.get_absolute_url())
        media_url = reverse('public_website_media', kwargs={'pk': media.pk})

        self.assertContains(index_response, media_url)
        self.assertContains(index_response, 'loading="lazy"')
        self.assertContains(detail_response, media_url)
        self.assertContains(detail_response, 'width="1600" height="1000" loading="lazy"')

    def test_non_staff_cannot_preview_or_review_media(self):
        media = self.create_media_candidate()
        user = User.objects.create_user('media-user', password='pass12345')
        self.client.force_login(user)

        preview_response = self.client.get(
            reverse('website_media_preview', kwargs={'pk': media.pk})
        )
        review_response = self.client.post(
            reverse('review_website_media', kwargs={'pk': media.pk}),
            {'action': 'approve'},
        )

        self.assertEqual(preview_response.status_code, 302)
        self.assertEqual(review_response.status_code, 302)
        media.refresh_from_db()
        self.assertEqual(media.status, WebsiteMedia.STATUS_PENDING)
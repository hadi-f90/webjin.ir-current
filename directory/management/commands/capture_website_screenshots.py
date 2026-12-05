import os
import shutil
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Exists, F, Max, OuterRef, Q
from django.utils import timezone

from directory.models import Website, WebsiteMedia
from directory.screenshot_capture import (
    ScreenshotCaptureError,
    capture_website_screenshot,
)


class Command(BaseCommand):
    help = 'Capture private monthly screenshot candidates for approved websites.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--browser',
            choices=('chromium', 'firefox'),
            default='chromium',
            help='Browser engine to use (default: chromium).',
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=25,
            help='Maximum number of websites to process (default: 25).',
        )

    def handle(self, *args, **options):
        limit = options['limit']
        if not 1 <= limit <= 100:
            raise CommandError('--limit must be between 1 and 100.')

        browser_engine = options['browser']
        default_browser_name = 'firefox' if browser_engine == 'firefox' else 'chromium'
        browser_name = os.environ.get('SCREENSHOT_BROWSER_PATH', default_browser_name)
        browser_binary = shutil.which(browser_name)
        if not browser_binary:
            raise CommandError(
                f'{browser_engine.capitalize()} is required. Install it on the host or set '
                'SCREENSHOT_BROWSER_PATH to its executable.'
            )

        webdriver_binary = None
        if browser_engine == 'firefox':
            webdriver_name = os.environ.get(
                'SCREENSHOT_WEBDRIVER_PATH',
                'geckodriver',
            )
            webdriver_binary = shutil.which(webdriver_name)
            if not webdriver_binary:
                raise CommandError(
                    'Firefox capture requires geckodriver on PATH or '
                    'SCREENSHOT_WEBDRIVER_PATH.'
                )

        now = timezone.now()
        cutoff = now - timedelta(days=30)
        pending_capture = WebsiteMedia.objects.filter(
            website_id=OuterRef('pk'),
            asset_type=WebsiteMedia.TYPE_SCREENSHOT,
            source=WebsiteMedia.SOURCE_SCREENSHOT_CAPTURE,
            status=WebsiteMedia.STATUS_PENDING,
        )
        websites = (
            Website.objects.filter(
                status=Website.STATUS_APPROVED,
                is_deleted=False,
            )
            .annotate(
                latest_screenshot_capture=Max(
                    'media_assets__created_at',
                    filter=Q(
                        media_assets__asset_type=WebsiteMedia.TYPE_SCREENSHOT,
                        media_assets__source=WebsiteMedia.SOURCE_SCREENSHOT_CAPTURE,
                    ),
                ),
                has_pending_screenshot_capture=Exists(pending_capture),
            )
            .filter(
                has_pending_screenshot_capture=False,
            )
            .filter(
                Q(latest_screenshot_capture__isnull=True)
                | Q(latest_screenshot_capture__lt=cutoff)
            )
            .order_by(
                F('latest_screenshot_capture').asc(nulls_first=True),
                'pk',
            )
            .distinct()[:limit]
        )

        captured_count = 0
        skipped_count = 0
        failed_count = 0
        for website in websites:
            try:
                screenshot = capture_website_screenshot(
                    website.url,
                    browser_binary,
                    browser_engine=browser_engine,
                    webdriver_binary=webdriver_binary,
                )
                with transaction.atomic():
                    locked_website = Website.objects.select_for_update().get(
                        pk=website.pk
                    )
                    has_recent_capture = WebsiteMedia.objects.filter(
                        website=locked_website,
                        asset_type=WebsiteMedia.TYPE_SCREENSHOT,
                        source=WebsiteMedia.SOURCE_SCREENSHOT_CAPTURE,
                    ).filter(
                        Q(created_at__gte=cutoff)
                        | Q(status=WebsiteMedia.STATUS_PENDING)
                    ).exists()
                    if (
                        locked_website.status != Website.STATUS_APPROVED
                        or locked_website.is_deleted
                        or has_recent_capture
                    ):
                        skipped_count += 1
                        continue
                    WebsiteMedia.objects.create(
                        website=locked_website,
                        asset_type=WebsiteMedia.TYPE_SCREENSHOT,
                        source=WebsiteMedia.SOURCE_SCREENSHOT_CAPTURE,
                        status=WebsiteMedia.STATUS_PENDING,
                        candidate_image=screenshot,
                    )
                captured_count += 1
                self.stdout.write(
                    f'Queued screenshot for website {website.pk}.'
                )
            except ScreenshotCaptureError as error:
                failed_count += 1
                self.stderr.write(
                    self.style.ERROR(
                        f'Could not capture website {website.pk}: {error}'
                    )
                )

        self.stdout.write(
            f'Queued {captured_count} screenshot candidate(s); '
            f'skipped {skipped_count}; failed {failed_count}.'
        )
        if failed_count:
            raise CommandError(f'{failed_count} website screenshot capture(s) failed.')

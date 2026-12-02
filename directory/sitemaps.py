from django.contrib.sitemaps import Sitemap

from .models import Website


class ApprovedWebsiteSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Website.objects.filter(
            status=Website.STATUS_APPROVED,
            is_deleted=False,
        ).select_related("category")

    def lastmod(self, website):
        return website.updated_at

"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.contrib.sitemaps.views import sitemap
from django.http import HttpResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required

from directory.sitemaps import ApprovedWebsiteSitemap
from .seo_views import StaffSEOIndexView, StaffSEOKeywordsEditView


def robots_txt(request):
    content = """User-agent: *
Allow: /

Disallow: /dashboard/
Disallow: /admin-dashboard/
Disallow: /admin/
Disallow: /login/
Disallow: /register/
Disallow: /django-check-seo/

Sitemap: {scheme}://{host}/sitemap.xml
""".format(
        scheme=request.scheme,
        host=request.get_host(),
    )
    return HttpResponse(content, content_type="text/plain")

urlpatterns = [
    path("robots.txt", robots_txt, name="robots_txt"),
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": {"websites": ApprovedWebsiteSitemap}},
        name="sitemap",
    ),
    path('admin/', admin.site.urls),
    path("captcha/", include("captcha.urls")),
    re_path(r"^contact(_?(us|me))?/", include("contact.urls"), name="contact_page"),
    re_path(r"^comments/", include("django_comments.urls")),
    path(
        "django-check-seo/",
        login_required(StaffSEOIndexView.as_view()),
        name="Index",
    ),
    path(
        "django-check-seo/keywords-edit/",
        staff_member_required(StaffSEOKeywordsEditView.as_view()),
        name="keywords_edit",
    ),
    path('', include('directory.urls')),
]

# Serve static and media files in development
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

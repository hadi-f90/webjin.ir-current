from django.urls import Resolver404, resolve, reverse
from django_check_seo.views import IndexView, KeywordsEditView

from directory.models import Website


class StaffSeoPermissionMixin:
    def has_permission(self):
        return self.request.user.is_authenticated and self.request.user.is_staff


class StaffSEOIndexView(StaffSeoPermissionMixin, IndexView):
    def has_permission(self):
        user = self.request.user
        if not user.is_authenticated:
            return False
        if user.is_staff:
            return True

        page = self.request.GET.get("page", "")
        try:
            match = resolve(page)
        except Resolver404:
            return False

        if match.view_name != "website_detail":
            return False

        website = Website.objects.filter(
            slug=match.kwargs.get("slug"),
            created_by=user,
            status=Website.STATUS_APPROVED,
            is_deleted=False,
        ).first()
        return website is not None and page == reverse(
            "website_detail",
            kwargs={"slug": website.slug},
        )

    def get_context_data(self, *args, **kwargs):
        context = super().get_context_data(*args, **kwargs)
        if not self.request.user.is_staff:
            context["keywords_editable"] = False
        return context


class StaffSEOKeywordsEditView(StaffSeoPermissionMixin, KeywordsEditView):
    pass

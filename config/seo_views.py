from django_check_seo.views import IndexView, KeywordsEditView


class StaffSeoPermissionMixin:
    def has_permission(self):
        return self.request.user.is_authenticated and self.request.user.is_staff


class StaffSEOIndexView(StaffSeoPermissionMixin, IndexView):
    pass


class StaffSEOKeywordsEditView(StaffSeoPermissionMixin, KeywordsEditView):
    pass

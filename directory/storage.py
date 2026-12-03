from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateMediaStorage(FileSystemStorage):
    def __init__(self, *args, **kwargs):
        kwargs['base_url'] = None
        kwargs.setdefault('directory_permissions_mode', 0o700)
        kwargs.setdefault('file_permissions_mode', 0o600)
        super().__init__(*args, **kwargs)

    @property
    def location(self):
        return str(settings.PRIVATE_MEDIA_ROOT)

    @property
    def base_location(self):
        return self.location

    @property
    def base_url(self):
        return None


private_media_storage = PrivateMediaStorage()

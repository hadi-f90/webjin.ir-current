from django import forms
from .models import Contact
from captcha.fields import CaptchaField


class ContactForm(forms.ModelForm):
    """Contact form."""

    captcha = CaptchaField()

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user and user.is_authenticated:
            self.fields['name'].initial = user.get_username()
            self.fields['name'].disabled = True

    class Meta:
        """fields to be used by form."""

        model = Contact
        exclude = ('datetime_created', 'spam_status', )
        labels = {
            'captcha': 'تشخیص ربات',
        }
        
        help_text = {
            'captcha': 'انسان یا ربات؟'
        }

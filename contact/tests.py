from django.test import TestCase
from django.contrib.messages import get_messages
from django.contrib.auth.models import User
from django.urls import reverse
from unittest.mock import patch

from .models import Contact


class ContactFormFeedbackTests(TestCase):
    """Cover contact AJAX feedback and its ordinary HTML POST fallback."""

    def test_story_5_ajax_invalid_fields_and_captcha_return_field_errors(self):
        response = self.client.post(
            reverse('contact_page'),
            {},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        payload = response.json()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(payload['status'], 'error')
        self.assertEqual(payload['message'], 'لطفاً اطلاعات را به درستی وارد کنید.')
        for field in ('name', 'email', 'message', 'captcha'):
            with self.subTest(field=field):
                self.assertIn(field, payload['errors'])
                self.assertIsInstance(payload['errors'][field], list)
                self.assertTrue(payload['errors'][field])
        self.assertEqual(Contact.objects.count(), 0)

    @patch('captcha.fields.CaptchaField.clean', return_value='human')
    def test_story_5_ajax_success_saves_once_and_queues_visible_message(self, _captcha_clean):
        response = self.client.post(
            reverse('contact_page'),
            {
                'name': 'Test Person',
                'email': 'person@example.com',
                'subject': '0',
                'message': 'A message for the WebJin team.',
                'captcha_0': 'test-key',
                'captcha_1': 'human',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload['status'], 'success')
        self.assertEqual(payload['redirect'], reverse('contact_page'))
        self.assertTrue(payload['message'])
        self.assertEqual(Contact.objects.count(), 1)
        saved_contact = Contact.objects.get()
        self.assertEqual(saved_contact.email, 'person@example.com')
        queued_messages = list(get_messages(response.wsgi_request))
        self.assertEqual([message.message for message in queued_messages], [payload['message']])

    def test_story_5_html_invalid_post_rerenders_form_with_errors(self):
        response = self.client.post(reverse('contact_page'), {})

        self.assertEqual(response.status_code, 200)
        self.assertIn('name', response.context['form'].errors)
        self.assertIn('email', response.context['form'].errors)
        self.assertIn('captcha', response.context['form'].errors)
        self.assertEqual(Contact.objects.count(), 0)

    @patch('captcha.fields.CaptchaField.clean', return_value='human')
    def test_story_5_html_success_post_redirects_and_queues_success_message(self, _captcha_clean):
        response = self.client.post(
            reverse('contact_page'),
            {
                'name': 'HTML Person',
                'email': 'html-person@example.com',
                'subject': '0',
                'message': 'An ordinary HTML form submission.',
                'captcha_0': 'test-key',
                'captcha_1': 'human',
            },
        )

        self.assertRedirects(response, reverse('contact_page'), fetch_redirect_response=False)
        self.assertEqual(Contact.objects.count(), 1)
        queued_messages = list(get_messages(response.wsgi_request))
        self.assertEqual(len(queued_messages), 1)
        self.assertTrue(queued_messages[0].message)

    def test_story_2_authenticated_username_is_prefilled_and_read_only(self):
        user = User.objects.create_user('webjin-member', password='pass12345')
        self.client.force_login(user)

        response = self.client.get(reverse('contact_page'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['form']['name'].value(), 'webjin-member')
        self.assertTrue(response.context['form'].fields['name'].disabled)

    @patch('captcha.fields.CaptchaField.clean', return_value='human')
    def test_story_2_authenticated_contact_uses_username_and_accepts_email(
        self, _captcha_clean
    ):
        user = User.objects.create_user('member-with-long-name', password='pass12345')
        Contact.objects.create(
            name='Previous sender',
            email='person@example.com',
            subject=0,
            message='Previously marked spam.',
            spam_status=1,
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse('contact_page'),
            {
                'name': 'forged-name',
                'email': 'person@example.com',
                'subject': '0',
                'message': 'A new message.',
                'captcha_0': 'test-key',
                'captcha_1': 'human',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Contact.objects.count(), 2)
        self.assertEqual(
            Contact.objects.order_by('-pk').first().name,
            'member-with-long-name',
        )

    def test_story_1_staff_dashboard_includes_searchable_contact_inbox(self):
        staff_user = User.objects.create_user(
            'staff-user',
            password='pass12345',
            is_staff=True,
        )
        Contact.objects.create(
            name='Searchable sender',
            email='sender@example.com',
            subject=0,
            message='Distinctive inbox message.',
        )
        self.client.force_login(staff_user)

        response = self.client.get(
            reverse('admin_dashboard'),
            {'contact_query': 'Distinctive', 'section': 'manage-contacts'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_section'], 'manage-contacts')
        self.assertEqual(response.context['contact_page_obj'].paginator.count, 1)
        self.assertContains(response, 'Distinctive inbox message.')

    def test_story_1_staff_can_update_contact_spam_status_with_post(self):
        staff_user = User.objects.create_user(
            'staff-user',
            password='pass12345',
            is_staff=True,
        )
        contact = Contact.objects.create(
            name='Sender',
            email='sender@example.com',
            subject=0,
            message='Message.',
        )
        self.client.force_login(staff_user)

        response = self.client.post(
            reverse('update_contact_spam_status', args=[contact.pk]),
            {'spam_status': '1'},
        )

        self.assertRedirects(
            response,
            f"{reverse('admin_dashboard')}?section=manage-contacts#manage-contacts",
            fetch_redirect_response=False,
        )
        contact.refresh_from_db()
        self.assertEqual(contact.spam_status, 1)

    def test_story_1_staff_can_open_contact_detail_and_delete_message(self):
        staff_user = User.objects.create_user(
            'staff-detail-user',
            password='pass12345',
            is_staff=True,
        )
        contact = Contact.objects.create(
            name='Detail sender',
            email='detail@example.com',
            subject=1,
            message='Full detail message.',
        )
        self.client.force_login(staff_user)

        detail_response = self.client.get(
            reverse('admin_dashboard'),
            {'section': 'manage-contacts', 'contact': contact.pk},
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(detail_response.context['selected_contact'], contact)
        self.assertContains(detail_response, 'Full detail message.')

        delete_response = self.client.post(
            reverse('delete_contact_message', args=[contact.pk]),
        )
        self.assertRedirects(
            delete_response,
            f"{reverse('admin_dashboard')}?section=manage-contacts#manage-contacts",
            fetch_redirect_response=False,
        )
        self.assertFalse(Contact.objects.filter(pk=contact.pk).exists())

    def test_story_1_non_staff_cannot_update_contact_spam_status(self):
        user = User.objects.create_user('regular-user', password='pass12345')
        contact = Contact.objects.create(
            name='Sender',
            email='sender@example.com',
            subject=0,
            message='Message.',
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse('update_contact_spam_status', args=[contact.pk]),
            {'spam_status': '1'},
        )

        self.assertEqual(response.status_code, 302)
        contact.refresh_from_db()
        self.assertEqual(contact.spam_status, -1)

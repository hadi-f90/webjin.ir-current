from django.db import migrations, models


DEFAULT_ADVERTISING_SCRIPT = '!function(e,t,n){e.yektanetAnalyticsObject=n,e[n]=e[n]||function(){e[n].q.push(arguments)},e[n].q=e[n].q||[];var a=t.getElementsByTagName("head")[0],r=new Date,c="https://cdn.yektanet.com/superscript/aSm5NUff/native-webjin.ir-46602/yn_pub.js?v="+r.getFullYear().toString()+"0"+r.getMonth()+"0"+r.getDate()+"0"+r.getHours(),s=t.createElement("link");s.rel="preload",s.as="script",s.href=c,a.appendChild(s);var l=t.createElement("script");l.async=!0,l.src=c,a.appendChild(l)}(window,document,"yektanet");'


def create_advertising_script(apps, schema_editor):
    AdvertisingScript = apps.get_model('directory', 'AdvertisingScript')
    AdvertisingScript.objects.update_or_create(
        pk=1,
        defaults={
            'script_text': DEFAULT_ADVERTISING_SCRIPT,
            'is_enabled': True,
        },
    )


def remove_advertising_script(apps, schema_editor):
    AdvertisingScript = apps.get_model('directory', 'AdvertisingScript')
    AdvertisingScript.objects.filter(pk=1).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('directory', '0011_websitefavorite'),
    ]

    operations = [
        migrations.CreateModel(
            name='AdvertisingScript',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('script_text', models.TextField(blank=True, default='', verbose_name='اسکریپت تبلیغاتی')),
                ('is_enabled', models.BooleanField(default=True, verbose_name='بارگذاری تبلیغ فعال باشد')),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'اسکریپت تبلیغاتی',
                'verbose_name_plural': 'اسکریپت تبلیغاتی',
            },
        ),
        migrations.RunPython(create_advertising_script, remove_advertising_script),
    ]

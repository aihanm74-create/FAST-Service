from django.conf import settings
import django.core.validators
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='AssetCategory',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=120, unique=True, verbose_name='Санат атауы')),
                ('code', models.CharField(max_length=24, unique=True, verbose_name='Код')),
                ('model_3d_type', models.CharField(choices=[('cnc', '3D: CNC Станок'), ('compressor', '3D: Компрессор'), ('generator', '3D: Дизель-генератор'), ('robot', '3D: Өнеркәсіптік манипулятор')], default='cnc', max_length=24, verbose_name='3D модель түрі')),
            ],
            options={
                'verbose_name': 'Жабдық санаты',
                'verbose_name_plural': 'Жабдық санаттары',
                'ordering': ['title'],
            },
        ),
        migrations.CreateModel(
            name='Asset',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=200, verbose_name='Жабдық атауы')),
                ('asset_tag', models.CharField(max_length=50, unique=True, verbose_name='Инвентарлық нөмірі')),
                ('zone', models.CharField(max_length=140, verbose_name='Учаске / Бөлімше')),
                ('interval_days', models.PositiveIntegerField(default=60, help_text='Әр қызмет көрсетуден кейін келесі мерзім осы аралықпен есептеледі', validators=[django.core.validators.MinValueValidator(1)], verbose_name='Қызмет көрсету аралығы (күн)')),
                ('last_service_at', models.DateField(blank=True, null=True, verbose_name='Соңғы қызмет күні')),
                ('next_service_at', models.DateField(blank=True, null=True, verbose_name='Келесі жоспарлы күн')),
                ('state', models.CharField(choices=[('operational', 'Қалыпты жұмыста'), ('attention', 'Тексеруді қажет етеді'), ('out_of_service', 'Уақытша тоқтатылған')], default='operational', max_length=24, verbose_name='Ағымдағы күйі')),
                ('is_archived', models.BooleanField(default=False, verbose_name='Архивтелген')),
                ('notes', models.TextField(blank=True, verbose_name='Техникалық ескертпе')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('category', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='assets', to='service.assetcategory', verbose_name='Санаты')),
            ],
            options={
                'verbose_name': 'Жабдық',
                'verbose_name_plural': 'Жабдықтар тізілімі',
                'ordering': ['is_archived', 'next_service_at', 'title'],
            },
        ),
        migrations.CreateModel(
            name='ServiceSchedule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(choices=[('routine', 'Жоспарлы ТҚК'), ('repair', 'Жөндеу жұмысы')], default='routine', max_length=20, verbose_name='Жұмыс түрі')),
                ('planned_date', models.DateField(verbose_name='Жоспарлы мерзімі')),
                ('status', models.CharField(choices=[('open', 'Жоспарланған'), ('done', 'Орындалды'), ('cancelled', 'Күші жойылды')], default='open', max_length=20, verbose_name='Мәртебесі')),
                ('instruction', models.TextField(blank=True, verbose_name='Жұмыс тапсырмасы')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('asset', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='schedules', to='service.asset', verbose_name='Жабдық')),
                ('engineer', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='service_schedules', to=settings.AUTH_USER_MODEL, verbose_name='Жауапты инженер')),
            ],
            options={
                'verbose_name': 'Қызмет көрсету кестесі',
                'verbose_name_plural': 'Қызмет көрсету кестесі',
                'ordering': ['planned_date', '-created_at'],
            },
        ),
        migrations.CreateModel(
            name='WorkLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('performed_at', models.DateField(default=django.utils.timezone.localdate, verbose_name='Орындалған күні')),
                ('summary', models.TextField(verbose_name='Орындалған жұмыс сипаттамасы')),
                ('parts_used', models.TextField(blank=True, verbose_name='Қолданылған қосалқы бөлшектер')),
                ('cost', models.DecimalField(decimal_places=2, default=0, max_digits=12, validators=[django.core.validators.MinValueValidator(0)], verbose_name='Шығын сомасы (₸)')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('asset', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='work_logs', to='service.asset', verbose_name='Жабдық')),
                ('engineer', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='work_logs', to=settings.AUTH_USER_MODEL, verbose_name='Орындаған инженер')),
                ('schedule', models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='work_log', to='service.serviceschedule', verbose_name='Кесте жазбасы')),
            ],
            options={
                'verbose_name': 'Жөндеу тарихы',
                'verbose_name_plural': 'Жөндеу тарихы',
                'ordering': ['-performed_at', '-created_at'],
            },
        ),
        migrations.CreateModel(
            name='ClientOrder',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('service_kind', models.CharField(choices=[('routine', 'Жоспарлы ТҚК'), ('repair', 'Жөндеу жұмысы')], default='repair', max_length=20, verbose_name='Қызмет түрі')),
                ('urgency', models.CharField(choices=[('normal', 'Қалыпты (Жоспарлы)'), ('high', 'Жоғары (24 сағат ішінде)'), ('critical', 'Шұғыл (Тоқтап тұр)')], default='normal', max_length=20, verbose_name='Басымдық')),
                ('desired_date', models.DateField(default=django.utils.timezone.localdate, verbose_name='Қалаулы күні')),
                ('contact_phone', models.CharField(max_length=32, verbose_name='Байланыс телефоны')),
                ('description', models.TextField(verbose_name='Ақау немесе қызмет сипаттамасы')),
                ('status', models.CharField(choices=[('new', 'Жаңа өтінім'), ('approved', 'Қабылданды (Кестеге қойылды)'), ('rejected', 'Қабылданбады')], default='new', max_length=20, verbose_name='Мәртебесі')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('asset', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='client_orders', to='service.asset', verbose_name='Жабдық')),
                ('client', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='client_orders', to=settings.AUTH_USER_MODEL, verbose_name='Клиент')),
                ('schedule', models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='client_order', to='service.serviceschedule', verbose_name='Құрылған кесте тапсырмасы')),
            ],
            options={
                'verbose_name': 'Клиент тапсырысы',
                'verbose_name_plural': 'Клиент тапсырыстары',
                'ordering': ['-created_at'],
            },
        ),
    ]

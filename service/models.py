from django.utils.translation import gettext_lazy as _
from datetime import timedelta
from .catalog_labels import catalog_label
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone


class AssetCategory(models.Model):
    MODEL_TYPE_CNC = 'cnc'
    MODEL_TYPE_COMPRESSOR = 'compressor'
    MODEL_TYPE_GENERATOR = 'generator'
    MODEL_TYPE_ROBOT = 'robot'

    MODEL_3D_CHOICES = [
        (MODEL_TYPE_CNC, '3D: CNC Станок'),
        (MODEL_TYPE_COMPRESSOR, '3D: Компрессор'),
        (MODEL_TYPE_GENERATOR, '3D: Дизель-генератор'),
        (MODEL_TYPE_ROBOT, _('3D: Өнеркәсіптік манипулятор')),
        ('pump', _('3D: Сорғы')),
        ('motor', _('3D: Электрқозғалтқыш')),
        ('conveyor', '3D: Конвейер'),
        ('fan', _('3D: Желдеткіш')),
        ('lathe', _('Токарь станогы')),
        ('press', _('Гидравликалық пресс')),
        ('transformer', 'Трансформатор'),
        ('cooler', _('Салқындатқыш')),
    ]

    title = models.CharField('Санат атауы', max_length=120, unique=True)
    code = models.CharField('Код', max_length=24, unique=True)
    model_3d_type = models.CharField(
        '3D модель түрі',
        max_length=24,
        choices=MODEL_3D_CHOICES,
        default=MODEL_TYPE_CNC,
    )

    class Meta:
        ordering = ['title']
        verbose_name = 'Жабдық санаты'
        verbose_name_plural = 'Жабдық санаттары'

    def __str__(self):
        return f"{catalog_label(self.title)} ({self.code})"


class Asset(models.Model):
    STATE_OPERATIONAL = 'operational'
    STATE_ATTENTION = 'attention'
    STATE_OUT_OF_SERVICE = 'out_of_service'

    STATE_CHOICES = [
        (STATE_OPERATIONAL, _('Қалыпты жұмыста')),
        (STATE_ATTENTION, _('Тексеруді қажет етеді')),
        (STATE_OUT_OF_SERVICE, _('Уақытша тоқтатылған')),
    ]

    title = models.CharField(_('Жабдық атауы'), max_length=200)
    asset_tag = models.CharField(_('Инвентарлық нөмірі'), max_length=50, unique=True)
    category = models.ForeignKey(
        AssetCategory,
        on_delete=models.PROTECT,
        related_name='assets',
        verbose_name=_('Санаты'),
    )
    zone = models.CharField(_('Учаске / Бөлімше'), max_length=140)
    interval_days = models.PositiveIntegerField(
        _('Қызмет көрсету аралығы (күн)'),
        default=60,
        validators=[MinValueValidator(1)],
        help_text='Әр қызмет көрсетуден кейін келесі мерзім осы аралықпен есептеледі',
    )
    last_service_at = models.DateField(_('Соңғы қызмет күні'), null=True, blank=True)
    next_service_at = models.DateField(_('Келесі жоспарлы күн'), null=True, blank=True)
    state = models.CharField(_('Ағымдағы күйі'), max_length=24, choices=STATE_CHOICES, default=STATE_OPERATIONAL)
    is_archived = models.BooleanField('Архивтелген', default=False)
    notes = models.TextField(_('Техникалық ескертпе'), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['is_archived', 'next_service_at', 'title']
        verbose_name = _('Жабдық')
        verbose_name_plural = _('Жабдықтар тізілімі')

    def __str__(self):
        return f"{catalog_label(self.title)} [{self.asset_tag}]"

    @property
    def service_overdue(self):
        return bool(not self.is_archived and self.next_service_at and self.next_service_at < timezone.localdate())

    def compute_next_date(self, performed_date):
        return performed_date + timedelta(days=self.interval_days)


class ServiceSchedule(models.Model):
    KIND_ROUTINE = 'routine'
    KIND_REPAIR = 'repair'
    KIND_CHOICES = [
        (KIND_ROUTINE, _('Жоспарлы ТҚК')),
        (KIND_REPAIR, _('Жөндеу жұмысы')),
    ]

    STATUS_OPEN = 'open'
    STATUS_DONE = 'done'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_OPEN, _('Жоспарланған')),
        (STATUS_DONE, _('Орындалды')),
        (STATUS_CANCELLED, _('Күші жойылды')),
    ]

    asset = models.ForeignKey(
        Asset,
        on_delete=models.CASCADE,
        related_name='schedules',
        verbose_name=_('Жабдық'),
    )
    kind = models.CharField(_('Жұмыс түрі'), max_length=20, choices=KIND_CHOICES, default=KIND_ROUTINE)
    planned_date = models.DateField(_('Жоспарлы мерзімі'))
    engineer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='service_schedules',
        verbose_name=_('Жауапты инженер'),
    )
    status = models.CharField(_('Мәртебесі'), max_length=20, choices=STATUS_CHOICES, default=STATUS_OPEN)
    instruction = models.TextField(_('Жұмыс тапсырмасы'), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['planned_date', '-created_at']
        verbose_name = _('Қызмет көрсету кестесі')
        verbose_name_plural = _('Қызмет көрсету кестесі')

    def __str__(self):
        return f"{self.asset.asset_tag} • {self.planned_date}"

    @property
    def is_overdue(self):
        return self.status == self.STATUS_OPEN and self.planned_date < timezone.localdate()

    @property
    def days_overdue(self):
        if not self.is_overdue:
            return 0
        return (timezone.localdate() - self.planned_date).days

    @transaction.atomic
    def finalize_work(self, *, actor, performed_at, summary, parts_used='', cost=0):
        locked = ServiceSchedule.objects.select_for_update().get(pk=self.pk)
        self.refresh_from_db()
        self.asset = Asset.objects.select_for_update().get(pk=locked.asset_id)
        if not (actor.is_superuser or actor.is_staff or actor.groups.filter(name__in=['Manager', 'Engineer']).exists()):
            raise ValidationError(_('Рұқсат жоқ.'))
        if self.engineer_id and self.engineer_id != actor.pk and not (actor.is_staff or actor.is_superuser or actor.groups.filter(name='Manager').exists()):
            raise ValidationError(_('Жұмыс басқа инженерге бекітілген.'))
        if self.asset.last_service_at and performed_at < self.asset.last_service_at:
            raise ValidationError(_('Орындалған күн соңғы қызмет күнінен бұрын болмауы тиіс.'))
        if not summary.strip() or cost < 0:
            raise ValidationError(_('Сипаттама мен шығынды тексеріңіз.'))
        if self.status != self.STATUS_OPEN:
            raise ValidationError(_('Тек ашық тұрған тапсырманы ғана жабуға болады.'))
        if self.asset.is_archived:
            raise ValidationError(_('Архивтелген жабдық бойынша жұмысты тіркеуге болмайды.'))
        if performed_at > timezone.localdate():
            raise ValidationError(_('Орындалған күн бүгінгі күннен кейін болуы мүмкін емес.'))

        self.status = self.STATUS_DONE
        self.engineer = actor
        self.save(update_fields=['status', 'engineer'])

        log_entry = WorkLog.objects.create(
            schedule=self,
            asset=self.asset,
            engineer=actor,
            performed_at=performed_at,
            summary=summary,
            parts_used=parts_used,
            cost=cost,
        )

        next_date = self.asset.compute_next_date(performed_at)
        self.asset.last_service_at = performed_at
        self.asset.next_service_at = next_date
        self.asset.state = Asset.STATE_OPERATIONAL
        self.asset.save(update_fields=['last_service_at', 'next_service_at', 'state'])

        ServiceSchedule.objects.filter(asset=self.asset, kind=self.KIND_ROUTINE, status=self.STATUS_OPEN).update(status=self.STATUS_CANCELLED)
        ServiceSchedule.objects.create(
                asset=self.asset,
                kind=self.KIND_ROUTINE,
                planned_date=next_date,
                engineer=actor,
                instruction=f'Автоматты келесі ТҚК (аралық: {self.asset.interval_days} күн)',
            )

        return log_entry


class WorkLog(models.Model):
    schedule = models.OneToOneField(
        ServiceSchedule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='work_log',
        verbose_name='Кесте жазбасы',
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.CASCADE,
        related_name='work_logs',
        verbose_name=_('Жабдық'),
    )
    engineer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='work_logs',
        verbose_name='Орындаған инженер',
    )
    performed_at = models.DateField(_('Орындалған күні'), default=timezone.localdate)
    summary = models.TextField(_('Орындалған жұмыс сипаттамасы'))
    parts_used = models.TextField(_('Қолданылған қосалқы бөлшектер'), blank=True)
    cost = models.DecimalField(
        _('Шығын сомасы (₸)'),
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-performed_at', '-created_at']
        verbose_name = _('Жөндеу тарихы')
        verbose_name_plural = _('Жөндеу тарихы')

    def __str__(self):
        return f"{self.asset.asset_tag} — {self.performed_at}"


class ClientOrder(models.Model):
    URGENCY_NORMAL = 'normal'
    URGENCY_HIGH = 'high'
    URGENCY_CRITICAL = 'critical'
    URGENCY_CHOICES = [
        (URGENCY_NORMAL, _('Қалыпты (Жоспарлы)')),
        (URGENCY_HIGH, _('Жоғары (24 сағат ішінде)')),
        (URGENCY_CRITICAL, _('Шұғыл (Тоқтап тұр)')),
    ]

    STATUS_NEW = 'new'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_CHOICES = [
        (STATUS_NEW, _('Жаңа өтінім')),
        (STATUS_APPROVED, 'Қабылданды (Кестеге қойылды)'),
        (STATUS_REJECTED, _('Қабылданбады')),
    ]

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='client_orders',
        verbose_name='Клиент',
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.CASCADE,
        related_name='client_orders',
        verbose_name=_('Жабдық'),
    )
    service_kind = models.CharField(
        _('Қызмет түрі'),
        max_length=20,
        choices=ServiceSchedule.KIND_CHOICES,
        default=ServiceSchedule.KIND_REPAIR,
    )
    urgency = models.CharField(_('Басымдық'), max_length=20, choices=URGENCY_CHOICES, default=URGENCY_NORMAL)
    desired_date = models.DateField('Қалаулы күні', default=timezone.localdate)
    contact_phone = models.CharField('Байланыс телефоны', max_length=32)
    description = models.TextField('Ақау немесе қызмет сипаттамасы')
    status = models.CharField(_('Мәртебесі'), max_length=20, choices=STATUS_CHOICES, default=STATUS_NEW)
    schedule = models.OneToOneField(
        ServiceSchedule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='client_order',
        verbose_name='Құрылған кесте тапсырмасы',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Клиент тапсырысы'
        verbose_name_plural = _('Клиент тапсырыстары')

    def __str__(self):
        return f"#{self.pk} • {self.asset.title} ({self.client.username})"

    @transaction.atomic
    def approve_to_schedule(self, engineer=None):
        if self.status != self.STATUS_NEW:
            raise ValidationError('Тек жаңа өтінімді ғана қабылдауға болады.')
        sched = ServiceSchedule.objects.create(
            asset=self.asset,
            kind=self.service_kind,
            planned_date=self.desired_date,
            engineer=engineer,
            instruction=f"[Клиент #{self.pk}: {self.client.get_full_name() or self.client.username}, тел: {self.contact_phone}] {self.description}",
        )
        self.status = self.STATUS_APPROVED
        self.schedule = sched
        self.save(update_fields=['status', 'schedule'])
        if self.urgency == self.URGENCY_CRITICAL and self.asset.state == Asset.STATE_OPERATIONAL:
            self.asset.state = Asset.STATE_ATTENTION
            self.asset.save(update_fields=['state'])
        return sched


class AuditEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=100)
    target = models.CharField(max_length=200)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']


class UserProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    photo = models.ImageField(upload_to='avatars/', blank=True)

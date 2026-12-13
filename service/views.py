from .catalog_labels import RU, catalog_label
from functools import wraps
from datetime import timedelta
import csv
from django.http import HttpResponse
from django.core.paginator import Paginator
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import AssetForm, ClientOrderForm, CompleteWorkForm, RegistrationForm, ScheduleForm
from django.db import transaction
from .forms import CorrectionForm
from .models import AuditEvent, Asset, AssetCategory, ClientOrder, ServiceSchedule, WorkLog


def user_is_manager(user):
    return user.is_authenticated and (
        user.is_superuser or user.is_staff or user.groups.filter(name='Manager').exists()
    )


def user_is_engineer(user):
    return user.is_authenticated and (
        user_is_manager(user) or user.groups.filter(name='Engineer').exists()
    )


def get_role_label(user):
    if user_is_manager(user):
        return 'Басшы'
    if user.groups.filter(name='Engineer').exists():
        return 'Инженер'
    return 'Клиент'


def base_ctx(request, extra=None):
    ctx = {
        'is_manager': user_is_manager(request.user),
        'is_engineer': user_is_engineer(request.user),
        'role_label': get_role_label(request.user) if request.user.is_authenticated else '',
        'pending_orders_count': ClientOrder.objects.filter(status=ClientOrder.STATUS_NEW).count(),
    }
    if extra:
        ctx.update(extra)
    return ctx


def manager_required(view_func):
    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not user_is_manager(request.user):
            raise PermissionDenied('Бұл әрекет тек басшы рөліне рұқсат етілген.')
        return view_func(request, *args, **kwargs)
    return _wrapped


def engineer_required(view_func):
    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not user_is_engineer(request.user):
            raise PermissionDenied('Бұл бөлім тек инженерлер мен басшыларға арналған.')
        return view_func(request, *args, **kwargs)
    return _wrapped


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.first_name = form.cleaned_data['first_name']
            user.save()
            role_name = form.cleaned_data['role']
            group, _ = Group.objects.get_or_create(name=role_name)
            user.groups.add(group)
            login(request, user)
            label = 'Клиент' if role_name == 'Client' else 'Инженер'
            messages.success(request, f'FAST Service жүйесіне қош келдіңіз! Сізге «{label}» рөлі берілді.')
            return redirect('dashboard')
    else:
        form = RegistrationForm()
    return render(request, 'service/register.html', {'form': form})


@login_required
def dashboard(request):
    today = timezone.localdate()
    is_mgr = user_is_manager(request.user)
    is_eng = user_is_engineer(request.user)

    if not is_eng:
        my_orders = ClientOrder.objects.filter(client=request.user).select_related('asset', 'schedule')
        featured_assets = Asset.objects.filter(is_archived=False).select_related('category')[:6]
        return render(request, 'service/client_portal.html', base_ctx(request, {
            'my_orders': my_orders,
            'featured_assets': featured_assets,
        }))

    overdue_qs = ServiceSchedule.objects.filter(
        status=ServiceSchedule.STATUS_OPEN,
        planned_date__lt=today,
        asset__is_archived=False,
    ).select_related('asset', 'engineer')

    upcoming_qs = ServiceSchedule.objects.filter(
        status=ServiceSchedule.STATUS_OPEN,
        planned_date__gte=today,
        asset__is_archived=False,
    ).select_related('asset', 'engineer')

    if not is_mgr:
        overdue_qs = overdue_qs.filter(Q(engineer=request.user) | Q(engineer__isnull=True))
        upcoming_qs = upcoming_qs.filter(Q(engineer=request.user) | Q(engineer__isnull=True))

    recent_logs = WorkLog.objects.select_related('asset', 'engineer')[:8]
    active_assets = Asset.objects.filter(is_archived=False).select_related('category')
    new_orders = ClientOrder.objects.filter(status=ClientOrder.STATUS_NEW).select_related('client', 'asset')[:5]

    return render(request, 'service/dashboard.html', base_ctx(request, {
        'active_assets_count': active_assets.count(),
        'showcase_assets': active_assets[:4],
        'overdue_list': overdue_qs,
        'upcoming_list': upcoming_qs[:10],
        'recent_logs': recent_logs,
        'new_orders': new_orders,
    }))


@login_required
def asset_list(request):
    q = request.GET.get('q', '').strip()
    state_filter = request.GET.get('state', '').strip()
    category_filter = request.GET.get('category', '').strip()
    show_archived = request.GET.get('archived') == '1'

    assets = Asset.objects.select_related('category')
    if not show_archived or not user_is_manager(request.user):
        assets = assets.filter(is_archived=False)

    if q:
        assets = assets.filter(
            Q(title__icontains=q) |
            Q(asset_tag__icontains=q) |
            Q(zone__icontains=q) | Q(title__in=[k for k,v in RU.items() if q.casefold() in v.casefold()]) | Q(zone__in=[k for k,v in RU.items() if q.casefold() in v.casefold()])
        )
    if state_filter:
        assets = assets.filter(state=state_filter)
    if category_filter.isdecimal():
        assets = assets.filter(category_id=category_filter)
    due = request.GET.get('due', '')
    today = timezone.localdate()
    if due == 'overdue':
        assets = assets.filter(next_service_at__lt=today)
    elif due == 'soon':
        assets = assets.filter(next_service_at__range=(today, today + timedelta(days=14)))
    elif due == 'missing':
        assets = assets.filter(next_service_at__isnull=True)
    sort = request.GET.get('sort', 'due')
    assets = assets.order_by(*{'name': ['title', 'pk'], 'tag': ['asset_tag', 'pk'], 'due': ['next_service_at', 'pk']}.get(sort, ['next_service_at', 'pk']))
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="equipment.csv"'
        response.write('\ufeff')
        writer = csv.writer(response)
        writer.writerow(['Инв. №', 'Атауы', 'Санат', 'Учаске', 'Күйі', 'Келесі ТҚК'])
        def safe(value):
            value = str(value or '')
            return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value
        for a in assets:
            writer.writerow([safe(v) for v in (a.asset_tag, catalog_label(a.title), catalog_label(a.category.title), catalog_label(a.zone), a.get_state_display(), a.next_service_at)])
        return response
    params = request.GET.copy()
    for key in ('page', 'export', 'view'):
        params.pop(key, None)
    page = Paginator(assets, 8).get_page(request.GET.get('page'))
    view_mode = 'table' if request.GET.get('view') == 'table' else 'cards' 

    return render(request, 'service/asset_list.html', base_ctx(request, {
        'assets': page, 'page': page, 'params': params.urlencode(), 'view_mode': view_mode, 'due': due, 'sort': sort,
        'categories': AssetCategory.objects.all(),
        'state_choices': Asset.STATE_CHOICES,
        'q': q,
        'state_filter': state_filter,
        'category_filter': category_filter,
        'show_archived': show_archived,
    }))


@login_required
def asset_detail(request, pk):
    asset = get_object_or_404(Asset.objects.select_related('category'), pk=pk)
    open_schedules = asset.schedules.filter(status=ServiceSchedule.STATUS_OPEN).select_related('engineer')
    logs = asset.work_logs.select_related('engineer')
    return render(request, 'service/asset_detail.html', base_ctx(request, {
        'asset': asset,
        'open_schedules': open_schedules,
        'logs': logs,
    }))


@manager_required
def asset_create(request):
    if request.method == 'POST':
        form = AssetForm(request.POST)
        if form.is_valid():
            asset = form.save()
            audit(request, "Жабдық қосылды", asset)
            if asset.next_service_at:
                ServiceSchedule.objects.create(
                    asset=asset,
                    kind=ServiceSchedule.KIND_ROUTINE,
                    planned_date=asset.next_service_at,
                    instruction='Бастапқы жоспарлы ТҚК',
                )
            messages.success(request, f'«{asset.title}» жабдықтар тізіліміне қосылды.')
            return redirect('asset_detail', pk=asset.pk)
    else:
        form = AssetForm()
    return render(request, 'service/asset_form.html', base_ctx(request, {
        'form': form,
        'page_title': 'Жаңа жабдық қосу',
    }))


@manager_required
def asset_edit(request, pk):
    asset = get_object_or_404(Asset, pk=pk)
    if request.method == 'POST':
        form = AssetForm(request.POST, instance=asset)
        if form.is_valid():
            form.save()
            audit(request, "Жабдық өңделді", asset)
            messages.success(request, 'Жабдық деректері жаңартылды.')
            return redirect('asset_detail', pk=asset.pk)
    else:
        form = AssetForm(instance=asset)
    return render(request, 'service/asset_form.html', base_ctx(request, {
        'form': form,
        'asset': asset,
        'page_title': f'Өңдеу: {asset.title}',
    }))


@manager_required
def asset_archive_toggle(request, pk):
    asset = get_object_or_404(Asset, pk=pk)
    if request.method == 'POST':
        asset.is_archived = not asset.is_archived
        asset.save(update_fields=['is_archived'])
        audit(request, "Архив күйі өзгерді", asset)
        msg = 'Жабдық архивке жіберілді (тарих сақталды).' if asset.is_archived else 'Жабдық архивтен қайтарылды.'
        messages.info(request, msg)
        return redirect('asset_detail', pk=asset.pk)
    return render(request, 'service/confirm_archive.html', base_ctx(request, {'asset': asset}))


@manager_required
def schedule_create(request):
    initial = {}
    asset_id = request.GET.get('asset')
    if asset_id:
        initial['asset'] = asset_id
    if request.method == 'POST':
        form = ScheduleForm(request.POST)
        if form.is_valid():
            item = form.save()
            audit(request, "Жұмыс жоспарланды", item)
            messages.success(request, 'Қызмет көрсету кестесіне жаңа тапсырма қосылды.')
            return redirect('asset_detail', pk=item.asset.pk)
    else:
        form = ScheduleForm(initial=initial)
    return render(request, 'service/schedule_form.html', base_ctx(request, {'form': form}))


@engineer_required
def complete_schedule(request, pk):
    schedule = get_object_or_404(ServiceSchedule.objects.select_related('asset', 'asset__category'), pk=pk)
    is_mgr = user_is_manager(request.user)

    if schedule.engineer and schedule.engineer != request.user and not is_mgr:
        raise PermissionDenied('Бұл жұмыс басқа инженерге бекітілген.')

    if schedule.status != ServiceSchedule.STATUS_OPEN:
        messages.error(request, 'Бұл тапсырма бұрын жабылған немесе күші жойылған.')
        return redirect('asset_detail', pk=schedule.asset.pk)

    if request.method == 'POST':
        form = CompleteWorkForm(request.POST)
        if form.is_valid():
            try:
                schedule.finalize_work(
                    actor=request.user,
                    performed_at=form.cleaned_data['performed_at'],
                    summary=form.cleaned_data['summary'],
                    parts_used=form.cleaned_data['parts_used'],
                    cost=form.cleaned_data['cost'],
                )
                audit(request, "Жұмыс аяқталды", schedule)
                next_str = schedule.asset.next_service_at.strftime('%d.%m.%Y')
                messages.success(
                    request,
                    f'Орындалған жұмыс тіркелді. Келесі ТҚК күні есептелді: {next_str}.',
                )
                return redirect('asset_detail', pk=schedule.asset.pk)
            except ValidationError as exc:
                messages.error(request, '; '.join(exc.messages))
    else:
        form = CompleteWorkForm()

    return render(request, 'service/complete_work.html', base_ctx(request, {
        'schedule': schedule,
        'form': form,
    }))


@login_required
def history_list(request):
    q = request.GET.get('q', '').strip()
    logs = WorkLog.objects.select_related('asset', 'engineer')
    if q:
        logs = logs.filter(
            Q(asset__title__icontains=q) |
            Q(asset__asset_tag__icontains=q) |
            Q(summary__icontains=q)
        )
    return render(request, 'service/history_list.html', base_ctx(request, {
        'logs': logs,
        'q': q,
    }))


@login_required
def order_list(request):
    is_mgr = user_is_manager(request.user)
    is_eng = user_is_engineer(request.user)

    orders = ClientOrder.objects.select_related('client', 'asset', 'schedule')
    if not is_eng:
        orders = orders.filter(client=request.user)

    status_filter = request.GET.get('status', '').strip()
    if status_filter:
        orders = orders.filter(status=status_filter)

    engineers = User.objects.filter(groups__name__in=['Engineer', 'Manager']).distinct() if is_mgr else []

    return render(request, 'service/order_list.html', base_ctx(request, {
        'orders': orders,
        'status_choices': ClientOrder.STATUS_CHOICES,
        'status_filter': status_filter,
        'engineers': engineers,
    }))


@login_required
def order_create(request):
    initial = {}
    asset_id = request.GET.get('asset')
    if asset_id:
        initial['asset'] = asset_id

    if request.method == 'POST':
        form = ClientOrderForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.client = request.user
            order.save()
            messages.success(request, f'№{order.pk} тапсырысыңыз сәтті қабылданды! Басшы тексерген соң кестеге қойылады.')
            return redirect('order_list')
    else:
        form = ClientOrderForm(initial=initial)

    return render(request, 'service/order_form.html', base_ctx(request, {
        'form': form,
    }))


@manager_required
def order_decide(request, pk):
    order = get_object_or_404(ClientOrder.objects.select_related('asset', 'client'), pk=pk)
    if request.method != 'POST':
        return redirect('order_list')

    action = request.POST.get('action')
    if action == 'approve':
        eng_id = request.POST.get('engineer_id')
        engineer = User.objects.filter(pk=eng_id, groups__name='Engineer').first() if eng_id and eng_id.isdecimal() else None
        if eng_id and engineer is None:
            messages.error(request, 'Инженер дұрыс таңдалмаған.')
            return redirect('order_list')
        try:
            order.approve_to_schedule(engineer=engineer)
            audit(request, "Тапсырыс қабылданды", order)
            messages.success(request, f'№{order.pk} клиент тапсырысы қабылданып, қызмет көрсету кестесіне қосылды.')
        except ValidationError as exc:
            messages.error(request, '; '.join(exc.messages))
    elif action == 'reject':
        if order.status == ClientOrder.STATUS_NEW:
            order.status = ClientOrder.STATUS_REJECTED
            order.save(update_fields=['status'])
            audit(request, 'Тапсырыс қабылданбады', order)
            messages.info(request, f'№{order.pk} тапсырыс қабылданбады.')
    return redirect('order_list')


@engineer_required
def schedule_list(request):
    today = timezone.localdate()
    items = ServiceSchedule.objects.filter(asset__is_archived=False).select_related('asset', 'engineer')
    if not user_is_manager(request.user):
        items = items.filter(Q(engineer=request.user) | Q(engineer__isnull=True))
    status = request.GET.get('status', 'open')
    q = request.GET.get('q', '').strip()
    if status == 'overdue':
        items = items.filter(status='open', planned_date__lt=today)
    elif status in ('open', 'done', 'cancelled'):
        items = items.filter(status=status)
    if q:
        items = items.filter(Q(asset__title__icontains=q) | Q(asset__asset_tag__icontains=q))
    page = Paginator(items, 20).get_page(request.GET.get('page'))
    return render(request, 'service/schedule_list.html', base_ctx(request, {'page': page, 'q': q, 'status': status}))

@engineer_required
def calendar_view(request):
    import calendar
    from datetime import date
    today = timezone.localdate()
    try:
        month = date.fromisoformat(request.GET.get('month', today.strftime('%Y-%m') + '-01')).replace(day=1)
        if not 1901 <= month.year <= 2099:
            raise ValueError()
    except ValueError:
        month = today.replace(day=1)
    previous = (month - timedelta(days=1)).replace(day=1)
    following = (month + timedelta(days=32)).replace(day=1)
    items = ServiceSchedule.objects.filter(asset__is_archived=False, status='open', planned_date__gte=month, planned_date__lt=following).select_related('asset')
    if not user_is_manager(request.user):
        items = items.filter(Q(engineer=request.user) | Q(engineer__isnull=True))
    by_day = {}
    for item in items:
        by_day.setdefault(item.planned_date, []).append(item)
    days = [{'date': d, 'items': by_day.get(d, []), 'current': d.month == month.month, 'today': d == today} for week in calendar.Calendar().monthdatescalendar(month.year, month.month) for d in week]
    return render(request, 'service/calendar.html', base_ctx(request, {'days':days,'month':month,'previous':previous,'following':following}))

@manager_required
def analytics_view(request):
    from django.db.models import Sum, Count
    logs = WorkLog.objects.select_related('asset','engineer')
    if request.GET.get('export') in ('xlsx', 'pdf'):
        from .exports import export_logs
        return export_logs(logs, request.GET['export'])
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="maintenance.csv"'
        response.write('\ufeff')
        writer = csv.writer(response)
        def safe(value):
            value = str(value)
            return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value
        writer.writerow(['Күні','Жабдық','Жұмыс','Инженер','Шығын (KZT)'])
        for log in logs:
            writer.writerow([log.performed_at,safe(log.asset.title),safe(log.summary),safe(log.engineer or ''),log.cost])
        return response
    rows = list(logs.values('asset__title').annotate(total=Sum('cost'), count=Count('id')).order_by('-total'))
    total = logs.aggregate(total=Sum('cost'))['total'] or 0
    for row in rows:
        row['share'] = int(row['total'] / total * 100) if total else 0
    overdue = ServiceSchedule.objects.filter(asset__is_archived=False,status='open',planned_date__lt=timezone.localdate()).count()
    return render(request,'service/analytics.html',base_ctx(request,{'rows':rows,'total':total,'count':logs.count(),'overdue':overdue,'engineers':logs.values('engineer__username').annotate(total=Sum('cost'),count=Count('id')).order_by('-count'),'monthly':logs.annotate(month=__import__('django.db.models.functions',fromlist=['TruncMonth']).TruncMonth('performed_at')).values('month').annotate(count=Count('id'),total=Sum('cost')).order_by('-month')[:12]}))


def audit(request, action, obj, details=None):
    AuditEvent.objects.create(actor=request.user, action=action, target=f'{obj._meta.model_name} #{obj.pk}', details=details or {})

@manager_required
def audit_list(request):
    page = Paginator(AuditEvent.objects.select_related('actor'), 30).get_page(request.GET.get('page'))
    return render(request, 'service/audit.html', base_ctx(request, {'page':page}))

@manager_required
@transaction.atomic
def correct_history(request, pk):
    log = get_object_or_404(WorkLog.objects.select_for_update(), pk=pk)
    fields = ('summary','parts_used','cost')
    form = CorrectionForm(request.POST if request.method == 'POST' else None, initial={k:getattr(log,k) for k in fields})
    if request.method == 'POST' and form.is_valid():
        before = {k:str(getattr(log,k)) for k in fields}
        for k in fields: setattr(log,k,form.cleaned_data[k])
        log.save(update_fields=fields)
        audit(request, 'Жөндеу жазбасы түзетілді', log, {'before':before,'after':{k:str(getattr(log,k)) for k in fields},'reason':form.cleaned_data['reason']})
        messages.success(request,'Түзету сақталды.')
        return redirect('history_list')
    return render(request,'service/correction.html',base_ctx(request,{'form':form,'log':log}))

@engineer_required
def notifications(request):
    today = timezone.localdate()
    items = ServiceSchedule.objects.filter(status='open',asset__is_archived=False,planned_date__lte=today+timedelta(days=14)).select_related('asset','engineer').order_by('planned_date')
    if not user_is_manager(request.user): items = items.filter(Q(engineer=request.user)|Q(engineer__isnull=True))
    return render(request,'service/notifications.html',base_ctx(request,{'items':items,'today':today}))

@login_required
def asset_qr(request, pk):
    import qrcode
    from qrcode.image.svg import SvgPathImage
    from django.urls import reverse
    asset = get_object_or_404(Asset,pk=pk)
    img = qrcode.make(request.build_absolute_uri(reverse('asset_detail',args=[asset.pk])),image_factory=SvgPathImage)
    response = HttpResponse(content_type='image/svg+xml')
    img.save(response)
    return response

@login_required
def profile_view(request):
    from .forms import ProfileForm
    from .models import UserProfile
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST if request.method == 'POST' else None, request.FILES if request.method == 'POST' else None, instance=profile, user=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Профиль сақталды / Профиль сохранён')
        return redirect('profile')
    return render(request, 'service/profile.html', base_ctx(request, {'form':form,'profile':profile}))

@login_required
def profile_photo(request):
    from .models import UserProfile
    from django.http import FileResponse, Http404
    profile = UserProfile.objects.filter(user=request.user).first()
    if not profile or not profile.photo: raise Http404()
    return FileResponse(profile.photo.open('rb'), content_type='image/png')

from django.views.decorators.http import require_POST
@require_POST
def language_view(request):
    request.session['fast_language'] = 'ru' if request.POST.get('language') == 'ru' else 'kk'
    from django.utils.http import url_has_allowed_host_and_scheme
    target = request.POST.get('next', '')
    if target.startswith('/') and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        response = redirect(target)
    else:
        response = redirect('dashboard')
    from django.conf import settings
    response.set_cookie(settings.LANGUAGE_COOKIE_NAME, request.session['fast_language'], max_age=31536000, samesite='Lax', secure=request.is_secure())
    return response


from django.contrib.auth.views import PasswordChangeView
class ProfilePasswordChangeView(PasswordChangeView):
    def get_context_data(self, **kwargs):
        return base_ctx(self.request, super().get_context_data(**kwargs))

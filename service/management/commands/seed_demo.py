from datetime import timedelta
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.utils import timezone
from service.models import Asset, AssetCategory, ClientOrder, ServiceSchedule, WorkLog


class Command(BaseCommand):
    help = 'FAST Service демо деректерін жүктеу (Басшы, Инженер, Клиент және 3D жабдықтар)'

    def handle(self, *args, **options):
        mgr_group, _ = Group.objects.get_or_create(name='Manager')
        eng_group, _ = Group.objects.get_or_create(name='Engineer')
        cli_group, _ = Group.objects.get_or_create(name='Client')

        manager, _ = User.objects.get_or_create(
            username='manager',
            defaults={'first_name': 'Айбек Сүлейменов', 'is_staff': True},
        )
        manager.set_password('Manager12345!')
        manager.is_staff = True
        manager.save()
        manager.groups.add(mgr_group)

        engineer, _ = User.objects.get_or_create(
            username='engineer',
            defaults={'first_name': 'Данияр Қасымов'},
        )
        engineer.set_password('Engineer12345!')
        engineer.save()
        engineer.groups.add(eng_group)

        client_user, _ = User.objects.get_or_create(
            username='client',
            defaults={'first_name': 'Нұрлан Төлегенов'},
        )
        client_user.set_password('Client12345!')
        client_user.save()
        client_user.groups.add(cli_group)

        cat_cnc, _ = AssetCategory.objects.get_or_create(
            title='CNC Станоктар мен орталықтар',
            defaults={'code': 'CNC', 'model_3d_type': AssetCategory.MODEL_TYPE_CNC},
        )
        cat_comp, _ = AssetCategory.objects.get_or_create(
            title='Компрессорлық станциялар',
            defaults={'code': 'AIR', 'model_3d_type': AssetCategory.MODEL_TYPE_COMPRESSOR},
        )
        cat_gen, _ = AssetCategory.objects.get_or_create(
            title='Энергетикалық генераторлар',
            defaults={'code': 'PWR', 'model_3d_type': AssetCategory.MODEL_TYPE_GENERATOR},
        )
        cat_rob, _ = AssetCategory.objects.get_or_create(
            title='Өнеркәсіптік робот-манипуляторлар',
            defaults={'code': 'RBT', 'model_3d_type': AssetCategory.MODEL_TYPE_ROBOT},
        )

        today = timezone.localdate()

        a1, _ = Asset.objects.get_or_create(
            asset_tag='FAST-101',
            defaults={
                'title': 'CNC Фрезерлік орталық Haas VF-2',
                'category': cat_cnc,
                'zone': '№1 Механикалық цех',
                'interval_days': 45,
                'last_service_at': today - timedelta(days=52),
                'next_service_at': today - timedelta(days=7),
                'state': Asset.STATE_ATTENTION,
                'notes': '5-осьті дәлдік өңдеу кешені. Шпиндель айналымы 12 000 айн/мин.',
            },
        )
        a2, _ = Asset.objects.get_or_create(
            asset_tag='FAST-204',
            defaults={
                'title': 'Бұрандалы компрессор Atlas Copco GA-37',
                'category': cat_comp,
                'zone': 'Компрессорлық блок',
                'interval_days': 60,
                'last_service_at': today - timedelta(days=48),
                'next_service_at': today + timedelta(days=12),
                'state': Asset.STATE_OPERATIONAL,
                'notes': 'Жұмыс қысымы 8.5 бар, автоматты салқындату контуры бар.',
            },
        )
        a3, _ = Asset.objects.get_or_create(
            asset_tag='FAST-309',
            defaults={
                'title': 'Резервтік дизель-генератор Caterpillar 250 кВт',
                'category': cat_gen,
                'zone': 'Энергоблок B',
                'interval_days': 90,
                'last_service_at': today - timedelta(days=95),
                'next_service_at': today - timedelta(days=5),
                'state': Asset.STATE_ATTENTION,
                'notes': 'Авариялық қоректендіру желісі, AVR автоматика блогы.',
            },
        )
        a4, _ = Asset.objects.get_or_create(
            asset_tag='FAST-412',
            defaults={
                'title': 'Робот-манипулятор KUKA KR-16',
                'category': cat_rob,
                'zone': 'Автоматтандырылған дәнекерлеу желісі',
                'interval_days': 30,
                'last_service_at': today - timedelta(days=10),
                'next_service_at': today + timedelta(days=20),
                'state': Asset.STATE_OPERATIONAL,
                'notes': '6 осьті өнеркәсіптік манипулятор, жүк көтергіштігі 16 кг.',
            },
        )

        for kind, code, title, tag in [
            ('pump', 'PMP', 'Ортадан тепкіш сорғы', 'FAST-501'),
            ('motor', 'MTR', 'Үш фазалы электрқозғалтқыш', 'FAST-502'),
            ('conveyor', 'CNV', 'Таспалы конвейер', 'FAST-503'),
            ('fan', 'FAN', 'Өнеркәсіптік желдеткіш', 'FAST-504'),
            ('lathe', 'LTH', 'Токарь станогы', 'FAST-505'),
            ('press', 'PRS', 'Гидравликалық пресс', 'FAST-506'),
            ('transformer', 'TRF', 'Трансформатор', 'FAST-507'),
            ('cooler', 'CLR', 'Салқындатқыш', 'FAST-508'),
        ]:
            category, _ = AssetCategory.objects.get_or_create(code=code, defaults={'title': title, 'model_3d_type': kind})
            Asset.objects.get_or_create(asset_tag=tag, defaults={'title': title, 'category': category, 'zone': 'Өндірістік цех', 'interval_days': 60, 'next_service_at': today + timedelta(days=30)})

        if not ServiceSchedule.objects.exists():
            ServiceSchedule.objects.create(
                asset=a1,
                kind=ServiceSchedule.KIND_ROUTINE,
                planned_date=today - timedelta(days=7),
                engineer=engineer,
                instruction='Шпиндель майлау жүйесін тексеру және сүзгілерді ауыстыру',
            )
            ServiceSchedule.objects.create(
                asset=a3,
                kind=ServiceSchedule.KIND_ROUTINE,
                planned_date=today - timedelta(days=5),
                engineer=engineer,
                instruction='Отын сүзгісі мен аккумулятор кернеуін тексеру',
            )
            ServiceSchedule.objects.create(
                asset=a2,
                kind=ServiceSchedule.KIND_ROUTINE,
                planned_date=today + timedelta(days=12),
                engineer=engineer,
                instruction='Ауа сепараторы мен қысым клапанын диагностикалау',
            )

        if not WorkLog.objects.exists():
            WorkLog.objects.create(
                asset=a2,
                engineer=engineer,
                performed_at=today - timedelta(days=48),
                summary='Жоспарлы май ауыстыру және салқындатқыш радиаторды тазалау орындалды.',
                parts_used='Компрессор майы 20л, май сүзгісі OF-12',
                cost=42500,
            )

        if not ClientOrder.objects.exists():
            ClientOrder.objects.create(
                client=client_user,
                asset=a4,
                service_kind=ServiceSchedule.KIND_REPAIR,
                urgency=ClientOrder.URGENCY_HIGH,
                desired_date=today + timedelta(days=1),
                contact_phone='+7 (701) 555-19-28',
                description='3-ші ось жетегінде діріл байқалады, калибрлеу және редукторды тексеру қажет.',
            )

        for asset in Asset.objects.filter(asset_tag__in=['FAST-501','FAST-502','FAST-503','FAST-504','FAST-505','FAST-506','FAST-507','FAST-508']):
            if not asset.schedules.exists() and asset.next_service_at:
                ServiceSchedule.objects.create(asset=asset, planned_date=asset.next_service_at, engineer=engineer)

        self.stdout.write(self.style.SUCCESS('FAST Service демо деректері сәтті жүктелді!'))

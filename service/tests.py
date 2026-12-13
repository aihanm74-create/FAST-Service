from datetime import timedelta
from django.contrib.auth.models import User, Group
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Asset, AssetCategory, ServiceSchedule, WorkLog

class MaintenanceTests(TestCase):
    def setUp(self):
        self.engineer = User.objects.create_user('testengineer')
        self.engineer.groups.add(Group.objects.create(name='Engineer'))
        self.client_user = User.objects.create_user('testclient')
        self.today = timezone.localdate()
        category = AssetCategory.objects.create(title='Test', code='T')
        self.asset = Asset.objects.create(title='Test', asset_tag='T1', category=category, zone='A', interval_days=30)
        self.job = ServiceSchedule.objects.create(asset=self.asset, planned_date=self.today, engineer=self.engineer)
    def test_completion(self):
        self.job.finalize_work(actor=self.engineer, performed_at=self.today, summary='Test completed')
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.next_service_at, self.today + timedelta(days=30))
        self.assertEqual(WorkLog.objects.count(), 1)
        self.assertEqual(self.asset.schedules.filter(status='open').count(), 1)
        with self.assertRaises(ValidationError):
            self.job.finalize_work(actor=self.engineer, performed_at=self.today, summary='Again')
    def test_future_date(self):
        with self.assertRaises(ValidationError):
            self.job.finalize_work(actor=self.engineer, performed_at=self.today+timedelta(days=1), summary='Future')
        self.assertFalse(WorkLog.objects.exists())
    def test_client_denied(self):
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get(reverse('schedule_list')).status_code, 403)
        self.assertEqual(self.client.get(reverse('complete_schedule', args=[self.job.pk])).status_code, 403)
    def test_schedule_page(self):
        self.client.force_login(self.engineer)
        self.assertEqual(self.client.get(reverse('schedule_list')).status_code, 200)

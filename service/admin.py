from django.contrib import admin
from .models import Asset, AssetCategory, ClientOrder, ServiceSchedule, WorkLog


@admin.register(AssetCategory)
class AssetCategoryAdmin(admin.ModelAdmin):
    list_display = ('title', 'code', 'model_3d_type')
    search_fields = ('title', 'code')


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ('asset_tag', 'title', 'category', 'zone', 'interval_days', 'last_service_at', 'next_service_at', 'state', 'is_archived')
    list_filter = ('state', 'is_archived', 'category', 'zone')
    search_fields = ('title', 'asset_tag', 'zone')
    list_editable = ('state', 'is_archived')


@admin.register(ServiceSchedule)
class ServiceScheduleAdmin(admin.ModelAdmin):
    list_display = ('asset', 'kind', 'planned_date', 'engineer', 'status')
    list_filter = ('status', 'kind', 'planned_date')
    search_fields = ('asset__title', 'asset__asset_tag', 'engineer__username')


@admin.register(WorkLog)
class WorkLogAdmin(admin.ModelAdmin):
    list_display = ('asset', 'performed_at', 'engineer', 'cost')
    list_filter = ('performed_at', 'engineer')
    search_fields = ('asset__title', 'asset__asset_tag', 'summary')


@admin.register(ClientOrder)
class ClientOrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'asset', 'client', 'service_kind', 'urgency', 'desired_date', 'status', 'created_at')
    list_filter = ('status', 'urgency', 'service_kind')
    search_fields = ('asset__title', 'client__username', 'contact_phone', 'description')

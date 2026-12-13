from django.utils.translation import gettext_lazy as _
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone
from .models import Asset, ClientOrder, ServiceSchedule


class RegistrationForm(UserCreationForm):
    ROLE_CLIENT = 'Client'
    ROLE_ENGINEER = 'Engineer'
    ROLE_CHOICES = [
        (ROLE_CLIENT, 'Клиент — Қызмет көрсетуге тапсырыс беруші'),
    ]

    first_name = forms.CharField(
        label=_('Аты-жөні'),
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'field-control', 'placeholder': 'Мысалы: Арман Серікұлы'}),
    )
    role = forms.ChoiceField(
        label=_('Жүйедегі рөліңіз'),
        choices=ROLE_CHOICES,
        initial=ROLE_CLIENT,
        widget=forms.Select(attrs={'class': 'field-control'}),
    )

    class Meta(UserCreationForm.Meta):
        fields = ('username', 'first_name', 'role')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs.setdefault('class', 'field-control')


class AssetForm(forms.ModelForm):
    class Meta:
        model = Asset
        fields = [
            'title',
            'asset_tag',
            'category',
            'zone',
            'interval_days',
            'last_service_at',
            'next_service_at',
            'state',
            'notes',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'field-control', 'placeholder': 'Мысалы: CNC Фрезерлік станок Haas'}),
            'asset_tag': forms.TextInput(attrs={'class': 'field-control', 'placeholder': 'INV-2026-014'}),
            'category': forms.Select(attrs={'class': 'field-control'}),
            'zone': forms.TextInput(attrs={'class': 'field-control', 'placeholder': '№2 Механикалық цех'}),
            'interval_days': forms.NumberInput(attrs={'class': 'field-control', 'min': 1}),
            'last_service_at': forms.DateInput(attrs={'type': 'date', 'class': 'field-control'}),
            'next_service_at': forms.DateInput(attrs={'type': 'date', 'class': 'field-control'}),
            'state': forms.Select(attrs={'class': 'field-control'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'class': 'field-control', 'placeholder': 'Қосымша техникалық мәліметтер'}),
        }

    def clean_interval_days(self):
        days = self.cleaned_data.get('interval_days')
        if not days or days < 1:
            raise forms.ValidationError('Қызмет көрсету аралығы кемінде 1 күн болуы тиіс.')
        return days


class ScheduleForm(forms.ModelForm):
    class Meta:
        model = ServiceSchedule
        fields = ['asset', 'kind', 'planned_date', 'engineer', 'instruction']
        widgets = {
            'asset': forms.Select(attrs={'class': 'field-control'}),
            'kind': forms.Select(attrs={'class': 'field-control'}),
            'planned_date': forms.DateInput(attrs={'type': 'date', 'class': 'field-control'}),
            'engineer': forms.Select(attrs={'class': 'field-control'}),
            'instruction': forms.Textarea(attrs={'rows': 3, 'class': 'field-control', 'placeholder': 'Тексерілетін тораптар мен талаптар'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['asset'].queryset = Asset.objects.filter(is_archived=False)
        if 'engineer' in self.fields:
            self.fields['engineer'].queryset = self.fields['engineer'].queryset.filter(groups__name='Engineer', is_active=True).distinct()


class CompleteWorkForm(forms.Form):
    performed_at = forms.DateField(
        label=_('Орындалған күні'),
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'field-control'}),
    )
    summary = forms.CharField(
        label=_('Орындалған жұмыстар сипаттамасы'),
        min_length=5,
        widget=forms.Textarea(
            attrs={
                'rows': 4,
                'class': 'field-control',
                'placeholder': 'Қандай тораптар тексерілді, реттелді немесе жөнделді...',
            }
        ),
    )
    parts_used = forms.CharField(
        label=_('Қолданылған қосалқы бөлшектер'),
        required=False,
        widget=forms.Textarea(
            attrs={
                'rows': 2,
                'class': 'field-control',
                'placeholder': 'Мысалы: Сүзгі элементі XF-40, тығыздағыш сақина',
            }
        ),
    )
    cost = forms.DecimalField(
        label=_('Шығын сомасы (₸)'),
        min_value=0, max_digits=12, decimal_places=2,
        initial=0,
        widget=forms.NumberInput(attrs={'class': 'field-control', 'step': '0.01', 'min': '0'}),
    )

    def clean_performed_at(self):
        dt = self.cleaned_data['performed_at']
        if dt > timezone.localdate():
            raise forms.ValidationError(_('Орындалған күн бүгінгі күннен кейін болуы мүмкін емес.'))
        return dt

    def clean_summary(self):
        text = self.cleaned_data['summary'].strip()
        if len(text) < 5:
            raise forms.ValidationError('Орындалған жұмыс сипаттамасын толығырақ енгізіңіз.')
        return text


class ClientOrderForm(forms.ModelForm):
    class Meta:
        model = ClientOrder
        fields = ['asset', 'service_kind', 'urgency', 'desired_date', 'contact_phone', 'description']
        widgets = {
            'asset': forms.Select(attrs={'class': 'field-control'}),
            'service_kind': forms.Select(attrs={'class': 'field-control'}),
            'urgency': forms.Select(attrs={'class': 'field-control'}),
            'desired_date': forms.DateInput(attrs={'type': 'date', 'class': 'field-control'}),
            'contact_phone': forms.TextInput(attrs={'class': 'field-control', 'placeholder': '+7 (700) 000-00-00'}),
            'description': forms.Textarea(
                attrs={
                    'rows': 4,
                    'class': 'field-control',
                    'placeholder': 'Жабдықтағы ақауды немесе қажетті техникалық қызмет түрін сипаттаңыз...',
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['asset'].queryset = Asset.objects.filter(is_archived=False)
        if 'engineer' in self.fields:
            self.fields['engineer'].queryset = self.fields['engineer'].queryset.filter(groups__name='Engineer', is_active=True).distinct()

    def clean_desired_date(self):
        dt = self.cleaned_data['desired_date']
        if dt < timezone.localdate():
            raise forms.ValidationError('Қалаулы күн өткен күн болуы мүмкін емес.')
        return dt

    def clean_description(self):
        desc = self.cleaned_data['description'].strip()
        if len(desc) < 8:
            raise forms.ValidationError('Тапсырыс сипаттамасын кемінде 8 таңбамен толтырыңыз.')
        return desc


class CorrectionForm(CompleteWorkForm):
    performed_at = None
    reason = forms.CharField(label='Түзету себебі', min_length=5, max_length=500, widget=forms.Textarea(attrs={'class':'field-control','rows':2}))


from .models import UserProfile
class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=False, label='Аты / Имя')
    last_name = forms.CharField(max_length=150, required=False, label='Тегі / Фамилия')
    email = forms.EmailField(required=False)
    class Meta:
        model = UserProfile
        fields = ['photo']
        widgets = {'photo': forms.FileInput(attrs={'accept': 'image/png,image/jpeg'})}
    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        for k in ('first_name','last_name','email'): self.fields[k].initial = getattr(user,k)
    def clean_photo(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        from io import BytesIO
        photo = self.cleaned_data.get('photo')
        if not self.files.get('photo'): return photo
        if photo.size > 5*1024*1024: raise forms.ValidationError('Max 5 MB')
        try:
            im = Image.open(photo); im.thumbnail((512,512)); out=BytesIO(); im.convert('RGB').save(out,format='PNG')
        except Exception: raise forms.ValidationError('Invalid image')
        return SimpleUploadedFile('avatar.png',out.getvalue(),content_type='image/png')
    def save(self, commit=True):
        for k in ('first_name','last_name','email'): setattr(self.user,k,self.cleaned_data[k])
        self.user.save(update_fields=['first_name','last_name','email'])
        return super().save(commit=commit)

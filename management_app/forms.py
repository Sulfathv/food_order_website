from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.password_validation import validate_password
from .models import RestaurantTable


class StaffCredentialsForm(forms.Form):
    username = forms.CharField(label='New username', max_length=150)
    email = forms.EmailField(label='Recovery email', required=True)
    current_password = forms.CharField(label='Current password', widget=forms.PasswordInput)
    new_password = forms.CharField(label='New password', widget=forms.PasswordInput, validators=[validate_password])
    confirm_password = forms.CharField(label='Confirm new password', widget=forms.PasswordInput)

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields['username'].initial = user.get_username()
        self.fields['email'].initial = user.email

    def clean_current_password(self):
        password = self.cleaned_data['current_password']
        if not self.user.check_password(password):
            raise forms.ValidationError('Current password is incorrect.')
        return password

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        User = get_user_model()
        if User.objects.exclude(pk=self.user.pk).filter(**{f'{User.USERNAME_FIELD}__iexact': username}).exists():
            raise forms.ValidationError('That username is already in use.')
        return username

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('new_password') and cleaned.get('confirm_password') and cleaned['new_password'] != cleaned['confirm_password']:
            self.add_error('confirm_password', 'The passwords do not match.')
        if cleaned.get('new_password'):
            validate_password(cleaned['new_password'], self.user)
        return cleaned


class InitialStaffSetupForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = (get_user_model().USERNAME_FIELD,)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[get_user_model().USERNAME_FIELD].label = 'New username'
        self.fields['password1'].label = 'New password'
        self.fields['password2'].label = 'Confirm password'


class RestaurantTableForm(forms.ModelForm):

    class Meta:
        model = RestaurantTable

        fields = [
            'table_number',
            'capacity',
            'location',
            'status',
            'description',
        ]

        widgets = {
            'table_number': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter table number',
                'min': '1',
            }),

            'capacity': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter seating capacity',
                'min': '1',
            }),

            'location': forms.Select(attrs={
                'class': 'form-select',
            }),

            'status': forms.Select(attrs={
                'class': 'form-select',
            }),

            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter table description',
            }),
        }

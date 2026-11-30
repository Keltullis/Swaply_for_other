from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import get_user_model, authenticate
from django.utils.html import strip_tags
from django.core.validators import RegexValidator
from .models import Review, ReviewDispute, Deal, UserProfile
from django.core.files.uploadedfile import UploadedFile
from PIL import Image


User = get_user_model()


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(
        required=True, 
        max_length=254, 
        widget=forms.EmailInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Рабочая почта'
        })
    )
    first_name = forms.CharField(
        required=True, 
        max_length=50, 
        widget=forms.TextInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Имя'
        })
    )
    last_name = forms.CharField(
        required=True, 
        max_length=50, 
        widget=forms.TextInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Фамилия'
        })
    )
    password1 = forms.CharField(
        required=True,
        widget=forms.PasswordInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Пароль'
        })
    )
    password2 = forms.CharField(
        required=True,
        widget=forms.PasswordInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Подтвердите пароль'
        })
    )

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'password1', 'password2')

    ALLOWED_DOMAINS = ['inueco.ru', 'preco.ru', 'live.inueco.ru', 'live.preco.ru']
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        
        if email:
            domain = email.split('@')[-1].lower()
            if domain not in self.ALLOWED_DOMAINS:
                raise forms.ValidationError('Регистрация доступна только по рабочей почте')
        
        existing = User.objects.filter(email=email).first()
        if existing and existing.is_active:
            raise forms.ValidationError('Этот email уже используется')
        return email
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = None
        if commit:
            user.save()
        return user


class EmailVerificationForm(forms.Form):
    code = forms.CharField(
        max_length=6,
        min_length=6,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500 text-center text-2xl tracking-widest',
            'placeholder': '000000',
            'maxlength': '6',
            'autocomplete': 'off',
        }),
        label='Код подтверждения'
    )
    
    def clean_code(self):
        code = self.cleaned_data.get('code')
        if not code.isdigit():
            raise forms.ValidationError('Код должен содержать только цифры')
        return code
    

class CustomUserLoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Email", 
        widget=forms.TextInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Почта'
        })
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Пароль'
        })
    )

    def clean(self):
        email = self.cleaned_data.get('username')
        password = self.cleaned_data.get('password')

        if email and password:
            from .models import CustomUser
            try:
                user_obj = CustomUser.objects.get(email=email)
            except CustomUser.DoesNotExist:
                raise forms.ValidationError('Неверный email или пароль')

            if user_obj.is_blocked:
                raise forms.ValidationError(
                    'Ваш аккаунт заблокирован в связи с низким рейтингом '
                    'или жалобами пользователей. '
                    'Для разблокировки обратитесь в поддержку.'
                )

            if not user_obj.check_password(password):
                raise forms.ValidationError('Неверный email или пароль')

            if not user_obj.is_active:
                raise forms.ValidationError(
                    'Этот аккаунт не активирован. Подтвердите email. '
                    'Если вы не получили письмо, попробуйте зарегистрироваться повторно — '
                    'вам будет отправлен новый код подтверждения.'
                )

            self.user_cache = user_obj
        return self.cleaned_data


class CustomUserUpdateForm(forms.ModelForm):
    first_name = forms.CharField(
        required=True,
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Имя'
        })
    )
    last_name = forms.CharField(
        required=True,
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Фамилия'
        })
    )
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
            'placeholder': 'Почта'
        })
    )

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'company', 
                  'address1', 'address2', 'city', 'country',
                  'province', 'postal_code')
        widgets = {
            'company': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
                'placeholder': 'Компания'
            }),
            'address1': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
                'placeholder': 'Адрес строка 1'
            }),
            'address2': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
                'placeholder': 'Адрес строка 2'
            }),
            'city': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
                'placeholder': 'Город'
            }),
            'country': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
                'placeholder': 'Страна'
            }),
            'province': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
                'placeholder': 'Регион'
            }),
            'postal_code': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium text-gray-900 placeholder-gray-500', 
                'placeholder': 'Почтовый индекс'
            }),
        }
        
    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email and User.objects.filter(email=email).exclude(id=self.instance.id).exists():
            raise forms.ValidationError('Этот email уже используется')
        return email
    
    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get('email'):
            cleaned_data['email'] = self.instance.email
        for field in ['company', 'address1', 'address2', 'city', 'country',
                      'province', 'postal_code']:
            if cleaned_data.get(field):
                cleaned_data[field] = strip_tags(cleaned_data[field])
        return cleaned_data


class ReviewForm(forms.ModelForm):
    rating = forms.IntegerField(
        min_value=1,
        max_value=5,
        widget=forms.HiddenInput()
    )
    comment = forms.CharField(
        max_length=1000,
        widget=forms.Textarea(attrs={
            'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] transition-colors resize-none',
            'placeholder': 'Напишите ваш отзыв о продавце...',
            'rows': 4
        })
    )

    class Meta:
        model = Review
        fields = ['rating', 'comment']


class ReviewDisputeForm(forms.ModelForm):
    reason = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(attrs={
            'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] transition-colors resize-none',
            'placeholder': 'Опишите причину, по которой вы хотите оспорить этот отзыв...',
            'rows': 4
        })
    )
    image1 = forms.ImageField(required=False, widget=forms.FileInput(attrs={
        'class': 'hidden',
        'accept': 'image/*'
    }))
    image2 = forms.ImageField(required=False, widget=forms.FileInput(attrs={
        'class': 'hidden',
        'accept': 'image/*'
    }))
    image3 = forms.ImageField(required=False, widget=forms.FileInput(attrs={
        'class': 'hidden',
        'accept': 'image/*'
    }))

    class Meta:
        model = ReviewDispute
        fields = ['reason', 'image1', 'image2', 'image3']


class DealForm(forms.ModelForm):
    BUILDING_CHOICES = (
        ('', 'Выберите корпус'),
        ('Корпус 1 — Комсомольский проспект, 113-а', 'Корпус 1 — Комсомольский проспект, 113-а'),
        ('Корпус 2 — Кожзаводская улица, 1', 'Корпус 2 — Кожзаводская улица, 1'),
        ('Корпус 3 — улица Комаровского, 9А', 'Корпус 3 — улица Комаровского, 9А'),
    )

    meeting_place = forms.ChoiceField(
        choices=BUILDING_CHOICES,
        widget=forms.Select(attrs={
            'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white '
                     'focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] '
                     'transition-colors appearance-none cursor-pointer',
        }),
        label='Корпус для встречи'
    )
    meeting_date = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={
            'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] transition-colors',
            'type': 'datetime-local',
        }),
        label='Дата и время встречи'
    )
    initiator_note = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] transition-colors resize-none',
            'placeholder': 'Сообщение для владельца (необязательно)...',
            'rows': 3,
        }),
        label='Сообщение'
    )

    class Meta:
        model = Deal
        fields = ['meeting_place', 'meeting_date', 'initiator_note']

    def clean_meeting_date(self):
        from django.utils import timezone
        meeting_date = self.cleaned_data.get('meeting_date')
        if meeting_date and meeting_date < timezone.now():
            raise forms.ValidationError('Дата встречи не может быть в прошлом')
        return meeting_date


class CancelDealForm(forms.Form):
    cancel_reason = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] transition-colors resize-none',
            'placeholder': 'Причина отмены (необязательно)...',
            'rows': 3,
        }),
        label='Причина отмены'
    )


class UserProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        required=True,
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium',
            'placeholder': 'Имя',
            'style': 'color: white;',
        })
    )
    last_name = forms.CharField(
        required=True,
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'dotted-input w-full py-3 text-sm font-medium',
            'placeholder': 'Фамилия',
            'style': 'color: white;',
        })
    )

    class Meta:
        model = UserProfile
        fields = ['avatar', 'bio', 'birth_date', 'location', 'gender', 'telegram', 'vk', 'hide_online']
        widgets = {
            'avatar': forms.FileInput(attrs={
                'class': 'hidden',
                'accept': 'image/*',
                'id': 'avatar-upload',
            }),
            'bio': forms.Textarea(attrs={
                'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] transition-colors resize-none',
                'placeholder': 'Расскажите о себе...',
                'rows': 4,
                'maxlength': 500,
            }),
            'birth_date': forms.DateInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium',
                'type': 'date',
                'style': 'color: white;',
            }),
            'location': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium',
                'placeholder': 'Город / местоположение',
                'style': 'color: white;',
            }),
            'gender': forms.Select(attrs={
                'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] transition-colors appearance-none cursor-pointer',
            }),
            'telegram': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium',
                'placeholder': '@username',
                'style': 'color: white;',
            }),
            'vk': forms.TextInput(attrs={
                'class': 'dotted-input w-full py-3 text-sm font-medium',
                'placeholder': 'vk.com/username или ID',
                'style': 'color: white;',
            }),
            'hide_online': forms.CheckboxInput(attrs={
                'class': 'sr-only peer',
                'id': 'hide-online-toggle',
            }),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')

        if avatar:
            if avatar.size > 5 * 1024 * 1024:
                raise forms.ValidationError('Размер изображения не должен превышать 5 МБ')

            if isinstance(avatar, UploadedFile):
                allowed_types = ['image/jpeg', 'image/png', 'image/webp']
                if avatar.content_type not in allowed_types:
                    raise forms.ValidationError('Допустимые форматы: JPEG, PNG, WebP')

                try:
                    img = Image.open(avatar)
                    img.verify()
                except Exception:
                    raise forms.ValidationError('Файл повреждён или не является изображением')

        return avatar

    def clean_telegram(self):
        telegram = self.cleaned_data.get('telegram', '').strip()
        if telegram and not telegram.startswith('@'):
            telegram = '@' + telegram
        return telegram

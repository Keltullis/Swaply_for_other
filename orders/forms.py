from django import forms
from django.utils import timezone


# Три корпуса для личных встреч
BUILDING_CHOICES = (
    ('building_1', 'Корпус 1 — Комсомольский проспект, 113-а'),
    ('building_2', 'Корпус 2 — Кожзаводская улица, 1'),
    ('building_3', 'Корпус 3 — улица Комаровского, 9А'),
)

# Полные адреса для отображения
BUILDING_FULL_ADDRESS = {
    'building_1': 'Россия, Челябинск, Комсомольский проспект 113-а',
    'building_2': 'Россия, Челябинск, Кожзаводская улица, 1',
    'building_3': 'Россия, Челябинск, улица Комаровского, 9А',
}


class MeetingForm(forms.Form):
    """Форма для оформления личной встречи (вместо доставки)"""

    building = forms.ChoiceField(
        choices=BUILDING_CHOICES,
        required=True,
        widget=forms.Select(attrs={
            'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white '
                     'focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] '
                     'transition-colors appearance-none cursor-pointer',
        }),
        label='Корпус для встречи',
    )

    meeting_date = forms.DateTimeField(
        required=True,
        widget=forms.DateTimeInput(attrs={
            'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white '
                     'focus:outline-none focus:border-[#D2C4B3] focus:ring-1 focus:ring-[#D2C4B3] '
                     'transition-colors',
            'type': 'datetime-local',
        }),
        label='Дата и время встречи',
    )

    note = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'w-full bg-[#0C0C0C] border border-[#262626] rounded-lg px-4 py-3 text-white '
                     'placeholder-gray-600 focus:outline-none focus:border-[#D2C4B3] focus:ring-1 '
                     'focus:ring-[#D2C4B3] transition-colors resize-none',
            'placeholder': 'Сообщение для владельца (необязательно)...',
            'rows': 3,
        }),
        label='Сообщение',
    )

    def clean_meeting_date(self):
        meeting_date = self.cleaned_data.get('meeting_date')
        if meeting_date and meeting_date < timezone.now():
            raise forms.ValidationError('Дата встречи не может быть в прошлом')
        return meeting_date

    def get_building_display(self):
        """Возвращает человекочитаемое название корпуса"""
        building = self.cleaned_data.get('building')
        return dict(BUILDING_CHOICES).get(building, '')

    def get_building_full_address(self):
        """Возвращает полный адрес корпуса"""
        building = self.cleaned_data.get('building')
        return BUILDING_FULL_ADDRESS.get(building, '')

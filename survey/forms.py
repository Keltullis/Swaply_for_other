from django import forms
from django.forms import inlineformset_factory
from .models import Survey, Question


class SurveyForm(forms.ModelForm):
    class Meta:
        model = Survey
        fields = ['title', 'description', 'is_active']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Например: Опрос сотрудников'}),
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Краткое описание (необязательно)'}),
        }


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ['text', 'question_type', 'options', 'is_required']
        widgets = {
            'text': forms.TextInput(attrs={'placeholder': 'Текст вопроса'}),
            'options': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Каждый вариант с новой строки'}),
        }


QuestionFormSet = inlineformset_factory(
    Survey, Question, form=QuestionForm,
    extra=1, can_delete=True, can_delete_extra=False,
)

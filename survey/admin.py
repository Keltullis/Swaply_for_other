from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from .models import Survey, Question, Response, Answer


class QuestionInline(admin.StackedInline):
    model = Question
    extra = 0
    fields = ('order', 'text', 'question_type', 'options', 'is_required')


@admin.register(Survey)
class SurveyAdmin(admin.ModelAdmin):
    list_display = ('title', 'is_active', 'created_at', 'responses_count', 'public_link')
    list_filter = ('is_active', 'created_at', 'created_by')
    search_fields = ('title', 'description')
    readonly_fields = ('public_token', 'created_at', 'created_by')
    inlines = [QuestionInline]

    def responses_count(self, obj):
        count = obj.responses.count()
        url = reverse('admin:survey_response_changelist') + f'?survey__id__exact={obj.id}'
        return format_html('<a href="{}">{} ответов</a>', url, count)
    responses_count.short_description = 'Ответов'

    def public_link(self, obj):
        # Ссылка на прохождение (без домена, только путь)
        url = reverse('survey:take', args=[str(obj.public_token)])
        return format_html('<a href="{}" target="_blank">Открыть форму</a>', url)
    public_link.short_description = 'Ссылка'


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    readonly_fields = ('question', 'value')
    can_delete = False


@admin.register(Response)
class ResponseAdmin(admin.ModelAdmin):
    list_display = ('id', 'survey', 'created_at', 'answers_count')
    list_filter = ('survey', 'created_at')
    search_fields = ('survey__title',)
    inlines = [AnswerInline]
    date_hierarchy = 'created_at'

    def answers_count(self, obj):
        return obj.answers.count()
    answers_count.short_description = 'Кол-во ответов'


# Отдельная регистрация вопросов (чтобы можно было искать по всем вопросам сразу)
@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('text', 'survey', 'question_type', 'is_required')
    list_filter = ('survey', 'question_type', 'is_required')
    search_fields = ('text',)

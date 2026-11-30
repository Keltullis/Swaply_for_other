import csv
from functools import wraps

from django.contrib import messages
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from openpyxl import Workbook

from .forms import QuestionFormSet, SurveyForm
from .models import Answer, Response, Survey


def survey_creator_required(view):
    @wraps(view)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('users:login')
        if not (getattr(request.user, 'can_create_surveys', False) or request.user.is_superuser):
            return HttpResponseForbidden('Нет доступа к разделу опросов')
        return view(request, *args, **kwargs)
    return _wrapped


@survey_creator_required
def dashboard(request):
    surveys = Survey.objects.all()
    return render(request, 'survey/dashboard.html', {'surveys': surveys})


@survey_creator_required
def create_survey(request, pk=None):
    survey = get_object_or_404(Survey, pk=pk) if pk else None

    if request.method == 'POST':
        form = SurveyForm(request.POST, instance=survey)
        formset = QuestionFormSet(request.POST, instance=survey, prefix='questions')
        if form.is_valid() and formset.is_valid():
            survey = form.save(commit=False)
            if not survey.pk:
                survey.created_by = request.user
            survey.save()
            formset.instance = survey
            formset.save()
            for i, q in enumerate(survey.questions.all()):
                if q.order != i:
                    q.order = i
                    q.save(update_fields=['order'])
            messages.success(request, 'Опрос сохранён')
            return redirect('survey:survey_detail', pk=survey.pk)
    else:
        form = SurveyForm(instance=survey)
        formset = QuestionFormSet(instance=survey, prefix='questions')

    return render(request, 'survey/create_survey.html', {
        'form': form, 'formset': formset, 'survey': survey,
    })


@survey_creator_required
def survey_detail(request, pk):
    survey = get_object_or_404(Survey, pk=pk)
    questions = list(survey.questions.all())
    responses = survey.responses.prefetch_related('answers').all()

    rows = []
    for r in responses:
        vals = {a.question_id: a.value for a in r.answers.all()}
        rows.append({
            'response': r,
            'values': [vals.get(q.pk, '') for q in questions],
        })

    public_url = request.build_absolute_uri(
        reverse('survey:take', args=[str(survey.public_token)])
    )
    return render(request, 'survey/survey_detail.html', {
        'survey': survey, 'questions': questions,
        'rows': rows, 'public_url': public_url,
    })


@survey_creator_required
def delete_survey(request, pk):
    survey = get_object_or_404(Survey, pk=pk)
    if request.method == 'POST':
        survey.delete()
        messages.success(request, 'Опрос удалён')
        return redirect('survey:dashboard')
    return render(request, 'survey/confirm_delete.html', {'survey': survey})


def take_survey(request, token):
    survey = get_object_or_404(Survey, public_token=token)

    if not survey.is_active:
        return render(request, 'survey/closed.html', {'survey': survey}, status=410)

    errors = {}
    answers_data = {}
    privacy_error = False
    
    if request.method == 'POST':
        if not request.POST.get('privacy_agree'):
            privacy_error = True
            
        for q in survey.questions.all():
            if q.question_type == 'checkbox':
                values = request.POST.getlist(f'q_{q.pk}')
                answers_data[q.pk] = values
                value_str = '; '.join(values)
            else:
                value_str = request.POST.get(f'q_{q.pk}', '').strip()
                answers_data[q.pk] = value_str
                
            if q.is_required and not value_str:
                errors[q.pk] = 'Это обязательный вопрос'

        if not errors and not privacy_error:
            response = Response.objects.create(survey=survey)
            for q in survey.questions.all():
                if q.question_type == 'checkbox':
                    value = '; '.join(answers_data[q.pk])
                else:
                    value = answers_data[q.pk]
                Answer.objects.create(response=response, question=q, value=value)
            return render(request, 'survey/thanks.html', {'survey': survey})

    questions_data = []
    for q in survey.questions.all():
        val = answers_data.get(q.pk, [] if q.question_type == 'checkbox' else '')
        questions_data.append({
            'q': q,
            'val': val,
            'err': errors.get(q.pk)
        })

    return render(request, 'survey/take_survey.html', {
        'survey': survey,
        'questions_data': questions_data,
        'privacy_error': privacy_error,
    })


def privacy_policy(request):
    return render(request, 'survey/privacy.html')


@survey_creator_required
def export_csv(request, pk):
    survey = get_object_or_404(Survey, pk=pk)
    questions = list(survey.questions.all())

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="survey_{pk}.csv"'
    response.write('\ufeff')

    writer = csv.writer(response, delimiter=';')
    writer.writerow(['Дата'] + [q.text for q in questions])
    for r in survey.responses.prefetch_related('answers'):
        vals = {a.question_id: a.value for a in r.answers.all()}
        writer.writerow([r.created_at.strftime('%d.%m.%Y %H:%M')] +
                        [vals.get(q.pk, '') for q in questions])
    return response


@survey_creator_required
def export_excel(request, pk):
    survey = get_object_or_404(Survey, pk=pk)
    questions = list(survey.questions.all())

    wb = Workbook()
    ws = wb.active
    ws.title = 'Ответы'
    ws.append(['Дата'] + [q.text for q in questions])

    for r in survey.responses.prefetch_related('answers'):
        vals = {a.question_id: a.value for a in r.answers.all()}
        ws.append([r.created_at.strftime('%d.%m.%Y %H:%M')] +
                  [vals.get(q.pk, '') for q in questions])

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="survey_{pk}.xlsx"'
    wb.save(response)
    return response

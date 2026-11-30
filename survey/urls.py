from django.urls import path
from . import views

app_name = 'survey'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('create/', views.create_survey, name='create_survey'),
    path('<int:pk>/edit/', views.create_survey, name='edit_survey'),
    path('<int:pk>/', views.survey_detail, name='survey_detail'),
    path('<int:pk>/delete/', views.delete_survey, name='delete_survey'),
    path('<int:pk>/export/csv/', views.export_csv, name='export_csv'),
    path('<int:pk>/export/xlsx/', views.export_excel, name='export_xlsx'),
    path('s/<uuid:token>/', views.take_survey, name='take'),
    path('privacy/', views.privacy_policy, name='privacy'),
]

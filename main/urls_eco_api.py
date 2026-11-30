from django.urls import path
from .views_eco_api import eco_stats_api

urlpatterns = [
    path('', eco_stats_api, name='eco_stats_api'),
]

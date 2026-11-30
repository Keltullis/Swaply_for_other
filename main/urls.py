from django.urls import path, include


from . import views


app_name = 'main'

urlpatterns = [
    path('', views.IndexView.as_view(), name='index'),
    path('catalog/', views.CatalogView.as_view(), name='catalog_all'),
    path('catalog/<slug:category_slug>/', views.CatalogView.as_view(), name='catalog'),
    path('product/<slug:slug>', views.ProductDetailView.as_view(), name='product_detail'),
    path('about/', views.AboutView.as_view(), name='about'),
    path('blog/', views.BlogView.as_view(), name='blog'),
    path('top/', views.TopUsersView.as_view(), name='top_users'),
    path('contact/', views.ContactView.as_view(), name='contact_us'),

    # API эндпоинты
    path('api/search-suggestions/', views.search_suggestions_view, name='search_suggestions'),
    path('api/search-suggestions-html/', views.search_suggestions_html_view, name='search_suggestions_html'),
    path('api/eco-stats/', include('main.urls_eco_api')),
]

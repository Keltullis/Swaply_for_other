"""
Django settings for avito project.
"""
from pathlib import Path
import os
from dotenv import load_dotenv
load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ['SECRET_KEY']
DEBUG = False
ALLOWED_HOSTS = [
    'swaply.ural-campus.ru',
    'swaply.science174.ru',
    '127.0.0.1',
    'localhost',
    '130.49.143.155',
    '.pinggy.net',
    '.pinggy-free.link',
    '.lhr.life',
    '.serveo.net',
]
CSRF_TRUSTED_ORIGINS = [
    'https://swaply.ural-campus.ru',
    'http://swaply.ural-campus.ru',
    'https://swaply.science174.ru',
    'http://swaply.science174.ru',
    'https://130.49.143.155',
    'http://130.49.143.155',
    'http://130.49.143.155:8000',
    'https://calol-130-49-143-155.free.pinggy.net',
    'https://trtym-130-49-143-155.run.pinggy-free.link',
]
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'main',
    'cart',
    'users',
    'orders',
    'chats',
    'moderator',
    'notifications',
    'support',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'cart.middleware.CartMiddleware',
    'users.middleware.UpdateLastSeenMiddleware',
]
ROOT_URLCONF = 'avito.urls'
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'cart.context_processors.cart_processor',
                'notifications.context_processors.unread_notifications_count',
            ],
        },
    },
]
WSGI_APPLICATION = 'avito.wsgi.application'
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.getenv('MySQL_DB'),
        'USER': os.getenv('MySQL_USER'),
        'PASSWORD': os.getenv('MySQL_PASSWORD'),
        'HOST': os.getenv('MySQL_HOST'),
        'PORT': os.getenv('MySQL_PORT'),
        'ATOMIC_REQUESTS': True,
    }
}
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
LANGUAGE_CODE = 'ru-ru'
TIME_ZONE = 'Europe/Moscow'

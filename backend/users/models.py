from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Кастомная модель пользователя Foodgram.

    Наследует ``AbstractUser``, но переопределяет способ аутентификации:
    вход выполняется по адресу электронной почты (``USERNAME_FIELD = 'email'``),
    а не по ``username``. Поле ``username`` сохраняется как уникальный
    человекочитаемый идентификатор (отображается в профиле и ссылках)
    и запрашивается при регистрации вместе с именем и фамилией.

    Дополнительные поля:
        avatar: изображение профиля (необязательное).

    Обязательные при регистрации поля:
        email, username, first_name, last_name, password.

    Notes:
        - ``email`` уникален и используется как логин; смена ``USERNAME_FIELD``
          после первых миграций потребует ручного вмешательства.
        - ``is_subscribed`` в API — вычисляемое поле (см. модель подписок),
          в этой модели его нет.
    """

    email = models.EmailField(
        max_length=254, unique=True, verbose_name='Электронная почта')
    avatar = models.ImageField(
        upload_to='users/avatars/', blank=True, null=True, verbose_name='Аватар')
    first_name = models.CharField(
        max_length=150, blank=False, verbose_name='Имя')
    last_name = models.CharField(
        max_length=150, blank=False, verbose_name='Фамилия')

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'first_name', 'last_name']

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return self.username

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import CheckConstraint, F, Q, UniqueConstraint

from .constants import (
    FIRST_NAME_MAX_LENGTH,
    LAST_NAME_MAX_LENGTH
)


class User(AbstractUser):
    """
    Кастомная модель пользователя Foodgram.

    Наследует ``AbstractUser``, но переопределяет способ аутентификации:
    вход выполняется по адресу электронной почты ``USERNAME_FIELD = 'email'``,
    а не по ``username``. Поле ``username`` сохраняется как уникальный
    человекочитаемый идентификатор (отображается в профиле и ссылках)
    и запрашивается при регистрации вместе с именем и фамилией.

    Дополнительные поля:
        avatar: изображение профиля (необязательное).

    Обязательные при регистрации поля:
        email, username, first_name, last_name, password.
    """

    email = models.EmailField(
        unique=True, verbose_name='Электронная почта')
    avatar = models.ImageField(
        upload_to='users/avatars/',
        blank=True, null=True,
        verbose_name='Аватар')
    first_name = models.CharField(
        max_length=FIRST_NAME_MAX_LENGTH, verbose_name='Имя')
    last_name = models.CharField(
        max_length=LAST_NAME_MAX_LENGTH, verbose_name='Фамилия')

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'first_name', 'last_name']

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return self.username


class Follow(models.Model):
    """
    Подписка одного пользователя на другого.

    Связывает двух пользователей: ``user`` (подписчик) и ``author``
    (тот, на кого подписываются). Для удобства запросов заданы
    ``related_name``: ``following`` (на кого подписан пользователь)
    и ``followers`` (кто подписан на автора).

    Ограничения:
        - ``unique_follow``: нельзя подписаться на одного и того же
          автора дважды.
        - ``prevent_self_follow``: запрещена подписка на самого себя.
    """

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following',
        verbose_name='Подписчик'
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='followers',
        verbose_name='Автор'
    )

    class Meta:
        constraints = [
            UniqueConstraint(fields=['user', 'author'], name='unique_follow'),
            CheckConstraint(condition=~Q(
                user=F('author')), name='prevent_self_follow'),
        ]
        verbose_name = 'Подписка'
        verbose_name_plural = 'Подписки'

    def __str__(self):
        return f'{self.user} -> {self.author}'

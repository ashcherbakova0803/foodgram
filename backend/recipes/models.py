import random
import string

from django.contrib.auth import get_user_model
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import UniqueConstraint

from .constants import (AMOUNT_MAX_VALUE, AMOUNT_MIN_VALUE,
                        COOKING_TIME_MAX_VALUE, COOKING_TIME_MIN_VALUE,
                        INGREDIENT_NAME_MAX_LENGTH,
                        MEASUREMENT_UNIT_MAX_LENGTH,
                        RECIPE_NAME_MAX_LENGTH, SHORT_LINK_MAX_LENGTH,
                        TAG_NAME_MAX_LENGTH, TAG_SLUG_MAX_LENGTH)

User = get_user_model()


class Ingredient(models.Model):
    """
    Справочник ингредиентов.

    Используется как предустановленный список: рецепт ссылается на ингредиенты
    через промежуточную модель ``RecipeIngredient``, где хранится количество.

    Ограничение ``UniqueConstraint(name, measurement_unit)`` не дает завести
    два одинаковых ингредиента с одной и той же единицей измерения.
    """

    name = models.CharField(
        max_length=INGREDIENT_NAME_MAX_LENGTH,
        verbose_name='Название',
    )
    measurement_unit = models.CharField(
        max_length=MEASUREMENT_UNIT_MAX_LENGTH,
        verbose_name='Единицы измерения',
    )

    class Meta:
        verbose_name = 'Ингредиент'
        verbose_name_plural = 'Ингредиенты'
        constraints = [
            UniqueConstraint(
                fields=['name', 'measurement_unit'],
                name='unique_ingredient',
            ),
        ]

    def __str__(self):
        return self.name


class Tag(models.Model):
    """
    Тег для категоризации рецептов (например, «Завтрак», «Обед»).

    ``name`` и ``slug`` уникальны. ``slug`` используется в API для фильтрации
    рецептов по тегам (``?tags=breakfast``) и в ссылках.
    """

    name = models.CharField(
        max_length=TAG_NAME_MAX_LENGTH,
        unique=True,
        verbose_name='Название',
    )
    slug = models.SlugField(
        max_length=TAG_SLUG_MAX_LENGTH,
        unique=True,
        verbose_name='Слаг',
    )

    class Meta:
        verbose_name = 'Тег'
        verbose_name_plural = 'Теги'

    def __str__(self):
        return self.name


class Recipe(models.Model):
    """
    Рецепт блюда.

    Связан с автором (``User``), тегами (M2M) и ингредиентами (M2M через
    ``RecipeIngredient``, где хранится количество каждого ингредиента).

    Поля ``cooking_time`` и ``amount`` в промежуточной модели ограничены
    снизу значением 1 (см. ``MinValueValidator``).
    """

    ingredients = models.ManyToManyField(
        Ingredient,
        through='RecipeIngredient',
        verbose_name='Список ингредиентов',
        related_name='recipes',
    )
    tags = models.ManyToManyField(
        Tag,
        verbose_name='Теги',
        related_name='recipes',
    )
    author = models.ForeignKey(
        User,
        related_name='recipes',
        on_delete=models.CASCADE,
        verbose_name='Автор',
    )
    image = models.ImageField(
        upload_to='recipes/images/',
        verbose_name='Изображение',
    )
    name = models.CharField(
        max_length=RECIPE_NAME_MAX_LENGTH,
        verbose_name='Название',
    )
    text = models.TextField(
        verbose_name='Описание',
    )
    cooking_time = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(COOKING_TIME_MIN_VALUE),
            MaxValueValidator(COOKING_TIME_MAX_VALUE),
        ],
        verbose_name='Время приготовления',
        help_text='Укажите время в минутах',
    )
    short_link = models.CharField(
        max_length=SHORT_LINK_MAX_LENGTH,
        unique=True,
        blank=True,
        null=True,
        verbose_name='Короткая ссылка'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата публикации',
    )

    class Meta:
        verbose_name = 'Рецепт'
        verbose_name_plural = 'Рецепты'
        ordering = ('-created_at',)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.short_link:
            self.short_link = self.generate_short_link()
        super().save(*args, **kwargs)

    def generate_short_link(self):
        """Генерирует уникальный код для короткой ссылки."""
        while True:
            code = ''.join(
                random.choices(
                    string.ascii_letters + string.digits,
                    k=6
                )
            )
            if not Recipe.objects.filter(short_link=code).exists():
                return code


class RecipeIngredient(models.Model):
    """
    Промежуточная модель «рецепт — ингредиент».

    Хранит количество (``amount``) конкретного ингредиента в конкретном
    рецепте. Ограничение ``UniqueConstraint(recipe, ingredient)`` не дает
    добавить один и тот же ингредиент в рецепт дважды.

    ``on_delete=PROTECT`` для ``ingredient`` запрещает удалять ингредиент,
    который используется хотя бы в одном рецепте.
    """

    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name='ingredient_recipes',
        verbose_name='Ингредиент',
    )
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name='recipe_ingredients',
        verbose_name='Рецепт',
    )
    amount = models.PositiveIntegerField(
        validators=[
            MinValueValidator(AMOUNT_MIN_VALUE),
            MaxValueValidator(AMOUNT_MAX_VALUE),
        ],
        verbose_name='Количество',
    )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=['recipe', 'ingredient'],
                name='unique_recipe_ingredient',
            ),
        ]
        verbose_name = 'Ингредиент рецепта'
        verbose_name_plural = 'Ингредиенты рецепта'

    def __str__(self):
        return f'{self.ingredient} ({self.recipe})'


class Favorite(models.Model):
    """
    Модель избранных рецептов пользователя.

    Связывает пользователя и рецепт. Ограничение
    ``UniqueConstraint(user, recipe)`` не позволяет добавить
    один и тот же рецепт в избранное дважды.
    """

    user = models.ForeignKey(
        User,
        verbose_name='Пользователь',
        on_delete=models.CASCADE,
        related_name='favorited_by',
    )
    recipe = models.ForeignKey(
        Recipe,
        verbose_name='Рецепт',
        on_delete=models.CASCADE,
        related_name='favorite_recipe',
    )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=['user', 'recipe'],
                name='unique_favorite_recipe_by',
            ),
        ]
        verbose_name = 'Избранный рецепт'
        verbose_name_plural = 'Избранные рецепты'

    def __str__(self):
        return f'{self.recipe} ({self.user})'


class ShoppingCart(models.Model):
    """
    Модель списка покупок пользователя.

    Связывает пользователя и рецепт для формирования корзины.
    Ограничение ``UniqueConstraint(user, recipe)`` не позволяет добавить
    один и тот же рецепт в корзину дважды.
    """

    user = models.ForeignKey(
        User,
        verbose_name='Пользователь',
        on_delete=models.CASCADE,
        related_name='shopping_by',
    )
    recipe = models.ForeignKey(
        Recipe,
        verbose_name='Рецепт',
        on_delete=models.CASCADE,
        related_name='in_shopping_carts',
    )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=['user', 'recipe'],
                name='unique_shoppings_recipe_by',
            ),
        ]
        verbose_name = 'Рецепт в корзине'
        verbose_name_plural = 'Рецепты в корзине'

    def __str__(self):
        return f'{self.recipe} ({self.user})'

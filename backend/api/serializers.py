from django.contrib.auth import get_user_model
from drf_extra_fields.fields import Base64ImageField
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed

from recipes.models import (
    Favorite,
    Ingredient,
    Recipe,
    RecipeIngredient,
    ShoppingCart,
    Tag,
)
from users.models import Follow


User = get_user_model()


class CustomUserCreateSerializer(serializers.ModelSerializer):
    """
    Сериализатор для регистрации нового пользователя.

    Использует метод ``create_user`` для безопасного сохранения пароля
    (пароль автоматически хэшируется).
    """

    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = (
            'id',
            'email',
            'username',
            'first_name',
            'last_name',
            'password',
        )

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class CustomUserSerializer(serializers.ModelSerializer):
    """
    Сериализатор для отображения профиля пользователя.

    Содержит вычисляемое поле ``is_subscribed``, которое показывает,
    подписан ли текущий авторизованный пользователь на этого пользователя.
    """

    is_subscribed = serializers.SerializerMethodField()
    avatar = serializers.ImageField(read_only=True)

    class Meta:
        model = User
        fields = (
            'email',
            'id',
            'username',
            'first_name',
            'last_name',
            'is_subscribed',
            'avatar',
        )

    def get_is_subscribed(self, obj):
        request = self.context.get('request')
        if not request or request.user.is_anonymous:
            return False
        return Follow.objects.filter(user=request.user, author=obj).exists()

    def to_representation(self, instance):
        if instance.is_anonymous:
            raise AuthenticationFailed(
                "Учетные данные не были предоставлены."
            )
        return super().to_representation(instance)


class SetAvatarSerializer(serializers.ModelSerializer):
    """
    Сериализатор для обновления аватара пользователя.

    Принимает изображение в формате Base64 и сохраняет его
    в поле ``avatar`` текущего пользователя.
    """

    avatar = Base64ImageField()

    class Meta:
        model = User
        fields = ('avatar',)


class TagSerializer(serializers.ModelSerializer):
    """Сериализатор для модели тегов."""

    class Meta:
        model = Tag
        fields = ('id', 'name', 'slug')


class IngredientSerializer(serializers.ModelSerializer):
    """Сериализатор для модели ингредиентов."""

    class Meta:
        model = Ingredient
        fields = ('id', 'name', 'measurement_unit')


class IngredientInRecipeSerializer(serializers.ModelSerializer):
    """
    Сериализатор для отображения ингредиента внутри рецепта.

    Берет данные (name, measurement_unit) из связанной модели Ingredient,
    добавляя количество (amount) из промежуточной модели.
    """

    name = serializers.ReadOnlyField(source='ingredient.name')
    measurement_unit = serializers.ReadOnlyField(
        source='ingredient.measurement_unit'
    )
    id = serializers.ReadOnlyField(source='ingredient.id')

    class Meta:
        model = RecipeIngredient
        fields = ('id', 'name', 'measurement_unit', 'amount')


class RecipeSerializer(serializers.ModelSerializer):
    """
    Сериализатор для чтения рецептов (GET).

    Возвращает полную информацию: автора, теги, ингредиенты и вычисляемые
    поля (is_favorited, is_in_shopping_cart) для текущего пользователя.
    """

    tags = TagSerializer(read_only=True, many=True)
    author = CustomUserSerializer(read_only=True)
    ingredients = IngredientInRecipeSerializer(
        source='recipe_ingredients',
        many=True,
        read_only=True,
    )
    is_favorited = serializers.SerializerMethodField()
    is_in_shopping_cart = serializers.SerializerMethodField()
    image = Base64ImageField(read_only=True)

    class Meta:
        model = Recipe
        fields = (
            'id',
            'tags',
            'author',
            'ingredients',
            'is_favorited',
            'is_in_shopping_cart',
            'name',
            'image',
            'text',
            'cooking_time',
        )

    def get_is_favorited(self, obj):
        request = self.context.get('request')
        if not request or request.user.is_anonymous:
            return False
        return Favorite.objects.filter(user=request.user, recipe=obj).exists()

    def get_is_in_shopping_cart(self, obj):
        request = self.context.get('request')
        if not request or request.user.is_anonymous:
            return False
        return ShoppingCart.objects.filter(
            user=request.user,
            recipe=obj,
        ).exists()


class IngredientRecipeCreateSerializer(serializers.Serializer):
    """
    Вспомогательный сериализатор для валидации ингредиентов при создании
    или редактировании рецепта.

    Проверяет, что ингредиент существует, а количество больше нуля.
    """

    id = serializers.PrimaryKeyRelatedField(queryset=Ingredient.objects.all())
    amount = serializers.IntegerField(min_value=1)


class RecipeCreateUpdateSerializer(serializers.ModelSerializer):
    """
    Сериализатор для создания и редактирования рецептов (POST, PATCH).

    Позволяет передавать теги (список ID), ингредиенты (список с ID и amount),
    а также загружать изображение в формате Base64. Переопределяет методы
    сохранения для связывания ManyToMany и скрытия автора.
    """

    ingredients = IngredientRecipeCreateSerializer(
        many=True,
        allow_empty=False,
        required=True,
    )
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(),
        many=True,
        allow_empty=False,
        required=True,
    )
    image = Base64ImageField(required=True, allow_null=False)

    class Meta:
        model = Recipe
        fields = (
            'ingredients',
            'tags',
            'image',
            'name',
            'text',
            'cooking_time',
        )

    def _create_ingredients(self, recipe, ingredients_data):
        """
        Вспомогательный метод для пакетного
        создания ингредиентов рецепта.
        """
        recipe_ingredients = [
            RecipeIngredient(
                recipe=recipe,
                ingredient=item['id'],
                amount=item['amount'],
            )
            for item in ingredients_data
        ]
        RecipeIngredient.objects.bulk_create(recipe_ingredients)

    def create(self, validated_data):
        tags_data = validated_data.pop('tags')
        ingredients_data = validated_data.pop('ingredients')
        author = self.context.get('request').user
        recipe = Recipe.objects.create(author=author, **validated_data)
        recipe.tags.set(tags_data)
        self._create_ingredients(recipe, ingredients_data)
        return recipe

    def update(self, instance, validated_data):
        tags_data = validated_data.pop('tags', None)
        ingredients_data = validated_data.pop('ingredients', None)
        instance = super().update(instance, validated_data)

        if tags_data is not None:
            instance.tags.set(tags_data)

        if ingredients_data is not None:
            instance.recipe_ingredients.all().delete()
            self._create_ingredients(instance, ingredients_data)

        return instance

    def validate_image(self, value):
        if not value:
            raise serializers.ValidationError(
                "Это поле не может быть пустым."
            )
        return value

    def validate_ingredients(self, value):
        if not value:
            raise serializers.ValidationError(
                "Список не может быть пустым."
            )

        ingredient_ids = [item['id'].id for item in value]
        if len(ingredient_ids) != len(set(ingredient_ids)):
            raise serializers.ValidationError(
                "Ингредиенты не должны повторяться."
            )
        return value

    def validate_tags(self, value):
        if not value:
            raise serializers.ValidationError(
                "Список не может быть пустым."
            )

        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                "Теги не должны повторяться."
            )
        return value

    def validate(self, data):
        if self.context['request'].method == 'PATCH':
            if 'ingredients' not in self.initial_data:
                raise serializers.ValidationError(
                    {"ingredients": "Это поле обязательно."}
                )
            if 'tags' not in self.initial_data:
                raise serializers.ValidationError(
                    {"tags": "Это поле обязательно."}
                )
        return data


class RecipeMinifiedSerializer(serializers.ModelSerializer):
    """
    Сокращенный сериализатор рецепта.

    Используется для ответов при добавлении рецепта в избранное
    или список покупок. Содержит только базовую информацию, необходимую
    для отображения карточки рецепта в этих списках.
    """

    image = serializers.CharField(source='image.url', read_only=True)

    class Meta:
        model = Recipe
        fields = ('id', 'name', 'image', 'cooking_time')


class UserWithRecipesSerializer(CustomUserSerializer):
    """
    Расширенный сериализатор пользователя.

    Используется для отображения подписок. Содержит список
    рецептов автора (с ограничением по параметру ``recipes_limit``)
    и их общее количество.
    """

    recipes = RecipeMinifiedSerializer(many=True, read_only=True)
    recipes_count = serializers.IntegerField(
        source='recipes.count',
        read_only=True,
    )

    class Meta(CustomUserSerializer.Meta):
        fields = CustomUserSerializer.Meta.fields + (
            'recipes',
            'recipes_count',
        )

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        recipes_limit = self.context.get(
            'request'
        ).query_params.get('recipes_limit')

        if recipes_limit and recipes_limit.isdigit():
            representation['recipes'] = representation['recipes'][
                :int(recipes_limit)
            ]

        return representation

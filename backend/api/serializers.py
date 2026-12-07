from django.contrib.auth import get_user_model
from drf_extra_fields.fields import Base64ImageField
from rest_framework import serializers

from recipes.models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                            ShoppingCart, Tag)
from users.models import Follow

User = get_user_model()
REQUIRED_ON_PATCH = ('ingredients', 'tags')


class UserSerializer(serializers.ModelSerializer):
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
        return bool(
            request
            and request.user.is_authenticated
            and Follow.objects.filter(user=request.user, author=obj).exists()
        )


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

    Берет `id`, `name` и `measurement_unit` из связанной модели `Ingredient`,
    добавляя количество (`amount`) из промежуточной модели `RecipeIngredient`.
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
    author = UserSerializer(read_only=True)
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
        return bool(
            request
            and request.user.is_authenticated
            and Favorite.objects.filter(user=request.user, recipe=obj).exists()
        )

    def get_is_in_shopping_cart(self, obj):
        request = self.context.get('request')
        return bool(
            request
            and request.user.is_authenticated
            and ShoppingCart.objects.filter(
                user=request.user, recipe=obj).exists()
        )


class IngredientRecipeCreateSerializer(serializers.ModelSerializer):
    """
    Сериализатор для создания ингредиентов рецепта.

    Используется внутри `RecipeCreateUpdateSerializer` для приема
    списка ингредиентов (id + amount) и создания записей `RecipeIngredient`.
    """

    id = serializers.PrimaryKeyRelatedField(
        queryset=Ingredient.objects.all(),
        source='ingredient'
    )

    class Meta:
        model = RecipeIngredient
        fields = ('id', 'amount')


class RecipeCreateUpdateSerializer(serializers.ModelSerializer):
    """
    Сериализатор для создания и редактирования рецептов (POST, PATCH).

    Позволяет передавать теги (список ID), ингредиенты (список с ID и amount),
    а также загружать изображение в формате Base64. Валидирует дубликаты
    ингредиентов и тегов. Переопределяет `to_representation` для возврата
    полных данных рецепта через `RecipeSerializer`.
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
                ingredient=item['ingredient'],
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
        tags_data = validated_data.pop('tags')
        ingredients_data = validated_data.pop('ingredients')
        instance = super().update(instance, validated_data)
        instance.tags.set(tags_data)
        instance.recipe_ingredients.all().delete()
        self._create_ingredients(instance, ingredients_data)
        return instance

    def validate_image(self, value):
        if not value:
            raise serializers.ValidationError(
                "Это поле не может быть пустым."
            )
        return value

    def validate(self, data):
        if self.context['request'].method == 'PATCH':
            errors = {
                field: 'Это поле обязательно.'
                for field in REQUIRED_ON_PATCH
                if field not in self.initial_data
            }
            if errors:
                raise serializers.ValidationError(errors)

        ingredients = data.get('ingredients')
        if ingredients:
            ids = [item['ingredient'].id for item in ingredients]
            if len(ids) != len(set(ids)):
                raise serializers.ValidationError(
                    {"ingredients": "Ингредиенты не должны повторяться."}
                )

        tags = data.get('tags')
        if tags:
            if len(tags) != len(set(tags)):
                raise serializers.ValidationError(
                    {"tags": "Теги не должны повторяться."}
                )

        return data

    def to_representation(self, instance):
        return RecipeSerializer(instance, context=self.context).data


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


class UserWithRecipesSerializer(UserSerializer):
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

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + (
            'recipes',
            'recipes_count',
        )

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        recipes_limit = self.context.get(
            'request'
        ).query_params.get('recipes_limit')

        if (
            recipes_limit
            and recipes_limit.isdigit()
            and int(recipes_limit) > 0
        ):
            representation['recipes'] = representation['recipes'][
                :int(recipes_limit)
            ]

        return representation


class FavoriteSerializer(serializers.ModelSerializer):
    """
    Сериализатор для избранного.

    Валидирует, что рецепт еще не добавлен в избранное, и возвращает
    сокращенные данные рецепта через `RecipeMinifiedSerializer`.
    """

    class Meta:
        model = Favorite
        fields = ('user', 'recipe')

    def validate(self, data):
        user = data.get('user')
        recipe = data.get('recipe')

        if Favorite.objects.filter(user=user, recipe=recipe).exists():
            raise serializers.ValidationError(
                'Рецепт уже добавлен в избранное.'
            )
        return data

    def to_representation(self, instance):
        return RecipeMinifiedSerializer(instance.recipe).data


class ShoppingCartSerializer(serializers.ModelSerializer):
    """
    Сериализатор для списка покупок.

    Валидирует, что рецепт еще не добавлен в список покупок текущим
    пользователем, и возвращает сокращенные данные рецепта
    через ``RecipeMinifiedSerializer``.
    """

    class Meta:
        model = ShoppingCart
        fields = ('user', 'recipe')

    def validate(self, data):
        user = data.get('user')
        recipe = data.get('recipe')

        if ShoppingCart.objects.filter(user=user, recipe=recipe).exists():
            raise serializers.ValidationError(
                'Рецепт уже добавлен в список покупок.'
            )
        return data

    def to_representation(self, instance):
        return RecipeMinifiedSerializer(instance.recipe).data


class FollowSerializer(serializers.ModelSerializer):
    """
    Сериализатор для подписки на автора.

    Валидирует, что пользователь не подписывается на себя и не дублирует
    подписку. В ответе возвращает данные
    автора через `UserWithRecipesSerializer`.
    """

    class Meta:
        model = Follow
        fields = ('user', 'author')

    def validate(self, data):
        user = data.get('user')
        author = data.get('author')

        if Follow.objects.filter(user=user, author=author).exists():
            raise serializers.ValidationError(
                'Вы уже подписаны на этого автора.'
            )

        if user == author:
            raise serializers.ValidationError(
                'Нельзя подписаться на самого себя.'
            )

        return data

    def to_representation(self, instance):
        return UserWithRecipesSerializer(
            instance.author,
            context=self.context,
        ).data

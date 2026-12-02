import io

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.http import FileResponse
from hashids import Hashids
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import (AllowAny, IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response

from recipes.models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                            ShoppingCart, Tag)
from users.models import Follow

from .permissions import IsAuthorOrReadOnly
from .serializers import (IngredientSerializer, RecipeCreateUpdateSerializer,
                          RecipeMinifiedSerializer, RecipeSerializer,
                          SetAvatarSerializer, TagSerializer,
                          UserWithRecipesSerializer)

User = get_user_model()


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    """Вьюсет для просмотра тегов (только чтение)."""

    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [AllowAny]
    pagination_class = None


class IngredientViewSet(viewsets.ReadOnlyModelViewSet):
    """Вьюсет для просмотра ингредиентов с поиском по названию."""

    serializer_class = IngredientSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        """Возвращает queryset ингредиентов с фильтрацией по имени."""
        queryset = Ingredient.objects.all()
        name = self.request.query_params.get('name')
        if name:
            queryset = queryset.filter(name__startswith=name)

        return queryset


class RecipeViewSet(viewsets.ModelViewSet):
    """
    Вьюсет для работы с рецептами.

    Предоставляет CRUD-операции, а также кастомные действия:
    добавление в избранное, список покупок, скачивание списка
    и получение короткой ссылки.
    """

    queryset = Recipe.objects.all()
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def get_permissions(self):
        """Возвращает права доступа в зависимости от действия."""
        if self.action in ['favorite', 'shopping_cart']:
            return [IsAuthenticated()]
        return super().get_permissions()

    def get_queryset(self):
        """
        Возвращает queryset рецептов с учетом фильтров из query params
        (теги, автор, избранное, корзина).
        """
        queryset = Recipe.objects.all()
        params = self.request.query_params

        tags = params.getlist('tags')
        if tags:
            queryset = queryset.filter(tags__slug__in=tags).distinct()

        author = params.get('author')
        if author:
            queryset = queryset.filter(author__id=author)

        if params.get('is_favorited') == '1':
            if self.request.user.is_authenticated:
                queryset = queryset.filter(
                    favorite_recipe__user=self.request.user
                )
            else:
                queryset = queryset.none()

        if params.get('is_in_shopping_cart') == '1':
            if self.request.user.is_authenticated:
                queryset = queryset.filter(
                    in_shopping_carts__user=self.request.user
                )
            else:
                queryset = queryset.none()

        return queryset

    @action(detail=True, methods=['get'], url_path='get-link')
    def get_link(self, request, pk=None):
        """Генерирует короткую ссылку на рецепт."""
        shortener = Hashids(salt="foodrgam_short_link_share_v1", min_length=5)
        code = shortener.encode(pk)
        full_url = request.build_absolute_uri(f"/s/{code}/")
        return Response({"short-link": full_url})

    def get_serializer_class(self):
        """Возвращает класс сериализатора в зависимости от действия."""
        if self.action in ['create', 'update', 'partial_update']:
            return RecipeCreateUpdateSerializer
        return RecipeSerializer

    def create(self, request, *args, **kwargs):
        """Создает рецепт и возвращает данные через сериализатор для чтения."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recipe = serializer.save()

        read_serializer = RecipeSerializer(
            recipe, context=self.get_serializer_context()
        )
        return Response(read_serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        """
        Обновляет рецепт и возвращает данные
        через сериализатор для чтения.
        """
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(
            instance, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        recipe = serializer.save()

        read_serializer = RecipeSerializer(
            recipe, context=self.get_serializer_context()
        )
        return Response(read_serializer.data)

    def _add_or_delete(self, request, recipe, model):
        """
        Универсальный метод для добавления или удаления связи
        пользователя с рецептом (избранное или корзина).
        """
        relation = model.objects.filter(user=request.user, recipe=recipe)

        if request.method == 'POST':
            if relation.exists():
                return Response(status=status.HTTP_400_BAD_REQUEST)

            model.objects.create(user=request.user, recipe=recipe)
            return Response(
                RecipeMinifiedSerializer(recipe).data,
                status=status.HTTP_201_CREATED
            )

        if request.method == 'DELETE':
            obj = relation.first()
            if obj:
                obj.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)

            return Response(status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post', 'delete'])
    def favorite(self, request, pk=None):
        """Добавляет или удаляет рецепт из избранного."""
        recipe = self.get_object()
        return self._add_or_delete(request, recipe, Favorite)

    @action(detail=True, methods=['post', 'delete'])
    def shopping_cart(self, request, pk=None):
        """Добавляет или удаляет рецепт из списка покупок."""
        recipe = self.get_object()
        return self._add_or_delete(request, recipe, ShoppingCart)

    @action(detail=False, methods=['get'])
    def download_shopping_cart(self, request):
        """
        Формирует и возвращает текстовый файл со списком покупок
        (суммирует ингредиенты из всех рецептов в корзине пользователя).
        """
        recipes = RecipeIngredient.objects.filter(
            recipe__in_shopping_carts__user=request.user
        )
        ingredients_amount = recipes.values(
            'ingredient__name',
            'ingredient__measurement_unit'
        ).annotate(total_amount=Sum('amount'))

        shopping_list = []
        for item in ingredients_amount:
            line = (
                f"{item['ingredient__name']}: "
                f"{item['total_amount']} "
                f"{item['ingredient__measurement_unit']}"
            )
            shopping_list.append(line)

        file = io.BytesIO()
        file.write('\n'.join(shopping_list).encode('utf-8'))
        file.seek(0)

        return FileResponse(
            file,
            as_attachment=True,
            filename='shopping_list.txt',
            content_type='text/plain; charset=utf-8',
        )


class UserViewSet(viewsets.GenericViewSet):
    """Вьюсет для работы с подписками пользователей."""

    queryset = User.objects.all()
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=['post', 'delete'])
    def subscribe(self, request, pk=None):
        """Подписывает или отписывает текущего пользователя от автора."""
        target_user = self.get_object()
        user = request.user
        obj = Follow.objects.filter(user=user, author=target_user)

        if request.method == 'POST':
            if target_user == user:
                return Response(status=status.HTTP_400_BAD_REQUEST)

            if obj.exists():
                return Response(status=status.HTTP_400_BAD_REQUEST)

            Follow.objects.create(user=user, author=target_user)
            serializer = UserWithRecipesSerializer(
                target_user, context=self.get_serializer_context()
            )
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        if request.method == 'DELETE':
            if obj.first():
                obj.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)

            return Response(status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'])
    def subscriptions(self, request):
        """
        Возвращает список авторов, на которых
        подписан текущий пользователь.
        """
        following = User.objects.filter(followers__user=self.request.user)

        page = self.paginate_queryset(following)
        if page is not None:
            serializer = UserWithRecipesSerializer(
                page, many=True, context=self.get_serializer_context()
            )
            return self.get_paginated_response(serializer.data)

        serializer = UserWithRecipesSerializer(
            following, many=True, context=self.get_serializer_context()
        )
        return Response(serializer.data)

    @action(detail=False, methods=['put', 'delete'], url_path='me/avatar')
    def set_avatar(self, request):
        """
        Управление аватаром текущего пользователя.

        PUT: обновляет аватар (принимает Base64).
        DELETE: удаляет аватар.
        """
        if request.method == 'PUT':
            serializer = SetAvatarSerializer(
                data=request.data,
                context=self.get_serializer_context()
            )
            serializer.is_valid(raise_exception=True)

            request.user.avatar = serializer.validated_data['avatar']
            request.user.save()

            return Response(
                {'avatar': request.user.avatar.url},
                status=status.HTTP_200_OK
            )

        if request.method == 'DELETE':
            request.user.avatar = None
            request.user.save()
            return Response(status=status.HTTP_204_NO_CONTENT)

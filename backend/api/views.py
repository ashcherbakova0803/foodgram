import io

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.http import FileResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.views import View
from django_filters.rest_framework import DjangoFilterBackend
from djoser.serializers import UserCreateSerializer
from djoser.views import UserViewSet as DjoserUserViewSet
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import (AllowAny, IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response

from recipes.models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                            ShoppingCart, Tag)
from users.models import Follow
from .filters import IngredientFilter, RecipeFilter
from .permissions import IsAuthorOrReadOnly
from .serializers import (FavoriteSerializer, FollowSerializer,
                          IngredientSerializer, RecipeCreateUpdateSerializer,
                          RecipeSerializer, SetAvatarSerializer,
                          ShoppingCartSerializer, TagSerializer,
                          UserSerializer, UserWithRecipesSerializer)


User = get_user_model()


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    """Вьюсет для просмотра тегов (только чтение)."""

    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [AllowAny]
    pagination_class = None


class IngredientViewSet(viewsets.ReadOnlyModelViewSet):
    """Вьюсет для просмотра ингредиентов с поиском по названию."""

    queryset = Ingredient.objects.all()
    serializer_class = IngredientSerializer
    permission_classes = [AllowAny]
    pagination_class = None
    filter_backends = (DjangoFilterBackend,)
    filterset_class = IngredientFilter


class RecipeViewSet(viewsets.ModelViewSet):
    """
    Вьюсет для работы с рецептами.

    Предоставляет операции создания, чтения, частичного обновления
    и удаления рецептов, а также кастомные действия:
    добавление/удаление из избранного, добавление/удаление из списка
    покупок, скачивание списка покупок и получение короткой ссылки.
    """

    queryset = Recipe.objects.all()
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]
    filter_backends = (DjangoFilterBackend,)
    filterset_class = RecipeFilter
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def filter_queryset(self, queryset):
        return super().filter_queryset(queryset).distinct()

    def get_permissions(self):
        """Возвращает права доступа в зависимости от действия."""
        if self.action in [
            'favorite', 'favorite_delete',
            'shopping_cart', 'shopping_cart_delete',
        ]:
            return [IsAuthenticated()]
        return super().get_permissions()

    @action(detail=True, methods=['get'], url_path='get-link')
    def get_link(self, request, pk=None):
        """Генерирует короткую ссылку на рецепт."""
        recipe = self.get_object()
        short_link = request.build_absolute_uri(f"/s/{recipe.short_link}/")
        return Response({"short-link": short_link})

    def get_serializer_class(self):
        """Возвращает класс сериализатора в зависимости от действия."""
        if self.action in ['create', 'partial_update']:
            return RecipeCreateUpdateSerializer
        return RecipeSerializer

    def _add_to(self, request, recipe, serializer_class):
        serializer = serializer_class(
            data={'user': request.user.id, 'recipe': recipe.id},
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def _delete_from(self, request, recipe, model):
        deleted, _ = model.objects.filter(
            user=request.user, recipe=recipe
        ).delete()
        if not deleted:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post'])
    def favorite(self, request, pk=None):
        """Добавляет рецепт в избранное."""
        recipe = self.get_object()
        return self._add_to(request, recipe, FavoriteSerializer)

    @favorite.mapping.delete
    def favorite_delete(self, request, pk=None):
        """Удаляет рецепт из избранного."""
        recipe = self.get_object()
        return self._delete_from(request, recipe, Favorite)

    @action(detail=True, methods=['post'])
    def shopping_cart(self, request, pk=None):
        """Добавляет рецепт в список покупок."""
        recipe = self.get_object()
        return self._add_to(request, recipe, ShoppingCartSerializer)

    @shopping_cart.mapping.delete
    def shopping_cart_delete(self, request, pk=None):
        """Удаляет рецепт из списка покупок."""
        recipe = self.get_object()
        return self._delete_from(request, recipe, ShoppingCart)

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


class UserViewSet(DjoserUserViewSet):
    """
    Вьюсет для работы с пользователями.

    Предоставляет регистрацию, список пользователей, профиль,
    профиль текущего пользователя, смену пароля, управление аватаром
    и подписки (подписка/отписка, список подписок).
    """

    queryset = User.objects.all()

    def get_permissions(self):
        if self.action in ['create', 'list', 'retrieve']:
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action == 'create':
            return UserCreateSerializer
        if self.action in ['list', 'retrieve', 'me']:
            return UserSerializer
        if self.action == 'subscriptions':
            return UserWithRecipesSerializer
        return super().get_serializer_class()

    @action(
        detail=False,
        methods=['get'],
        permission_classes=[IsAuthenticated],
    )
    def me(self, request):
        """Профиль текущего пользователя (только GET)."""
        return super().me(request)

    @action(detail=True, methods=['post'])
    def subscribe(self, request, id=None):
        """Подписывает текущего пользователя на автора."""
        author = self.get_object()
        serializer = FollowSerializer(
            data={'user': request.user.id, 'author': author.id},
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @subscribe.mapping.delete
    def subscribe_delete(self, request, id=None):
        """Отписывает текущего пользователя от автора."""
        author = self.get_object()
        deleted, _ = Follow.objects.filter(
            user=request.user, author=author
        ).delete()
        if not deleted:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=['get'])
    def subscriptions(self, request):
        """
        Возвращает список авторов, на которых
        подписан текущий пользователь.
        """
        following = User.objects.filter(followers__user=self.request.user)
        page = self.paginate_queryset(following)
        serializer = UserWithRecipesSerializer(
            page, many=True, context=self.get_serializer_context()
        )
        return self.get_paginated_response(serializer.data)

    @action(detail=False, methods=['put'], url_path='me/avatar')
    def set_avatar(self, request):
        """Обновляет аватар текущего пользователя."""
        serializer = SetAvatarSerializer(
            data=request.data,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        request.user.avatar = serializer.validated_data['avatar']
        request.user.save()
        return Response(
            {'avatar': request.user.avatar.url},
            status=status.HTTP_200_OK,
        )

    @set_avatar.mapping.delete
    def delete_avatar(self, request):
        """Удаляет аватар текущего пользователя."""
        if request.user.avatar:
            request.user.avatar.delete()
            request.user.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ShortLinkRedirectView(View):
    """
    Редирект по короткой ссылке на страницу рецепта.

    Принимает код короткой ссылки (``code``), находит рецепт по полю
    ``short_link`` и перенаправляет на страницу рецепта
    (``/recipes/{recipe_id}/``). Если рецепт с таким кодом не найден,
    возвращает 404.
    """

    def get(self, request, code):
        recipe = get_object_or_404(Recipe, short_link=code)
        return HttpResponseRedirect(
            request.build_absolute_uri(f"/recipes/{recipe.id}/")
        )

from django_filters import rest_framework as filters

from recipes.models import Ingredient, Recipe


class IngredientFilter(filters.FilterSet):
    name = filters.CharFilter(
        field_name='name',
        lookup_expr='istartswith',
    )

    class Meta:
        model = Ingredient
        fields = ('name',)


class RecipeFilter(filters.FilterSet):
    tags = filters.AllValuesMultipleFilter(field_name='tags__slug')
    author = filters.NumberFilter(field_name='author__id')
    is_favorited = filters.BooleanFilter(method='filter_is_favorited')
    is_in_shopping_cart = filters.BooleanFilter(
        method='filter_is_in_shopping_cart')

    class Meta:
        model = Recipe
        fields = ('tags', 'author', 'is_favorited', 'is_in_shopping_cart')

    def filter_is_favorited(self, queryset, name, value):
        return (
            queryset if not value
            else queryset.filter(favorite_recipe__user=self.request.user)
            if self.request.user.is_authenticated
            else queryset.none()
        )

    def filter_is_in_shopping_cart(self, queryset, name, value):
        return (
            queryset if not value
            else queryset.filter(in_shopping_carts__user=self.request.user)
            if self.request.user.is_authenticated
            else queryset.none()
        )

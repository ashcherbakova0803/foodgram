from django.contrib import admin

from .models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                     ShoppingCart, Tag)


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):

    list_display = ['id', 'name', 'measurement_unit']
    search_fields = ['name']


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):

    list_display = ['id', 'name', 'slug']


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):

    list_display = ['id', 'name', 'author',
                    'cooking_time', 'favorites_count', 'short_link',]
    readonly_fields = ['short_link']
    search_fields = ['name', 'author__username', 'author__email']
    list_filter = ['tags']

    @admin.display(description='В избранном')
    def favorites_count(self, obj):
        return obj.favorite_recipe.count()


admin.site.register(RecipeIngredient)
admin.site.register(Favorite)
admin.site.register(ShoppingCart)

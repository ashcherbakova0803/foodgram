from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.views import View

from recipes.models import Recipe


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

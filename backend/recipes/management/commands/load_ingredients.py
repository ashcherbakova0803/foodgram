import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from recipes.models import Ingredient


class Command(BaseCommand):
    help = 'Загружает ингредиенты из data/ingredients.csv'

    def handle(self, *args, **kwargs):
        file_path = Path(settings.BASE_DIR).parent / 'data' / 'ingredients.csv'

        if not file_path.exists():
            self.stdout.write(self.style.ERROR(f'Файл не найден: {file_path}'))
            return

        existing = set(
            Ingredient.objects.values_list('name', 'measurement_unit')
        )

        ingredients_to_create = []

        with open(file_path, mode='r', encoding='utf-8-sig') as csv_file:
            reader = csv.reader(csv_file)

            for row in reader:
                if not row:
                    continue

                name = row[0].strip()
                measurement_unit = row[1].strip()

                if (name, measurement_unit) not in existing:
                    ingredients_to_create.append(
                        Ingredient(
                            name=name, measurement_unit=measurement_unit)
                    )
                    existing.add((name, measurement_unit))

        if ingredients_to_create:
            Ingredient.objects.bulk_create(ingredients_to_create)
            self.stdout.write(self.style.SUCCESS(
                f'Успешно загружено {len(ingredients_to_create)} ингредиентов.'
            ))
        else:
            self.stdout.write(self.style.WARNING(
                'Новых ингредиентов не найдено.'))

# Foodgram

Веб-приложение для публикации рецептов и формирования списка покупок.

**Проект развернут на сервере и доступен по адресу:**
**[https://foodgram-yp.hopto.org](https://foodgram-yp.hopto.org)**

## Описание проекта

**Foodgram** — это платформа, на которой пользователи могут делиться кулинарными рецептами и планировать покупки.

Основные возможности:
- Публикация своих рецептов (с фотографией, тегами, ингредиентами и временем приготовления).
- Добавление понравившихся рецептов в «Избранное» и «Список покупок».
- Подписка на других авторов и просмотр их рецептов в отдельной ленте.
- Скачивание итогового списка покупок в формате `.txt` (одинаковые ингредиенты из разных рецептов суммируются).
- Фильтрация рецептов по тегам, авторам и названиям.

Проект состоит из бэкенда (Django REST Framework) и фронтенда (React), разворачивается в контейнерах через Docker Compose.

## Стек технологий

**Бэкенд:**
- Python 3.12
- Django 5.2
- Django REST Framework
- Djoser (аутентификация по токену)
- PostgreSQL 15
- Gunicorn (WSGI-сервер для продакшена)
- Nginx (раздача статики, проксирование API)

**Фронтенд:**
- React (готовый образ)
- Nginx (раздача сборки)

**Инфраструктура:**
- Docker, Docker Compose
- GitHub Actions (CI/CD: тесты, сборка образов, деплой)

## Как развернуть в Docker

### 1. Клонируйте репозиторий

```bash
git clone [https://github.com](https://github.com/ashcherbakova0803/foodgram)
cd foodgram
```

### 2. Создайте файл `.env` в корне проекта

```env
# Переменные для подключения к базе данных
POSTGRES_DB=foodgram
POSTGRES_USER=foodgram_user
POSTGRES_PASSWORD=foodgram_password
DB_HOST=db
DB_PORT=5432

# Секретный ключ Django
SECRET_KEY=your-secret-key

# Настройки Django
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://your-domain.com
```

### 3. Запустите Docker Compose

Перейдите в директорию `infra/` и поднимите контейнеры:

```bash
cd infra
docker compose up -d --build
```

### 4. Создайте суперпользователя

```bash
docker compose exec backend python manage.py createsuperuser
```

### 5. Проверьте работу сервисов

- Главная страница: `http://localhost/`
- Админ-панель: `http://localhost/admin/`
- API: `http://localhost/api/`

## Как наполнить БД данными

### Ингредиенты

Ингредиенты **загружаются автоматически** при старте контейнера `backend` (через команду `load_ingredients` в `docker-compose.yml`).

Если нужно загрузить их вручную:

```bash
docker compose exec backend python manage.py load_ingredients
```

Источник данных: `data/ingredients.csv` (2186 записей).

### Теги и пользователи

Теги можно добавить через админку (`/admin/recipes/tag/`) или через Django shell:

```bash
docker compose exec backend python manage.py shell
```

```python
from recipes.models import Tag

Tag.objects.get_or_create(name='Завтрак', slug='breakfast')
Tag.objects.get_or_create(name='Обед', slug='lunch')
Tag.objects.get_or_create(name='Ужин', slug='dinner')
```

Нового пользователя можно зарегистрировать через интерфейс (`/signup/`) или создать через Django shell:

```python
from django.contrib.auth import get_user_model

User = get_user_model()
User.objects.create_user(
    email='user@example.com',
    username='user',
    password='pass',
)
```

## Документация API

Интерактивная документация (Redoc), сгенерированная из `docs/openapi-schema.yml`, доступна по адресам:
- Локально: `http://localhost/api/docs/`
- На сервере: `https://your-domain.com/api/docs/`

## Примеры запросов и ответов

### 1. Регистрация пользователя

**Запрос:**

```http
POST /api/users/
Content-Type: application/json

{
  "email": "user@example.com",
  "username": "user",
  "first_name": "Иван",
  "last_name": "Иванов",
  "password": "strong_password"
}
```

**Ответ (`201 Created`):**

```json
{
  "email": "user@example.com",
  "id": 1,
  "username": "user",
  "first_name": "Иван",
  "last_name": "Иванов"
}
```

### 2. Получение токена

**Запрос:**

```http
POST /api/auth/token/login/
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "strong_password"
}
```

**Ответ (`200 OK`):**

```json
{
  "auth_token": "abc123..."
}
```

### 3. Список рецептов (с фильтрацией)

**Запрос:**

```http
GET /api/recipes/?tags=breakfast&limit=2
Authorization: Token abc123...
```

**Ответ (`200 OK`):**

```json
{
  "count": 5,
  "next": "http://localhost/api/recipes/?limit=2&page=2",
  "previous": null,
  "results": [
    {
      "id": 1,
      "tags": [
        {
          "id": 1,
          "name": "Завтрак",
          "slug": "breakfast"
        }
      ],
      "author": {
        "id": 1,
        "email": "user@example.com",
        "username": "user"
      },
      "ingredients": [
        {
          "id": 1,
          "name": "Яйцо",
          "measurement_unit": "шт",
          "amount": 2
        }
      ],
      "is_favorited": false,
      "is_in_shopping_cart": false,
      "name": "Омлет",
      "image": "http://localhost/media/recipes/images/omlet.jpg",
      "text": "Взбить яйца...",
      "cooking_time": 10
    }
  ]
}
```

## Авторство

**Автор проекта:** Щербакова А.Р. ([ashcherbakova0803](https://github.com/ashcherbakova0803)
**Курс:** Яндекс.Практикум — Python-разработчик (индивидуальный проект «Фудграм»)
**Репозиторий:** https://github.com/ashcherbakova0803/foodgram

## Лицензия

Проект создан в учебных целях. Все права на дизайн и ТЗ принадлежат Яндекс.Практикуму.

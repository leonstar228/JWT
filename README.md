# Tavola

Навчальний застосунок для бронювання столиків. Використовує Django, Django REST Framework, Simple JWT, drf-spectacular та SQLite. Меню, зображення і Swagger UI працюють локально.

## Запуск у PowerShell

Для нового середовища з Python 3.13 виконайте в папці проєкту такі команди.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_restaurant
```

Команда `seed_restaurant` додає чотири категорії, дев’ять страв і шість столиків. Столик №3 позначено як недоступний для демонстрації. Повторний запуск не перезаписує наявні записи.

Якщо середовище й база вже є, достатньо запустити сервер.

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

- [Сторінка ресторану](http://127.0.0.1:8001/) — виберіть дату, час, кількість гостей і столик. Натисніть «Забронювати столик», увійдіть або створіть акаунт і підтвердьте вибір.
- [Swagger UI](http://127.0.0.1:8001/api/docs/) і [схема OpenAPI](http://127.0.0.1:8001/api/schema/).
- [Адміністрування](http://127.0.0.1:8001/admin/) — керування меню, столиками, користувачами та статусами бронювань. Для створення першого адміністратора виконайте в окремому терміналі `.\.venv\Scripts\python.exe manage.py createsuperuser`. Вхід до адмінпанелі окремий від JWT.

## Перевірка у Swagger UI

1. Відкрийте `POST /api/register/`, натисніть **Try it out**, введіть власні `username` та `password` і натисніть **Execute**. Пароль має містити щонайменше 8 символів і пройти стандартну перевірку Django.
2. Виконайте `POST /api/token/` з тими самими даними. Скопіюйте значення `access` у **Authorize** без лапок і префікса Bearer. Виконайте `GET /api/profile/`.
3. Для оновлення токена передайте `refresh` у `POST /api/token/refresh/` і замініть значення в **Authorize**.
4. Перевірте `GET /api/categories/`, `GET /api/dishes/` та `GET /api/dishes/{id}/`. Для `POST /api/dishes/` авторизуйтеся токеном працівника з `is_staff=True`. Підставте ID наявної категорії.

```json
{"name":"Равіолі","description":"Рикота та шпинат","price":"265.00","category":2,"is_available":true}
```

5. Відкрийте `GET /api/tables/`. Для перевірки зайнятості вкажіть обидва параметри `date` і `time`. Виберіть столик із `is_available=true`, `is_booked=false` і достатньою кількістю місць. У `POST /api/reservations/` передайте його **id** та майбутні дату й час.

```json
{"table":1,"date":"2030-06-20","time":"19:00","guests":2}
```

6. `GET /api/reservations/` повертає власну історію. Використайте отриманий ID для `GET /api/reservations/{id}/`. Для `PUT` передайте всі дані візиту, для `PATCH` — лише зміни, наприклад `{"guests":1}`.
7. Працівник може підтвердити запис через `PATCH /api/reservations/{id}/` з `{"status":"confirmed"}`. Зміна гостем часу, дати, кількості гостей або столика повертає запис у стан `pending`.
8. Власник або працівник може скасувати бронювання через `DELETE /api/reservations/{id}/` або `PATCH` з `{"status":"cancelled"}`. Запис залишається в історії, а час знову доступний.

Час указано за Києвом. Оскільки тривалість візиту не задано, конфлікт виникає для того самого столика на одну дату й однаковий час з точністю до хвилини. Інший час, навіть через одну хвилину, вважається окремим бронюванням.

## Перевірка проєкту

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file .venv\schema.yml
```

Сервер налаштовано для локальної розробки. Файл `.django-key` створюється при першому запуску за відсутності змінної середовища `DJANGO_SECRET_KEY`. База, ключ і віртуальне середовище виключені з Git.

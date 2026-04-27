# Импорты
# Импортируем из Flask основные инструменты для маршрутов, шаблонов, запросов, сессий и JSON-ответов
from flask import Flask, render_template, request, redirect, session, jsonify, g
# Импортируем модуль sqlite3 для работы с базой данных SQLite
import sqlite3
# Импортируем модуль для отправки электронных писем через SMTP
import smtplib
# Импортируем класс для создания текстового содержимого письма
from email.mime.text import MIMEText
# Импортируем модуль os для работы с файлами, папками и переменными окружения
import os
# Импортируем модуль secrets для генерации безопасных случайных токенов и ключей
import secrets
# Импортируем модуль time для работы со временем и сроком жизни кэша/токенов
import time
# Импортируем hashlib для хеширования данных
import hashlib
# Импортируем datetime, чтобы получать текущую дату и время
from datetime import datetime
# Импортируем функцию загрузки переменных окружения из файла .env
from dotenv import load_dotenv
# Импортируем traceback для вывода подробного текста ошибок
import traceback  
# Импортируем logging для записи событий и ошибок в лог
import logging  
# Импортируем обработчик логов с автоматической ротацией файлов по размеру
from logging.handlers import RotatingFileHandler  

# Импортируем wraps для корректного создания собственных декораторов
from functools import wraps

# Загружаем переменные окружения из .env файла
# Загружаем переменные окружения из файла .env в текущую среду выполнения
load_dotenv()

# Создаём экземпляр Flask-приложения, через который будет работать весь сайт
app = Flask(__name__)
# Назначаем секретный ключ, который нужен Flask для безопасной работы с сессиями
app.secret_key = secrets.token_hex(16)  # Секретный ключ для сессий

# Настройка логирования
# Проверяем, существует ли папка для хранения логов
if not os.path.exists('logs'):
    # Создаём папку logs, если её ещё нет
    os.mkdir('logs')

# Создаём обработчик логов, который будет записывать сообщения в файл с ограничением по размеру
file_handler = RotatingFileHandler(
    # Указываем путь к файлу, куда будут записываться логи приложения
    'logs/blog.log', 
    # Задаём максимальный размер одного файла логов перед созданием следующего
    maxBytes=10240,  # 10KB
    # Указываем, сколько старых файлов логов нужно хранить
    backupCount=10
)
# Настраиваем формат отображения записей в логах
file_handler.setFormatter(logging.Formatter(
    # Определяем шаблон строки лога: время, уровень, сообщение и место в коде
    '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
))
# Устанавливаем минимальный уровень логов для файлового обработчика
file_handler.setLevel(logging.INFO)
# Подключаем файловый обработчик к логгеру Flask-приложения
app.logger.addHandler(file_handler)
# Настраиваем общий уровень логирования для приложения
app.logger.setLevel(logging.INFO)
# Записываем информационное сообщение в лог
app.logger.info('Блог запущен')

# Подключение к базе данных
# Открываем соединение с базой данных SQLite
conn = sqlite3.connect('users.db', check_same_thread=False)
# Создаём курсор для выполнения команд к базе данных
cur = conn.cursor()

# Создание таблицы пользователей 
cur.execute('''CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT,
            password TEXT,
            last_login TIMESTAMP,
            role TEXT DEFAULT 'user'
)''')

# Создание таблицы категорий 
cur.execute('''CREATE TABLE IF NOT EXISTS categories(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT
)''')

# Создание таблицы постов 
cur.execute('''CREATE TABLE IF NOT EXISTS posts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            content TEXT,
            user_id INTEGER,
            category_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (category_id) REFERENCES categories(id)
)''')

# Создание таблицы уведомлений
cur.execute('''CREATE TABLE IF NOT EXISTS notifications(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
)''')

# Создание таблицы токенов аутентификации
cur.execute('''CREATE TABLE IF NOT EXISTS auth_tokens(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            token TEXT UNIQUE,
            expires_at TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
)''')

# Создаём список категорий, которые будут добавлены в базу по умолчанию
default_categories = [
    # Добавляем одну из стандартных категорий в список начальных данных
    ('Программирование', 'Статьи о программировании и разработке'),
    # Добавляем одну из стандартных категорий в список начальных данных
    ('Дизайн', 'Статьи о дизайне и UX/UI'),
    # Добавляем одну из стандартных категорий в список начальных данных
    ('Путешествия', 'Рассказы о путешествиях'),
    # Добавляем одну из стандартных категорий в список начальных данных
    ('Кулинария', 'Рецепты и кулинарные советы'),
    # Добавляем одну из стандартных категорий в список начальных данных
    ('Спорт', 'Новости и статьи о спорте')
]

# Перебираем все категории по умолчанию, чтобы добавить их в базу
for category in default_categories:
    cur.execute('INSERT OR IGNORE INTO categories(name, description) VALUES (?, ?)', category)
    
cur.execute("UPDATE users SET role = 'user' WHERE role IS NULL")
cur.execute('CREATE INDEX IF NOT EXISTS idx_user_id ON posts(user_id)')
cur.execute('CREATE INDEX IF NOT EXISTS idx_notif_user_id ON notifications(user_id)')
cur.execute('CREATE INDEX IF NOT EXISTS idx_token ON auth_tokens(token)')
cur.execute('CREATE INDEX IF NOT EXISTS idx_category_id ON posts(category_id)')
cur.execute('CREATE INDEX IF NOT EXISTS idx_post_title ON posts(title)')
cur.execute('CREATE INDEX IF NOT EXISTS idx_post_content ON posts(content)')


# Задаём email, который будет использоваться для администратора по умолчанию
admin_email = 'Test@gmail.com'
cur.execute("SELECT * FROM users WHERE email = ?", [admin_email])
# Проверяем, найден ли администратор в базе данных
if not cur.fetchone():
    cur.execute("INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
                ['Администратор', admin_email, 'admin123', 'admin'])
    # Сохраняем все накопленные изменения в базе данных
    conn.commit()
    # Записываем информационное сообщение в лог
    app.logger.info('Создан администратор по умолчанию')

# Сохранение изменений в базе данных
# Сохраняем все накопленные изменения в базе данных
conn.commit()
# Простой кэш в памяти
# Создаём простой словарь-кэш для временного хранения готовых результатов
cache = {}

# Объявляем функцию get_cached_posts, в которой описана отдельная часть логики приложения
def get_cached_posts(page, per_page, category_id=None, sort_by='created_at', order='desc', search_query=None):
    # Формируем уникальный ключ кэша по параметрам текущего запроса
    cache_key = f'posts_{page}_{per_page}_{category_id}_{sort_by}_{order}_{search_query}'
    # Проверяем, есть ли уже готовый результат в кэше
    if cache_key in cache:
        # Достаём из кэша сами данные и время их сохранения
        cached_data, timestamp = cache[cache_key]
        # Проверяем, не устарели ли кэшированные данные за последнюю минуту
        if time.time() - timestamp < 60:
            # Сразу возвращаем готовый результат, не обращаясь повторно к базе
            return cached_data
    # Вычисляем смещение для пагинации, чтобы получить нужную страницу записей
    offset = (page - 1) * per_page
    # Подготавливаем текст запроса, который позже будет собран по частям
    query = '''
        SELECT posts.*, users.name, categories.name as category_name
        FROM posts 
        JOIN users ON posts.user_id = users.id
        LEFT JOIN categories ON posts.category_id = categories.id
    '''
    # Создаём список параметров, которые будут безопасно подставлены в запрос
    params = []
    # Создаём список условий фильтрации для динамической сборки запроса
    conditions = []
    # Проверяем, передана ли категория для фильтрации постов
    if category_id:
        # Добавляем условие фильтрации по выбранной категории
        conditions.append('posts.category_id = ?')
        # Передаём ID категории как параметр для безопасного запроса
        params.append(category_id)
    # Проверяем, задана ли строка поиска по постам
    if search_query:
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        conditions.append('(posts.title LIKE ? OR posts.content LIKE ?)')
        # Добавляем символы подстановки, чтобы искать вхождение текста внутри строки
        search_pattern = f'%{search_query}%'
        # Добавляем сразу несколько параметров в список параметров запроса
        params.extend([search_pattern, search_pattern])
    # Проверяем, есть ли условия, которые нужно приклеить к запросу
    if conditions:
        # Добавляем в запрос секцию WHERE со всеми собранными условиями
        query += ' WHERE ' + ' AND '.join(conditions)
    # Проверяем, нужно ли сортировать посты по заголовку
    if sort_by == 'title':
        # Выбираем поле заголовка как основу для сортировки
        order_by = 'posts.title'
    # Переходим к альтернативной ветке логики, если условие выше не выполнилось
    else:
        # По умолчанию сортируем посты по дате создания
        order_by = 'posts.created_at'
    # Добавляем в запрос сортировку по выбранному полю и направлению
    query += f' ORDER BY {order_by} {order}'
    # Ограничиваем количество строк и задаём смещение для пагинации
    query += ' LIMIT ? OFFSET ?'
    # Добавляем сразу несколько параметров в список параметров запроса
    params.extend([per_page, offset])
    # Выполняем собранный запрос к базе с подготовленными параметрами
    cur.execute(query, params)
    # Получаем все найденные строки результата из базы данных
    posts = cur.fetchall()
    # Сохраняем результат в кэш вместе с текущим временем
    cache[cache_key] = (posts, time.time())
    # Возвращаем результат работы функции вызывающему коду
    return posts

# Функция отправки welcome-письма
# Объявляем функцию send_welcome_email, в которой описана отдельная часть логики приложения
def send_welcome_email(to_email, username):
    # Получаем данные из переменных окружения
    # Получаем адрес отправителя из переменных окружения
    from_email = os.getenv("EMAIL_USER")
    # Получаем пароль приложения для почты из переменных окружения
    password = os.getenv("EMAIL_PASSWORD")    
    # Проверяем, что переменные загружены
    # Проверяем, что почтовые настройки действительно найдены
    if not from_email or not password:
        # Записываем сообщение об ошибке в лог
        app.logger.error('EMAIL_USER или EMAIL_PASSWORD не установлены')
        # Возвращаем False, показывая, что операция завершилась неуспешно
        return False
    # Задаём тему письма
    subject = "Добро пожаловать в наш блог!"
    # Начинаем формировать многострочный текст письма с приветствием
    body = f"""
    Привет, {username}!
    Спасибо за регистрацию в нашем блоге.
    С уважением,
    Команда блога
    """
    # Создаём объект письма с текстовым содержимым и кодировкой UTF-8
    msg = MIMEText(body, 'plain', 'utf-8')
    # Устанавливаем тему для создаваемого письма
    msg['Subject'] = subject
    # Указываем адрес отправителя письма
    msg['From'] = from_email
    # Указываем адрес получателя письма
    msg['To'] = to_email    
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Настройки для Gmail
        # Подключаемся к SMTP-серверу Gmail по нужному адресу и порту
        server = smtplib.SMTP('smtp.gmail.com', 587)
        # Включаем защищённое шифрованное соединение с почтовым сервером
        server.starttls()  # Включаем шифрование
        # Авторизуемся на почтовом сервере под учётными данными отправителя
        server.login(from_email, password)
        # Отправляем подготовленное письмо получателю
        server.send_message(msg)
        # Корректно закрываем соединение с почтовым сервером
        server.quit()        
        # Записываем информационное сообщение в лог
        app.logger.info(f'Письмо успешно отправлено на {to_email}')
        # Возвращаем True, показывая, что операция завершилась успешно
        return True
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except smtplib.SMTPAuthenticationError:
        # Записываем сообщение об ошибке в лог
        app.logger.error('Ошибка аутентификации при отправке письма')
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка отправки письма: {e}')   
    # Возвращаем False, показывая, что операция завершилась неуспешно
    return False

# Добавляет нового пользователя и возвращает его ID
# Объявляем функцию add_user, в которой описана отдельная часть логики приложения
def add_user(name, email, password):
    cur.execute('INSERT INTO users(name, email, password, last_login) VALUES (?, ?, ?, ?)', 
                [name, email, password, datetime.now()])
    # Сохраняем все накопленные изменения в базе данных
    conn.commit()
    cur.execute('SELECT id FROM users WHERE email = ?', [email])
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return cur.fetchone()[0]

# Возвращает пользователя по его ID
# Объявляем функцию get_user_by_id, в которой описана отдельная часть логики приложения
def get_user_by_id(user_id):
    cur.execute('SELECT * FROM users WHERE id = ?', [user_id])
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return cur.fetchone()

# Возвращает пользователя по его электронной почте
# Объявляем функцию get_user_by_email, в которой описана отдельная часть логики приложения
def get_user_by_email(email):
    cur.execute('SELECT * FROM users WHERE email = ?', [email])
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return cur.fetchone()

# Обновляет время последнего входа
# Объявляем функцию update_last_login, в которой описана отдельная часть логики приложения
def update_last_login(user_id):
    cur.execute('UPDATE users SET last_login = ? WHERE id = ?', 
                [datetime.now(), user_id])
    # Сохраняем все накопленные изменения в базе данных
    conn.commit()

# Добавляет новый пост с привязкой к пользователю
# Объявляем функцию add_new_post, в которой описана отдельная часть логики приложения
def add_new_post(title, content, user_id, category_id):
    cur.execute('INSERT INTO posts(title, content, user_id, category_id) VALUES (?, ?, ?, ?)', 
                [title, content, user_id, category_id])
    # Сохраняем все накопленные изменения в базе данных
    conn.commit()
    
    # Очищаем кэш постов при добавлении нового
    # Сообщаем, что дальше будем изменять глобальную переменную кэша
    global cache
    # Создаём простой словарь-кэш для временного хранения готовых результатов
    cache = {}

# Объявляем функцию get_all_categories, в которой описана отдельная часть логики приложения
def get_all_categories():
    cur.execute('SELECT * FROM categories ORDER BY name')
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return cur.fetchall()

# Возвращает посты пользователя
# Объявляем функцию get_posts_by_user, в которой описана отдельная часть логики приложения
def get_posts_by_user(user_id):
    cur.execute('SELECT * FROM posts WHERE user_id = ? ORDER BY created_at DESC', [user_id])
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return cur.fetchall()

# Объявляем функцию get_posts_by_category, в которой описана отдельная часть логики приложения
def get_posts_by_category(category_id):
    cur.execute('''SELECT posts.*, users.name, categories.name as category_name
                   FROM posts 
                   JOIN users ON posts.user_id = users.id
                   LEFT JOIN categories ON posts.category_id = categories.id
                   WHERE posts.category_id = ? 
                   ORDER BY posts.created_at DESC''', 
                [category_id])
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return cur.fetchall()

# Функция для поиска постов 
# Объявляем функцию search_posts, в которой описана отдельная часть логики приложения
def search_posts(query):
    # Добавляем символы подстановки, чтобы искать вхождение текста внутри строки
    search_pattern = f'%{query}%'
    cur.execute('''SELECT posts.*, users.name, categories.name as category_name
                   FROM posts 
                   JOIN users ON posts.user_id = users.id
                   LEFT JOIN categories ON posts.category_id = categories.id
                   WHERE posts.title LIKE ? OR posts.content LIKE ?
                   ORDER BY posts.created_at DESC''', 
                [search_pattern, search_pattern])
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return cur.fetchall()

# Функция для получения всех пользователей 
# Объявляем функцию get_all_users, в которой описана отдельная часть логики приложения
def get_all_users():
    cur.execute('SELECT * FROM users')
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return cur.fetchall()

# Создает токен аутентификации
# Объявляем функцию create_auth_token, в которой описана отдельная часть логики приложения
def create_auth_token(user_id, remember=False):
    # Генерируем длинный случайный токен для аутентификации пользователя
    token = secrets.token_hex(32)    
    # Проверяем, выбрал ли пользователь опцию длительного входа
    if remember:
        # Устанавливаем срок жизни токена на 30 дней для режима «запомнить меня»
        expires_at = time.time() + 30 * 24 * 60 * 60  # 30 дней
    # Переходим к альтернативной ветке логики, если условие выше не выполнилось
    else:
        # Устанавливаем срок жизни токена на 1 час для обычного входа
        expires_at = time.time() + 60 * 60  # 1 час    
    cur.execute('INSERT INTO auth_tokens(user_id, token, expires_at) VALUES (?, ?, ?)',
                [user_id, token, expires_at])
    # Сохраняем все накопленные изменения в базе данных
    conn.commit()    
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return token

# Проверяет токен аутентификации
# Объявляем функцию validate_auth_token, в которой описана отдельная часть логики приложения
def validate_auth_token(token):
    cur.execute('SELECT user_id FROM auth_tokens WHERE token = ? AND expires_at > ?', [token, time.time()])
    # Берём одну строку результата из последнего запроса к базе
    result = cur.fetchone()    
    # Проверяем, найден ли результат в базе
    if result:
        # Возвращаем результат работы функции вызывающему коду
        return result[0]
    # Возвращаем None, когда подходящий результат не найден
    return None

# Удаляет токен аутентификации
# Объявляем функцию delete_auth_token, в которой описана отдельная часть логики приложения
def delete_auth_token(token):
    cur.execute('DELETE FROM auth_tokens WHERE token = ?', [token])
    # Сохраняем все накопленные изменения в базе данных
    conn.commit()

# Логирует уведомление
# Объявляем функцию log_notification, в которой описана отдельная часть логики приложения
def log_notification(user_id, action, details):
    cur.execute('INSERT INTO notifications(user_id, action, details) VALUES (?, ?, ?)',
                [user_id, action, details])
    # Сохраняем все накопленные изменения в базе данных
    conn.commit()

# Возвращает уведомления пользователя
# Объявляем функцию get_notifications_by_user, в которой описана отдельная часть логики приложения
def get_notifications_by_user(user_id):
    cur.execute('SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC', 
                [user_id])
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return cur.fetchall()

# Объявляем функцию is_admin, в которой описана отдельная часть логики приложения
def is_admin(user_id):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Проверяет, является ли пользователь администратором"""
    # Проверяем, найден ли пользователь перед дальнейшими действиями
    if not user_id:
        # Возвращаем False, показывая, что операция завершилась неуспешно
        return False
    cur.execute("SELECT role FROM users WHERE id = ?", [user_id])
    # Берём одну строку результата из последнего запроса к базе
    result = cur.fetchone()
    # Возвращаем результат работы функции вызывающему коду
    return result and result[0] == 'admin'

# Объявляем функцию get_current_user_role, в которой описана отдельная часть логики приложения
def get_current_user_role():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Возвращает роль текущего пользователя"""
    # Пытаемся взять ID пользователя из текущей сессии браузера
    user_id = session.get('user_id')
    # Проверяем, найден ли пользователь перед дальнейшими действиями
    if not user_id:
        # Возвращаем None, когда подходящий результат не найден
        return None
    cur.execute("SELECT role FROM users WHERE id = ?", [user_id])
    # Берём одну строку результата из последнего запроса к базе
    result = cur.fetchone()
    # Возвращаем результат работы функции вызывающему коду
    return result[0] if result else None

# Объявляем функцию admin_required, в которой описана отдельная часть логики приложения
def admin_required(f):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Декоратор для проверки прав администратора"""
    # Сохраняем имя и метаданные исходной функции при использовании декоратора
    @wraps(f)
    # Объявляем функцию decorated_function, в которой описана отдельная часть логики приложения
    def decorated_function(*args, **kwargs):
        # Проверяем, вошёл ли пользователь в систему
        if not session.get('user_id'):
            # Записываем предупреждение в лог
            app.logger.warning('Попытка доступа к админ-панели без авторизации')
            # Перенаправляем пользователя на другой URL
            return redirect('/login/')
        
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if not is_admin(session.get('user_id')):
            # Записываем предупреждение в лог
            app.logger.warning(f'Попытка несанкционированного доступа к админ-панели пользователем {session.get("user_id")}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('403.html'), 403
        
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        return f(*args, **kwargs)
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return decorated_function

# Объявляем функцию update_post, в которой описана отдельная часть логики приложения
def update_post(post_id, title, content, category_id):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Обновляет данные поста"""
    cur.execute('''
        UPDATE posts 
        SET title = ?, content = ?, category_id = ?
        WHERE id = ?
    ''', [title, content, category_id, post_id])
    # Сохраняем все накопленные изменения в базе данных
    conn.commit()

# Объявляем функцию update_user, в которой описана отдельная часть логики приложения
def update_user(user_id, name=None, email=None, role=None):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Обновляет данные пользователя"""
    # Создаём список частей запроса, которые будут обновлять поля пользователя
    updates = []
    # Создаём список параметров, которые будут безопасно подставлены в запрос
    params = []
    # Проверяем, передано ли новое значение для очередного поля
    if name:
        # Добавляем часть SQL-команды обновления для соответствующего поля
        updates.append("name = ?")
        # Добавляем новое значение поля в список параметров
        params.append(name)
    # Проверяем, передано ли новое значение для очередного поля
    if email:
        # Добавляем часть SQL-команды обновления для соответствующего поля
        updates.append("email = ?")
        # Добавляем новое значение поля в список параметров
        params.append(email)
    # Проверяем, передано ли новое значение для очередного поля
    if role:
        # Добавляем часть SQL-команды обновления для соответствующего поля
        updates.append("role = ?")
        # Добавляем новое значение поля в список параметров
        params.append(role)
    # Проверяем, есть ли вообще что обновлять у пользователя
    if not updates:
        # Возвращаем False, показывая, что операция завершилась неуспешно
        return False
    # Добавляем ID пользователя в конец списка параметров для условия WHERE
    params.append(user_id)
    # Подготавливаем текст запроса, который позже будет собран по частям
    query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"
    # Выполняем собранный запрос к базе с подготовленными параметрами
    cur.execute(query, params)
    # Сохраняем все накопленные изменения в базе данных
    conn.commit()
    # Возвращаем True, показывая, что операция завершилась успешно
    return True

# Объявляем функцию get_extended_stats, в которой описана отдельная часть логики приложения
def get_extended_stats():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Возвращает расширенную статистику"""
    # Создаём словарь, куда будем складывать вычисленную статистику
    stats = {}
    # Базовая статистика
    cur.execute("SELECT COUNT(*) FROM users")
    # Сохраняем очередное вычисленное значение в словарь статистики
    stats['user_count'] = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM posts")
    # Сохраняем очередное вычисленное значение в словарь статистики
    stats['post_count'] = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM categories")
    # Сохраняем очередное вычисленное значение в словарь статистики
    stats['category_count'] = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM notifications")
    # Сохраняем очередное вычисленное значение в словарь статистики
    stats['notification_count'] = cur.fetchone()[0]
    # Статистика по дням (последние 7 дней)
    cur.execute('''
        SELECT DATE(created_at) as day, COUNT(*) as count
        FROM posts 
        WHERE created_at >= DATE('now', '-7 days')
        GROUP BY DATE(created_at)
        ORDER BY day DESC
    ''')
    # Сохраняем очередное вычисленное значение в словарь статистики
    stats['posts_by_day'] = cur.fetchall()
    # Активные пользователи (кто создавал посты в последние 30 дней)
    cur.execute('''
        SELECT users.name, COUNT(posts.id) as post_count
        FROM users 
        LEFT JOIN posts ON users.id = posts.user_id
        WHERE posts.created_at >= DATE('now', '-30 days')
        GROUP BY users.id
        ORDER BY post_count DESC
        LIMIT 5
    ''')
    # Сохраняем очередное вычисленное значение в словарь статистики
    stats['active_users'] = cur.fetchall()
    # Распределение постов по категориям
    cur.execute('''
        SELECT categories.name, COUNT(posts.id) as count
        FROM categories 
        LEFT JOIN posts ON categories.id = posts.category_id
        GROUP BY categories.id
        ORDER BY count DESC
    ''')
    # Сохраняем очередное вычисленное значение в словарь статистики
    stats['posts_by_category'] = cur.fetchall()
    # Последние регистрации
    cur.execute('''
        SELECT name, email, last_login
        FROM users 
        ORDER BY last_login DESC
        LIMIT 5
    ''')
    # Сохраняем очередное вычисленное значение в словарь статистики
    stats['recent_users'] = cur.fetchall()
    # Возвращаем собранный словарь со статистикой
    return stats




# Middleware для проверки аутентификации
# Подключаем функцию, которая будет выполняться перед каждым HTTP-запросом
@app.before_request
# Объявляем функцию check_auth, в которой описана отдельная часть логики приложения
def check_auth():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    if 'user_id' not in session:
        # Пробуем прочитать токен аутентификации из cookies браузера
        token = request.cookies.get('auth_token')
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if token:
            # Проверяем, действителен ли полученный токен, и узнаём ID пользователя
            user_id = validate_auth_token(token)
            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
            if user_id:
                # Получаем полные данные пользователя по его идентификатору
                user = get_user_by_id(user_id)
                # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                if user:
                    # Сохраняем ID пользователя в сессию, чтобы считать его авторизованным
                    session['user_id'] = user[0]
                    # Сохраняем имя пользователя в сессию для удобного вывода в шаблонах
                    session['user_name'] = user[1]

# Рендерим стартовую страницу с пагинацией
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/')
# Объявляем функцию main, в которой описана отдельная часть логики приложения
def main():
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Читаем номер страницы из параметров URL, если он был передан
        page = request.args.get('page', 1, type=int)
        # Определяем, сколько записей нужно показывать на одной странице
        per_page = 5  # Количество постов на странице
        # Подсчет общего количества постов
        cur.execute('SELECT COUNT(*) FROM posts')
        # Забираем числовой результат подсчёта из первой колонки ответа базы
        total_posts = cur.fetchone()[0]
        # Используем кэшированные данные
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        posts = get_cached_posts(page, per_page)
        # Сразу выполняем запрос и получаем всех пользователей для передачи в шаблон
        users = cur.execute('SELECT * FROM users').fetchall()
        # Подготавливаем переменную имени пользователя со значением по умолчанию
        user_name = None
        # Проверяем, авторизован ли пользователь в текущей сессии
        if 'user_id' in session:
            # Берём имя авторизованного пользователя из сессии
            user_name = session['user_name']    
        # Расчет общего количества страниц
        # Вычисляем общее количество страниц для пагинации
        total_pages = (total_posts + per_page - 1) // per_page    
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('main.html', 
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             posts=posts, 
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             users=users, 
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             user_name=user_name,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             current_page=page,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             total_pages=total_pages,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             per_page=per_page)
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка на главной странице: {e}')
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        raise

# API для получения постов с пагинацией (JSON)
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/api/posts')
# Объявляем функцию api_posts, в которой описана отдельная часть логики приложения
def api_posts():
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Читаем номер страницы из параметров URL, если он был передан
        page = request.args.get('page', 1, type=int)
        # Определяем, сколько записей нужно показывать на одной странице
        per_page = request.args.get('per_page', 5, type=int)
        # Используем кэшированные данные
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        posts = get_cached_posts(page, per_page)    
        # Преобразуем в словарь
        # Создаём пустой список, в который будем собирать данные для JSON-ответа
        posts_list = []
        # Перебираем найденные посты, чтобы преобразовать их в удобный формат
        for post in posts:
            # Добавляем в список словарь с данными текущего элемента
            posts_list.append({
                # Записываем очередное поле в формируемый словарь ответа
                'id': post[0],
                # Записываем очередное поле в формируемый словарь ответа
                'title': post[1],
                # Записываем очередное поле в формируемый словарь ответа
                'content': post[2][:200] + '...' if len(post[2]) > 200 else post[2],
                # Записываем очередное поле в формируемый словарь ответа
                'user_id': post[3],
                # Записываем очередное поле в формируемый словарь ответа
                'category_id': post[4],
                # Записываем очередное поле в формируемый словарь ответа
                'created_at': post[5],
                # Записываем очередное поле в формируемый словарь ответа
                'author': post[6],
                # Записываем очередное поле в формируемый словарь ответа
                'category': post[7] if post[7] else 'Без категории'
            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
            })
        # Получаем общее количество постов
        cur.execute('SELECT COUNT(*) FROM posts')
        # Забираем числовой результат подсчёта из первой колонки ответа базы
        total = cur.fetchone()[0]
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({
            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
            'posts': posts_list,
            # Записываем очередное поле в формируемый словарь ответа
            'page': page,
            # Записываем очередное поле в формируемый словарь ответа
            'per_page': per_page,
            # Записываем очередное поле в формируемый словарь ответа
            'total': total,
            # Записываем очередное поле в формируемый словарь ответа
            'total_pages': (total + per_page - 1) // per_page
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        })
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в API постов: {e}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({'error': 'Внутренняя ошибка сервера'}), 500

# Регистрация пользователя
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/register/', methods=['GET', 'POST'])
# Объявляем функцию register, в которой описана отдельная часть логики приложения
def register():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    if request.method == 'POST':
        # Получаем значение из формы или параметров запроса, которое прислал пользователь
        name = request.form.get('name')
        # Получаем значение из формы или параметров запроса, которое прислал пользователь
        email = request.form.get('email')
        # Получаем значение из формы или параметров запроса, которое прислал пользователь
        password = request.form.get('password')
        # Логируем попытку регистрации
        # Записываем информационное сообщение в лог
        app.logger.info(f'Попытка регистрации: {email}')        
        # Проверяем, существует ли пользователь с указанным email
        user = get_user_by_email(email)        
        # Проверяем, найден ли пользователь в базе
        if user is None:
            # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
            try:
                # Создаём нового пользователя и получаем его ID
                user_id = add_user(name, email, password)
                # Записываем информационное сообщение в лог
                app.logger.info(f'Пользователь зарегистрирован: {email} (ID: {user_id})')
                
                # Пытаемся отправить пользователю приветственное письмо после регистрации
                email_sent = send_welcome_email(email, name)            
                # Логируем действие
                # Проверяем, успешно ли выполнилась предыдущая операция
                if email_sent:
                    # Сохраняем событие в таблицу уведомлений для истории действий
                    log_notification(user_id, 'welcome_email_sent', 
                                   # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                   f'Приветственное письмо отправлено на {email}')
                # Переходим к альтернативной ветке логики, если условие выше не выполнилось
                else:
                    # Сохраняем событие в таблицу уведомлений для истории действий
                    log_notification(user_id, 'welcome_email_failed', 
                                   # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                   f'Не удалось отправить письмо на {email}')           
                # Перенаправляем пользователя на другой URL
                return redirect('/login/')
            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
            except Exception as e:
                # Записываем сообщение об ошибке в лог
                app.logger.error(f'Ошибка при регистрации: {e}')
                # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
                return render_template('register.html', 
                                     # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                     error='Ошибка при регистрации. Попробуйте позже.')
        # Переходим к альтернативной ветке логики, если условие выше не выполнилось
        else:
            # Записываем предупреждение в лог
            app.logger.warning(f'Попытка повторной регистрации: {email}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('register.html', 
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 error='Пользователь с таким email уже существует.')  
    # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
    return render_template('register.html')

# Процесс входа
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/login/', methods=['GET', 'POST'])
# Объявляем функцию login, в которой описана отдельная часть логики приложения
def login():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    if request.method == 'POST':
        # Получаем значение из формы или параметров запроса, которое прислал пользователь
        email = request.form.get('email')
        # Получаем значение из формы или параметров запроса, которое прислал пользователь
        password = request.form.get('password')
        # Получаем значение из формы или параметров запроса, которое прислал пользователь
        remember = request.form.get('remember')        
        # Проверяем, существует ли пользователь с указанным email
        user = get_user_by_email(email)        
        # Проверяем, найден ли пользователь в базе
        if user is None:
            # Записываем предупреждение в лог
            app.logger.warning(f'Попытка входа с несуществующим email: {email}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('login.html', message="Нет такой почты")        
        # Сравниваем введённый пароль с паролем пользователя из базы
        if user[3] == password:
            # Записываем информационное сообщение в лог
            app.logger.info(f'Вход выполнен: {email}')
            # Сохраняем в сессию
            # Сохраняем ID пользователя в сессию, чтобы считать его авторизованным
            session['user_id'] = user[0]
            # Сохраняем имя пользователя в сессию для удобного вывода в шаблонах
            session['user_name'] = user[1]            
            # Обновляем время последнего входа
            # Обновляем время последнего входа пользователя
            update_last_login(user[0])            
            # Если "Запомнить меня", создаем токен
            # Проверяем, выбрал ли пользователь опцию длительного входа
            if remember:
                # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                token = create_auth_token(user[0], remember=True)
                # Создаём объект ответа с перенаправлением, чтобы затем можно было добавить cookie
                response = redirect(f'/user/{user[0]}')
                # Записываем cookie в ответ браузеру для хранения токена или его удаления
                response.set_cookie('auth_token', token, max_age=30*24*60*60)
            # Переходим к альтернативной ветке логики, если условие выше не выполнилось
            else:
                # Создаём объект ответа с перенаправлением, чтобы затем можно было добавить cookie
                response = redirect(f'/user/{user[0]}')            
            # Логируем вход
            # Сохраняем событие в таблицу уведомлений для истории действий
            log_notification(user[0], 'login', 'Пользователь вошел в систему')
            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
            return response
        # Переходим к альтернативной ветке логики, если условие выше не выполнилось
        else:
            # Записываем предупреждение в лог
            app.logger.warning(f'Неверный пароль для: {email}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('login.html', message="Пароль неверный")    
    # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
    return render_template('login.html')

# Выход из системы
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/logout')
# Объявляем функцию logout, в которой описана отдельная часть логики приложения
def logout():
    # Пробуем прочитать токен аутентификации из cookies браузера
    token = request.cookies.get('auth_token')
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    if token:
        # Удаляем токен из базы, чтобы он больше не работал
        delete_auth_token(token)    
    # Пытаемся взять ID пользователя из текущей сессии браузера
    user_id = session.get('user_id')
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    if user_id:
        # Сохраняем событие в таблицу уведомлений для истории действий
        log_notification(user_id, 'logout', 'Пользователь вышел из системы')
    
    # Полностью очищаем данные текущей пользовательской сессии
    session.clear()    
    # Создаём объект ответа с перенаправлением, чтобы затем можно было добавить cookie
    response = redirect('/')
    # Записываем cookie в ответ браузеру для хранения токена или его удаления
    response.set_cookie('auth_token', '', expires=0)    
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return response

# Страница пользователя
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/user/<int:user_id>')
# Объявляем функцию user_page, в которой описана отдельная часть логики приложения
def user_page(user_id):
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Получаем полные данные пользователя по его идентификатору
        user = get_user_by_id(user_id)
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if not user:
            # Записываем предупреждение в лог
            app.logger.warning(f'Попытка доступа к несуществующему пользователю: {user_id}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('404.html'), 404
            
        # Получаем список постов по заданному условию
        posts = get_posts_by_user(user_id)
        # Получаем список уведомлений конкретного пользователя
        notifications = get_notifications_by_user(user_id)    
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('user_page.html', user=user, posts=posts, notifications=notifications)
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка на странице пользователя {user_id}: {e}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/add_post', methods=['GET', 'POST'])
# Объявляем функцию add_post, в которой описана отдельная часть логики приложения
def add_post():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    if request.method == 'POST':
        # Получаем значение из формы или параметров запроса, которое прислал пользователь
        title = request.form.get('title')
        # Получаем значение из формы или параметров запроса, которое прислал пользователь
        content = request.form.get('content')
        # Получаем значение из формы или параметров запроса, которое прислал пользователь
        category_id = request.form.get('category')        
        # Проверяем, авторизован ли пользователь в текущей сессии
        if 'user_id' in session:
            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
            user_id = session['user_id']
        # Переходим к альтернативной ветке логики, если условие выше не выполнилось
        else:
            # Перенаправляем пользователя на другой URL
            return redirect('/login/')    
        # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
        try:
            # Создаём новый пост и сохраняем его в базе данных
            add_new_post(title, content, user_id, category_id)
            # Получаем название категории для лога
            cur.execute('SELECT name FROM categories WHERE id = ?', [category_id])
            # Получаем одну запись с названием категории из базы
            category_name = cur.fetchone()
            # Берём текст названия категории или подставляем запасное значение
            category_name = category_name[0] if category_name else 'Неизвестно'
            
            # Сохраняем событие в таблицу уведомлений для истории действий
            log_notification(user_id, 'new_post', 
                            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                            f'Создан пост "{title}" в категории "{category_name}"')
            # Записываем информационное сообщение в лог
            app.logger.info(f'Создан новый пост: {title} пользователем {user_id}')
            # Перенаправляем пользователя на другой URL
            return redirect('/')
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        except Exception as e:
            # Записываем сообщение об ошибке в лог
            app.logger.error(f'Ошибка при создании поста: {e}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('new_post.html', 
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 categories=get_all_categories(),
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 error='Ошибка при создании поста. Попробуйте позже.')
    # При GET-запросе передаем категории в шаблон
    # Получаем список всех категорий для формы или шаблона
    categories = get_all_categories()
    # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
    return render_template('new_post.html', categories=categories)

# Маршрут для поиска 
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/search')
# Объявляем функцию search, в которой описана отдельная часть логики приложения
def search():
    # Подготавливаем текст запроса, который позже будет собран по частям
    query = request.args.get('q', '')    
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    if query:
        # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
        try:
            # Получаем список постов по заданному условию
            posts = search_posts(query)
            # Записываем информационное сообщение в лог
            app.logger.info(f'Выполнен поиск: {query}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('main.html', 
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 posts=posts, 
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 users=get_all_users(),
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 user_name=session.get('user_name'),
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 search_query=query)
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        except Exception as e:
            # Записываем сообщение об ошибке в лог
            app.logger.error(f'Ошибка при поиске: {e}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('main.html', 
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 posts=[], 
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 users=get_all_users(),
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 user_name=session.get('user_name'),
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 search_query=query,
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 error='Ошибка при поиске')
    # Перенаправляем пользователя на другой URL
    return redirect('/')

# Маршрут для отображения постов по категории 
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/category/<int:category_id>')
# Объявляем функцию category_posts, в которой описана отдельная часть логики приложения
def category_posts(category_id):
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Получаем список постов по заданному условию
        posts = get_posts_by_category(category_id)    
        # Получаем информацию о категории
        cur.execute('SELECT * FROM categories WHERE id = ?', [category_id])
        # Получаем одну запись с информацией о категории
        category = cur.fetchone()    
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if not category:
            # Записываем предупреждение в лог
            app.logger.warning(f'Категория не найдена: {category_id}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('404.html'), 404    
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('category.html', 
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             posts=posts, 
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             category=category,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             user_name=session.get('user_name'))
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка при загрузке категории {category_id}: {e}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500

# Тестовый маршрут для генерации 500 ошибки
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/test_500')
# Объявляем функцию test_500, в которой описана отдельная часть логики приложения
def test_500():
    # Искусственно вызываем ошибку
    # Специально выбрасываем исключение для проверки обработки ошибок
    raise Exception("Это тестовая ошибка 500!")

# Тестовый маршрут для дебага
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/debug_test')
# Объявляем функцию debug_test, в которой описана отдельная часть логики приложения
def debug_test():
    # Это вызовет ошибку деления на ноль
    # Намеренно вызываем ошибку деления на ноль для тестирования отладчика
    result = 10 / 0
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return str(result)

# Обработка ошибки 404
# Регистрируем обработчик ошибки, чтобы красиво отдать страницу ошибки пользователю
@app.errorhandler(404)
# Объявляем функцию page_not_found, в которой описана отдельная часть логики приложения
def page_not_found(e):
    # Записываем сообщение об ошибке в лог
    app.logger.error(f'404 ошибка: {e}')
    # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
    return render_template('404.html'), 404

# Обработка ошибки 500
# Регистрируем обработчик ошибки, чтобы красиво отдать страницу ошибки пользователю
@app.errorhandler(500)
# Объявляем функцию internal_server_error, в которой описана отдельная часть логики приложения
def internal_server_error(e):
    # Записываем сообщение об ошибке в лог
    app.logger.error(f'500 ошибка: {e}')
    # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
    return render_template('500.html'), 500

# Регистрируем обработчик ошибки, чтобы красиво отдать страницу ошибки пользователю
@app.errorhandler(403)
# Объявляем функцию forbidden_error, в которой описана отдельная часть логики приложения
def forbidden_error(e):
    # Записываем сообщение об ошибке в лог
    app.logger.error(f'403 ошибка: {e}')
    # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
    return render_template('403.html'), 403

# Обработка всех исключений
# Регистрируем обработчик ошибки, чтобы красиво отдать страницу ошибки пользователю
@app.errorhandler(Exception)
# Объявляем функцию handle_all_errors, в которой описана отдельная часть логики приложения
def handle_all_errors(e):
    # В режиме отладки показываем подробную информацию
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    if app.debug:
        # Получаем полный текст трассировки текущей ошибки
        error_traceback = traceback.format_exc()
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('debug_error.html',
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             error_type=type(e).__name__,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             error_message=str(e),
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             error_traceback=error_traceback), 500
    # Переходим к альтернативной ветке логики, если условие выше не выполнилось
    else:
        # Логируем ошибку
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Необработанная ошибка: {e}\n{traceback.format_exc()}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/admin')
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/admin/')
# Подключаем проверку прав администратора перед выполнением функции
@admin_required
# Объявляем функцию admin_dashboard, в которой описана отдельная часть логики приложения
def admin_dashboard():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Главная страница админ-панели с расширенной статистикой"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Получаем расширенную статистику
        # Собираем расширенную статистику для главной страницы админ-панели
        stats = get_extended_stats()
        # Последние 5 действий
        cur.execute('''
            SELECT notifications.*, users.name 
            FROM notifications 
            JOIN users ON notifications.user_id = users.id 
            ORDER BY created_at DESC 
            LIMIT 5
        ''')
        # Получаем список последних действий после выполненного запроса
        recent_actions = cur.fetchall()
        # Записываем информационное сообщение в лог
        app.logger.info(f'Админ-панель открыта пользователем {session.get("user_id")}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('admin_dashboard.html',
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             stats=stats,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             recent_actions=recent_actions,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             user_name=session.get('user_name'))
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в админ-панели: {e}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500
    
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/admin/users')
# Подключаем проверку прав администратора перед выполнением функции
@admin_required
# Объявляем функцию admin_users, в которой описана отдельная часть логики приложения
def admin_users():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Страница управления пользователями"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Читаем номер страницы из параметров URL, если он был передан
        page = request.args.get('page', 1, type=int)
        # Определяем, сколько записей нужно показывать на одной странице
        per_page = 10
        # Вычисляем смещение для пагинации, чтобы получить нужную страницу записей
        offset = (page - 1) * per_page
        # Получаем пользователей с пагинацией
        cur.execute('''
            SELECT id, name, email, role, last_login 
            FROM users 
            ORDER BY id DESC 
            LIMIT ? OFFSET ?
        ''', [per_page, offset])
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        users = cur.fetchall()
        # Считаем общее количество
        cur.execute("SELECT COUNT(*) FROM users")
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        total_users = cur.fetchone()[0]
        
        # Вычисляем общее количество страниц для пагинации
        total_pages = (total_users + per_page - 1) // per_page
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('admin_users.html',
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             users=users,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             current_page=page,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             total_pages=total_pages,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             user_name=session.get('user_name'))
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в управлении пользователями: {e}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/admin/posts')
# Подключаем проверку прав администратора перед выполнением функции
@admin_required
# Объявляем функцию admin_posts, в которой описана отдельная часть логики приложения
def admin_posts():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Страница управления постами"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Читаем номер страницы из параметров URL, если он был передан
        page = request.args.get('page', 1, type=int)
        # Определяем, сколько записей нужно показывать на одной странице
        per_page = 10
        # Вычисляем смещение для пагинации, чтобы получить нужную страницу записей
        offset = (page - 1) * per_page
        # Получаем посты с информацией об авторах и категориях
        cur.execute('''
            SELECT posts.*, users.name as author_name, categories.name as category_name
            FROM posts 
            LEFT JOIN users ON posts.user_id = users.id
            LEFT JOIN categories ON posts.category_id = categories.id
            ORDER BY posts.created_at DESC 
            LIMIT ? OFFSET ?
        ''', [per_page, offset])
        # Получаем все найденные строки результата из базы данных
        posts = cur.fetchall()
        # Считаем общее количество
        cur.execute("SELECT COUNT(*) FROM posts")
        # Забираем числовой результат подсчёта из первой колонки ответа базы
        total_posts = cur.fetchone()[0]
        # Вычисляем общее количество страниц для пагинации
        total_pages = (total_posts + per_page - 1) // per_page
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('admin_posts.html',
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             posts=posts,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             current_page=page,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             total_pages=total_pages,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             user_name=session.get('user_name'))
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в управлении постами: {e}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/admin/post/delete/<int:post_id>')
# Подключаем проверку прав администратора перед выполнением функции
@admin_required
# Объявляем функцию admin_delete_post, в которой описана отдельная часть логики приложения
def admin_delete_post(post_id):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Удаление поста администратором"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Получаем информацию о посте перед удалением
        cur.execute("SELECT title, user_id FROM posts WHERE id = ?", [post_id])
        # Получаем одну запись поста из базы данных
        post = cur.fetchone()
        # Проверяем, найдена ли нужная запись перед дальнейшей работой с ней
        if not post:
            # Записываем предупреждение в лог
            app.logger.warning(f'Попытка удаления несуществующего поста {post_id}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('404.html'), 404
        # Удаляем пост
        cur.execute("DELETE FROM posts WHERE id = ?", [post_id])
        # Сохраняем все накопленные изменения в базе данных
        conn.commit()
        # Логируем действие
        # Сохраняем событие в таблицу уведомлений для истории действий
        log_notification(session['user_id'], 'admin_post_delete',
                        f'Администратор удалил пост "{post[0]}" (ID: {post_id}) автора {post[1]}')
        # Записываем информационное сообщение в лог
        app.logger.info(f'Администратор {session["user_id"]} удалил пост {post_id}')
        # Перенаправляем пользователя на другой URL
        return redirect('/admin/posts')
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка при удалении поста {post_id}: {e}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/admin/user/delete/<int:user_id>')
# Подключаем проверку прав администратора перед выполнением функции
@admin_required
# Объявляем функцию admin_delete_user, в которой описана отдельная часть логики приложения
def admin_delete_user(user_id):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Удаление пользователя администратором"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Не позволяем удалить самого себя
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if user_id == session['user_id']:
            # Записываем предупреждение в лог
            app.logger.warning(f'Попытка самоудаления администратором {user_id}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('error.html',
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 error_code=400,
                                 # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                 error_message="Нельзя удалить самого себя"), 400
        # Получаем информацию о пользователе
        cur.execute("SELECT name, email FROM users WHERE id = ?", [user_id])
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        user = cur.fetchone()
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if not user:
            # Записываем предупреждение в лог
            app.logger.warning(f'Попытка удаления несуществующего пользователя {user_id}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('404.html'), 404
        # Удаляем пользователя (каскадно удалятся его посты и уведомления)
        cur.execute("DELETE FROM users WHERE id = ?", [user_id])
        # Сохраняем все накопленные изменения в базе данных
        conn.commit()
        # Логируем действие
        # Сохраняем событие в таблицу уведомлений для истории действий
        log_notification(session['user_id'], 'admin_user_delete',
                        f'Администратор удалил пользователя "{user[0]}" ({user[1]}, ID: {user_id})')
        # Записываем информационное сообщение в лог
        app.logger.info(f'Администратор {session["user_id"]} удалил пользователя {user_id}')
        # Перенаправляем пользователя на другой URL
        return redirect('/admin/users')
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка при удалении пользователя {user_id}: {e}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500


# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/admin/post/edit/<int:post_id>', methods=['GET', 'POST'])
# Подключаем проверку прав администратора перед выполнением функции
@admin_required
# Объявляем функцию admin_edit_post, в которой описана отдельная часть логики приложения
def admin_edit_post(post_id):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Редактирование поста администратором"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Получаем данные поста
        cur.execute('''
            SELECT posts.*, categories.name as category_name
            FROM posts 
            LEFT JOIN categories ON posts.category_id = categories.id
            WHERE posts.id = ?
        ''', [post_id])
        # Получаем одну запись поста из базы данных
        post = cur.fetchone() 
        # Проверяем, найдена ли нужная запись перед дальнейшей работой с ней
        if not post:
            # Записываем предупреждение в лог
            app.logger.warning(f'Попытка редактирования несуществующего поста {post_id}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('404.html'), 404
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if request.method == 'POST':
            # Получаем данные из формы
            # Получаем значение из формы или параметров запроса, которое прислал пользователь
            title = request.form.get('title')
            # Получаем значение из формы или параметров запроса, которое прислал пользователь
            content = request.form.get('content')
            # Получаем значение из формы или параметров запроса, которое прислал пользователь
            category_id = request.form.get('category')
            # Обновляем пост
            # Вызываем функцию обновления поста в базе данных
            update_post(post_id, title, content, category_id)
            # Логируем действие
            # Сохраняем событие в таблицу уведомлений для истории действий
            log_notification(session['user_id'], 'admin_post_edit',
                           f'Администратор отредактировал пост "{title}" (ID: {post_id})')
            # Записываем информационное сообщение в лог
            app.logger.info(f'Администратор {session["user_id"]} отредактировал пост {post_id}')
            # Перенаправляем пользователя на другой URL
            return redirect('/admin/posts')
        # Для GET-запроса показываем форму
        # Получаем список всех категорий для формы или шаблона
        categories = get_all_categories()
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('admin_edit_post.html',
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             post=post,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             categories=categories,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             user_name=session.get('user_name'))
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка при редактировании поста {post_id}: {e}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/admin/user/edit/<int:user_id>', methods=['GET', 'POST'])
# Подключаем проверку прав администратора перед выполнением функции
@admin_required
# Объявляем функцию admin_edit_user, в которой описана отдельная часть логики приложения
def admin_edit_user(user_id):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Редактирование пользователя администратором"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Получаем данные пользователя
        # Получаем полные данные пользователя по его идентификатору
        user = get_user_by_id(user_id)
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if not user:
            # Записываем предупреждение в лог
            app.logger.warning(f'Попытка редактирования несуществующего пользователя {user_id}')
            # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
            return render_template('404.html'), 404
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if request.method == 'POST':
            # Получаем данные из формы
            # Получаем значение из формы или параметров запроса, которое прислал пользователь
            name = request.form.get('name')
            # Получаем значение из формы или параметров запроса, которое прислал пользователь
            email = request.form.get('email')
            # Получаем значение из формы или параметров запроса, которое прислал пользователь
            role = request.form.get('role')
            # Проверяем email на уникальность (если изменился)
            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
            if email != user[2]:
                # Проверяем, не занят ли новый email другим пользователем
                existing_user = get_user_by_email(email)
                # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                if existing_user and existing_user[0] != user_id:
                    # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
                    return render_template('admin_edit_user.html',
                                         # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                         user=user,
                                         # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                         error='Пользователь с таким email уже существует',
                                         # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                                         user_name=session.get('user_name'))
            # Обновляем пользователя
            # Вызываем функцию обновления данных пользователя
            update_user(user_id, name, email, role)
            # Логируем действие
            # Сохраняем событие в таблицу уведомлений для истории действий
            log_notification(session['user_id'], 'admin_user_edit',
                           f'Администратор отредактировал пользователя "{name}" (ID: {user_id})')
            # Записываем информационное сообщение в лог
            app.logger.info(f'Администратор {session["user_id"]} отредактировал пользователя {user_id}')
            # Перенаправляем пользователя на другой URL
            return redirect('/admin/users')
        # Для GET-запроса показываем форму
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('admin_edit_user.html',
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             user=user,
                             # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                             user_name=session.get('user_name'))
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка при редактировании пользователя {user_id}: {e}')
        # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
        return render_template('500.html'), 500


# Объявляем функцию api_auth_required, в которой описана отдельная часть логики приложения
def api_auth_required(f):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Декоратор для проверки аутентификации в API"""
    # Сохраняем имя и метаданные исходной функции при использовании декоратора
    @wraps(f)
    # Объявляем функцию decorated_function, в которой описана отдельная часть логики приложения
    def decorated_function(*args, **kwargs):
        # Читаем заголовок Authorization из входящего API-запроса
        auth_header = request.headers.get('Authorization')
        # Проверяем, передал ли клиент заголовок авторизации
        if not auth_header:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'error': 'Требуется аутентификация'}), 401        
        # Проверяем, передал ли клиент заголовок авторизации
        if not auth_header.startswith('Bearer '):
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'error': 'Неверный формат токена'}), 401        
        # Отрезаем префикс Bearer и оставляем только сам токен
        token = auth_header[7:]
        # Проверяем, действителен ли полученный токен, и узнаём ID пользователя
        user_id = validate_auth_token(token)        
        # Проверяем, найден ли пользователь перед дальнейшими действиями
        if not user_id:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'error': 'Недействительный токен'}), 401        
        # Сохраняем ID текущего пользователя в объекте g на время обработки запроса
        g.current_user_id = user_id
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        return f(*args, **kwargs)    
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return decorated_function

# Объявляем функцию api_admin_required, в которой описана отдельная часть логики приложения
def api_admin_required(f):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Декоратор для проверки прав администратора в API"""
    # Сохраняем имя и метаданные исходной функции при использовании декоратора
    @wraps(f)
    # Объявляем функцию decorated_function, в которой описана отдельная часть логики приложения
    def decorated_function(*args, **kwargs):
        # Проверяем, был ли пользователь уже аутентифицирован раньше в этом запросе
        if not hasattr(g, 'current_user_id'):
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'error': 'Требуется аутентификация'}), 401        
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if not is_admin(g.current_user_id):
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'error': 'Недостаточно прав'}), 403        
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        return f(*args, **kwargs)    
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    return decorated_function
    
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/api/v1/posts', methods=['GET'])
# Объявляем функцию api_v1_posts, в которой описана отдельная часть логики приложения
def api_v1_posts():
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Читаем номер страницы из параметров URL, если он был передан
        page = request.args.get('page', 1, type=int)
        # Определяем, сколько записей нужно показывать на одной странице
        per_page = request.args.get('per_page', 10, type=int)
        # Считываем дополнительный параметр фильтрации или сортировки из URL
        category_id = request.args.get('category_id', type=int)
        # Считываем дополнительный параметр фильтрации или сортировки из URL
        sort_by = request.args.get('sort_by', 'created_at')
        # Считываем дополнительный параметр фильтрации или сортировки из URL
        order = request.args.get('order', 'desc')
        # Считываем дополнительный параметр фильтрации или сортировки из URL
        search_query = request.args.get('q')  # параметр поиска
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        posts = get_cached_posts(page, per_page, category_id, sort_by, order, search_query)
        # Создаём пустой список, в который будем собирать данные для JSON-ответа
        posts_list = []
        # Перебираем найденные посты, чтобы преобразовать их в удобный формат
        for post in posts:
            # Добавляем в список словарь с данными текущего элемента
            posts_list.append({
                # Записываем очередное поле в формируемый словарь ответа
                'id': post[0],
                # Записываем очередное поле в формируемый словарь ответа
                'title': post[1],
                # Записываем очередное поле в формируемый словарь ответа
                'content': post[2],
                # Записываем очередное поле в формируемый словарь ответа
                'author_id': post[3],
                # Записываем очередное поле в формируемый словарь ответа
                'author_name': post[6],
                # Записываем очередное поле в формируемый словарь ответа
                'category_id': post[4],
                # Записываем очередное поле в формируемый словарь ответа
                'category_name': post[7] if post[7] else 'Без категории',
                # Записываем очередное поле в формируемый словарь ответа
                'created_at': post[5],
                # Записываем очередное поле в формируемый словарь ответа
                'excerpt': post[2][:150] + '...' if len(post[2]) > 150 else post[2]
            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
            })
        cur.execute('SELECT COUNT(*) FROM posts')
        # Забираем числовой результат подсчёта из первой колонки ответа базы
        total = cur.fetchone()[0]
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({
            # Записываем очередное поле в формируемый словарь ответа
            'success': True,
            # Записываем очередное поле в формируемый словарь ответа
            'data': posts_list,
            # Записываем очередное поле в формируемый словарь ответа
            'pagination': {
                # Записываем очередное поле в формируемый словарь ответа
                'page': page,
                # Записываем очередное поле в формируемый словарь ответа
                'per_page': per_page,
                # Записываем очередное поле в формируемый словарь ответа
                'total': total,
                # Записываем очередное поле в формируемый словарь ответа
                'total_pages': (total + per_page - 1) // per_page
            },
            # Записываем очередное поле в формируемый словарь ответа
            'filters': {
                # Записываем очередное поле в формируемый словарь ответа
                'category_id': category_id,
                # Записываем очередное поле в формируемый словарь ответа
                'sort_by': sort_by,
                # Записываем очередное поле в формируемый словарь ответа
                'order': order,
                # Записываем очередное поле в формируемый словарь ответа
                'search': search_query
            }
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        })
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в API v1/posts: {e}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/api/v1/categories', methods=['GET'])
# Объявляем функцию api_v1_categories, в которой описана отдельная часть логики приложения
def api_v1_categories():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """API для получения списка категорий"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        cur.execute('SELECT * FROM categories ORDER BY name')
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        categories = cur.fetchall()
        
        # Создаём пустой список, в который будем собирать данные для JSON-ответа
        categories_list = []
        # Перебираем категории, чтобы подготовить их для JSON-ответа
        for cat in categories:
            # Добавляем в список словарь с данными текущего элемента
            categories_list.append({
                # Записываем очередное поле в формируемый словарь ответа
                'id': cat[0],
                # Записываем очередное поле в формируемый словарь ответа
                'name': cat[1],
                # Записываем очередное поле в формируемый словарь ответа
                'description': cat[2]
            # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
            })
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({
            # Записываем очередное поле в формируемый словарь ответа
            'success': True,
            # Записываем очередное поле в формируемый словарь ответа
            'data': categories_list
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        })
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в API v1/categories: {e}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500
    
# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/api/v1/posts/<int:post_id>', methods=['GET'])
# Объявляем функцию api_v1_get_post, в которой описана отдельная часть логики приложения
def api_v1_get_post(post_id):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """API для получения конкретного поста"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        cur.execute('''
            SELECT posts.*, users.name, categories.name as category_name
            FROM posts 
            JOIN users ON posts.user_id = users.id
            LEFT JOIN categories ON posts.category_id = categories.id
            WHERE posts.id = ?
        ''', [post_id])
        # Получаем одну запись поста из базы данных
        post = cur.fetchone()
        # Проверяем, найдена ли нужная запись перед дальнейшей работой с ней
        if not post:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Пост не найден'}), 404
        # Собираем словарь с данными одного конкретного поста
        post_data = {
            # Записываем очередное поле в формируемый словарь ответа
            'id': post[0],
            # Записываем очередное поле в формируемый словарь ответа
            'title': post[1],
            # Записываем очередное поле в формируемый словарь ответа
            'content': post[2],
            # Записываем очередное поле в формируемый словарь ответа
            'author_id': post[3],
            # Записываем очередное поле в формируемый словарь ответа
            'author_name': post[6],
            # Записываем очередное поле в формируемый словарь ответа
            'category_id': post[4],
            # Записываем очередное поле в формируемый словарь ответа
            'category_name': post[7] if post[7] else 'Без категории',
            # Записываем очередное поле в формируемый словарь ответа
            'created_at': post[5]
        }
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({'success': True, 'data': post_data})
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в API v1/posts/{post_id}: {e}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/api/v1/login', methods=['POST'])
# Объявляем функцию api_v1_login, в которой описана отдельная часть логики приложения
def api_v1_login():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """API для входа и получения токена"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Получаем JSON-тело запроса и превращаем его в словарь Python
        data = request.get_json()
        # Проверяем, передал ли клиент данные в теле запроса
        if not data:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Нет данных'}), 400
        # Извлекаем нужное поле из JSON-данных запроса
        email = data.get('email')
        # Извлекаем нужное поле из JSON-данных запроса
        password = data.get('password')
        # Проверяем, что обязательные поля для входа заполнены
        if not email or not password:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Email и пароль обязательны'}), 400
        # Проверяем, существует ли пользователь с указанным email
        user = get_user_by_email(email)
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if not user:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Пользователь не найден'}), 404
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        if user[3] != password:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Неверный пароль'}), 401
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        token = create_auth_token(user[0], remember=True)
        # Обновляем время последнего входа пользователя
        update_last_login(user[0])
        # Сохраняем событие в таблицу уведомлений для истории действий
        log_notification(user[0], 'api_login', 'Пользователь вошел через API')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({
            # Записываем очередное поле в формируемый словарь ответа
            'success': True,
            # Записываем очередное поле в формируемый словарь ответа
            'data': {
                # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                'user': {
                    # Записываем очередное поле в формируемый словарь ответа
                    'id': user[0],
                    # Записываем очередное поле в формируемый словарь ответа
                    'name': user[1],
                    # Записываем очередное поле в формируемый словарь ответа
                    'email': user[2],
                    # Записываем очередное поле в формируемый словарь ответа
                    'role': user[5] if len(user) > 5 else 'user'
                },
                # Записываем очередное поле в формируемый словарь ответа
                'token': token,
                # Записываем очередное поле в формируемый словарь ответа
                'expires_in': 30 * 24 * 60 * 60
            }
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        })
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в API v1/login: {e}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/api/v1/posts', methods=['POST'])
# Подключаем обязательную проверку токена для API-метода
@api_auth_required
# Объявляем функцию api_v1_create_post, в которой описана отдельная часть логики приложения
def api_v1_create_post():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """API для создания нового поста"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        # Получаем JSON-тело запроса и превращаем его в словарь Python
        data = request.get_json()        
        # Проверяем, передал ли клиент данные в теле запроса
        if not data:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Нет данных'}), 400       
        # Извлекаем нужное поле из JSON-данных запроса
        title = data.get('title')
        # Извлекаем нужное поле из JSON-данных запроса
        content = data.get('content')
        # Извлекаем нужное поле из JSON-данных запроса
        category_id = data.get('category_id')        
        # Проверяем, что обязательные поля поста заполнены
        if not title or not content:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Заголовок и содержание обязательны'}), 400        
        # Проверяем, передана ли категория для фильтрации постов
        if category_id:
            cur.execute('SELECT id FROM categories WHERE id = ?', [category_id])
            # Проверяем, найден ли администратор в базе данных
            if not cur.fetchone():
                # Возвращаем клиенту JSON-ответ вместо HTML-страницы
                return jsonify({'success': False, 'error': 'Категория не найдена'}), 404        
        # Создаём новый пост и сохраняем его в базе данных
        add_new_post(title, content, g.current_user_id, category_id)        
        cur.execute('SELECT last_insert_rowid()')
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        post_id = cur.fetchone()[0]        
        # Сохраняем событие в таблицу уведомлений для истории действий
        log_notification(g.current_user_id, 'api_new_post', 
                        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                        f'Создан пост через API: "{title}"')        
        # Записываем информационное сообщение в лог
        app.logger.info(f'Создан новый пост через API: {post_id} пользователем {g.current_user_id}')        
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({
            # Записываем очередное поле в формируемый словарь ответа
            'success': True,
            # Записываем очередное поле в формируемый словарь ответа
            'data': {
                # Записываем очередное поле в формируемый словарь ответа
                'id': post_id,
                # Записываем очередное поле в формируемый словарь ответа
                'title': title,
                # Записываем очередное поле в формируемый словарь ответа
                'content': content,
                # Записываем очередное поле в формируемый словарь ответа
                'category_id': category_id,
                # Записываем очередное поле в формируемый словарь ответа
                'author_id': g.current_user_id
            },
            # Записываем очередное поле в формируемый словарь ответа
            'message': 'Пост успешно создан'
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        }), 201
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в API v1/posts (POST): {e}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/api/v1/posts/<int:post_id>', methods=['PUT'])
# Подключаем обязательную проверку токена для API-метода
@api_auth_required
# Объявляем функцию api_v1_update_post, в которой описана отдельная часть логики приложения
def api_v1_update_post(post_id):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """API для обновления поста"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        cur.execute('SELECT * FROM posts WHERE id = ?', [post_id])
        # Получаем одну запись поста из базы данных
        post = cur.fetchone()
        # Проверяем, найдена ли нужная запись перед дальнейшей работой с ней
        if not post:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Пост не найден'}), 404
        # Проверяем, является ли текущий пользователь автором выбранного поста
        is_author = post[3] == g.current_user_id
        # Проверяем, имеет ли текущий пользователь права администратора
        is_admin_user = is_admin(g.current_user_id)
        # Запрещаем изменение поста тем, у кого нет нужных прав
        if not (is_author or is_admin_user):
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Недостаточно прав'}), 403
        # Получаем JSON-тело запроса и превращаем его в словарь Python
        data = request.get_json()
        # Проверяем, передал ли клиент данные в теле запроса
        if not data:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Нет данных'}), 400
        # Извлекаем нужное поле из JSON-данных запроса
        title = data.get('title', post[1])
        # Извлекаем нужное поле из JSON-данных запроса
        content = data.get('content', post[2])
        # Извлекаем нужное поле из JSON-данных запроса
        category_id = data.get('category_id', post[4])
        # Проверяем, передана ли категория для фильтрации постов
        if category_id:
            cur.execute('SELECT id FROM categories WHERE id = ?', [category_id])
            # Проверяем, найден ли администратор в базе данных
            if not cur.fetchone():
                # Возвращаем клиенту JSON-ответ вместо HTML-страницы
                return jsonify({'success': False, 'error': 'Категория не найдена'}), 404
        # Вызываем функцию обновления поста в базе данных
        update_post(post_id, title, content, category_id)
        # Сохраняем событие в таблицу уведомлений для истории действий
        log_notification(g.current_user_id, 'api_update_post',
                        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                        f'Обновлен пост через API: "{title}" (ID: {post_id})')
        # Записываем информационное сообщение в лог
        app.logger.info(f'Обновлен пост через API: {post_id} пользователем {g.current_user_id}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({
            # Записываем очередное поле в формируемый словарь ответа
            'success': True,
            # Записываем очередное поле в формируемый словарь ответа
            'data': {
                # Записываем очередное поле в формируемый словарь ответа
                'id': post_id,
                # Записываем очередное поле в формируемый словарь ответа
                'title': title,
                # Записываем очередное поле в формируемый словарь ответа
                'content': content,
                # Записываем очередное поле в формируемый словарь ответа
                'category_id': category_id
            },
            # Записываем очередное поле в формируемый словарь ответа
            'message': 'Пост успешно обновлен'
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        })
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в API v1/posts/{post_id} (PUT): {e}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/api/v1/posts/<int:post_id>', methods=['DELETE'])
# Подключаем обязательную проверку прав администратора для API-метода
@api_admin_required
# Объявляем функцию api_v1_delete_post, в которой описана отдельная часть логики приложения
def api_v1_delete_post(post_id):
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """API для удаления поста (только для администраторов)"""
    # Начинаем блок, в котором возможные ошибки будут перехвачены и обработаны
    try:
        cur.execute('SELECT * FROM posts WHERE id = ?', [post_id])
        # Получаем одну запись поста из базы данных
        post = cur.fetchone()
        # Проверяем, найдена ли нужная запись перед дальнейшей работой с ней
        if not post:
            # Возвращаем клиенту JSON-ответ вместо HTML-страницы
            return jsonify({'success': False, 'error': 'Пост не найден'}), 404
        cur.execute('DELETE FROM posts WHERE id = ?', [post_id])
        # Сохраняем все накопленные изменения в базе данных
        conn.commit()
        # Сохраняем событие в таблицу уведомлений для истории действий
        log_notification(g.current_user_id, 'api_delete_post',
                        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
                        f'Удален пост через API (ID: {post_id})')
        # Записываем информационное сообщение в лог
        app.logger.info(f'Удален пост через API: {post_id} администратором {g.current_user_id}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({
            # Записываем очередное поле в формируемый словарь ответа
            'success': True,
            # Записываем очередное поле в формируемый словарь ответа
            'message': 'Пост успешно удален'
        # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
        })
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    except Exception as e:
        # Записываем сообщение об ошибке в лог
        app.logger.error(f'Ошибка в API v1/posts/{post_id} (DELETE): {e}')
        # Возвращаем клиенту JSON-ответ вместо HTML-страницы
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500

# Регистрируем маршрут Flask, чтобы связать URL с обработчиком ниже
@app.route('/api/docs')
# Объявляем функцию api_docs, в которой описана отдельная часть логики приложения
def api_docs():
    # Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
    """Страница с документацией API"""
    # Достаём имя пользователя из сессии, если оно там сохранено
    user_name = session.get('user_name') if 'user_id' in session else None
    # Отрисовываем HTML-шаблон и передаём в него подготовленные данные
    return render_template('api_docs.html', user_name=user_name)


# Выполняем очередной шаг логики программы, подготавливая данные или управляя работой приложения
app.run(debug=True)

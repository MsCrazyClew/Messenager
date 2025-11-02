import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # ⚠️ Обязательно для сессий!

DATABASE = 'media.db'


def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    # Создание таблицы users
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            avatar TEXT,
            age INTEGER NOT NULL
        )
    ''')

    # Исправлено: было "IF NOT EXITS" → теперь "IF NOT EXISTS"
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    conn.commit()
    conn.close()
    print("База данных инициализирована.")


init_db()


def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row  # Позволяет обращаться к столбцам по именам
    return conn


# Добавить сообщение в базу
def add_message(user_id, content):
    if not content.strip():
        print("Сообщение пустое!")
        return False
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO messages (user_id, content) VALUES (?, ?)
            ''', (user_id, content.strip()))
            conn.commit()
        print("Сообщение добавлено.")
        return True
    except Exception as e:
        print(f"Ошибка при добавлении сообщения: {e}")
        return False


# Получить все сообщения с именами пользователей, отсортированные по времени
def get_all_messages():  # Исправлено: было "het_all_messages"
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT u.first_name, u.last_name, u.avatar, m.content, m.timestamp
            FROM messages m
            JOIN users u ON m.user_id = u.id
            ORDER BY m.timestamp ASC
        ''')
        return cursor.fetchall()  # ⚠️ БЫЛО ЗАБЫТО! ДОБАВИЛИ!


@app.route('/chat', methods=['GET', 'POST'])
def chat():
    if 'user_id' not in session:
        flash('Вы должны войти, чтобы использовать чат.')
        return redirect(url_for('login'))

    if request.method == "POST":
        message = request.form.get('message', '').strip()
        if message:
            add_message(session['user_id'], message)
        return redirect(url_for('chat'))

    # Получаем все сообщения
    messages = get_all_messages()

    # Получаем данные текущего пользователя (имя для отображения в чате)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT first_name, last_name FROM users WHERE id = ?', (session['user_id'],))
    user = cursor.fetchone()  # Возвращает один словарь (Row), а не список!
    conn.close()

    if not user:
        flash('Профиль не найден.')
        return redirect(url_for('login'))

    return render_template('chat.html',
                           first_name=user['first_name'],
                           last_name=user['last_name'],
                           messages=messages)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']

        if not username or not password:
            flash('Введите имя и пароль!')
            return render_template('login.html')

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, password_hash, first_name, last_name FROM users WHERE username = ?',
                       (username,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['first_name'] = user['first_name']
            session['last_name'] = user['last_name']
            flash(f'Добро пожаловать, {user["first_name"]} {user["last_name"]}!')
            return redirect(url_for('profile'))
        else:
            flash('Неверное имя или пароль!')

    return render_template('login.html')


@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('profile'))
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        first_name = request.form['first_name'].strip()
        last_name = request.form['last_name'].strip()
        age_str = request.form['age'].strip()
        avatar = request.form.get('avatar', '')  # Необязательное поле

        if not all([username, password, first_name, last_name, age_str]):
            flash('Все поля обязательны!')
            return render_template('register.html')

        try:
            age = int(age_str)
            if age <= 0:
                flash('Возраст должен быть положительным числом!')
                return render_template('register.html')
        except ValueError:
            flash('Возраст должен быть числом!')
            return render_template('register.html')

        password_hash = generate_password_hash(password)

        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO users (username, password_hash, first_name, last_name, age, avatar)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (username, password_hash, first_name, last_name, age, avatar))
            conn.commit()
            conn.close()
            flash('Регистрация успешна! Теперь войдите.')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Пользователь с таким именем уже существует!')
            return render_template('register.html')

    return render_template('register.html')


@app.route('/profile')
def profile():
    if 'user_id' not in session:
        flash('Вы должны войти, чтобы просмотреть профиль.')
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT first_name, last_name, age, username, avatar FROM users WHERE id = ?', (session['user_id'],))
    user = cursor.fetchone()
    conn.close()

    if not user:
        flash('Профиль не найден.')
        return redirect(url_for('login'))

    return render_template('profile.html',
                           first_name=user['first_name'],
                           last_name=user['last_name'],
                           age=user['age'],
                           username=user['username'],
                           avatar=user['avatar'])


@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из аккаунта.')
    return redirect(url_for('login'))


# Запуск сервера (если запускаете напрямую через python app.py)
if __name__ == '__main__':
    app.run(debug=True)
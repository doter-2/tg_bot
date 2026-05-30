import os 
from dotenv import load_dotenv
import telebot
import requests
import psycopg2
from telebot import types

load_dotenv()
bot = telebot.TeleBot(os.getenv("TOKEN_KEY"))

conn = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    port=os.getenv("DB_PORT"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    sslmode=os.getenv("DB_SSLMODE"),
)
conn.autocommit = True
cursor = conn.cursor()

cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        telegram_id BIGINT UNIQUE,
        name VARCHAR(255),
        age INTEGER
    )
""")

user_data = {}

@bot.message_handler(commands=["start"])
def start(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(
        types.KeyboardButton("Регистрация"),
        types.KeyboardButton("Профиль"),
        types.KeyboardButton("Один факт"),
        types.KeyboardButton("10 фактов"),
        types.KeyboardButton("Удалить профиль"),
    )
    bot.send_message(message.chat.id, "Приветствую тебя путник!", reply_markup=markup)

@bot.message_handler(commands=["reg"])
def reg(message):
    bot.send_message(message.chat.id, "Напиши свой ник:")
    bot.register_next_step_handler(message, get_name)

def get_name(message):
    user_data[message.chat.id] = {"name": message.text}
    bot.send_message(message.chat.id, "Принято! А теперь возраст:")
    bot.register_next_step_handler(message, get_age)

def get_age(message):
    try:
        age = int(message.text)
    except ValueError:
        bot.send_message(message.chat.id, "Возраст цифрами пожалуйста!")
        bot.register_next_step_handler(message, get_age)
        return
    user_data[message.chat.id]["age"] = age
    name = user_data[message.chat.id]["name"]
    cursor.execute(
        "INSERT INTO users (telegram_id, name, age) VALUES (%s, %s, %s) ON CONFLICT (telegram_id) DO UPDATE SET name = EXCLUDED.name, age = EXCLUDED.age",
        (message.chat.id, name, age)
    )
    bot.send_message(message.chat.id, f"Готово! Ник: {name}, возраст: {age}")

@bot.message_handler(commands=["profile"])
def profile(message):
    cursor.execute("SELECT name, age FROM users WHERE telegram_id = %s", (message.chat.id,))
    result = cursor.fetchone()
    if result:
        name, age = result
        bot.send_message(message.chat.id, f"Ваш профиль:\nНик: {name}\nВозраст: {age}")
    else:
        bot.send_message(message.chat.id, "Вы не зарегистрированы! Напишите /reg") 

@bot.message_handler(commands=["facts"])
def cat_facts(message):
    response = requests.get("https://catfact.ninja/facts?limit=10")
    data = response.json()
    facts_list = data.get("data", [])
    text = ""
    for fact in facts_list:
        text += f"{fact.get('fact')}\n\n"
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=["fact"])
def cat_fact(message):
    response = requests.get("https://catfact.ninja/fact")
    data = response.json()
    bot.send_message(message.chat.id, data.get("fact"))

@bot.message_handler(commands=["delete"])
def delete_user(message):
    cursor.execute("DELETE FROM users WHERE telegram_id = %s", (message.chat.id,))
    bot.send_message(message.chat.id, "Ваш профиль удалён!")

@bot.message_handler(commands=["help"])
def help_command(message):
    help_text = (
        "/reg - регистрация\n"
        "/profile - показать профиль\n"
        "/fact - один факт\n"
        "/facts - десять фактов\n"
        "/delete - удалить профиль"
    )
    bot.send_message(message.chat.id, help_text)

@bot.message_handler(content_types=["text"])
def handle_text(message):
    if message.text == "Регистрация":
        reg(message)
    elif message.text == "Один факт":
        cat_fact(message)
    elif message.text == "10 фактов":
        cat_facts(message)
    elif message.text == "Удалить профиль":
        delete_user(message)
    elif message.text == "Профиль":
        profile(message)
    else:
        bot.send_message(message.chat.id, "Выбери действие в меню")

bot.polling(none_stop=True)
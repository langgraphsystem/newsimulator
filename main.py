import feedparser
from newspaper import Article
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from summa.summarizer import summarize
import time
from pathlib import Path

# === НАСТРОЙКИ ===
RSS_SOURCES_FILE = "rss_sources.txt"
GOOGLE_SHEET_NAME = "NewsMemory"
SHEET_NAME = "Лист1"
SUMMARY_RATIO = 0.5
CREDENTIALS_FILE = "credentials.json"

# === Универсальная функция чтения истории ===
def load_memory(sheet):
    data = sheet.get_all_records()
    # Универсальный поиск подходящих ключей (с учётом регистра и пробелов)
    def find_key(row, keys):
        for k in keys:
            for row_k in row.keys():
                if row_k.strip().lower() == k:
                    return row_k
        return None

    if not data:
        return set(), set(), set()

    sample_row = data[0]
    link_key = find_key(sample_row, ['ссылка', 'link', 'url'])
    title_key = find_key(sample_row, ['заголовок', 'title', 'headline'])
    desc_key = find_key(sample_row, ['описание', 'description', 'desc'])

    if not (link_key and title_key and desc_key):
        raise Exception("В вашей таблице не найдены подходящие заголовки (Ссылка, Заголовок, Описание)")

    links = {row[link_key] for row in data if link_key in row}
    titles = {row[title_key].strip().lower() for row in data if title_key in row}
    descriptions = {row[desc_key].strip().lower() for row in data if desc_key in row}
    return links, titles, descriptions

# === Подключение к Google Sheets ===
def connect_to_gsheet():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    sheet = client.open(GOOGLE_SHEET_NAME).worksheet(SHEET_NAME)
    return sheet

# === Чтение списка RSS-источников ===
def load_rss_sources(file_path=RSS_SOURCES_FILE):
    if not Path(file_path).exists():
        print(f"Файл {file_path} не найден!")
        return []
    with open(file_path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]

# === Проверка на дубликаты ===
def is_duplicate(title, link, description, links_memory, titles_memory, descriptions_memory):
    title = title.strip().lower()
    description = description.strip().lower()
    return (
        link in links_memory or
        title in titles_memory or
        description in descriptions_memory
    )

# === Очистка текста ===
def clean(text):
    return ' '.join(text.replace('\n', ' ').split())

# === Главная логика ===
def main():
    print("Загрузка списка RSS-источников...")
    rss_urls = load_rss_sources()
    if not rss_urls:
        print("Нет RSS-источников для обработки!")
        return

    print("Подключение к Google Sheets...")
    sheet = connect_to_gsheet()
    links_memory, titles_memory, descriptions_memory = load_memory(sheet)

    count = 0
    for rss_url in rss_urls:
        print(f"\n=== Обработка RSS: {rss_url}")
        feed = feedparser.parse(rss_url)
        print(f"Найдено статей: {len(feed.entries)}")
        for entry in feed.entries:
            title = entry.get("title", "").strip()
            link = entry.get("link", "").strip()
            if not title or not link:
                continue

            try:
                article = Article(link)
                article.download()
                article.parse()
                full_text = clean(article.text)
            except Exception:
                continue

            if not full_text or len(full_text) < 200:
                continue

            description = full_text[:300]
            if is_duplicate(title, link, description, links_memory, titles_memory, descriptions_memory):
                continue

            # Суммаризация (сжатие)
            try:
                summary = summarize(full_text, ratio=SUMMARY_RATIO)
                summary = clean(summary)
            except Exception:
                summary = full_text[:500]

            # Сохранение в Google Sheets
            try:
                # Заголовок | Ссылка | Описание | Краткий текст | Полный текст
                sheet.append_row([title, link, description, summary, full_text])
                print(f"✅ Добавлена статья: {title}")
                # Обновить память
                links_memory.add(link)
                titles_memory.add(title.strip().lower())
                descriptions_memory.add(description.strip().lower())
                count += 1
            except Exception as e:
                print(f"Ошибка при записи в Google Sheets: {e}")

            time.sleep(1)  # Не перегружать Google Sheets

    print("\n=== Итоговые статьи ===")
    print(f"Добавлено новых статей: {count}")
    print("Готово!")

if __name__ == "__main__":
    main()

import nltk
nltk.download('punkt')

def analyze_full_text_column():
    print("=== Старт анализа ===")
    gc = gspread.service_account(filename='credentials.json')
    sh = gc.open("NewsMemory")
    sheet1 = sh.worksheet("Лист1")
    sheet2 = sh.worksheet("Лист2")

    all_records = sheet1.get_all_records()
    print(f"Всего записей: {len(all_records)}")
    full_texts = [row['Полный текст'] for row in all_records if row['Полный текст']]
    print(f"Количество непустых текстов для анализа: {len(full_texts)}")
    if len(full_texts) > 0:
        print("Пример текста:", full_texts[0][:100])
    else:
        print("Нет ни одного текста для анализа!")

    results = []
    for text in full_texts:
        try:
            analysis = process_text(text)
            results.append(analysis)
        except Exception as e:
            print("Ошибка при анализе текста:", e)
    print(f"Всего результатов для записи: {len(results)}")
    if len(results) > 0:
        print("Пример результата:", results[0])
    else:
        print("Нет результатов для анализа!")

    headers = [
        "Язык", "Ключевые слова", "Категория", "Тональность", "Темы", "Сущности", "Частота слов", "Завершён"
    ]
    sheet2.clear()
    sheet2.append_row(headers)

    for res in results:
        row = [
            res["language"],
            ", ".join(res["keywords"]),
            res["category"],
            res["sentiment"]["sentiment"],
            "; ".join(res["topics"]),
            "; ".join([f"{t[0]}({t[1]})" for t in res["entities"]]),
            "; ".join([f"{w[0]}({w[1]})" for w in res["word_freq"]]),
            str(res["is_complete"])
        ]
        sheet2.append_row(row)
    print("=== Конец анализа ===")
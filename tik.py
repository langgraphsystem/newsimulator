import gspread
from oauth2client.service_account import ServiceAccountCredentials
import tiktoken

# === Настройки ===
CREDENTIALS_FILE = "credentials.json"
GOOGLE_SHEET_NAME = "NewsMemory"
SHEET_NAME = "Лист1"
SHORT_COL = "Краткий текст"
FULL_COL = "Полный текст"
MODEL = "gpt-3.5-turbo"

def connect_to_gsheet():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    sheet = client.open(GOOGLE_SHEET_NAME).worksheet(SHEET_NAME)
    return sheet

def count_tokens(text, model=MODEL):
    enc = tiktoken.encoding_for_model(model)
    return len(enc.encode(text or ""))

def main():
    sheet = connect_to_gsheet()
    rows = sheet.get_all_records()
    print(f"Всего строк: {len(rows)}\n")
    total_short, total_full = 0, 0

    for idx, row in enumerate(rows, start=2):  # start=2 (1-я строка — заголовок)
        short_text = row.get(SHORT_COL, "")
        full_text = row.get(FULL_COL, "")
        tokens_short = count_tokens(short_text)
        tokens_full = count_tokens(full_text)
        print(f"Строка {idx}: Краткий текст: {tokens_short} токенов, Полный текст: {tokens_full} токенов")
        total_short += tokens_short
        total_full += tokens_full

    print("\n=== ИТОГ ===")
    print(f"Всего токенов в Кратких текстах: {total_short}")
    print(f"Всего токенов в Полных текстах: {total_full}")

if __name__ == "__main__":
    main()
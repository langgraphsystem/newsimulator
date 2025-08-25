# bot_app.py

import os
import logging
from aiogram import Bot, Dispatcher, types, Router
from aiogram.filters import Command
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import FSInputFile
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from groupagents.mega_agent import MegaAgent
from groupagents.supervisor_agent import SupervisorAgent

logger = logging.getLogger("BotApp")

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
if not TELEGRAM_TOKEN:
    raise RuntimeError("TELEGRAM_TOKEN не найден в переменных окружения!")

bot = Bot(token=TELEGRAM_TOKEN, parse_mode="HTML")
dp = Dispatcher(storage=MemoryStorage())
router = Router()
telegram_app = APIRouter()

# Будут установлены из main.py
mega_agent: MegaAgent = None
supervisor_agent: SupervisorAgent = None

def set_agents(mega, supervisor):
    global mega_agent, supervisor_agent
    mega_agent = mega
    supervisor_agent = supervisor

# === UNIVERSAL ERROR HANDLER ===
async def safe_send(message, text, **kwargs):
    try:
        await message.answer(text, **kwargs)
    except Exception as e:
        logger.error(f"[Bot] Ошибка отправки: {e}")

# === БАЗОВЫЕ КОМАНДЫ ===

@dp.message(Command("start"))
async def start_cmd(message: types.Message):
    text = (
        "<b>🤖 MegaAgent Production Bot</b>\n"
        "Используйте команды: /ask, /train, /batch_train, /optimize_skill, /import_skills, /export_skills, /tag_skills, /skill_stats, /feedback, /status и другие.\n"
        "Продвинутые: /add_subagent, /remove_subagent, /meta, /experimental, /cli.\n"
        "Весь функционал production."
    )
    await safe_send(message, text)

@dp.message(Command("help"))
async def help_cmd(message: types.Message):
    await safe_send(message, "Справка: полный список production-команд доступен по /start.")

@dp.message(Command("ask"))
async def ask_cmd(message: types.Message):
    q = message.get_args()
    if not q:
        await safe_send(message, "Введите вопрос после /ask")
        return
    try:
        answer = mega_agent.answer_question(q)
        await safe_send(message, answer)
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("train"))
async def train_cmd(message: types.Message):
    skill = message.get_args()
    if not skill:
        await safe_send(message, "Введите навык для обучения после /train")
        return
    try:
        reply = mega_agent.train_skill(skill)
        await safe_send(message, reply)
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("batch_train"))
async def batch_train_cmd(message: types.Message):
    skills = [s.strip() for s in message.get_args().split(";") if s.strip()]
    if not skills:
        await safe_send(message, "Введите навыки через ; (точку с запятой)")
        return
    try:
        supervisor_agent.enqueue_batch_training(skills, expert=False)
        await safe_send(message, f"Batch из {len(skills)} навыков поставлен на обучение.")
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("optimize_skill"))
async def optimize_skill_cmd(message: types.Message):
    skill_id = message.get_args().strip()
    if not skill_id:
        await safe_send(message, "Введите ID навыка для оптимизации")
        return
    try:
        reply = mega_agent.optimize_skill(skill_id)
        await safe_send(message, reply)
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

# === IMPORT / EXPORT / TAG / STATS ===

@dp.message(Command("import_skills"))
async def import_skills_cmd(message: types.Message):
    await safe_send(message, "Импорт навыков поддерживается через web/panel или REST API (для prod).")

@dp.message(Command("export_skills"))
async def export_skills_cmd(message: types.Message):
    format_ = "json"
    try:
        exported = mega_agent.export_skills(format_)
        file_path = "exported_skills.json"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(str(exported))
        await message.answer_document(FSInputFile(file_path))
    except Exception as e:
        await safe_send(message, f"Ошибка экспорта: {e}")

@dp.message(Command("tag_skills"))
async def tag_skills_cmd(message: types.Message):
    parts = message.get_args().split()
    if len(parts) < 2:
        await safe_send(message, "Формат: /tag_skills id1,id2,... тег1,тег2,...")
        return
    skill_ids = parts[0].split(",")
    tags = parts[1].split(",")
    try:
        reply = mega_agent.tag_skills(skill_ids, tags)
        await safe_send(message, reply)
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("skill_stats"))
async def skill_stats_cmd(message: types.Message):
    skill_id = message.get_args().strip()
    try:
        stats = mega_agent.skill_stats(skill_id)
        await safe_send(message, str(stats))
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

# === FEEDBACK LOOP ===

@dp.message(Command("feedback"))
async def feedback_cmd(message: types.Message):
    args = message.get_args().split(" ", 1)
    if len(args) < 2:
        await safe_send(message, "Формат: /feedback <ответ> <feedback>")
        return
    answer, fb = args
    try:
        supervisor_agent.collect_feedback(answer, fb)
        await safe_send(message, "Feedback принят и обработан.")
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

# === SUBAGENT MANAGEMENT ===

@dp.message(Command("add_subagent"))
async def add_subagent_cmd(message: types.Message):
    name = message.get_args().strip()
    if not name:
        await safe_send(message, "Введите имя подагента после /add_subagent")
        return
    try:
        supervisor_agent.add_subagent(name)
        await safe_send(message, f"Подагент {name} создан.")
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("remove_subagent"))
async def remove_subagent_cmd(message: types.Message):
    name = message.get_args().strip()
    if not name:
        await safe_send(message, "Введите имя подагента после /remove_subagent")
        return
    try:
        supervisor_agent.remove_subagent(name)
        await safe_send(message, f"Подагент {name} удалён.")
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("list_subagents"))
async def list_subagents_cmd(message: types.Message):
    try:
        subs = supervisor_agent.list_subagents()
        await safe_send(message, "Список подагентов:\n" + "\n".join(subs) if subs else "Нет подагентов.")
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("restart_subagent"))
async def restart_subagent_cmd(message: types.Message):
    name = message.get_args().strip()
    if not name:
        await safe_send(message, "Введите имя подагента после /restart_subagent")
        return
    try:
        supervisor_agent.restart_subagent(name)
        await safe_send(message, f"Подагент {name} перезапущен.")
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

# === META, ADVANCED, EXPERIMENTAL, CLI ===

@dp.message(Command("meta"))
async def meta_cmd(message: types.Message):
    try:
        meta = supervisor_agent.meta_skills()
        await safe_send(message, str(meta))
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("analyze_skills"))
async def analyze_skills_cmd(message: types.Message):
    try:
        analysis = supervisor_agent.analyze_skills()
        await safe_send(message, str(analysis))
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("recommend_skills"))
async def recommend_skills_cmd(message: types.Message):
    try:
        rec = supervisor_agent.recommend_skills()
        await safe_send(message, str(rec))
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("chain_skills"))
async def chain_skills_cmd(message: types.Message):
    skill_ids = message.get_args().split(",")
    try:
        result = supervisor_agent.chain_skills(skill_ids)
        await safe_send(message, result)
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("experimental"))
async def experimental_cmd(message: types.Message):
    args = message.get_args().split()
    if not args:
        await safe_send(message, "Формат: /experimental <команда> [args]")
        return
    command, *params = args
    try:
        result = supervisor_agent.run_experimental(command, *params)
        await safe_send(message, str(result))
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

@dp.message(Command("cli"))
async def cli_cmd(message: types.Message):
    args = message.get_args().split()
    if not args:
        await safe_send(message, "Формат: /cli <команда> [args]")
        return
    command, *params = args
    try:
        result = supervisor_agent.run_cli_command(command, *params)
        await safe_send(message, str(result))
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

# === SYSTEM ===

@dp.message(Command("status"))
async def status_cmd(message: types.Message):
    try:
        llms = list(mega_agent.llms.keys())
        skills = len(mega_agent.memory.list_skills())
        subagents = supervisor_agent.list_subagents()
        queue = len(supervisor_agent.batch_queue)
        feedback_q = len(supervisor_agent.feedback_queue)
        text = (
            f"<b>Status:</b>\n"
            f"LLMs: {', '.join(llms)}\n"
            f"Навыков: {skills}\n"
            f"Подагентов: {len(subagents)}\n"
            f"Batch Queue: {queue}\n"
            f"Feedback Queue: {feedback_q}"
        )
        await safe_send(message, text)
    except Exception as e:
        await safe_send(message, f"Ошибка: {e}")

# === WEBHOOK (FastAPI) ===

@telegram_app.post("/")
async def process_update(request: Request):
    try:
        update = await request.json()
        await dp.feed_update(bot, update)
        return JSONResponse(content={"ok": True})
    except Exception as e:
        logger.error(f"[BotApp] Ошибка в webhook: {e}")
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=500)

# === POLLING (для локального запуска/тестирования) ===

def start_bot(mega, supervisor):
    global mega_agent, supervisor_agent
    set_agents(mega, supervisor)
    import asyncio
    loop = asyncio.get_event_loop()
    loop.create_task(dp.start_polling(bot))

# === ENTRY POINT для отдельного запуска ===

if __name__ == "__main__":
    print("[BotApp] Production Telegram бот стартует...")
    import asyncio
    asyncio.run(dp.start_polling(bot))
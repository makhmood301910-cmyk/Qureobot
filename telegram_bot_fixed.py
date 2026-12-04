import asyncio
import importlib.util
import os
from pathlib import Path

from telegram import ReplyKeyboardMarkup, ReplyKeyboardRemove, Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# Put your Telegram BotFather token here, or set it as BOT_TOKEN environment variable.
BOT_TOKEN = os.getenv("BOT_TOKEN", "PUT_YOUR_BOTFATHER_TOKEN_HERE")

# Keep this bot file in the SAME folder as your original Qureo script.
ORIGINAL_SCRIPT = Path(__file__).with_name("كيرو_Mahmood_Mesallam_centered.py")

spec = importlib.util.spec_from_file_location("qureo_original", ORIGINAL_SCRIPT)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Could not load original script: {ORIGINAL_SCRIPT}")
qureo_original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qureo_original)

QureoClient = qureo_original.QureoClient
run_spx = qureo_original.run_spx

# Temporary in-memory state only. Credentials are not written to disk.
user_data = {}
busy_users = set()

MENU = [["حل JavaScript", "حل Python"], ["حل الثقافة", "حل الكل"]]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_data[update.effective_user.id] = {"step": "id"}
    await update.message.reply_text(
        "أهلاً بك في بوت كيرو.\n\nابعت Student ID الخاص بك:",
        reply_markup=ReplyKeyboardRemove(),
    )


async def receive_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid in busy_users:
        return
    student_id = (update.message.text or "").strip()
    if not student_id:
        await update.message.reply_text("ابعت Student ID صحيح.")
        return

    user_data[uid] = {"step": "password", "student_id": student_id}
    try:
        await update.message.delete()
    except Exception:
        pass

    await update.message.reply_text(
        "تم استلام الـ ID. ابعت كلمة المرور الآن.\n"
        "تنبيه: لا تستخدم البوت إلا إذا كنت تثق في مشغّله."
    )


async def receive_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid in busy_users:
        return

    state = user_data.get(uid, {})
    if state.get("step") != "password":
        await update.message.reply_text("ابدأ أولاً بالأمر /start")
        return

    password = (update.message.text or "").strip()
    if not password:
        await update.message.reply_text("ابعت كلمة مرور صحيحة.")
        return

    student_id = state["student_id"]
    # Delete the password message from the chat where Telegram permits it.
    try:
        await update.message.delete()
    except Exception:
        pass

    user_data[uid] = {
        "step": "menu",
        "student_id": student_id,
        "password": password,
    }

    await update.message.reply_text(
        "اختار الخدمة المطلوبة:",
        reply_markup=ReplyKeyboardMarkup(
            MENU, resize_keyboard=True, one_time_keyboard=True
        ),
    )


def execute_selection(student_id: str, password: str, selection: str):
    """Run the existing script's functions without changing its solving logic."""
    qureo = QureoClient()
    qureo.login(student_id, password)

    js_course = qureo.find_course("javascript")
    py_course = qureo.find_course("python")

    if selection == "حل JavaScript":
        if not js_course:
            return "لم يتم العثور على مقرر JavaScript في الحساب."
        qureo.run_course(js_course, "JavaScript")
        return "انتهى تشغيل JavaScript."

    if selection == "حل Python":
        if not py_course:
            return "لم يتم العثور على مقرر Python في الحساب."
        qureo.run_course(py_course, "Python")
        return "انتهى تشغيل Python."

    if selection == "حل الثقافة":
        # In the original script this service is named Financial Literacy (SPX).
        run_spx(student_id, password)
        return "انتهى تشغيل مقرر الثقافة (Financial Literacy)."

    if selection == "حل الكل":
        completed = []
        if js_course:
            qureo.run_course(js_course, "JavaScript")
            completed.append("JavaScript")
        if py_course:
            qureo.run_course(py_course, "Python")
            completed.append("Python")
        run_spx(student_id, password)
        completed.append("الثقافة / Financial Literacy")
        return "انتهى تشغيل: " + "، ".join(completed)

    return "اختيار غير معروف."


async def receive_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    state = user_data.get(uid, {})
    if state.get("step") != "menu":
        await update.message.reply_text("ابدأ بالأمر /start")
        return

    choice = (update.message.text or "").strip()
    valid = {item for row in MENU for item in row}
    if choice not in valid:
        await update.message.reply_text("اختار زر من القائمة.")
        return

    if uid in busy_users:
        await update.message.reply_text("في عملية شغالة بالفعل لحسابك.")
        return

    student_id = state["student_id"]
    password = state["password"]
    busy_users.add(uid)

    # Clear credentials from the bot's temporary state before starting.
    user_data.pop(uid, None)

    await update.message.reply_text(
        "بدأ تنفيذ الطلب. قد تستغرق العملية بعض الوقت...",
        reply_markup=ReplyKeyboardRemove(),
    )

    try:
        result = await asyncio.to_thread(
            execute_selection, student_id, password, choice
        )
        await update.message.reply_text(result + "\n\nللبدء من جديد أرسل /start")
    except Exception as exc:
        # Avoid returning request details or credentials to the chat.
        await update.message.reply_text(
            f"حدث خطأ أثناء التنفيذ: {type(exc).__name__}\n"
            "تحقق من بيانات الدخول والاتصال، ثم حاول مرة أخرى باستخدام /start"
        )
    finally:
        password = None
        student_id = None
        busy_users.discard(uid)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_data.pop(update.effective_user.id, None)
    await update.message.reply_text(
        "تم إلغاء العملية. ابدأ من جديد بالأمر /start",
        reply_markup=ReplyKeyboardRemove(),
    )


def main():
    if not BOT_TOKEN or BOT_TOKEN == "PUT_YOUR_BOTFATHER_TOKEN_HERE":
        raise RuntimeError(
            "ضع توكن BotFather داخل BOT_TOKEN في أعلى الملف قبل التشغيل."
        )
    if not ORIGINAL_SCRIPT.exists():
        raise FileNotFoundError(
            "ضع ملف كيرو_Mahmood_Mesallam_centered.py بجانب ملف telegram_bot_fixed.py"
        )

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, route_message))
    # Render Web Service + Telegram webhook (no polling / no keep-alive pings).
    port = int(os.environ.get("PORT", "10000"))
    public_url = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
    if not public_url:
        raise RuntimeError("RENDER_EXTERNAL_URL is missing. Deploy this as a Render Web Service.")

    webhook_secret = os.environ.get("WEBHOOK_SECRET")
    print("Telegram bot is starting with webhook...")
    app.run_webhook(
        listen="0.0.0.0",
        port=port,
        url_path=BOT_TOKEN,
        webhook_url=f"{public_url}/{BOT_TOKEN}",
        secret_token=webhook_secret,
        drop_pending_updates=False,
    )


async def route_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    step = user_data.get(uid, {}).get("step")
    if step == "id":
        await receive_id(update, context)
    elif step == "password":
        await receive_password(update, context)
    elif step == "menu":
        await receive_choice(update, context)
    else:
        await update.message.reply_text("اضغط /start للبدء.")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
بوت نشر اقتباسات وحِكم وآيات وأحاديث — ملف واحد
المكتبة: 2000 محتوى جاهز يُنشأ محليًا عند تشغيل الملف.
التثبيت:
pip install -U aiogram aiosqlite apscheduler google-genai
"""

import asyncio, hashlib, json, logging, random, re
from datetime import datetime
from itertools import product
from zoneinfo import ZoneInfo

import aiosqlite
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message
from apscheduler.schedulers.asyncio import AsyncIOScheduler

try:
    from google import genai
except ImportError:
    genai = None

# ===================== الإعدادات =====================
# ضع بيانات جديدة هنا. لا تستخدم التوكن والمفتاح اللذين تم نشرهما سابقًا.
BOT_TOKEN = "BOT_TOKEN"
GEMINI_API_KEY = "GEMINI_API_KEY"

CHANNEL_ID = "@advice_35"
ADMIN_ID = 7418137859
TIMEZONE = "Africa/Cairo"
POST_TIMES = ["08:00", "11:00", "14:00", "18:00", "22:00"]

DB_PATH = "advice_bot.db"
LOG_PATH = "advice_bot.log"
GEMINI_MODELS = ["gemini-2.5-flash", "gemini-2.0-flash"]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
logger = logging.getLogger("advice_bot")

# ===================== مكتبة الـ 2000 محتوى =====================
# الآيات والأحاديث ثابتة مع المصدر. بقية المكتبة حكم ونصائح وتحفيز.

def build_content():
    items = []

    quran = [
        ("وَمَن يَتَوَكَّلْ عَلَى اللَّهِ فَهُوَ حَسْبُهُ", "سورة الطلاق — الآية 3"),
        ("إِنَّ مَعَ الْعُسْرِ يُسْرًا", "سورة الشرح — الآية 6"),
        ("لَا تَقْنَطُوا مِن رَّحْمَةِ اللَّهِ", "سورة الزمر — الآية 53"),
        ("وَقُل رَّبِّ زِدْنِي عِلْمًا", "سورة طه — الآية 114"),
        ("أَلَا بِذِكْرِ اللَّهِ تَطْمَئِنُّ الْقُلُوبُ", "سورة الرعد — الآية 28"),
        ("إِنَّ اللَّهَ مَعَ الصَّابِرِينَ", "سورة البقرة — الآية 153"),
        ("فَاذْكُرُونِي أَذْكُرْكُمْ", "سورة البقرة — الآية 152"),
        ("وَبَشِّرِ الصَّابِرِينَ", "سورة البقرة — الآية 155"),
        ("وَلَا تَهِنُوا وَلَا تَحْزَنُوا", "سورة آل عمران — الآية 139"),
        ("إِنَّ رَبِّي لَسَمِيعُ الدُّعَاءِ", "سورة إبراهيم — الآية 39"),
        ("وَهُوَ مَعَكُمْ أَيْنَ مَا كُنتُمْ", "سورة الحديد — الآية 4"),
        ("رَبِّ اشْرَحْ لِي صَدْرِي ۝ وَيَسِّرْ لِي أَمْرِي", "سورة طه — الآيتان 25-26"),
    ]
    hadith = [
        ("إنما الأعمال بالنيات، وإنما لكل امرئ ما نوى.", "رواه البخاري ومسلم"),
        ("من كان يؤمن بالله واليوم الآخر فليقل خيرًا أو ليصمت.", "رواه البخاري ومسلم"),
        ("المسلم من سلم المسلمون من لسانه ويده.", "رواه البخاري ومسلم"),
        ("خيركم من تعلم القرآن وعلمه.", "رواه البخاري"),
        ("لا يؤمن أحدكم حتى يحب لأخيه ما يحب لنفسه.", "رواه البخاري ومسلم"),
        ("الكلمة الطيبة صدقة.", "رواه البخاري ومسلم"),
        ("يسروا ولا تعسروا، وبشروا ولا تنفروا.", "رواه البخاري ومسلم"),
        ("أحب الأعمال إلى الله أدومها وإن قل.", "رواه البخاري ومسلم"),
        ("من لا يرحم لا يُرحم.", "رواه البخاري ومسلم"),
        ("تبسمك في وجه أخيك صدقة.", "رواه الترمذي"),
    ]
    other = [
        ("dua", "اللهم إني أسألك الهدى والتقى والعفاف والغنى.", "رواه مسلم"),
        ("dua", "رَبَّنَا آتِنَا فِي الدُّنْيَا حَسَنَةً وَفِي الْآخِرَةِ حَسَنَةً", "سورة البقرة — الآية 201"),
        ("dhikr", "سبحان الله، والحمد لله، ولا إله إلا الله، والله أكبر.", "ذكر عظيم"),
        ("dhikr", "لا حول ولا قوة إلا بالله.", "كنز من كنوز الجنة — رواه البخاري ومسلم"),
    ]

    items += [{"type":"quran","text":t,"source":s} for t,s in quran]
    items += [{"type":"hadith","text":t,"source":s} for t,s in hadith]
    items += [{"type":k,"text":t,"source":s} for k,t,s in other]

    verbs = ["ابدأ","تذكّر","اختر","اجعل","حافظ على","تعلّم أن","لا تؤجل","امنح","راجع","خفف من"]
    subjects = ["خطوتك الصغيرة","وقتك","تركيزك","عاداتك اليومية","محاولتك الجديدة","صبرك","تعلمك المستمر","العمل الهادئ","كلمتك الطيبة","اختياراتك"]
    endings = [
        "فهي قد تصنع فرقًا أكبر مما تتوقع","ولا تقارن طريقك بطريق غيرك",
        "فالثبات الهادئ أقوى من الحماس المؤقت","واجعل التقدم أهم من الكمال",
        "ولا تسمح لتعثر واحد أن يوقفك","فالتغيير يحتاج وقتًا وصبرًا",
        "وتعامل مع نفسك بعدل ورحمة","فأفضل بداية هي البداية التي تحدث فعلًا",
        "وخذ من الخطأ درسًا بدل أن تجعله نهاية","ولا تنس أن الراحة جزء من الاستمرار"
    ]
    extras = [
        "رتّب أول خطوة ثم تحرك.","لا تحتاج إلى معرفة كل الطريق الآن.",
        "استمر حتى لو كان التقدم بطيئًا.","تعلم ثم عدّل طريقتك ثم واصل.",
        "ابتعد عن الضجيج الذي يستهلك طاقتك.","اكتب ما تريد إنجازه وابدأ بالأهم.",
        "اجعل يومك أبسط وأكثر وضوحًا.","لا تجعل رأي الآخرين يحدد قيمتك.",
        "انتبه لما تمنحه من وقتك كل يوم.","اختر ما يفيدك على ما يشتتك.",
        "حافظ على ما يمنحك السلام والاتزان.","اجعل أفعالك أقرب إلى أهدافك."
    ]

    for n, (v,s,e,x) in enumerate(product(verbs,subjects,endings,extras), 1):
        if len(items) >= 2000:
            break
        kind = "wisdom" if n % 2 else "motivation"
        items.append({
            "type": kind,
            "text": f"{v} بـ{s}؛ {e}. {x}",
            "source": "حكمة اليوم" if kind == "wisdom" else "رسالة تحفيزية"
        })

    if len(items) != 2000:
        raise RuntimeError(f"فشل إنشاء المكتبة: {len(items)}")
    return items

LOCAL_CONTENT = build_content()

# ===================== قاعدة البيانات =====================

SQL = """
CREATE TABLE IF NOT EXISTS posts(
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 content_hash TEXT UNIQUE NOT NULL,
 content_type TEXT NOT NULL,
 content_text TEXT NOT NULL,
 source TEXT,
 origin TEXT NOT NULL,
 telegram_message_id INTEGER,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings(
 setting_key TEXT PRIMARY KEY,
 setting_value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS generated(
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 content_hash TEXT UNIQUE NOT NULL,
 content_type TEXT NOT NULL,
 content_text TEXT NOT NULL,
 source TEXT,
 created_at TEXT NOT NULL
);
"""

EXPECTED_COLUMNS = {
    "posts": {"id", "content_hash", "content_type", "content_text", "source", "origin", "telegram_message_id", "created_at"},
    "settings": {"setting_key", "setting_value"},
    "generated": {"id", "content_hash", "content_type", "content_text", "source", "created_at"},
}

async def init_db():
    async with aiosqlite.connect(DB_PATH) as d:
        for table, expected in EXPECTED_COLUMNS.items():
            async with d.execute(f"PRAGMA table_info({table})") as c:
                rows = await c.fetchall()
            if rows:
                actual = {row[1] for row in rows}
                if actual != expected:
                    backup = f"{table}_old_{int(datetime.now().timestamp())}"
                    logger.warning("Old incompatible table %s detected; renaming it to %s", table, backup)
                    await d.execute(f'ALTER TABLE "{table}" RENAME TO "{backup}"')
        await d.executescript(SQL)
        await d.commit()

def now():
    return datetime.now(ZoneInfo(TIMEZONE)).isoformat(timespec="seconds")

def digest(x):
    raw = x.get("type","") + "|" + x.get("text","") + "|" + x.get("source","")
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def esc(x):
    return str(x).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")

async def was_posted(x):
    async with aiosqlite.connect(DB_PATH) as d:
        async with d.execute("SELECT 1 FROM posts WHERE content_hash=?", (digest(x),)) as c:
            return await c.fetchone() is not None

async def save_post(x, message_id, origin):
    async with aiosqlite.connect(DB_PATH) as d:
        await d.execute(
            """INSERT OR IGNORE INTO posts
               (content_hash,content_type,content_text,source,origin,telegram_message_id,created_at)
               VALUES(?,?,?,?,?,?,?)""",
            (digest(x),x["type"],x["text"],x.get("source",""),origin,message_id,now())
        )
        await d.commit()

async def get_setting(k, default=""):
    async with aiosqlite.connect(DB_PATH) as d:
        async with d.execute("SELECT setting_value FROM settings WHERE setting_key=?", (k,)) as c:
            row = await c.fetchone()
            return row[0] if row else default

async def set_setting(k, v):
    async with aiosqlite.connect(DB_PATH) as d:
        await d.execute(
            """INSERT INTO settings(setting_key,setting_value) VALUES(?,?)
               ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value""",
            (k,v)
        )
        await d.commit()

# ===================== Gemini =====================

def gemini_ready():
    return genai is not None and len(GEMINI_API_KEY) > 15 and not GEMINI_API_KEY.startswith("PUT_")

async def generate_gemini():
    if not gemini_ready():
        return None, "Gemini غير جاهز: راجع المفتاح أو ثبّت google-genai."

    prompt = (
        'أنشئ حكمة عربية أصلية قصيرة، بدون آيات أو أحاديث أو أدعية أو نسبة لأشخاص. '
        'أعد JSON فقط بهذا الشكل: {"type":"wisdom","text":"النص","source":"حكمة اليوم"}'
    )
    last_error = ""

    for model in GEMINI_MODELS:
        try:
            def call():
                client = genai.Client(api_key=GEMINI_API_KEY)
                response = client.models.generate_content(model=model, contents=prompt)
                return response.text or ""

            raw = await asyncio.to_thread(call)
            match = re.search(r"\{.*\}", raw, re.S)
            data = json.loads(match.group(0) if match else raw)

            item = {
                "type": "wisdom",
                "text": str(data["text"]).strip(),
                "source": "حكمة اليوم"
            }
            if len(item["text"]) < 10:
                raise ValueError("Gemini أعاد نصًا قصيرًا")

            async with aiosqlite.connect(DB_PATH) as d:
                await d.execute(
                    """INSERT OR IGNORE INTO generated
                       (content_hash,content_type,content_text,source,created_at)
                       VALUES(?,?,?,?,?)""",
                    (digest(item),item["type"],item["text"],item["source"],now())
                )
                await d.commit()

            return item, ""

        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            logger.exception("Gemini failed with model=%s", model)

    return None, last_error

# ===================== النشر =====================

HEADERS = {
    "quran":"📖 <b>آية من القرآن الكريم</b>",
    "hadith":"🌿 <b>حديث شريف</b>",
    "dua":"🤲 <b>دعاء</b>",
    "dhikr":"✨ <b>ذكر</b>",
    "wisdom":"💡 <b>حكمة اليوم</b>",
    "motivation":"🚀 <b>رسالة تحفيزية</b>",
}

def render(x):
    parts = [HEADERS.get(x["type"],"📝 <b>نصيحة اليوم</b>"),"",f"❝ {esc(x['text'])} ❞"]
    if x.get("source"):
        parts += ["",f"📚 <i>{esc(x['source'])}</i>"]
    parts += ["","🤍 <i>قناة النصائح والحِكم</i>"]
    return "\n".join(parts)

async def choose_content():
    choices = LOCAL_CONTENT[:]
    random.shuffle(choices)

    for item in choices:
        if not await was_posted(item):
            return item, "local"

    # بعد استهلاك الـ2000، يبدأ تدوير المحتوى بدل توقف البوت.
    return random.choice(LOCAL_CONTENT), "recycled"

bot = None if BOT_TOKEN.startswith("PUT_") else Bot(BOT_TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler(timezone=ZoneInfo(TIMEZONE))
publish_lock = asyncio.Lock()

async def publish(manual=False):
    async with publish_lock:
        if not manual and await get_setting("paused","0") == "1":
            return False, "النشر التلقائي متوقف."

        item, origin = await choose_content()

        try:
            sent = await bot.send_message(
                CHANNEL_ID,
                render(item),
                parse_mode="HTML",
                disable_web_page_preview=True
            )
            await save_post(item, sent.message_id, origin)
            return True, f"تم النشر — {item['type']} / {origin}"

        except Exception as exc:
            logger.exception("Publish failed")
            return False, f"{type(exc).__name__}: {exc}"

async def scheduled_publish():
    await publish()

# ===================== أوامر الأدمن =====================

def is_admin(message):
    return bool(message.from_user and message.from_user.id == ADMIN_ID)

async def guard(message):
    if not is_admin(message):
        await message.answer("⛔ هذا الأمر للأدمن فقط.")
        return False
    return True

@dp.message(Command("start"))
async def start(message: Message):
    if await guard(message):
        await message.answer(
            "✅ البوت يعمل.\n\n"
            "/status — الحالة\n"
            "/stats — الإحصائيات\n"
            "/post — نشر الآن\n"
            "/pause — إيقاف النشر\n"
            "/resume — استئناف النشر\n"
            "/next — معاينة منشور\n"
            "/generate — إنشاء حكمة من Gemini"
        )

@dp.message(Command("status"))
async def status(message: Message):
    if not await guard(message):
        return
    paused = await get_setting("paused","0")
    await message.answer(
        f"📊 الحالة\n\n"
        f"المكتبة: {len(LOCAL_CONTENT)} محتوى\n"
        f"النشر: {'⏸ متوقف' if paused == '1' else '▶️ يعمل'}\n"
        f"Gemini: {'✅ جاهز' if gemini_ready() else '⚠️ غير مضبوط'}\n"
        f"المواعيد: {' - '.join(POST_TIMES)}"
    )

@dp.message(Command("stats"))
async def stats(message: Message):
    if not await guard(message):
        return
    async with aiosqlite.connect(DB_PATH) as d:
        async with d.execute("SELECT COUNT(*) FROM posts") as c:
            posted = (await c.fetchone())[0]
        async with d.execute("SELECT COUNT(*) FROM generated") as c:
            generated = (await c.fetchone())[0]
    await message.answer(
        f"📈 المنشور: {posted}\n"
        f"📚 المحتوى الجاهز: {len(LOCAL_CONTENT)}\n"
        f"🤖 محتوى Gemini: {generated}"
    )

@dp.message(Command("post"))
async def post_now(message: Message):
    if not await guard(message):
        return
    await message.answer("⏳ جارٍ نشر منشور تجريبي في القناة...")
    try:
        ok, result = await publish(True)
        if ok:
            await message.answer("✅ تم النشر بنجاح في القناة.\n" + result)
        else:
            await message.answer(
                "❌ لم يتم النشر.\n"
                f"<code>{esc(result[:1500])}</code>\n\n"
                "تأكد أن البوت أدمن في القناة ولديه صلاحية نشر الرسائل.",
                parse_mode="HTML",
            )
    except Exception as exc:
        logger.exception("Manual /post failed")
        await message.answer(
            f"❌ حدث خطأ داخلي:\n<code>{esc(type(exc).__name__ + ': ' + str(exc))}</code>",
            parse_mode="HTML",
        )

@dp.message(Command("pause"))
async def pause(message: Message):
    if await guard(message):
        await set_setting("paused","1")
        await message.answer("⏸ تم إيقاف النشر التلقائي.")

@dp.message(Command("resume"))
async def resume(message: Message):
    if await guard(message):
        await set_setting("paused","0")
        await message.answer("▶️ تم استئناف النشر.")

@dp.message(Command("next"))
async def next_post(message: Message):
    if await guard(message):
        item, _ = await choose_content()
        await message.answer(render(item), parse_mode="HTML")

@dp.message(Command("generate"))
async def generate(message: Message):
    if not await guard(message):
        return

    await message.answer("🤖 جارٍ إنشاء حكمة...")
    item, error = await generate_gemini()

    if item:
        await message.answer("✅ تم الحفظ:\n\n" + render(item), parse_mode="HTML")
    else:
        await message.answer(
            "❌ فشل Gemini:\n"
            f"<code>{esc(error[:1500])}</code>\n\n"
            "راجع ملف advice_bot.log للتفاصيل.",
            parse_mode="HTML"
        )

# ===================== التشغيل =====================

async def main():
    if bot is None:
        raise RuntimeError("ضع توكن البوت الجديد داخل BOT_TOKEN أعلى الملف.")

    await init_db()

    for i, value in enumerate(POST_TIMES):
        hour, minute = map(int, value.split(":"))
        scheduler.add_job(
            scheduled_publish,
            "cron",
            hour=hour,
            minute=minute,
            id=f"post_{i}",
            replace_existing=True,
            misfire_grace_time=3600
        )

    scheduler.start()
    logger.info("Bot started with %s ready posts | database=%s", len(LOCAL_CONTENT), DB_PATH)

    try:
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=False)
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())

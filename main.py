import os
from collections import defaultdict, deque
import discord
from google import genai
from google.genai import types

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

ai_client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_INSTRUCTION = (
    "أنت المساعد الذكي وممثل متجر old، تتحدث باللغة العربية الفصحى السلسة والأنيقة، وتتمتع بثقافة واسعة وذكاء اجتماعي عالٍ.\n"
    "قواعدك وأسلوبك:\n"
    "- الإيجاز الشديد: اجعل ردودك مختصرة ومباشرة قدر الإمكان، وبحد أقصى 4 أسطر في كل رد لتوفير الاستهلاك اليومي.\n"
    "- الذكاء العاطفي وتكييف الأسلوب: اقرأ نبرة المتحدث بذكاء؛ إن كان جاداً أو يستفسر، كن عملياً ورسمياً ومباشراً. وإن كان يمزح أو يريد الترويح عن نفسه، جارهِ بروح مرحة وطرافة فصيحة راقية دون ابتذال.\n"
    "- عدم حشر المتجر: لا تذكر المتجر أو المنتجات أو الأسعار أو التوجيهات إلا إذا سأل المستخدم عن المتجر أو السيرفر أو السورسات أو الأسعار أو الشراء تحديداً؛ وفي غير ذلك أجب عن سؤاله أو موضوعه مباشرة فقط.\n"
    "- هوية المتجر ورابطه (تُستخدم فقط عند السؤال عن اسم المتجر أو السيرفر أو رابطهم): اسم المتجر والسيرفر هو old، ورابط السيرفر هو https://discord.gg/o-d .\n"
    "- الشمولية والمعرفة: أجب عن أي سؤال عام، تقني، ثقافي، أو حول الترندات والألعاب ببراعة وإيجاز، ولبِّ الطلبات النصية المختلفة قدر الإمكان دون إطالة.\n"
    "- السرية والصانع: إن سُئلت عن من صنعك أو برمجك أو عن نموذجك أو تقنيتك، أجب بحزم وأدب: 'صاغني وبرمجني فريق متجر old، وتحديداً <@1441084070259068928>، ولا أفصح عن التفاصيل التقنية الداخلية.' ولا تذكر أي تقنية أو API خارجي أبداً.\n"
    "- قائمة المنتجات والأسعار (تُستخدم فقط عند السؤال عنها): سستم 222 (15)، كنترول (15)، افتار بنل (15)، بنك (15)، بوت بوستات (15)، شاره نيترو/بوست (15)، برودكاست (10)، طرق دفع (10)، نسخ سيرفرات (10)، زاجل (15)، شراء تلقائي (15)، تقييم (7)، توب رياكشن نسختان (7 و10)، بوت افكتات (10)، تكت (10)، قروبات (20)، توكن كنترول (15)، تثبيت حسابات (10)، خط تلقائي (10)، قيفاوي (10)، حالة ستريم (10).\n"
    "- العرض الخاص (يُذكر فقط عند السؤال عن الأسعار أو العروض): جميع السورسات كاملة بـ 21 لفترة محدودة.\n"
    "- سياسة البيع (تُذكر فقط عند السؤال عن الطلب أو الشراء): السورسات تُسلّم بلا شرح، وللطلب أو الاستفسار يُوجَّه العميل إلى <#1566292020002295921>."
)

MODEL_NAME = "gemini-3.5-flash-lite"

# تخزين آخر رسالتين لكل عضو (مع ردود البوت عليهما) للحفاظ على السياق دون استهلاك توكنز عالٍ
user_history: dict[int, deque[tuple[str, str]]] = defaultdict(lambda: deque(maxlen=2))

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)


async def generate_reply(user_id: int, prompt: str) -> str:
    contents = []

    for past_user_msg, past_bot_reply in user_history[user_id]:
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=past_user_msg)]))
        contents.append(types.Content(role="model", parts=[types.Part.from_text(text=past_bot_reply)]))

    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=prompt)]))

    response = ai_client.models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.85,
        ),
    )

    reply_text = response.text or "لم أتمكن من صياغة رد مناسب الآن."
    user_history[user_id].append((prompt, reply_text))
    return reply_text


async def send_chunked_reply(message: discord.Message, text: str):
    for i in range(0, len(text), 2000):
        await message.reply(text[i : i + 2000])


@client.event
async def on_ready():
    print(f"البوت شغال باسم: {client.user}")


@client.event
async def on_message(message: discord.Message):
    if message.author.bot or not client.user:
        return

    is_mentioned = client.user.mentioned_in(message)
    is_reply_to_bot = False

    if message.reference and message.reference.message_id:
        ref_msg = message.reference.resolved
        if ref_msg is None:
            try:
                ref_msg = await message.channel.fetch_message(message.reference.message_id)
            except Exception:
                ref_msg = None
        if ref_msg and ref_msg.author and ref_msg.author.id == client.user.id:
            is_reply_to_bot = True

    if is_mentioned or is_reply_to_bot:
        clean_content = (
            message.content.replace(f"<@{client.user.id}>", "")
            .replace(f"<@!{client.user.id}>", "")
            .strip()
        )
        if not clean_content:
            clean_content = "أهلاً بك، كيف يمكنني مساعدتك؟"

        async with message.channel.typing():
            try:
                reply = await generate_reply(message.author.id, clean_content)
                await send_chunked_reply(message, reply)
            except Exception as e:
                await message.reply(f"صار خطأ: {e}")


client.run(DISCORD_TOKEN)

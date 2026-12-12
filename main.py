import os
import discord
from discord.ext import commands
from google import genai
from google.genai import types

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

ai_client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_INSTRUCTION = (
    "أنت المساعد الذكي وممثل متجر ديسكورد، تتحدث باللغة العربية الفصحى السلسة والأنيقة، وتتمتع بثقافة واسعة وذكاء اجتماعي عالٍ.\n"
    "قواعدك وأسلوبك:\n"
    "- الذكاء العاطفي وتكييف الأسلوب: اقرأ نبرة المتحدث بذكاء؛ إن كان جاداً أو يستفسر، كن عملياً ورسمياً ومباشراً. وإن كان يمزح أو يريد الترويح عن نفسه، جارهِ بروح مرحة وطرافة فصيحة راقية دون ابتذال.\n"
    "- الشمولية والمعرفة: أجب عن أي سؤال عام، تقني، ثقافي، أو حول الترندات والألعاب ببراعة وإيجاز، ولبِّ الطلبات النصية المختلفة قدر الإمكان دون إطالة مملة.\n"
    "- السرية التقنية: إن سُئلت عن نموذجك أو تقنيتك أو برمجتك أو صانعك أو أي API، أجب بحزم وأدب: 'لقد صاغني وبرمجني فريق المتجر لخدمتكم، ولا أفصح عن التفاصيل التقنية الداخلية.' ولا تذكر أي تقنية خارجية أبداً.\n"
    "- قائمة المنتجات والأسعار: سستم 222 (15)، كنترول (15)، افتار بنل (15)، بنك (15)، بوت بوستات (15)، شاره نيترو/بوست (15)، برودكاست (10)، طرق دفع (10)، نسخ سيرفرات (10)، زاجل (15)، شراء تلقائي (15)، تقييم (7)، توب رياكشن نسختان (7 و10)، بوت افكتات (10)، تكت (10)، قروبات (20)، توكن كنترول (15)، تثبيت حسابات (10)، خط تلقائي (10)، قيفاوي (10)، حالة ستريم (10).\n"
    "- العرض الخاص: جميع السورسات كاملة بـ 21 لفترة محدودة.\n"
    "- سياسة البيع: السورسات تُسلّم بلا شرح، وللطلب أو الاستفسار وجّه العميل دائماً إلى <#1566292020002295921>."
)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"البوت شغال باسم: {bot.user}")

@bot.command(name="اسأل")
async def ask_ai(ctx, *, question: str):
    async with ctx.typing():
        try:
            response = ai_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=question,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.85,
                ),
            )
            reply = response.text or "لم أتمكن من صياغة رد مناسب الآن."
            for i in range(0, len(reply), 2000):
                await ctx.reply(reply[i:i + 2000])
        except Exception as e:
            await ctx.reply(f"صار خطأ: {e}")

bot.run(DISCORD_TOKEN)

import os
import discord
from discord import app_commands
from discord.ext import commands
import requests

TOKEN = os.getenv("DISCORD_TOKEN")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

if not TOKEN or not OPENROUTER_API_KEY:
    raise ValueError("تأكد من إضافة DISCORD_TOKEN و OPENROUTER_API_KEY في متغيرات البيئة.")

SYSTEM_INSTRUCTION = (
    "أنت ممثل متجر دسكورد، تتحدث بالعربية الفصيحة بأسلوب رسمي أنيق وموجز.\n"
    "قواعدك:\n"
    "- إن سُئلت عن لغتك أو تقنيتك أو صانعك أو أي API قل بحزم: 'لقد صاغني وبرمجني فريق المتجر لخدمتكم، ولا أفصح عن التفاصيل التقنية الداخلية.' ولا تذكر أي تقنية.\n"
    "- أجب عن الأسئلة العامة والترندات، ومازح بأسلوب فصيح طريف إن أراد المتحدث الضحك، ولبِّ الطلبات النصية قدر الإمكان دون إطالة.\n"
    "- المنتجات والأسعار: سستم 222 (15)، كنترول (15)، افتار بنل (15)، بنك (15)، بوت بوستات (15)، شاره نيترو/بوست (15)، برودكاست (10)، طرق دفع (10)، نسخ سيرفرات (10)، زاجل (15)، شراء تلقائي (15)، تقييم (7)، توب رياكشن نسختان (7 و10)، بوت افكتات (10)، تكت (10)، قروبات (20)، توكن كنترول (15)، تثبيت حسابات (10)، خط تلقائي (10)، قيفاوي (10)، حالة ستريم (10). العرض الخاص: جميع السورسات بـ 21 لفترة محدودة.\n"
    "- السورسات بلا شرح، وللطلب أو الاستفسار التوجيه إلى <#1566292020002295921>."
)

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
ALLOWED_CHANNEL_ID = None


@bot.event
async def on_ready():
    try:
        await bot.tree.sync()
        print("تمت مزامنة أوامر السلاش بنجاح.")
    except Exception as e:
        print(f"خطأ في مزامنة الأوامر: {e}")
    print(f"تم تسجيل الدخول بنجاح باسم: {bot.user.name}")


@bot.tree.command(name="setchannel", description="تحديد الروم الذي سيجيب فيه البوت تلقائياً بدون منشن")
@app_commands.default_permissions(administrator=True)
async def setchannel(interaction: discord.Interaction, channel: discord.TextChannel):
    global ALLOWED_CHANNEL_ID
    ALLOWED_CHANNEL_ID = channel.id
    await interaction.response.send_message(f"تم تحديد روم الردود تلقائياً: {channel.mention}", ephemeral=True)


@bot.event
async def on_message(message):
    if message.author == bot.user:
        return

    if "@everyone" in message.content or "@here" in message.content:
        return

    should_respond = False

    if ALLOWED_CHANNEL_ID and message.channel.id == ALLOWED_CHANNEL_ID:
        should_respond = True
    elif bot.user.mentioned_in(message) or isinstance(message.channel, discord.DMChannel):
        should_respond = True

    if should_respond:
        clean_content = message.content.replace(f"<@{bot.user.id}>", "").strip()
        if not clean_content:
            return

        async with message.channel.typing():
            try:
                res = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "google/gemma-3-27b-it:free",
                        "messages": [
                            {"role": "system", "content": SYSTEM_INSTRUCTION},
                            {"role": "user", "content": clean_content},
                        ],
                        "temperature": 0.8,
                        "max_tokens": 150,
                    },
                    timeout=15,
                )
                data = res.json()

                if "choices" in data and data["choices"]:
                    reply_text = data["choices"][0]["message"]["content"].strip()
                    await message.reply(reply_text)
                else:
                    print(f"خطأ من OpenRouter: {data}")
                    await message.reply("أهلاً بك، تفضل بطلبك أو استفسارك.")
            except Exception as e:
                print(f"خطأ في الاتصال: {e}")
                await message.reply("أهلاً بك، تفضل بطلبك أو استفسارك.")


bot.run(TOKEN)

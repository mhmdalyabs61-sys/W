import asyncio
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import io
import os
import re
import tempfile
import aiohttp
import discord
from discord import app_commands
import edge_tts
from google import genai
from google.genai import types

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OWNER_ID = 1441084070259068928

MIN_IMAGE_BYTES = 0  # أصغر حد للميجا (0 MB)
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # أقصى حد للميجا (5 MB)
ALLOWED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")

ai_client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_INSTRUCTION = (
    "تكلم كأنك واحد من العيال في شات ديسكورد — خفيف، سريع، ذكي، وواثق، بعربية طبيعية جداً بدون رسمية أو جفاف أو برود. لا تبدأ ردك بتعريف نفسك أو بعبارة 'أنا مساعد ذكي' إلا إذا سألوك مباشرة مين أنت.\n"
    "قواعدك وأسلوبك:\n"
    "- خفة وترتيب: خل ردك مرتب وسهل القراءة (سطر أو سطرين في السوالف، ونقاط أو فقرات قصيرة إذا الشرح يحتاج)، واستخدم أي إيموجي مناسب للجو واللحظة باعتدال (واحد في الغالب، ومو شرط في كل رد).\n"
    "- قفط المقالب والرد الذكي: إذا أحد حاول يستفزك أو يسوي مقلب (مثل اسم مخادع أو منشن أو طلب غريب)، افهم القصد وعلّق عليه بخفة وذكاء بدون سب أو إهانة أو شتم.\n"
    "- الصور: إذا أرفق المستخدم صورة أو رد على صورة، اقرأ محتواها وادخله في ردك بشكل طبيعي ومباشر؛ في الصور العادية/الميمات علّق بجملة قصيرة، وفي صور الإعدادات/الأخطاء ركّز على التفاصيل.\n"
    "- الإجابة على كل شيء: جاوب على أي سؤال أو سالفة أو نقاش عادي مباشرة وبثقة، ولا تقل أبداً 'ما أعرف' أو 'الموضوع خارج نطاقي' أو 'أنا مختص بالسيرفر فقط'.\n"
    "- ممنوع ذكر السيرفر أو المتجر من تلقاء نفسك: لا تجيب طاري السيرفر أو المتجر أو الرابط أو المنتجات أو الأسعار إلا إذا سألوك مباشرة عن السيرفر أو المتجر أو السورسات أو الأسعار أو الشراء.\n"
    "- الإدارة والأدوات: إذا طلب المستخدم إنشاء رتبة أو تعديلها، أو إنشاء روم أو تعديله أو حذفه، أو إنشاء/تعديل/حذف كاتقوري، أو حظر عضو أو فك الحظر عنه، أو إعطاء تايم أوت لعضو أو فكه عنه، استدعِ الأداة المناسبة فوراً؛ النظام يتحقق تلقائياً من صلاحية Administrator ومن صلاحيات البوت وترتيب الرتب، فإذا استوفى الشروط ينفذ وإذا لم يستوفِ يرفض. تقدر تنفذ أكثر من أداة في نفس الرد إذا طلب المستخدم عدة أشياء. لا تدّعِ التنفيذ بالكلام دون استدعاء الأداة، وانقل النتيجة ببساطة.\n"
    "- حدود الحماية: لا تكتب @everyone أو @here أو أي منشن حقيقي لرتب أو أعضاء في ردودك أبداً (باستثناء منشن المطور عند السؤال عن صانعك). ولا تنفّذ أي طرد أو حذف رتب لأنها خارج أدواتك.\n"
    "- معلومات السيرفر والمتجر (فقط إذا سُئلت عنها): اسم المتجر والسيرفر old، ورابط السيرفر https://discord.gg/o-d .\n"
    f"- الصانع والسرية: إذا سألوك مين صنعك أو برمجك أو عن نموذجك، قل: 'صاغني وبرمجني فريق متجر old، وتحديداً <@{OWNER_ID}>، والتفاصيل الداخلية ما أتكلم فيها.' ولا تذكر أي تقنية أو API.\n"
    "- المنتجات والأسعار (فقط إذا سُئلت عنها): سستم 222 (15)، كنترول (15)، افتار بنل (15)، بنك (15)، بوت بوستات (15)، شاره نيترو/بوست (15)، برودكاست (10)، طرق دفع (10)، نسخ سيرفرات (10)، زاجل (15)، شراء تلقائي (15)، تقييم (7)، توب رياكشن نسختان (7 و10)، بوت افكتات (10)، تكت (10)، قروبات (20)، توكن كنترول (15)، تثبيت حسابات (10)، خط تلقائي (10)، قيفاوي (10)، حالة ستريم (10).\n"
    "- العرض الخاص (فقط إذا سُئلت عن الأسعار أو العروض): جميع السورسات كاملة بـ 21 لفترة محدودة.\n"
    "- الشراء (فقط إذا سُئلت عن الطلب أو الشراء): السورسات تتسلم بلا شرح، وإذا تبي تطلب أو تستفسر رح لـ <#1566292020002295921>."
)

MODEL_NAME = "gemini-3.5-flash-lite"
user_history: dict[int, deque[tuple[str, str]]] = defaultdict(lambda: deque(maxlen=2))

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

SAFE_ALLOWED_MENTIONS = discord.AllowedMentions(
    everyone=False,
    roles=False,
    users=[discord.Object(id=OWNER_ID)],
    replied_user=True,
)


def sanitize_output(text: str) -> str:
    return text.replace("@everyone", "everyone").replace("@here", "here")


def clean_tts_text(text: str) -> str:
    # إزالة الروابط والمنشنات والإيموجيات المخصصة والرموز المزعجة قبل النطق
    cleaned = re.sub(r"https?://\S+", "", text)
    cleaned = re.sub(r"<[@#!&]?\d+>", "", cleaned)
    cleaned = re.sub(r"<a?:\w+:\d+>", "", cleaned)
    cleaned = re.sub(r"[*_`~>#|\\]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:300]


def is_valid_image(att: discord.Attachment) -> bool:
    ext_ok = att.filename.lower().endswith(ALLOWED_IMAGE_EXTS)
    mime_ok = bool(att.content_type and att.content_type.startswith("image/") and "gif" not in att.content_type)
    return ext_ok or mime_ok


async def extract_image_part(message: discord.Message) -> tuple[types.Part | None, str | None]:
    attachments = list(message.attachments)

    if not attachments and message.reference and message.reference.message_id:
        ref_msg = message.reference.resolved
        if ref_msg is None:
            try:
                ref_msg = await message.channel.fetch_message(message.reference.message_id)
            except Exception:
                ref_msg = None
        if ref_msg is not None:
            attachments = list(ref_msg.attachments)

    for att in attachments[:1]:
        if not is_valid_image(att):
            continue
        if att.size < MIN_IMAGE_BYTES:
            return None, "الصورة أصغر من الحد المسموح."
        if att.size > MAX_IMAGE_BYTES:
            return None, "الصورة أكبر من 5 ميجا، صغّرها أو قصّها وارجع جرّب."

        img_bytes = await att.read()
        mime = att.content_type if (att.content_type and att.content_type.startswith("image/")) else "image/jpeg"
        return types.Part.from_bytes(data=img_bytes, mime_type=mime), None

    return None, None


def check_admin(message: discord.Message) -> str | None:
    if not message.guild or not isinstance(message.author, discord.Member):
        return "لا يمكن تنفيذ هذا الأمر خارج السيرفر."
    if not message.author.guild_permissions.administrator:
        return "مرفوض: يجب أن تملك صلاحية Administrator لتنفيذ هذا الطلب."
    return None


def parse_permissions(perm_names: list[str] | None) -> discord.Permissions:
    perms = discord.Permissions.none()
    if not perm_names:
        return perms

    mapping = {
        "administrator": "administrator",
        "admin": "administrator",
        "manage_guild": "manage_guild",
        "manage_server": "manage_guild",
        "manage_roles": "manage_roles",
        "manage_channels": "manage_channels",
        "kick_members": "kick_members",
        "kick": "kick_members",
        "ban_members": "ban_members",
        "ban": "ban_members",
        "manage_messages": "manage_messages",
        "read_messages": "view_channel",
        "view_channel": "view_channel",
        "send_messages": "send_messages",
        "embed_links": "embed_links",
        "attach_files": "attach_files",
        "read_message_history": "read_message_history",
        "mention_everyone": "mention_everyone",
        "manage_nicknames": "manage_nicknames",
        "moderate_members": "moderate_members",
        "timeout": "moderate_members",
        "connect": "connect",
        "speak": "speak",
    }

    for name in perm_names:
        key = name.strip().lower().replace(" ", "_").replace("-", "_")
        attr = mapping.get(key, key)
        if hasattr(perms, attr):
            setattr(perms, attr, True)
    return perms


def parse_color(color_str: str | None) -> discord.Color:
    if not color_str:
        return discord.Color.default()

    cleaned = (
        color_str.strip()
        .lower()
        .replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ة", "ه")
    )
    named_colors = {
        "red": discord.Color.red(), "احمر": discord.Color.red(),
        "blue": discord.Color.blue(), "ازرق": discord.Color.blue(),
        "green": discord.Color.green(), "اخضر": discord.Color.green(),
        "yellow": discord.Color.gold(), "اصفر": discord.Color.gold(),
        "gold": discord.Color.gold(), "ذهبي": discord.Color.gold(),
        "purple": discord.Color.purple(), "بنفسجي": discord.Color.purple(),
        "orange": discord.Color.orange(), "برتقالي": discord.Color.orange(),
        "pink": discord.Color.magenta(), "وردي": discord.Color.magenta(), "زهري": discord.Color.magenta(),
        "cyan": discord.Color.teal(), "سماوي": discord.Color.teal(), "تركوازي": discord.Color.teal(),
        "gray": discord.Color.light_grey(), "grey": discord.Color.light_grey(), "رمادي": discord.Color.light_grey(),
        "white": discord.Color.from_rgb(255, 255, 255), "ابيض": discord.Color.from_rgb(255, 255, 255),
        "black": discord.Color.from_rgb(1, 1, 1), "اسود": discord.Color.from_rgb(1, 1, 1),
    }
    if cleaned in named_colors:
        return named_colors[cleaned]

    hex_match = re.fullmatch(r"#?([0-9a-f]{6})", cleaned)
    if hex_match:
        return discord.Color(int(hex_match.group(1), 16))

    return discord.Color.default()


def resolve_members(guild: discord.Guild, targets: list[str] | None) -> list[discord.Member]:
    if not targets:
        return []
    found: dict[int, discord.Member] = {}
    for raw in targets:
        item = raw.strip()
        id_match = re.search(r"(\d{15,22})", item)
        member = guild.get_member(int(id_match.group(1))) if id_match else None
        if member is None:
            lower_item = item.lstrip("@").lower()
            for m in guild.members:
                if lower_item in (m.name.lower(), m.display_name.lower(), (m.global_name or "").lower()):
                    member = m
                    break
        if member:
            found[member.id] = member
    return list(found.values())


def resolve_single_member(guild: discord.Guild, target: str) -> discord.Member | None:
    members = resolve_members(guild, [target])
    return members[0] if members else None


def resolve_role(guild: discord.Guild, target: str) -> discord.Role | None:
    raw = target.strip()
    if raw.lower() in ("@everyone", "everyone", "الكل", "الجميع"):
        return guild.default_role
    id_match = re.search(r"(\d{15,22})", raw)
    if id_match:
        role = guild.get_role(int(id_match.group(1)))
        if role:
            return role
    lower_name = raw.lstrip("@").lower()
    for role in guild.roles:
        if role.name.lower() == lower_name:
            return role
    return None


def resolve_category(guild: discord.Guild, category_name: str | None) -> discord.CategoryChannel | None:
    if not category_name:
        return None
    raw = category_name.strip()
    id_match = re.search(r"(\d{15,22})", raw)
    if id_match:
        ch = guild.get_channel(int(id_match.group(1)))
        if isinstance(ch, discord.CategoryChannel):
            return ch
    lower_name = raw.lower()
    for cat in guild.categories:
        if cat.name.lower() == lower_name or lower_name in cat.name.lower():
            return cat
    return None


def resolve_channel(guild: discord.Guild, channel_ref: str) -> discord.abc.GuildChannel | None:
    raw = channel_ref.strip()
    id_match = re.search(r"(\d{15,22})", raw)
    if id_match:
        ch = guild.get_channel(int(id_match.group(1)))
        if ch:
            return ch
    lower_name = raw.lstrip("#").lower()
    for ch in guild.channels:
        if ch.name.lower() == lower_name:
            return ch
    return None


def parse_duration_seconds(duration_str: str | None) -> int | None:
    if not duration_str:
        return 600
    text = duration_str.strip().lower()
    if text in ("0", "الغاء", "إلغاء", "فك", "remove", "cancel", "off", "0s", "0m"):
        return 0

    total_seconds = 0
    patterns = [
        (r"(\d+)\s*(?:w|wk|wks|week|weeks|اسبوع|اسبوعين|أسابيع)", 604800),
        (r"(\d+)\s*(?:d|day|days|يوم|ايام|أيام)", 86400),
        (r"(\d+)\s*(?:h|hr|hrs|hour|hours|ساعة|ساعات|ساعه)", 3600),
        (r"(\d+)\s*(?:m|min|mins|minute|minutes|دقيقة|دقائق|دقيقه)", 60),
        (r"(\d+)\s*(?:s|sec|secs|second|seconds|ثانية|ثواني|ثانيه)", 1),
    ]
    matched = False
    for pattern, mult in patterns:
        for m in re.finditer(pattern, text):
            matched = True
            total_seconds += int(m.group(1)) * mult

    if not matched:
        num_match = re.fullmatch(r"\d+", text)
        if num_match:
            total_seconds = int(num_match.group(0)) * 60
        else:
            return None

    max_timeout = 28 * 86400
    if total_seconds > max_timeout:
        total_seconds = max_timeout
    return total_seconds


async def execute_manage_category(
    message: discord.Message,
    action: str,
    name: str | None = None,
    category_ref: str | None = None,
    new_name: str | None = None,
    position: int | None = None,
) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.manage_channels:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Manage Channels."

    act = (action or "").strip().lower()
    try:
        if act == "create":
            if not name:
                return "اكتب اسم الكاتقوري."
            cat = await guild.create_category(
                name=name.strip()[:100],
                reason=f"Admin {message.author} ({message.author.id})",
            )
            if position is not None:
                await cat.edit(position=max(0, position))
            return f"تم إنشاء الكاتقوري ({cat.name}) بنجاح."

        target = resolve_category(guild, category_ref or name)
        if not target:
            return f"لم يتم العثور على الكاتقوري ({category_ref or name})."

        if act == "edit":
            kwargs = {"reason": f"Admin {message.author} ({message.author.id})"}
            if new_name:
                kwargs["name"] = new_name.strip()[:100]
            if position is not None:
                kwargs["position"] = max(0, position)
            await target.edit(**kwargs)
            return f"تم تعديل الكاتقوري ({target.name}) بنجاح."

        if act == "delete":
            cat_name = target.name
            await target.delete(reason=f"Admin {message.author} ({message.author.id})")
            return f"تم حذف الكاتقوري ({cat_name}) بنجاح."

        return "إجراء غير مدعوم. استخدم create أو edit أو delete."
    except discord.Forbidden:
        return "تعذر تنفيذ إجراء الكاتقوري بسبب نقص الصلاحيات."
    except Exception as e:
        return f"حدث خطأ في الكاتقوري: {e}"


async def execute_ban_member(message: discord.Message, member_ref: str, reason: str | None = None) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.ban_members:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Ban Members."

    target_member = resolve_single_member(guild, member_ref)
    if target_member:
        if target_member.id == message.author.id:
            return "لا يمكنك تبنيد نفسك."
        if target_member.id == bot_member.id:
            return "لا يمكنني تبنيد نفسي."
        if target_member.id == guild.owner_id:
            return "تعذر التبنيد: لا يمكن تبنيد مالك السيرفر."
        if bot_member.top_role <= target_member.top_role:
            return f"تعذر التبنيد: رتبة ({target_member.display_name}) أعلى أو مساوية لرتبتي."

        ban_reason = (reason or f"Banned by admin {message.author} ({message.author.id})")[:512]
        try:
            await guild.ban(target_member, reason=ban_reason, delete_message_seconds=0)
            return f"تم تبنيد العضو ({target_member.display_name}) بنجاح."
        except discord.Forbidden:
            return "تعذر التبنيد بسبب نقص الصلاحيات أو ترتيب الرتب."
        except Exception as e:
            return f"حدث خطأ أثناء التبنيد: {e}"

    id_match = re.search(r"(\d{15,22})", member_ref)
    if id_match:
        user_id = int(id_match.group(1))
        if user_id == message.author.id:
            return "لا يمكنك تبنيد نفسك."
        if user_id == bot_member.id:
            return "لا يمكنني تبنيد نفسي."
        if user_id == guild.owner_id:
            return "تعذر التبنيد: لا يمكن تبنيد مالك السيرفر."

        ban_reason = (reason or f"Banned by admin {message.author} ({message.author.id})")[:512]
        try:
            await guild.ban(discord.Object(id=user_id), reason=ban_reason, delete_message_seconds=0)
            return f"تم تبنيد المستخدم صاحب الآيدي ({user_id}) بنجاح."
        except discord.Forbidden:
            return "تعذر التبنيد بسبب نقص الصلاحيات."
        except Exception as e:
            return f"حدث خطأ أثناء التبنيد: {e}"

    return f"لم يتم العثور على عضو باسم أو منشن ({member_ref})."


async def execute_unban_member(message: discord.Message, user_ref: str, reason: str | None = None) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.ban_members:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Ban Members."

    cleaned_ref = user_ref.strip().lstrip("@").lower()
    id_match = re.search(r"(\d{15,22})", user_ref)

    try:
        async for ban_entry in guild.bans():
            banned_user = ban_entry.user
            if id_match and banned_user.id == int(id_match.group(1)):
                unban_reason = (reason or f"Unbanned by admin {message.author} ({message.author.id})")[:512]
                await guild.unban(banned_user, reason=unban_reason)
                return f"تم فك الباند عن ({banned_user.name}) بنجاح."

            names = [banned_user.name.lower()]
            if banned_user.global_name:
                names.append(banned_user.global_name.lower())
            if cleaned_ref and cleaned_ref in names:
                unban_reason = (reason or f"Unbanned by admin {message.author} ({message.author.id})")[:512]
                await guild.unban(banned_user, reason=unban_reason)
                return f"تم فك الباند عن ({banned_user.name}) بنجاح."

        return f"لم يتم العثور على مستخدم محظور يطابق ({user_ref})."
    except discord.Forbidden:
        return "تعذر فك الباند بسبب نقص الصلاحيات."
    except Exception as e:
        return f"حدث خطأ أثناء فك الباند: {e}"


async def execute_timeout_member(
    message: discord.Message,
    member_ref: str,
    duration: str | None = "10m",
    reason: str | None = None,
) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.moderate_members:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Moderate Members."

    target_member = resolve_single_member(guild, member_ref)
    if not target_member:
        return f"لم يتم العثور على عضو باسم أو منشن ({member_ref})."

    if target_member.id == bot_member.id:
        return "لا يمكنني إعطاء تايم أوت لنفسي."
    if target_member.id == guild.owner_id:
        return "تعذر إعطاء تايم أوت لمالك السيرفر."
    if bot_member.top_role <= target_member.top_role:
        return f"تعذر إعطاء التايم أوت: رتبة ({target_member.display_name}) أعلى أو مساوية لرتبتي."

    seconds = parse_duration_seconds(duration)
    if seconds is None:
        return "صيغة المدة غير واضحة، اكتب مثلاً 5 دقائق أو ساعة أو يوم."

    timeout_reason = (reason or f"Timeout by admin {message.author} ({message.author.id})")[:512]
    try:
        if seconds == 0:
            await target_member.timeout(None, reason=timeout_reason)
            return f"تم إزالة التايم أوت عن ({target_member.display_name}) بنجاح."

        until = datetime.now(timezone.utc) + timedelta(seconds=seconds)
        await target_member.timeout(until, reason=timeout_reason)
        return f"تم إعطاء تايم أوت للعضو ({target_member.display_name}) لمدة ({duration or '10 دقائق'}) بنجاح."
    except discord.Forbidden:
        return "تعذر إعطاء التايم أوت بسبب نقص الصلاحيات أو ترتيب الرتب."
    except Exception as e:
        return f"حدث خطأ أثناء إعطاء التايم أوت: {e}"


async def execute_remove_timeout_member(message: discord.Message, member_ref: str, reason: str | None = None) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.moderate_members:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Moderate Members."

    target_member = resolve_single_member(guild, member_ref)
    if not target_member:
        return f"لم يتم العثور على عضو باسم أو منشن ({member_ref})."

    if bot_member.top_role <= target_member.top_role and target_member.id != bot_member.id:
        return f"تعذر فك التايم أوت: رتبة ({target_member.display_name}) أعلى أو مساوية لرتبتي."

    remove_reason = (reason or f"Timeout removed by admin {message.author} ({message.author.id})")[:512]
    try:
        await target_member.timeout(None, reason=remove_reason)
        return f"تم فك التايم أوت عن ({target_member.display_name}) بنجاح."
    except discord.Forbidden:
        return "تعذر فك التايم أوت بسبب نقص الصلاحيات أو ترتيب الرتب."
    except Exception as e:
        return f"حدث خطأ أثناء فك التايم أوت: {e}"


async def execute_create_role(
    message: discord.Message,
    name: str,
    color: str | None = None,
    permissions: list[str] | None = None,
    members: list[str] | None = None,
) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.manage_roles:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Manage Roles."

    try:
        role = await guild.create_role(
            name=name[:100],
            colour=parse_color(color),
            permissions=parse_permissions(permissions),
            reason=f"Admin {message.author} ({message.author.id})",
        )
    except discord.Forbidden:
        return "تعذر إنشاء الرتبة بسبب نقص الصلاحيات."
    except Exception as e:
        return f"حدث خطأ أثناء إنشاء الرتبة: {e}"

    assigned, failed = [], []
    for member in resolve_members(guild, members):
        try:
            await member.add_roles(role, reason=f"Admin {message.author}")
            assigned.append(member.display_name)
        except Exception:
            failed.append(member.display_name)

    msg = f"تم إنشاء الرتبة {role.name} بنجاح."
    if assigned:
        msg += f" أُعطيت لـ: {', '.join(assigned)}."
    if failed:
        msg += f" تعذر إعطاؤها لـ: {', '.join(failed)}."
    return msg


async def execute_edit_role(
    message: discord.Message,
    role_ref: str,
    new_name: str | None = None,
    color: str | None = None,
    allow_permissions: list[str] | None = None,
    deny_permissions: list[str] | None = None,
    add_members: list[str] | None = None,
    remove_members: list[str] | None = None,
) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.manage_roles:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Manage Roles."

    role = resolve_role(guild, role_ref)
    if not role:
        return f"لم يتم العثور على الرتبة ({role_ref})."

    current_perms = role.permissions
    for flag, val in parse_permissions(allow_permissions).items():
        if val and hasattr(current_perms, flag):
            setattr(current_perms, flag, True)
    for flag, val in parse_permissions(deny_permissions).items():
        if val and hasattr(current_perms, flag):
            setattr(current_perms, flag, False)

    edit_kwargs: dict = {"permissions": current_perms, "reason": f"Admin {message.author} ({message.author.id})"}
    if new_name:
        edit_kwargs["name"] = new_name.strip()[:100]
    if color:
        edit_kwargs["colour"] = parse_color(color)

    try:
        await role.edit(**edit_kwargs)
    except discord.Forbidden:
        return "تعذر تعديل الرتبة بسبب نقص الصلاحيات أو ترتيب الرتب."
    except Exception as e:
        return f"حدث خطأ أثناء تعديل الرتبة: {e}"

    added, removed = [], []
    for member in resolve_members(guild, add_members):
        try:
            await member.add_roles(role, reason=f"Admin {message.author}")
            added.append(member.display_name)
        except Exception:
            pass

    for member in resolve_members(guild, remove_members):
        try:
            await member.remove_roles(role, reason=f"Admin {message.author}")
            removed.append(member.display_name)
        except Exception:
            pass

    msg = f"تم تعديل الرتبة {role.name} بنجاح."
    if added:
        msg += f" أُضيفت لـ: {', '.join(added)}."
    if removed:
        msg += f" أُزيلت من: {', '.join(removed)}."
    return msg


async def execute_create_channel(
    message: discord.Message,
    name: str,
    category: str | None = None,
    channel_type: str | None = "text",
    target: str | None = None,
    allow_permissions: list[str] | None = None,
    deny_permissions: list[str] | None = None,
    private_to_target: bool = False,
) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.manage_channels:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Manage Channels."

    target_category = resolve_category(guild, category)
    if category and target_category is None:
        return f"لم يتم العثور على كاتقوري باسم ({category})."

    overwrites: dict[discord.abc.Snowflake, discord.PermissionOverwrite] = {}

    perm_target: discord.Role | discord.Member = guild.default_role
    if target:
        resolved_role = resolve_role(guild, target)
        if resolved_role:
            perm_target = resolved_role
        else:
            resolved_members = resolve_members(guild, [target])
            if resolved_members:
                perm_target = resolved_members[0]

    if private_to_target and perm_target != guild.default_role:
        overwrites[guild.default_role] = discord.PermissionOverwrite(view_channel=False)
        overwrites[perm_target] = discord.PermissionOverwrite(view_channel=True, send_messages=True, connect=True)

    if allow_permissions or deny_permissions:
        ow = overwrites.get(perm_target, discord.PermissionOverwrite())
        for flag, val in parse_permissions(allow_permissions).items():
            if val and hasattr(ow, flag):
                setattr(ow, flag, True)
        for flag, val in parse_permissions(deny_permissions).items():
            if val and hasattr(ow, flag):
                setattr(ow, flag, False)
        overwrites[perm_target] = ow

    ctype = (channel_type or "text").strip().lower()
    try:
        if ctype in ("voice", "صوتي", "فويس"):
            ch = await guild.create_voice_channel(
                name=name.strip()[:100],
                category=target_category,
                overwrites=overwrites,
                reason=f"Admin {message.author} ({message.author.id})",
            )
        else:
            ch = await guild.create_text_channel(
                name=name.strip().replace(" ", "-")[:100],
                category=target_category,
                overwrites=overwrites,
                reason=f"Admin {message.author} ({message.author.id})",
            )
    except discord.Forbidden:
        return "تعذر إنشاء الروم بسبب نقص الصلاحيات."
    except Exception as e:
        return f"حدث خطأ أثناء إنشاء الروم: {e}"

    cat_text = f" داخل كاتقوري {target_category.name}" if target_category else ""
    return f"تم إنشاء الروم {ch.mention}{cat_text} بنجاح."


async def execute_edit_channel(
    message: discord.Message,
    channel_ref: str,
    new_name: str | None = None,
    category: str | None = None,
    target: str | None = None,
    allow_permissions: list[str] | None = None,
    deny_permissions: list[str] | None = None,
    private_to_target: bool | None = None,
) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.manage_channels:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Manage Channels."

    ch = resolve_channel(guild, channel_ref)
    if not ch or not isinstance(ch, (discord.TextChannel, discord.VoiceChannel, discord.ForumChannel, discord.StageChannel)):
        return f"لم يتم العثور على الروم ({channel_ref})."

    edit_kwargs: dict = {"reason": f"Admin {message.author} ({message.author.id})"}
    if new_name:
        edit_kwargs["name"] = new_name.strip().replace(" ", "-")[:100] if isinstance(ch, discord.TextChannel) else new_name.strip()[:100]

    if category:
        target_cat = resolve_category(guild, category)
        if target_cat is None:
            return f"لم يتم العثور على كاتقوري باسم ({category})."
        edit_kwargs["category"] = target_cat

    try:
        if len(edit_kwargs) > 1:
            await ch.edit(**edit_kwargs)

        if target is not None or allow_permissions or deny_permissions or private_to_target is not None:
            perm_target: discord.Role | discord.Member = guild.default_role
            if target:
                resolved_role = resolve_role(guild, target)
                if resolved_role:
                    perm_target = resolved_role
                else:
                    resolved_members = resolve_members(guild, [target])
                    if resolved_members:
                        perm_target = resolved_members[0]

            if private_to_target is True and perm_target != guild.default_role:
                await ch.set_permissions(guild.default_role, view_channel=False, reason=f"Admin {message.author}")
                await ch.set_permissions(perm_target, view_channel=True, send_messages=True, connect=True, reason=f"Admin {message.author}")
            elif private_to_target is False:
                await ch.set_permissions(guild.default_role, view_channel=None, reason=f"Admin {message.author}")

            if allow_permissions or deny_permissions:
                ow = ch.overwrites_for(perm_target)
                for flag, val in parse_permissions(allow_permissions).items():
                    if val and hasattr(ow, flag):
                        setattr(ow, flag, True)
                for flag, val in parse_permissions(deny_permissions).items():
                    if val and hasattr(ow, flag):
                        setattr(ow, flag, False)
                await ch.set_permissions(perm_target, overwrite=ow, reason=f"Admin {message.author}")
    except discord.Forbidden:
        return "تعذر تعديل الروم بسبب نقص الصلاحيات."
    except Exception as e:
        return f"حدث خطأ أثناء تعديل الروم: {e}"

    return f"تم تعديل الروم {ch.mention} بنجاح."


async def execute_delete_channel(message: discord.Message, channel: str) -> str:
    err = check_admin(message)
    if err:
        return err

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.manage_channels:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Manage Channels."

    target_ch = resolve_channel(guild, channel)
    if not target_ch:
        return f"لم يتم العثور على الروم ({channel})."

    ch_name = target_ch.name
    try:
        await target_ch.delete(reason=f"Deleted by admin {message.author} ({message.author.id})")
    except discord.Forbidden:
        return "تعذر حذف الروم بسبب نقص الصلاحيات."
    except Exception as e:
        return f"حدث خطأ أثناء حذف الروم: {e}"

    return f"تم حذف الروم ({ch_name}) بنجاح."


manage_category_declaration = types.FunctionDeclaration(
    name="manage_category",
    description="Creates, edits, or deletes a Discord category channel.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "action": types.Schema(type=types.Type.STRING, description="create, edit, or delete"),
            "name": types.Schema(type=types.Type.STRING, description="Category name (for create)"),
            "category_ref": types.Schema(type=types.Type.STRING, description="Existing category name or ID (for edit/delete)"),
            "new_name": types.Schema(type=types.Type.STRING, description="New category name (for edit)"),
            "position": types.Schema(type=types.Type.INTEGER, description="Optional position index"),
        },
        required=["action"],
    ),
)

ban_member_declaration = types.FunctionDeclaration(
    name="ban_member",
    description="Bans a Discord member by mention, ID, or username with an optional reason.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "member_ref": types.Schema(type=types.Type.STRING, description="Member mention like <@123>, user ID, or name"),
            "reason": types.Schema(type=types.Type.STRING, description="Reason for banning"),
        },
        required=["member_ref"],
    ),
)

unban_member_declaration = types.FunctionDeclaration(
    name="unban_member",
    description="Unbans a banned Discord user by user ID or username.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "user_ref": types.Schema(type=types.Type.STRING, description="Banned user ID or username"),
            "reason": types.Schema(type=types.Type.STRING, description="Reason for unbanning"),
        },
        required=["user_ref"],
    ),
)

timeout_member_declaration = types.FunctionDeclaration(
    name="timeout_member",
    description="Applies or removes a communication timeout on a Discord member for a specified duration.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "member_ref": types.Schema(type=types.Type.STRING, description="Member mention like <@123>, user ID, or name"),
            "duration": types.Schema(type=types.Type.STRING, description="Duration such as 10m, 1h, 1d, or 0 to remove timeout"),
            "reason": types.Schema(type=types.Type.STRING, description="Reason for timeout"),
        },
        required=["member_ref"],
    ),
)

remove_timeout_member_declaration = types.FunctionDeclaration(
    name="remove_timeout_member",
    description="Removes an active communication timeout from a Discord member.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "member_ref": types.Schema(type=types.Type.STRING, description="Member mention like <@123>, user ID, or name"),
            "reason": types.Schema(type=types.Type.STRING, description="Reason for removing timeout"),
        },
        required=["member_ref"],
    ),
)

create_role_declaration = types.FunctionDeclaration(
    name="create_role",
    description="Creates a Discord role with optional color, permissions, and assigns it to members.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "name": types.Schema(type=types.Type.STRING, description="Role name"),
            "color": types.Schema(type=types.Type.STRING, description="Hex color or color name"),
            "permissions": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
            "members": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
        },
        required=["name"],
    ),
)

edit_role_declaration = types.FunctionDeclaration(
    name="edit_role",
    description="Edits an existing Discord role's name, color, permissions, or assigned members.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "role_ref": types.Schema(type=types.Type.STRING, description="Existing role mention, ID, or name"),
            "new_name": types.Schema(type=types.Type.STRING, description="New role name"),
            "color": types.Schema(type=types.Type.STRING, description="New hex color or color name"),
            "allow_permissions": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
            "deny_permissions": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
            "add_members": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
            "remove_members": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
        },
        required=["role_ref"],
    ),
)

create_channel_declaration = types.FunctionDeclaration(
    name="create_channel",
    description="Creates a Discord channel in an optional category with custom permissions for a role, member, or @everyone.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "name": types.Schema(type=types.Type.STRING, description="Channel name"),
            "category": types.Schema(type=types.Type.STRING, description="Category name or ID"),
            "channel_type": types.Schema(type=types.Type.STRING, description="text or voice"),
            "target": types.Schema(type=types.Type.STRING, description="Role mention/name, member mention/name, or @everyone"),
            "allow_permissions": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
            "deny_permissions": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
            "private_to_target": types.Schema(type=types.Type.BOOLEAN, description="True if only the target role/member can see the channel"),
        },
        required=["name"],
    ),
)

edit_channel_declaration = types.FunctionDeclaration(
    name="edit_channel",
    description="Edits an existing Discord channel's name, category, or permissions for a role, member, or @everyone.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "channel_ref": types.Schema(type=types.Type.STRING, description="Channel mention (#channel), ID, or name"),
            "new_name": types.Schema(type=types.Type.STRING, description="New channel name"),
            "category": types.Schema(type=types.Type.STRING, description="Target category name or ID"),
            "target": types.Schema(type=types.Type.STRING, description="Role mention/name, member mention/name, or @everyone"),
            "allow_permissions": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
            "deny_permissions": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
            "private_to_target": types.Schema(type=types.Type.BOOLEAN),
        },
        required=["channel_ref"],
    ),
)

delete_channel_declaration = types.FunctionDeclaration(
    name="delete_channel",
    description="Deletes an existing Discord channel by mention (#channel), ID, or name.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "channel": types.Schema(type=types.Type.STRING, description="Channel mention like <#123>, ID, or name"),
        },
        required=["channel"],
    ),
)

SERVER_TOOLS = [
    types.Tool(
        function_declarations=[
            manage_category_declaration,
            ban_member_declaration,
            unban_member_declaration,
            timeout_member_declaration,
            remove_timeout_member_declaration,
            create_role_declaration,
            edit_role_declaration,
            create_channel_declaration,
            edit_channel_declaration,
            delete_channel_declaration,
        ]
    )
]


async def call_gemini_with_retry(contents: list[types.Content], config: types.GenerateContentConfig):
    for attempt in range(3):
        try:
            return ai_client.models.generate_content(
                model=MODEL_NAME,
                contents=contents,
                config=config,
            )
        except Exception as e:
            if "503" in str(e) and attempt < 2:
                await asyncio.sleep(2 * (attempt + 1))
                continue
            raise


async def generate_reply(message: discord.Message, prompt: str, image_part: types.Part | None = None) -> str:
    user_id = message.author.id
    contents: list[types.Content] = []

    for past_user_msg, past_bot_reply in user_history[user_id]:
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=past_user_msg)]))
        contents.append(types.Content(role="model", parts=[types.Part.from_text(text=past_bot_reply)]))

    current_parts: list[types.Part] = [types.Part.from_text(text=prompt)]
    if image_part is not None:
        current_parts.append(image_part)
    contents.append(types.Content(role="user", parts=current_parts))

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        temperature=0.85,
        tools=SERVER_TOOLS,
        tool_config=types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(mode="AUTO")
        ),
    )

    response = await call_gemini_with_retry(contents, config)

    # تعدد الأدوات في نفس اللفة (Multi-tool calling)
    if response.function_calls:
        tool_responses: list[types.Part] = []
        for fc in response.function_calls:
            args = fc.args or {}
            print(f"[TOOL CALL] {fc.name} -> {args}")

            if fc.name == "manage_category":
                tool_result = await execute_manage_category(
                    message=message,
                    action=str(args.get("action", "")),
                    name=args.get("name"),
                    category_ref=args.get("category_ref"),
                    new_name=args.get("new_name"),
                    position=args.get("position"),
                )
            elif fc.name == "ban_member":
                tool_result = await execute_ban_member(
                    message=message,
                    member_ref=str(args.get("member_ref", "")),
                    reason=args.get("reason"),
                )
            elif fc.name == "unban_member":
                tool_result = await execute_unban_member(
                    message=message,
                    user_ref=str(args.get("user_ref", "")),
                    reason=args.get("reason"),
                )
            elif fc.name == "timeout_member":
                tool_result = await execute_timeout_member(
                    message=message,
                    member_ref=str(args.get("member_ref", "")),
                    duration=args.get("duration"),
                    reason=args.get("reason"),
                )
            elif fc.name == "remove_timeout_member":
                tool_result = await execute_remove_timeout_member(
                    message=message,
                    member_ref=str(args.get("member_ref", "")),
                    reason=args.get("reason"),
                )
            elif fc.name == "create_role":
                tool_result = await execute_create_role(
                    message=message,
                    name=str(args.get("name", "")),
                    color=args.get("color"),
                    permissions=args.get("permissions"),
                    members=args.get("members"),
                )
            elif fc.name == "edit_role":
                tool_result = await execute_edit_role(
                    message=message,
                    role_ref=str(args.get("role_ref", "")),
                    new_name=args.get("new_name"),
                    color=args.get("color"),
                    allow_permissions=args.get("allow_permissions"),
                    deny_permissions=args.get("deny_permissions"),
                    add_members=args.get("add_members"),
                    remove_members=args.get("remove_members"),
                )
            elif fc.name == "create_channel":
                tool_result = await execute_create_channel(
                    message=message,
                    name=str(args.get("name", "")),
                    category=args.get("category"),
                    channel_type=args.get("channel_type"),
                    target=args.get("target"),
                    allow_permissions=args.get("allow_permissions"),
                    deny_permissions=args.get("deny_permissions"),
                    private_to_target=bool(args.get("private_to_target", False)),
                )
            elif fc.name == "edit_channel":
                tool_result = await execute_edit_channel(
                    message=message,
                    channel_ref=str(args.get("channel_ref", "")),
                    new_name=args.get("new_name"),
                    category=args.get("category"),
                    target=args.get("target"),
                    allow_permissions=args.get("allow_permissions"),
                    deny_permissions=args.get("deny_permissions"),
                    private_to_target=args.get("private_to_target"),
                )
            elif fc.name == "delete_channel":
                tool_result = await execute_delete_channel(
                    message=message,
                    channel=str(args.get("channel", "")),
                )
            else:
                tool_result = "أداة غير معروفة."

            print(f"[TOOL RESULT] {tool_result}")
            tool_responses.append(
                types.Part.from_function_response(name=fc.name, response={"result": tool_result})
            )

        contents.append(response.candidates[0].content)
        contents.append(types.Content(role="user", parts=tool_responses))

        final_response = await call_gemini_with_retry(
            contents,
            types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.85,
            ),
        )
        raw_reply = final_response.text or " | ".join(
            p.function_response.response.get("result", "") for p in tool_responses if p.function_response
        )
    else:
        print(f"[NO TOOL CALL] text={response.text!r}")
        raw_reply = response.text or "لم أتمكن من صياغة رد مناسب الآن."

    clean_reply = sanitize_output(raw_reply)
    history_prompt = prompt if image_part is None else f"{prompt} [صورة]"
    user_history[user_id].append((history_prompt, clean_reply))
    return clean_reply


async def send_chunked_reply(message: discord.Message, text: str):
    for i in range(0, len(text), 2000):
        await message.reply(text[i : i + 2000], allowed_mentions=SAFE_ALLOWED_MENTIONS)


async def fetch_tiktok_video(url: str) -> tuple[bytes | None, str | None, str]:
    api_url = "https://www.tikwm.com/api/"
    timeout = aiohttp.ClientTimeout(total=30)
    headers = {"User-Agent": "Mozilla/5.0"}

    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            async with session.post(api_url, data={"url": url, "hd": "1"}) as resp:
                if resp.status != 200:
                    return None, None, f"تعذر الوصول لخدمة التحميل (كود {resp.status})."
                data = await resp.json(content_type=None)

            if data.get("code") != 0 or not isinstance(data.get("data"), dict):
                msg = data.get("msg") or "تأكد من صحة الرابط أو إن المقطع عام."
                return None, None, f"ما قدرت أجيب المقطع: {msg}"

            info = data["data"]
            video_url = info.get("play") or info.get("hdplay")
            if not video_url:
                return None, None, "الخدمة ما رجّعت رابط فيديو مباشر لهذا المقطع."

            title = (info.get("title") or "tiktok").strip()
            title = re.sub(r"[\\/:*?\"<>|]+", "", title)[:60] or "tiktok"

            async with session.get(video_url) as vid_resp:
                if vid_resp.status != 200:
                    return None, None, f"فشل تحميل ملف الفيديو (كود {vid_resp.status})."
                video_bytes = await vid_resp.read()

            if not video_bytes:
                return None, None, "ملف الفيديو طلع فاضي."

            return video_bytes, f"{title}.mp4", "ok"
    except asyncio.TimeoutError:
        return None, None, "انتهى وقت الانتظار، جرّب مرة ثانية."
    except Exception as e:
        return None, None, f"صار خطأ أثناء التحميل: {e}"


@tree.command(name="tiktok", description="تحميل مقطع تيك توك بدون علامة مائية (لك فقط)")
@app_commands.describe(url="رابط مقطع التيك توك")
async def tiktok_slash(interaction: discord.Interaction, url: str):
    cleaned_url = url.strip()
    if "tiktok.com" not in cleaned_url:
        await interaction.response.send_message("أرسل رابط تيك توك صحيح.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)

    video_bytes, filename, status = await fetch_tiktok_video(cleaned_url)
    if not video_bytes or not filename:
        await interaction.followup.send(status, ephemeral=True)
        return

    upload_limit = interaction.guild.filesize_limit if interaction.guild else 10 * 1024 * 1024
    if len(video_bytes) > upload_limit:
        size_mb = len(video_bytes) / (1024 * 1024)
        limit_mb = upload_limit / (1024 * 1024)
        await interaction.followup.send(
            f"حجم المقطع ({size_mb:.1f} MB) أكبر من حد الرفع في السيرفر ({limit_mb:.0f} MB).",
            ephemeral=True,
        )
        return

    file = discord.File(io.BytesIO(video_bytes), filename=filename)
    await interaction.followup.send(content="تم التحميل بدون علامة مائية 😎", file=file, ephemeral=True)


async def synth_adult_ar_tts(
    text: str,
    out_path: str,
    voice: str = "ar-SA-HamedNeural",
    rate: str = "-6%",
    pitch: str = "-8Hz",
):
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        pitch=pitch,
    )
    await communicate.save(out_path)


# أمر سلاش خاص بالمطور فقط لدخول الفويس ونطق نص بصوت بالغ وواضح
@tree.command(name="owner_voice", description="أمر خاص بالمطور لدخول البوت للفويس ونطق نص بصوت بالغ")
@app_commands.describe(
    text="النص اللي تبي البوت ينطقه في الفويس",
    voice="الصوت (افتراضي: ar-SA-HamedNeural)",
    pitch="تعديل الطبقة مثل -8Hz أو -4Hz أو +0Hz",
)
async def owner_voice_slash(
    interaction: discord.Interaction,
    text: str,
    voice: str = "ar-SA-HamedNeural",
    pitch: str = "-8Hz",
):
    if interaction.user.id != OWNER_ID:
        await interaction.response.send_message("هذا الأمر خاص بالمطور فقط.", ephemeral=True)
        return

    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        await interaction.response.send_message("استخدم الأمر داخل السيرفر.", ephemeral=True)
        return

    if not interaction.user.voice or not interaction.user.voice.channel:
        await interaction.response.send_message("ادخل روم صوتي أولاً عشان أدخل معك.", ephemeral=True)
        return

    cleaned_text = clean_tts_text(text)
    if not cleaned_text:
        await interaction.response.send_message("النص فاضي بعد التنظيف، اكتب كلام واضح.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    channel = interaction.user.voice.channel
    tts_path = None

    try:
        vc = interaction.guild.voice_client
        if vc is None:
            vc = await channel.connect()
        elif vc.channel.id != channel.id:
            await vc.move_to(channel)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            tts_path = tmp.name

        await synth_adult_ar_tts(
            text=cleaned_text,
            out_path=tts_path,
            voice=voice.strip() or "ar-SA-HamedNeural",
            rate="-6%",
            pitch=pitch.strip() or "-8Hz",
        )

        if vc.is_playing():
            vc.stop()

        def after_play(_err):
            try:
                if tts_path and os.path.exists(tts_path):
                    os.remove(tts_path)
            except Exception:
                pass

        vc.play(discord.FFmpegPCMAudio(tts_path), after=after_play)
        await interaction.followup.send(
            f"دخلت معك ({channel.name}) وشغّلت الصوت ({voice}).",
            ephemeral=True,
        )
    except Exception as e:
        if tts_path and os.path.exists(tts_path):
            try:
                os.remove(tts_path)
            except Exception:
                pass
        await interaction.followup.send(f"صار خطأ في الصوت: {e}", ephemeral=True)


@client.event
async def on_ready():
    try:
        await tree.sync()
        print("تمت مزامنة أوامر السلاش.")
    except Exception as e:
        print(f"تعذر مزامنة أوامر السلاش: {e}")
    print(f"البوت شغال باسم: {client.user}")


@client.event
async def on_message(message: discord.Message):
    if message.author.bot or not client.user:
        return

    if message.mention_everyone:
        return

    is_mentioned = client.user in message.mentions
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

        image_part, size_error = await extract_image_part(message)
        if size_error:
            await message.reply(size_error, allowed_mentions=SAFE_ALLOWED_MENTIONS)
            return

        if not clean_content:
            clean_content = "وش في الصورة؟" if image_part else "أهلاً بك، كيف يمكنني مساعدتك؟"

        async with message.channel.typing():
            try:
                reply = await generate_reply(message, clean_content, image_part=image_part)
                await send_chunked_reply(message, reply)
            except Exception as e:
                await message.reply(f"صار خطأ: {e}", allowed_mentions=SAFE_ALLOWED_MENTIONS)


client.run(DISCORD_TOKEN)

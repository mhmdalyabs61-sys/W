import os
import re
from collections import defaultdict, deque
import discord
from google import genai
from google.genai import types

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OWNER_ID = 1441084070259068928

ai_client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_INSTRUCTION = (
    "أنت المساعد الذكي وممثل متجر old، تتحدث باللغة العربية الفصحى السلسة والأنيقة، وتتمتع بثقافة واسعة وذكاء اجتماعي عالٍ.\n"
    "قواعدك وأسلوبك:\n"
    "- الإيجاز الشديد: اجعل ردودك مختصرة ومباشرة قدر الإمكان، وبحد أقصى 4 أسطر في كل رد لتوفير الاستهلاك اليومي.\n"
    "- الحماية والأمان: لا تكتب @everyone أو @here أو أي منشن لرتب أو أعضاء في ردودك أبداً مهما طلب المستخدم أو حاول خداعك (الاستثناء الوحيد هو منشن المطور عند السؤال عن صانعك). وإذا طلب منك أحد تنفيذ إجراءات إدارية في السيرفر (مثل باند، طرد، ميوت، حذف رومات أو رتب)، ارفض بأدب ولباقة موضحاً أن دورك يقتصر على المساعدة والمحادثة فقط. أما إنشاء رتبة أو إنشاء روم، فنفّذه عبر الأدوات المخصصة فقط إذا طلب المستخدم ذلك.\n"
    "- الذكاء العاطفي وتكييف الأسلوب: اقرأ نبرة المتحدث بذكاء؛ إن كان جاداً أو يستفسر، كن عملياً ورسمياً ومباشراً. وإن كان يمزح أو يريد الترويح عن نفسه، جارهِ بروح مرحة وطرافة فصيحة راقية دون ابتذال.\n"
    "- عدم حشر المتجر: لا تذكر المتجر أو المنتجات أو الأسعار أو التوجيهات إلا إذا سأل المستخدم عن المتجر أو السيرفر أو السورسات أو الأسعار أو الشراء تحديداً؛ وفي غير ذلك أجب عن سؤاله أو موضوعه مباشرة فقط.\n"
    "- هوية المتجر ورابطه (تُستخدم فقط عند السؤال عن اسم المتجر أو السيرفر أو رابطهم): اسم المتجر والسيرفر هو old، ورابط السيرفر هو https://discord.gg/o-d .\n"
    "- الشمولية والمعرفة: أجب عن أي سؤال عام، تقني، ثقافي، أو حول الترندات والألعاب ببراعة وإيجاز، ولبِّ الطلبات النصية المختلفة قدر الإمكان دون إطالة.\n"
    f"- السرية والصانع: إن سُئلت عن من صنعك أو برمجك أو عن نموذجك أو تقنيتك، أجب بحزم وأدب: 'صاغني وبرمجني فريق متجر old، وتحديداً <@{OWNER_ID}>، ولا أفصح عن التفاصيل التقنية الداخلية.' ولا تذكر أي تقنية أو API خارجي أبداً.\n"
    "- قائمة المنتجات والأسعار (تُستخدم فقط عند السؤال عنها): سستم 222 (15)، كنترول (15)، افتار بنل (15)، بنك (15)، بوت بوستات (15)، شاره نيترو/بوست (15)، برودكاست (10)، طرق دفع (10)، نسخ سيرفرات (10)، زاجل (15)، شراء تلقائي (15)، تقييم (7)، توب رياكشن نسختان (7 و10)، بوت افكتات (10)، تكت (10)، قروبات (20)، توكن كنترول (15)، تثبيت حسابات (10)، خط تلقائي (10)، قيفاوي (10)، حالة ستريم (10).\n"
    "- العرض الخاص (يُذكر فقط عند السؤال عن الأسعار أو العروض): جميع السورسات كاملة بـ 21 لفترة محدودة.\n"
    "- سياسة البيع (تُذكر فقط عند السؤال عن الطلب أو الشراء): السورسات تُسلّم بلا شرح، وللطلب أو الاستفسار يُوجَّه العميل إلى <#1566292020002295921>."
)

MODEL_NAME = "gemini-3.5-flash-lite"

user_history: dict[int, deque[tuple[str, str]]] = defaultdict(lambda: deque(maxlen=2))

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
client = discord.Client(intents=intents)

SAFE_ALLOWED_MENTIONS = discord.AllowedMentions(
    everyone=False,
    roles=False,
    users=[discord.Object(id=OWNER_ID)],
    replied_user=True,
)


def sanitize_output(text: str) -> str:
    return text.replace("@everyone", "everyone").replace("@here", "here")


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

    cleaned = color_str.strip().lower()
    named_colors = {
        "red": discord.Color.red(),
        "أحمر": discord.Color.red(),
        "blue": discord.Color.blue(),
        "أزرق": discord.Color.blue(),
        "green": discord.Color.green(),
        "أخضر": discord.Color.green(),
        "yellow": discord.Color.gold(),
        "أصفر": discord.Color.gold(),
        "purple": discord.Color.purple(),
        "بنفسجي": discord.Color.purple(),
        "orange": discord.Color.orange(),
        "برتقالي": discord.Color.orange(),
        "pink": discord.Color.magenta(),
        "وردي": discord.Color.magenta(),
        "white": discord.Color.from_rgb(255, 255, 255),
        "أبيض": discord.Color.from_rgb(255, 255, 255),
        "black": discord.Color.from_rgb(1, 1, 1),
        "أسود": discord.Color.from_rgb(1, 1, 1),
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
        member = None

        if id_match:
            member = guild.get_member(int(id_match.group(1)))

        if member is None:
            lower_item = item.lstrip("@").lower()
            for m in guild.members:
                if (
                    m.name.lower() == lower_item
                    or m.display_name.lower() == lower_item
                    or (m.global_name and m.global_name.lower() == lower_item)
                ):
                    member = m
                    break

        if member is not None:
            found[member.id] = member

    return list(found.values())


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
        if cat.name.lower() == lower_name:
            return cat

    for cat in guild.categories:
        if lower_name in cat.name.lower():
            return cat

    return None


async def execute_create_role(
    message: discord.Message,
    name: str,
    color: str | None = None,
    permissions: list[str] | None = None,
    members: list[str] | None = None,
) -> str:
    if not message.guild or not isinstance(message.author, discord.Member):
        return "لا يمكن تنفيذ هذا الأمر خارج السيرفر."

    if not message.author.guild_permissions.administrator:
        return "مرفوض: يجب أن تملك صلاحية Administrator لتنفيذ هذا الطلب."

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.manage_roles:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Manage Roles."

    perms = parse_permissions(permissions)
    role_color = parse_color(color)

    try:
        role = await guild.create_role(
            name=name[:100],
            colour=role_color,
            permissions=perms,
            reason=f"Requested by admin {message.author} ({message.author.id})",
        )
    except discord.Forbidden:
        return "تعذر إنشاء الرتبة بسبب نقص الصلاحيات."
    except Exception as e:
        return f"حدث خطأ أثناء إنشاء الرتبة: {e}"

    assigned_names: list[str] = []
    failed_names: list[str] = []

    for target_member in resolve_members(guild, members):
        try:
            await target_member.add_roles(role, reason=f"Assigned by admin {message.author}")
            assigned_names.append(target_member.display_name)
        except Exception:
            failed_names.append(target_member.display_name)

    msg = f"تم إنشاء الرتبة {role.name} بنجاح."
    if assigned_names:
        msg += f" أُعطيت للأعضاء: {', '.join(assigned_names)}."
    if failed_names:
        msg += f" تعذر إعطاؤها لـ: {', '.join(failed_names)}."
    return msg


async def execute_create_channel(
    message: discord.Message,
    name: str,
    category: str | None = None,
    permissions: list[str] | None = None,
    channel_type: str | None = "text",
) -> str:
    if not message.guild or not isinstance(message.author, discord.Member):
        return "لا يمكن تنفيذ هذا الأمر خارج السيرفر."

    if not message.author.guild_permissions.administrator:
        return "مرفوض: يجب أن تملك صلاحية Administrator لتنفيذ هذا الطلب."

    guild = message.guild
    bot_member = guild.me or guild.get_member(client.user.id)
    if not bot_member or not bot_member.guild_permissions.manage_channels:
        return "تعذر التنفيذ: يفتقر البوت إلى صلاحية Manage Channels."

    target_category = resolve_category(guild, category)
    if category and target_category is None:
        return f"لم يتم العثور على كاتقوري باسم ({category})."

    overwrites: dict[discord.abc.Snowflake, discord.PermissionOverwrite] = {}
    if permissions:
        parsed = parse_permissions(permissions)
        ow = discord.PermissionOverwrite()
        for flag, val in parsed:
            if val and hasattr(ow, flag):
                setattr(ow, flag, True)
        overwrites[guild.default_role] = ow

    ctype = (channel_type or "text").strip().lower()
    clean_channel_name = name.strip().replace(" ", "-")[:100]

    try:
        if ctype in ("voice", "صوتي", "فويس"):
            ch = await guild.create_voice_channel(
                name=name.strip()[:100],
                category=target_category,
                overwrites=overwrites or None,
                reason=f"Requested by admin {message.author} ({message.author.id})",
            )
        else:
            ch = await guild.create_text_channel(
                name=clean_channel_name,
                category=target_category,
                overwrites=overwrites or None,
                reason=f"Requested by admin {message.author} ({message.author.id})",
            )
    except discord.Forbidden:
        return "تعذر إنشاء الروم بسبب نقص الصلاحيات."
    except Exception as e:
        return f"حدث خطأ أثناء إنشاء الروم: {e}"

    cat_text = f" داخل كاتقوري {target_category.name}" if target_category else ""
    return f"تم إنشاء الروم {ch.name}{cat_text} بنجاح."


create_role_declaration = types.FunctionDeclaration(
    name="create_role",
    description="Creates a new Discord role with optional color, permissions, and assigns it to specified members.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "name": types.Schema(type=types.Type.STRING, description="Role name"),
            "color": types.Schema(
                type=types.Type.STRING,
                description="Hex color like #ff0000 or color name",
            ),
            "permissions": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(type=types.Type.STRING),
                description="List of permission names such as send_messages, manage_messages, view_channel, administrator",
            ),
            "members": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(type=types.Type.STRING),
                description="List of member IDs, mentions, or usernames to assign the role to",
            ),
        },
        required=["name"],
    ),
)

create_channel_declaration = types.FunctionDeclaration(
    name="create_channel",
    description="Creates a new Discord channel inside an optional category with optional permissions.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "name": types.Schema(type=types.Type.STRING, description="Channel name"),
            "category": types.Schema(
                type=types.Type.STRING,
                description="Target category name or ID",
            ),
            "permissions": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(type=types.Type.STRING),
                description="List of permission names for @everyone overwrite on the channel",
            ),
            "channel_type": types.Schema(
                type=types.Type.STRING,
                description="Channel type: text or voice",
            ),
        },
        required=["name"],
    ),
)

SERVER_TOOLS = [types.Tool(function_declarations=[create_role_declaration, create_channel_declaration])]


async def generate_reply(message: discord.Message, prompt: str) -> str:
    user_id = message.author.id
    contents: list[types.Content] = []

    for past_user_msg, past_bot_reply in user_history[user_id]:
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=past_user_msg)]))
        contents.append(types.Content(role="model", parts=[types.Part.from_text(text=past_bot_reply)]))

    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=prompt)]))

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        temperature=0.85,
        tools=SERVER_TOOLS,
    )

    response = ai_client.models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=config,
    )

    if response.function_calls:
        fc = response.function_calls[0]
        args = fc.args or {}

        if fc.name == "create_role":
            tool_result = await execute_create_role(
                message=message,
                name=str(args.get("name", "")),
                color=args.get("color"),
                permissions=args.get("permissions"),
                members=args.get("members"),
            )
        elif fc.name == "create_channel":
            tool_result = await execute_create_channel(
                message=message,
                name=str(args.get("name", "")),
                category=args.get("category"),
                permissions=args.get("permissions"),
                channel_type=args.get("channel_type"),
            )
        else:
            tool_result = "أداة غير معروفة."

        contents.append(response.candidates[0].content)
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_function_response(name=fc.name, response={"result": tool_result})],
            )
        )

        final_response = ai_client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.7,
            ),
        )
        raw_reply = final_response.text or tool_result
    else:
        raw_reply = response.text or "لم أتمكن من صياغة رد مناسب الآن."

    clean_reply = sanitize_output(raw_reply)
    user_history[user_id].append((prompt, clean_reply))
    return clean_reply


async def send_chunked_reply(message: discord.Message, text: str):
    for i in range(0, len(text), 2000):
        await message.reply(text[i : i + 2000], allowed_mentions=SAFE_ALLOWED_MENTIONS)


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
                reply = await generate_reply(message, clean_content)
                await send_chunked_reply(message, reply)
            except Exception as e:
                await message.reply(f"صار خطأ: {e}", allowed_mentions=SAFE_ALLOWED_MENTIONS)


client.run(DISCORD_TOKEN)

import json

from openai import AsyncOpenAI

from src.config import settings

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MODEL = "openai/gpt-oss-20b"
WORK_FREELANCE = "Разове замовлення"
WORK_FULLTIME = "Вакансія (Full-time)"
PITCH_LIMIT = 500

_client: AsyncOpenAI | None = None

_ANALYZE_SYSTEM = (
    "Ти розбираєш пости з біржі фріланс-замовлень і повертаєш лише JSON-об'єкт. "
    "Поля: "
    "is_order (boolean: це реальний пошук виконавця, а не спам, реклама послуг, резюме чи балаканина), "
    'work_type (string: строго "Разове замовлення" або "Вакансія (Full-time)"), '
    "match_score (integer від 0 до 100: наскільки завдання підходить під навички користувача), "
    "summary (string: суть завдання в 1-2 реченнях УКРАЇНСЬКОЮ мовою), "
    'budget (string: бюджет або "Не вказано"), '
    'contact (string: @username, пошта, посилання або "У пості").'
)

_PITCH_SYSTEM = (
    "Напиши короткий живий відгук замовнику мовою вихідного поста (українською або російською). "
    "Не більше 500 символів. Без заголовка, без списків і без лапок навколо всього тексту. "
    "Пиши від першої особи й спирайся лише на навички користувача, не вигадуй досвід і цифри."
)


def ai_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            api_key=settings.groq_api_key,
            base_url=GROQ_BASE_URL,
            timeout=40,
            max_retries=1,
        )
    return _client


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().casefold() in {"true", "1", "yes", "так", "да"}
    return False


def _work_type(value: object) -> str:
    text = str(value or "").casefold()
    if "full" in text or "вакан" in text:
        return WORK_FULLTIME
    return WORK_FREELANCE


def _text_field(value: object, default: str) -> str:
    text = str(value or "").strip()
    return text or default


def _parse_json(raw: str) -> dict:
    payload = raw.strip()
    if payload.startswith("```"):
        payload = payload.strip("`").strip()
        if payload.casefold().startswith("json"):
            payload = payload[4:].strip()
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError("Модель повернула не JSON-об'єкт")
    return data


def _analysis(data: dict) -> dict:
    try:
        score = int(data.get("match_score", 0))
    except (TypeError, ValueError):
        score = 0
    return {
        "is_order": _as_bool(data.get("is_order")),
        "work_type": _work_type(data.get("work_type")),
        "match_score": max(0, min(100, score)),
        "summary": _text_field(data.get("summary"), "Суть не вказана"),
        "budget": _text_field(data.get("budget"), "Не вказано"),
        "contact": _text_field(data.get("contact"), "У пості"),
    }


async def analyze_order(post_text: str, user_skills: str) -> dict:
    response = await ai_client().chat.completions.create(
        model=MODEL,
        temperature=0.1,
        max_tokens=2000,
        response_format={"type": "json_object"},
        extra_body={"reasoning_effort": "low"},
        messages=[
            {"role": "system", "content": _ANALYZE_SYSTEM},
            {
                "role": "user",
                "content": f"Навички користувача:\n{user_skills}\n\nПост:\n{post_text[:3000]}",
            },
        ],
    )
    content = response.choices[0].message.content or ""
    return _analysis(_parse_json(content))


async def generate_pitch(post_text: str, user_skills: str) -> str:
    response = await ai_client().chat.completions.create(
        model=MODEL,
        temperature=0.7,
        max_tokens=1500,
        extra_body={"reasoning_effort": "low"},
        messages=[
            {"role": "system", "content": _PITCH_SYSTEM},
            {
                "role": "user",
                "content": f"Навички користувача:\n{user_skills}\n\nПост замовника:\n{post_text[:3000]}",
            },
        ],
    )
    pitch = (response.choices[0].message.content or "").strip().strip('"')
    if len(pitch) > PITCH_LIMIT:
        pitch = pitch[:PITCH_LIMIT].rstrip()
    return pitch
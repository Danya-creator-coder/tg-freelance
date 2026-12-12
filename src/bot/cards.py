from html import escape

TG_LIMIT = 4096
HEADER_RESERVE = 400

def render_order_card(analysis: dict, text: str, note: str | None = None) -> str:
    body = text.strip()
    max_len = TG_LIMIT - HEADER_RESERVE
    if len(body) > max_len:
        body = body[:max_len].rstrip() + "…"


    first, _, rest = body.partition("\n")
    title = f"<b>{escape(first)}</b>"
    body_html = title + ("\n" + escape(rest) if rest else "")

    lines = [
        "📌 <b>Нове замовлення</b>",
        f"🎯 Збіг із твоїм стеком: <b>{analysis['match_score']}%</b>",
        "",
        body_html,
    ]
    if note:
        lines += ["", f"ℹ️ <i>{escape(note)}</i>"]
    return "\n".join(lines)
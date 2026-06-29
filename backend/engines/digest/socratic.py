import json
import logging
import re
from typing import Any

from openai import AsyncOpenAI

from config import settings

logger = logging.getLogger(__name__)
client = AsyncOpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url=settings.DEEPSEEK_BASE_URL,
)

# ---- 中文强制检测 ----

def _count_cjk(text: str) -> int:
    """统计文本中 CJK 汉字（含扩展区）的数量。"""
    count = 0
    for c in text:
        cp = ord(c)
        # CJK Unified Ideographs + CJK Extension A + CJK Extension B
        if (0x4E00 <= cp <= 0x9FFF) or (0x3400 <= cp <= 0x4DBF) or (0x20000 <= cp <= 0x2A6DF):
            count += 1
    return count


def _count_ascii_alpha(text: str) -> int:
    """统计文本中 ASCII 英文字母的数量。"""
    return sum(1 for c in text if c.isascii() and c.isalpha())


def _needs_translation(text: str) -> bool:
    """判断文本是否是英文（需要翻译成中文）。

    策略：
    1. 有大量 CJK 汉字 → 这是中文文本，不翻译（允许夹杂英文术语）
    2. 零 CJK 汉字 + 有英文单词 → 纯英文文本，必须翻译
    3. 极少 CJK 但大量英文 → 主要是英文，需要翻译
    """
    if not text or not text.strip():
        return False

    cjk = _count_cjk(text)
    ascii_alpha = _count_ascii_alpha(text)

    # 有足够多汉字 = 中文文本，允许夹杂英文术语
    if cjk >= 5:
        return False

    # 完全没有汉字 + 有英文单词 = 纯英文
    if cjk == 0 and ascii_alpha > 3:
        return True

    # 极少量汉字 (<5) 但英文单词很多 (>20) = 本质上还是英文
    if cjk < 5 and ascii_alpha > 20:
        return True

    return False


def _strip_level_prefix(text: str) -> str:
    """去掉 AI 偶尔生成的 'Level X' / 'Level X\\n' / 'Level X:' 英文前缀（前端已单独展示级别）。"""
    return re.sub(r'^Level\s*\d+\s*[\n:：\s]*', '', text.strip(), flags=re.IGNORECASE)


# ---- LLM 调用 ----

async def _call(messages: list[dict], temp: float = 0.2, max_tokens: int = 600) -> str:
    resp = await client.chat.completions.create(
        model=settings.AI_CHAT_MODEL,
        messages=messages,
        temperature=temp,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content


_SYSTEM_PROMPT_CN = (
    "你是「 synapse 苏格拉底导师」，一个严格使用中文进行启发式教学的角色。"
    "你必须遵守以下规则：\n"
    "1. 只使用中文输出，绝不使用英文或其他语言；\n"
    "2. 所有问题、评价、结论都必须用中文撰写；\n"
    "3. 不要在任何字段中夹杂英文单词或句子；\n"
    "4. 技术术语（如 API、GPU）可以用英文缩写，但解释必须用中文；\n"
    "5. 问题不要带「Level X」前缀，直接提问即可。"
)

_TRANSLATOR_PROMPT_CN = (
    "你是专业中英翻译。请把以下英文内容翻译成地道、自然的中文。"
    "只输出翻译后的中文结果，不要加任何解释、注释或原文。"
    "如果原文已经是中文，请直接原样输出。"
)


async def _force_chinese(text: str) -> str:
    """强制把文本翻译成中文，失败时返回原文。"""
    if not text or not text.strip():
        return text
    try:
        tr = await _call([
            {"role": "system", "content": _TRANSLATOR_PROMPT_CN},
            {"role": "user", "content": text},
        ], temp=0.1, max_tokens=400)
        return tr.strip()
    except Exception as e:
        logger.warning(f"翻译失败，保留原文: {e}")
        return text


# ---- 主逻辑 ----

async def generate_socratic_question(
    concept_title: str,
    concept_content: str,
    digest_history: list[dict],
    current_level: int,
) -> dict[str, Any]:
    history_text = ""
    for entry in digest_history[-6:]:
        history_text += f"提问: {entry.get('question', '')}\n回答: {entry.get('answer', '')}\n"

    user_prompt = f"""主题：{concept_title}
内容：{concept_content[:3000]}
当前级别：{current_level}
对话历史：{history_text if history_text else '（首次提问）'}

请直接用中文输出一个 JSON 对象（不要用 markdown 代码块包裹），所有字段值必须使用中文：

{{"evaluation":"（用中文评价学生上一次的回答，首次提问填空字符串即可）","next_question":"（用中文写的下一个苏格拉底式问题）","level":{current_level},"should_escalate":false,"should_deescalate":false,"is_complete":false,"conclusion":""}}

级别含义：1=基础理解（概念是什么） 2=原理推导（为什么这样工作） 3=批判思考（与其他概念的关联和局限） 4=代码实现（动手写代码验证）
重要提醒：你只能说中文！所有字段的值必须用中文填写，禁止输出英文！"""

    # === 第一轮：生成 ===
    try:
        raw = await _call([
            {"role": "system", "content": _SYSTEM_PROMPT_CN},
            {"role": "user", "content": user_prompt},
        ])
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1].replace("json", "", 1).strip()
        result = json.loads(raw)
    except Exception as e:
        logger.error(f"Socratic 第一轮生成失败: {e}")
        # 兜底：用更强硬的中文 prompt 重试一次
        try:
            retry_prompt = user_prompt + "\n\n【系统强制指令】上一轮你可能用了英文或格式错误。请严格只输出 JSON，所有值用中文。"
            raw = await _call([
                {"role": "system", "content": "你只能说中文。输出必须是合法 JSON。禁止英文。"},
                {"role": "user", "content": retry_prompt},
            ])
            raw = raw.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1].replace("json", "", 1).strip()
            result = json.loads(raw)
        except Exception as e2:
            logger.error(f"Socratic 重试也失败了: {e2}")
            return {
                "evaluation": "请继续思考。",
                "next_question": "请用你自己的话解释这个概念的核心思想是什么？",
                "level": max(current_level, 1),
                "should_escalate": False,
                "should_deescalate": False,
                "is_complete": False,
                "conclusion": "",
            }

    # === 第二轮：逐字段强制中文化 ===
    text_fields = ["next_question", "evaluation", "conclusion"]
    for key in text_fields:
        val = result.get(key, "")
        if not val:
            continue

        # 去掉英文 "Level X" 前缀
        val = _strip_level_prefix(val)

        # 检查是否需要翻译
        if _needs_translation(val):
            logger.info(f"字段 '{key}' 检测到英文 (cjk={_count_cjk(val)}, ascii_alpha={_count_ascii_alpha(val)})，强制翻译中...")
            result[key] = await _force_chinese(val)
        else:
            result[key] = val

    # === 第三轮：最终校验 ===
    for key in text_fields:
        val = result.get(key, "")
        if _needs_translation(val):
            logger.warning(f"字段 '{key}' 翻译后仍为英文，再次强制翻译...")
            result[key] = await _force_chinese(val)

    return result

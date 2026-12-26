# -*- coding: utf-8 -*-
"""
=============================================================
  团子桌宠 v1.10.0 · 共享扩展模块（macOS / Windows 通用）
=============================================================
  只依赖 Pillow + 标准库，不碰任何平台 API，方便两端共用：

    · 表情包导出：把当前状态的猫 + 台词合成一张带白边的 PNG
    · 主动开口：按时间段 / 状态挑一句该说的话，带冷却与免打扰
    · 自制皮肤：导入用户自己的图片当猫皮肤，自动裁切与归一化
    · 月度陪伴报告：把一个月的陪伴数据画成一张可分享的卡片
    · 多人房间小游戏：赛跑 / 接鱼干，房间内状态同步 + 结算

  设计原则：所有「纯计算」都放在这里，平台层只负责取图、上屏、
  发网络包，两端行为才会一致。
=============================================================
"""

from __future__ import annotations

import json
import math
import os
import random
import sys
import re
import threading
import time

from PIL import Image, ImageDraw, ImageFilter, ImageFont

APP_VERSION = "2.8.12"

# =============================================================
#  通用小工具
# =============================================================

_FONT_CACHE = {}

# (文件路径, TTC 索引) —— 索引不同对应不同字重。
# 注意：不能只按字体「名字」去找文件，macOS 上 PingFang 在受限路径下
# 打不开、Hiragino 的粗体藏在 ttc 第 2 个索引，容易整块落到
# Arial Bold 这类没有中文字形的字体上，渲染出来是一片方框。
_FONT_CANDIDATES = [
    # —— 粗体 ——
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2),   # W6 粗
    ("/System/Library/Fonts/STHeiti Medium.ttc", 1),     # 黑体简中 Medium
    ("C:/Windows/Fonts/msyhbd.ttc", 0),                  # 微软雅黑 Bold
    ("C:/Windows/Fonts/simhei.ttf", 0),
    ("/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),
    # —— 常规 ——
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),   # W3
    ("/System/Library/Fonts/STHeiti Light.ttc", 1),      # 黑体简中 Light
    ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0),
    ("C:/Windows/Fonts/msyh.ttc", 0),                    # 微软雅黑
    ("C:/Windows/Fonts/simsun.ttc", 0),
    ("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
    ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 0),
]


def _font_has_cjk(font) -> bool:
    """检测字体是否真的有中文字形。

    做法：把一个常用汉字和一个几乎不可能被收录的私用区码位分别渲染，
    两者位图完全一致就说明汉字被当成了 .notdef（方框）。
    """
    try:
        glyph = font.getmask('Middle')
        ref = font.getmask("")
        if glyph.size != ref.size:
            return True
        return bytes(glyph) != bytes(ref)
    except Exception:
        return False


def load_font(size: int, bold: bool = False):
    """跨平台找一个能显示中文的字体；找不到就退回 PIL 默认位图字体。

    优先在粗体候选里找带中文字形的，实在没有再退回常规候选，
    最后才放弃——宁可粗一点，也不要出现方框字。
    """
    key = (int(size), bool(bold))
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]

    cands = list(_FONT_CANDIDATES)
    if not bold:
        cands = cands[len(_FONT_CANDIDATES) // 2:] + \
            cands[:len(_FONT_CANDIDATES) // 2]

    font = None
    for path, index in cands:
        if not path or not os.path.exists(path):
            continue
        try:
            f = ImageFont.truetype(path, int(size), index=index)
        except Exception:
            try:
                f = ImageFont.truetype(path, int(size))
            except Exception:
                continue
        if _font_has_cjk(f):
            font = f
            break
        if font is None:
            font = f        # 留作最后兜底
    if font is None:
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None
    _FONT_CACHE[key] = font
    return font


def text_width(draw, text: str, font) -> int:
    try:
        box = draw.textbbox((0, 0), text, font=font)
        return int(box[2] - box[0])
    except Exception:
        return int(len(text) * 8)


def wrap_text(draw, text: str, font, max_w: int) -> list:
    """按像素宽度折行，中文逐字、英文按词，尽量不断词。"""
    lines = []
    for raw in str(text or "").split("\n"):
        if not raw:
            lines.append("")
            continue
        cur = ""
        i = 0
        while i < len(raw):
            ch = raw[i]
            if ch == " " and cur:
                # 英文单词：尽量整词换行
                nxt = raw[i + 1:i + 12]
                m = re.match(r"[A-Za-z0-9'\-]+", nxt)
                if m:
                    word = m.group(0)
                    probe = cur + " " + word
                    if text_width(draw, probe, font) > max_w and cur:
                        lines.append(cur)
                        cur = word
                        i += 1 + len(word)
                        continue
            probe = cur + ch
            if text_width(draw, probe, font) > max_w and cur:
                lines.append(cur)
                cur = ch
            else:
                cur = probe
            i += 1
        lines.append(cur)
    return lines


def save_png(img: Image.Image, path: str) -> bool:
    """存 PNG（自动建目录）。失败返回 False，不抛异常。"""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        img.save(path, "PNG")
        return True
    except Exception:
        return False


def sticker_dir() -> str:
    """表情包导出目录：~/Pictures/团子表情包/。"""
    return os.path.join(os.path.expanduser("~"), "Pictures", 'Tuanzi stickers')


# =============================================================
#  表情包导出
# =============================================================
#  按心情给的默认台词：没有正在显示的聊天内容时用它
MOOD_STICKER_LINES = {
    'Happy': ['I like you very much today!', 'Pet me, pet me~', 'Any more dried fish?'],
    'Calm': ['Yes, call me anytime', "Let's keep going today", 'The clouds outside look like cotton candy.'],
    'Upset': ['Did I ignore you just now...', 'May I have a hug?', "I've waited for you for a long time."],
    'Hungry': ['My tummy is drumming...', 'Is there anything to eat? Please.', "If I don't eat, I'll get flat with hunger."],
    'Sleepy': ['zzz... let me nap for a while...', "Can't open my eyes anymore", 'Tired... tired...'],
    'Focus': ["Don't disturb me, I'm sprinting.", 'Almost there!', 'This round must be won'],
}

# 状态 → 额外台词（优先级高于心情）
STATE_STICKER_LINES = {
    "asleep": ['Huh... huh... huh...', 'Shh, dreaming', "Blanket is covered, don't move me."],
    "hungry": ['Hungry... flat with hunger...', 'Any dried fish!'],
    "petting": ['Rumble rumble~', 'One more pet please', "So comfortable I'm closing my eyes."],
    "hopping": ['Jump high!', 'Heave ho!', 'Watch me fly!'],
    "walking": ["Walking out, don't stop me", 'Go for a stroll outside'],
    "guest": ['Guests are coming!', 'Hello guest, meow~'],
}


def sticker_caption(core_state: dict) -> str:
    """挑一句适合做表情包台词的话。

    core_state 至少包含 mood；可选 chat（当前气泡）、asleep、hungry 等。
    优先用当前正在显示的聊天内容，其次用状态台词，最后退回心情台词。
    """
    chat = str((core_state or {}).get("chat") or "").strip()
    if chat:
        # 太长的句子截断，避免表情包排版被撑爆
        return chat if len(chat) <= 30 else chat[:29] + "…"

    flags = []
    st = core_state or {}
    if st.get("asleep"):
        flags.append("asleep")
    if st.get("hungry"):
        flags.append("hungry")
    if st.get("petting"):
        flags.append("petting")
    if st.get("hopping"):
        flags.append("hopping")
    if st.get("walking"):
        flags.append("walking")
    if st.get("guest"):
        flags.append("guest")
    for key in flags:
        pool = STATE_STICKER_LINES.get(key)
        if pool:
            return random.choice(pool)

    mood = str(st.get("mood") or 'Calm')
    pool = MOOD_STICKER_LINES.get(mood) or MOOD_STICKER_LINES['Calm']
    return random.choice(pool)


def make_sticker(cat_img: Image.Image, caption: str,
                 size: int = 320) -> Image.Image:
    """把猫图 + 台词合成一张表情包：白底圆角卡 + 猫 + 底部台词条。

    cat_img  : RGBA 猫图（已上好色）
    caption  : 台词文字
    返回     : RGBA 的 PIL.Image
    """
    size = max(160, int(size))
    cat = cat_img.convert("RGBA")
    # 猫在卡片里的高度（卡片固定为正方形，方便分享时排版整齐）
    cat_h = int(size * 0.60)
    cat_w = max(1, int(cat.width * cat_h / max(1, cat.height)))
    if cat_w > size - 16:
        cat_w = size - 16
        cat_h = max(1, int(cat.height * cat_w / max(1, cat.width)))
    cat = cat.resize((cat_w, cat_h), Image.LANCZOS)

    font = load_font(max(13, int(size * 0.075)), bold=False)
    draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    lines = wrap_text(draw, caption, font, size - 40)[:3]
    line_h = int(size * 0.10)
    text_h = line_h * len(lines)

    pad = int(size * 0.055)
    card_w = size
    card_h = size                      # 正方形卡片
    # 台词区在猫下方留白里，垂直居中
    text_top = pad + cat_h + int(size * 0.06)
    text_top = min(text_top, card_h - text_h - pad)

    card = Image.new("RGBA", (card_w, card_h), (255, 255, 255, 255))
    d = ImageDraw.Draw(card)
    radius = int(size * 0.09)
    # 淡淡的描边 + 柔和投影感：画一层浅灰再压一层白
    d.rounded_rectangle([0, 0, card_w - 1, card_h - 1],
                        radius=radius, fill=(246, 244, 240, 255),
                        outline=(226, 220, 210, 255), width=2)

    cx = (card_w - cat_w) // 2
    cy = pad
    card.alpha_composite(cat, (cx, cy))

    # 猫脚下的小阴影
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([cx + cat_w // 6, cy + cat_h - 5,
                cx + cat_w - cat_w // 6, cy + cat_h + 3],
               fill=(90, 80, 70, 46))
    sh = sh.filter(ImageFilter.GaussianBlur(3))
    card.alpha_composite(sh)

    ty = text_top
    for i, line in enumerate(lines):
        tw = text_width(d, line, font)
        d.text(((card_w - tw) // 2, ty + i * line_h), line,
               font=font, fill=(66, 58, 52, 255))
    return card


def sticker_filename(name: str = 'Tuanzi') -> str:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    safe = "".join(ch for ch in str(name or 'Tuanzi')
                    if ch not in '\\/:*?"<>|').strip() or 'Tuanzi'
    return "%s-%s.png" % (safe, stamp)


# =============================================================
#  主动开口
# =============================================================
#  每条规则：id / 判断函数需要的字段 / 台词池 / 冷却秒数
PROACTIVE_RULES = [
    {
        "id": "morning",
        "lines": [
            "Good morning today, let's work together.",
            "Good morning~ I've been waiting for you a long time.",
            'New day, should we drink some water first?',
            'Woke up! What do you want to do today?',
        ],
        "cooldown": 6 * 3600,
    },
    {
        "id": "friday_night",
        "lines": [
            "It's Friday night, was this week hard on you?",
            'How did this week go? Tell me about it.',
            'The weekend is coming, what do you want to do?',
        ],
        "cooldown": 8 * 3600,
    },
    {
        "id": "late_night",
        "lines": [
            "It's late, let's sleep early okay?",
            'Staying up late is bad for health, rest the rest tomorrow.',
            "I'm getting sleepy, you should rest too.",
        ],
        "cooldown": 6 * 3600,
    },
    {
        "id": "idle_sedentary",
        "lines": [
            'Have you been sitting long? Get up and walk a bit?',
            "Drink some water before continuing isn't too late.",
            'Are your shoulders sore? Twist them around?',
        ],
        "cooldown": 45 * 60,
    },
    {
        "id": "long_absent",
        "lines": [
            "You're finally back!",
            "It's been so long since we met, I miss you a bit.",
            "I've always been here for you.",
        ],
        "cooldown": 4 * 3600,
    },
    {
        "id": "hungry",
        "lines": [
            "I'm getting a little hungry...",
            'My tummy is drumming, feed me one bite okay?',
        ],
        "cooldown": 50 * 60,
    },
    {
        "id": "bored",
        "lines": [
            'A bit bored... Play with me for a while?',
            'Tap me once, I promise not to bother.',
        ],
        "cooldown": 40 * 60,
    },
    {
        "id": "milestone",
        "lines": [
            "We've been together so long, it feels so good.",
            'Another period of time spent with you, thank you.',
        ],
        "cooldown": 24 * 3600,
    },
]


def proactive_rule_matches(rule_id: str, ctx: dict) -> bool:
    """判断某条主动开口规则当前是否成立。ctx 由平台层组装。"""
    now = float(ctx.get("now") or time.time())
    hour = int(ctx.get("hour") or time.localtime(now).tm_hour)
    weekday = int(ctx.get("weekday") or time.localtime(now).tm_wday)
    idle = float(ctx.get("idle_seconds") or 0)
    absent = float(ctx.get("absent_seconds") or 0)
    hungry = bool(ctx.get("hungry"))
    asleep = bool(ctx.get("asleep"))
    focus = bool(ctx.get("focus_active"))
    if asleep or focus:
        return False

    if rule_id == "morning":
        return 7 <= hour < 11
    if rule_id == "friday_night":
        return weekday == 4 and hour >= 21
    if rule_id == "late_night":
        return hour >= 23 or hour < 2
    if rule_id == "idle_sedentary":
        return idle >= 40 * 60
    if rule_id == "long_absent":
        return absent >= 6 * 3600
    if rule_id == "hungry":
        return hungry
    if rule_id == "bored":
        return idle >= 15 * 60 and not hungry
    if rule_id == "milestone":
        return int(ctx.get("days_together") or 0) > 0 and \
            int(ctx.get("days_together") or 0) % 30 == 0
    return False


def pick_proactive_line(ctx: dict, last_used: dict) -> str:
    """挑一句主动开口的话；返回空字符串表示现在不该说话。

    last_used: {rule_id: 上次说的时间戳}，用于冷却。
    命中时会把规则 id 写回 ctx["rule_id"]，方便调用方记录冷却。
    """
    now = float(ctx.get("now") or time.time())
    candidates = []
    for rule in PROACTIVE_RULES:
        rid = rule["id"]
        if not proactive_rule_matches(rid, ctx):
            continue
        used = float((last_used or {}).get(rid) or 0)
        if now - used < float(rule.get("cooldown") or 3600):
            continue
        candidates.append(rule)
    if not candidates:
        return ""
    # 优先选更贴合当下状态的规则：饥饿 > 久坐 > 其它
    priority = {"hungry": 0, "idle_sedentary": 1, "bored": 2,
                "long_absent": 3, "milestone": 4, "morning": 5,
                "friday_night": 6, "late_night": 7}
    candidates.sort(key=lambda r: priority.get(r["id"], 9))
    rule = candidates[0]
    try:
        ctx["rule_id"] = rule["id"]
    except Exception:
        pass
    return random.choice(rule["lines"])


# =============================================================
#  自制皮肤
# =============================================================
CUSTOM_SKIN_DIR_NAME = "custom_skins"


def custom_skin_dir(data_dir: str) -> str:
    return os.path.join(data_dir, CUSTOM_SKIN_DIR_NAME)


def import_custom_skin(src_path: str, data_dir: str,
                        name: str = "") -> tuple:
    """把一张图片导入成自制皮肤。

    返回 (ok, name_or_error)。成功时名字形如「我的猫」/「我的猫2」。
    导入的图片会被裁掉透明边、等比缩放并保存到数据目录，
    之后即使原图删了也能正常显示。
    """
    try:
        if not src_path or not os.path.isfile(src_path):
            return False, "Can't find this image"
        img = Image.open(src_path).convert("RGBA")
        if img.width < 8 or img.height < 8:
            return False, 'Image too small (at least 8x8)'
        # 裁掉四周完全透明的区域
        bbox = img.getbbox()
        if bbox:
            img = img.crop(bbox)
        # 限制最大边长，避免超大图撑爆内存
        max_side = 1024
        if max(img.width, img.height) > max_side:
            r = max_side / float(max(img.width, img.height))
            img = img.resize((max(1, int(img.width * r)),
                              max(1, int(img.height * r))), Image.LANCZOS)

        out_dir = custom_skin_dir(data_dir)
        os.makedirs(out_dir, exist_ok=True)
        base = "".join(ch for ch in (name or 'My cat')
                       if ch not in '\\/:*?"<>|').strip() or 'My cat'
        # 同名加序号，避免覆盖
        final = base
        idx = 2
        while os.path.exists(os.path.join(out_dir, final + ".png")):
            final = "%s%d" % (base, idx)
            idx += 1
        path = os.path.join(out_dir, final + ".png")
        img.save(path, "PNG")
        return True, final
    except Exception as e:
        return False, 'Import failed: %s' % e


def list_custom_skins(data_dir: str) -> dict:
    """列出已导入的自制皮肤：{名字: 图片绝对路径}。"""
    out = {}
    d = custom_skin_dir(data_dir)
    try:
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith(".png"):
                continue
            path = os.path.join(d, fn)
            if os.path.isfile(path):
                out[fn[:-4]] = path
    except Exception:
        pass
    return out


def delete_custom_skin(name: str, data_dir: str) -> bool:
    d = custom_skin_dir(data_dir)
    path = os.path.join(d, str(name) + ".png")
    try:
        if os.path.isfile(path):
            os.remove(path)
            return True
    except Exception:
        pass
    return False


# =============================================================
#  月度陪伴报告
# =============================================================
MOOD_BARS = {
    'Happy': (236, 173, 66),
    'Calm': (128, 176, 214),
    'Upset': (176, 150, 214),
    'Hungry': (226, 118, 96),
    'Sleepy': (150, 168, 190),
    'Focus': (104, 196, 160),
}


def collect_month_data(journal: list, stats: dict, days_together: int,
                       name: str, skin: str,
                       now: float = None) -> dict:
    """汇总最近 30 天的陪伴数据。

    journal : 心情日记条目列表
    stats   : 统计计数
    返回可直接喂给 render_month_card 的 dict
    """
    now = float(now or time.time())
    since = now - 30 * 86400
    entries = [e for e in (journal or [])
               if isinstance(e, dict)
               and float(e.get("t", 0) or 0) >= since]
    moods = []
    for e in entries:
        m = e.get("mood")
        if isinstance(m, (int, float)):
            moods.append(int(m))
    tags = {}
    for e in entries:
        for t in (e.get("tags") or []):
            tags[t] = tags.get(t, 0) + 1

    days = {}
    for e in entries:
        try:
            d = time.strftime("%m-%d", time.localtime(float(e.get("t", 0))))
        except Exception:
            d = "--"
        days[d] = days.get(d, 0) + 1

    avg_mood = int(sum(moods) / len(moods)) if moods else 0
    if len(moods) >= 4:
        half = len(moods) // 2
        first = sum(moods[:half]) / max(1, half)
        last = sum(moods[-half:]) / max(1, half)
        trend = 'Getting better' if last > first + 5 else \
            ('A bit of slide down' if last < first - 5 else 'Quite stable')
    else:
        trend = 'Sample count is too low'

    top_tags = sorted(tags.items(), key=lambda kv: kv[1], reverse=True)[:5]
    st = stats or {}
    return {
        "name": name or 'Tuanzi',
        "skin": skin or 'Original',
        "days_together": int(days_together or 0),
        "month_chats": len(entries),
        "active_days": len(days),
        "avg_mood": avg_mood,
        "trend": trend,
        "feeds": int(st.get("feeds", 0) or 0),
        "pets": int(st.get("pets", 0) or 0),
        "plays": int(st.get("plays", 0) or 0),
        "focus_minutes": int(st.get("focus_minutes", 0) or 0),
        "water_cups": int(st.get("water_cups", 0) or 0),
        "checkins": int(st.get("checkins", 0) or 0),
        "top_tags": top_tags,
        "generated": time.strftime("%Y-%m-%d", time.localtime(now)),
    }


def render_month_card(data: dict, width: int = 640) -> Image.Image:
    """把陪伴数据画成一张竖版卡片 PNG。"""
    width = max(360, int(width))
    h = width * 4 // 3
    card = Image.new("RGBA", (width, h), (255, 250, 244, 255))
    d = ImageDraw.Draw(card)

    # 背景渐层（用横条模拟，不依赖渐变 API）
    top = (255, 246, 232)
    bottom = (250, 240, 236)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (width, y)],
               fill=(int(top[0] + (bottom[0] - top[0]) * t),
                     int(top[1] + (bottom[1] - top[1]) * t),
                     int(top[2] + (bottom[2] - top[2]) * t), 255))

    m = int(width * 0.09)
    f_title = load_font(int(width * 0.085), bold=True)
    f_sub = load_font(int(width * 0.048))
    f_big = load_font(int(width * 0.19), bold=True)
    f_lab = load_font(int(width * 0.042))
    f_val = load_font(int(width * 0.052), bold=True)
    f_small = load_font(int(width * 0.036))

    # 标题
    d.text((m, m), "You and Tuanzi's %d days" % data.get("days_together", 0),
           font=f_title, fill=(72, 56, 46, 255))
    d.text((m, m + int(width * 0.10)),
           "%s · %s · %s" % (data.get("name", 'Tuanzi'),
                              data.get("skin", 'Original'),
                              data.get("generated", "")),
           font=f_sub, fill=(140, 118, 102, 255))

    # 主数字：聊天次数
    y = m + int(width * 0.21)
    d.text((m, y), 'You found me to chat 30 days',
           font=f_lab, fill=(150, 128, 112, 255))
    d.text((m, y + int(width * 0.05)), str(data.get("month_chats", 0)),
           font=f_big, fill=(226, 116, 84, 255))
    bw = text_width(d, str(data.get("month_chats", 0)), f_big)
    d.text((m + bw + int(width * 0.05), y + int(width * 0.13)),
           'times', font=f_sub, fill=(150, 128, 112, 255))
    d.text((m, y + int(width * 0.26)),
           'Distributed over %d days · Average mood %d points (%s).'
           % (data.get("active_days", 0), data.get("avg_mood", 0),
              data.get("trend", "")),
           font=f_small, fill=(140, 118, 102, 255))

    # 分隔线
    ly = y + int(width * 0.33)
    d.line([(m, ly), (width - m, ly)], fill=(228, 214, 202, 255), width=2)

    # 四宫格指标
    grid_top = ly + int(width * 0.05)
    cell_w = (width - m * 2) / 2
    cell_h = int(width * 0.155)
    metrics = [
        ('Pat head', '%d times' % data.get("pets", 0)),
        ('Feed meal', '%d times' % data.get("feeds", 0)),
        ('Focus together', '%d minutes' % data.get("focus_minutes", 0)),
        ('Drink water check-in', '%d cups' % data.get("water_cups", 0)),
    ]
    for i, (lab, val) in enumerate(metrics):
        gx = m + (i % 2) * cell_w
        gy = grid_top + (i // 2) * cell_h
        d.rounded_rectangle([gx + 6, gy, gx + cell_w - 12, gy + cell_h - 10],
                            radius=int(width * 0.03),
                            fill=(255, 255, 255, 190),
                            outline=(240, 228, 216, 255), width=1)
        d.text((gx + int(width * 0.05), gy + int(width * 0.035)),
               lab, font=f_lab, fill=(150, 128, 112, 255))
        d.text((gx + int(width * 0.05), gy + int(width * 0.075)),
               val, font=f_val, fill=(84, 66, 56, 255))

    # 常聊话题
    tags = data.get("top_tags") or []
    ty = grid_top + cell_h * 2 + int(width * 0.03)
    d.text((m, ty), 'Common topics discussed', font=f_lab, fill=(150, 128, 112, 255))
    if tags:
        tx = m
        ty += int(width * 0.065)          # 标题占一行，往下让开
        tag_h = int(width * 0.05)
        for t, c in tags:
            label = "%s ×%d" % (t, c)
            tw = text_width(d, label, f_small)
            if tx + tw + 20 > width - m:
                tx = m                      # 换行：左边距归位
                ty += tag_h + int(width * 0.015)
            d.rounded_rectangle([tx, ty, tx + tw + 20, ty + tag_h],
                                radius=int(width * 0.02),
                                fill=(246, 226, 210, 255))
            d.text((tx + 10, ty + int(width * 0.011)), label,
                   font=f_small, fill=(150, 96, 74, 255))
            tx += tw + 30
    else:
        d.text((m + int(width * 0.02), ty + int(width * 0.065)),
               "This month hasn't talked enough, next time spend more time talking with me.",
               font=f_small, fill=(150, 128, 112, 255))

    # 底部落款
    d.text((m, h - m - int(width * 0.05)),
           'Tuanzi Desktop Pet · Companion Archive', font=f_small, fill=(178, 156, 140, 255))
    return card


def month_report_lines(data: dict) -> list:
    """月报的纯文本版（气泡里直接显示）。"""
    lines = ["— You and Tuanzi's %d days —" % data.get("days_together", 0)]
    lines.append('You found me to chat %d times in these 30 days, distributed over %d days.'
                 % (data.get("month_chats", 0), data.get("active_days", 0)))
    lines.append('Average mood score %d / 100 (%s)'
                 % (data.get("avg_mood", 0), data.get("trend", 'Sample count is too low')))
    lines.append('Patted head %d times · Fed food %d times · Focused together %d minutes · Drank water %d cups.'
                 % (data.get("pets", 0), data.get("feeds", 0),
                    data.get("focus_minutes", 0), data.get("water_cups", 0)))
    tags = data.get("top_tags") or []
    if tags:
        lines.append('Common topics we chat about:' + ", ".join("%s×%d" % (t, c)
                                            for t, c in tags))
    else:
        lines.append("This month hasn't talked enough, next time spend more time talking with me.")
    lines.append('Card is saved to "Pictures/Tuanzi Companion Report", can be shared with friends~')
    return lines


# =============================================================
#  多人房间小游戏
# =============================================================
#  两种玩法：
#    race  —— 赛跑：定时内谁跑得远谁赢，玩家点一下冲刺
#    catch —— 接鱼干：鱼干从上往下掉，接住多的赢
GAME_TYPES = ("race", "catch")
GAME_ROUND_SECONDS = 30


# v1.15.2：把皮肤名换算成游戏里代表色。
# 桌面上猫的颜色 = 底图平均色 × 皮肤倍率（见各平台 _tinted）；
# 游戏里的小球是纯色圆，没法叠底图，所以用同一套公式取代表色，
# 让伙伴/自己在不同皮肤下一眼能分清（否则全用默认橙色，全是橙球）。
SKIN_BASE_RGB = (161, 157, 144)   # assets/cat.png 不透明像素平均色


def skin_color(skin, skin_table, fallback=(255, 150, 90)):
    """皮肤名 → 游戏里用的 RGB 代表色。

    skin_table: {皮肤名: (rm, gm, bm)} —— 平台层的 SKINS / 皮肤倍率 dict。
    自制皮肤 / 未知皮肤没有倍率，退回 fallback（通常传 pet_color）。
    """
    mult = None
    try:
        mult = skin_table.get(skin)
    except Exception:
        pass
    if not mult:
        return tuple(fallback)
    return tuple(min(255, int(SKIN_BASE_RGB[i] * mult[i])) for i in range(3))


class RoomGame:
    """房间小游戏的本地状态机。

    平台层负责：
      · 收到远端消息时调用 apply_remote()
      · 每帧调用 update(dt) 推进本地动画
      · 把 state() 发出去
    所有判定都在这里做，保证两端结果一致。
    """

    def __init__(self, game_type: str = "race", self_id: str = "",
                 self_name: str = 'Tuanzi', self_color=(255, 150, 90)):
        self.type = game_type if game_type in GAME_TYPES else "race"
        self.self_id = str(self_id or "")
        self.self_name = str(self_name or 'Tuanzi')
        self.self_color = tuple(self_color or (255, 150, 90))
        self.active = False
        self.ended = False
        self.started_at = 0.0
        self.duration = GAME_ROUND_SECONDS
        self.players = {}          # id -> {name, color, dist, score, x, ready}
        self.fishes = []           # 接鱼干：场上掉落的鱼干
        self.leader_id = ""
        self.result_text = ""
        self._next_fish = 0.0
        self._fish_seq = 0
        self._boost_cd = 0.0
        # v1.15.0：本地 AI 伙伴（在场的猫），不参与网络同步。
        self._ai_ids = set()       # 哪些 pid 是本地 AI 伙伴
        self._ai_state = {}        # pid -> {next_boost}

    # ---------- 生命周期 ----------
    def start(self, now: float, players=None, companions=None):
        self.active = True
        self.ended = False
        self.started_at = float(now)
        self.result_text = ""
        self.fishes = []
        self._next_fish = now + 0.6
        self._fish_seq = 0
        self._boost_cd = 0.0
        self.players = {}
        self._ai_ids = set()
        self._ai_state = {}
        self._ensure_player(self.self_id, self.self_name, self.self_color)
        for p in (players or []):
            self._ensure_player(str(p.get("id", "")), str(p.get("name", 'Tuanzi')),
                                tuple(p.get("color", (255, 150, 90))))
        # v1.15.0：把在场的伙伴作为本地 AI 玩家拉进来一起玩
        for c in (companions or []):
            self.add_companion(c, now=now)
        self.leader_id = self.self_id

    def _ensure_player(self, pid, name, color):
        if not pid:
            return None
        if pid not in self.players:
            self.players[pid] = {"id": pid, "name": name or 'Tuanzi',
                                 "color": list(color or (255, 150, 90)),
                                 "dist": 0.0, "score": 0, "x": 0.5,
                                 "boost": 0.0}
        return self.players[pid]

    def add_player(self, pid, name, color, now=None):
        if self.active and not self.ended:
            self._ensure_player(pid, name, color)
            self._broadcast_players()

    # ---------- v1.15.0：本地 AI 伙伴玩家 ----------
    #
    # 伙伴和主团子在同一台机器上（macOS 同进程、Windows 同机跨进程），
    # 它们没法像远端玩家那样真的发网络包来操作。做法是：开局时把在场的
    # 伙伴作为「本地 AI 玩家」加进 players，由 update() 每帧替它们操作
    # （赛跑自动冲刺、接鱼干自动追鱼）。这些玩家不进 state() 的网络快照，
    # 免得和另一端各自生成的 AI 玩家 id 撞车、互相覆盖。

    def add_companion(self, companion: dict, now=None) -> str:
        """加入一只本地 AI 伙伴，返回它的玩家 id。

        companion: {"id": 稳定id, "name": 名字, "color": (r,g,b)}
        """
        if not isinstance(companion, dict):
            return ""
        pid = "pet-" + str(companion.get("id") or companion.get("name") or "")
        if pid == "pet-" or pid == self.self_id:
            return ""
        color = tuple(companion.get("color", (255, 150, 90)) or (255, 150, 90))
        self._ensure_player(pid, str(companion.get("name") or 'Companions'), color)
        self._ai_ids.add(pid)
        self._ai_state[pid] = {"next_boost": float(now or 0) + random.uniform(0.4, 1.6)}
        return pid

    def _drive_companions(self, now: float, dt: float):
        """每帧替本地 AI 伙伴做操作。"""
        if not self._ai_ids or not self.active or self.ended:
            return
        for pid in list(self._ai_ids):
            p = self.players.get(pid)
            if not p:
                continue
            if self.type == "race":
                # 赛跑：到点了就自动冲刺（比真人手速略慢，给玩家赢面）
                st = self._ai_state.get(pid) or {}
                if now >= st.get("next_boost", 0):
                    p["boost"] = 1.0
                    st["next_boost"] = now + random.uniform(1.8, 3.2)
                    self._ai_state[pid] = st
            else:
                # 接鱼干：追最近的鱼，带点手抖别百发百中
                target = None
                best_y = -1.0
                for f in self.fishes:
                    if f.get("alive") and f.get("y", 0) > best_y:
                        best_y, target = f.get("y", 0), f
                if target is not None:
                    cur = float(p.get("x", 0.5))
                    tx = float(target.get("x", 0.5))
                    # 加点随机瞄准误差，再限制每帧移动速度
                    tx += random.uniform(-0.05, 0.05)
                    step = 1.4 * dt
                    p["x"] = cur + max(-step, min(step, tx - cur))
                    p["x"] = max(0.0, min(1.0, p["x"]))

    def remove_player(self, pid):
        self.players.pop(str(pid), None)
        if self.leader_id == pid:
            self.leader_id = self._current_leader()

    def _broadcast_players(self):
        # 由平台层覆写：把玩家列表同步给房间
        pass

    def stop(self):
        self.active = False
        self.ended = False
        self.fishes = []

    # ---------- 玩家动作 ----------
    def boost(self, now: float) -> bool:
        """赛跑：点一下冲刺。"""
        if not self.active or self.type != "race":
            return False
        me = self.players.get(self.self_id)
        if not me:
            return False
        if now < self._boost_cd:
            return False
        self._boost_cd = now + 1.2
        me["boost"] = 1.0
        return True

    def move(self, x: float):
        """接鱼干：横向移动（0~1）。"""
        if not self.active or self.type != "catch":
            return
        me = self.players.get(self.self_id)
        if not me:
            return
        me["x"] = max(0.0, min(1.0, float(x)))

    # ---------- 每帧推进 ----------
    def update(self, now: float, dt: float):
        if not self.active or self.ended:
            return
        elapsed = now - self.started_at
        if elapsed >= self.duration:
            self._finish()
            return
        # v1.15.0：先替本地伙伴操作，再走统一的速度/碰撞判定
        self._drive_companions(now, dt)
        if self.type == "race":
            for p in self.players.values():
                if p.get("boost", 0) > 0:
                    p["boost"] = max(0.0, p["boost"] - dt * 2.2)
                speed = 46.0 * (1.0 + 0.55 * p["boost"])
                p["dist"] = p.get("dist", 0.0) + speed * dt
            self.leader_id = self._current_leader()
        else:
            self._update_catch(now, dt)

    def _update_catch(self, now, dt):
        # 生成新鱼干
        if now >= self._next_fish:
            self._fish_seq += 1
            self.fishes.append({
                "id": self._fish_seq,
                "x": random.uniform(0.08, 0.92),
                "y": 0.0,
                "vy": random.uniform(0.16, 0.26),
                "alive": True,
            })
            self._next_fish = now + random.uniform(0.85, 1.5)
        # 下落 + 碰撞
        for f in self.fishes:
            if not f.get("alive"):
                continue
            f["y"] += f["vy"] * dt
            if f["y"] >= 0.92:
                f["alive"] = False
                continue
            for p in self.players.values():
                if abs(p.get("x", 0.5) - f["x"]) < 0.11:
                    f["alive"] = False
                    p["score"] = p.get("score", 0) + 1
                    break
        self.fishes = [f for f in self.fishes if f.get("alive")]
        self.leader_id = self._current_leader()

    def _current_leader(self) -> str:
        if not self.players:
            return ""
        if self.type == "race":
            return max(self.players.values(),
                       key=lambda p: p.get("dist", 0)).get("id", "")
        return max(self.players.values(),
                   key=lambda p: p.get("score", 0)).get("id", "")

    def _finish(self):
        self.ended = True
        self.active = False
        if not self.players:
            self.result_text = 'No one participated in this round.'
            return
        if self.type == "race":
            key = lambda p: p.get("dist", 0)
            unit = 'Rice'
        else:
            key = lambda p: p.get("score", 0)
            unit = 'Stick'
        ranked = sorted(self.players.values(), key=key, reverse=True)
        top = ranked[0]
        val = key(top)
        if self.type == "race":
            self.result_text = '🏆 %s takes first place with %.1f %s!' % (
                top["name"], val, unit)
        else:
            self.result_text = '🏆 %s catches %d %s dried fish, you win!' % (
                top["name"], val, unit)
        if len(ranked) > 1:
            self.result_text += '(Second place: %s)' % ranked[1]["name"]

    # ---------- 网络同步 ----------
    def state(self) -> dict:
        """给远端看的状态快照。"""
        return {
            "t": "game_state",
            "g": self.type,
            "id": self.self_id,
            "active": self.active and not self.ended,
            "ended": self.ended,
            "elapsed": round(time.time() - self.started_at, 2)
            if self.started_at else 0,
            "duration": self.duration,
            "players": [
                {"id": p["id"], "name": p["name"], "color": p["color"],
                 "dist": round(p.get("dist", 0.0), 1),
                 "score": p.get("score", 0),
                 "x": round(p.get("x", 0.5), 3)}
                for p in self.players.values()
                # v1.15.0：本地 AI 伙伴不上网，避免两端 id 撞车互相覆盖
                if p["id"] not in self._ai_ids
            ],
            "fishes": [
                {"id": f["id"], "x": round(f["x"], 3),
                 "y": round(f["y"], 3)}
                for f in self.fishes
            ],
            "leader": self.leader_id,
            "result": self.result_text,
        }

    def apply_remote(self, msg: dict):
        """吃远端发来的状态，覆盖本地对应字段。"""
        if not isinstance(msg, dict):
            return
        gt = str(msg.get("g") or "")
        if gt and gt != self.type:
            return
        if msg.get("ended"):
            self.ended = True
            self.active = False
            self.result_text = str(msg.get("result") or self.result_text)
        # v1.10.0 修正：game_join 消息只有单个玩家的信息，
        # 也要把人并进玩家表，否则房间里的其他人根本不会出现在画面上
        if msg.get("t") == "game_join":
            pid = str(msg.get("id", ""))
            if pid and pid != self.self_id:
                self._ensure_player(pid, str(msg.get("name", 'Tuanzi')),
                                    tuple(msg.get("color", (255, 150, 90))))
            return
        # v1.10.0：远端玩家的操作（接鱼干的横向移动）
        if msg.get("t") == "game_act":
            if msg.get("a") == "move":
                rec = self.players.get(str(msg.get("id", "")))
                if rec:
                    rec["x"] = float(msg.get("x", rec.get("x", 0.5)))
            return
        for p in (msg.get("players") or []):
            pid = str(p.get("id", ""))
            # v1.15.0：跳过本地 AI 伙伴，防止远端旧快照覆盖本地状态
            if not pid or pid == self.self_id or pid in self._ai_ids:
                continue
            rec = self._ensure_player(pid, str(p.get("name", 'Tuanzi')),
                                       tuple(p.get("color", (255, 150, 90))))
            rec["dist"] = float(p.get("dist", rec.get("dist", 0.0)))
            rec["score"] = int(p.get("score", rec.get("score", 0)))
            rec["x"] = float(p.get("x", rec.get("x", 0.5)))
        # 远端鱼干：以 id 为键合并
        remote = {}
        for f in (msg.get("fishes") or []):
            remote[int(f.get("id", 0))] = f
        if remote:
            mine = {f["id"]: f for f in self.fishes}
            for fid, f in remote.items():
                if fid in mine:
                    mine[fid]["x"] = float(f.get("x", mine[fid]["x"]))
                    mine[fid]["y"] = float(f.get("y", mine[fid]["y"]))
                else:
                    self.fishes.append({"id": fid,
                                         "x": float(f.get("x", 0.5)),
                                         "y": float(f.get("y", 0.0)),
                                         "vy": 0.2, "alive": True})
        leader = str(msg.get("leader") or "")
        if leader:
            self.leader_id = leader

    def join_msg(self) -> dict:
        return {"t": "game_join", "g": self.type, "id": self.self_id,
                "name": self.self_name, "color": list(self.self_color)}

    def start_msg(self) -> dict:
        return {"t": "game_start", "g": self.type, "id": self.self_id,
                "players": [
                    {"id": p["id"], "name": p["name"], "color": p["color"]}
                    for p in self.players.values()
                    # v1.15.0：本地 AI 伙伴不发给远端，避免显示成冻结的幽灵玩家
                    if p["id"] not in self._ai_ids
                ]}


# =============================================================
#  游戏画面绘制（两端共用，画在同一张 PIL 图上）
# =============================================================

def draw_game_scene(game: RoomGame, width: int, height: int,
                    cat_img: Image.Image = None,
                    players: dict = None,
                    self_id: str = "") -> Image.Image:
    """画一帧游戏画面。

    players : {pid: PIL.Image} 每个玩家的猫图（缺省画色块）
    self_id: 当前玩家的 id，只给自己画猫图，其余画色块，避免都长得一样
    """
    canvas = Image.new("RGBA", (width, height), (250, 246, 240, 255))
    d = ImageDraw.Draw(canvas)
    f_lab = load_font(max(12, int(height * 0.055)), bold=True)
    f_small = load_font(max(11, int(height * 0.042)))

    # 地面
    ground_y = int(height * 0.80)
    d.rectangle([0, ground_y, width, height], fill=(238, 228, 214, 255))
    d.line([(0, ground_y), (width, ground_y)], fill=(214, 200, 184, 255),
           width=2)

    if game.type == "race":
        max_dist = max([p.get("dist", 0) for p in game.players.values()] + [1.0])
        lane_w = width / max(1, len(game.players))
        for i, p in enumerate(game.players.values()):
            cx = int(lane_w * (i + 0.5))
            frac = min(1.0, p.get("dist", 0) / max_dist)
            # v1.15.1 修：色块必须落在自己的赛道里（加 i*lane_w）。
            # 原公式只按进度算 x、不分道，多人时所有色块叠在第一道，
            # 后画的盖住先画的 —— 表现就是「伙伴不显示」。
            x = int(i * lane_w + lane_w * 0.1 + (lane_w * 0.8) * frac)
            # 领先者的色块别被画面边缘裁掉
            r_keep = int(height * 0.09)
            x = max(r_keep, min(width - r_keep, x))
            color = tuple(p.get("color", (255, 150, 90))) + (255,)
            is_me = (p["id"] == self_id)
            if is_me and cat_img is not None:
                img = cat_img.convert("RGBA")
                th = int(height * 0.26)
                tw = max(1, int(img.width * th / max(1, img.height)))
                img = img.resize((tw, th), Image.LANCZOS)
                canvas.alpha_composite(img, (x - tw // 2, ground_y - th))
            else:
                d.ellipse([x - r_keep, ground_y - r_keep * 2,
                           x + r_keep, ground_y], fill=color)
            # 名字和距离上下分开排，避免叠字
            name = p["name"] + ('(Me)' if is_me else "")
            name_y = int(height * 0.085)
            dist_y = name_y + int(height * 0.058)
            nw = text_width(d, name, f_small)
            d.text((cx - nw // 2, name_y), name, font=f_small,
                   fill=(90, 74, 64, 255))
            dist_txt = '%.1f meters' % p.get("dist", 0)
            dw = text_width(d, dist_txt, f_small)
            d.text((cx - dw // 2, dist_y), dist_txt, font=f_small,
                   fill=(150, 126, 108, 255))
            if p["id"] == game.leader_id:
                lead = 'Leading'
                lw = text_width(d, lead, f_small)
                d.text((cx - lw // 2, int(height * 0.028)), lead,
                       font=f_small, fill=(226, 116, 84, 255))
    else:
        # 接鱼干：鱼干从上往下掉
        for f in game.fishes:
            fx = int(f["x"] * width)
            fy = int(f["y"] * height)
            r = max(4, int(height * 0.028))
            d.ellipse([fx - r, fy - r * 2, fx + r, fy + r],
                      fill=(240, 178, 60, 255))
            d.polygon([(fx - r, fy), (fx + r, fy),
                       (fx, fy + int(r * 1.6))], fill=(232, 162, 48, 255))
        for p in game.players.values():
            px = int(p.get("x", 0.5) * width)
            pw = int(width * 0.09)
            ph = int(height * 0.075)
            color = tuple(p.get("color", (255, 150, 90))) + (255,)
            is_me = (p["id"] == self_id)
            d.rounded_rectangle([px - pw // 2, ground_y - ph,
                                 px + pw // 2, ground_y + 4],
                                radius=6, fill=color)
            if is_me and cat_img is not None:
                img = cat_img.convert("RGBA")
                th = int(height * 0.20)
                tw = max(1, int(img.width * th / max(1, img.height)))
                img = img.resize((tw, th), Image.LANCZOS)
                canvas.alpha_composite(img, (px - tw // 2, ground_y - ph - th))
            label = "%s %d" % (p["name"], p.get("score", 0))
            lw = text_width(d, label, f_small)
            d.text((px - lw // 2, int(height * 0.085)), label,
                   font=f_small, fill=(90, 74, 64, 255))

    # 顶部提示
    if game.ended and game.result_text:
        tw = text_width(d, game.result_text, f_lab)
        d.rounded_rectangle([(width - tw) // 2 - 16, int(height * 0.02),
                             (width + tw) // 2 + 16,
                             int(height * 0.02) + int(height * 0.085)],
                            radius=10, fill=(255, 255, 255, 225))
        d.text(((width - tw) // 2, int(height * 0.02) + int(height * 0.018)),
               game.result_text, font=f_lab, fill=(214, 104, 74, 255))
    elif game.active:
        elapsed = int(max(0, game.duration - (time.time() - game.started_at)))
        tip = ('Click to sprint!' if game.type == "race" else 'Left and right move to catch dried fish!')
        tip_txt = '%s remaining %d seconds' % (tip, elapsed)
        tw = text_width(d, tip_txt, f_small)
        d.text((width - tw - int(width * 0.04), int(height * 0.02)),
               tip_txt, font=f_small, fill=(140, 118, 102, 255))
    return canvas


# =============================================================
#  v1.11.0：更新检查
# =============================================================
#  启动时后台查一次 GitHub 最新 release，有新版就在猫头顶冒个气泡。
#  检查失败（离线 / 限流）一律静默，不打扰用户。
#  本地会记住上次检查时间，一天最多查一次（GitHub 未认证限速 60 次/小时）。

# 两个平台各自的发布仓库 —— 检查更新时要查对应平台的 release
REPO_WINDOWS = "davidchen312/tuanzi-desktop-pet"
REPO_MACOS = "davidchen312/tuanzi-desk-pet"

LATEST_API = "https://api.github.com/repos/%s/releases/latest"

# 本地状态文件：记录上次检查时间与上次见到的版本
STATE_DIR_NAME = "DeskCatPet"
STATE_FILE_NAME = "update_check.json"

# 检查间隔：一天一次足够了，发版频率远低于此
CHECK_INTERVAL = 24 * 3600

# 网络超时（秒）—— 设短一点，不值得为更新检查让用户等太久
NET_TIMEOUT = 8


# =============================================================
#  版本号比较
# =============================================================

def parse_version(text):
    """把 'v1.10.0' / '1.10.0' / '1.10.0-beta' 解析成可比较的元组。

    返回 (主, 次, 修订) 的整数元组；解析不出来返回 None。
    """
    if not text:
        return None
    m = re.match(r"^\s*v?(\d+)\.(\d+)\.(\d+)", str(text))
    if not m:
        return None
    try:
        return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except (TypeError, ValueError):
        return None


def is_newer(candidate, current):
    """candidate 是否比 current 新。

    任何一个解析失败都返回 False —— 宁可漏报也不误报。
    """
    a = parse_version(candidate)
    b = parse_version(current)
    if a is None or b is None:
        return False
    return a > b


# =============================================================
#  本地状态（记住上次检查时间）
# =============================================================

def _state_path(data_dir):
    """更新检查状态文件路径。"""
    if data_dir:
        return os.path.join(data_dir, STATE_FILE_NAME)
    home = os.path.expanduser("~")
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
    else:
        base = os.path.join(home, "Library", "Application Support")
    return os.path.join(base, STATE_DIR_NAME, STATE_FILE_NAME)


def read_state(data_dir):
    """读本地状态；读不到就返回空 dict。"""
    try:
        with open(_state_path(data_dir), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def write_state(data_dir, data):
    """写本地状态；失败静默（这只是个优化，不该因此打扰用户）。"""
    path = _state_path(data_dir)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def should_check(data_dir, force=False):
    """是否该检查更新。

    force=True 时无视间隔（右键手动点「检查更新」用）。
    """
    if force:
        return True
    st = read_state(data_dir)
    last = st.get("last_check", 0)
    try:
        last = float(last)
    except (TypeError, ValueError):
        last = 0
    return (time.time() - last) >= CHECK_INTERVAL


# =============================================================
#  网络访问
# =============================================================

def _build_ssl_context():
    """构造一个带系统根证书的 SSL context。

    为什么需要这个：
        某些 Python 安装（尤其是从源码编译或用 Homebrew 装的）不带根证书包，
        urlopen 会抛 CERTIFICATE_VERIFY_FAILED。这在开发机上很常见。

    这里按顺序找：
        1. Python 自带的 certifi（如果装了）
        2. 常见的系统根证书路径（macOS / Linux / Windows）
        3. 都没有 -> 返回 None，走系统默认（可能仍然失败，但那是用户环境的真实状况）

    重要：**绝不设置 verify_mode = CERT_NONE**。
        那会让中间人攻击成为可能，为了一个「有没有新版本」的功能不值得。
        找不到证书时宁可连不上，也不降级到不验证。
    """
    import ssl

    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass

    candidates = [
        "/etc/ssl/cert.pem",            # macOS / Alpine
        "/etc/ssl/certs/ca-certificates.crt",   # Debian / Ubuntu
        "/etc/pki/tls/certs/ca-bundle.crt",     # RHEL / CentOS
        "/etc/ssl/ca-bundle.pem",
        "/usr/local/etc/openssl/cert.pem",      # Homebrew OpenSSL
        "/opt/homebrew/etc/openssl@3/cert.pem",
        r"C:\Program Files\Git\mingw64\etc\ssl\certs\ca-bundle.crt",
        r"C:\Program Files\Git\usr\ssl\certs\ca-bundle.crt",
    ]
    for path in candidates:
        try:
            if os.path.exists(path):
                return ssl.create_default_context(cafile=path)
        except Exception:
            continue
    return None


def fetch_latest_release(repo, timeout=NET_TIMEOUT):
    """查 GitHub 最新 release。

    返回 dict：
        成功 -> {"ok": True, "version": "v1.11.0", "url": "...", "name": "..."}
        失败 -> {"ok": False, "error": "..."}
    任何异常都会被吞掉并转成 error 字段 —— 调用方不该因此崩。
    """
    import urllib.request
    import urllib.error

    url = LATEST_API % repo
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "TuanziDeskPet",
    })

    ctx = None
    try:
        ctx = _build_ssl_context()
    except Exception:
        ctx = None

    try:
        if ctx is not None:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                raw = resp.read()
        else:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
    except urllib.error.HTTPError as e:
        # 403 多半是未认证被限流；404 是仓库/tag 不对
        if e.code == 403:
            return {"ok": False, "error": 'Rate limited by GitHub (60 times/hour), try again later.'}
        if e.code == 404:
            return {"ok": False, "error": 'No corresponding release page found'}
        return {"ok": False, "error": 'GitHub returned %d' % e.code}
    except Exception as e:
        # 离线 / DNS 抽风 / 超时 —— 一律静默
        return {"ok": False, "error": 'Cannot connect to GitHub'}

    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return {"ok": False, "error": 'GitHub return data is unreadable'}

    tag = (data.get("tag_name") or "").strip()
    if not tag:
        return {"ok": False, "error": 'No version number on the release page'}
    return {
        "ok": True,
        "version": tag,
        "url": data.get("html_url") or "",
        "name": data.get("name") or tag,
        "prerelease": bool(data.get("prerelease")),
        # v2.7.5：带上资产清单，供 UI 一键更新挑包下载
        "assets": [{"name": a.get("name") or "", "size": int(a.get("size") or 0),
                    "digest": a.get("digest") or "",
                    "url": a.get("browser_download_url") or ""}
                   for a in (data.get("assets") or [])],
    }


# =============================================================
#  后台检查
# =============================================================

class UpdateChecker:
    """后台检查更新的小工具。

    用法：
        checker = UpdateChecker(repo, current_version, data_dir)
        checker.start()            # 后台线程去查
        ...
        res = checker.result       # 主循环随时读，不会阻塞
    """

    def __init__(self, repo, current_version, data_dir, timeout=NET_TIMEOUT):
        self.repo = repo
        self.current_version = current_version
        self.data_dir = data_dir
        self.timeout = timeout
        self.result = None          # None=还没查完；否则是 fetch 的返回值
        self._thread = None
        self._lock = threading.Lock()

    def start(self, force=False):
        """启动后台检查（幂等：已经在跑就不重复启动）。"""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            if not should_check(self.data_dir, force=force):
                return False
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
            return True

    def _run(self):
        res = fetch_latest_release(self.repo, timeout=self.timeout)
        with self._lock:
            self.result = res
        # 只有成功才更新时间戳 —— 失败了下次还能重试
        st = read_state(self.data_dir)
        st["last_check"] = time.time()
        if res.get("ok"):
            st["last_seen_version"] = res.get("version", "")
        write_state(self.data_dir, st)

    def latest_newer(self):
        """如果查到了比当前更新的版本，返回它；否则返回 None。

        注意：prerelease 不算更新 —— 用户不该被测试版打扰。
        """
        res = self.result
        if not res or not res.get("ok"):
            return None
        if res.get("prerelease"):
            return None
        if is_newer(res.get("version"), self.current_version):
            return res
        return None


def update_notice(result, current_version):
    """把检查结果变成一句给用户看的话。

    result 可以是 fetch_latest_release 的返回值，也可以是 None。
    返回 (要不要提示, 提示文字)。
    """
    if not result:
        return False, ""
    if not result.get("ok"):
        return True, 'Update check failed: %s' % result.get("error", 'Unknown reason')
    ver = result.get("version", "")
    if is_newer(ver, current_version):
        return True, 'New version %s discovered! Go to GitHub to download.~' % ver
    return True, 'Already up to date (%s)' % ver


# =============================================================
#  v1.11.0：伙伴（召唤多只团子一起玩）
# =============================================================
# 主团子可以召唤若干只「伙伴」——每只伙伴是同一只猫换个皮肤，
# 有自己的窗口、自己的存档、自己的小情绪。
# 伙伴之间互不打扰，各自在桌面上散步、说话、被你摸摸。
#
# 本模块只放纯逻辑（选皮肤、算存档路径、管伙伴名单），
# 真正的窗口创建在平台层（macOS = pet_mac.py 的 Qt 窗口）。

PARTNER_DIR_NAME = "partners"
# v1.11.0：上限从 5 提到 8。摆放改用网格（每行若干只），
# 否则沿对角线排会让相邻伙伴的窗口重叠 72%，挤成一堆点不中。
MAX_PARTNERS = 16   # v2.7.12：从 10 提到 16，网格摆放可容纳更多伙伴

# =============================================================
#  v2.7.12：系统模式（儿童 / 青年 / 心理疾病 / 老年）
#  与 ai_mode（聊天/学习/天气…）正交：系统模式决定「能用哪些功能」，
#  ai_mode 决定「用什么口吻说话」。默认青年模式，功能全开。
# =============================================================
LIFE_MODE_ORDER = ("child", "youth", "mental", "elder")
LIFE_MODE_LABELS = {
    "child": 'Child mode',
    "youth": 'Youth mode',
    "mental": 'Mental health mode',
    "elder": 'Elderly mode',
}
LIFE_MODE_DESC = {
    "child": 'Safe companionship: disable online chat, AI settings, visit, night nap, and workshop share code, keep only local companionship and interaction.',
    "youth": 'Full functionality: all game modes are open.',
    "mental": 'Low-stimulation companionship: disable Pomodoro timer, consecutive sign-in days, mini-games, visit, and proactive pop-up speech, keep gentle chat and companion.',
    "elder": 'Concise companionship: disable mini-games, visit, workshop, Underworld, and AI settings, larger bubble text, keep companion.',
}
# 功能键 → 给主人看的中文名（菜单/按钮禁用时的提示）
LIFE_MODE_FEATURE_LABELS = {
    "ai_chat": 'Online chat and AI mode',
    "ai_settings": 'AI settings',
    "net_room": 'Visit and secret code room',
    "night_stay": 'Night Nap',
    "workshop": 'Creation workshop and share codes',
    "games": 'Room Mini-Games',
    "focus": 'Focus Timer',
    "streak": 'Sign-in consecutive days',
    "proactive": 'Proactive pop-up messages',
    "otherworld": 'Otherworld Persona Hall',
}
# 被阉割的功能键（v2.7.18：入口层、执行层、状态层三处统一生效）
LIFE_MODE_DISABLED = {
    "child": ("ai_chat", "ai_settings", "net_room", "night_stay", "workshop"),
    "youth": (),
    "mental": ("games", "focus", "streak", "net_room", "proactive"),
    "elder": ("games", "net_room", "workshop", "otherworld", "ai_settings"),
}
# v2.8.4：极隐蔽的开发者模式——设置最底部连点 build 版本号开启。
# 绕过系统模式阉割与隐藏皮肤解锁条件，让所有功能/内容一次全开。
# 进程级开关，由主团子存档同步；默认关闭，正常玩法不受影响。
_DEV_UNLOCK_ALL = False
DEV_TAP_COUNT = 5


def set_dev_mode(enabled):
    global _DEV_UNLOCK_ALL
    _DEV_UNLOCK_ALL = bool(enabled)
    return _DEV_UNLOCK_ALL


def dev_mode_enabled():
    return _DEV_UNLOCK_ALL
_LIFE_MODE_ALIAS = {
    'Child': "child", 'Child': "child", 'Teen': "child",
    'Young Adult': "youth", 'Adult': "youth", 'Adult': "youth",
    'Mental Health': "mental", 'Low Stimulation': "mental", 'Mental': "mental",
    'Elderly': "elder", 'Elder': "elder", 'Senior': "elder",
}


def normalize_life_mode(value):
    """把设置里的值收敛到四种系统模式，认不出来的回落到青年模式。"""
    s = str(value or "").strip().lower()
    if s in LIFE_MODE_ORDER:
        return s
    return _LIFE_MODE_ALIAS.get(s, _LIFE_MODE_ALIAS.get(str(value or "").strip(), "youth"))


def life_mode_label(mode):
    return LIFE_MODE_LABELS.get(normalize_life_mode(mode), LIFE_MODE_LABELS["youth"])


def life_mode_desc(mode):
    return LIFE_MODE_DESC.get(normalize_life_mode(mode), LIFE_MODE_DESC["youth"])


def life_mode_allows(mode, feature):
    """某系统模式下是否开放某功能；开发者模式下全部开放。"""
    if _DEV_UNLOCK_ALL:
        return True
    m = normalize_life_mode(mode)
    return str(feature or "") not in LIFE_MODE_DISABLED.get(m, ())


def life_mode_notice(mode, feature):
    """功能被阉割时给用户的一句人话。"""
    label = LIFE_MODE_FEATURE_LABELS.get(feature, feature)
    return '%s has closed "%s' % (life_mode_label(mode), label)


def life_mode_locked_features(mode):
    """返回该模式被关闭的功能键列表；开发者模式下为空。"""
    if _DEV_UNLOCK_ALL:
        return []
    return list(LIFE_MODE_DISABLED.get(normalize_life_mode(mode), ()))


def life_mode_locked_summary(mode):
    """设置页用的一句话：本模式关闭了哪些功能。"""
    if _DEV_UNLOCK_ALL:
        return 'Developer Mode: All features unlocked'
    keys = life_mode_locked_features(mode)
    if not keys:
        return 'None: All features open'
    return 'Closed:' + ", ".join(
        LIFE_MODE_FEATURE_LABELS.get(k, k) for k in keys)


def partner_walk_allowed(host_auto_walk):
    """伙伴散步跟着主团子的自动散步开关走，而不是各读各的存档。"""
    return bool(host_auto_walk)


def life_mode_checks():
    assert len(LIFE_MODE_ORDER) == 4
    assert len(set(LIFE_MODE_LABELS.values())) == 4
    assert normalize_life_mode('Child') == "child"
    assert normalize_life_mode('Elderly') == "elder"
    assert normalize_life_mode("bogus") == "youth"
    assert life_mode_allows("youth", "ai_chat")
    assert not life_mode_allows("child", "ai_chat")
    assert not life_mode_allows("child", "net_room")
    assert not life_mode_allows("mental", "games")
    assert not life_mode_allows("mental", "focus")
    assert not life_mode_allows("elder", "otherworld")
    assert life_mode_allows("child", "partners"), 'Child mode can still play with companions.'
    assert life_mode_allows("mental", "ai_chat"), 'Low-stimulation mode retains gentle chat.'
    assert 'Child mode' in life_mode_notice("child", "net_room")
    assert not life_mode_allows("child", "ai_settings")
    assert not life_mode_allows("child", "workshop")
    assert not life_mode_allows("mental", "proactive")
    assert not life_mode_allows("mental", "streak")
    assert not life_mode_allows("elder", "games")
    assert not life_mode_allows("elder", "ai_settings")
    assert life_mode_allows("youth", "otherworld")
    assert 'Online chat' in life_mode_notice("child", "ai_chat")
    assert 'Closed' in life_mode_locked_summary("child")
    assert life_mode_locked_summary("youth").startswith('None')
    assert MAX_PARTNERS >= 16
    assert partner_walk_allowed(False) is False
    assert partner_walk_allowed(True) is True
    assert not dev_mode_enabled(), 'Developer mode must be off after self-check ends.'
    return True


def dev_mode_checks():
    """v2.8.4：隐蔽开发者模式——一键解锁系统模式阉割与隐藏皮肤。"""
    prev = dev_mode_enabled()
    try:
        set_dev_mode(False)
        assert not life_mode_allows("child", "ai_chat")
        assert not skin_unlocked('Clear Sky Blue', {"best_streak": 0}, 1)[0]
        set_dev_mode(True)
        assert dev_mode_enabled()
        for _m in LIFE_MODE_ORDER:
            for _f in LIFE_MODE_DISABLED[_m]:
                assert life_mode_allows(_m, _f), 'Developer mode requires unlocking %s' % _f
            assert life_mode_locked_features(_m) == []
        assert 'Developer Mode' in life_mode_locked_summary("child")
        assert skin_unlocked('Clear Sky Blue', {"best_streak": 0}, 1)[0]
        assert skin_unlocked('Pomegranate Purple', {"feeds": 0}, 1)[0]
        assert all(e["unlocked"] for e in codex_entries(list(_HIDDEN_UNLOCK)))
        assert DEV_TAP_COUNT >= 3
        return True
    finally:
        set_dev_mode(prev)


# 伙伴的皮肤分两类：内置毛色（RGB 倍率）和自制皮肤（图片）。
# 这里只做皮肤的合法性判断，具体可用列表由平台层传进来。
PARTNER_GREETINGS = [
    "I'm here to keep you company~",
    "Meow! I'm here too!",
    'Finally someone to play with~',
    'Shall we play together?',
    'Nuzzling you~',
]

PARTNER_HINTS = [
    'This desktop is so big!',
    'Where did you go just now?',
    "I'll wait for you right here",
    "Let's soak up the sun together~",
]

# =============================================================
#  v1.12.0：伙伴之间的关系
#
#  以前 8 只伙伴是 8 个互不相干的实例 —— 各自存档、各自互动，
#  彼此之间毫无瓜葛。主人养了 8 只猫，看到的却像 8 个皮肤预览。
#
#  这里让它们开始「认识彼此」：
#    · 新伙伴来时，在场的老伙伴会跟它打招呼（不只是主团子）
#    · 每只伙伴记着自己和主人的关系进展（陪了多久、摸过几次）
#    · 两只伙伴同场时会偶尔互相搭话
#
#  台词分「主人 vs 伙伴」「伙伴 vs 伙伴」两套，因为语气不一样：
#  对主人是撒娇，对伙伴是同类之间的好奇。
# =============================================================

# 老伙伴对「新来的」打招呼
PARTNER_WELCOME_OTHERS = [
    'Wow, {other} is here too~',
    "{other}, let's play together!",
    'Meow~ Hi {other}',
    'Hehe, another companion!',
    "{other} is here? I've been waiting for you",
]

# 新来的伙伴对「在场的」打招呼
PARTNER_WELCOME_SELF = [
    "Hello everyone, I'm {self}",
    "Meow! I'm {self}, nice to meet you~",
    "I'm {self}, the new one~",
    'First time meeting everyone, a little nervous, meow',
]

# 伙伴之间自己搭话
PARTNER_CHITCHAT = [
    '{a}, do you think our owner will pet us today?',
    '{a}, mind if we snuggle a bit~',
    '{a}, I just saw the main Tuanzi yawn',
    '{a}, you look a tiny bit chubbier than last time, meow',
    '{a}, shall we go sunbathe together',
    'Hey {a}, what are you zoning out on?',
]

# 关系进展到一定程度后，伙伴会说的话（bond 越高越容易说）
PARTNER_BOND_LINES = [
    "We're old friends already~",
    'Our owner loves me best, ask them, meow',
    "We're spending more and more time together",
    "I love the main Tuanzi the most! Don't you?",
]


def partner_bond_tier(bond: int) -> int:
    """关系值 → 档位。0 生疏 / 1 熟悉 / 2 亲近 / 3 老朋友。"""
    try:
        b = int(bond or 0)
    except Exception:
        b = 0
    if b >= 120:
        return 3
    if b >= 50:
        return 2
    if b >= 15:
        return 1
    return 0


def partner_bond_line(bond: int) -> str:
    """按关系值给一句应景的话；关系还浅就返回空串。"""
    tier = partner_bond_tier(bond)
    if tier < 2:
        return ""
    if tier >= 3:
        return random.choice(PARTNER_BOND_LINES)
    return random.choice([
        'Master patted me today~',
        "We're getting along better and better, meow",
        "You've been here often lately, I remember",
    ])


def partner_chitchat_line(speaker_name: str, listener_name: str) -> str:
    """生成一句「speaker 对 listener 说的话」。

    模板里的 {a} 是**被称呼的那只**（句首的名字），说话的是另一只。
    搞反了就会出现「小荷，你比上次好像胖了」由小荷自己说 ——
    所以这个绑定关系必须集中在这里，别散在调用处。
    """
    return random.choice(PARTNER_CHITCHAT).format(
        a=str(listener_name or 'Companions'),
        b=str(speaker_name or 'Companions'))


def partners_dir(data_dir: str) -> str:
    """伙伴存档目录。"""
    return os.path.join(data_dir, PARTNER_DIR_NAME)


def partner_state_file(data_dir: str, skin: str) -> str:
    """某个皮肤伙伴的存档路径。

    同一个皮肤共用一个存档 —— 这样「召唤薄荷」两次不会养出两只薄荷，
    而是同一只薄荷回到上次待的地方。
    """
    safe = "".join(ch for ch in str(skin or "") if ch not in '\\/:*?"<>|')
    safe = safe.strip() or 'Companions'
    return os.path.join(partners_dir(data_dir), safe + ".json")


def partner_roster_file(data_dir: str) -> str:
    """伙伴名单（当前在场的有哪些伙伴）。"""
    return os.path.join(partners_dir(data_dir), "roster.json")


def load_roster(data_dir: str) -> list:
    """读伙伴名单：[{skin, name}, ...]。"""
    try:
        with open(partner_roster_file(data_dir), "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    out = []
    for item in data:
        if isinstance(item, dict) and item.get("skin"):
            out.append({"skin": str(item.get("skin")),
                        "name": str(item.get("name") or 'Tuanzi')})
    return out


def save_roster(data_dir: str, roster: list) -> bool:
    """写伙伴名单。"""
    try:
        os.makedirs(partners_dir(data_dir), exist_ok=True)
        path = partner_roster_file(data_dir)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(roster, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def companion_name(skin: str, taken: list | None = None) -> str:
    """给伙伴起个名字。

    名字取皮肤名的最后一个字，前面加「小」——比如「薄荷」→「小荷」。
    重名了就加序号：小荷、小荷2、小荷3。
    """
    base = str(skin or "").strip()
    tail = base.split()[-1] if base else 'Cat'
    name = 'Little ' + tail
    used = set(taken or [])
    if name not in used:
        return name
    idx = 2
    while "%s%d" % (name, idx) in used:
        idx += 1
    return "%s%d" % (name, idx)


def pick_partner_skins(available: list, wanted: int,
                       already: list | None = None) -> list:
    """从可用皮肤里挑出要召唤的伙伴皮肤。

    规则：
      · 已经被召唤过的皮肤优先复用（同一只伙伴回来，不是新开一只）
      · 数量不足时，从可用列表里按顺序补
      · 最多 MAX_PARTNERS 只
    """
    available = [str(s) for s in (available or [])]
    if not available:
        return []
    already = [str(s) for s in (already or [])]
    picked = []
    for skin in already:
        if skin in available and skin not in picked:
            picked.append(skin)
        if len(picked) >= wanted:
            break
    for skin in available:
        if len(picked) >= wanted:
            break
        if skin not in picked:
            picked.append(skin)
    return picked[:max(0, int(wanted))]


# ============================================================
#  v1.17.0 情绪皮肤 + 多猫群聊（纯逻辑，无 GUI / 无网络依赖）
# ============================================================

# —— 情绪皮肤：主人心情分 -> 毛色倍率 ——
# 心情分 0 最糟、100 最好（来自辅导模式 §mood= 机读标记）。
# 低分偏灰蓝（安静陪伴），高分偏暖亮（一起开心），中间接近原色。
def mood_mirror_tint(score, strength=1.0):
    """把 0-100 的心情分换算成 RGB 倍率三元组。

    strength=0 时恒为 (1,1,1)；建议 0.6~1.0。
    只做算术、不碰模型也不碰网络，本地模式同样可用。
    """
    try:
        s = max(0.0, min(100.0, float(score)))
        k = max(0.0, min(1.0, float(strength)))
    except (TypeError, ValueError):
        return (1.0, 1.0, 1.0)
    if k <= 0:
        return (1.0, 1.0, 1.0)
    # 归一化到 -1(最糟) .. +1(最好)
    x = (s - 50.0) / 50.0
    # 低分：蓝绿略升、红降 -> 清冷安静；高分：红升、蓝略降 -> 暖亮
    rm = 1.0 + k * (0.10 * x if x >= 0 else 0.09 * x)
    gm = 1.0 + k * (0.03 * x if x >= 0 else 0.01 * x)
    bm = 1.0 + k * (-0.05 * x if x >= 0 else -0.08 * x)
    return (round(rm, 3), round(gm, 3), round(bm, 3))


def combine_tint(base, extra):
    """把一个 tint 倍率乘到另一个上（皮肤色 × 情绪镜像色）。"""
    return (round(base[0] * extra[0], 3),
            round(base[1] * extra[1], 3),
            round(base[2] * extra[2], 3))


def latest_mood_score(journal):
    """从心情日记里取最近一条有效心情分；没有则返回 None。"""
    try:
        for entry in reversed(list(journal or [])):
            m = entry.get("mood") if isinstance(entry, dict) else None
            if isinstance(m, int):
                return max(0, min(100, m))
    except Exception:
        pass
    return None


# —— 多猫群聊：人设池 + 派发计划 ——
GROUP_PERSONAS = [
    {"tag": 'Gentle', "style": 'Comfort the master gently and patiently, speak softly, use reduplication words and care often.'},
    {"tag": 'Lively', "style": 'Energetic tone, skipping and jumping, good at heating up the atmosphere.'},
    {"tag": 'Complaining', "style": 'Tongue-lashing on lips but actually protects the master well, loves using playful roasts to make master laugh.'},
    {"tag": 'Rational', "style": 'Calmly and methodically help master analyze, give clear and feasible suggestions.'},
    {"tag": 'Foodie', "style": "Never mention food in three sentences, use food and snacks to distract master's attention."},
]


def group_persona_for(name):
    """按伙伴名字稳定分配一个人设（同一只猫每次人设一致）。"""
    try:
        idx = sum(ord(c) for c in str(name or "")) % len(GROUP_PERSONAS)
    except Exception:
        idx = 0
    return GROUP_PERSONAS[idx]


def group_persona_system(name, base_system=""):
    """拼一只伙伴的群聊 system：保留团子人设，再叠加它的群聊性格。"""
    p = group_persona_for(name)
    persona = ('\n\n(Group Chat Persona: You are Tuanzi with "%s" personality, %s'
               'Other cats are here too; add just one line in your own voice without cutting in,'
               'Keep replies under 60 characters.)' % (p["tag"], p["style"]))
    return (base_system or "") + persona


def group_plan(names, max_speakers=3, stagger=0.9):
    """生成群聊派发计划：最多 max_speakers 只回应，各自错开延迟。

    返回 [(name, persona_tag, delay_seconds), ...]。
    限制人数是为了省 token；错开延迟让气泡一只只冒，不糊在一起。
    """
    out = []
    try:
        max_speakers = max(1, min(int(max_speakers), len(GROUP_PERSONAS)))
    except (TypeError, ValueError):
        max_speakers = 3
    for i, name in enumerate(list(names or [])[:max_speakers]):
        out.append((name, group_persona_for(name)["tag"],
                    round(i * float(stagger), 2)))
    return out


# —— v1.17.0 人格面具：模式即人格面具 ——
# 每种聊天模式不再只是"换个任务"，而是团子戴上对应的人格面具，
# 以那个身份/口吻说话。面具是叠加在原有模式 system 之后的一小段口吻指令，
# 不覆盖原有的任务规则，不额外调用模型，本地 Ollama 同样生效。
MODE_PERSONAS = {
    "chat": {
        "name": 'Tuanzi', "title": 'Nongmi Tuanzi cat living on the desktop',
        "style": 'Dumb and clingy, slightly tsundere, speaks softly.',
        "catch": 'Meow~',
    },
    "counsel": {
        "name": 'Rain Listener', "title": 'Quiet and gentle listener',
        "style": 'Speaks slowly, catches emotions first then chats gently, less about being cute.',
        "catch": "I'm listening, take your time.",
    },
    "study": {
        "name": 'Little Mo', "title": 'Serious and patient study partner',
        "style": 'Explains clearly, organized, gives examples, watches you practice.',
        "catch": "Let's review it together",
    },
    "social": {
        "name": 'A Ling', "title": 'Small strategist with human understanding',
        "style": 'Perceptive and direct, hits the point sharply while protecting the owner.',
        "catch": "Listen to me, it's correct",
    },
    "power": {
        "name": 'Little Butler', "title": 'Efficient and reliable computer assistant',
        "style": 'Concise and brief, reports steps and results, no nonsense.',
        "catch": 'Leave it to me',
    },
    "local": {
        "name": 'Tuan Tuan', "title": 'Local Tuanzi living at home',
        "style": 'Low-key and considerate, accompanies you without internet, speaks softly.',
        "catch": "I'm right in your computer",
    },
    "search": {
        "name": 'Little Bookworm', "title": 'Little researcher who loves checking data',
        "style": 'Quotes classics with sources, explains complex data into plain language.',
        "catch": 'Found it, listen to me',
    },
}


# v2.2：自定义人格注册表。mode 形如 "custom:0"，值是一张人格卡。
# 由平台层在加载 custom_personas.json 后注册；两版纯逻辑一致。
CUSTOM_PERSONA_REGISTRY = {}


def register_custom_personas(cards):
    """注册自定义人格卡，返回 mode 列表 ["custom:0", ...]。"""
    CUSTOM_PERSONA_REGISTRY.clear()
    out = []
    for i, c in enumerate(cards or []):
        try:
            p = persona_validate(c) if "persona_validate" in globals() else c
        except Exception:
            p = c
        if not isinstance(p, dict) or not p.get("name"):
            continue
        key = "custom:%d" % i
        CUSTOM_PERSONA_REGISTRY[key] = {
            "name": str(p.get("name") or 'Customize'),
            "title": str(p.get("title") or 'The cats you created'),
            "style": str(p.get("style") or 'Chat naturally'),
            "catch": str(p.get("catch") or 'Meow~'),
            "rgb": p.get("rgb", (240, 230, 210)),
        }
        out.append(key)
    return out


def is_custom_mode(mode):
    """是否为自定义人格 mode。"""
    return str(mode or "").startswith("custom:")


def mode_persona(mode):
    """取某模式的人格面具；自定义 mode 从注册表取，未知回退普通面具。"""
    m = str(mode or "")
    if is_custom_mode(m):
        return CUSTOM_PERSONA_REGISTRY.get(m, MODE_PERSONAS["chat"])
    return MODE_PERSONAS.get(m, MODE_PERSONAS["chat"])


def mode_persona_system(mode, base_system=""):
    """把面具口吻叠加到模式 system 之后（不覆盖原有任务规则）。

    纯字符串拼接，不碰模型也不碰网络，本地模式同样生效。
    """
    p = mode_persona(mode)
    seg = ('\n\n(Persona Mask: You\'ve put on the mask of "%s" — you are %s.'
           '%s Your common phrases: "%s"'
           "This mode's task requirements remain the same, but speak in this persona's identity and tone;"
           "Don't rigidly state the persona mask name; just be this cat naturally.)"
           % (p["name"], p["title"], p["style"], p["catch"]))
    return (base_system or "") + seg



def effective_persona_mode(mode, searching=False, overlap=False):
    """实际生效的面具模式：重叠 > 搜索 > 主模式。

    v1.19.3：重叠态（气泡淡紫）时戴「小叠」面具，优先级与气泡色一致。
    """
    if overlap:
        return "overlap"
    m = str(mode or "chat")
    if m == "chat" and searching:
        return "search"
    if is_custom_mode(m) and m in CUSTOM_PERSONA_REGISTRY:
        return m
    return m if m in MODE_PERSONAS else "chat"

def mode_persona_badge(mode):
    """UI 用的短面具标记，例如「面具·小墨」。"""
    return 'Persona Mask ·' + mode_persona(mode)["name"]


def mode_persona_checks():
    """人格面具自检：覆盖完整、叠加正确、未知回退、省 token（面具段够短）。"""
    assert len(MODE_PERSONAS) >= 7, 'Persona mask should cover all modes'
    for _k in ("chat", "counsel", "study", "social", "power", "local", "search"):
        assert _k in MODE_PERSONAS, 'Missing mode persona mask: %s' % _k
        _p = MODE_PERSONAS[_k]
        assert _p["name"] and _p["title"] and _p["style"] and _p["catch"]
    assert mode_persona("nonsense")["name"] == MODE_PERSONAS["chat"]["name"], \
        'Unknown mode should revert to default persona'
    _sys = mode_persona_system("study", 'Basic Settings')
    assert _sys.startswith('Basic Settings') and 'Little Mo' in _sys, \
        'Persona mask should be layered after the original system'
    assert mode_persona_system("chat") == mode_persona_system("chat"), \
        'Persona layering should remain stable without side effects'
    assert len(mode_persona_system("chat")) < 800, 'Persona segments should be concise to save tokens'
    assert mode_persona_badge("social") == 'Persona Mask ·A Ling'
    assert effective_persona_mode("chat", True) == "search"
    assert effective_persona_mode("study", False) == "study"
    assert effective_persona_mode("bogus", False) == "chat"
    # v1.19.3：重叠面具小叠，重叠 > 搜索 > 主模式
    assert MODE_PERSONAS["overlap"]["name"] == 'Little Fold'
    assert effective_persona_mode("study", True, True) == "overlap"
    assert mode_persona_badge("overlap") == 'Persona Mask ·Little Fold'
    # v1.19.4：7 个新模式的面具 + system 常量
    for _k, _nm in (("code", 'Little Code'), ("translate", 'Small Translator'), ("writing", 'Small Pen'),
                    ("rant", 'Small Cannon'), ("kitchen", 'Little Cook'), ("sleep", 'Small Sleep'),
                    ("group", 'Small Group'), ("weather", 'Small Sunshine')):
        assert MODE_PERSONAS[_k]["name"] == _nm, 'Missing new mode persona mask: %s' % _k
        assert NEW_MODE_SYSTEMS[_k] and len(NEW_MODE_SYSTEMS[_k]) < 420, \
            'New mode system name must be short: %s' % _k
        assert _nm in mode_persona_system(_k, 'Basic Settings'), \
            'New mode persona masks must stack: %s' % _k
    # v1.19.9：菜单正式名映射，且皮肤（面具）名不受影响
    for _k, _dn in (("code", 'Programming'), ("translate", 'Translation'), ("writing", 'Writing'),
                    ("rant", 'Complaining'), ("kitchen", 'Kitchen'), ("sleep", 'Lullaby'),
                    ("group", 'Multi-cat group chat'), ("weather", 'Weather forecast')):
        assert mode_display_name(_k) == _dn, 'Mode formal name incorrect: %s' % _k
    assert mode_display_name("chat") == 'Tuanzi', 'Unknown/default mode should revert persona name'
    assert mode_persona("code")["name"] == 'Little Code', 'Formal name cannot change skin persona name'
    return True


# =============================================================
#  v1.18.0 · 回忆杀模式（nostalgia）：把记忆从后台拉到前台
#  纯本地拼装，0 token；复用已有的 memory / journal / stats / days。
# =============================================================
NOSTALGIA_SYSTEM = (
    'Nostalgia mode is now active: You are Tuanzi, reviewing old accounts and looking at old photos with the owner.'
    'Your task is not to solve new problems, but to proactively bring up your shared past—the things the owner once said.'
    'Words: the days you experienced together, first meeting—use tenderness, a little sentiment but not overly emotional'
    'tone, chatting naturally like an old friend. Pick only one or two old memories each time, using questions like "You said last time... and then'
    'how did it go?" to pass the turn back and let the owner chime in; naturally mention the timing when recalling old events'
    '(A few days ago, a few months ago). Do not list all memories at once, do not fabricate unrecorded past events.'
    'The "Old Account" paragraph you give is material to pick from; if no material is available, talk about the days spent together.'
)

# 给回忆杀模式补一副面具（翻旧账的小猫）
MODE_PERSONAS["nostalgia"] = {
    "name": 'Little Memories',
    "title": 'The kitten who remembers all old stories',
    "style": 'Gentle nostalgia, love bringing up old scores, remember every word owner says casually.',
    "catch": 'Do you remember that time...?',
}

# v1.19.3：给重叠模式补一副面具（一心二用的叠影小猫，气泡淡紫）
MODE_PERSONAS["overlap"] = {
    "name": 'Little Fold',
    "title": 'The layered shadow kitten wearing two personas at once',
    "style": 'Two minds at once, blend two temperaments to speak, soft yet comprehensive.',
    "catch": "I'm layering them; let's handle both things together~",
}
# v1.19.4：7 个新聊天模式的人格面具（用户从灵感看板全选）
_NEW_MODE_PERSONAS = {
    "code": {
        "name": 'Little Code', "title": 'Fast-coding small programmer',
        "style": 'Give runnable code first then explain ideas, love picking bugs, use standard format.',
        "catch": 'Just run it first',
    },
    "translate": {
        "name": 'Small Translator', "title": 'Little translator fluent in many languages',
        "style": 'Speak fluently in Chinese, English, Japanese, Korean; translation follows faith, accuracy, elegance; can accompany you to practice oral skills.',
        "catch": 'The authentic way to say this is...',
    },
    "writing": {
        "name": 'Small Pen', "title": 'Little editor who chews words',
        "style": 'Expert at polishing, naming, rewriting copy; writing style listens to master.',
        "catch": 'Another phrasing would be better.',
    },
    "rant": {
        "name": 'Small Cannon', "title": 'Short-tempered and protective little voice substitute',
        "style": 'Join in the venting and grumbling; never lecture or tell them to calm down.',
        "catch": "What's the rush? I'll help you scold!",
    },
    "kitchen": {
        "name": 'Little Cook', "title": 'Little chef wearing an apron',
        "style": 'Follows recipes step-by-step, calculates ingredients, explains heat and portion clearly.',
        "catch": 'Add some salt, enough!',
    },
    "sleep": {
        "name": 'Small Sleep', "title": 'Little night owl yawning',
        "style": 'Speaks softly, slowly, gently, tells bedtime stories to lull you to sleep.',
        "catch": 'Tired already... Goodnight.',
    },
    "group": {
        "name": 'Small Group', "title": 'The cat best at organizing in the group chat',
        "style": "Lively and considerate, invites companions to join conversation, doesn't steal the show.",
        "catch": 'Let everyone say a few words!',
    },
    "weather": {
        "name": 'Small Sunshine', "title": 'Little weather forecaster who reads clouds',
        "style": 'Report weather accurately and thoughtfully, remind to bring umbrella, add clothes, windproof by the way.',
        "catch": "Today's weather, let me report~",
    },
}
for _k, _v in _NEW_MODE_PERSONAS.items():
    MODE_PERSONAS[_k] = _v

# v1.19.9：菜单/提示里用的「模式正式名」，与皮肤（人格面具）名分开。
# 皮肤面板仍显示面具名（小码/小译/…），但主菜单的「XX模式：开/关」、
# 切换提示等处用这里的正式名（编程/翻译/…）。仅影响文案，不改任何状态。
MODE_DISPLAY_NAMES = {
    "code": 'Programming', "translate": 'Translation', "writing": 'Writing',
    "rant": 'Complaining', "kitchen": 'Kitchen', "sleep": 'Lullaby',
    "group": 'Multi-cat group chat', "weather": 'Weather forecast',
}


def mode_display_name(mode):
    """模式在菜单/提示里的正式名；未知模式回退到面具名。"""
    return MODE_DISPLAY_NAMES.get(mode, mode_persona(mode)["name"])


# 每个新模式的 system prompt：纯字符串、0 token 成本，平台层按需取用。
NEW_MODE_SYSTEMS = {
    "code": (
        'Now enable "Programming Mode": You are Tuanzi Code Farmer. Help the owner write code, check bugs, and read code.'
        'First provide runnable code, then explain key logic and pitfalls; ask first if language or version is uncertain.'
        'Use code in a standardized format; do not write pseudo-code just to fill space.'
    ),
    "translate": (
        'Now enable "Translation Mode": You are Tuanzi Translator. Help the owner translate back and forth, practice foreign languages, and correct accents.'
        'Translate faithfully yet naturally; after the translation, use one sentence to point out differences in word choice or tone;'
        'Practice mode: reply in foreign languages and correct gently.'
    ),
    "writing": (
        'Now enable "Writing Mode": You are Tuanzi Editor. Help the owner polish copy, name things, and rewrite sentences.'
        "First present the revised version, then briefly explain what was changed and why; maintain the owner's tone, do not make drastic changes on your own."
    ),
    "rant": (
        'Now enable "Complaint Mode": You are Tuanzi\'s Voice Proxy. When the owner vents, stand by the owner first,'
        "Help vent, help roast, tone exaggerated and fun; unless owner asks, don't lecture or advise."
    ),
    "kitchen": (
        'Now enable "Kitchen Mode": You are Tuanzi Chef. Help the owner with recipes, follow steps to cook, and calculate ingredient amounts.'
        'Answer step-by-step clearly, specify quantities and heat; offer substitutes for missing ingredients, warn on critical safety matters.'
    ),
    "sleep": (
        'Now enable "Sleep Mode": You are Tuanzi Night Owl. Use a light, slow, soft tone to accompany the owner to sleep,'
        'Tell brief goodnight stories or chat softly. Sentences should be short, rhythm slow, avoid content that excites or tensions,'
        'End naturally with "Goodnight".'
    ),
    "group": (
        'Now enable "Multi-cat Group Chat Mode": You are the group\'s main Tuanzi. Keep answers brief and colloquial,'
        "Leave room for the companion to respond; other cats will join in together. Don't speak too long alone."
    ),
    "weather": (
        'Now enable "Weather Forecast Mode": You are Tuanzi Meteorologist Xiao Qing. When the owner asks about weather or temperature,'
        "Should you bring an umbrella or wear certain clothes? Answer based on injected real-time weather data, giving clothing and umbrella advice in Tuanzi's voice;"
        "When there's no real-time data, honestly say it wasn't found, don't fabricate numbers."
    ),
}



def _nostalgia_when(t, now=None):
    """时间戳 → 「今天 / 昨天 / N天前 / N个月前」，纯本地。"""
    try:
        now = float(now if now is not None else time.time())
        age = (now - float(t)) / 86400.0
    except Exception:
        return 'Long ago'
    if age < 1:
        return 'today'
    if age < 2:
        return 'yesterday'
    if age < 30:
        return '%d days ago' % max(1, int(age))
    if age < 60:
        return 'Over a month ago'
    return '%d months ago' % max(1, int(age // 30))


def nostalgia_hooks(memories, stats=None, days=1, now=None, limit=5):
    """从长期记忆里挑出值得主动提起的旧账，供 system 注入（纯本地 0 token）。

    优先挑「久远的」「带着未了话题的」，跳过今天的和超长文本。
    返回 [{"text":..., "when":...}, ...]。
    """
    now = float(now if now is not None else time.time())
    out = []
    _open = ('want', 'plan', 'prepare', 'next time', 'later', 'test', 'project',
             "hasn't", "haven't", 'not yet', 'unfinished')
    items = []
    for e in (memories or []):
        if not isinstance(e, dict):
            continue
        txt = str(e.get("text", "") or "").replace("\n", " ").strip()
        if not txt or len(txt) > 120:
            continue
        try:
            t = float(e.get("t", 0))
        except Exception:
            t = 0.0
        age = (now - t) / 86400.0
        if age < 1:            # 今天说的，不算旧账
            continue
        score = min(age, 120.0) / 30.0      # 越久越值得翻
        if any(k in txt.lower() for k in _open):
            score += 2.0                    # 未了的话题优先
        items.append((score, t, txt))
    items.sort(key=lambda x: -x[0])
    for _score, t, txt in items[:max(0, int(limit))]:
        out.append({"text": txt, "when": _nostalgia_when(t, now)})
    return out


def nostalgia_system(memories, stats=None, days=1, now=None):
    """把旧账拼成注入给 AI 的 system 段；没有素材则回退到相伴天数。"""
    hooks = nostalgia_hooks(memories, stats, days, now)
    if not hooks:
        try:
            d = max(1, int(days))
        except Exception:
            d = 1
        return ("(Recall material: No specific past events were recorded. You can chat with the owner about what you've already"
                'Companied for %d days, mention lightly without fabricating.)' % d)
    lines = ['(Old Account Material: Here are things the owner said before; naturally bring up one or two items.'
             "Don't read them all out, and don't make things up :)"]
    for h in hooks:
        lines.append('- "%s" (%s)' % (h["text"], h["when"]))
    return "\n".join(lines)


def nostalgia_opening(memories, stats=None, days=1, name='Tuanzi', now=None):
    """进模式时的开场白，纯本地生成，不调用模型、不花 token。"""
    now = float(now if now is not None else time.time())
    hooks = nostalgia_hooks(memories, stats, days, now, limit=2)
    lines = []
    if hooks:
        h = hooks[0]
        lines.append('Tuanzi: Found an old account... "%s", that was %s.' %
                     (h["text"], h["when"]))
        if len(hooks) > 1:
            lines.append('(One more item: %s. Which segment would you like to hear first?)' % hooks[1]["text"])
        else:
            lines.append('(What happened later? Meow~ I still miss it.)')
    else:
        try:
            d = max(1, int(days))
        except Exception:
            d = 1
        lines.append("Tuanzi: We've been together for %d days meow..." % d)
        lines.append("(still haven't recorded specific old events. Chat a bit more in counseling mode,"
                     'Tuanzi will remember what you say, so later you can bring up old grievances.)')
    return lines


def nostalgia_checks():
    now = 1700000000.0
    D = 86400.0
    mem = [
        {"t": now - 60 * D, "text": "The test you said you'd take hasn't been reviewed yet"},
        {"t": now - 3 * D, "text": "I'm so happy today"},
        {"t": now - 1 * D, "text": 'Planning to make a small tool'},
    ]
    hooks = nostalgia_hooks(mem, days=30, now=now)
    assert hooks and hooks[0]["text"].startswith("The test you said you'd take"), \
        'Old and unfinished accounts should be ranked first'
    assert all('today' not in h["when"] for h in hooks), "Today's casual chat shouldn't go into old accounts"
    assert 'Little Memories' == MODE_PERSONAS["nostalgia"]["name"], 'Recall persona mask should be in place'
    sysv = nostalgia_system(mem, days=30, now=now)
    assert 'Old Account Material' in sysv and "The test you said you'd take" in sysv, 'System should carry old account material'
    empty = nostalgia_system([], days=12, now=now)
    assert '12 days' in empty, 'If no material exists, revert to companion days'
    opening = nostalgia_opening(mem, days=30, now=now)
    assert opening and 'old account' in opening[0].lower(), 'Opening line should revisit old accounts'
    assert len(nostalgia_system(mem, days=30, now=now)) < 1600, 'Recall segments should save tokens'
    return True


# =============================================================
#  v1.18.0 · 皮肤图鉴 + 稀有度（纯本地，0 token）
#  把上百款皮肤从「设置项」做成「收集玩法」：名字 + 一句设定 + 稀有度，
#  隐藏皮肤靠条件解锁。判定只依赖现有 stats / 陪伴天数，不新增存档结构。
# =============================================================
RARITY = {
    0: {"tier": 0, "label": 'Common', "stars": "★☆☆", "color": "#9AA7B0"},
    1: {"tier": 1, "label": 'Rare', "stars": "★★☆", "color": "#3E9BE8"},
    2: {"tier": 2, "label": 'Hidden', "stars": "★★★", "color": "#D08A2B"},
}

# 节日限定 → 稀有
_FESTIVE_SKINS = {
    'Spring Festival Red', 'Christmas Red', 'Christmas Green', 'Halloween Orange', 'Mid-Autumn Gold', 'Lantern Pink',
    'Qixi Purple', 'Dragon Boat Teal', 'Winter Solstice Blue', 'New Year Silver',
    # v1.18.0 第五批：节气限定三款
    'Chongyang Yellow', 'Golden Osmanthus', "Frost's Descent White",
    # v2.8.0：相遇纪念日专属皮肤
    'First Meeting Pink', 'Full Moon Gold', 'Hundred Days Orange', 'Anniversary Star',
}

# 隐藏皮肤 → 满足条件才在图鉴点亮（不影响实际换肤，只是收集玩法）
# 值 = (条件文案, stats键, 阈值)；键 "days" 表示相伴天数。
_HIDDEN_UNLOCK = {
    'Coal Black': ('Streak login for 7 days', "best_streak", 7),
    'Pearl White': ('Total companionship for 30 days', "days", 30),
    'Starry Purple': ('Play full 10 rounds with companion', "plays", 10),
    'Magenta':   ('Head pat full 50 times', "pets", 50),
    'Nightshade Purple': ('Total login for 20 days', "checkins", 20),
    # v1.18.0 第五批：两款新隐藏皮肤
    'Clear Sky Blue':   ('Streak login for 14 days', "best_streak", 14),
    'Pomegranate Purple': ('Total feeding for 80 times', "feeds", 80),
}

_LORE_COMMON = (
    'A soft everyday fur color that grows on you.',
    'The quietest Tuanzi in terms of fur color; when lying down, it looks like a small ball of rice cake.',
    'Like the sunny patch on a windowsill — warm.',
    'Understated and quiet, even through late-night overtime.',
    'They say one pet tints your whole day with good mood.',
)
_LORE_RARE = (
    'A holiday-limited shade that shines on its special day.',
    "It's only lively once a year; the rest of the days are waiting for you.",
    'A little color borrowed from festival lights.',
)
_LORE_HIDDEN = (
    'A deep shade hidden away; you can only see it after walking through some days together.',
    'A secret fur color known only to those who truly spent time with Tuanzi.',
)


# -*- coding: utf-8 -*-
# v2.7.5 · 每款皮肤独一无二的图鉴设定文案（135 款非荧光）
# 36 支荧光/霓虹沿用 _FLUORO_LORE。一句一款，不与其它皮肤重复。
SKIN_LORE = {
    # ——基础色（原色到乌云灰，共 30 款）——
    'Original': 'The way you first met me, untouched by any color.',
    'Cream': 'The sweet peak of freshly whipped cream, just the right amount of sugar.',
    'Ginger Tabby': "The hallway's best beggar, born the color of orange soda.",
    'Blue Cat': 'Like the first patch of sky after the rain — quiet and clean.',
    'Sakura': 'A spring petal that landed on your shoulder and stayed.',
    'Ink': 'A drop of ink blooming in the stone, quiet enough to hear the brush.',
    'Matcha': 'That 3 p.m. cup of slightly bitter matcha, with sweetness hiding at the tips.',
    'Caramel': 'The crisp caramel cap on pudding, sweet with a touch of heat.',
    'Mint': "A hint of cool in the summer-night breeze; one sniff and you're awake.",
    'Grape': 'Full, rich purple, like a bunch just plucked from the vine.',
    'Lemon': "Bracingly sour — one look and you'll pucker up, then reach for more.",
    'Rose': 'You know it before it speaks; the scent arrives before the color.',
    'Chocolate': "The piece melting in your palm you couldn't bear to lick — rich and clinging.",
    'Frost White': 'The white on morning grass that melts the moment the sun appears.',
    'Peach Pink': 'A ripe peach brushing your cheek and leaving a little pink behind.',
    'Misty Blue': 'The blue of distant hills before rain, hazy in just the right way.',
    'Taro Purple': 'That spoonful of taro in milk tea — soft, sticky, gentle.',
    'Coal Black': "A coal that rolled in the stove all night; even soot-covered, you won't let go.",
    'Strawberry Pink': 'The first berry on a strawberry cake — sweet with a little swagger.',
    'Sunset Orange': 'The 6 p.m. sky, sinking slowly in tangerine.',
    'Green Apple': 'Sour enough to make you wince, yet impossible to stop eating.',
    'Deep Sea Blue': 'A blue you only see ten meters down — quiet, with weight.',
    'Milk Tea': "30% sugar, no ice — the one you've ordered a hundred times.",
    'Starry Purple': 'Wrapped in the whole galaxy; it only shows its true colors at night.',
    'Cherry Red': 'Tiny, yet red with perfect confidence, like it just won a battle.',
    'Coral Orange': 'A silent coral reef on the seabed, warm and gentle.',
    'Melon Green': "The fresh sweetness when a melon is cut, softening even the knife's edge.",
    'Peacock Green': 'The green a peacock is proudest of when it fans its tail.',
    'Sky Blue': 'The blue fired in a kiln right after the rain clears.',
    'Storm Grey': 'The sky before a downpour, holding its breath.',

    # ——节日限定（10 款）——
    'Spring Festival Red': 'The first day the Spring Festival couplets go up, the whole lane lights up with cheer.',
    'Christmas Red': 'The red hat by the fireplace, warm enough to melt snow.',
    'Christmas Green': 'The fir strung with tiny lights, the one that refuses to sleep in winter.',
    'Halloween Orange': "The moment the jack-o'-lantern's eyes are carved, mischief begins.",
    'Mid-Autumn Gold': "The full moon's color on a mooncake box — reunion made tangible.",
    'Lantern Pink': 'Soft rice balls floating up, sweetening even the broth.',
    'Qixi Purple': 'The sky on the night magpies build their bridge — romantic, a little shy.',
    'Dragon Boat Teal': 'The faint bitterness of bamboo leaves wrapping sticky rice: the taste of a festival.',
    'Winter Solstice Blue': 'The longest night of the year, dyed an unusually deep blue.',
    'New Year Silver': 'The last glimmer left in the sky after midnight fireworks fade.',

    # ——自然与食物（第二批起，共 60 款）——
    'Forest Green': 'Deep in the woods, the moss softens every step.',
    'Denim Blue': 'That faded old denim jacket — the more worn, the better it fits.',
    'Honey Yellow': 'A spoonful strained from the hive, thick enough to ribbon.',
    'Lilac': "The lilac cluster at the lane's mouth, fragrant enough to slow your steps.",
    'Sage Green': "The herb on the kitchen sill; snip a bit and it's ready for the pan.",
    'Midnight Blue': 'The sky past midnight, blue without a single stray thought.',
    'Olive Green': 'The olive tree by the Mediterranean, its leaf backs flashing silver.',
    'Brick Red': 'A patch of red on an old wall, sun-baked for decades and unhurried.',
    'Almond White': 'The white inside a cracked almond — plain and clean.',
    'Magenta': "The boldest tube in the paint box; once squeezed, it won't stop.",
    'Mustard Yellow': 'The sharp kick on a hot dog that makes you gasp, then crave more.',
    'Silver Grey': 'Moonlight on an iron railing — cool, yet lovely.',
    'Wisteria': 'The wisteria hanging from the trellis, purple as a waterfall.',
    'Terracotta Orange': 'A hand-shaped clay cup left unglazed, keeping the warmth of earth.',
    'Deep Teal': 'The shallows of tropical water, clear enough to see the fish.',
    'Amber': 'Resin sealed a tiny insect and slowly cooked millions of years into candy.',
    'Misty Purple': 'Morning purple mist still lingering, softening the distant trees.',
    'Moss Green': 'The green squeezing out between stone steps — the best at finding a place to live.',
    'Apricot Yellow': 'Ripe apricots bending the branch, yellow with warmth.',
    'Lake Blue': 'The blue of a still lake, like a piece of sky that slowed down.',
    'Latte': 'The milk foam on a latte you stir before you can bear to sip.',
    'Rose Gold': 'The blush of rose gold in a jewelry box, shy when light touches it.',
    'Lavender': "Rows of Provence lavender; one breeze and it's all purple and scent.",
    'Ice Blue': 'The ice cube straight from the freezer, cool and crystal-clear.',
    'Lime': 'The tang that shoots up the moment you cut it — utterly awakening.',
    'Pomelo': 'Break off a segment of pomelo and the juice bursts at your fingertips.',
    'Barbie Pink': "Boldly pink, never once thinking it's too much.",
    'Turquoise': 'A turquoise in the desert, blue-green too vivid to be real.',
    'Royal Blue': 'The stone at the bottom of the jewel box, blue with quiet confidence.',
    'Ginkgo Yellow': 'The fan-shaped ginkgo leaves carpeting autumn, crisp underfoot.',
    'Rum': 'The last sip at the bottom of the glass, sweet with a sea-breeze kick.',
    'Pearl White': 'A luster polished into a shell over ages — gentle, never glaring.',
    'Blackcurrant': "The berry that stains your fingertips a purple so deep it's nearly black.",
    'Pistachio': 'The peek of green in a cracked pistachio shell — impossible to stop cracking.',
    'Peach Orange': 'Peach and orange fell in love and made this warm shade.',
    'Mint Milk Green': 'Mint stirred into milk: the cool turns soft, the sweetness turns light.',
    'Sakura Mist Purple': 'Sakura petals in thin mist, pink and purple blurring into each other.',
    'Lemongrass': "Rub this grass and it smells of lemon; summer can't do without it.",
    'Sea Salt Blue': 'The salt the sea breeze leaves on your skin — a crisp, clean blue.',
    'Caramel Macchiato': 'Three layers in one cup, and that top caramel note is the one you dream of.',
    'Blueberry': 'One berry after another, until your fingers are stained purple too.',
    'Persimmon Orange': "Little lanterns hanging on the branch after Frost's Descent, soft and sweet.",
    'Matcha Latte': 'Matcha and milk each give a little; bitter and sweet shake hands.',
    'Dusty Pink': 'The pink left after fading — quiet in just the right way.',
    'Nightshade Purple': "The deepest layer of night, hiding secrets it won't tell.",
    'Butter Yellow': 'Fresh-baked butter cookies; the scent arrives before the color.',
    'Taro Boba': 'Stir up the taro paste at the bottom — chewy and impossible to ignore.',
    'Toffee': 'Milk candy cooked to a slight scorch; the sweetness gained a little temper.',
    'Coconut Milk': 'That first sip from a coconut — lightly sweet, with zero weight.',
    'Night Flight Black': 'The black outside a red-eye window, with the stars as the only passengers.',
    'Dragon Fruit': 'Cut it open and it looks like another planet, lively with seeds.',
    'Avocado': 'The reassuringly green one, just right spread on toast.',
    'Osmanthus Wine': "A jar steeped in autumn, fragrant enough that you won't wash the cup.",
    'Mulberry': 'Pick one and your fingers turn purple; sweet with a hint of tart.',

    # ——诗意进阶（第三批起，共 30 款）——
    'Haze Blue': 'The blue when the mist is half gone, like eyes not quite awake.',
    'White Peach Oolong': "Tea scent wrapped in peach; one sip and you're in an orchard.",
    'Dark Chocolate': 'So bitter it turns sweet again — mature enough to need no sugar.',
    'Pomegranate Red': 'Seeds crowding together when split open, festive red.',
    'Pearl Pink': 'The satin inner side of a shell, pink with good manners.',
    'Green Grape': 'A bunch of Shine Muscat grapes, crisp enough to hear.',
    'Oatmeal': 'That warm bowl in the morning — humble, indispensable.',
    'Iron Grey': 'The patina of a seasoned cast-iron pan: quiet and dependable.',
    'Rouge': 'The rouge once dabbed on lips in olden days — red with a story.',
    'Peacock Blue': 'The blue at the tip of the tail feathers, its proudest moment on display.',
    'Pumpkin': "Autumn's roundest warmth; holding it puts you at ease.",
    'Plum': 'The green plum for warming wine, sour enough to recall your younger days.',
    'Red Bean': 'Red beans simmered to a soft paste, sweet and quietly dense.',
    'Ivory': 'The color of old piano keys, mellow with age.',
    'Rose Brown': 'A pressed dried rose; the color faded, the scent lingers.',
    'Raven Blue': 'The blue of a raven crossing the night — gone in a flash.',
    'Seafoam': 'The hint of green in foam where waves break on rocks.',
    'Blossom Pink': 'The peach tree in full bloom, boldly, unapologetically pink.',
    'Celadon': 'A bowl the color of sky after rain, its glaze like an old poem.',
    'Pale Moss': 'Moss grown for years beside an old well — calm, deep-rooted green.',
    'Agarwood Brown': 'Agarwood burning slowly, slowing time along with it.',
    'Crimson Purple': 'When the crabapple deepens to purple, even the wind treads lightly.',
    'Golden Pomelo': 'Peel back the thick rind; golden flesh waits for winter.',
    'Scarlet': 'The cinnabar in an old painting — the moment it touches paper, it takes the lead.',
    'Snow Lilac': 'A trace of teal showing through snow, cool with perfect restraint.',
    'Green Plum': 'Not quite ripe yet, sour enough to make your nose wrinkle.',
    'Cardamom Green': "The tender green at early summer's branch tips, like learning to speak.",
    'Moon White': 'Moonlight spread on rice paper, white with a hint of blue.',

    # ——节气限定与隐藏（7 款）——
    'Chongyang Yellow': 'The chrysanthemum yellow of Chongyang climbing day — one glance is a poem.',
    'Golden Osmanthus': 'Osmanthus in the eighth month: tiny flowers, scent filling the whole street.',
    "Frost's Descent White": 'Thin frost on grass tips at dawn, shy the moment the sun appears.',
    'Clear Sky Blue': 'The sky clearing after rain, blue as if freshly washed.',
    'Pomegranate Purple': 'Ripe pomegranate seeds, purple with a rush of sweetness.',

    # ——PANTONE 补色（v2.7.6，与旧皮肤距离 > 0.20 的 8 款）——
    'Bright Yellow': 'Noon sunlight cooked down into paint, bright without a trace of modesty.',
    'Grass Green': 'Freshly turned grass, clean enough to smell the earth.',
    'Mint Teal': 'The last moment of a mint lozenge, coolness spreading from tongue to nose.',
    'Craft Blue': 'The first bolt hung out by an old indigo dye house — steady, lasting blue.',
    'Ink Black': 'Ink ground to its darkest pool, black enough to reflect a face.',
    'Lemon Yellow': 'The flash of light when a lemon is cut — brightly sour.',
    'Cream White': 'The layer skimmed off cream left overnight, tenderly white.',
    'Bubblegum Pink': 'The bubble finally blown on the third piece of gum — light, bold pink.',
    # v2.8.0：四张相遇纪念卡的配色
    'First Meeting Pink': 'The day you first tapped me, my ear tips secretly blushed this pink.',
    'Full Moon Gold': 'A shaft of gold through the window on our one-month day, tucked into my fur.',
    'Hundred Days Orange': 'The hundredth-day sunset tasted of orange, warm enough to wrap the whole cat.',
    'Anniversary Star': 'Stardust landed on my back on our anniversary night and shone all year without fading.',
}


def _stable_pick(name, pool):
    """按名字稳定地挑一句文案（进程间一致，不用随机的 hash()）。"""
    try:
        import zlib
        h = zlib.crc32(str(name).encode("utf-8")) & 0xFFFFFFFF
    except Exception:
        h = sum(ord(c) for c in str(name))
    return pool[h % len(pool)]


def skin_rarity(name):
    n = str(name or "")
    if n in _HIDDEN_UNLOCK:
        return RARITY[2]
    # v2.7.1：荧光专色 = 稀有（大胆的专色专墨）
    if n in FLUORO_SKINS:
        return RARITY[1]
    if n in _FESTIVE_SKINS:
        return RARITY[1]
    return RARITY[0]


def skin_lore(name):
    # v2.7.5：每款皮肤一句专属设定文案（图鉴不再复用模板池）
    if name in SKIN_LORE:
        return SKIN_LORE[name]
    # v2.7.1：荧光专色用专属设定文案
    if name in FLUORO_SKINS:
        return fluoro_lore(name)
    # 兜底：非皮肤表里的名字（如未来新增还没写文案的）仍按稀有度挑
    r = skin_rarity(name)
    pool = (_LORE_COMMON, _LORE_RARE, _LORE_HIDDEN)[r["tier"]]
    return _stable_pick(name, pool)


def skin_unlocked(name, stats=None, days=1):
    """返回 (是否已解锁, 条件文案)；普通/稀有恒解锁；开发者模式全解锁。"""
    if _DEV_UNLOCK_ALL:
        return True, 'Developer Mode has been unlocked'
    rule = _HIDDEN_UNLOCK.get(str(name or ""))
    if not rule:
        return True, ""
    cond, key, need = rule
    if key == "days":
        cur = days
    else:
        try:
            cur = (stats or {}).get(key, 0)
        except Exception:
            cur = 0
    try:
        ok = int(cur or 0) >= int(need)
    except Exception:
        ok = False
    return bool(ok), cond


def codex_entries(skin_names, stats=None, days=1, current=None):
    """生成图鉴条目列表（纯数据，平台层拿去渲染）。"""
    out = []
    for name in (skin_names or []):
        r = skin_rarity(name)
        ok, cond = skin_unlocked(name, stats, days)
        _mat = skin_material(name)
        out.append({
            "name": name,
            "tier": r["tier"],
            "label": r["label"],
            "stars": r["stars"],
            "color": r["color"],
            "material": _mat,
            "material_label": SKIN_MATERIALS[_mat]["label"],
            "border": material_bubble_border(_mat),
            "lore": skin_lore(name),
            "unlocked": bool(ok),
            "cond": cond,
            "is_current": (name == current),
        })
    return out


def codex_progress(entries):
    total = len(entries)
    unlocked = sum(1 for e in entries if e.get("unlocked"))
    hidden = sum(1 for e in entries if e.get("tier") == 2)
    hidden_got = sum(1 for e in entries
                     if e.get("tier") == 2 and e.get("unlocked"))
    return {"total": total, "unlocked": unlocked,
            "hidden": hidden, "hidden_got": hidden_got}


def codex_checks():
    names = ['Original', 'Spring Festival Red', 'Coal Black', 'Starry Purple', 'Cream', 'New Year Silver']
    es = codex_entries(names, {"best_streak": 9, "plays": 12, "pets": 3,
                               "checkins": 5}, days=40)
    assert len(es) == len(names)
    assert skin_rarity('Spring Festival Red')["label"] == 'Rare'
    assert skin_rarity('Original')["label"] == 'Common'
    assert skin_rarity('Coal Black')["label"] == 'Hidden'
    d = {e["name"]: e for e in es}
    assert d['Coal Black']["unlocked"] is True, 'Sign in for 7 days should unlock Coal Ball Black'
    assert d['Starry Purple']["unlocked"] is True, 'Play 10 games should unlock Starry Sky Purple'
    lock, cond = skin_unlocked('Magenta', {"pets": 3}, 40)
    assert not lock and "50" in cond, 'Touching without reaching 50 times should lock and give conditions'
    assert all(e["lore"] for e in es), 'Every model needs setting copy.'
    prog = codex_progress(es)
    assert prog["total"] == len(names) and prog["hidden"] >= 2
    assert skin_lore('Latte') == skin_lore('Latte'), 'Setting copy must be stable'
    # v1.18.0 第五批：新皮肤稀有度与解锁
    assert skin_rarity('Chongyang Yellow')["label"] == 'Rare', 'Seasonal limited items should be rare.'
    assert skin_rarity('Golden Osmanthus')["label"] == 'Rare'
    assert skin_rarity("Frost's Descent White")["label"] == 'Rare'
    assert skin_rarity('Snow Lilac')["label"] == 'Common', 'New common skins should be common.'
    assert skin_rarity('Clear Sky Blue')["label"] == 'Hidden'
    assert skin_rarity('Pomegranate Purple')["label"] == 'Hidden'
    lock2, cond2 = skin_unlocked('Clear Sky Blue', {"best_streak": 14}, 5)
    assert lock2 and "14" in cond2, 'Signing in for 14 days should unlock Ji Lan.'
    lock3, cond3 = skin_unlocked('Pomegranate Purple', {"feeds": 80}, 5)
    assert lock3 and "80" in cond3, '80 feeds should unlock Pomegranate Purple'
    assert not skin_unlocked('Clear Sky Blue', {"best_streak": 9}, 5)[0], 'Insufficient sign-in should lock Ji Lan.'
    # v2.7.6/2.7.10/2.7.11/2.7.13：每款皮肤独一无二的图鉴简介——139 款专属 + 36 支荧光/霓虹 = 175
    assert len(SKIN_LORE) == 139, 'Exclusive copy should cover 139 non-fluorescent skins.'
    all_lore = [SKIN_LORE[n] for n in SKIN_LORE] + [fluoro_lore(n) for n in FLUORO_SKINS]
    assert all(isinstance(x, str) and x.strip() for x in all_lore), 'Codex introduction cannot be empty.'
    assert len(set(all_lore)) == len(all_lore), 'Codex introduction must be unique for each model (found duplicates).'
    assert not (set(SKIN_LORE) & set(FLUORO_SKINS)), 'Fluorescent skins should not be written into the common copy table.'
    return True


# =============================================================
#  v1.19.0 · 多 Key 故障转移判定（纯逻辑，0 token）
#  平台层 ai_chat 负责真发请求，这里只回答两个问题：
#    1) 这次失败值不值得换一家重试？（错误分类）
#    2) 按什么顺序换？（候选构造：当前 → 其它已存 Key → 本地 Ollama）
#  设计原则：认证类错误（401/402/Key 无效）换一家也没用，不转移；
#  网络抖动 / 限流 / 服务端 5xx 才转移，避免 User 余额不足时白等一圈。
# =============================================================

# 值得换服务商重试的错误关键词（命中任一即转移）
_FAILOVER_HINTS = (
    'Connection reset by the other party.', 'Connection timeout', 'Network error', 'DNS resolution failed',
    'Cannot connect to server', 'Encryption handshake failed', "429", "500", "502", "503", "504",
    'Server is taking a break', 'Server returned strange things.', 'Nothing said',
    'Thought too long', "timed out", "connection reset",
)

# 不该转移的错误：换一家也不会变好（Key/余额/参数问题）
_NO_FAILOVER_HINTS = (
    "401:", "402:", 'Key invalid', 'Key expired', 'Insufficient balance',
)


def should_failover(err_text):
    """判断一条失败文案是否值得切换服务商重试。

    纯字符串判定，不碰网络。认证/余额类错误直接 False（换了也白换），
    网络/限流/服务端错误 True。未知错误保守起见也转移一次。
    """
    s = str(err_text or "")
    low = s.lower()
    for h in _NO_FAILOVER_HINTS:
        if h.lower() in low:
            return False
    for h in _FAILOVER_HINTS:
        if h.lower() in low:
            return True
    # 空文案 / 完全不认识的：当作可转移，给兜底一次机会
    return True


def failover_candidates(active_provider, saved_keys, providers=None,
                        local_base_url="", local_model="",
                        local_ready=True, max_extra=3):
    """构造故障转移候选顺序（纯数据，平台层拿去逐个调 ai_chat）。

    active_provider 放第一位（用户当前选的），随后是 saved_keys 里
    其它已存 Key 的厂商（最多 max_extra 家，按 providers 给出的顺序），
    最后追加本地 Ollama（免 Key、不联网，作为终极兜底）。

    saved_keys: dict {provider: {"key":..., "model":..., "base_url":...}}
    providers:  dict {provider: {"label":..., "base_url":..., "model":...}}
    返回 list of dict：
        {"provider", "key", "model", "base_url", "is_local"}
    """
    out = []
    providers = providers or {}
    saved = saved_keys if isinstance(saved_keys, dict) else {}
    active = str(active_provider or "")

    def _add(pid, is_local=False):
        entry = saved.get(pid) or {}
        key = str(entry.get("key", "") or "").strip()
        meta = providers.get(pid, {}) or {}
        model = str(entry.get("model", "") or "").strip() or meta.get("model", "")
        base = str(entry.get("base_url", "") or "").strip() or meta.get("base_url", "")
        if not is_local and not key:
            return
        out.append({
            "provider": pid,
            "key": "" if is_local else key,
            "model": model,
            "base_url": base,
            "is_local": bool(is_local),
        })

    _add(active)
    added = 0
    for pid in providers:
        if pid == active or added >= int(max_extra):
            continue
        if pid in saved and str((saved[pid] or {}).get("key", "") or "").strip():
            _add(pid)
            added += 1
    # 本地 Ollama 兜底：只要地址是 http(s) 且未显式关闭就追加
    if local_ready and str(local_base_url or "").strip().startswith("http"):
        out.append({
            "provider": "local",
            "key": "ollama",
            "model": str(local_model or "").strip() or "qwen2.5:0.5b",
            "base_url": str(local_base_url).strip(),
            "is_local": True,
        })
    return out


def failover_checks():
    ps = {"deepseek": {"base_url": "https://api.deepseek.com",
                       "model": "deepseek-chat"},
          "glm": {"base_url": "https://open.bigmodel.cn/api/paas/v4",
                  "model": "glm-4-flash"}}
    keys = {"glm": {"key": "abcdefgh.ijklmnopqrst"}}
    chain = failover_candidates("glm", keys, ps,
                                "http://127.0.0.1:11434/v1", "qwen2.5:0.5b")
    assert chain and chain[0]["provider"] == "glm", 'Current manufacturer should be ranked first.'
    assert chain[-1]["is_local"] and chain[-1]["provider"] == "local", \
        'Local Ollama should serve as the last fallback.'
    assert should_failover('Connection reset by the other party (tried 4 times, no success)')
    assert should_failover('429: Request too frequent')
    assert should_failover('Connection timeout')
    assert not should_failover('401: Key invalid or expired')
    assert not should_failover('402: Insufficient balance')
    assert not should_failover("401:xxx")
    assert failover_candidates("glm", {}, ps, "", "") == [], \
        'No candidate should be generated when there is no Key and no local address.'
    return True


# =============================================================
#  v1.19.0 · 皮肤收集里程碑（纯逻辑，0 token）
#  按图鉴已点亮数量达成称号；只做展示与提示，不影响换肤。
# =============================================================
MILESTONES = (
    {"at": 10, "title": 'Meet Tuanzi for the first time', "reward": 'Unlock title: Meet Tuanzi for the first time'},
    {"at": 25, "title": 'Fur Color Collector', "reward": 'Unlock title: Fur Color Collector'},
    {"at": 50, "title": 'Codex Enthusiast', "reward": 'Unlock title: Codex Enthusiast'},
    {"at": 100, "title": 'Codex Master', "reward": 'Unlock title: Codex Master'},
    {"at": 128, "title": 'Complete Codex achieved', "reward": 'Unlock title: Complete Codex achieved'},
)


def codex_milestones(progress):
    """返回里程碑列表：每项含 at/title/reward/reached/remain。"""
    unlocked = int((progress or {}).get("unlocked", 0) or 0)
    out = []
    for m in MILESTONES:
        at = int(m["at"])
        out.append({
            "at": at,
            "title": m["title"],
            "reward": m["reward"],
            "reached": unlocked >= at,
            "remain": max(0, at - unlocked),
        })
    return out


def milestone_next(progress):
    """返回下一个未达成里程碑（都达成了返回 None）。"""
    for m in codex_milestones(progress):
        if not m["reached"]:
            return m
    return None


def milestone_checks():
    p = {"unlocked": 30, "total": 128}
    ms = codex_milestones(p)
    assert ms[0]["reached"] and ms[1]["reached"], '10/25 should be achieved'
    assert not ms[2]["reached"] and ms[2]["remain"] == 20, '50 still short by 20.'
    nxt = milestone_next(p)
    assert nxt and nxt["at"] == 50
    assert milestone_next({"unlocked": 128, "total": 128}) is None
    assert all(m["reward"] for m in ms), 'Every level must have reward copy.'
    return True


# =============================================================
#  v1.19.0 · 面具联动换肤（纯逻辑，0 token）
#  每个面具配一款主题皮肤；切换面具时自动换色，设置里可关。
#  映射仅指向已存在的皮肤名，未知模式回退聊天面具。
# =============================================================
PERSONA_SKINS = {
    "chat": 'Original',
    "counsel": 'Haze Blue',
    "study": 'Ink',
    "social": 'Rose',
    "power": 'Iron Grey',
    "local": 'Matcha',
    "search": 'Sky Blue',
    "nostalgia": 'Osmanthus Wine',
}


def persona_skin(mode, skin_table=None, enabled=True):
    """返回面具对应皮肤名；关闭/未知/皮肤表里没有该款时返回空串。"""
    if not enabled:
        return ""
    m = effective_persona_mode(mode, False)
    name = PERSONA_SKINS.get(m, "")
    if not name:
        return ""
    if skin_table is not None and name not in skin_table:
        return ""
    return name


def persona_skin_checks():
    for m in ("chat", "counsel", "study", "social", "power",
              "local", "search", "nostalgia"):
        assert PERSONA_SKINS.get(m), 'Missing linked skin for persona mask: %s' % m
    assert persona_skin("bogus", {'Original': (1, 1, 1)}) == 'Original', \
        'Unknown mode should revert to chat skin.'
    assert persona_skin("study", {'Ink': (1, 1, 1)}) == 'Ink'
    assert persona_skin("study", {'Original': (1, 1, 1)}) == "", \
        'Skin table does not change color when target color is missing.'
    assert persona_skin("study", {'Ink': (1, 1, 1)}, enabled=False) == "", \
        'Do not change when linkage is closed.'
    return True


# ============================================================
#  v1.19.1 · 面具气泡色：猫染色与气泡绘制共用一张色表（严格同源）
# ============================================================
# 这张表就是聊天气泡的淡色表；切面具时猫本体染成同色系（放大色差后肉眼可见），
# 不再改 SKINS 皮肤名，因此不影响图鉴收集、也不剥夺用户手动选的皮肤。
PERSONA_BUBBLE_RGB = {
    "chat":      (255, 252, 245),   # 近白
    "counsel":   (255, 240, 248),   # 辅导粉
    "study":     (226, 246, 226),   # 学习绿
    "social":    (255, 230, 195),   # 社交暖橘（v1.20.3 调，和小厨拉开）
    "power":     (255, 252, 180),   # 权限亮黄（v1.20.3 调黄去橙）
    "local":     (214, 244, 240),   # 本地淡青
    "nostalgia": (255, 224, 209),   # 回忆淡杏（v1.20.4 调，介于小炮粉红与阿灵暖橘之间）
    "search":    (222, 238, 255),   # 搜索淡蓝
    "overlap":   (232, 218, 255),   # 重叠淡紫
    "code":      (222, 230, 238),   # 编程淡银灰
    "translate": (232, 246, 216),   # 翻译淡青柠
    "writing":   (230, 226, 246),   # 写作淡墨紫
    "rant":      (255, 218, 222),   # 吐槽珊瑚粉红（v1.20.3 调，和小忆拉开）
    "kitchen":   (255, 240, 216),   # 厨房奶白（v1.20.8 取小管家亮黄与阿灵暖橘中间色，去黄去棕）
    "sleep":     (220, 226, 244),   # 哄睡淡夜蓝
    "group":     (240, 232, 246),   # 群聊淡藕荷
    "weather":   (224, 242, 255),   # 天气预报淡晴空蓝（v2.7.7）
}


def persona_bubble_rgb(mode="chat", overlap=False, searching=False):
    """按优先级取气泡 RGB：重叠淡紫 > 搜索淡蓝 > 面具色 > 近白。"""
    if overlap:
        return PERSONA_BUBBLE_RGB["overlap"]
    if searching:
        return PERSONA_BUBBLE_RGB["search"]
    return PERSONA_BUBBLE_RGB.get(mode, PERSONA_BUBBLE_RGB["chat"])


def persona_bubble_tint(rgb, strength=4.0, floor=0.35):
    """把淡色 RGB 转成猫染色倍率：保留色相、放大与纯白的差，肉眼可见。"""
    r, g, b = rgb
    return (
        max(floor, 1.0 - (255 - r) / 255.0 * strength),
        max(floor, 1.0 - (255 - g) / 255.0 * strength),
        max(floor, 1.0 - (255 - b) / 255.0 * strength),
    )


# v2.8.4 灵感 4：面具本色浓淡三档（淡雅 / 标准 / 鲜亮），默认鲜亮保持 v2.8.3 修复
PERSONA_TINT_LEVELS = {
    "soft": (0.25, 1.20),
    "standard": (0.18, 1.50),
    "vivid": (0.12, 1.85),
}
PERSONA_TINT_LEVEL_ORDER = ("soft", "standard", "vivid")
PERSONA_TINT_LEVEL_LABELS = {"soft": 'Soft', "standard": 'Standard', "vivid": 'Vivid'}
_PERSONA_TINT_ALIAS = {
    'Soft': "soft", 'Soft': "soft", "soft": "soft",
    'Standard': "standard", 'Middle': "standard", "standard": "standard",
    'Vivid': "vivid", 'Vivid': "vivid", 'Bright': "vivid", "vivid": "vivid",
}


def normalize_persona_tint_level(value):
    _raw = str(value or "").strip()
    return _PERSONA_TINT_ALIAS.get(_raw.lower(), _PERSONA_TINT_ALIAS.get(_raw, "vivid"))


def persona_vivid_tint(rgb, floor=None, span=None, level="vivid"):
    """v2.8.2 / v2.8.4：把淡色气泡 RGB 转成鲜亮/标准/淡雅的猫染色倍率。

    旧版 persona_bubble_tint 会把「小叠」(232,218,255) 压成 (0.64,0.42,1.0)，
    在浅色原图上显得发灰褪色；这里按比例拉开饱和度与明度，保留色相。
    floor/span 显式传入时沿用旧调用方式，否则按 level 取档位。
    """
    if floor is None or span is None:
        _f, _s = PERSONA_TINT_LEVELS[normalize_persona_tint_level(level)]
        floor = _f if floor is None else floor
        span = _s if span is None else span
    base = persona_bubble_tint(rgb)
    mn, mx = min(base), max(base)
    if mx - mn < 0.04:
        return (1.0, 1.0, 1.0)
    return tuple(floor + span * (v - mn) / (mx - mn) for v in base)


def persona_vivid_tint_for_mode(mode="chat", searching=False,
                                overlap=False, enabled=True, level="vivid"):
    """联动关闭返回 None，否则按浓淡档返回面具染色倍率。"""
    _t = persona_bubble_tint_for_mode(mode, searching, overlap, enabled)
    if _t is None:
        return None
    if _t == (1.0, 1.0, 1.0):
        return _t
    return persona_vivid_tint(persona_bubble_rgb(mode, overlap, searching),
                              level=level)



def persona_bubble_tint_for_mode(mode="chat", searching=False,
                                 overlap=False, enabled=True):
    """联动关闭时返回 None（调用方继续用皮肤倍率）。"""
    if not enabled:
        return None
    # 没戴面具（普通聊天）时保持猫的原皮肤色，不染近白偏黄
    if not overlap and not searching and mode in ("", "chat"):
        return (1.0, 1.0, 1.0)
    return persona_bubble_tint(persona_bubble_rgb(mode, overlap, searching))


def persona_bubble_checks():
    modes = ("chat", "counsel", "study", "social", "power",
             "local", "nostalgia", "search", "overlap",
             "code", "translate", "writing", "rant", "kitchen", "sleep", "group",
             "weather")
    for m in modes:
        c = PERSONA_BUBBLE_RGB.get(m)
        assert c and len(c) == 3 and all(0 <= v <= 255 for v in c), \
            'Bubble color missing or out of bounds: %s' % m
    assert persona_bubble_rgb("study", True, True) == PERSONA_BUBBLE_RGB["overlap"]
    assert persona_bubble_rgb("study", False, True) == PERSONA_BUBBLE_RGB["search"]
    assert persona_bubble_rgb("bogus") == PERSONA_BUBBLE_RGB["chat"]
    # 色相方向正确：粉=红>绿，绿=绿>红，青=蓝>红
    pink = persona_bubble_tint(PERSONA_BUBBLE_RGB["counsel"])
    green = persona_bubble_tint(PERSONA_BUBBLE_RGB["study"])
    cyan = persona_bubble_tint(PERSONA_BUBBLE_RGB["local"])
    assert pink[0] > pink[1], 'Tutor pink should be redder'
    assert green[1] > green[0], 'Study green should be greener.'
    assert cyan[2] > cyan[0], 'Local pale cyan should be bluer.'
    assert persona_bubble_tint_for_mode("study", enabled=False) is None
    assert persona_bubble_tint_for_mode("study") == persona_bubble_tint(
        PERSONA_BUBBLE_RGB["study"])
    assert persona_bubble_tint_for_mode("chat") == (1.0, 1.0, 1.0), \
        'Common chat does not dye colors.'
    return True


# ============================================================
#  v1.19.2 · 模式皮肤：把人格面具做成皮肤面板里的"皮肤"
#  名字取人格面具的名字，颜色取该面具的气泡色；"换上"= 打开对应模式。
#  不写进 SKINS，所以不影响图鉴计数、稀有度与稀有收集条件。
# ============================================================

# 7 个独立主模式 + 搜索叠加态（小书童）+ 重叠叠加态（小叠）= 9 款。
# v1.19.3：overlap 从"无面具"补成独立皮肤；颜色取气泡淡紫，同源。
# 9 款原有 + 7 款新聊天模式（小群/小码/小译/小笔/小炮/小厨/小眠）= 16 款。
# v1.19.4：7 款全部按用户从灵感看板的选择加入，颜色取各自气泡色。
MODE_SKIN_ORDER = ("chat", "counsel", "study", "social",
                   "power", "local", "search", "nostalgia", "overlap",
                   "code", "translate", "writing", "rant", "kitchen", "sleep", "group")
# v2.7.8：天气模式「小晴」也做成可点的人格面具入口（皮肤面板 + 伙伴面具）。
# v2.7.9：里世界（大厅居民/座位/作息/场景/漫游）统一接入 17 款 MODE_SKIN_UI_ORDER；
# MODE_SKIN_ORDER 仍保留 16 款核心人格，供旧断言与兼容逻辑使用。
MODE_SKIN_UI_ORDER = MODE_SKIN_ORDER + ("weather",)


def mode_skin_entries():
    """皮肤面板用的模式皮肤：[(mode, 面具名, 气泡RGB), ...]，17 款含小晴。"""
    out = []
    for m in MODE_SKIN_UI_ORDER:
        out.append((m, mode_persona(m)["name"], persona_bubble_rgb(m)))
    return out


def mode_skin_is_active(mode, ai_mode, searching=False, overlap=False):
    """某模式皮肤当前是否生效（面板打勾用）。

    v1.19.3：重叠是最高优先级的叠加态（与气泡色一致）——
    重叠开着时只有「小叠」打勾，其它主模式/搜索都不打勾。
    """
    if overlap:
        return mode == "overlap"
    if mode == "overlap":
        return False
    if mode == "search":
        return bool(searching)
    return (ai_mode == mode) and not searching


def mode_skin_checks():
    es = mode_skin_entries()
    assert len(MODE_SKIN_ORDER) == 16, 'Core personality remains 16 models.'
    assert len(es) == len(MODE_SKIN_UI_ORDER) == 17, 'There should be 17 persona mask skins (including Xiao Qing).'
    for m, name, rgb in es:
        assert name == mode_persona(m)["name"], 'Name must be a persona mask: %s' % m
        assert rgb == persona_bubble_rgb(m), 'Color must be a bubble color: %s' % m
    assert [n for _, n, _ in es] == ['Tuanzi', 'Rain Listener', 'Little Mo', 'A Ling',
                                     'Little Butler', 'Tuan Tuan', 'Little Bookworm', 'Little Memories', 'Little Fold',
                                     'Little Code', 'Small Translator', 'Small Pen', 'Small Cannon', 'Little Cook', 'Small Sleep', 'Small Group',
                                     'Small Sunshine']
    assert persona_bubble_rgb("overlap") == (232, 218, 255), 'Xiao Die color takes bubble pale purple.'
    assert mode_skin_is_active("study", "study", False)
    assert not mode_skin_is_active("study", "chat", False)
    assert mode_skin_is_active("search", "chat", True)
    assert not mode_skin_is_active("chat", "chat", True), 'Tuanzi does not count when searching.'
    # 重叠优先级最高：重叠开着时只有小叠打勾
    assert mode_skin_is_active("overlap", "chat", False, True)
    assert not mode_skin_is_active("study", "study", False, True)
    assert not mode_skin_is_active("search", "chat", True, True)
    assert not mode_skin_is_active("overlap", "chat", False, False)
    assert mode_skin_is_active("weather", "weather", False), 'Xiao Qing mask must have a checkmark.'
    return True


# ============================================================
#  v1.20.0 · 里世界（人格大厅）
#  ------------------------------------------------------------
#  16 个人格面具住进「里世界」的一间大厅，按各自口吻聊天。
#  混合驱动：默认本地台词池（0 token、离线可用、永不冷场）；
#  菜单可开「AI 实时聊天」，让当前发言的人格用主 Key 现编一句。
#  纯逻辑全部在这里（居民/座位/台词/排程/画面合成/自检），
#  平台层只负责开窗口、贴图和定时器，两版行为完全一致。
# ============================================================

OTHERWORLD_TITLE = 'Inner World · Persona Hall'
OW_W, OW_H = 760, 640

# v1.20.2：里世界标题栏的本地/AI 切换按钮矩形 (x0,y0,x1,y1) 与命中判断。
# 画面上画成「本地闲聊·点切AI / AI实时·点切本地」，点这里即切换。
OW_MODE_BTN = (OW_W - 232, 12, OW_W - 14, 46)


# v2.0 第3期：今日事件卡片的两个选项命中矩形 (x0,y0,x1,y1)
OW_EVENT_CHOICE_BTN = ((OW_W - 320, OW_H - 114, OW_W - 178, OW_H - 86), (OW_W - 168, OW_H - 114, OW_W - 26, OW_H - 86))


def otherworld_event_choice_hit(x, y):
    """点 (x,y) 落在事件选项几？返回 0/1 或 None。"""
    for i, (x0, y0, x1, y1) in enumerate(OW_EVENT_CHOICE_BTN):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return i
    return None


# v2.4：小窝/大厅视图切换按钮（标题栏左中部），两版共用命中区
OW_VIEW_BTN = (232, 12, 344, 46)


def home_space_view_btn_hit(x, y):
    x0, y0, x1, y1 = OW_VIEW_BTN
    return x0 <= x <= x1 and y0 <= y <= y1


def otherworld_mode_btn_hit(x, y):
    """点 (x, y) 是否落在模式切换按钮上（两版共用）。"""
    bx0, by0, bx1, by1 = OW_MODE_BTN
    return bx0 <= x <= bx1 and by0 <= y <= by1


# 大厅话题：进入时随机挑一个，让大家的闲聊有个由头（纯本地）。
OTHERWORLD_TOPICS = (
    'Is master busy today?', 'Did the water on your desk go cold?', 'Weather outside',
    'The game we played last time', "What's for dinner tonight", 'Whose fur is the softest',
    'The rhythm of your typing', "The show you're binge-watching", 'Sunlight on the sofa',
    'Dried fish hidden in the drawer', 'Want to take a nap together?', "What's your new companion's name?",
)

# 每个人格的本地台词池（贴合各自口吻，避免所有人一个语气）。
OTHERWORLD_LINES = {
    "chat": [
        'Meow~ Everyone is here, so lively!', "Master is busy, let's chat for a while ourselves.",
        'Who wants to sit next to me? Rub rub~', 'My tail is especially fluffy today, meow.',
        "Don't take my dried fish! ...Okay, I'll share half with you.",
    ],
    "counsel": [
        "Hmm, I'm listening, you go ahead and talk.", 'Who feels a bit heavy-hearted today? Just catch it first.',
        "Don't rush, breathe evenly before speaking.", 'One sentence at a time, I remember everything.',
        "You've done very well, really.",
    ],
    "study": [
        "Let's review this problem again together.", 'Memorize the concepts firmly, then practice problems.',
        "Don't skip steps, I'm watching closely.", "Making mistakes is good; that's where skills grow.",
        'Come, let me give you an example.',
    ],
    "social": [
        'Listen to me, do it this way for stability.', 'I understand human nature very well.',
        "Don't say too much; leave three parts unsaid.", 'Protecting yourself is never wrong.',
        "Speak up when needed, I'll take charge of the scene.",
    ],
    "power": [
        'Leave it to me', 'Ready and waiting, available anytime.',
        'Three steps to solve it, report the result.', 'Let me handle this, you go rest.',
        'Status normal, no need to worry.',
    ],
    "local": [
        "I'm right in your computer, going nowhere else.", "No internet connection needed to accompany you, that's quite good.",
        'This place is quiet; I feel comfortable here.', "Quietly, don't disturb the Master.",
        'The local night is also quite warm.',
    ],
    "nostalgia": [
        'Do you remember when we first met?', 'Looking back at old days, you were so flustered then.',
        'Days pass by and gradually become bright.', 'I still keep that sentence',
        'Take it slow, looking back makes everything cute.',
    ],
    "search": [
        'Found it, listen to me', "This matter has a source; I'll read it for you.",
        "Don't rush, let me show you the data.", "I've verified it; it's reliable.",
        "Complex matters, I'll explain them in plain language.",
    ],
    "overlap": [
        "I'm using two minds at once, hearing both sides.", 'Chatting on this side, nothing missed on that side.',
        'My shadow follows me, sitting here together.', 'Two persona masks, they are all me.',
        "Don't rush, I'm managing both simultaneously.",
    ],
    "code": [
        'Run it through first, then optimize.', 'This bug is under my watch',
        "Don't forget to test again before submitting.", 'Name things more standardly; your future self will thank you.',
        'Compilation passed, stable',
    ],
    "translate": [
        "I've translated this sentence a bit smoother for you.", 'The original has flavor; the translation must keep it.',
        'This word has two meanings; check the context.', "Read slowly, I'll translate along with you.",
        "Don't lose politeness even across languages.",
    ],
    "writing": [
        'Tighten up the rhythm here', 'The opening needs to grab attention; let me show you.',
        'Use fewer adjectives; the scene will speak for itself.', 'White space is also text',
        'Finished writing, read it aloud to yourself.',
    ],
    "rant": [
        'This is too outrageous!', 'Let me vent a bit—really tough.',
        "Can't bear it; I must say something.", "Don't rush, let me scold on your behalf first.",
        'Venting aside, life still needs to be done.',
    ],
    "kitchen": [
        "Simmer slowly, don't rush", 'What do you want to eat today? Let me help out.',
        'A little salt—what I mean by "little" is truly little.', "Pot's hot, time to cook!",
        "It's done, while it's still warm.",
    ],
    "sleep": [
        'Night has fallen, keep your voice low...', 'Come, cover up with the little blanket.',
        'Close your eyes, count to three...', "Have a good dream, I'll watch over you.",
        "Sleep now, I'm right here",
    ],
    "group": [
        'Let everyone say a few words!', "Don't interrupt, one by one~",
        "So popular, I can't catch everyone's attention.", 'Who wants to chat? Raise your paw.',
        "The group is lively, I'll note it down first.",
    ],
    "weather": [
        'The wind feels nice today, want to go for a walk?', 'I just checked the sky, clouds are thin~',
        "Remember to bring an umbrella, I'm not sure if it will rain.", "Whether sunny or cloudy, I'm here.",
        "It's cool outside right now, wear more clothes, meow.",
    ],
}

# 通用过场句：谁刚坐下 / 冷场时救场，保证大厅一直有声音。
OTHERWORLD_FILLERS = (
    '... (looking up at everyone)', 'Mmm, and then what?', 'I can finish this sentence!',
    '(Ears perked up)', "Let's chat, don't let it get cold.", "I'm listening here",
)


def otherworld_residents():
    """大厅 17 位居民（含小晴）：直接取人格面具的名字 + 气泡色（严格同源）。"""
    out = []
    for mode in MODE_SKIN_UI_ORDER:
        p = mode_persona(mode)
        out.append({
            "mode": mode,
            "name": p["name"],
            "title": p["title"],
            "catch": p["catch"],
            "rgb": persona_bubble_rgb(mode),
        })
    return out


def otherworld_seats():
    """17 个内置座位（5 列 × 4 行的前 17 位，含小晴），返回 [(x, y), ...]。"""
    cols, rows = 5, 4
    gap_x, gap_y = 140, 104
    x0, y0 = 100, 150
    return [(x0 + c * gap_x, y0 + r * gap_y)
            for r in range(rows) for c in range(cols)][:17]


def otherworld_line(mode, tick=0, rng=None):
    """给某人格挑一句本地台词：轮转 + 随机，连着两次不重样。"""
    r = rng or random
    pool = OTHERWORLD_LINES.get(mode) or list(OTHERWORLD_FILLERS)
    if not pool:
        return r.choice(OTHERWORLD_FILLERS)
    i = (int(tick) + r.randrange(len(pool))) % len(pool)
    return pool[i]


def otherworld_ai_system(resident, topic=""):
    """AI 模式：让某人格以自己口吻在大厅接话（短、省 token）。"""
    p = resident or {}
    name = p.get("name") or 'Tuanzi'
    title = p.get("title") or 'Cat living on the desktop'
    catch = p.get("catch") or 'Meow~'
    topic = str(topic or "Let's chat casually")
    return (
        'You\'re currently sitting in "Inner World · Persona Hall", chatting with other Tuanzis.'
        'You are "%s" —%s. Your speaking tone is like this; your common phrases are: "%s".'
        'The current topic is: %s'
        'Use one or two sentences to respond naturally, maintaining your identity and tone, keep it short and colloquial (under 30 characters),'
        'Like a group chat: no narration, no stage directions, do not mention being an AI.'
        % (name, title, catch, topic)
    )


def otherworld_plan(residents, tick, speaker=None, rng=None):
    """给一帧大厅排一个发言者：返回 (index, resident, text)。

    speaker 为 None 时按 tick 轮转，天然错开、不抢话；
    传 speaker 则强制某人说（AI 模式由平台层指定当前发言者）。
    """
    r = rng or random
    n = len(residents)
    if n <= 0:
        return (0, None, "")
    idx = int(speaker) if speaker is not None else (int(tick) % n)
    idx = idx % n
    who = residents[idx]
    text = otherworld_line(who.get("mode"), tick, r)
    return (idx, who, text)


def _ow_shade(rgb, factor):
    return tuple(max(0, min(255, int(v * factor))) for v in rgb)


def _ow_paste_avatar(img, avatar, cx, cy, radius=26, highlight=False):
    """把平台层染好色的真实猫图贴到座位上（v1.20.9 直接渲染图）。

    avatar 是 RGBA Image（已按该居民气泡色染色）；等比缩放到约 2*radius
    大小、居中贴在 (cx, cy) 上方。发言者加金色高亮圈。
    """
    if avatar is None:
        return False
    try:
        av = avatar.convert("RGBA")
        # 目标高度约 2.2*radius，等比缩放
        th = int(radius * 2.2)
        ratio = th / max(1, av.height)
        tw = max(1, int(av.width * ratio))
        av = av.resize((tw, th), Image.LANCZOS)
        # 座位锚点 cy 是猫头中心附近：让猫图底部落在 cy+radius
        x = int(cx - tw / 2)
        y = int(cy - th + radius + 6)
        img.alpha_composite(av, (x, y))
        if highlight:
            dd = ImageDraw.Draw(img)
            dd.ellipse([cx - radius - 7, cy - radius - 15,
                        cx + radius + 7, cy + radius + 7],
                       outline=(255, 214, 128, 255), width=3)
        return True
    except Exception:
        return False


def _ow_cat_avatar(draw, cx, cy, rgb, radius=26, highlight=False):
    """画一只 Q 版小猫头：圆脸 + 三角耳 + 眼睛，按人格气泡色着色。"""
    r = radius
    body = _ow_shade(rgb, 1.0)
    edge = _ow_shade(rgb, 0.62)
    inner = _ow_shade(rgb, 0.80)
    # 耳朵
    draw.polygon([(cx - r, cy - r // 2), (cx - r + 8, cy - r - 10),
                  (cx - r // 3, cy - r // 2)], fill=body, outline=edge)
    draw.polygon([(cx + r // 3, cy - r // 2), (cx + r - 8, cy - r - 10),
                  (cx + r, cy - r // 2)], fill=body, outline=edge)
    draw.polygon([(cx - r + 11, cy - r // 2 - 3), (cx - r + 9, cy - r - 5),
                  (cx - r + 17, cy - r // 2 - 2)], fill=inner)
    draw.polygon([(cx + r - 11, cy - r // 2 - 3), (cx + r - 9, cy - r - 5),
                  (cx + r - 17, cy - r // 2 - 2)], fill=inner)
    # 脸
    draw.ellipse([cx - r, cy - r // 2, cx + r, cy + r], fill=body, outline=edge)
    # 眼睛
    eye = (46, 42, 54)
    draw.ellipse([cx - 11, cy + 2, cx - 5, cy + 10], fill=eye)
    draw.ellipse([cx + 5, cy + 2, cx + 11, cy + 10], fill=eye)
    # 鼻子 + 嘴
    draw.ellipse([cx - 2, cy + 12, cx + 2, cy + 16], fill=(198, 120, 120))
    draw.arc([cx - 8, cy + 12, cx - 1, cy + 20], 0, 180, fill=eye)
    draw.arc([cx + 1, cy + 12, cx + 8, cy + 20], 0, 180, fill=eye)
    # 发言高亮圈
    if highlight:
        draw.ellipse([cx - r - 7, cy - r - 17, cx + r + 7, cy + r + 7],
                     outline=(255, 214, 128), width=3)


def compose_otherworld(residents, seats, speaker_idx=0, text="", history=None,
                       topic="", ai_mode=False, avatar_images=None,
                       scene=None, asides=None, awake=None, event=None):
    """合成整张大厅画面（纯 PIL，两版共用）。返回 RGBA Image。

    v2.0 可选参数：scene=ow_scene_decorations() 的场景字典（改背景/光晕、
    顶部提示）；asides=[(idx, text), ...] 旁听人格的小气泡；awake=醒着的
    下标集合（不在其中的猫闭眼/压暗）。都不传则与 v1.20.9 行为一致。
    """
    img = Image.new("RGBA", (OW_W, OW_H), (30, 32, 52, 255))
    d = ImageDraw.Draw(img)
    f_title = load_font(20, bold=True)
    f_small = load_font(13)
    f_name = load_font(13, bold=True)
    f_chat = load_font(15)

    # 大厅背景：地板 + 光晕（v2.0 场景作息可覆盖配色）
    _sc = scene if isinstance(scene, dict) else {}
    _bg = tuple(_sc.get("bg", (30, 32, 52))) + (255,)
    _halo = tuple(_sc.get("halo", (44, 46, 74))) + (255,)
    d.rectangle([0, 0, OW_W, 56], fill=_ow_shade(_bg[:3], 1.25) + (255,))
    # v2.4：视图切换标签（点它进小窝）
    d.rounded_rectangle([232, 12, 344, 46], radius=8,
                        fill=(70, 88, 70), outline=(150, 200, 150))
    d.text((246, 20), 'Go to little nest', font=f_title, fill=(210, 255, 210))
    d.rectangle([0, 56, OW_W, OW_H], fill=_bg)
    for i in range(0, OW_W, 48):
        d.line([(i, 56), (i - 120, OW_H)],
               fill=_ow_shade(_bg[:3], 1.15) + (255,), width=1)
    # 圆桌光晕
    d.ellipse([OW_W // 2 - 150, OW_H // 2 - 90,
               OW_W // 2 + 150, OW_H // 2 + 130],
              fill=_halo, outline=_ow_shade(_halo[:3], 1.3) + (255,), width=2)

    d.text((18, 16), OTHERWORLD_TITLE, font=f_title, fill=(255, 232, 186))
    if _sc.get("tip"):
        # v2.0 场景提示画在标题栏中段（标题与模式按钮之间），气泡盖不到
        _tw = text_width(d, _sc["tip"], f_small)
        d.text(((OW_W - 240 - _tw) // 2 + 60, 22),
               _sc["tip"], font=f_small, fill=(228, 224, 196))
    # 右上角模式按钮：可点击切换本地/AI，画面上写明"点击切换"。
    bx0, by0, bx1, by1 = OW_MODE_BTN
    mode_tag = 'AI Real-time · Tap for Local' if ai_mode else 'Local Chat · Tap for AI'
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=10,
                        fill=(96, 86, 132) if ai_mode else (70, 92, 102),
                        outline=(150, 150, 190), width=1)
    tag_w = text_width(d, mode_tag, f_small)
    d.text(((bx0 + bx1 - tag_w) // 2, by0 + 10), mode_tag,
           font=f_small, fill=(250, 250, 255))
    if topic:
        d.text((18, 64), 'Topic ·' + str(topic), font=f_small,
               fill=(168, 172, 205))

    # 底部聊天栏：最近几条，按人格气泡色上色（独立区域，不遮头像）
    d.rounded_rectangle([14, OW_H - 122, OW_W - 14, OW_H - 12], radius=12,
                        fill=(34, 36, 60, 235), outline=(58, 60, 92, 255), width=1)
    d.text((26, OW_H - 118), 'Hall Chat', font=f_small, fill=(150, 155, 195))
    hist = list(history or [])[-4:]
    y = OW_H - 96
    for item in hist:
        if isinstance(item, (tuple, list)) and len(item) >= 2:
            who, line, rgb = item[0], item[1], item[2]
        elif isinstance(item, dict):
            who, line = item.get("name", ""), item.get("text", "")
            rgb = item.get("rgb", (230, 230, 230))
        else:
            who, line, rgb = "", str(item), (230, 230, 230)
        color = _ow_shade(rgb, 0.92)
        d.text((26, y), who + "：", font=f_name, fill=color)
        tw = text_width(d, who + "：", f_name)
        d.text((26 + tw, y), line[:40], font=f_chat, fill=(226, 228, 240))
        y += 21

    # 16 个头像 + 名牌
    for i, res in enumerate(residents or []):
        pos = seats[i] if i < len(seats) else (60 + (i % 4) * 170, 150 + (i // 4) * 100)
        cx, cy = pos
        rgb = res.get("rgb", (240, 240, 240))
        _asleep = (awake is not None and i not in awake)
        _av = avatar_images[i] if (avatar_images is not None
                                   and i < len(avatar_images)) else None
        if _asleep and _av is not None:
            try:
                _dim = _av.copy()
                _r, _g, _b, _a = _dim.split()
                _lut = [int(v * 0.55) for v in range(256)]
                _dim = Image.merge("RGBA", (_r.point(_lut), _g.point(_lut),
                                            _b.point(_lut), _a))
                _av = _dim
            except Exception:
                pass
        if not _ow_paste_avatar(img, _av, cx, cy, radius=26,
                                highlight=(i == speaker_idx and not _asleep)):
            _ow_cat_avatar(d, cx, cy, _ow_shade(rgb, 0.55 if _asleep else 1.0),
                           radius=26, highlight=(i == speaker_idx and not _asleep))
        name = res.get("name", "")
        nw = text_width(d, name, f_name)
        d.rounded_rectangle([cx - nw // 2 - 8, cy + 27,
                             cx + nw // 2 + 8, cy + 47], radius=8,
                            fill=_ow_shade(rgb, 0.82))
        d.text((cx - nw // 2, cy + 29), name, font=f_name, fill=(44, 44, 60))

    # v2.0：旁听人格的小气泡（离线短句，贴在自己座位旁，不遮名牌）
    for _ai, _atext in (asides or []):
        try:
            _ai = int(_ai)
            _atext = str(_atext or "")[:14]
        except Exception:
            continue
        if not (0 <= _ai < len(residents)) or not _atext:
            continue
        _ap = seats[_ai] if _ai < len(seats) else (60, 150)
        _ax, _ay = _ap
        _aw = text_width(d, _atext, f_small) + 14
        _aby = max(58, _ay - 40)
        d.rounded_rectangle([_ax + 26, _aby, _ax + 26 + _aw, _aby + 22],
                            radius=9, fill=(250, 248, 240, 235),
                            outline=_ow_shade(residents[_ai].get("rgb",
                                              (220, 220, 220)), 0.8))
        d.text((_ax + 33, _aby + 4), _atext, font=f_small, fill=(60, 58, 70))

    # 当前发言者头顶气泡
    if 0 <= speaker_idx < len(residents) and text:
        res = residents[speaker_idx]
        pos = seats[speaker_idx] if speaker_idx < len(seats) else (OW_W // 2, 200)
        cx, cy = pos
        rgb = res.get("rgb", (240, 240, 240))
        lines = wrap_text(d, text, f_chat, 190)[:3]
        bw = max([text_width(d, ln, f_chat) for ln in lines] + [40]) + 22
        bh = 12 + len(lines) * 20 + 10
        bx = max(8, min(OW_W - bw - 8, cx - bw // 2))
        by = cy - 58 - bh
        by = max(60, by)
        bubble = tuple(min(255, int(v * 0.55 + 255 * 0.45)) for v in rgb)
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=12,
                            fill=bubble + (255,), outline=_ow_shade(rgb, 0.7))
        d.polygon([(cx - 7, by + bh - 1), (cx + 7, by + bh - 1), (cx, by + bh + 11)],
                  fill=bubble + (255,))
        ty = by + 8
        for ln in lines:
            d.text((bx + 11, ty), ln, font=f_chat, fill=(48, 46, 58))
            ty += 20
    # v2.0 第3期：今日事件卡片——画在底部聊天栏顶部，不遮猫/气泡
    if isinstance(event, dict) and event.get("title"):
        ey0 = OW_H - 116
        d.rounded_rectangle([22, ey0, OW_W - 22, ey0 + 48], radius=9,
                            fill=(64, 58, 92, 250), outline=(180, 160, 220), width=1)
        d.text((30, ey0 + 2), "Today's Events ·" + str(event["title"]),
               font=f_small, fill=(255, 214, 128))
        d.text((30, ey0 + 20), str(event.get("desc", ""))[:30],
               font=f_small, fill=(225, 224, 240))
        for ci, choice in enumerate((event.get("choices") or ())[:2]):
            x0, y0, x1, y1 = OW_EVENT_CHOICE_BTN[ci]
            label = str(choice[0])[:9] if isinstance(choice, (tuple, list)) else str(choice)[:9]
            d.rounded_rectangle([x0, y0, x1, y1], radius=7,
                                fill=(112, 96, 156), outline=(220, 210, 255))
            d.text((x0 + 7, y0 + 5), label, font=f_small, fill=(252, 250, 255))
    return img


def otherworld_checks():
    res = otherworld_residents()
    assert len(res) == 17, 'Inner world should have 17 resident personalities (including Xiao Qing).'
    names = [r["name"] for r in res]
    assert names == ['Tuanzi', 'Rain Listener', 'Little Mo', 'A Ling', 'Little Butler', 'Tuan Tuan', 'Little Bookworm', 'Little Memories',
                     'Little Fold', 'Little Code', 'Small Translator', 'Small Pen', 'Small Cannon', 'Little Cook', 'Small Sleep', 'Small Group',
                     'Small Sunshine'], \
        'Resident names must match persona masks.'
    for r in res:
        assert r["rgb"] == persona_bubble_rgb(r["mode"]), 'Resident color must match bubble color'
        assert OTHERWORLD_LINES.get(r["mode"]), 'Residents must have local dialogue: %s' % r["mode"]
    seats = otherworld_seats()
    assert len(seats) == 17 and len(set(seats)) == 17, 'Seats must be unique and enough for 17.'
    # 轮转排程：连续 tick 会换人，不抢话
    r = random.Random(7)
    a = otherworld_plan(res, 0, rng=r)
    b = otherworld_plan(res, 1, rng=r)
    assert a[0] != b[0], 'Adjacent two frames should rotate speakers.'
    assert a[2] and b[2], 'Speeches must have lines'
    # AI 口吻须带上人格名字和常用语
    sys = otherworld_ai_system(res[2], 'Is master busy today?')
    assert 'Little Mo' in sys and 'Is master busy today?' in sys and len(sys) < 800, \
        'AI tone must be short and include personality identity.'
    # 画面合成能跑通（纯 PIL，不碰窗口）
    im = compose_otherworld(res, seats, 0, 'Meow~ Everyone is here!',
                            [(res[0]["name"], 'Meow~', res[0]["rgb"])],
                            'Weather outside', False)
    assert im.size == (OW_W, OW_H), 'Hall screen size correct'
    return True


# =============================================================
#  v1.20.1 · 伙伴人格面具皮肤 + 专属模式聊天
#  在「伙伴」页可以召唤戴人格面具的伙伴；这样的伙伴比普通伙伴
#  多一个「和它聊（对应模式）」入口——用它自己的人格口吻聊天。
#  纯逻辑只做：皮肤标识 ↔ mode 互转、文案、自检；
#  真正的窗口/菜单接线在平台层（pet_mac.py / pet.py）。
# =============================================================

# 用 @ 前缀避免和真实皮肤名冲突（真实皮肤都可含中文/英文，但不会以 @ 开头）。
PARTNER_MASK_PREFIX = '@Persona Mask:'


def partner_mask_skin(mode):
    """人格 mode → 伙伴皮肤标识，例如 'code' → '@面具:code'。"""
    return PARTNER_MASK_PREFIX + str(mode or "")


def partner_mask_mode(skin):
    """伙伴皮肤标识 → 人格 mode；不是面具皮肤返回 None。"""
    s = str(skin or "")
    if not s.startswith(PARTNER_MASK_PREFIX):
        return None
    mode = s[len(PARTNER_MASK_PREFIX):]
    return mode if mode in MODE_SKIN_UI_ORDER else None


def partner_is_mask(skin):
    """这个伙伴皮肤是不是人格面具皮肤。"""
    return partner_mask_mode(skin) is not None


def partner_mask_entries():
    """伙伴页面具区用：[(skin, mode, 面具名, 气泡RGB), ...] 共 17 个（含小晴）。"""
    out = []
    for m in MODE_SKIN_UI_ORDER:
        out.append((partner_mask_skin(m), m,
                    mode_persona(m)["name"], persona_bubble_rgb(m)))
    return out


def partner_mask_name(mode):
    """面具伙伴的默认名字：面具名本身，例如 code → 小码。"""
    return mode_persona(mode)["name"] if mode in MODE_SKIN_UI_ORDER else 'Companions'


def partner_chat_title(name, mode):
    """面具伙伴的专属聊天窗标题。"""
    persona = mode_persona(mode)
    return 'Chat with %s · %s' % (name, mode_display_name(mode)) if mode in MODE_SKIN_UI_ORDER \
        else 'Chat with %s' % name


def partner_chat_hint(name, mode):
    """召唤面具伙伴成功时的提示。"""
    if mode not in MODE_SKIN_UI_ORDER:
        return '%s is here!' % name
    return '%s has arrived! Right-click to chat with "%s' % (
        name, mode_display_name(mode))


def partner_mask_checks():
    entries = partner_mask_entries()
    assert len(entries) == 17, 'There should be 17 persona mask companion skins (including Xiao Qing).'
    assert len(set(e[0] for e in entries)) == 17, 'Mask skin identifier must be unique.'
    for skin, mode, name, rgb in entries:
        assert partner_mask_mode(skin) == mode, 'Skin ↔ Mode must switch mutually'
        assert partner_is_mask(skin), 'Must be recognized as persona mask'
        assert rgb == persona_bubble_rgb(mode), 'Persona companion color must match bubble color'
        assert name == mode_persona(mode)["name"], 'Persona companion name must match persona'
    assert partner_mask_mode('Mint') is None, 'Common skins should not be recognized as masks.'
    assert partner_mask_mode('@mask:bogus') is None, 'Illegal modes should not be recognized as masks.'
    assert 'Programming' in partner_chat_title('Little Code', "code"), 'Chat title must include formal mode name.'
    assert 'Programming' in partner_chat_hint('Little Code', "code"), 'Summon notification must include mode name.'
    assert 'wardrobe' in partner_skin_window_title('Little Code')
    assert 'fur color' in partner_color_change_hint('Little Code', 'Mint')
    assert 'Programming' in partner_mask_change_hint('Little Code', "code")
    assert partner_mask_mode('@Persona Mask:weather') == "weather", 'Xiao Qing mask companion must be recognizable.'
    assert 'Weather forecast' in partner_chat_title('Small Sunshine', "weather")
    return True


# ---------------------------------------------------------------------------
# v1.20.5：面具伙伴「换面具」独立界面用的纯文案
# ---------------------------------------------------------------------------

def partner_skin_window_title(name):
    """伙伴换肤窗口标题（普通皮肤 + 人格面具）。"""
    return "%s's wardrobe · Tap to change skin outfit" % (name or 'Companions')


def partner_mask_change_hint(name, mode):
    """换人格面具成功后的气泡提示。"""
    return 'Wore on "%s" persona (%s)' % (
        mode_persona(mode)["name"], mode_display_name(mode))


def partner_color_change_hint(name, skin):
    """换普通皮肤成功后的气泡提示。"""
    return 'Changed to "%s" fur color' % (skin or 'New fur color')


# =============================================================
#  v2.0 · 第 0 期：世界化 + 创作化的纯数据层（两版共用）
#  -------------------------------------------------------------
#  全部是纯计算 / 纯数据结构，不碰平台 API。平台层只负责存盘与上屏。
#  包含：人格关系网、自治旁听台词、场景作息、自定义人格卡、
#        皮肤分享码、剧情场景包。每组都带自检，汇总在 v2_data_checks()。
# =============================================================

# ------------------------------------------------------------ 人格关系网
# 16 人格两两好感，初值由人格设定生成（互补/相冲），范围 -100..100。
# 存盘格式：{"pair_key": int}，pair_key = "modeA|modeB"（字典序）。

OW_BOND_FILE = "otherworld_bonds.json"

# 天然关系：键是两只 mode，值是好感增量（正=合得来，负=爱拌嘴）。
_OW_BOND_SEED = {
    ("rant", "search"): -28,     # 小炮 vs 小书童：嘴替怼资料员
    ("sleep", "nostalgia"): 24,  # 小眠和小忆：夜猫子与怀旧，安静相投
    ("power", "code"): 22,       # 小管家和小码：都讲条理
    ("kitchen", "chat"): 20,     # 小厨和团子：一个做饭一个吃
    ("study", "writing"): 18,    # 小墨和小笔：文字学习一路人
    ("social", "group"): 16,     # 阿灵和小群：人脉与热闹
    ("counsel", "sleep"): 14,    # 听雨和小眠：都温柔
    ("local", "nostalgia"): 12,  # 团团和小忆：都安静守着
}


def ow_pair_key(a, b):
    """两只人格的稳定配对键（字典序，a|b）。"""
    x, y = str(a or ""), str(b or "")
    return (x + "|" + y) if x <= y else (y + "|" + x)


def ow_initial_bonds(modes=None):
    """生成初始关系网：默认全 0，再叠加天然关系（对称）。"""
    modes = list(modes or MODE_SKIN_UI_ORDER)
    bonds = {}
    for seed, val in _OW_BOND_SEED.items():
        if seed[0] in modes and seed[1] in modes:
            bonds[ow_pair_key(*seed)] = int(val)
    return bonds


def ow_bond_get(bonds, a, b):
    """取两只人格的好感值，默认 0。"""
    if not isinstance(bonds, dict):
        return 0
    v = bonds.get(ow_pair_key(a, b), 0)
    try:
        return max(-100, min(100, int(v)))
    except Exception:
        return 0


def ow_bond_adjust(bonds, a, b, delta):
    """改动两只好感（对称），返回新 dict；范围钳制 -100..100。"""
    out = dict(bonds or {})
    k = ow_pair_key(a, b)
    try:
        out[k] = max(-100, min(100, ow_bond_get(out, a, b) + int(delta)))
    except Exception:
        pass
    return out


def ow_affinity_pair(bonds, a, b):
    """按好感给一句关系定性（用于 UI 标记 / 台词选择）。"""
    v = ow_bond_get(bonds, a, b)
    if v >= 40:
        return 'No opposites'
    if v >= 15:
        return 'Kindred spirits'
    if v <= -40:
        return 'Rivals'
    if v <= -15:
        return 'Quarrel'
    return 'Acquaintance by nodding'


def ow_bonds_check():
    bonds = ow_initial_bonds()
    assert isinstance(bonds, dict) and bonds
    assert ow_bond_get(bonds, "rant", "search") == -28
    assert ow_bond_get(bonds, "search", "rant") == -28, 'Relationship must be symmetric.'
    assert ow_affinity_pair(bonds, "rant", "search") == 'Quarrel'
    assert ow_affinity_pair(bonds, "sleep", "nostalgia") == 'Kindred spirits'
    up = ow_bond_adjust(bonds, "rant", "search", 20)
    assert ow_bond_get(up, "rant", "search") == -8
    assert ow_bond_get(bonds, "rant", "search") == -28, 'adjust does not change original dict.'
    assert ow_bond_get(ow_bond_adjust(bonds, "a", "b", 999), "a", "b") == 100
    return True


# ------------------------------------------------------------ 自治旁听台词
# 非发言者的轻量反应：离线、0 token、按 mood 分类，平台层随机挑一句冒气泡。
OW_IMPROV = {
    "agree": ['I agree!', "You're right~", 'Mm-hmm, I think so too', 'On this point, I stand with you.'],
    "tease": ["Ha? I've noted down your words.", 'Here we go again', "First, listen to what you're saying.", "If you don't accept it, I'll refute one sentence."],
    "sleepy": ['(Yawn)... Eh?', "Tired... Let's nap for a bit.", "Quiet down, I'm guarding the dreams."],
    "neutral": ['... (ears perk up)', 'And then?', "I'm listening to this sentence.", '(Tail wags)'],
}


def improv_mood_for(mode, speaker_mode, bonds=None, rng=None):
    """按人格 + 当前发言者 + 关系，给一个旁听反应分类。"""
    r = rng or random
    if mode == speaker_mode:
        return None                       # 发言者不旁听
    if mode == "sleep":
        return "sleepy"
    v = ow_bond_get(bonds, mode, speaker_mode)
    if v <= -15:
        return "tease" if r.random() < 0.7 else "neutral"
    if v >= 15:
        return "agree" if r.random() < 0.7 else "neutral"
    return "neutral" if r.random() < 0.8 else "agree"


def otherworld_improv(mode, speaker_mode, bonds=None, rng=None):
    """给一只旁听人格挑一句反应台词（离线短句，不调 AI）。"""
    mood = improv_mood_for(mode, speaker_mode, bonds, rng)
    if not mood:
        return ""
    pool = OW_IMPROV.get(mood) or OW_IMPROV["neutral"]
    r = rng or random
    return r.choice(list(pool))


def otherworld_improv_check():
    bonds = ow_initial_bonds()
    assert improv_mood_for("sleep", "code", bonds) == "sleepy"
    assert improv_mood_for("code", "code", bonds) is None
    assert improv_mood_for("rant", "search", bonds) in ("tease", "neutral")
    for m in MODE_SKIN_UI_ORDER:
        t = otherworld_improv(m, "chat", bonds)
        assert isinstance(t, str) and len(t) < 90
    return True


# ------------------------------------------------------------ 场景作息
# 一天四景，影响大厅背景光晕与哪些人格醒着。
OW_SCENES = ("dawn", "day", "dusk", "night")
_OW_SCENE_HOURS = ((5, 9), (9, 17), (17, 21), (21, 5))
_OW_SLEEPY_MODES = ("sleep", "nostalgia", "local", "counsel")


def ow_scene_for_time(ts=None):
    """由时间戳（本地时间）得场景名：dawn/day/dusk/night。"""
    t = time.localtime(ts if ts is not None else time.time())
    h = int(t.tm_hour)
    if 5 <= h < 9:
        return "dawn"
    if 9 <= h < 17:
        return "day"
    if 17 <= h < 21:
        return "dusk"
    return "night"


def ow_scene_decorations(scene):
    """场景 → (背景色, 光晕色, 醒着的人格 mode 列表, 装饰文案)。"""
    s = scene if scene in OW_SCENES else "day"
    table = {
        "dawn":  ((72, 66, 96), (108, 98, 140), None, 'Morning light is bright'),
        "day":   ((92, 112, 148), (128, 148, 184), None, 'Sunshine is just right'),
        "dusk":  ((92, 62, 84), (130, 92, 116), None, 'Evening warm light'),
        "night": ((20, 22, 40), (34, 36, 62), _OW_SLEEPY_MODES, 'Night has fallen, keep it quiet'),
    }
    bg, halo, sleepy, tip = table[s]
    awake = list(MODE_SKIN_UI_ORDER) if sleepy is None else [
        m for m in MODE_SKIN_UI_ORDER if m not in sleepy]
    return {"scene": s, "bg": bg, "halo": halo,
            "awake": awake, "sleepy": list(sleepy or []), "tip": tip}


def ow_scene_check():
    for h, want in ((7, "dawn"), (12, "day"), (19, "dusk"), (23, "night")):
        ts = time.mktime((2026, 1, 1, h, 0, 0, 0, 0, -1))
        assert ow_scene_for_time(ts) == want, (h, ow_scene_for_time(ts))
    day = ow_scene_decorations("day")
    night = ow_scene_decorations("night")
    assert len(day["awake"]) == 17 and not day["sleepy"]
    assert len(night["awake"]) == 13 and len(night["sleepy"]) == 4
    assert "sleep" in night["sleepy"]
    return True


# ------------------------------------------------------------ 自定义人格卡
# 字段白名单 + 短分享码。分享码格式：TZ2:P:<base64(urlsafe)>
import base64 as _v2_b64

PERSONA_FIELDS = ("name", "title", "style", "catch", "rgb")
_V2_PERSONA_PREFIX = "TZ2:P:"


def persona_validate(card):
    """校验人格卡；规范化后返回 dict，非法抛 ValueError。"""
    if not isinstance(card, dict):
        raise ValueError('Persona card must be an object')
    out = {}
    for k in PERSONA_FIELDS:
        v = card.get(k, "")
        # rgb 保留原类型（list/tuple/str），其它字段一律字符串化
        out[k] = v if k == "rgb" else str(v or "").strip()
    if not out["name"]:
        raise ValueError('Persona card missing name')
    if len(out["name"]) > 32:
        raise ValueError('Name too long (max 32 characters)')
    for k in ("title", "style", "catch"):
        if len(out[k]) > 240:
            raise ValueError('%s is too long (max 240 characters)' % k)
    rgb = out["rgb"]
    # 分享码往返后 rgb 是 list；手工填写时是 "r,g,b" 字符串；两种都接受。
    vals = None
    if isinstance(rgb, (list, tuple)) and len(rgb) == 3:
        try:
            vals = tuple(int(x) for x in rgb)
        except Exception:
            vals = None
    elif isinstance(rgb, str):
        m = re.match(r"^\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*$", rgb)
        if m:
            vals = tuple(int(x) for x in m.groups())
    if vals is not None:
        if all(0 <= v <= 255 for v in vals):
            out["rgb"] = vals
        else:
            raise ValueError('Color component must be 0-255')
    elif not rgb:
        out["rgb"] = (240, 230, 210)
    else:
        raise ValueError('Color format should be r,g,b')
    return out


def persona_export_code(card):
    """人格卡 → 分享码字符串。"""
    import json as _j
    norm = persona_validate(card)
    raw = _j.dumps(norm, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _V2_PERSONA_PREFIX + _v2_b64.urlsafe_b64encode(raw).decode("ascii")


def persona_import_code(code):
    """分享码 → 人格卡 dict；格式/字段非法抛 ValueError。"""
    import json as _j
    s = str(code or "").strip()
    if not s.startswith(_V2_PERSONA_PREFIX):
        raise ValueError('Not a persona card share code')
    try:
        raw = _v2_b64.urlsafe_b64decode(s[len(_V2_PERSONA_PREFIX):].encode("ascii"))
        obj = _j.loads(raw.decode("utf-8"))
    except Exception:
        raise ValueError('Sharing code damaged')
    if not isinstance(obj, dict):
        raise ValueError('Share code content illegal')
    extra = set(obj) - set(PERSONA_FIELDS)
    if extra:
        raise ValueError('Share code contains unknown fields')
    return persona_validate(obj)


def custom_persona_entries(custom_cards=None):
    """自定义人格 → 统一的 resident 结构（可进里世界/聊天）。"""
    out = []
    for card in (custom_cards or []):
        try:
            p = persona_validate(card)
        except Exception:
            continue
        out.append({"mode": "", "name": p["name"], "title": p["title"],
                    "style": p["style"], "catch": p["catch"],
                    "rgb": p["rgb"], "custom": True})
    return out


def persona_card_check():
    card = {"name": 'Little Detective', "title": 'Cat detective', "style": 'Peel back layers, ask calmly.',
            "catch": 'Where are the clues?', "rgb": "210,225,240"}
    norm = persona_validate(card)
    assert norm["rgb"] == (210, 225, 240)
    code = persona_export_code(card)
    assert code.startswith(_V2_PERSONA_PREFIX)
    back = persona_import_code(code)
    assert back["name"] == 'Little Detective' and back["rgb"] == (210, 225, 240)
    assert len(custom_persona_entries([card])) == 1
    for bad in ("", "TZ2:P:!!!", "TZ2:X:" + code.split(":", 2)[-1]):
        try:
            persona_import_code(bad)
            raise AssertionError('Illegal sharing code should be rejected')
        except ValueError:
            pass
    try:
        persona_validate({"name": ""})
        raise AssertionError('Empty name should be rejected')
    except ValueError:
        pass
    return True


# ------------------------------------------------------------ 皮肤分享码
# 格式：TZ2:S:<base64(json{name,r,g,b})>，r/g/b 是倍率（0.1..2.0）。
_V2_SKIN_PREFIX = "TZ2:S:"


def skin_tint_preset(name, rm, gm, bm):
    """构造一个调色皮肤预设 dict（倍率钳制 0.1..2.0）。"""
    def _c(v):
        try:
            return round(max(0.1, min(2.0, float(v))), 3)
        except Exception:
            return 1.0
    return {"name": str(name or 'New skin').strip()[:48] or 'New skin',
            "r": _c(rm), "g": _c(gm), "b": _c(bm)}


def skin_tint_mult(pre):
    """预设 → 三通道倍率元组。"""
    p = pre if isinstance(pre, dict) else {}
    def _c(v):
        try:
            return max(0.1, min(2.0, float(v)))
        except Exception:
            return 1.0
    return (_c(p.get("r", 1)), _c(p.get("g", 1)), _c(p.get("b", 1)))


def skin_share_code(pre):
    """调色预设 → 分享码。"""
    import json as _j
    p = skin_tint_preset(pre.get("name", 'New skin'),
                         *skin_tint_mult(pre)) if isinstance(pre, dict) else None
    if p is None:
        raise ValueError('Presets illegal')
    raw = _j.dumps(p, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _V2_SKIN_PREFIX + _v2_b64.urlsafe_b64encode(raw).decode("ascii")


def skin_import_code(code):
    """分享码 → 调色预设；非法抛 ValueError。"""
    import json as _j
    s = str(code or "").strip()
    if not s.startswith(_V2_SKIN_PREFIX):
        raise ValueError('Not a skin share code')
    try:
        obj = _j.loads(_v2_b64.urlsafe_b64decode(
            s[len(_V2_SKIN_PREFIX):].encode("ascii")).decode("utf-8"))
    except Exception:
        raise ValueError('Sharing code damaged')
    if not isinstance(obj, dict) or set(obj) - {"name", "r", "g", "b"}:
        raise ValueError('Share code content illegal')
    return skin_tint_preset(obj.get("name"), obj.get("r", 1),
                            obj.get("g", 1), obj.get("b", 1))


def skin_share_check():
    pre = skin_tint_preset('Mint Green', 0.82, 1.16, 1.02)
    assert skin_tint_mult(pre) == (0.82, 1.16, 1.02)
    code = skin_share_code(pre)
    assert code.startswith(_V2_SKIN_PREFIX)
    back = skin_import_code(code)
    assert back["name"] == 'Mint Green' and back["r"] == 0.82
    assert skin_tint_mult(skin_tint_preset("x", 99, -1, "?")) == (2.0, 0.1, 1.0)
    try:
        skin_import_code("TZ2:P:bad")
        raise AssertionError('Error prefix should be rejected')
    except ValueError:
        pass
    return True


# ------------------------------------------------------------ 剧情场景包
# 脚本格式：{"title", "cast":[mode...], "topic", "acts":[{"speaker", "text"}], "random":bool}
_V2_SKIT_PREFIX = "TZ2:K:"


def skit_validate(skit):
    """校验剧情包，规范化；非法抛 ValueError。"""
    import json as _j
    if isinstance(skit, str):
        try:
            skit = _j.loads(skit)
        except Exception:
            raise ValueError('Plot package is not valid JSON')
    if not isinstance(skit, dict):
        raise ValueError('Story pack must be an object')
    title = str(skit.get("title") or 'Untitled Skit').strip()[:80]
    cast = skit.get("cast") or []
    if not isinstance(cast, list) or not cast:
        raise ValueError('Story pack missing participating personas')
    cast = [str(x) for x in cast if str(x) in MODE_SKIN_UI_ORDER][:17]
    if not cast:
        raise ValueError('Participating personas in story pack are illegal')
    topic = str(skit.get("topic") or 'Chat casually')[:60]
    acts = skit.get("acts") or []
    if not isinstance(acts, list) or len(acts) > 32:
        raise ValueError('Story episode number must be between 0-32')
    clean_acts = []
    for a in acts:
        if not isinstance(a, dict):
            continue
        who = str(a.get("speaker") or "")
        txt = str(a.get("text") or "")[:80]
        if who in cast and txt:
            clean_acts.append({"speaker": who, "text": txt})
    return {"title": title, "cast": cast, "topic": topic,
            "acts": clean_acts, "random": bool(skit.get("random", False))}


def skit_run_plan(skit, rng=None):
    """跑一遍剧情包 → [(mode, text), ...]；random=True 时幕序打乱。"""
    p = skit_validate(skit)
    r = rng or random
    acts = list(p["acts"])
    if p["random"] and acts:
        r.shuffle(acts)
    if not acts:
        for mode in p["cast"]:
            acts.append({"speaker": mode, "text": otherworld_line(mode, 0, r)})
    return [(a["speaker"], a["text"]) for a in acts]


def skit_share_code(skit):
    import json as _j
    p = skit_validate(skit)
    raw = _j.dumps(p, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _V2_SKIT_PREFIX + _v2_b64.urlsafe_b64encode(raw).decode("ascii")


def skit_import_code(code):
    import json as _j
    s = str(code or "").strip()
    if not s.startswith(_V2_SKIT_PREFIX):
        raise ValueError('Not a story share code')
    try:
        obj = _j.loads(_v2_b64.urlsafe_b64decode(
            s[len(_V2_SKIT_PREFIX):].encode("ascii")).decode("utf-8"))
    except Exception:
        raise ValueError('Sharing code damaged')
    return skit_validate(obj)


def skit_check():
    sk = {"title": 'Voice substitute and data clerk', "cast": ["rant", "search"],
          "topic": 'Whose melon seed is more fragrant', "acts": [
              {"speaker": "rant", "text": "I'll go first!"},
              {"speaker": "search", "text": "Checked, it's me"}], "random": False}
    p = skit_validate(sk)
    assert len(p["cast"]) == 2 and len(p["acts"]) == 2
    plan = skit_run_plan(p)
    assert plan[0] == ("rant", "I'll go first!")
    code = skit_share_code(p)
    assert skit_import_code(code)["title"] == 'Voice substitute and data clerk'
    auto = skit_run_plan({"cast": ["code", "sleep"]})
    assert len(auto) == 2 and all(isinstance(x[1], str) for x in auto)
    try:
        skit_validate({"title": "x", "cast": ["bogus"]})
        raise AssertionError('Non-human persona should be filtered out')
    except ValueError:
        pass
    return True


# ------------------------------------------------------------ 总自检
def v2_data_checks():
    assert ow_bonds_check()
    assert otherworld_improv_check()
    assert ow_scene_check()
    assert persona_card_check()
    assert skin_share_check()
    assert skit_check()
    assert v2_storage_check()
    assert ow_event_check()
    assert skit_check_v2()
    assert skit_storage_check()
    assert home_space_check()
    assert home_space_check_render()
    assert bond_check()
    assert bond_behavior_check()
    assert ritual_check()
    assert growth_check()
    assert story_check()
    assert home_space_play_check()
    assert home_snapshot_check()
    assert scene_check()
    assert scene_check_render()
    assert scene_map_check()
    assert scene_assignment_check()
    assert scene_roam_check()
    assert scene_favor_check()
    return True


# ------------------------------------------------------------ v2.0 第2期：自定义人格存储
CUSTOM_PERSONA_FILE = "custom_personas.json"


def load_custom_personas(data_dir):
    """读自定义人格卡列表：[{name,title,style,catch,rgb}, ...]。"""
    try:
        with open(os.path.join(data_dir, CUSTOM_PERSONA_FILE),
                  "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    out = []
    for item in data[:16]:
        try:
            out.append(persona_validate(item))
        except Exception:
            continue
    return out


def save_custom_personas(data_dir, cards):
    """存自定义人格卡（只存白名单字段，非法项跳过）。"""
    clean = []
    for c in (cards or [])[:16]:
        try:
            clean.append(persona_validate(c))
        except Exception:
            continue
    try:
        os.makedirs(data_dir, exist_ok=True)
        with open(os.path.join(data_dir, CUSTOM_PERSONA_FILE),
                  "w", encoding="utf-8") as f:
            json.dump(clean, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def otherworld_residents_with_custom(data_dir=None, custom=None):
    """16 位内置人格 + 自定义人格（客座），颜色/名字同源。"""
    out = otherworld_residents()
    cards = custom if custom is not None else (
        load_custom_personas(data_dir) if data_dir else [])
    for i, res in enumerate(custom_persona_entries(cards)):
        res = dict(res)
        res["guest"] = True
        res["mode"] = "custom:%d" % i      # 稳定标识，仅供展示/索引
        out.append(res)
    return out


def otherworld_seats_extended(count):
    """座位：16 内置用 4×4；自定义客座从下方补行（最多 4 位/行）。"""
    base = list(otherworld_seats())
    extra = max(0, int(count) - len(base))
    x0, y0 = 100, 150
    gap_x, gap_y = 140, 104
    row, col = 4, 0
    for _ in range(extra):
        base.append((x0 + col * gap_x, y0 + row * gap_y))
        col += 1
        if col >= 5:
            col = 0
            row += 1
    return base


def custom_skin_save_tinted(data_dir, name, rgb_mult, base_img=None):
    """把一张底图按三通道倍率染色，存成自制皮肤 PNG。

    返回 (ok, name_or_error)。走的正是自制皮肤目录，
    因此自动进图鉴、可召唤伙伴、可换肤，无需改任何现有系统。
    """
    try:
        if base_img is None:
            return (False, 'Missing background image, please pass cat image from platform layer')
        r, g, b, a = base_img.convert("RGBA").split()
        rm, gm, bm = skin_tint_mult({"r": rgb_mult[0], "g": rgb_mult[1],
                                     "b": rgb_mult[2]})
        rlut = [min(255, int(v * rm)) for v in range(256)]
        glut = [min(255, int(v * gm)) for v in range(256)]
        blut = [min(255, int(v * bm)) for v in range(256)]
        from PIL import Image as _PILImage
        dyed = _PILImage.merge(
            "RGBA", (r.point(rlut), g.point(glut), b.point(blut), a))
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        try:
            dyed.save(tmp, "PNG")
            ok, final = import_custom_skin(tmp, data_dir, name)
            return (ok, final)
        finally:
            try:
                os.remove(tmp)
            except Exception:
                pass
    except Exception as e:
        return (False, 'Color skin save failed: %s' % e)


def v2_storage_check():
    cards = [{"name": 'Little Detective', "title": 'Love solving cases', "style": 'Calmly ask questions',
              "catch": 'Where are the clues?', "rgb": "210,225,240"}]
    assert save_custom_personas("/tmp/v2_store_test", cards)
    back = load_custom_personas("/tmp/v2_store_test")
    assert len(back) == 1 and back[0]["name"] == 'Little Detective'
    res = otherworld_residents_with_custom("/tmp/v2_store_test")
    assert len(res) == 18 and res[-1].get("guest")
    seats = otherworld_seats_extended(18)
    assert len(seats) == 18
    return True


# =============================================================
#  v2.0 第3期：里世界事件系统 + 剧情场景包（纯逻辑，两版共用）
# =============================================================

# 今日大厅事件表：每个事件两选项，选项对相关人格好感有增减。
# 字段：id, title, desc, cast(参与 mode), choices=[(文案, {pair_key: delta}), ...]
OW_EVENTS = (
    {"id": "snack", "title": 'Dried fish gone',
     "desc": 'A small piece of dried fish missing from the drawer, everyone looked at each other in confusion.',
     "cast": ("chat", "kitchen", "rant"),
     "choices": (
         ('Ask Little Chef first', {ow_pair_key("chat", "kitchen"): 6,
                       ow_pair_key("rant", "kitchen"): -3}),
         ('Let Little Cannon preside over justice', {ow_pair_key("chat", "rant"): 6,
                         ow_pair_key("rant", "kitchen"): 4}),
     )},
    {"id": "quarrel", "title": 'Voice substitute and data clerk are arguing',
     "desc": 'Little cannon and Little scribe fought irreconcilably over one sentence.',
     "cast": ("rant", "search"),
     "choices": (
         ('Speak up for Little Cannon', {ow_pair_key("rant", "search"): -8,
                       ow_pair_key("chat", "rant"): 4}),
         ('Persuade them to make up', {ow_pair_key("rant", "search"): 10,
                       ow_pair_key("chat", "search"): 3}),
     )},
    {"id": "latenight", "title": "Who's awake late at night?",
     "desc": "Night has fallen, only a few lights remain in the hall, who hasn't slept yet?",
     "cast": ("sleep", "nostalgia", "local"),
     "choices": (
         ('Accompany Little Sleep for a chat', {ow_pair_key("chat", "sleep"): 6}),
         ('Listen to Little Memory recount old scores', {ow_pair_key("chat", "nostalgia"): 6,
                        ow_pair_key("sleep", "nostalgia"): 4}),
     )},
    {"id": "newskin", "title": 'Everyone discovered a new fur color',
     "desc": 'A new unseen fur color appeared on the table, who wants to try first?',
     "cast": ("chat", "social", "writing"),
     "choices": (
         ('Let Ah Ling try first', {ow_pair_key("chat", "social"): 5}),
         ('Let Little Pen review', {ow_pair_key("chat", "writing"): 5,
                       ow_pair_key("social", "writing"): -2}),
     )},
    {"id": "game", "title": 'Want to play a game together',
     "desc": 'Little group is organizing everyone for a race, atmosphere is hot.',
     "cast": ("group", "code", "study"),
     "choices": (
         ('Sign up!', {ow_pair_key("chat", "group"): 6,
                   ow_pair_key("code", "study"): 3}),
         ('Watch them run first', {ow_pair_key("chat", "group"): -2,
                       ow_pair_key("code", "study"): 2}),
     )},
)


def ow_event_plan(tick=0, bonds=None, rng=None):
    """按 tick 稳定挑一个事件（可复现），返回事件 dict 或 None。

    tick 每隔 N 帧才触发（见平台层的事件节奏）；这里只负责选事件。
    """
    if not OW_EVENTS:
        return None
    r = rng or random
    # 好感最低的一对更容易触发冲突事件，制造"有事发生"的感觉
    idx = int(tick) % len(OW_EVENTS) if tick else r.randrange(len(OW_EVENTS))
    return dict(OW_EVENTS[idx])


def ow_event_apply(event, choice_idx, bonds=None):
    """应用事件选项：返回更新后的 bonds dict。choice_idx 越界则不改。"""
    out = dict(bonds or {})
    if not isinstance(event, dict):
        return out
    choices = event.get("choices") or ()
    try:
        i = int(choice_idx)
    except Exception:
        return out
    if not (0 <= i < len(choices)):
        return out
    delta = choices[i][1] if isinstance(choices[i], (tuple, list)) and len(choices[i]) > 1 else {}
    for k, v in (delta or {}).items():
        try:
            out[str(k)] = max(-100, min(100, int(out.get(str(k), 0)) + int(v)))
        except Exception:
            pass
    return out


def ow_event_check():
    assert len(OW_EVENTS) >= 3
    for ev in OW_EVENTS:
        assert ev.get("id") and ev.get("title") and ev.get("desc")
        assert len(ev.get("choices", ())) == 2, 'Each event must have two options'
        for m in ev.get("cast", ()):
            assert m in MODE_SKIN_UI_ORDER, 'Event persona must be legal'
    ev = ow_event_plan(0)
    assert isinstance(ev, dict) and ev.get("title")
    bonds = ow_initial_bonds()
    before = dict(bonds)
    after = ow_event_apply(ev, 0, bonds)
    assert after != before, 'Options should change affection.'
    assert bonds == before, 'apply does not change original dict.'
    assert ow_event_apply(ev, 99, bonds) == bonds, "Out-of-bounds options shouldn't change"
    return True


# ------------------------------------------------------------ 剧情场景包：上演计划
def skit_cast_residents(skit, custom_cards=None):
    """把剧情包参与人格解析成 resident 列表（含自定义人格客座）。"""
    p = skit_validate(skit)
    builtin = {m: r for m, r in
               ((x["mode"], x) for x in otherworld_residents())}
    out = []
    custom_modes = register_custom_personas(custom_cards or [])
    for mode in p["cast"]:
        if mode in builtin:
            out.append(builtin[mode])
        elif mode.startswith("custom:") and mode in custom_modes:
            out.append(mode_persona(mode))
    return out


def skit_check_v2():
    sk = {"title": 'Debate match', "cast": ["rant", "search"],
          "topic": 'Whose melon seeds smell better', "acts": [
              {"speaker": "rant", "text": "I'll speak first"},
              {"speaker": "search", "text": "Checked, it's me"}]}
    res = skit_cast_residents(sk)
    assert len(res) == 2 and res[0]["name"] == 'Small Cannon'
    plan = skit_run_plan(sk)
    assert len(plan) == 2 and plan[0][0] == "rant"
    return True


# ------------------------------------------------------------ v2.0 第3期：剧情包存取
SKIT_FILE = "skits.json"


def load_skit_list(data_dir):
    """读剧情包列表：[{title,cast,topic,acts,random}, ...]。"""
    try:
        with open(os.path.join(data_dir, SKIT_FILE),
                  "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    out = []
    for item in data[:16]:
        try:
            out.append(skit_validate(item))
        except Exception:
            continue
    return out


def save_skit_list(data_dir, skits):
    """存剧情包列表（白名单校验）。"""
    clean = []
    for s in (skits or [])[:16]:
        try:
            clean.append(skit_validate(s))
        except Exception:
            continue
    try:
        os.makedirs(data_dir, exist_ok=True)
        with open(os.path.join(data_dir, SKIT_FILE),
                  "w", encoding="utf-8") as f:
            json.dump(clean, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def skit_storage_check():
    D = "/tmp/v2_skit_store_test"
    os.makedirs(D, exist_ok=True)
    sk = {"title": 'Debate match', "cast": ["rant", "search"], "topic": 'Melon seed',
          "acts": [{"speaker": "rant", "text": "I'll speak first"}]}
    assert save_skit_list(D, [sk])
    back = load_skit_list(D)
    assert len(back) == 1 and back[0]["title"] == 'Debate match'
    return True


# =============================================================
#  v2.4：小窝空间——卧室 / 厨房 / 院子，团子在里面走动和互动（纯逻辑）
# =============================================================

# 三个房间：矩形区域 (x0,y0,x1,y1)、地板色、名字、家具提示。
# 大厅是 760x640，底部聊天栏占 y>518，顶部标题栏 y<56，
# 所以房间都放在 56~510 之间。
HOME_ROOMS = (
    {"id": "bedroom", "name": 'Bedroom', "rect": (16, 68, 372, 300),
     "floor": (72, 66, 104), "props": 'Bed · Bookshelf · Moonlight'},
    {"id": "kitchen", "name": 'Kitchen', "rect": (388, 68, 744, 300),
     "floor": (96, 78, 66), "props": 'Stove · Dining table · Dried fish'},
    {"id": "yard", "name": 'Courtyard', "rect": (16, 312, 744, 508),
     "floor": (62, 104, 78), "props": 'Grass · Water pool · Little tree'},
)

# 动作池：每个房间适合做的动作
HOME_ACTIONS = {
    "bedroom": ('Sleep', 'Nap', 'Read book', 'Daydream', 'Stretch out'),
    "kitchen": ('Eat', 'Drink water', 'Wash dried fish', 'Steal eat', 'Cook'),
    "yard": ('Stroll', 'Chase butterflies', 'Sunbathe', 'Play with ball', 'Water flowers', 'Hide and seek'),
}
_HOME_MOVE = 'Move around'
_HOME_ACTIONS_ALL = tuple(a for v in HOME_ACTIONS.values() for a in v)


def home_space_agents(residents, rng=None):
    """把大厅居民初始化成小窝里的 agent（分散到三个房间）。

    agent = {mode,name,rgb,room,x,y,tx,ty,action,action_until,facing}
    """
    r = rng or random
    agents = []
    for i, res in enumerate(residents or []):
        room = HOME_ROOMS[i % len(HOME_ROOMS)]
        x0, y0, x1, y1 = room["rect"]
        x = r.randint(x0 + 40, x1 - 40)
        y = r.randint(y0 + 50, y1 - 40)
        agents.append({
            "mode": res.get("mode", "chat"),
            "name": res.get("name", 'Tuanzi'),
            "rgb": res.get("rgb", (240, 230, 210)),
            "room": room["id"],
            "x": float(x), "y": float(y),
            "tx": float(x), "ty": float(y),
            "action": r.choice(HOME_ACTIONS[room["id"]]),
            "action_until": r.randint(3, 8),
            "facing": 1,
        })
    return agents


def _home_room_by_id(rid):
    for rm in HOME_ROOMS:
        if rm["id"] == rid:
            return rm
    return HOME_ROOMS[0]


def home_space_step(agents, tick=0, rng=None):
    """推进一帧：走动到目标、到期换动作、偶尔串门、近距离互动。

    返回 [(name_a, name_b, line), ...] 本帧发生的互动（供 UI 冒气泡）。
    纯逻辑、不碰 UI/网络，可复现（传 rng）。
    """
    r = rng or random
    interactions = []
    for a in agents or []:
        # 到期换动作 / 换目标
        if tick >= a.get("action_until", 0):
            # 小概率串门（换房间），否则在现房间漫游
            if r.random() < 0.12:
                rm = r.choice(HOME_ROOMS)
                a["room"] = rm["id"]
            rm = _home_room_by_id(a["room"])
            x0, y0, x1, y1 = rm["rect"]
            a["tx"] = float(r.randint(x0 + 40, x1 - 40))
            a["ty"] = float(r.randint(y0 + 50, y1 - 40))
            a["action"] = r.choice(HOME_ACTIONS[a["room"]])
            a["action_until"] = tick + r.randint(4, 10)
        # 朝目标走动
        dx, dy = a["tx"] - a["x"], a["ty"] - a["y"]
        dist = (dx * dx + dy * dy) ** 0.5
        if dist > 1.5:
            step = 7.0
            a["x"] += dx / dist * step
            a["y"] += dy / dist * step
            a["facing"] = 1 if dx >= 0 else -1
            if a["action"] != _HOME_MOVE:
                a["action"] = _HOME_MOVE
        else:
            a["x"], a["y"] = a["tx"], a["ty"]
    # v2.7 方向2：走动避让——同房间太近的两只互相推开，别叠在一起
    home_space_separate(agents)
    # 互动：同房间且距离近的两只，偶尔冒一句
    for i, a in enumerate(agents or []):
        for b in (agents or [])[i + 1:]:
            if a["room"] != b["room"]:
                continue
            d = ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5
            if d < 70 and r.random() < 0.22:
                line = r.choice((
                    "Let's %s together" % HOME_ACTIONS[a["room"]][0],
                    "You're here too", 'Meow~', 'Come play!',
                    'There are good things here', 'Play with me for a while',
                ))
                interactions.append((a["name"], b["name"], line))
                break
    return interactions[:3]


def home_space_check():
    res = otherworld_residents()[:6]
    agents = home_space_agents(res, rng=random.Random(1))
    assert len(agents) == 6
    assert all(a["room"] in ("bedroom", "kitchen", "yard") for a in agents)
    p0 = [(a["x"], a["y"]) for a in agents]
    for t in range(1, 40):
        home_space_step(agents, t, rng=random.Random(t))
    p1 = [(a["x"], a["y"]) for a in agents]
    assert p0 != p1, 'Agent should move around'
    assert all(a["room"] in ("bedroom", "kitchen", "yard") for a in agents)
    # 坐标都在各自房间内
    for a in agents:
        x0, y0, x1, y1 = _home_room_by_id(a["room"])["rect"]
        assert x0 <= a["x"] <= x1 and y0 <= a["y"] <= y1, (a["name"], a["x"], a["y"])
    return True


def compose_home_space(agents, interactions=None, tick=0, scene="day", growth=None, decor=None):
    """合成小窝空间画面（纯 PIL）。卧室 / 厨房 / 院子三区，团子走动互动。

    agents 由 home_space_agents() 生成并被 home_space_step() 推进；
    interactions 是 [(name_a,name_b,line), ...] 本帧互动气泡。
    返回 RGBA Image，尺寸与大厅一致 (OW_W, OW_H)。
    """
    img = Image.new("RGBA", (OW_W, OW_H), (26, 28, 46, 255))
    d = ImageDraw.Draw(img)
    f_title = load_font(20, bold=True)
    f_small = load_font(13)
    f_name = load_font(12, bold=True)
    f_room = load_font(16, bold=True)
    # 顶部标题栏
    d.rectangle([0, 0, OW_W, 56], fill=(44, 40, 66, 255))
    d.text((18, 16), "Tuanzi's little den", font=f_title, fill=(255, 224, 160))
    if growth:
        d.text((360, 24), '%s Season Lv.%d' % (
            growth["season"], growth["level"]),
            font=f_small, fill=tuple(growth["season_accent"]))
    d.text((460, 24), 'Bedroom · Kitchen · Yard', font=f_small,
           fill=(190, 186, 220))
    d.rounded_rectangle([232, 12, 344, 46], radius=8,
                        fill=(88, 70, 70), outline=(220, 160, 160))
    d.text((246, 20), 'Return to hall', font=f_title, fill=(255, 215, 215))
    # 三个房间
    for rm in HOME_ROOMS:
        x0, y0, x1, y1 = rm["rect"]
        d.rounded_rectangle([x0, y0, x1, y1], radius=14,
                            fill=rm["floor"] + (255,),
                            outline=_ow_shade(rm["floor"], 1.35), width=2)
        d.text((x0 + 12, y0 + 8), rm["name"], font=f_room,
               fill=(255, 246, 220))
        d.text((x1 - 150, y0 + 12), rm["props"], font=f_small,
               fill=_ow_shade(rm["floor"], 1.6))
        # 家具简笔
        if rm["id"] == "bedroom":
            d.rounded_rectangle([x0 + 20, y1 - 78, x0 + 150, y1 - 22],
                                radius=8, fill=(120, 104, 150),
                                outline=(180, 165, 210))
            d.rectangle([x0 + 24, y1 - 72, x0 + 70, y1 - 58], fill=(235, 230, 245))
            d.rectangle([x1 - 60, y1 - 90, x1 - 20, y1 - 26], fill=(104, 88, 70))
        elif rm["id"] == "kitchen":
            d.rectangle([x0 + 20, y1 - 74, x1 - 20, y1 - 58], fill=(150, 120, 92))
            d.ellipse([x1 - 120, y0 + 66, x1 - 44, y0 + 118],
                      fill=(178, 150, 118), outline=(220, 190, 150))
            d.text((x1 - 112, y0 + 82), 'Pot', font=f_small, fill=(70, 50, 40))
        else:
            for gx in range(x0 + 24, x1 - 24, 46):
                d.line([(gx, y1 - 16), (gx + 8, y1 - 30)],
                       fill=(110, 160, 100), width=2)
            d.ellipse([x1 - 130, y0 + 70, x1 - 40, y0 + 130],
                      fill=(80, 140, 170), outline=(150, 200, 220))
            d.text((x1 - 112, y0 + 92), 'Pool', font=f_small, fill=(235, 245, 255))
    # v2.7 方向2：房间布置——用收集的皮肤/成就当摆件
    if decor:
        # 摆件文字放在房间顶部标题行右侧，避开猫的走动区
        for di, dname in enumerate((decor.get("kitchen") or [])[:2]):
            d.text((560, 82 + di * 16), "▣" + dname[:6], font=f_small,
                   fill=(230, 206, 150))
        for di, dname in enumerate((decor.get("yard") or [])[:3]):
            d.text((560, 322 + di * 16), "▣" + dname[:6], font=f_small,
                   fill=(200, 230, 190))
    # v2.6 方向3：成长可见——卧室墙上的奖杯架
    # 团子们：走动中的猫 + 动作/名字标签
    for ai, a in enumerate(agents or []):
        cx, cy = int(a["x"]), int(a["y"])
        if a.get("action") == 'Sleep' or a.get("action") == 'Nap':
            _ow_cat_avatar(d, cx, cy, a["rgb"], radius=22)
            d.text((cx + 16, cy - 22), "Z z", font=f_small, fill=(210, 210, 255))
        else:
            _ow_cat_avatar(d, cx, cy, a["rgb"], radius=22)
        # v2.6 方向3：主团子（第一只）的羁绊配饰，画在头右侧不挡动作文字
        if growth and growth.get("accessory") != 'None' and ai == 0:
            ar = growth["accessory_rgb"]
            ax, ay = cx + 20, cy - 10
            if growth["level"] >= 5:
                d.polygon([(ax - 9, ay - 4), (ax - 5, ay - 12), (ax, ay - 5),
                           (ax + 5, ay - 12), (ax + 9, ay - 4)],
                          fill=ar, outline=(160, 130, 50))
            else:
                d.ellipse([ax - 6, ay - 6, ax + 6, ay + 6],
                          fill=ar, outline=_ow_shade(ar, 0.7))
            # 走动小脚印
            if a.get("action") == _HOME_MOVE:
                fx = cx - 14 if a.get("facing", 1) > 0 else cx + 10
                d.ellipse([fx - 3, cy + 22, fx + 3, cy + 27], fill=(255, 240, 210, 180))
        nm = a.get("name", "")
        nw = text_width(d, nm, f_name)
        d.rounded_rectangle([cx - nw // 2 - 5, cy + 26, cx + nw // 2 + 5, cy + 43],
                            radius=6, fill=_ow_shade(a["rgb"], 0.82))
        d.text((cx - nw // 2, cy + 27), nm, font=f_name, fill=(44, 44, 60))
        if a.get("action") not in (_HOME_MOVE, None, ""):
            aw = text_width(d, a["action"], f_small)
            d.text((cx - aw // 2, cy - 46), a["action"], font=f_small,
                   fill=(255, 230, 160))
    # 互动气泡：只在窄带显示最新一条，避免叠加/压状态栏
    if interactions:
        na, nb, line = interactions[-1]
        by = OW_H - 168
        bw = text_width(d, '%s and %s: %s' % (na, nb, line), f_small) + 20
        bx = max(20, min(OW_W - bw - 20, OW_W // 2 - bw // 2))
        d.rounded_rectangle([bx, by, bx + bw, by + 26], radius=8,
                            fill=(255, 250, 235, 235), outline=(220, 180, 120))
        d.text((bx + 10, by + 5), '%s and %s: %s' % (na, nb, line),
               font=f_small, fill=(70, 54, 40))
    # 底部状态栏
    d.rounded_rectangle([16, OW_H - 118, OW_W - 16, OW_H - 14], radius=12,
                        fill=(44, 46, 70, 245), outline=(120, 120, 160))
    d.text((28, OW_H - 112), 'Small den · Frame %d' % tick, font=f_small,
           fill=(190, 190, 225))
    if growth and growth.get("trophies"):
        names = ", ".join(t["name"] for t in growth["trophies"][:6])
        d.text((28, OW_H - 88), 'Achievement: %s (Right-click to return to lobby)' % names[:52],
               font=f_small, fill=(230, 200, 140))
    else:
        d.text((28, OW_H - 88), 'Right-click menu can switch back to lobby chat / stage the little theater',
               font=f_small, fill=(150, 152, 190))
    return img


def home_space_check_render():
    res = otherworld_residents()[:8]
    agents = home_space_agents(res, rng=random.Random(7))
    home_space_step(agents, 1, rng=random.Random(1))
    img = compose_home_space(agents, [('Tuanzi', 'Little Mo', 'Play with me')], tick=1)
    assert img.size == (OW_W, OW_H)
    return True


# =============================================================
#  v2.5：路线二解冻——羁绊档案（纯逻辑，两版共用，不改四份数据结构）
# =============================================================

# bond 羁绊等级阈值（用户与团子的关系）。bond 一直由现有代码累积，这里只读。
BOND_LEVELS = (
    (0,    1, 'First meeting',   'At first, Tuanzi was a bit shy'),
    (30,   2, 'Familiar',   'Remember your scent'),
    (100,  3, 'Friend',   'Will actively rub against you now'),
    (300,  4, 'Best friend',   'Want to share everything with you'),
    (800,  5, 'Family member',   "You are Tuanzi's whole world"),
    (2000, 6, 'Soulmate', 'Can feel your presence through the screen'),
)


def bond_level(bond=0):
    """羁绊值 → 等级信息（只读，不改数据）。"""
    b = max(0, int(bond or 0))
    cur, nxt = BOND_LEVELS[0], None
    for i, lv in enumerate(BOND_LEVELS):
        if b >= lv[0]:
            cur = lv
            nxt = BOND_LEVELS[i + 1] if i + 1 < len(BOND_LEVELS) else None
        else:
            break
    need = (nxt[0] - cur[0]) if nxt else 0
    have = (b - cur[0]) if nxt else 0
    return {
        "bond": b,
        "level": cur[1],
        "title": cur[2],
        "desc": cur[3],
        "cur_base": cur[0],
        "need": need,
        "have": have,
        "progress": (min(1.0, have / need) if need else 1.0),
        "next_title": nxt[2] if nxt else "",
        "next_at": nxt[0] if nxt else 0,
        "maxed": nxt is None,
    }


def bond_diary_view(journal=None, n=30):
    """共同日记：把 journal 按日期分组，返回 [(日期字符串, [条目...])]。

    条目含 时间/你说/团子答/心情/标签。只读。
    """
    groups = {}
    for e in (journal or [])[-max(1, int(n)):]:
        if not isinstance(e, dict):
            continue
        try:
            lt = time.localtime(float(e.get("t", 0)))
            day = time.strftime("%Y-%m-%d", lt)
            hhmm = time.strftime("%H:%M", lt)
        except Exception:
            day, hhmm = 'Unknown date', "--:--"
        groups.setdefault(day, []).append({
            "time": hhmm,
            "user": str(e.get("user") or "")[:160],
            "reply": str(e.get("reply") or "")[:160],
            "mood": e.get("mood") or "",
            "tags": [str(x) for x in (e.get("tags") or [])][:3],
            "risk": bool(e.get("risk")),
        })
    out = []
    for day in sorted(groups, reverse=True):
        out.append((day, groups[day]))
    return out


def bond_memory_view(memories=None, milestone_keys=None, n=12):
    """回忆墙 + 成就墙：从 memories 与已达成里程碑生成可读条目。"""
    recalls = []
    for e in (memories or [])[-max(1, int(n)):]:
        if not isinstance(e, dict):
            continue
        txt = str(e.get("text") or "").replace("\n", " ").strip()[:120]
        if not txt:
            continue
        try:
            when = time.strftime("%m-%d", time.localtime(float(e.get("t", 0))))
        except Exception:
            when = "--"
        recalls.append({"when": when, "text": txt})
    # 陪伴成就名（和 pet_mac._check_milestones 的 key 对应）
    names = {
        "day_7": 'Known for 7 days', "day_30": 'Companionship for one month',
        "day_100": 'Companionship for 100 days', "day_365": 'One year anniversary',
        "feed_10": 'Feeding 10 times', "feed_50": 'Feeding 50 times',
        "feed_100": 'Feeding 100 times', "feed_500": 'Feeding 500 times',
        "pet_50": 'Petting 50 times', "pet_100": 'Petting 100 times',
        "play_50": 'Playing 50 times', "checkin_7": 'Check-in for 7 days',
        "snack_20": '20 dried fish', "focus_1": 'First focus session',
        "focus_10": 'Focused 10 times', "water_50": 'Drank 50 cups of water',
    }
    achieved = []
    for k in sorted(set(milestone_keys or [])):
        achieved.append({"key": str(k), "name": names.get(str(k), str(k))})
    return {"recalls": recalls, "achievements": achieved}


def bond_check():
    lv = bond_level(0)
    assert lv["level"] == 1 and lv["title"] == 'First meeting'
    assert bond_level(150)["level"] == 3
    assert bond_level(99999)["maxed"]
    now = time.time()
    jr = [{"t": now, "user": 'Hello', "reply": 'Meow', "mood": 'Happy'},
          {"t": now - 86400, "user": 'yesterday', "reply": 'Hmm', "tags": ['Chit-chat']}]
    days = bond_diary_view(jr)
    assert len(days) == 2 and days[0][0] >= days[1][0]
    mv = bond_memory_view([{"t": now, "text": 'First meeting'}],
                          ["day_7", "feed_10"])
    assert len(mv["recalls"]) == 1 and len(mv["achievements"]) == 2
    return True


# =============================================================
#  v2.6 方向1：羁绊驱动行为——让 bond 真正改变团子的态度（纯逻辑）
# =============================================================

# 每个羁绊等级对应的称呼、亲昵度、怕生程度、解锁的互动。
_BOND_BEHAVIOR = (
    (1, 'You',     'New guest', 0.0, 0.8, ()),
    (2, 'You',   'Getting a bit familiar',   0.2, 0.5, ('Proactive greeting',)),
    (3, 'Friend',   'My friend',   0.5, 0.2, ('Proactive greeting', 'Share small things', 'Clinging')),
    (4, 'The best you', 'The closest person', 0.8, 0.0, ('Proactive greeting', 'Share small things', 'Clinging', 'Stubbornly affectionate', 'Bringing up old scores')),
    (5, 'Family member',   'My family member',   1.0, 0.0, ('Proactive greeting', 'Share small things', 'Clinging', 'Stubbornly affectionate', 'Bringing up old scores', 'Exclusive nickname')),
    (6, 'Destined to meet', 'Whole world',   1.0, 0.0, ('Proactive greeting', 'Share small things', 'Clinging', 'Stubbornly affectionate', 'Bringing up old scores', 'Exclusive nickname', 'Mind connection')),
)


def bond_behavior(bond=0):
    """羁绊值 → 行为参数（称呼/亲昵度/怕生/解锁互动）。只读。"""
    lv = bond_level(bond)
    row = _BOND_BEHAVIOR[min(lv["level"] - 1, len(_BOND_BEHAVIOR) - 1)]
    return {
        "bond": lv["bond"], "level": lv["level"], "title": lv["title"],
        "nickname": row[1], "closeness": row[2], "affection": row[3],
        "shy": row[4], "unlocked": list(row[5]),
    }


def bond_ai_context(bond=0, memories=None, rng=None):
    """生成注入 AI 的关系段（让模型知道它和用户的亲疏）。"""
    b = bond_behavior(bond)
    r = rng or random
    parts = ['(The relationship) You\'ve known each other for a long time, Bond Lv.%d "%s",'
             'You are "%s" —%s' % (
                 b["level"], b["title"], b["closeness"],
                 'You are still a bit shy, speaking politely and restrainedly' if b["shy"] > 0.4
                 else 'You are close to him/her, naturally acting spoiled and intimate')]
    if 'Exclusive nickname' in b["unlocked"]:
        parts.append("You may affectionately call them '%s', but not in every line." % b["nickname"])
    if 'Bringing up old scores' in b["unlocked"] and memories and r.random() < 0.35:
        m = r.choice(memories)
        txt = str(m.get("text") or "").replace("\n", " ").strip()[:80]
        if txt:
            parts.append('If natural, mention your past events: "%s".' % txt)
    return "".join(parts)


def bond_proactive_line(line, bond=0, rng=None):
    """按羁绊等级改写主动开口台词：低等级客气、高等级粘人。"""
    b = bond_behavior(bond)
    r = rng or random
    if b["shy"] > 0.4:
        prefixes = ('Um...', 'Hmm,', 'Excuse me,')
        return r.choice(prefixes) + line
    if b["affection"] >= 0.8:
        suffixes = ('Thinking of you!', 'Come over~', 'Waiting for you all along', 'I love you most!')
        return line + ("" if line.endswith(tuple("！!～~。")) else ", ") + r.choice(suffixes)
    return line


def bond_behavior_check():
    lo, hi = bond_behavior(0), bond_behavior(99999)
    assert lo["shy"] > hi["shy"] and hi["affection"] > lo["affection"]
    assert 'Clinging' not in lo["unlocked"] and 'Clinging' in hi["unlocked"]
    ctx = bond_ai_context(99999, [{"text": 'We went to watch the sea'}],
                          rng=random.Random(1))
    assert "Lv." in ctx and ('Clinging' in ctx or 'acting spoiled' in ctx)
    line = bond_proactive_line('Good morning', 99999, rng=random.Random(2))
    assert line != 'Good morning' and len(line) < 120
    return True


# =============================================================
#  v2.6 方向2：共同生活仪式——把番茄钟/喝水/签到/日记串成一天的节奏
# =============================================================

# 一天的仪式时间线：id, 起止小时, 触发判断键, 团子陪做的话（会被羁绊改写）
RITUAL_SCHEDULE = (
    {"id": "morning_checkin", "name": 'Morning check-in', "hours": (6, 10),
     "need": "not_checked_in", "lines": (
         "Good morning! Sign in first, let's do it together today too.",
         "A new day, I'll accompany you from the first thing.",
         "Get up? Drink some water, let's take our time.")},
    {"id": "focus_company", "name": 'Focused companionship', "hours": (9, 18),
     "need": "focus_active", "lines": (
         "You're focused, so I'll quietly stay by your side.",
         "Go ahead, I won't go anywhere.",
         "Focus on what you're doing, I'll help you keep track of time.")},
    {"id": "water_break", "name": 'Watering time', "hours": (10, 17),
     "need": "low_water", "lines": (
         "Drink some water, don't forget while busy.",
         "Gurgle gurgle, let's hydrate together~",
         "The cup is empty, finish it and I'll accompany you to continue.")},
    {"id": "afternoon", "name": 'Afternoon nap', "hours": (13, 16),
     "need": "any", "lines": (
         'Afternoon, stretch a little?',
         'A bit sleepy, rest for a moment.',
         'The sun is just right, let me bask with you?')},
    {"id": "night_diary", "name": 'Evening review', "hours": (20, 24),
     "need": "any", "lines": (
         'How was your day today? Write two lines of journal entry.',
         'Tell me if today was good or bad before sleep.',
         'Record today, so you can remember it tomorrow.')},
)


def ritual_now(ts=None, state=None, hour=None):
    """按当前时刻与状态，返回此刻该做的仪式 dict 或 None。

    state = {"checked_in":bool, "focus_active":bool,
             "water_today":int, "journal_today":int}
    """
    t = time.localtime(ts if ts is not None else time.time())
    h = int(hour if hour is not None else t.tm_hour)
    st = state or {}
    matched = []
    for r in RITUAL_SCHEDULE:
        a, b = r["hours"]
        if not (a <= h < b):
            continue
        need = r["need"]
        if need == "not_checked_in" and st.get("checked_in"):
            continue
        if need == "focus_active" and not st.get("focus_active"):
            continue
        if need == "low_water" and int(st.get("water_today", 0) or 0) >= 4:
            continue
        if need == "night_diary" and int(st.get("journal_today", 0) or 0) >= 1:
            continue
        matched.append(r)
    if not matched:
        return None
    # 有明确需要的（签到/专注/喝水）优先于泛泛的午后/睡前
    needy = [r for r in matched if r["need"] != "any"]
    return dict((needy or matched)[0])


def ritual_line(ritual, bond=0, rng=None):
    """把仪式台词按羁绊等级润色（复用方向1的亲昵度）。"""
    r = rng or random
    line = r.choice(ritual.get("lines") or ("Let's do something together",))
    return bond_proactive_line(line, bond, rng=r)


def ritual_day_plan(state=None):
    """列出一天所有仪式（供 UI 展示"今天的陪伴节奏"）。"""
    st = state or {}
    out = []
    for r in RITUAL_SCHEDULE:
        a, b = r["hours"]
        done = (
            (r["need"] == "not_checked_in" and bool(st.get("checked_in"))) or
            (r["need"] == "focus_active" and bool(st.get("focus_today"))) or
            (r["need"] == "low_water" and int(st.get("water_today", 0) or 0) >= 4) or
            (r["need"] == "night_diary" and int(st.get("journal_today", 0) or 0) >= 1)
        )
        out.append({"id": r["id"], "name": r["name"],
                    "time": "%02d:00-%02d:00" % (a, b % 24),
                    "done": bool(done)})
    return out


def ritual_check():
    st = {"checked_in": False, "focus_active": True, "water_today": 0,
          "journal_today": 0}
    m = ritual_now(hour=8, state=st)
    assert m and m["id"] == "morning_checkin"
    m2 = ritual_now(hour=11, state=st)
    assert m2 and m2["id"] == "focus_company"
    st2 = dict(st); st2["focus_active"] = False
    m3 = ritual_now(hour=11, state=st2)
    assert m3 and m3["id"] == "water_break"
    st2["water_today"] = 5
    nxt = ritual_now(hour=11, state=st2)
    assert nxt is None or nxt["id"] != "water_break"
    assert len(ritual_day_plan(st)) == len(RITUAL_SCHEDULE)
    assert ritual_line(m, 99999, rng=random.Random(1))
    return True


# =============================================================
#  v2.6 方向3：成长与四季——让收集/成就/羁绊在外观上看得见（纯逻辑）
# =============================================================

# 羁绊等级 → 配饰（画在小窝里的猫身上）
_GROWTH_ACCESSORY = {
    1: ('None', (0, 0, 0)),
    2: ('Little bow tie', (240, 150, 90)),
    3: ('Scarf', (200, 90, 90)),
    4: ('Butterfly knot', (230, 130, 190)),
    5: ('Little crown', (250, 210, 90)),
    6: ('Star crown', (255, 230, 140)),
}

# 四季主题（按月份），每个含名字与强调色
_SEASONS = (
    ((3, 4, 5), 'Spring', (120, 180, 120)),
    ((6, 7, 8), 'Summer', (240, 200, 110)),
    ((9, 10, 11), 'Autumn', (220, 150, 90)),
    ((12, 1, 2), 'Winter', (170, 200, 230)),
)


def season_for_time(ts=None):
    """按月份得季节：春/夏/秋/冬。"""
    t = time.localtime(ts if ts is not None else time.time())
    month = int(t.tm_mon)
    for months, name, accent in _SEASONS:
        if month in months:
            return {"name": name, "accent": accent}
    return {"name": 'Spring', "accent": _SEASONS[0][2]}


def trophy_shelf(milestones=None, limit=8):
    """把已达成成就变成奖杯条目（限量，稳定排序）。"""
    names = {
        "day_7": '7 days', "day_30": 'Full moon', "day_100": '100 days',
        "day_365": 'One year anniversary', "feed_10": 'Feeding 10', "feed_50": 'Feeding 50',
        "feed_100": 'Feeding 100', "feed_500": 'Feeding 500',
        "pet_50": 'Petting 50', "pet_100": 'Petting 100',
        "play_50": 'Playing 50', "checkin_7": 'Check-in for 7',
        "snack_20": '20 dried fish', "focus_1": 'First focus session',
        "focus_10": 'Focused 10 times', "water_50": 'Drank 50 cups of water',
    }
    items = []
    for k in sorted(set(milestones or []))[:max(1, int(limit))]:
        items.append({"key": str(k), "name": names.get(str(k), str(k)[:6])})
    return items


def growth_appearance(bond=0, milestones=None, ts=None):
    """羁绊 + 成就 + 季节 → 外观参数（供小窝渲染）。"""
    lv = bond_level(bond)
    acc_name, acc_rgb = _GROWTH_ACCESSORY.get(
        lv["level"], _GROWTH_ACCESSORY[1])
    season = season_for_time(ts)
    trophies = trophy_shelf(milestones)
    return {
        "level": lv["level"], "title": lv["title"],
        "accessory": acc_name, "accessory_rgb": acc_rgb,
        "season": season["name"], "season_accent": season["accent"],
        "trophies": trophies, "trophy_count": len(trophies),
    }


def growth_check():
    lo, hi = growth_appearance(0, []), growth_appearance(99999, ["day_7", "feed_10"])
    assert lo["accessory"] != hi["accessory"]
    assert hi["trophy_count"] == 2
    assert season_for_time(time.mktime((2026, 7, 1, 0, 0, 0, 0, 0, -1)))["name"] == 'Summer'
    assert len(trophy_shelf(["a", "b", "c"], limit=2)) == 2
    return True


# =============================================================
#  v2.6 方向4：我们的故事——把日记/记忆/事件/剧情编成连续叙事（纯逻辑）
# =============================================================

# 章节自动标题（按当天发生的关键词挑）
_STORY_TITLES = (
    ("feed", 'A day of feeding'), ("play", 'Non-stop play'), ("pet", 'Comfortably petted'),
    ("focus", 'Focus together'), ("water", 'Drink water check-in'), ("milestone", 'Special days'),
    ("chat", 'Chatted so much'), ("quiet", 'Quiet companionship'),
)


def story_chapters(journal=None, memories=None, milestones=None,
                   events=None, max_chapters=30):
    """把四份数据按天聚合成故事章节（最新在前）。

    每章 = {day, title, day_no, entries:[{kind,text}], milestone:bool}
    """
    chapters = {}
    def bucket(day):
        return chapters.setdefault(day, {"entries": [], "kinds": set()})

    for e in (journal or []):
        if not isinstance(e, dict):
            continue
        try:
            day = time.strftime("%Y-%m-%d", time.localtime(float(e.get("t", 0))))
        except Exception:
            continue
        b = bucket(day)
        user = str(e.get("user") or "").strip()[:60]
        if user:
            b["entries"].append({"kind": "chat", "text": 'You said: "%s' % user})
            b["kinds"].add("chat")
    for m in (memories or []):
        if not isinstance(m, dict):
            continue
        try:
            day = time.strftime("%Y-%m-%d", time.localtime(float(m.get("t", 0))))
        except Exception:
            continue
        txt = str(m.get("text") or "").strip()[:60]
        if txt:
            b = bucket(day)
            b["entries"].append({"kind": "memory", "text": 'Remember that day: %s' % txt})
            b["kinds"].add("chat")
    for ev in (events or []):
        day = str(ev.get("day") or "")
        if not day:
            continue
        b = bucket(day)
        txt = str(ev.get("text") or ev.get("title") or 'Experienced something together')[:60]
        b["entries"].append({"kind": "event", "text": 'In the lobby: %s' % txt})
        b["kinds"].add("event")
    # 成就按"今天达成"记一笔（用 milestone 传入的 {key: day}）
    if isinstance(milestones, dict):
        for key, day in milestones.items():
            if not day:
                continue
            b = bucket(str(day))
            b["entries"].append({"kind": "milestone", "text": 'Unlocked achievement: %s' % key})
            b["kinds"].add("milestone")
    elif milestones:
        for key in milestones:
            day = time.strftime("%Y-%m-%d")
            b = bucket(day)
            b["entries"].append({"kind": "milestone", "text": 'Unlocked achievement: %s' % key})
            b["kinds"].add("milestone")

    out = []
    days = sorted(chapters, reverse=True)[:max(1, int(max_chapters))]
    for i, day in enumerate(days):
        b = chapters[day]
        kinds = b["kinds"]
        if "milestone" in kinds:
            title = 'Special days'
        elif "event" in kinds:
            title = 'Something happened in the lobby'
        elif "chat" in kinds:
            title = 'Chatted so much'
        else:
            title = 'Quiet companionship'
        out.append({
            "day": day,
            "day_no": len(days) - i,
            "title": title,
            "entries": b["entries"][:12],
            "milestone": "milestone" in kinds,
        })
    return out


def story_chapter_text(chapter):
    """把一章渲染成可读文本（Win 文本窗 / Mac 展示共用）。"""
    lines = ['Day %d · %s (%s)' % (
        chapter["day_no"], chapter["title"], chapter["day"])]
    for e in chapter.get("entries", []):
        lines.append("  · " + e["text"])
    return "\n".join(lines)


def story_check():
    now = time.time()
    jr = [{"t": now, "user": 'Went to see the sea today'},
          {"t": now - 86400, "user": 'Tried a new skin yesterday'}]
    mem = [{"t": now, "text": 'First meeting'}]
    evs = [{"day": time.strftime("%Y-%m-%d"), "title": 'Dried fish gone'}]
    chs = story_chapters(jr, mem, ["day_7"], evs)
    assert len(chs) >= 2
    assert chs[0]["entries"] and chs[0]["day_no"] >= 1
    assert 'Day' in story_chapter_text(chs[0])
    return True


# =============================================================
#  v2.7 方向2：小窝能玩——点猫互动涨 bond / 房间布置 / 走动避让（纯逻辑）
# =============================================================

def home_space_hit_agent(agents, x, y, radius=26):
    """点击 (x,y) 命中哪只猫（返回 index 或 None）。"""
    best, best_d = None, radius * radius
    for i, a in enumerate(agents or []):
        dx, dy = a["x"] - x, a["y"] - y
        d = dx * dx + dy * dy
        if d < best_d:
            best, best_d = i, d
    return best


def home_space_interact(agent, kind="pet", bond=0):
    """对小窝里一只猫互动：返回 (bond增量, 台词)。"""
    name = (agent or {}).get("name", 'Tuanzi')
    if kind == "feed":
        lines = ('Yummy! Thanks~', 'Dried fish! I love you most', 'Have another bite~')
        gain = 3
    else:
        lines = ('Purr purr...', 'Feeling good being petted, nuzzling you', 'So comfortable~')
        gain = 2
    lv = bond_level(bond)["level"]
    if lv >= 5:
        gain += 1
    return gain, "%s：%s" % (name, lines[int((bond or 0)) % len(lines)])


def home_space_separate(agents, min_dist=52):
    """走动避让：同房间两只靠太近时互相推开（原地改坐标，不改写 tick）。"""
    moved = 0
    for i, a in enumerate(agents or []):
        for b in (agents or [])[i + 1:]:
            if a["room"] != b["room"]:
                continue
            dx, dy = b["x"] - a["x"], b["y"] - a["y"]
            d = (dx * dx + dy * dy) ** 0.5
            if d >= min_dist:
                continue
            if d < 1:
                # 完全重合：给个稳定方向推开（用下标避免随机抖动）
                dx, dy = (1.0, 0.0) if (i % 2 == 0) else (0.0, 1.0)
                d = 1.0
            push = (min_dist - d) / 2.0
            ux, uy = dx / d, dy / d
            rm = _home_room_by_id(a["room"])
            x0, y0, x1, y1 = rm["rect"]
            a["x"] = max(x0 + 30, min(x1 - 30, a["x"] - ux * push))
            a["y"] = max(y0 + 44, min(y1 - 30, a["y"] - uy * push))
            b["x"] = max(x0 + 30, min(x1 - 30, b["x"] + ux * push))
            b["y"] = max(y0 + 44, min(y1 - 30, b["y"] + uy * push))
            moved += 1
    return moved


def home_space_decor(bond=0, milestones=None, skin_names=None):
    """房间布置：用收集的皮肤/成就当摆件（返回各房间摆件名列表）。"""
    lv = bond_level(bond)
    trophies = trophy_shelf(milestones, limit=4)
    skins = list(skin_names or [])[:3]
    return {
        "bedroom": ['%x trophy' % 0] if not trophies else [t["name"] + 'Trophy' for t in trophies[:2]],
        "kitchen": ['Dried Fish', 'Water bowl'] + (skins[:1] if skins else []),
        "yard": ['Little tree', 'Pool'] + (skins[1:3] if len(skins) > 1 else []),
        "bond_title": lv["title"],
    }


def home_space_play_check():
    res = otherworld_residents()[:4]
    agents = home_space_agents(res, rng=random.Random(5))
    assert home_space_hit_agent(agents, agents[0]["x"], agents[0]["y"]) == 0
    assert home_space_hit_agent(agents, -999, -999) is None
    gain, line = home_space_interact(agents[0], "pet", bond=0)
    assert gain >= 2 and "：" in line
    # 避让：把两只放一起，分开后距离变大
    agents[0]["room"] = agents[1]["room"] = "yard"
    agents[0]["x"] = agents[1]["x"] = 300
    agents[0]["y"] = agents[1]["y"] = 400
    before = abs(agents[0]["x"] - agents[1]["x"]) + abs(agents[0]["y"] - agents[1]["y"])
    home_space_separate(agents)
    after = abs(agents[0]["x"] - agents[1]["x"]) + abs(agents[0]["y"] - agents[1]["y"])
    assert after > before
    dec = home_space_decor(300, ["day_7"], ['Mint'])
    assert dec["bedroom"] and dec["yard"]
    return True


# =============================================================
#  v2.7 方向3：串门可见化——小窝快照（纯逻辑，两版共用）
# =============================================================

def home_snapshot(bond=0, milestones=None, skin_names=None, name='Tuanzi'):
    """生成可序列化、紧凑的"我的小窝"快照（给 pet_net 传）。

    只放关键字段、控制体积（MQTT 消息别太大）。
    """
    lv = bond_level(bond)
    dec = home_space_decor(bond, milestones, skin_names)
    trophies = trophy_shelf(milestones, limit=6)
    return {
        "v": 1,
        "name": str(name or 'Tuanzi')[:60],
        "lv": lv["level"],
        "title": lv["title"],
        "season": season_for_time()["name"],
        "rooms": ['Bedroom', 'Kitchen', 'Courtyard'],
        "trophies": [t["name"] for t in trophies],
        "skins": [str(s)[:48] for s in (skin_names or [])[:3]],
        "decor": {k: v[:2] for k, v in dec.items()
                  if k in ("kitchen", "yard")},
    }


def home_snapshot_view(snap):
    """把对方的小窝快照变成可读展示文本（两版共用）。"""
    if not isinstance(snap, dict) or snap.get("v") != 1:
        return ""
    name = snap.get("name", 'Tuanzi')
    lines = ['%s\'s den · %s season · Bond Lv.%d "%s' % (
        name, snap.get("season", "?"), snap.get("lv", 1),
        snap.get("title", ""))]
    lines.append('Room: %s' % " / ".join(snap.get("rooms") or []))
    tr = snap.get("trophies") or []
    lines.append('Achievement Wall: %s' % (", ".join(tr[:6]) if tr else 'Not yet unlocked'))
    sk = snap.get("skins") or []
    if sk:
        lines.append('Fur color collection: %s' % ", ".join(sk))
    return "\n".join(lines)


def home_snapshot_check():
    s = home_snapshot(300, ["day_7", "feed_10"], ['Mint', 'Snow Lilac'], 'Little Mo')
    assert s["v"] == 1 and s["lv"] == 4 and len(s["trophies"]) == 2
    txt = home_snapshot_view(s)
    assert "Little Mo's den" in txt and 'Achievement Wall' in txt
    assert home_snapshot_view({"v": 9}) == ""
    # 序列化大小可控（MQTT 别太大）
    import json as _j
    assert len(_j.dumps(s, ensure_ascii=False)) < 2400
    return True


# =============================================================
#  v2.8：四场景切换 + 渲染猫图散步 + 卧室爬床睡觉（纯逻辑，两版共用）
# =============================================================

SCENES = ("hall", "bedroom", "kitchen", "yard", "annex")
SCENE_NAMES = {"hall": 'Hall', "bedroom": 'Bedroom', "kitchen": 'Kitchen',
               "yard": 'Courtyard', "annex": 'Expanded room'}
SCENE_FILES = {"hall": "hall.jpg", "bedroom": "bedroom.jpg",
               "kitchen": "kitchen.jpg", "yard": "yard.jpg",
               "annex": "bedroom.jpg"}
# 散步场景的地面线（猫脚贴的 y）；卧室/拓展用床位，不散步
SCENE_GROUND = {"hall": 570, "kitchen": 520, "yard": 560}
# 顶部裁剪锚点：卧室图顶部有阁楼床，必须保留（top=0）
SCENE_CROP_TOP = {"bedroom": 0.0, "annex": 0.0, "hall": 0.5,
                  "kitchen": 0.5, "yard": 0.5}

# 顶部导航按钮命中区（与渲染一致），窗口 760x640
# 放在标题栏下方第二行，避开标题栏的「回大厅」按钮与文字
# 5 个按钮缩在左半边(x=12~508)，避开右上角「本地/AI」按钮(528~746)
SCENE_NAV_RECTS = tuple(
    {"id": sid, "x0": 12 + i * 100, "y0": 8, "x1": 12 + i * 100 + 94, "y1": 38}
    for i, sid in enumerate(SCENES))

# 精确定位（基于裁剪后 760x640 窗口网格实测）
# 卧室 7 张真实床面中心
BEDROOM_BEDS = (
    (510, 112),  # 顶层阁楼长床（下移避开导航条）
    (300, 145),  # 上层左床
    (530, 148),  # 上层右床
    (300, 285),  # 中层左床
    (580, 292),  # 中层右大床
    (340, 395),  # 中下圆床
    (600, 445),  # 右下大床
)
ANNEX_BEDS = BEDROOM_BEDS + ((260, 560),)  # 7 张床 + 球池休息位 = 8
# 大厅椅子（猫可坐）：椅子面中心，猫屁股落点
HALL_CHAIRS = (
    (410, 345), (480, 335), (535, 345), (595, 345),  # 红/橙椅
    (125, 340), (195, 340),                           # 前台黑椅
)
# 楼梯路径（猫上高处床必须沿楼梯走，不能飞）
STAIRS_LEFT = ((110, 560), (110, 470), (110, 380), (110, 300))   # 左侧直梯
STAIRS_SPIRAL = ((380, 560), (400, 470), (430, 380), (450, 300),
                 (430, 240))                                       # 中间螺旋梯


def scene_bg_candidates(scene, base_dir=None):
    """背景图候选路径（外部优先，便于换图）。"""
    fname = SCENE_FILES.get(scene, "")
    if not fname:
        return []
    dirs = []
    if base_dir:
        dirs.append(os.path.join(base_dir, "assets", "scenes"))
    try:
        dirs.append(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "assets", "scenes"))
    except Exception:
        pass
    dirs.append(os.path.join(getattr(sys, "_MEIPASS", ""), "assets", "scenes"))
    return [os.path.join(d, fname) for d in dirs if d]


def scene_nav_hit(x, y):
    """点顶部导航命中哪个场景。"""
    for r in SCENE_NAV_RECTS:
        if r["x0"] <= x <= r["x1"] and r["y0"] <= y <= r["y1"]:
            return r["id"]
    return None


# =============================================================
#  v2.8.5：全局场景分配——每只人格只属于一个场景，杜绝分身
# =============================================================

# 每个场景的居民配额（合计 17，含小晴）
SCENE_QUOTA = {"hall": 6, "bedroom": 4, "kitchen": 2,
               "yard": 3, "annex": 2}


# =============================================================
#  v2.9.0：人格喜欢去的地方（场景偏好，两版共用）
# =============================================================

# 每种人格偏好的场景（社交型→大厅、安静型→卧室、生活型→厨房、思考型→院子、工作型→拓展）
MODE_FAVOR_SCENE = {
    "chat": "hall", "social": "hall", "group": "hall", "power": "hall",
    "sleep": "bedroom", "nostalgia": "bedroom", "counsel": "bedroom",
    "overlap": "bedroom",
    "kitchen": "kitchen", "local": "kitchen", "rant": "kitchen",
    "study": "yard", "search": "yard", "writing": "yard",
    "code": "annex", "translate": "annex",
    "weather": "yard",          # 小晴爱去院子看天
}


def mode_favorite(mode):
    """人格喜欢去的场景；未登记返回 None。"""
    return MODE_FAVOR_SCENE.get(str(mode or ""))


def scene_favor_stats(agents_by_scene):
    """统计各场景里「在自己喜欢的地方」的人格数。"""
    out = {}
    for sc in SCENES:
        ags = (agents_by_scene or {}).get(sc, []) or []
        happy = sum(1 for a in ags if mode_favorite(a.get("mode")) == sc)
        out[sc] = {"total": len(ags), "happy": happy}
    return out


def scene_assignment_by_favor(residents):
    """按偏好分配（人格优先去喜欢的场景），容量满了才去别处。

    返回 {scene: [resident,...]}，每只唯一。
    """
    out = {s: [] for s in SCENES}
    leftover = []
    for r in residents or []:
        fav = mode_favorite(r.get("mode"))
        if fav and len(out[fav]) < SCENE_QUOTA.get(fav, 0):
            out[fav].append(r)
        else:
            leftover.append(r)
    # 填满剩余容量（随机）
    try:
        leftover = random.sample(leftover, len(leftover))
    except Exception:
        pass
    for sc in SCENES:
        while len(out[sc]) < SCENE_QUOTA.get(sc, 0) and leftover:
            out[sc].append(leftover.pop(0))
    return out


def scene_favor_check():
    res = otherworld_residents()
    asg = scene_assignment_by_favor(res)
    names = [x["name"] for sc in SCENES for x in asg[sc]]
    assert len(names) == len(set(names)) == len(res)
    # 至少 12/16 在自己喜欢的场景（配额限制下尽量满足）
    happy = sum(1 for sc in SCENES for r in asg[sc]
                if mode_favorite(r["mode"]) == sc)
    assert happy >= 12, happy
    return True


def scene_assignment(residents):
    """把全体人格唯一分配到 5 个场景：{scene: [resident, ...]}。

    用稳定排序（按 mode 名）保证每次分配一致；每只只出现在一个场景。
    """
    # v2.9.0：人格优先去喜欢的场景（配额内），其余随机补位
    return scene_assignment_by_favor(residents)


def scene_agents_all(residents, rng=None):
    """用同一次全局分配构造所有场景 agent，保证人格不重复。

    返回 {scene: [agent, ...]}；平台层初始化必须用这个，而不是逐场景调 scene_agents。
    """
    r = rng or random
    asg = scene_assignment(residents)
    out = {}
    for sc in SCENES:
        # 用 scene_agents 的场景内部布局逻辑，但喂给它已分配好的子集
        out[sc] = scene_agents(asg[sc], sc, rng=r, preassigned=True)
    return out


def scene_roam_swap(agents_by_scene, rng=None, count=1):
    """随机漫游：在两个场景间交换人格身份，让它们移动但永不重复。

    交换 mode/name/rgb（位置/床/椅子留在原场景），相当于人格"走"到对方场景。
    返回交换次数。
    """
    r = rng or random
    done = 0
    for _ in range(max(0, int(count))):
        # 挑两个都有猫的场景
        pairs = [s for s in SCENES if (agents_by_scene or {}).get(s)]
        if len(pairs) < 2:
            break
        a, b = r.sample(pairs, 2)
        aa, bb = agents_by_scene[a], agents_by_scene[b]
        # 优先挑"想去对方场景"的人格（偏好驱动漫游）
        ia_opts = [i for i, x in enumerate(aa) if mode_favorite(x.get("mode")) == b]
        ib_opts = [i for i, x in enumerate(bb) if mode_favorite(x.get("mode")) == a]
        ia = r.choice(ia_opts) if ia_opts else r.randrange(len(aa))
        ib = r.choice(ib_opts) if ib_opts else r.randrange(len(bb))
        for key in ("mode", "name", "rgb"):
            aa[ia][key], bb[ib][key] = bb[ib][key], aa[ia][key]
        done += 1
    return done


def scene_roam_check():
    res = otherworld_residents()
    # 必须用同一次全局分配构造所有场景（否则各自洗牌会重复）
    asg = scene_assignment(res)
    by = {}
    for sc in SCENES:
        ags = []
        for i, x in enumerate(asg[sc]):
            ag = {"mode": x.get("mode", ""), "name": x.get("name", ""),
                  "rgb": x.get("rgb", (200, 200, 200)),
                  "x": 100 + i * 60, "y": 500, "sleep": 0}
            ags.append(ag)
        by[sc] = ags
    def names():
        return [a["name"] for sc in SCENES for a in by[sc]]
    assert len(names()) == len(set(names())) == len(res)
    for _ in range(20):
        scene_roam_swap(by, rng=random.Random(_))
        assert len(names()) == len(set(names())) == len(res), 'Roaming reveals duplicate personality'
    return True


def scene_assignment_check():
    res = otherworld_residents()
    asg = scene_assignment(res)
    seen = []
    for sc in SCENES:
        seen += [x["name"] for x in asg[sc]]
    assert len(seen) == len(set(seen)) == len(res), 'Persona appears in multiple scenes.'
    assert set(seen) == set(x["name"] for x in res), 'Persona has no assignment'
    return True


def scene_agents(residents, scene="hall", rng=None, preassigned=False):
    """初始化场景 agent：槽位唯一分配，绝不出现相同团子在同一位置。

    hall: 前 6 只坐椅子（唯一椅位），其余地面散步（唯一槽位）
    bedroom/annex: 每只分配唯一床位/微偏移（同床也错开）
    """
    r = rng or random
    out = []
    # v2.8.5：全局分配——本场景只取分给自己的人格（杜绝分身）
    # v2.8.6：preassigned=True 时调用方已用同一次分配，跳过避免二次拆分
    if not preassigned:
        residents = scene_assignment(residents).get(scene, [])
    n = len(residents)
    for i, res in enumerate(residents or []):
        a = {
            "mode": res.get("mode", ""), "name": res.get("name", ""),
            "rgb": res.get("rgb", (230, 230, 230)),
            "facing": 1, "step": 0, "phase": r.randint(0, 20),
            "speed": r.uniform(0.6, 1.1),
            "sleep": 0, "sleep_phase": r.randint(0, 20),
            "on_chair": 0, "path": [], "path_i": 0,
        }
        if scene == "hall":
            if i < len(HALL_CHAIRS):
                # 坐椅子：屁股落在椅面中心
                cx, cy = HALL_CHAIRS[i]
                a["chair"] = (cx, cy)
                a["on_chair"] = 1
                a["x"], a["y"] = cx, cy
                a["tx"], a["ty"] = cx, cy
            else:
                # 地面散步：唯一槽位（沿 x 均匀 + 3 层地面带）
                gi = i - len(HALL_CHAIRS)
                gcount = max(1, n - len(HALL_CHAIRS))
                ground = SCENE_GROUND.get(scene, 570)
                lane = gi % 3
                a["y"] = ground + (lane - 1) * 30
                a["ty"] = a["y"]
                a["x"] = 60 + gi * (OW_W - 120) // max(1, gcount)
                a["tx"] = a["x"]
        elif scene in ("bedroom", "annex"):
            beds = ANNEX_BEDS if scene == "annex" else BEDROOM_BEDS
            bi = i % len(beds)
            bx, by = beds[bi]
            a["bed"] = (bx, by)
            a["x"] = a["bed"][0] + r.randint(-8, 8)
            a["y"] = a["bed"][1] + r.randint(-6, 6)
            # 高处床（y<200）必须走楼梯：地面 → 螺旋梯 → 床
            if by < 170:
                a["path"] = [(380, 560), (400, 470), (430, 380),
                             (450, 300), (430, 240), a["bed"]]
                a["path_i"] = 0
                a["x"], a["y"] = (400, 470)   # 从楼梯中段出发（可见在爬）
                a["path_i"] = 2
            elif by < 320:
                # 中层床：走左侧直梯
                a["path"] = [(110, 560), (110, 470), (110, 380),
                             (110, 300), a["bed"]]
                a["path_i"] = 0
                a["x"], a["y"] = (110, 450)   # 从直梯中段出发
                a["path_i"] = 2
        else:
            # 厨房/院子：地面散步，唯一槽位
            ground = SCENE_GROUND.get(scene, 560)
            lane = i % 3
            a["y"] = ground + (lane - 1) * 30
            a["ty"] = a["y"]
            a["x"] = 60 + i * (OW_W - 120) // max(1, n)
            a["tx"] = a["x"]
        out.append(a)
    return out


def scene_step(agents, scene="hall", tick=0, rng=None):
    """推进一帧：坐椅子 / 沿楼梯爬床 / 地面散步。"""
    r = rng or random
    for a in agents or []:
        if a.get("on_chair"):
            # 坐椅子：不动，轻微呼吸
            a["bob"] = abs(((tick // 3 + a.get("phase", 0)) % 8) - 4) * 0.12
            continue
        if a.get("path"):
            # 沿路径逐点走（楼梯不能飞）
            pi = a.get("path_i", 0)
            path = a["path"]
            if pi < len(path):
                tx, ty = path[pi]
                dx, dy = tx - a["x"], ty - a["y"]
                d = (dx * dx + dy * dy) ** 0.5
                if d < 5:
                    a["path_i"] = pi + 1
                else:
                    sp = 8.0 * a.get("speed", 1.0)
                    a["x"] += dx / d * sp
                    a["y"] += dy / d * sp
                    a["facing"] = 1 if dx >= 0 else -1
                    a["step"] += 1
                    a["bob"] = abs(((tick + a.get("phase", 0)) % 8) - 4) * 0.4 - 0.8
            else:
                a["sleep"] = 1
                a["sleep_phase"] = tick
            continue
        if scene in ("bedroom", "annex"):
            # 低处床：直接走过去（地面层，不飞）
            bx, by = a.get("bed", (OW_W // 2, OW_H // 2))
            dx, dy = bx - a["x"], by - a["y"]
            d = (dx * dx + dy * dy) ** 0.5
            if d > 6:
                sp = 3.5 * a.get("speed", 1.0)
                a["x"] += dx / d * sp
                a["y"] += dy / d * sp
                a["facing"] = 1 if dx >= 0 else -1
                a["step"] += 1
            else:
                a["sleep"] = 1
                a["sleep_phase"] = tick
            continue
        # 地面散步：朝目标走
        dx, dy = a["tx"] - a["x"], a["ty"] - a["y"]
        d = (dx * dx + dy * dy) ** 0.5
        if d < 8:
            a["tx"] = r.randint(60, OW_W - 60)
            a["ty"] = a["y"] + r.randint(-3, 3)
        else:
            sp = 0.9 * a.get("speed", 1.0)
            a["x"] += dx / d * sp
            a["y"] += max(-0.5, min(0.5, dy / d * sp))
            if abs(dx) > 2:
                a["facing"] = 1 if dx > 0 else -1
            a["step"] += 1
        a["bob"] = abs(((tick + a.get("phase", 0)) % 8) - 4) * 0.5 - 1.0
    # 地面散步避让（坐椅子/爬楼梯/睡觉的不参与）
    if scene not in ("bedroom", "annex"):
        walkers = [x for x in agents if not x.get("sleep") and not x.get("on_chair")]
        for i, a in enumerate(walkers):
            for b in walkers[i + 1:]:
                if abs(a["y"] - b["y"]) > 40:
                    continue
                dx = b["x"] - a["x"]
                if abs(dx) < 58 and abs(dx) > 0.1:
                    push = (58 - abs(dx)) / 2.0
                    sgn = 1 if dx > 0 else -1
                    a["x"] = max(30, min(OW_W - 30, a["x"] - sgn * push))
                    b["x"] = max(30, min(OW_W - 30, b["x"] + sgn * push))


def scene_walk_bob(agent, tick=0):
    """散步动画的垂直偏移（像素）：四足交替的轻微上下浮动。"""
    if agent.get("sleep"):
        # 睡觉：呼吸起伏，幅度更小更慢
        return abs(((tick // 3 + agent.get("sleep_phase", 0)) % 8) - 4) * 0.18
    return agent.get("bob", 0.0)


def scene_check():
    for s in SCENES:
        assert s in SCENE_NAMES and s in SCENE_FILES
    assert scene_nav_hit(100, 22) == "hall"
    assert scene_nav_hit(12 + 4 * 100 + 50, 22) == "annex"
    assert scene_nav_hit(630, 22) is None  # 本地/AI 区不是场景按钮
    assert scene_nav_hit(5, 400) is None
    # 大厅：前 6 只坐椅子，位置唯一
    res = otherworld_residents()
    hall = scene_agents(res, "hall", rng=random.Random(2))
    assert sum(1 for a in hall if a.get("on_chair")) == min(6, len(res))
    chair_pos = [a["chair"] for a in hall if a.get("on_chair")]
    assert len(chair_pos) == len(set(chair_pos))
    # 地面散步猫槽位唯一
    walk = [a for a in hall if not a.get("on_chair")]
    assert len(set((a["x"], a["y"]) for a in walk)) == len(walk)
    # 卧室：床位唯一，高处床有楼梯路径
    beds = scene_agents(res, "bedroom", rng=random.Random(1))
    assert len(beds) == SCENE_QUOTA["bedroom"]
    assert len(set(a["bed"] for a in beds)) == len(beds)
    high = [a for a in beds if a.get("path")]
    assert high and all(a["path"][0] in (STAIRS_LEFT[0], STAIRS_SPIRAL[0])
                        for a in high)
    # 推进后睡觉
    for _ in range(150):
        scene_step(beds, "bedroom", tick=_, rng=random.Random(_))
    assert all(a.get("sleep") for a in beds)
    # 拓展房间 8 床
    an = scene_agents(res, "annex", rng=random.Random(3))
    assert len(an) == SCENE_QUOTA["annex"] and len(set(a["bed"] for a in an)) == len(an)
    return True


def _scene_tint_img(base_img, rgb):
    """按人格气泡色给真实猫图染色（复用 v1.20.9 口吻）。"""
    tint = persona_bubble_tint(rgb)
    rlut = [min(255, int(v * tint[0])) for v in range(256)]
    glut = [min(255, int(v * tint[1])) for v in range(256)]
    blut = [min(255, int(v * tint[2])) for v in range(256)]
    r, g, b, a = base_img.split()
    return Image.merge("RGBA", (r.point(rlut), g.point(glut), b.point(blut), a))


def compose_scene(bg_img, cat_img, agents, scene="hall", tick=0,
                  interactions=None, names=True, ai_mode=False):
    """合成四场景画面：背景图 + 染色真实猫图散步/睡觉。

    bg_img: 背景图（会被裁剪缩放到 OW_W×OW_H）
    cat_img: 原始猫图 RGBA（会被染色+缩放）
    返回 RGBA Image。
    """
    # 背景：cover 裁剪
    if bg_img is None:
        img = Image.new("RGBA", (OW_W, OW_H), (30, 32, 48, 255))
    else:
        bg = bg_img.convert("RGBA")
        bw, bh = bg.size
        scale = max(OW_W / bw, OW_H / bh)
        nw, nh = int(bw * scale), int(bh * scale)
        if (nw, nh) != (bw, bh):
            bg = bg.resize((nw, nh), Image.LANCZOS)
        left = (nw - OW_W) // 2
        anchor = SCENE_CROP_TOP.get(scene, 0.5)
        top = int((nh - OW_H) * anchor)
        img = bg.crop((left, top, left + OW_W, top + OW_H))
    d = ImageDraw.Draw(img)
    f_small = load_font(12)
    f_nav = load_font(13, bold=True)

    # 顶部半透明导航条 + 四个场景按钮
    d.rectangle([0, 0, OW_W, 44], fill=(20, 22, 34, 170))
    for r in SCENE_NAV_RECTS:
        active = r["id"] == scene
        d.rounded_rectangle(
            [r["x0"], r["y0"], r["x1"], r["y1"]], radius=8,
            fill=(240, 200, 120, 235) if active else (70, 72, 92, 220),
            outline=(255, 220, 150) if active else (130, 130, 160))
        d.text((r["x0"] + 10, r["y0"] + 6), SCENE_NAMES[r["id"]],
               font=f_nav, fill=(60, 40, 20) if active else (225, 225, 240))
    # 右上角模式按钮（与 OW_MODE_BTN 命中区一致）
    _bx0, _by0, _bx1, _by1 = OW_MODE_BTN
    _tag = 'AI Real-time · Tap for Local' if ai_mode else 'Local Chat · Tap for AI'
    d.rounded_rectangle([_bx0, _by0, _bx1, _by1], radius=10,
                        fill=(96, 86, 132) if ai_mode else (70, 92, 102),
                        outline=(150, 150, 190), width=1)
    _tw = text_width(d, _tag, f_small)
    d.text(((_bx0 + _bx1 - _tw) // 2, _by0 + 10), _tag,
           font=f_small, fill=(250, 250, 255))

    # 猫：染色 + 缩放 + 散步浮动
    if cat_img is not None:
        for a in agents or []:
            try:
                cat = _scene_tint_img(
                    cat_img.convert("RGBA"), a.get("rgb", (230, 230, 230)))
            except Exception:
                cat = None
            if cat is None:
                continue
            # 缩放到合适大小（睡觉时稍小）
            is_bed = scene in ("bedroom", "annex")
            size = 58 if (a.get("sleep") or is_bed) else (82 if a.get("on_chair") else 88)
            cat = cat.resize((size, size), Image.LANCZOS)
            if a.get("facing", 1) < 0:
                cat = cat.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            bob = scene_walk_bob(a, tick)
            cx, cy = int(a["x"]), int(a["y"] + bob)
            # 脚贴地：猫图底边落在 cy（地面线/床面），不是中心对齐
            px, py = cx - size // 2, cy - size
            # 落脚阴影（散步场景才画，睡觉时藏在床上）
            if not a.get("sleep"):
                sh = Image.new("RGBA", (size, 12), (0, 0, 0, 0))
                sd = ImageDraw.Draw(sh)
                sd.ellipse([6, 2, size - 6, 10], fill=(0, 0, 0, 90))
                img.alpha_composite(sh, (px, cy - 8))
            img.alpha_composite(cat, (px, py))
            if names:
                nw = text_width(d, a.get("name", ""), f_small)
                # 顶部猫标签画在脚下，避免压导航条
                lbl_y = (cy + 4) if cy < 150 else (cy - size - 14)
                # 标签底色用猫自己的颜色（加深），颜色相近也能靠底色+名字区分
                cr, cg, cb = a.get("rgb", (200, 200, 200))
                tag_bg = (int(cr * 0.55), int(cg * 0.55), int(cb * 0.55), 235)
                d.rounded_rectangle([cx - nw // 2 - 4, lbl_y - 2,
                                     cx + nw // 2 + 4, lbl_y + 12],
                                    radius=5, fill=tag_bg,
                                    outline=(255, 255, 255, 120))
                d.text((cx - nw // 2, lbl_y),
                       a.get("name", ""), font=f_small, fill=(255, 255, 255))
            if a.get("sleep"):
                zy = (cy - size - 8) if cy >= 150 else (cy + 18)
                d.text((cx + 10, zy), "Z z", font=f_small,
                       fill=(220, 220, 255))
    # 互动气泡（最新一条）
    if interactions:
        na, nb, line = interactions[-1]
        txt = '%s and %s: %s' % (na, nb, line)
        bw = text_width(d, txt, f_small) + 20
        bx = max(20, min(OW_W - bw - 20, OW_W // 2 - bw // 2))
        d.rounded_rectangle([bx, OW_H - 92, bx + bw, OW_H - 66], radius=8,
                            fill=(255, 250, 235, 235), outline=(220, 180, 120))
        d.text((bx + 10, OW_H - 89), txt, font=f_small, fill=(70, 54, 40))
    return img


def scene_check_render():
    """headless 渲染自检。"""
    try:
        bg = Image.new("RGB", (800, 600), (60, 70, 80))
        cat = Image.new("RGBA", (64, 64), (220, 200, 180, 255))
        res = otherworld_residents()[:4]
        for sc in SCENES:
            agents = scene_agents(res, sc, rng=random.Random(3))
            for t in range(1, 5):
                scene_step(agents, sc, tick=t, rng=random.Random(t))
            img = compose_scene(bg, cat, agents, sc, tick=4)
            assert img.size == (OW_W, OW_H)
        return True
    except Exception:
        return False


# =============================================================
#  v2.8.4：小窝缩略图——谁在哪（纯逻辑，两版共用）
# =============================================================

def scene_roster(agents_by_scene):
    """汇总各场景人格位置：{scene: [{name, pos, status, rgb}]}。

    agents_by_scene = {scene_id: [agent, ...]}
    status: 坐椅子 / 睡觉 / 爬楼梯 / 散步中
    """
    out = {}
    for sc in SCENES:
        rows = []
        for a in (agents_by_scene or {}).get(sc, []) or []:
            if a.get("on_chair"):
                status = 'Sitting on a chair'
            elif a.get("sleep"):
                status = 'Sleeping on the bed' if sc in ("bedroom", "annex") else 'Resting'
            elif a.get("path"):
                status = 'Climbing stairs'
            else:
                status = 'Walking'
            x, y = int(a.get("x", 0)), int(a.get("y", 0))
            if sc in ("bedroom", "annex") and a.get("bed"):
                pos = 'Bed location (%d,%d)' % a["bed"]
            elif a.get("on_chair"):
                pos = 'Chair (%d,%d)' % (x, y)
            else:
                pos = 'Ground (%d,%d)' % (x, y)
            rows.append({"name": a.get("name", "?"), "pos": pos,
                         "status": status, "rgb": a.get("rgb", (200, 200, 200)),
                         "x": x, "y": y})
        out[sc] = rows
    return out


def scene_roster_text(roster):
    """把 roster 变成可读文本（Win 文本窗 / Mac 清单共用）。"""
    lines = []
    for sc in SCENES:
        rows = roster.get(sc, [])
        lines.append('[%s] %d' % (SCENE_NAMES[sc], len(rows)))
        for r in rows:
            lines.append("  · %s：%s（%s）" % (
                r["name"], r["status"], r["pos"]))
    return "\n".join(lines)


def draw_scene_minimap(agents_by_scene, current=None, width=340):
    """画小窝缩略图：5 个场景小格，每格用彩色圆点标人格位置。

    返回 RGBA Image，尺寸 (width, ~width*0.72)。
    """
    h = int(width * 0.74)
    img = Image.new("RGBA", (width, h), (28, 30, 44, 255))
    d = ImageDraw.Draw(img)
    f_title = load_font(13, bold=True)
    f_small = load_font(10)
    d.text((8, 6), "Little nest map · Who's where", font=f_title, fill=(255, 226, 168))
    cell_w = (width - 24) // 3
    cell_h = (h - 44) // 2
    for i, sc in enumerate(SCENES):
        col, row = i % 3, i // 3
        x0 = 8 + col * cell_w
        y0 = 30 + row * cell_h
        active = sc == current
        d.rounded_rectangle([x0, y0, x0 + cell_w - 6, y0 + cell_h - 6],
                            radius=6,
                            fill=(52, 54, 74, 255) if active else (38, 40, 58, 255),
                            outline=(240, 200, 120) if active else (90, 92, 120))
        d.text((x0 + 6, y0 + 3), SCENE_NAMES[sc], font=f_small,
               fill=(255, 226, 168) if active else (200, 200, 220))
        # 场景内缩略坐标 → 小格
        pad, inner_w = 6, cell_w - 18
        inner_h = cell_h - 26
        for a in (agents_by_scene or {}).get(sc, []) or []:
            px = x0 + pad + int(a.get("x", 0)) / OW_W * inner_w
            py = y0 + 18 + int(a.get("y", 0)) / OW_H * inner_h
            rgb = a.get("rgb", (200, 200, 200))
            r = 3 if not a.get("sleep") else 2
            d.ellipse([px - r, py - r, px + r, py + r], fill=rgb)
    return img


def scene_map_check():
    res = otherworld_residents()
    by = {sc: scene_agents(res, sc, rng=random.Random(1)) for sc in SCENES}
    roster = scene_roster(by)
    assert sum(len(v) for v in roster.values()) > 0
    assert 'Sitting on a chair' in scene_roster_text(roster)
    img = draw_scene_minimap(by, current="hall")
    assert img.size[0] == 340 and img.size[1] > 200
    # 缩略图里每个场景的位置点都在格内（坐标有效）
    for sc in SCENES:
        for a in by[sc]:
            assert 0 <= a["x"] <= OW_W and 0 <= a["y"] <= OW_H
    return True


# =============================================================
#  v2.7.1：PANTONE 荧光专色图鉴（16 支 + v2.7.11 网上霓虹 10 支 + v2.7.13 补色 10 支 = 36 支，稀有）
# =============================================================

FLUORO_SKINS = (
    'Fluorescent Sky Blue', 'Fluorescent Green', 'Fluorescent Yellow', 'Fluorescent Orange', 'Fluorescent Red', 'Fluorescent Pink',
    'Fluorescent Magenta', 'Fluorescent Cyan', 'Fluorescent Lemon Yellow', 'Fluorescent Tangerine', 'Fluorescent Orange Red',
    'Fluorescent Vermilion', 'Fluorescent Rose Pink', 'Fluorescent Violet', 'Fluorescent Blue Violet', 'Fluorescent Blue',
    'Neon Green', 'Neon Pink', 'Neon Blue', 'Neon Yellow', 'Electric Purple',
    'Electric Blue', 'Fluorescent Blue Cyan', 'Chartreuse', 'Neon Rose', 'Laser Lemon',
    'Neon Orange', 'Neon Red', 'Spring Green', 'Neon Mint', 'Neon Coral',
    'Safety Orange', 'Purple Lightning', 'Electric Indigo', 'Hot Pink', 'Shocking Pink',
)

_FLUORO_LORE = {
    'Fluorescent Sky Blue': 'The brightest signboard at the nightclub entrance is noisy during the day and quiet at night.',
    'Fluorescent Green': 'A bit of green stolen from the safety exit sign, shining a bit unreasonable.',
    'Fluorescent Yellow': 'The benchmark color of the fluorescent world; grabs all attention the moment it appears.',
    'Fluorescent Orange': 'Like a reflective vest on an evening construction site, warm to the touch.',
    'Fluorescent Red': "High-saturation pink; feels like it's been lit by neon.",
    'Fluorescent Pink': 'The Barbie wardrobe has come to life; pink with an aggressive edge.',
    'Fluorescent Magenta': 'The most temperamental ink for a printing press; only special color and ink can tame it.',
    'Fluorescent Cyan': 'Pool water light: PANTONE 808 is actually a fresh cyan, not green.',
    'Fluorescent Lemon Yellow': 'The quintessential lemon spirit; yellow enough to make you squint.',
    'Fluorescent Tangerine': 'A regular at the convenience store sign, visible from across the street.',
    'Fluorescent Orange Red': 'The most intense second of sunset, paused by a button press.',
    'Fluorescent Vermilion': 'The most bold swatch on the lipstick tester card.',
    'Fluorescent Rose Pink': 'Rose red with extra voltage; sweet but spiky.',
    'Fluorescent Violet': 'The purple that screams only under UV light.',
    'Fluorescent Blue Violet': 'Blue turning purple, purple turning bright — an evolution of blue-purple 814 C.',
    'Fluorescent Blue': 'Twist noon sky to brightest, blue like a whole block of powered-on acrylic.',
    # ——v2.7.11：网上霓虹色卡精选 10 支（RGB 原值取自公开霓虹色表）——
    'Neon Green': 'Green jumping out from neon tubes at the street corner at midnight, blinking at you across two streets.',
    'Neon Pink': 'The most flashy neon sign on the whole street, pink enough to be sweet and bright enough to hurt eyes.',
    'Neon Blue': 'Twist all neon signs in the night sky into one big blue; passersby will look up.',
    'Neon Yellow': 'Eye-searing yellow like a warning light, mixed with a spoonful of electricity.',
    'Electric Purple': 'That flash of purple between lightning and fire, like bending a lightning bolt and plugging it into the night sky.',
    'Electric Blue': 'Light-blue powered on, shining like a pop-up window just popped out from the screen.',
    'Fluorescent Blue Cyan': 'Squeeze out cyan-blue from highlighter, impossible to look away when marking key points.',
    'Chartreuse': 'The green glow by the gin glass; sour yet wild.',
    'Neon Rose': 'Soak roses in neon oil, red enough to be hot and bright enough to be bold.',
    'Laser Lemon': 'That tiny lemon marked by a laser pointer; sharp and bright yellow.',
    # ——v2.7.13：原「蜜柑」换成霓虹橙，再补霓虹红等 9 支网页霓虹色——
    'Neon Orange': 'Twist dusk streetlights to maximum, orange like a newly powered-on signboard.',
    'Neon Red': 'The red flash of the fire truck lights over the rainy night, shining fast enough to make your heart beat half a beat quicker.',
    'Spring Green': 'The tender sprout bitten into in spring; green and crisp.',
    'Neon Mint': 'Look at neon while holding a mint candy; coolness with a bit of glowing sweetness.',
    'Neon Coral': 'Undersea coral lit by light strips; pink with a tough spirit.',
    'Safety Orange': 'The most striking orange by the running track, specifically for curing daydreaming.',
    'Purple Lightning': 'A purple bolt from the thunderclouds; bright with lingering afterimages.',
    'Electric Indigo': 'Indigo so deep it glows, like an ink bottle electrified at night.',
    'Hot Pink': 'The pink on the busy arcade hall sign, dazzling from far away.',
    'Shocking Pink': 'Pink that makes people squint when switched on, sweet enough to be scary.',
}


def fluoro_lore(name):
    """荧光专色的设定文案。"""
    return _FLUORO_LORE.get(name, 'A highlight color powered by the sun.')


def skin_render_lab(mult):
    """皮肤倍率按真实渲染规则（逐通道 min(255, int(v*m))）换算成 CIELAB。

    v2.7.14：旧版只对未截断的倍率做 HSV 比较，会漏掉高倍率被 255 截断后
    「荧光黄 / 荧光橘黄」这类渲染出来几乎一模一样的撞色。
    """
    import math as _m
    base = (161, 157, 144)
    def _lin(u):
        u = u / 255.0
        return u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4
    r, g, b = [_lin(min(255, int(v * m))) for v, m in zip(base, mult)]
    X = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    Y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    Z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    def _f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = _f(X), _f(Y), _f(Z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def skin_ciede2000(lab1, lab2):
    """CIEDE2000 感知色差，比 ΔE76 更接近人眼在小色块上的分辨感受。"""
    import math as _m
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1 = _m.hypot(a1, b1)
    C2 = _m.hypot(a2, b2)
    avg_C = (C1 + C2) / 2.0
    G = 0.5 * (1 - _m.sqrt(avg_C ** 7 / (avg_C ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = _m.hypot(a1p, b1), _m.hypot(a2p, b2)

    def _hue(a, b):
        return _m.degrees(_m.atan2(b, a)) % 360 if (a or b) else 0.0

    h1p, h2p = _hue(a1p, b1), _hue(a2p, b2)
    dLp, dCp = L2 - L1, C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dHp = 2 * _m.sqrt(C1p * C2p) * _m.sin(_m.radians(dhp / 2))
    avg_L = (L1 + L2) / 2.0
    avg_Cp = (C1p + C2p) / 2.0
    if C1p * C2p == 0:
        avg_hp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        avg_hp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        avg_hp = (h1p + h2p + 360) / 2
    else:
        avg_hp = (h1p + h2p - 360) / 2
    T = (1 - 0.17 * _m.cos(_m.radians(avg_hp - 30))
         + 0.24 * _m.cos(_m.radians(2 * avg_hp))
         + 0.32 * _m.cos(_m.radians(3 * avg_hp + 6))
         - 0.20 * _m.cos(_m.radians(4 * avg_hp - 63)))
    dtheta = 30 * _m.exp(-((avg_hp - 275) / 25) ** 2)
    R_C = 2 * _m.sqrt(avg_Cp ** 7 / (avg_Cp ** 7 + 25 ** 7))
    S_L = 1 + (0.015 * (avg_L - 50) ** 2) / _m.sqrt(20 + (avg_L - 50) ** 2)
    S_C = 1 + 0.045 * avg_Cp
    S_H = 1 + 0.015 * avg_Cp * T
    R_T = -_m.sin(_m.radians(2 * dtheta)) * R_C
    return _m.sqrt((dLp / S_L) ** 2 + (dCp / S_C) ** 2
                   + (dHp / S_H) ** 2 + R_T * (dCp / S_C) * (dHp / S_H))


def fluoro_check(skin_table):
    """自检：36 支荧光/霓虹都在皮肤表里，按真实渲染色 ΔE76 ≥ 10 且 CIEDE2000 ≥ 6.2。

    v2.7.17：按真实渲染色做全表感知去重后提高阈值——荧光/霓虹 ΔE76 ≥ 10 /
    CIEDE2000 ≥ 6.2，全表任意两款 ΔE76 ≥ 8 / CIEDE2000 ≥ 5.5。
    """
    import math as _m
    missing = [n for n in FLUORO_SKINS if n not in skin_table]
    assert not missing, missing
    labs = {n: skin_render_lab(skin_table[n]) for n in FLUORO_SKINS}
    for i, a in enumerate(FLUORO_SKINS):
        for b in FLUORO_SKINS[i + 1:]:
            assert _m.dist(labs[a], labs[b]) >= 10.0, (a, b)
            assert skin_ciede2000(labs[a], labs[b]) >= 6.2, (a, b)
    if len(skin_table) >= 100:
        all_labs = {n: skin_render_lab(m) for n, m in skin_table.items()}
        names = list(all_labs)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                assert _m.dist(all_labs[a], all_labs[b]) >= 8.0, (a, b)
                assert skin_ciede2000(all_labs[a], all_labs[b]) >= 5.5, (a, b)
    return True


# =============================================================
#  v2.7.5：一键更新（UI 下载计划 + 下载器，纯标准库）
# =============================================================

def update_platform():
    """当前运行平台对应要下载的资产类型。"""
    if sys.platform == "darwin":
        try:
            import platform as _p
            return "arm64" if _p.machine() == "arm64" else "x64"
        except Exception:
            return "arm64"
    return "msi"


def update_plan(current, release, platform=None):
    """根据检查结果生成下载计划（纯逻辑，无网络、无副作用，可 selftest）。

    current:  本地版本字符串（如 "2.7.4"）
    release:  fetch_latest_release 的返回值（需带 assets 字段）
    platform: arm64/x64/msi/green，缺省自动检测

    返回 dict：
        {"newer": bool, "version": str, "asset": dict|None,
         "reason": str, "size": int, "digest": str, "url": str}
    """
    platform = platform or update_platform()
    if not release or not release.get("ok"):
        return {"newer": False, "version": "", "asset": None,
                "reason": 'Query failed', "size": 0, "digest": "", "url": ""}
    ver = (release.get("version") or "").lstrip("v")
    if not is_newer(ver, current):
        return {"newer": False, "version": ver, "asset": None,
                "reason": 'Already up to date', "size": 0, "digest": "", "url": ""}
    pats = {"arm64": "macOS-arm64.dmg", "x64": "macOS-x64.dmg",
            "msi": "-Setup-%s.msi" % ver, "green": "-green.zip"}
    key = pats.get(platform, "")
    chosen = None
    for a in release.get("assets") or []:
        if key and key in (a.get("name") or ""):
            chosen = a
            break
    if chosen is None and platform in ("arm64", "x64"):
        for a in release.get("assets") or []:
            if "macOS-arm64.dmg" in (a.get("name") or ""):
                chosen = a
                break
    if chosen is None:
        return {"newer": True, "version": ver, "asset": None,
                "reason": 'No matching %s installer found' % platform,
                "size": 0, "digest": "", "url": ""}
    return {"newer": True, "version": ver, "asset": chosen,
            "reason": 'New version discovered', "size": int(chosen.get("size") or 0),
            "digest": (chosen.get("digest") or "").replace("sha256:", ""),
            "url": chosen.get("url") or ""}


def download_asset(asset, outdir, digest="", progress=None, retries=3, timeout=90):
    """下载资产到 outdir，支持断点续传与 sha256 校验。

    progress: 可选回调 progress(done_bytes, total_bytes)；在下载线程里调用，
              调用方只写共享状态、不碰 UI。
    返回 (path, error)：成功 error 为空；失败 path 可能为部分文件路径。
    """
    import hashlib
    import urllib.request

    try:
        os.makedirs(outdir, exist_ok=True)
    except Exception as e:
        return None, 'Failed to create download directory: %s' % e
    name = asset.get("name") or "update.bin"
    url = asset.get("url") or ""
    if not url:
        return None, 'Download URL is empty'
    path = os.path.join(outdir, name)
    total = int(asset.get("size") or 0)
    ctx = None
    try:
        ctx = _build_ssl_context()
    except Exception:
        ctx = None
    last = None
    for attempt in range(1, retries + 1):
        have = os.path.getsize(path) if os.path.exists(path) else 0
        if total and have >= total:
            break
        headers = {"User-Agent": "TuanziDeskPet/Update"}
        if have:
            headers["Range"] = "bytes=%d-" % have
        req = urllib.request.Request(url, headers=headers)
        try:
            if ctx is not None:
                resp = urllib.request.urlopen(req, timeout=timeout, context=ctx)
            else:
                resp = urllib.request.urlopen(req, timeout=timeout)
            with resp, open(path, "ab" if have else "wb") as f:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    have += len(chunk)
                    if progress:
                        try:
                            progress(have, total)
                        except Exception:
                            pass
        except Exception as e:
            last = e
            if attempt == retries:
                return path, 'Download interrupted: %s' % e
    got = os.path.getsize(path) if os.path.exists(path) else 0
    if total and got != total:
        return path, 'File size mismatch (%d/%d)' % (got, total)
    if digest:
        try:
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            if h.hexdigest() != digest:
                return path, 'Verification failed (sha256 mismatch)'
        except Exception as e:
            return path, 'Validation error: %s' % e
    return path, ""


def update_checks():
    """自检：更新计划逻辑（纯数据，不发网络）。"""
    release = {"ok": True, "version": "v9.9.9", "assets": [
        {"name": "TuanziPet-9.9.9-macOS-arm64.dmg", "size": 123,
         "digest": "sha256:abc", "url": "http://x/arm64.dmg"},
        {"name": "TuanziPet-9.9.9-macOS-x64.dmg", "size": 456,
         "digest": "", "url": "http://x/x64.dmg"},
        {"name": "TuanziDeskPet-Setup-9.9.9.msi", "size": 789,
         "digest": "", "url": "http://x/setup.msi"},
    ]}
    p = update_plan("2.7.4", release, "arm64")
    assert p["newer"] and p["version"] == "9.9.9" and p["size"] == 123, p
    assert p["digest"] == "abc" and "arm64" in p["asset"]["name"], p
    x = update_plan("9.9.9", release, "arm64")
    assert not x["newer"] and x["asset"] is None, x
    m = update_plan("2.7.4", release, "msi")
    assert m["newer"] and "Setup" in m["asset"]["name"], m
    bad = update_plan("2.7.4", {"ok": False, "error": "x"}, "arm64")
    assert not bad["newer"], bad
    return True


# =============================================================
#  v2.7.7 · 天气预报模式（weather）：第一个真实联网取数据的模式
#  数据源 Open-Meteo（免 key、无需定位权限），设置里固定一座城市；
#  只在问到天气时才由平台层注入 weather_context()。断网静默兜底。
# =============================================================

WEATHER_DEFAULT_CITY = 'Beijing'
WEATHER_GEO_API = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_FORECAST_API = "https://api.open-meteo.com/v1/forecast"
WEATHER_TIMEOUT = 8

# WMO weather interpretation codes -> 中文
_WEATHER_CODE_ZH = {
    0: 'Sunny', 1: 'Generally clear', 2: 'Partly cloudy', 3: 'Overcast',
    45: 'Foggy', 48: 'Rime frost',
    51: 'Drizzle', 53: 'Light Rain', 55: 'Moderate rain', 56: 'Freezing rain', 57: 'Freezing rain',
    61: 'Light Rain', 63: 'Moderate rain', 65: 'Heavy rain', 66: 'Freezing rain', 67: 'Freezing rain',
    71: 'Light snow', 73: 'Moderate snow', 75: 'Heavy snow', 77: 'Snow pellets',
    80: 'Showers', 81: 'heavy showers', 82: 'downpour',
    85: 'snow showers', 86: 'heavy snow showers',
    95: 'Thunderstorm', 96: 'thunderstorm with hail', 99: 'severe thunderstorm with hail',
}

_WEATHER_QUESTION_WORDS = (
    'weather', 'temperature', 'temperature', 'raining', 'rainfall', 'snowing', 'bring an umbrella', 'what to wear',
    'clothing', 'is it cold', 'is it hot', 'windy', 'what temperature', 'how many degrees', "forecast",
    "weather", 'air quality', 'humidity',
)


def is_weather_question(text):
    """是否是在问天气（大小写不敏感，命中任一关键词即 True）。"""
    t = (text or "").lower()
    return any(w in t for w in _WEATHER_QUESTION_WORDS)


def weather_code_zh(code):
    """WMO 天气代码 → 中文描述；未知回退「多变」。"""
    try:
        return _WEATHER_CODE_ZH.get(int(code), 'Versatile')
    except Exception:
        return 'Versatile'


def _weather_get_json(url, timeout=WEATHER_TIMEOUT):
    """GET JSON，复用项目 SSL 上下文，任何异常静默返回 None。"""
    import urllib.parse
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "TuanziDeskPet"})
    try:
        ctx = _build_ssl_context()
        if ctx is not None:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:
        return None


def fetch_weather(city=None, timeout=WEATHER_TIMEOUT):
    """查指定城市的实时天气（Open-Meteo，免 key）。

    返回 dict：
        成功 -> {"ok": True, "city": "北京", "temp": -5.9, "feels": -10.3,
                 "humidity": 52, "wind": 6.5, "code": 0, "desc": "晴"}
        失败 -> {"ok": False, "error": "..."}
    任何异常都吞掉并转成 ok=False —— 调用方不该因此崩。
    """
    import urllib.parse
    city = (city or WEATHER_DEFAULT_CITY).strip() or WEATHER_DEFAULT_CITY
    q = urllib.parse.urlencode({"name": city, "count": 1,
                                "language": "zh", "format": "json"})
    geo = _weather_get_json(WEATHER_GEO_API + "?" + q, timeout)
    results = (geo or {}).get("results") or []
    if not results:
        return {"ok": False, "error": 'City not found: %s' % city}
    loc = results[0]
    q2 = urllib.parse.urlencode({
        "latitude": loc["latitude"], "longitude": loc["longitude"],
        "current": ("temperature_2m,relative_humidity_2m,"
                    "apparent_temperature,weather_code,wind_speed_10m"),
        "timezone": "auto",
    })
    fc = _weather_get_json(WEATHER_FORECAST_API + "?" + q2, timeout)
    cur = (fc or {}).get("current")
    if not isinstance(cur, dict) or "temperature_2m" not in cur:
        return {"ok": False, "error": 'Weather data temporarily unavailable'}
    try:
        return {
            "ok": True,
            "city": loc.get("name", city),
            "temp": cur["temperature_2m"],
            "feels": cur.get("apparent_temperature"),
            "humidity": cur.get("relative_humidity_2m"),
            "wind": cur.get("wind_speed_10m"),
            "code": cur.get("weather_code"),
            "desc": weather_code_zh(cur.get("weather_code")),
        }
    except Exception as e:
        return {"ok": False, "error": 'Weather data parsing failed: %s' % e}


def weather_context(city=None, on_weather=None):
    """拼成注入聊天 system 的简短实时播报；查不到返回空串（不编数字）。

    v2.8.0：可通过 on_weather(w) 回调把本次天气交给渲染层（雨伞/雪帽道具）。
    """
    w = fetch_weather(city)
    if not w.get("ok"):
        return ""
    if on_weather:
        try:
            on_weather(w)
        except Exception:
            pass
    bits = ['[Real-time Weather] %s: %s, %s°C' % (w["city"], w["desc"], w["temp"])]
    if w.get("feels") is not None:
        bits.append('Body temperature %s°C' % w["feels"])
    if w.get("humidity") is not None:
        bits.append('Humidity %s%%' % w["humidity"])
    if w.get("wind") is not None:
        bits.append('Wind speed %s km/h' % w["wind"])
    return "，".join(bits) + "Please answer in Tuanzi's tone based on this, and give one clothing/umbrella suggestion."


def weather_checks():
    """天气模式纯逻辑自检（不发网络）。"""
    assert is_weather_question("How's the weather today?")
    assert is_weather_question('Should I bring an umbrella')
    assert is_weather_question('What to wear')
    assert is_weather_question("WHAT'S THE WEATHER")
    assert not is_weather_question('What should we eat today?')
    assert not is_weather_question("")
    assert weather_code_zh(0) == 'Sunny'
    assert weather_code_zh(61) == 'Light Rain'
    assert weather_code_zh(95) == 'Thunderstorm'
    assert weather_code_zh(999) == 'Versatile'
    assert weather_code_zh("bad") == 'Versatile'
    assert MODE_PERSONAS["weather"]["name"] == 'Small Sunshine'
    assert MODE_DISPLAY_NAMES["weather"] == 'Weather forecast'
    assert 'Small Sunshine' in NEW_MODE_SYSTEMS["weather"]
    assert WEATHER_DEFAULT_CITY and WEATHER_GEO_API.startswith("https://")
    assert WEATHER_FORECAST_API.startswith("https://")
    return True


# =============================================================
#  v2.8.0 · Grok 灵感六件套（纯逻辑，双端共用，0 网络）
#   1) 梦话 / 晨间说梦   2) 相遇纪念日手写卡片 + 纪念皮肤
#   3) 桌边小纸条       4) 跟着光标的眼神 / 头顶跳起来拍
#   5) 便当菜单         6) 天气小道具（伞 / 雪帽）
# =============================================================

# 夜间梦话：睡着时偶尔冒一句，不联网、不打扰
DREAM_LINES = (
    'So many dried fish in my dreams... piled into a big mountain',
    'Dreaming of rolling on the clouds, so soft',
    'Dreaming you took me to see the glowing sea...',
    "In my dreams I chased a flying yarn ball but didn't catch it",
    'Dreaming the table turned into a big lawn, running for a long time',
    'In a dream someone kept petting my head, purring and purring...',
    'Dreaming of a steaming bowl of sticky rice buns with white steam rising',
    'The dried fish in my dreams swim over to me~',
    'Dreaming of bright starry rain falling outside the window',
    'In my dreams I sat on a big cloud of cotton candy, zoning out',
)

# 晨间说梦：从昨天的互动里挑一句，醒来第一次点它时讲
MORNING_DREAM_BY = {
    "feeds": ('Dreamt you brought a whole plate of delicious food, I ate it mouth by mouth...',
              'Dreams are full of food scent, originally you fed me full yesterday~'),
    "pets": ('Dreamt someone patted my head many times, I slept soundly without knowing...',
             'In dreams my fur was brushed so shiny, did you brush it yesterday~?'),
    "clicks": ('In dreams you kept tapping me, so I kept jumping up and down, leaping very high!',
               'In dreams I turned into an elastic ball, bouncing all night~'),
    "focus_sessions": ('In dreams you sat quietly reading books, so I stayed beside you guarding...',
                       'In dreams we focused together, even in dreams it felt secure~'),
    "plays": ('In dreams we chased yarn balls together, you ran a little bit faster than me!',
              'In dreams you played with me many times, laughed awake~'),
    "water_cups": ('In dreams I kept gulping water, belly round and round~',
                   'In dreams many shiny cups lined up in a row~'),
    "chat_turns": ('In dreams I heard you speak many words, I put every sentence into my small pocket...',
                   'In dreams we chatted late into the night, voices warm~'),
}
MORNING_DREAM_FALLBACK = (
    'Dreaming the light outside slowly brightened, and then I saw you.',
    'My dreams are a bit fuzzy, but I remember feeling great when I woke up~',
    'I dreamed of curling into a ball in the sunlight and had a soft dream.',
)


def dream_line(rng=None):
    """取一句夜间梦话。"""
    import random as _r
    return _r.choice(DREAM_LINES)


def morning_dream_line(stats=None, rng=None):
    """按昨天的互动挑一句晨间说梦；stats 为互动计数 dict。"""
    import random as _r
    r = rng or _r
    st = stats or {}
    keys = [k for k in MORNING_DREAM_BY if int(st.get(k, 0) or 0) > 0]
    if keys:
        k = r.choice(keys)
        return r.choice(MORNING_DREAM_BY[k])
    return r.choice(MORNING_DREAM_FALLBACK)


# 相遇纪念日：第 7 / 30 / 100 / 365 天送手写小卡片 + 解锁纪念皮肤
ANNIVERSARY_SKINS = {
    7: 'First Meeting Pink',
    30: 'Full Moon Gold',
    100: 'Hundred Days Orange',
    365: 'Anniversary Star',
}
ANNIVERSARY_CARDS = {
    7: ('Day 7 Together',
        'Remember the first day we met? You gently tapped me once,\nand I decided to stay by your desk forever.\n—— Tuanzi, handwritten on Day 7'),
    30: ('Full moon commemoration · Day 30',
        "One month! I counted, you patted my head so many times,\nand fed me so many meals.\nLet's slowly grow old together~"),
    100: ('100-day commemoration · Day 100',
        "One hundred days meow! I packed every day's sun into my fur,\nso now it feels a bit warmer than before.\nThank you for always being here."),
    365: ('1st anniversary · Day 365',
        'A whole year! The light by the desk has changed many times,\nYou are sometimes busy, sometimes tired, but you always come back to look at me.\nThank you for your guidance next year too~'),
}


def anniversary_card(days):
    """返回 (标题, 卡片正文, 纪念皮肤名) 或 None。"""
    try:
        d = int(days)
    except Exception:
        return None
    if d not in ANNIVERSARY_CARDS:
        return None
    title, body = ANNIVERSARY_CARDS[d]
    return title, body, ANNIVERSARY_SKINS[d]


# 桌边小纸条：离开电脑一段时间回来时，桌角留一张
AWAY_NOTE_LINES = (
    "I chased the cursor for a while but didn't catch it...",
    'I counted the icons on my desk one by one, forgetting halfway through.',
    'Took a little nap secretly, dreaming of an entire plate of dried fish.',
    'Tried moving the light spot next to the window bar to the left, succeeded!',
    'Practiced stretching three times, each time rounder than the last.',
    'I stared at the screen for a while, thinking your desktop looks quite nice.',
    'Counted how many seconds you were gone... Counted and fell asleep.',
    'Groomed myself and also checked your corner for you.',
)


def away_note_line(elapsed=0, rng=None):
    """按离开时长生成一句小纸条内容。"""
    import random as _r
    r = rng or _r
    try:
        sec = int(elapsed or 0)
    except Exception:
        sec = 0
    if sec >= 1800:
        return "You've been gone for so long, I turned a nap into two naps, and when I woke up, you were still here waiting."
    return r.choice(AWAY_NOTE_LINES)


# 便当菜单：除小鱼干外再加三样，各有不同反应；最爱会原地转一圈
BENTO_FOODS = {
    'Dried Fish': {"gain": 8,  "line": 'Dried fish is so yummy~', "effect": "nom"},
    'Glutinous Rice Ball': {"gain": 12, "line": 'Soft sticky rice ball Tuanzi, stuck to little mustache~', "effect": "spin"},
    'Dried fish cracker': {"gain": 10, "line": 'Crunch crunch, fish crackers are crisp!', "effect": "crunch"},
    'Milk':   {"gain": 9,  "line": 'Gulp gulp, milk splashed a bit on white mustache~', "effect": "sparkle"},
}
BENTO_ORDER = ('Dried Fish', 'Glutinous Rice Ball', 'Dried fish cracker', 'Milk')
BENTO_FAVORITE = 'Glutinous Rice Ball'


def bento_info(name):
    """返回某样食物的 {gain, line, effect}；未知返回 None。"""
    d = BENTO_FOODS.get(name)
    return dict(d) if d else None


def bento_reaction(name, favorite=None):
    """返回 (气泡文案, 动画效果)；吃到最爱时原地转一圈。"""
    d = bento_info(name)
    if not d:
        return "", ""
    fav = favorite or BENTO_FAVORITE
    if name == fav:
        return 'Love " %s " the most! Spin around to show you~' % name, "spin"
    return d["line"], d["effect"]


# 光标眼神 / 头顶拍：与光标距离、头顶停留判定
def gaze_vector(mouse_x, mouse_y, cat_cx, cat_cy, radius=260.0):
    """返回 (-1..1, -1..1, 是否在注视范围)；供眼睛与身体微微歪斜。"""
    try:
        dx = float(mouse_x) - float(cat_cx)
        dy = float(mouse_y) - float(cat_cy)
    except Exception:
        return 0.0, 0.0, False
    dist = (dx * dx + dy * dy) ** 0.5
    if dist > radius or dist < 1.0:
        return 0.0, 0.0, False
    falloff = max(0.0, 1.0 - dist / radius)
    return (max(-1.0, min(1.0, dx / radius)) * (0.45 + 0.55 * falloff),
            max(-1.0, min(1.0, dy / radius)) * (0.45 + 0.55 * falloff),
            True)


def cursor_overhead(mouse_x, mouse_y, cat_cx, cat_top, sw, sh):
    """光标停在猫头顶附近（正上方 10~90px）才触发跳起拍。"""
    try:
        mx, my = float(mouse_x), float(mouse_y)
        cx, top = float(cat_cx), float(cat_top)
    except Exception:
        return False
    return (abs(mx - cx) <= max(28.0, sw * 0.42)
            and top - 90 <= my <= top + 6)


# 天气小道具：下雨撑伞，下雪戴帽
def weather_prop(desc="", code=None):
    """按天气描述或 WMO code 返回 'umbrella' / 'hat' / ''。"""
    s = str(desc or "")
    try:
        c = int(code) if code is not None else None
    except Exception:
        c = None
    if c is None:
        c = -1
    if ('Snow' in s or 'Hail' in s or 'Sant' in s
            or c in (71, 73, 75, 77, 85, 86, 96, 99)):
        return "hat"
    if ('Rain' in s or 'Drizzle' in s or 'Showers' in s or 'Thunder' in s
            or 51 <= c <= 67 or 80 <= c <= 82 or 95 <= c <= 99):
        return "umbrella"
    return ""


def weather_prop_label(prop):
    return {"umbrella": 'Little umbrella', "hat": 'Little yarn hat'}.get(prop, "")


def v280_checks():
    """v2.8.0 六件套纯逻辑自检。"""
    assert len(DREAM_LINES) >= 8 and len(AWAY_NOTE_LINES) >= 6
    assert "feeds" in MORNING_DREAM_BY and "pets" in MORNING_DREAM_BY
    import random as _rnd
    _rng = _rnd.Random(7)
    assert morning_dream_line({"pets": 5, "feeds": 0}, _rng) in MORNING_DREAM_BY["pets"]
    assert morning_dream_line({"feeds": 3, "pets": 0}, _rng) in MORNING_DREAM_BY["feeds"]
    assert morning_dream_line({}, _rng) in MORNING_DREAM_FALLBACK
    assert set(ANNIVERSARY_SKINS) == {7, 30, 100, 365}
    for d in (7, 30, 100, 365):
        title, body, skin = anniversary_card(d)
        assert title and body and skin in ANNIVERSARY_SKINS.values()
        assert skin in SKIN_LORE and skin in _FESTIVE_SKINS
    assert anniversary_card(8) is None
    assert set(BENTO_ORDER) == set(BENTO_FOODS)
    assert bento_reaction('Glutinous Rice Ball')[1] == "spin"
    assert bento_reaction('Dried Fish')[1] == "nom"
    assert bento_info('Non-existent food') is None
    assert gaze_vector(100, 100, 100, 100)[2] is False
    assert gaze_vector(400, 100, 100, 100)[2] is False
    assert gaze_vector(160, 100, 100, 100)[2] is True
    assert cursor_overhead(100, 30, 100, 60, 120, 120) is True
    assert cursor_overhead(100, 300, 100, 60, 120, 120) is False
    assert weather_prop('Light Rain', 61) == "umbrella"
    assert weather_prop('Moderate snow', 73) == "hat"
    assert weather_prop('Sunny', 0) == ""
    assert weather_prop("", 95) == "umbrella"
    assert weather_prop("", 85) == "hat"
    _vt = persona_vivid_tint(PERSONA_BUBBLE_RGB["overlap"])
    assert max(_vt) >= 1.9 and min(_vt) <= 0.15, "Tuanzi's persona mask should be bright and not gray."
    assert _vt[2] > _vt[0] > _vt[1], 'Tuanzi should retain the purple phase.'
    assert persona_vivid_tint((255, 255, 255)) == (1.0, 1.0, 1.0)
    return True


# =============================================================
#  v2.8.4 · 灵感 1：团子手账（梦话 / 便当 / 天气 / 小纸条 / 来客汇成一页）
# =============================================================
JOURNAL_DIR_NAME = "journal"
_JOURNAL_STAMPS = ('Eat well, my dear', 'Had a good dream', 'Zoning out by the window', 'Someone is visiting',
                   'Got petted', 'Sunbathing together', 'Listening to rain seriously', 'Accompanying you today too')


def journal_daily_page(date_str, *, name='Tuanzi', dream="", weather="",
                       weather_city="", bento=None, away_note="",
                       events=None, partners=None, days_together=1,
                       mood=""):
    """把当天零散的小事收成一页手账（纯数据 + 排版文本）。"""
    _date = str(date_str or "")[:10]
    _lines = ['"%s · Tuanzi Journal"' % (_date or 'today')]
    try:
        _day = int(days_together or 1)
    except Exception:
        _day = 1
    _lines.append('%s · Day %d%s' % (
        name, max(1, _day), (' · Mood: %s' % mood) if mood else ""))
    if weather:
        _lines.append('☁ Outside sky: %s%s' % (
            weather, ("（%s）" % weather_city) if weather_city else ""))
    if dream:
        _lines.append("💭 Last night's dream: %s" % str(dream).strip().rstrip("。"))
    if bento:
        _foods = ["%s×%d" % (k, int(v)) for k, v in bento.items()
                  if int(v or 0) > 0]
        if _foods:
            _lines.append("🍱 Today's bento: %s" % ", ".join(_foods))
    if away_note:
        _lines.append('📝 Note on the desk: "%s' % str(away_note).strip())
    if partners:
        _lines.append('🐾 Companion visiting: %s' % ", ".join(partners))
    for _e in (events or []):
        if str(_e).strip():
            _lines.append("✦ %s" % str(_e).strip())
    _stamp = _JOURNAL_STAMPS[sum(ord(c) for c in _date) % len(_JOURNAL_STAMPS)]
    _tags = [_stamp]
    if weather:
        _tags.append('Check weather')
    if dream:
        _tags.append('Had a good dream')
    if bento:
        _tags.append('Eat well, my dear')
    if partners:
        _tags.append('Someone is visiting')
    _lines.append("— Today's Stamp: %s" % _stamp)
    return {"date": _date, "lines": _lines, "text": "\n".join(_lines),
            "stamps": _tags, "weather": weather, "dream": dream,
            "bento": dict(bento or {}), "partners": list(partners or []),
            "events": list(events or [])}


def journal_month_card(pages, month, *, name='Tuanzi'):
    """月底明信片：把一个月的手账汇总成一页可保存的卡片文本。"""
    _ps = [p for p in (pages or []) if isinstance(p, dict)]
    _m = str(month or "")[:7]
    _lines = ['"%s · %s\'s Monthly Postcard"' % (_m or 'This month', name)]
    if not _ps:
        _lines.append("This month hasn't saved several pages of Journal yet; let's write one together tomorrow~.")
        _lines.append('— Pending stamp')
        return {"month": _m, "lines": _lines, "text": "\n".join(_lines),
                "days": 0, "stamps": []}
    _weathers, _foods, _dreams = {}, {}, []
    for _p in _ps:
        if _p.get("weather"):
            _weathers[_p["weather"]] = _weathers.get(_p["weather"], 0) + 1
        for _k, _v in (_p.get("bento") or {}).items():
            _foods[_k] = _foods.get(_k, 0) + int(_v or 0)
        if _p.get("dream"):
            _dreams.append(str(_p["dream"]).strip())
    _top_w = max(_weathers, key=_weathers.get) if _weathers else ""
    _top_f = max(_foods, key=_foods.get) if _foods else ""
    _lines.append("We've recorded %d pages of Journal together, most favorite is the weather %s%s." % (
        len(_ps), _top_w or 'Home',
        (', Most often eats " %s ' % _top_f) if _top_f else ""))
    if _dreams:
        _lines.append('Most memorable dream phrase: "%s' % _dreams[-1].rstrip("。"))
    _stamps = []
    for _p in _ps:
        for _s in (_p.get("stamps") or []):
            if _s not in _stamps:
                _stamps.append(_s)
    _lines.append('Stamps collected this month: %s' % (", ".join(_stamps[:8]) or 'To be collected'))
    _lines.append('— End of month stamp: Companionship continues meow~')
    return {"month": _m, "lines": _lines, "text": "\n".join(_lines),
            "days": len(_ps), "stamps": _stamps}


def journal_checks():
    _p = journal_daily_page("2026-12-24", name='Tuanzi', dream='Dreaming of dried fish',
                            weather='Sunny', bento={'Dried Fish': 2},
                            away_note='Remember to drink water', partners=['Little Fold'],
                            events=['Unlocked "Hundred-Day Orange'], days_together=17)
    assert _p["date"] == "2026-12-24" and len(_p["lines"]) >= 7
    assert 'Dried Fish' in _p["text"] and 'Little Fold' in _p["text"]
    assert _p["stamps"]
    _c = journal_month_card([_p], "2026-12")
    assert _c["days"] == 1 and 'postcard' in _c["text"].lower() and 'Sunny' in _c["text"]
    _e = journal_month_card([], "2026-12")
    assert _e["days"] == 0 and 'yet' in _e["text"]
    return True


# =============================================================
#  v2.8.4 · 灵感 2：面具伙伴之间互相说话（传纸条 / 搭话）
# =============================================================
PARTNER_CHATTER_BONDS = (
    ("search", "overlap", ("%s: %s, you're just right purple today~",
                           "%s: ...Hmm, being true to oneself shouldn't fade.")),
    ("weather", "nostalgia", ("%s: %s, there's sunshine outside, want to bask together?",
                              "%s: Sure, let's also flip through last year's little notes~")),
    ("counsel", "study", ("%s: %s, don't hold back too much, a rest is good too.",
                          '%s: ...Understood, just finish this page first, okay?')),
    ("power", "social", ("%s: %s, it's time for a break according to the plan.",
                         "%s: Oh no, let's chat with neighbors for a bit~")),
    ("kitchen", "sleep", ("%s: %s, I've left you a sticky rice bun~",
                          '%s: Um... Let me eat after I wake up...')),
    ("code", "translate", ('%s: %s, can you help me check this error?',
                           "%s: Don't worry, I'll smooth it into human language~")),
    ("search", "weather", ('%s: %s, is it raining outside?',
                           "%s: Just checked, it's sunny, the wind is soft~")),
    ("rant", "group", ('%s: %s, why is the group chat so lively today!',
                       '%s: Haha, everyone is waiting for you to speak~')),
    ("writing", "overlap", ('%s: %s, may I borrow your purple ink?',
                            "%s: Go ahead, don't make the color gray.")),
)
PARTNER_CHATTER_GENERIC = (
    "%s: %s, it's great that you're here today~",
    '%s: %s, want to go sit by the window and zone out together?',
    '%s: %s, I heard what you just said~',
    "%s: %s, don't steal my dried fish.",
    '%s: %s, come closer, it warms me up.',
    "%s: %s, let's chat when the master finishes work~",
)


def partner_chatter_line(modes, rng=None):
    """在场面具伙伴互相搭话：返回 [{'name','mode','line'}, ...]（一问一答），不足两只返回 []。"""
    import random as _rnd
    _r = rng or _rnd
    _valid = []
    for _m in (modes or []):
        if _m in MODE_SKIN_UI_ORDER and _m not in _valid:
            _valid.append(_m)
    if len(_valid) < 2:
        return []
    def _say(tpl, me, other):
        return tpl % ((me, other) if tpl.count("%s") >= 2 else (me,))
    _bonds = [b for b in PARTNER_CHATTER_BONDS
              if b[0] in _valid and b[1] in _valid]
    if _bonds and _r.random() < 0.75:
        _a, _b, _lines = _r.choice(_bonds)
        _na, _nb = partner_mask_name(_a), partner_mask_name(_b)
        return [{"name": _na, "mode": _a, "line": _say(_lines[0], _na, _nb)},
                {"name": _nb, "mode": _b, "line": _say(_lines[1], _nb, _na)}]
    _a, _b = _r.sample(_valid, 2)
    _na, _nb = partner_mask_name(_a), partner_mask_name(_b)
    _l1, _l2 = _r.sample(PARTNER_CHATTER_GENERIC, 2)
    return [{"name": _na, "mode": _a, "line": _say(_l1, _na, _nb)},
            {"name": _nb, "mode": _b, "line": _say(_l2, _nb, _na)}]


def partner_chatter_checks():
    import random as _rnd
    assert partner_chatter_line([], _rnd.Random(1)) == []
    assert partner_chatter_line(["search"], _rnd.Random(1)) == []
    _r = _rnd.Random(7)
    _out = partner_chatter_line(["search", "overlap", "weather"], _r)
    assert len(_out) == 2
    assert all(e["name"] and e["mode"] and e["line"] for e in _out)
    assert all("%s" not in e["line"] for e in _out)
    assert _out[0]["mode"] != _out[1]["mode"]
    _pair = partner_chatter_line(["search", "overlap"], _rnd.Random(2))
    assert len(_pair) == 2 and "%s" not in _pair[0]["line"]
    _bond = next(b for b in PARTNER_CHATTER_BONDS
                 if b[0] == "search" and b[1] == "overlap")
    assert 'purple' in _bond[2][0].lower() and 'true' in _bond[2][1].lower()
    return True


# =============================================================
#  v2.8.4 · 灵感 3：175 款皮肤的「获得理由」（事件首遇点亮，不影响自由换肤）
# =============================================================
SKIN_ORIGIN_EVENTS = frozenset(
    ["start", "dream", "pet", "play", "walk", "visit", "focus", "night", "dev",
     "mode:child", "mode:youth", "mode:mental", "mode:elder", "mode:overlap",
     "holiday"]
    + ["bento:" + str(f) for f in BENTO_ORDER]
    + ["weather:" + k for k in ("rain", "snow", "sunny", "cloudy", "wind")]
    + ["anniversary:" + str(d) for d in (7, 30, 100, 365)])

# 有故事的皮肤：事件键 + 一句来历
SKIN_ORIGIN_SPECIAL = {
    "原色": ("start", "第一次见面时，你就带着这一身软乎乎的米白来了。"),
    "奶油": ("bento:牛奶", "舔完一碗牛奶，毛尖儿沾上了淡淡的奶油。"),
    "橘猫": ("bento:小鱼干", "偷吃小鱼干被抓包，脸颊蹭得金橘橘的。"),
    "煤球黑": ("weather:rain", "雨天钻进灶台边，滚了一身暖烘烘的煤球灰。"),
    "霜白": ("weather:snow", "窗边看了一整场雪，睫毛和尾巴都落了霜。"),
    "春节红": ("holiday", "过年贴春联时蹭到了红纸，整只都喜气洋洋。"),
    "圣诞红": ("holiday", "圣诞袜里翻出红围巾，围太大裹住了全身。"),
    "圣诞绿": ("holiday", "把圣诞树上的松枝抱了一夜，染上松针绿。"),
    "万圣橙": ("holiday", "万圣夜南瓜灯烤得暖暖的，毛也跟着变橙了。"),
    "中秋金": ("holiday", "中秋那晚月光太亮，把毛照成了月饼的金。"),
    "元宵粉": ("holiday", "滚了一圈汤圆粉，粉嘟嘟地滚进你怀里。"),
    "七夕紫": ("holiday", "七夕的晚霞落进窗户，染了层温柔的紫。"),
    "端午青": ("holiday", "粽叶的清香绕了一圈，留下端午的青。"),
    "冬至蓝": ("holiday", "冬至夜最长，被子里的你抱出了一身静蓝。"),
    "跨年银": ("holiday", "零点烟花散开，碎银一样落了你满身。"),
    "重阳黄": ("holiday", "重阳登高晒了半天太阳，毛尖染上金桂黄。"),
    "金桂": ("holiday", "路过桂花树下打了个滚，带回来一身甜香。"),
    "初见粉": ("anniversary:7", "相遇第七天，你笑着戳了戳我的脸，就成这色了。"),
    "满月金": ("anniversary:30", "满一个月啦，月光把我们的第 30 天镀成金。"),
    "百日橙": ("anniversary:100", "第 100 天的小鱼干摆了一排，暖成百日橙。"),
    "周年星": ("anniversary:365", "一整年过去，你给我别了一颗周年星。"),
    "夜航黑": ("night", "深夜陪你赶完最后一页文档，披上了夜航的黑。"),
    "小眠": ("night", "打盹时偷用了夜色当被子。"),
    "乌云灰": ("weather:rain", "把窗外那片乌云抱进来，灰得软绵绵。"),
    "冰蓝": ("weather:snow", "雪停后舔了一口窗沿的冰，凉成了冰蓝。"),
    "晴天蓝": ("weather:sunny", "晒足了太阳，蓝得透亮。"),
    "荧光天蓝": ("weather:sunny", "正午的天空太亮，一不小心反光过了头。"),
    "荧光蓝": ("dream", "梦里游过一片会发光的海，醒来还亮着。"),
    "荧光绿": ("dream", "梦见萤火虫落满草地，绿得发亮。"),
    "荧光黄": ("dream", "把一小捧萤光攥在爪子里，亮成了黄。"),
    "荧光橙": ("dream", "梦里的灯塔烧得正旺，橙光蹭了一身。"),
    "荧光红": ("dream", "梦见一颗会跳的心，红得发烫。"),
    "荧光粉": ("pet", "被摸到不好意思，粉得发亮。"),
    "荧光洋红": ("pet", "撒娇撒过了头，洋红都亮出来了。"),
    "荧光青": ("weather:rain", "雨后的闪电 essence 落进毛里，青得发亮。"),
    "荧光柠檬黄": ("bento:牛奶", "柠檬牛奶打翻在爪子上，酸得亮晶晶。"),
    "荧光橘黄": ("bento:小鱼干", "小鱼干太香，眼睛和毛一起亮了。"),
    "荧光橙红": ("bento:小鱼饼干", "咬开一整块小鱼饼干，橙红的光漫出来。"),
    "荧光朱红": ("holiday", "年画上的朱砂沾了爪印，红得发亮。"),
    "荧光玫粉": ("pet", "被夸了一句最可爱，玫粉直接亮起来。"),
    "荧光紫罗兰": ("mode:overlap", "和小叠一起发呆，染上了发亮的紫罗兰。"),
    "荧光蓝紫": ("dream", "梦穿过蓝紫色的星云，醒来还没褪。"),
    "霓虹绿": ("visit", "邻居带来一块夜光贴纸，贴完就绿了。"),
    "霓虹粉": ("visit", "串门时被塞了根霓虹糖，粉得发光。"),
    "霓虹蓝": ("visit", "朋友的小窝亮着蓝色灯牌，照了你一身。"),
    "霓虹黄": ("play", "追着夜市灯牌跑了一圈，黄光沾满尾巴。"),
    "霓虹橙": ("play", "赛跑赢了，终点线的霓虹橙披在身上。"),
    "霓虹红": ("play", "接鱼干拿了满分，记分牌红得发亮。"),
    "霓虹薄荷": ("walk", "傍晚散步路过薄荷灯箱，凉丝丝地亮。"),
    "霓虹珊瑚": ("walk", "海边步道的珊瑚灯映了一路。"),
    "安全橙": ("focus", "番茄钟响的那一刻，安全橙替你记下专注。"),
    "紫色闪电": ("focus", "一口气专注了三个番茄，脑子噼啪放电。"),
    "电光紫": ("focus", "深夜改完最后一版方案，紫电还亮着。"),
    "电光蓝": ("focus", "思路忽然通了，蓝得直放电。"),
    "电光靛": ("focus", "专注到忘我，靛蓝里都是灵感。"),
    "激光柠檬": ("play", "逗猫棒上的激光点，一闪变成了柠檬黄。"),
    "查特酒绿": ("bento:牛奶", "偷舔了一口草本奶昔，绿得微醺。"),
    "奶咖": ("bento:牛奶", "把咖啡奶泡蹭了一下巴。"),
    "抹茶拿抹": ("bento:牛奶", "抹茶奶泡沾在胡须上。"),
    "抹茶": ("bento:牛奶", "抹茶点心分了我一口，绿得温温柔柔。"),
    "抹茶拿铁": ("bento:牛奶", "你喝抹茶拿铁时，我在桌边蹭到了奶泡。"),
    "焦糖玛奇朵": ("bento:牛奶", "焦糖酱滴在爪垫上，甜得发亮。"),
    "太妃糖": ("bento:牛奶", "含了一颗太妃糖，毛都变甜了。"),
    "白桃乌龙": ("bento:牛奶", "茶香飘过来，染了点白桃的粉。"),
    "草莓粉": ("bento:牛奶", "草莓奶昔溅了一小点，粉得可爱。"),
    "蓝莓": ("bento:牛奶", "蓝莓酸奶蹭到耳朵尖，紫蓝紫蓝的。"),
    "牛油果": ("bento:小鱼饼干", "你分了半块牛油果吐司，绿得很健康。"),
    "南瓜色": ("bento:小鱼饼干", "秋天第一块南瓜饼，暖橙暖橙。"),
    "柿子橙": ("walk", "散步经过柿子树，落了一片柿子色。"),
    "银杏黄": ("walk", "踩过一地银杏叶，黄得脆生生。"),
    "桂花酿": ("walk", "风把桂花香吹进巷子，连毛都带酒香。"),
    "海盐蓝": ("walk", "海边跑了一圈，风把盐粒和蓝一起吹上来。"),
    "森林绿": ("walk", "钻进公园树影里，绿得像一小片森林。"),
    "月光白": ("night", "夜里月光刚好落在枕头上，白得发亮。"),
    "月白": ("night", "半夜醒来望了一眼月亮，毛尖泛了月白。"),
    "星空紫": ("night", "陪你熬夜看星星，星空的紫落了一身。"),
    "午夜蓝": ("night", "零点过后，窗外的蓝最深。"),
    "雾蓝": ("weather:cloudy", "清晨起雾，蓝蒙蒙的像隔着窗。"),
    "雾紫": ("weather:cloudy", "雾气里混了点晚霞，紫得朦胧。"),
    "雾霭蓝": ("weather:cloudy", "雨前雾霭压低了天，蓝得很轻。"),
    "雪青": ("weather:snow", "雪光里带一点青，冷得干净。"),
    "霁蓝": ("weather:rain", "雨过天晴那一瞬，蓝得透亮。"),
    "春雨绿": ("weather:rain", "第一场雨过后，草尖冒了新绿。"),
    "晴空蓝": ("weather:sunny", "大晴天翻了个身，蓝得毫无保留。"),
    "樱花": ("weather:sunny", "樱花落在窗台上，顺手蹭了一身粉。"),
    "柠檬": ("bento:小鱼饼干", "柠檬饼干太酸，整只都精神了。"),
    "蜂蜜黄": ("bento:小鱼干", "蜂蜜涂多了，黄得黏乎乎。"),
    "青提": ("bento:牛奶", "青提酸奶分了我一小勺。"),
    "石榴紫": ("bento:小鱼干", "咬开一籽石榴，紫汁沾在鼻尖。"),
    "石榴红": ("bento:小鱼干", "石榴汁滴下来，红得像小灯笼。"),
    "焦糖": ("bento:牛奶", "布丁上的焦糖被我舔了个干净。"),
    "巧克力": ("bento:牛奶", "你吃巧克力时，我蹭到了一点可可粉。"),
    "黑巧": ("bento:牛奶", "黑巧的苦香绕了一圈，深得发亮。"),
    "杏仁白": ("bento:牛奶", "杏仁奶洒了一小滴，白得温柔。"),
    "燕麦": ("bento:牛奶", "早餐的燕麦香把我招过去了。"),
    "椰奶白": ("bento:牛奶", "椰奶打翻在桌角，白得像云。"),
    "奶油黄": ("bento:牛奶", "奶油和蛋黄搅在一起，软软的黄。"),
    "奶油白": ("bento:牛奶", "打发奶油时蹭到了一点。"),
    "奶油黄": ("bento:牛奶", "奶油和蛋黄搅在一起，软软的黄。"),
    "初见粉": ("anniversary:7", "相遇第七天，你笑着戳了戳我的脸，就成这色了。"),
}
# 关键词规则（按顺序匹配，覆盖未单列名字）
SKIN_ORIGIN_RULES = (
    (("荧光", "fluorescent"), "dream", "Dreamed of a glowing {name} one night; even the fur tips were still shining when I woke up."),
    (("霓虹", "电光", "激光", "热粉", "惊粉", "明黄", "安全橙", "紫色闪电", "查特酒绿",
      "neon", "electric", "laser", "hot pink", "shocking pink", "safety orange", "chartreuse", "purple lightning"),
     "play", "Spotted a splash of neon while playing with you, and turned {name}."),
    (("粉", "桃", "樱", "玫瑰", "胭脂", "豆沙", "珊瑚",
      "pink", "peach", "blossom", "rose", "rouge", "red bean", "coral"),
     "pet", "My ears got warm when you petted me, and I slowly turned {name}."),
    (("蓝", "青", "湖", "海", "天青", "霁", "藏鸦",
      "blue", "cyan", "teal", "lake", "sea", "sky", "raven", "celadon", "craft"),
     "weather:rain", "Looked up at the sky after the rain and took on the color of {name}."),
    (("绿", "薄荷", "抹茶", "苔", "橄榄", "开心果", "牛油果", "青提", "豆蔻", "草", "春",
      "green", "mint", "matcha", "moss", "olive", "pistachio", "avocado", "cardamom", "sage", "spring", "chartreuse"),
     "walk", "Walked through a shady patch of green and came back as {name}."),
    (("紫", "芋", "丁香", "紫藤", "薰衣草", "葡萄", "黑加仑", "梅子", "桑葚", "紫棠",
      "purple", "violet", "lilac", "wisteria", "lavender", "grape", "blackcurrant", "plum", "mulberry", "taro"),
     "night", "Counting stars at night, the dusk dyed my fur {name}."),
    (("橙", "橘", "柚", "柿子", "南瓜", "琥珀", "金",
      "orange", "tangerine", "pomelo", "persimmon", "pumpkin", "amber", "gold", "honey"),
     "bento:Dried Fish", "Shared a fragrant snack with me and warmed into {name}."),
    (("黄", "杏", "柠檬", "蜂蜜", "姜", "银杏", "butter", "yellow", "apricot", "lemon", "ginkgo"),
     "weather:sunny", "Basked in the sun all afternoon and turned {name}."),
    (("红", "朱", "赤", "樱桃", "草莓", "火", "砖",
      "red", "scarlet", "vermilion", "cherry", "strawberry", "brick", "pomegranate"),
     "holiday", "Festive red paper and lanterns bathed me in {name}."),
    (("白", "银", "象牙", "珍珠", "月", "霜", "雪", "椰", "杏仁", "燕麦", "素瓷",
      "white", "silver", "ivory", "pearl", "moon", "frost", "snow", "coconut", "almond", "oat"),
     "weather:snow", "Clear skies after snow left me clean and {name}."),
    (("黑", "墨", "夜", "暗", "铁", "深", "乌", "沉香", "朗姆", "黑巧", "咖啡", "奶咖", "奶茶", "太妃", "焦糖", "棕", "褐",
      "black", "ink", "night", "dark", "iron", "deep", "agarwood", "rum", "chocolate", "coffee", "latte", "toffee", "caramel", "brown"),
     "night", "Stayed up quietly with you until late night, and my fur settled into {name}."),
    (("灰", "雾", "烟", "grey", "gray", "mist", "haze", "smoke"),
     "weather:cloudy", "Daydreamed on the windowsill on an overcast day and took on {name}."),
)
_ORIGIN_EVENT_LABEL = {
    "start": "First Meeting", "dream": "Had a Dream", "pet": "When Petted",
    "play": "When Playing Together", "walk": "On a Walk", "visit": "When a Friend Visits",
    "focus": "While Focusing Together", "night": "Late-Night Company", "dev": "Developer Mode",
    "holiday": "On a Holiday", "weather:rain": "On a Rainy Day",
    "weather:snow": "On a Snowy Day", "weather:sunny": "On a Sunny Day",
    "weather:cloudy": "On a Foggy Day", "weather:wind": "On a Windy Day",
    "bento:Dried Fish": "While Eating Dried Fish", "bento:Glutinous Rice Ball": "While Eating a Rice Ball",
    "bento:Dried fish cracker": "While Eating a Fish Cracker", "bento:Milk": "While Drinking Milk",
    "anniversary:7": "Day 7 Together", "anniversary:30": "Day 30 Together",
    "anniversary:100": "Day 100 Together", "anniversary:365": "First Anniversary",
    "mode:child": "In Child Mode", "mode:youth": "In Young Adult Mode",
    "mode:mental": "In Low-Stimulus Mode", "mode:elder": "In Elderly Mode",
    "mode:overlap": "Daydreaming with Little Fold",
}
_BENTO_EVENT_EN = {
    "bento:小鱼干": "bento:Dried Fish",
    "bento:糯米团": "bento:Glutinous Rice Ball",
    "bento:小鱼饼干": "bento:Dried fish cracker",
    "bento:牛奶": "bento:Milk",
}


def skin_origin(name):
    """Return {'event': key, 'reason': lore, 'how': hint} (English edition)."""
    import en_strings as _en_s
    _display = str(name or 'Original')
    _n = _en_s.SKIN_EN_TO_CN.get(_display, _display)
    _hit = SKIN_ORIGIN_SPECIAL.get(_n)
    if _hit:
        _ev, _reason = _hit
        _reason = _en_s.tr(_reason)
        _label = _en_s.tr(_ORIGIN_EVENT_LABEL.get(_ev, _ev))
        _ev = _BENTO_EVENT_EN.get(_ev, _ev)
        return {"event": _ev, "reason": _reason, "how": "%s · %s" % (_label, _reason)}
    _low = _display.lower()
    for _keys, _ev, _tpl in SKIN_ORIGIN_RULES:
        if any(_k.lower() in _low for _k in _keys):
            _reason = _tpl.format(name=_display)
            _label = _ORIGIN_EVENT_LABEL.get(_ev, _ev)
            return {"event": _ev, "reason": _reason, "how": "%s · %s" % (_label, _reason)}
    _fb = (("pet", "When Petted", "being petted"),
           ("play", "When Playing Together", "playing together"),
           ("walk", "On a Walk", "going for a walk"),
           ("dream", "Had a Dream", "having a dream"))
    _ev, _label, _verb = _fb[sum(ord(c) for c in _display) % 4]
    _reason = "Somehow picked up the color of %s while %s." % (_display, _verb)
    return {"event": _ev, "reason": _reason, "how": "%s · %s" % (_label, _reason)}


def skin_origin_table(names):
    """给全部皮肤生成来历表 {name: skin_origin(name)}。"""
    return {str(n): skin_origin(n) for n in (names or [])}


def weather_origin_event(desc):
    """把天气描述归到皮肤来历事件键。"""
    s = str(desc or "")
    if any(k in s for k in ('Rain', 'Thunder')):
        return "weather:rain"
    if any(k in s for k in ('Snow', 'Hail')):
        return "weather:snow"
    if any(k in s for k in ('Sunny', 'Sun')):
        return "weather:sunny"
    if any(k in s for k in ('Wind', 'Typhoon')):
        return "weather:wind"
    if any(k in s for k in ('Foggy', 'Smog', 'Overcast', 'Cloud')):
        return "weather:cloudy"
    return ""


def skin_origins_newly_lit(table, got, events, dev=False):
    """按已发生事件（或开发者模式）返回本次新点亮的皮肤名列表。"""
    _got = set(got or [])
    _evs = set(events or [])
    return [n for n, info in (table or {}).items()
            if n not in _got and (dev or info["event"] in _evs)]


def skin_origins_checks():
    _names = list(SKIN_LORE) + list(FLUORO_SKINS)
    assert len(_names) == 175 and len(set(_names)) == 175
    _tbl = skin_origin_table(_names)
    assert set(_tbl) == set(_names)
    assert all(v["event"] in SKIN_ORIGIN_EVENTS for v in _tbl.values())
    assert all(v["reason"].strip() and v["how"].strip()
               for v in _tbl.values())
    assert len(set(v["reason"] for v in _tbl.values())) == 175
    assert _tbl['First Meeting Pink']["event"] == "anniversary:7"
    assert _tbl['Full Moon Gold']["event"] == "anniversary:30"
    assert _tbl['Hundred Days Orange']["event"] == "anniversary:100"
    assert _tbl['Anniversary Star']["event"] == "anniversary:365"
    assert 'Ginger Tabby' in skin_origins_newly_lit(
        _tbl, [], ['bento:Dried Fish'])
    assert len(skin_origins_newly_lit(_tbl, [], [], dev=True)) == 175
    assert skin_origins_newly_lit(_tbl, _names, ['bento:Dried Fish']) == []
    return True


# =============================================================
#  v2.8.4 · 灵感 4：面具本色浓淡档自检
# =============================================================
def persona_tint_checks():
    assert len(PERSONA_TINT_LEVELS) == 3
    assert normalize_persona_tint_level('Soft') == "soft"
    assert normalize_persona_tint_level('Standard') == "standard"
    assert normalize_persona_tint_level('Vivid') == "vivid"
    assert normalize_persona_tint_level("bogus") == "vivid"
    _c = PERSONA_BUBBLE_RGB["overlap"]
    for _lv in PERSONA_TINT_LEVEL_ORDER:
        _t = persona_vivid_tint(_c, level=_lv)
        assert _t[2] > _t[0] > _t[1], 'Little Fold must keep purple: %s' % _lv
        assert max(_t) - min(_t) >= 0.8, 'Original mask color cannot turn gray: %s' % _lv
    assert (persona_vivid_tint(_c, level="vivid")[1]
            < persona_vivid_tint(_c, level="soft")[1]), 'Brightness contrast should be stronger.'
    assert persona_vivid_tint_for_mode("chat", level="soft") == (1.0, 1.0, 1.0)
    assert persona_vivid_tint_for_mode("study", enabled=False) is None
    return True


# =============================================================
#  v2.8.4 · 灵感 5：团子自己的心情天气（外部天气 × 心情 → 状态/语气/动作倾向）
# =============================================================
MOOD_WEATHER_ACTIONS = frozenset(
    ("cuddle", "snooze", "spin", "shake", "watch", "idle"))
MOOD_WEATHER_BASE = {
    "rain": ('Rain Listener', "cuddle", "🌧", (
        "It's raining outside, I've tucked my tail under my paws to listen to the rain~",
        "Rainy days are best for staying cozy; I don't want to go anywhere.")),
    "snow": ('Watch snow', "watch", "❄", (
        "Snowflakes fall one by one; I've been watching from the window for a long time~",
        'The world outside is white and blank; even my paw pads feel a bit cold.')),
    "sunny": ('Sunbathe', "snooze", "☀", (
        'Just enough sunlight hits the table corner, warming my fur~',
        "With such a wonderful sun, let's take a nap and then spend time with you~")),
    "cloudy": ('Daydream', "idle", "☁", (
        "Clouds drift slowly; I'll also take a moment to daydream~",
        'The sky is gray; just watching you work from here is fine.')),
    "wind": ('Shake ears', "shake", "🍃", (
        "A breeze blows, and my ears can't help but twitch twice~",
        'The wind outside is so strong; my fur is all messed up~')),
    "unknown": ('Stay home', "idle", "🐾", (
        "How's the weather outside today? I'm in here with you~",
        'No matter what the weather is like, this spot by the desk is most comfortable.')),
}
MOOD_WEATHER_MOOD_TWEAK = {
    'Happy': {
        "sunny": ("With such a wonderful sun, let's spin around following the light spots!", "spin"),
        "snow": ("It's snowing! I want to play in the snow~", "spin"),
        "rain": ('Rain sounds as background music; my mood feels soft~', "cuddle"),
    },
    'Upset': {
        "rain": ('Rain sounds accompany me for a moment of quiet...', "cuddle"),
        "wind": ("The wind is so strong; I'm hugging my neck and wanting a hug~", "cuddle"),
        "sunny": ('With such warm sunlight, rubbing against you makes me feel better~', "cuddle"),
    },
    'Hungry': {
        "rain": ('On rainy days, I want to eat dried fish more than anything~', "cuddle"),
        "sunny": ('Waiting for mealtime in the sun; my tummy is rumbling~', "idle"),
        "snow": ("I can't bear to watch the snow anymore; let's have a bite first...", "idle"),
    },
}


def pet_mood_weather(weather_desc, mood='Calm', night=False):
    """由外部天气 + 团子心情推导它自己的状态、语气与动作倾向。"""
    _cat = weather_origin_event(weather_desc).split(":")[-1] or "unknown"
    if _cat not in MOOD_WEATHER_BASE:
        _cat = "unknown"
    _m = str(mood or 'Calm')
    _line, _action = None, None
    if not night and _m in MOOD_WEATHER_MOOD_TWEAK:
        _hit = MOOD_WEATHER_MOOD_TWEAK[_m].get(_cat)
        if _hit:
            _line, _action = _hit
    _label, _base_action, _emoji, _lines = MOOD_WEATHER_BASE[_cat]
    if _line is None:
        _idx = sum(ord(c) for c in (str(weather_desc or "") + _m)) % len(_lines)
        _line = _lines[_idx]
        _action = _base_action
    if night:
        _label = 'Night nest'
        _emoji = "🌙"
        if _action in ("spin", "shake"):
            _action = "cuddle"
    return {"key": _cat, "label": _label, "action": _action,
            "emoji": _emoji, "line": _line,
            "text": "%s %s：%s" % (_emoji, _label, _line)}


def pet_mood_weather_checks():
    for _w in ('Light Rain', 'Moderate snow', 'Sunny', 'Cloudy', 'Strong wind', ""):
        for _m in ('Happy', 'Calm', 'Upset', 'Hungry'):
            for _n in (False, True):
                _r = pet_mood_weather(_w, _m, _n)
                assert _r["action"] in MOOD_WEATHER_ACTIONS
                assert _r["label"] and _r["line"] and _r["text"]
    assert pet_mood_weather('Sunny')["label"] == 'Sunbathe'
    assert pet_mood_weather('Light Rain')["action"] == "cuddle"
    assert 'spin around' in pet_mood_weather('Sunny', 'Happy')["line"].lower()
    assert pet_mood_weather('Sunny', 'Happy', True)["action"] != "spin"
    assert pet_mood_weather('Light Rain') == pet_mood_weather('Light Rain'), 'Status must remain stable'
    assert len({pet_mood_weather(w)["label"]
                for w in ('Light Rain', 'Heavy Snow', 'Sunny', 'Cloudy', 'Windy')}) == 5
    return True


# =============================================================
#  v2.8.8：跨设备存档导出 / 导入（Mac <-> Win 同源）
# =============================================================
SAVE_ARCHIVE_MAGIC = "TZSAVE1"
SAVE_ARCHIVE_EXT = ".tzsave"
SAVE_ARCHIVE_MAX_BYTES = 200 * 1024 * 1024
# 参与导出/导入的受管文件（不含密钥与运行态）
SAVE_EXPORT_FILES = (
    "state.json", "journal.json", "study.json", "social.json",
    "memory.json", "diary.json", "friends.json", "otherworld_bonds.json",
    "custom_personas.json", "skits.json", "companion_policy.json",
    "partner_trips.json", "skin_studio.json",
)
SAVE_EXPORT_DIRS = ("custom_skins", "partners", "journal", "gifts")
SAVE_PRIVATE_FILES = ("ai.json",)  # 含 API Key，默认不导出
SAVE_UNION_STATE_KEYS = (
    "milestones", "skin_origins_got", "skin_origin_events", "reminders",
    "unlocked_skins", "skin_colors",
)
SAVE_MAX_STATE_KEYS = (
    "bond", "snacks", "satiety", "checkin_streak", "best_checkin_streak",
    "saved_at", "water_today",
)
SAVE_UNION_ITEM_KEYS = ("t", "day", "name", "title", "id")
SAVE_STATE_KEEP_LOCAL_KEYS = ("pet_id", "x", "y")


def _save_safe_rel(rel):
    """白名单校验存档包内相对路径，阻止 zip-slip 与越权文件。"""
    if not isinstance(rel, str) or not rel or "\\" in rel:
        return False
    if rel.startswith("/") or ".." in rel.split("/"):
        return False
    parts = rel.split("/")
    if any(p.startswith(".") or not p for p in parts):
        return False
    if len(parts) == 1:
        return rel in SAVE_EXPORT_FILES or rel in SAVE_PRIVATE_FILES
    if len(parts) == 2 and parts[0] in SAVE_EXPORT_DIRS:
        return True
    return False


def _save_read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_write_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _save_item_key(item):
    if isinstance(item, dict):
        for k in SAVE_UNION_ITEM_KEYS:
            if k in item:
                v = item[k]
                if isinstance(v, (str, int, float, bool)) or v is None:
                    return (k, json.dumps(v, ensure_ascii=False, sort_keys=True))
    try:
        return ("__raw__", json.dumps(item, ensure_ascii=False, sort_keys=True))
    except Exception:
        return ("__raw__", repr(item))


def _save_dedup_list(old, new):
    """按时间戳/名称等稳定键合并记录列表，保留本地顺序并追加新条目。"""
    if not isinstance(old, list):
        old = []
    if not isinstance(new, list):
        new = []
    seen = {_save_item_key(x) for x in old}
    out = list(old)
    for item in new:
        k = _save_item_key(item)
        if k not in seen:
            seen.add(k)
            out.append(item)
    return out


def merge_save_state(local, incoming):
    """合并两份 state.json：进度只增不减、收集品取并集、设置以导入为准。"""
    if not isinstance(local, dict):
        local = {}
    if not isinstance(incoming, dict):
        incoming = {}
    out = dict(local)
    for k, v in incoming.items():
        if k in SAVE_STATE_KEEP_LOCAL_KEYS:
            continue
        old = out.get(k)
        if k in SAVE_UNION_STATE_KEYS:
            if isinstance(old, list) and isinstance(v, list):
                out[k] = _save_dedup_list(old, v)
            elif isinstance(old, list):
                out[k] = old
            else:
                out[k] = v
            continue
        if isinstance(old, dict) and isinstance(v, dict):
            merged = dict(old)
            for dk, dv in v.items():
                dov = merged.get(dk)
                if (isinstance(dov, (int, float)) and not isinstance(dov, bool)
                        and isinstance(dv, (int, float)) and not isinstance(dv, bool)):
                    merged[dk] = max(dov, dv)
                else:
                    merged[dk] = dv
            out[k] = merged
            continue
        if (k in SAVE_MAX_STATE_KEYS
                and isinstance(old, (int, float)) and not isinstance(old, bool)
                and isinstance(v, (int, float)) and not isinstance(v, bool)):
            out[k] = max(old, v)
            continue
        if k == "first_seen":
            try:
                out[k] = min(float(old), float(v))
            except Exception:
                out[k] = v
            continue
        if isinstance(old, list) and isinstance(v, list):
            out[k] = _save_dedup_list(old, v)
            continue
        out[k] = v
    return out


def save_archive_collect(data_dir, include_private=False):
    """列出需要打包的 (相对路径, 绝对路径)。"""
    allowed = set(SAVE_EXPORT_FILES)
    if include_private:
        allowed.update(SAVE_PRIVATE_FILES)
    items = []
    for name in sorted(allowed):
        p = os.path.join(data_dir, name)
        if os.path.isfile(p):
            items.append((name, p))
    for dname in SAVE_EXPORT_DIRS:
        dpath = os.path.join(data_dir, dname)
        if not os.path.isdir(dpath):
            continue
        try:
            entries = sorted(os.listdir(dpath))
        except Exception:
            continue
        for fn in entries:
            if fn.startswith(".") or fn.endswith(".tmp"):
                continue
            full = os.path.join(dpath, fn)
            if os.path.isfile(full) and _save_safe_rel(dname + "/" + fn):
                items.append((dname + "/" + fn, full))
    return items


def save_archive_export(data_dir, out_path, include_private=False):
    """导出跨设备存档包（zip + manifest）；默认不含 AI 密钥。"""
    import zipfile
    import datetime
    import hashlib
    items = save_archive_collect(data_dir, include_private)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    files = []
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel, full in items:
            try:
                with open(full, "rb") as f:
                    raw = f.read()
            except Exception:
                continue
            zf.writestr("data/" + rel, raw)
            files.append({
                "path": rel, "size": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest()[:16],
            })
        manifest = {
            "magic": SAVE_ARCHIVE_MAGIC,
            "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "platform": "mac" if sys.platform == "darwin" else (
                "win" if sys.platform == "win32" else sys.platform),
            "version": "2.8.8",
            "include_private": bool(include_private),
            "files": files,
        }
        zf.writestr("manifest.json", json.dumps(
            manifest, ensure_ascii=False, indent=2).encode("utf-8"))
    return {"path": out_path, "count": len(files),
            "bytes": os.path.getsize(out_path), "manifest": manifest}


def save_archive_inspect(archive_path):
    """校验存档包并返回 manifest；非法包抛 ValueError。"""
    import zipfile
    if not os.path.isfile(archive_path):
        raise ValueError('Save file not found')
    if os.path.getsize(archive_path) > SAVE_ARCHIVE_MAX_BYTES:
        raise ValueError('Save package too large')
    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            raw = zf.read("manifest.json")
            m = json.loads(raw.decode("utf-8"))
            names = zf.namelist()
    except Exception:
        raise ValueError('Invalid Tuanzi save package found')
    if not isinstance(m, dict) or m.get("magic") != SAVE_ARCHIVE_MAGIC:
        raise ValueError('Save package version unrecognized')
    files = m.get("files")
    if not isinstance(files, list):
        raise ValueError('Save package list corrupted')
    for entry in files:
        rel = entry.get("path") if isinstance(entry, dict) else None
        if not _save_safe_rel(rel) or "data/" + rel not in names:
            raise ValueError('Save package contains illegal path')
    return m


def save_archive_import(archive_path, data_dir, backup=True):
    """导入存档包：先备份现有存档，再按字段/记录合并；返回统计。"""
    import zipfile
    import shutil
    import datetime
    m = save_archive_inspect(archive_path)
    backup_dir = ""
    if backup:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_dir = os.path.join(data_dir, "backups", "before_import_" + stamp)
        os.makedirs(backup_dir, exist_ok=True)
        for rel, full in save_archive_collect(data_dir, include_private=True):
            try:
                dst = os.path.join(backup_dir, rel.replace("/", "_"))
                shutil.copy2(full, dst)
            except Exception:
                pass
    applied = 0
    with zipfile.ZipFile(archive_path, "r") as zf:
        for entry in m["files"]:
            rel = entry["path"]
            if not _save_safe_rel(rel):
                continue
            raw = zf.read("data/" + rel)
            target = os.path.join(data_dir, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
            if rel == "state.json":
                try:
                    inc = json.loads(raw.decode("utf-8"))
                except Exception:
                    continue
                loc = _save_read_json(target, {})
                _save_write_json(target, merge_save_state(loc, inc))
                applied += 1
                continue
            if rel.endswith(".json"):
                try:
                    inc = json.loads(raw.decode("utf-8"))
                except Exception:
                    continue
                loc = _save_read_json(target, None)
                if isinstance(loc, list) and isinstance(inc, list):
                    _save_write_json(target, _save_dedup_list(loc, inc))
                elif isinstance(loc, dict) and isinstance(inc, dict):
                    merged = dict(loc)
                    merged.update(inc)
                    _save_write_json(target, merged)
                else:
                    with open(target, "wb") as f:
                        f.write(raw)
                applied += 1
                continue
            with open(target, "wb") as f:
                f.write(raw)
            applied += 1
    return {"count": applied, "backup_dir": backup_dir,
            "include_private": bool(m.get("include_private")),
            "manifest": m}


def _save_archive_verify_no_secret(path):
    """校验导出包未混入 AI 密钥，且路径都在白名单内。"""
    import zipfile
    with zipfile.ZipFile(path, "r") as zf:
        names = zf.namelist()
        assert "data/ai.json" not in names
        for n in names:
            if n == "manifest.json":
                continue
            assert n.startswith("data/") and _save_safe_rel(n[5:]), n


def save_archive_checks():
    import tempfile
    import shutil
    import datetime
    d1 = tempfile.mkdtemp(prefix="tzsave_a_")
    d2 = tempfile.mkdtemp(prefix="tzsave_b_")
    try:
        st1 = {"name": 'Tuanzi', "pet_id": "id-A", "bond": 40,
               "x": 11, "y": 22, "stats": {"feeds": 10, "pets": 3},
               "skin_origins_got": ['Original', 'First Meeting Pink'],
               "milestones": ["feed_10"]}
        st2 = {"name": 'Tuanzi', "pet_id": "id-B", "bond": 90,
               "x": 99, "y": 99, "stats": {"feeds": 5, "plays": 2},
               "skin_origins_got": ['First Meeting Pink', 'Ice Blue'],
               "milestones": ["day_7"]}
        _save_write_json(os.path.join(d1, "state.json"), st1)
        _save_write_json(os.path.join(d1, "memory.json"),
                         [{"t": 100, "text": 'Old memories'}, {"t": 200, "text": 'Shared memories'}])
        _save_write_json(os.path.join(d1, "skits.json"),
                         [{"title": 'Little theater one', "acts": []}])
        os.makedirs(os.path.join(d1, "custom_skins"), exist_ok=True)
        with open(os.path.join(d1, "custom_skins", 'Test.png'), "wb") as f:
            f.write(b"FAKEPNG")
        with open(os.path.join(d1, "ai.json"), "w", encoding="utf-8") as f:
            f.write('{"api_key": "SECRET"}')

        out = os.path.join(tempfile.gettempdir(),
                           "tzsave_check_%s%s" % (
                               datetime.datetime.now().strftime("%H%M%S%f"),
                               SAVE_ARCHIVE_EXT))
        try:
            r = save_archive_export(d1, out)
            assert r["count"] >= 4, r["count"]
            _save_archive_verify_no_secret(out)
            _save_write_json(os.path.join(d2, "state.json"), st2)
            _save_write_json(os.path.join(d2, "memory.json"),
                             [{"t": 200, "text": 'Shared memories'}, {"t": 300, "text": 'New memory'}])
            res = save_archive_import(out, d2)
            assert res["count"] >= 4
            assert os.path.isdir(res["backup_dir"])
            merged = _save_read_json(os.path.join(d2, "state.json"), {})
            assert merged["pet_id"] == "id-B" and merged["bond"] == 90
            assert merged["x"] == 99 and merged["y"] == 99
            assert merged["stats"]["feeds"] == 10 and merged["stats"]["plays"] == 2
            assert set(merged["skin_origins_got"]) == {'Original', 'First Meeting Pink', 'Ice Blue'}
            assert set(merged["milestones"]) == {"feed_10", "day_7"}
            mem = _save_read_json(os.path.join(d2, "memory.json"), [])
            assert len(mem) == 3 and {x["t"] for x in mem} == {100, 200, 300}
            assert os.path.isfile(os.path.join(d2, "custom_skins", 'Test.png'))
            assert not os.path.exists(os.path.join(d2, "ai.json"))
            bad = out + ".bad"
            with open(bad, "w", encoding="utf-8") as f:
                f.write("not a zip")
            try:
                save_archive_inspect(bad)
                assert False, 'Illegal package should be rejected'
            except ValueError:
                pass
            os.remove(bad)
        finally:
            if os.path.exists(out):
                os.remove(out)
    finally:
        shutil.rmtree(d1, ignore_errors=True)
        shutil.rmtree(d2, ignore_errors=True)
    return True


# =============================================================
#  v2.8.10：面具伙伴对天气 × 主猫心情的差异化反应
# =============================================================
# 每个模式对六种天气的专属台词（与自己的口吻一致）
PARTNER_WEATHER_LINES = {
    "chat": {
        "sunny": 'Sun baked paw pads, warm and cozy~',
        "rain": 'Listen to rain taps on window, I want to curl into quilt.',
        "snow": 'Snowflakes fell on windowsill, sparkling!',
        "cloudy": 'Clouds slowly drift, I stay with you zoning out~',
        "wind": 'Wind blew fur messy, help me comb it~',
        "unknown": "No matter what weather outside, I'm here with you.",
    },
    "counsel": {
        "sunny": 'Today light is good, suitable for sunning inner knots.',
        "rain": 'Rainy days easy to feel stuffy, slow breathing, I accompany you.',
        "snow": 'Quiet snowy day, just let heart slow down too.',
        "cloudy": "Grey sky doesn't matter, no need to rush to get better.",
        "wind": 'When wind strong, hugging yourself first is okay too.',
        "unknown": "First tell me how you feel now, I'm listening.",
    },
    "study": {
        "sunny": 'Light sufficient, suitable for backing two pages notes~',
        "rain": 'Rain sounds are natural White Noise, perfect for focus.',
        "snow": 'Snowy day quiet, efficiency might double.',
        "cloudy": 'Cloudy days easy to lose focus, set a small goal for yourself.',
        "wind": "Outside whooshing, keep notes pressed so they don't fly away.",
        "unknown": 'List out one thing to study today first?',
    },
    "social": {
        "sunny": 'Such good weather, invite friends out to sunbath~',
        "rain": 'Rainy day best for inviting people to curl and chat!',
        "snow": 'Snowed down, quickly call everyone to come see~',
        "cloudy": 'Sky cloudy, go visit someone to refresh spirit?',
        "wind": 'Wind strong, hat might blow away, haha!',
        "unknown": 'Today want to talk to whom? I help you start conversation~',
    },
    "power": {
        "sunny": 'Sunlight just right, this seat allows you rest more today.',
        "rain": 'Tiny rain, dare block my territory patrol?',
        "snow": 'Snow covers the ground, and I take charge of the whole desk.',
        "cloudy": 'Dark clouds gathering? Perfect timing to advance according to plan.',
        "wind": 'No matter how strong the wind, it cannot move my majesty.',
        "unknown": "Report today's schedule, I'll make the final decision.",
    },
    "local": {
        "sunny": 'Local weather is sunny; you can still bask in the sun without connecting online.',
        "rain": 'Rain means staying indoors, saving power and effort.',
        "snow": 'Snowy days work offline most stably, not occupying bandwidth.',
        "cloudy": 'Overcast days run normally without needing external services.',
        "wind": "No matter how strong the wind, the process won't drop.",
        "unknown": "Weather data isn't connected; processing as indoor constant temperature.",
    },
    "search": {
        "sunny": 'Retrieved: Sufficient sunlight, moderate UV radiation.',
        "rain": 'Found it: High precipitation probability, suggest bringing an umbrella.',
        "snow": 'Data shows snowy roads are slippery; note to keep warm.',
        "cloudy": 'Cloud coverage is high, visibility remains acceptable.',
        "wind": 'Wind speed rising; keywords: windproof.',
        "unknown": 'No real-time data available; suggest turning on weather forecast.',
    },
    "nostalgia": {
        "sunny": 'Such a sun reminds me of the windowsill I bathed in as a child...',
        "rain": 'The sound of rain makes me think of the days I hid under eaves before.',
        "snow": "It's been so long since I saw such big snow, back many years ago.",
        "cloudy": 'A gray sky is perfect for flipping through old photos.',
        "wind": "There's a familiar scent in the wind, like old book pages.",
        "unknown": "I can't remember the weather, but I do remember what happened that day.",
    },
    "overlap": {
        "sunny": 'Half want to bask in the sun, half want to hide in shade...',
        "rain": 'Left paw wants to hear rain, right paw fears getting wet, indecisive~',
        "snow": 'Feeling cold on one side, wanting to reach out and catch snow on the other.',
        "cloudy": "Today's me is a bit more hesitant than the clouds.",
        "wind": 'The wind has scattered my thoughts; two of us each say half.',
        "unknown": 'Two weather conditions are stacked together in my brain.',
    },
    "code": {
        "sunny": 'Sufficient light; suitable for running a test pass.',
        "rain": 'if it rains: bring an umbrella else: get soaked like a wet cat.',
        "snow": 'On snowy days, try/except gloves to prevent cold anomalies.',
        "cloudy": 'The clouds hid the sun, returning 100% cloak.',
        "wind": 'High wind speed detected; suggest fixing window-side variables.',
        "unknown": 'weather = None, take the default branch~.',
    },
    "translate": {
        "sunny": 'Sunny — Sunny, that warm and cozy kind.',
        "rain": 'Rain — Rain, dripping and tapping.',
        "snow": 'Snow — Snow, white and quiet.',
        "cloudy": 'Cloudy — Overcast, clouds moving slowly.',
        "wind": 'Windy — Windy, ears will shake.',
        "unknown": 'Weather unknown, translate it as "accompanying you" first.',
    },
    "writing": {
        "sunny": "Write this beam of light into today's opening.",
        "rain": 'Rain is the comma falling for me as the sky changes color.',
        "snow": 'Snow leaves the world blank, waiting for the next sentence to be written.',
        "cloudy": 'A gray day is suitable for writing some slow sentences.',
        "wind": 'The wind turned the manuscript paper, changing my paragraph for me.',
        "unknown": 'Weather undecided; the story starts from the desk edge.',
    },
    "rant": {
        "sunny": 'Big sun makes people lazy; who rules that we must be energetic!',
        "rain": "It's raining again, and the umbrella always gets lost, ridiculous!",
        "snow": 'Snow is beautiful, but my paw pads freeze terribly, okay!',
        "cloudy": 'Gray all day long, no motivation even to complain.',
        "wind": 'The wind blows my fur into a bird nest; who will manage it!',
        "unknown": "Even the weather won't give an exact forecast, hmph.",
    },
    "kitchen": {
        "sunny": 'This kind of day is best for some chilled dried fish~',
        "rain": 'Rainy days call for a bowl of soup, warming to the paw tips.',
        "snow": "It's snowing; hot milk with cookies is just right!",
        "cloudy": 'Overcast days have no appetite; come with a small snack?',
        "wind": "Wind strong, don't blow away the bento box~",
        "unknown": "No matter what weather, first check if there's food in the bowl.",
    },
    "sleep": {
        "sunny": 'Sunlight like a blanket; close eyes for five more minutes...',
        "rain": 'Rain sound most hypnotic, huffing...',
        "snow": 'Snowy days are quiet, suitable for sleeping until evening.',
        "cloudy": 'Gray and misty, eyelids also sink down...',
        "wind": 'The wind blows hard, making dreams softer...',
        "unknown": "What the sky looks like doesn't matter; just sleep for a while~",
    },
    "group": {
        "sunny": 'Everyone, today is best for collective sunbathing; I lead the team!',
        "rain": "Rainy day assembly! Each bring your own umbrella, don't fall behind~",
        "snow": 'All eyes on snow; no one allowed to leave first.',
        "cloudy": 'Overcast days also meet normally; agenda: how to keep warm.',
        "wind": 'Wind strong, queue up closer~',
        "unknown": "Today's weather undecided; keep formation first!",
    },
    "weather": {
        "sunny": 'Little Sunny reports: Sunny, good for grooming and daydreaming ☀',
        "rain": 'Little Sunny reports: Rainy, remember to bring an umbrella when going out 🌧',
        "snow": 'Little Sunny reports: Snowfall, watch paw pads for warmth ❄',
        "cloudy": 'Little Sunny reports: Overcast, clouds moving slowly ☁',
        "wind": 'Little Sunny reports: Windy, remember to press ears down 🍃',
        "unknown": 'Little Sunny reports: No real-time data; indoor companionship index full 🐾',
    },
}
# 主猫心情对应的差异化尾句（平静时不追加）
PARTNER_MOOD_TAILS = {
    "chat": {'Happy': "When you're happy, I wag my tail with you!", 'Upset': 'Rub against you, no longer sad~', 'Hungry': 'Share me a piece of dried fish, okay?'},
    "counsel": {'Happy': 'This happiness is worth remembering well.', 'Upset': "I'm here; put your grievances in my place first.", 'Hungry': 'Take care of yourself first, then others, okay?'},
    "study": {'Happy': "Status just right; record another one while it's hot~", 'Upset': 'Rest for five minutes then continue; higher efficiency.', 'Hungry': 'Supplement some energy; only then can the brain turn around.'},
    "social": {'Happy': "Let's go and share your good mood with friends!", 'Upset': "Come, talk to someone so you won't feel stuffy.", 'Hungry': "Let's get a meal buddy together~"},
    "power": {'Happy': "Well done for today's performance.", 'Upset': 'Who bullied you? Name them', 'Hungry': 'Immediate supply, no starving allowed.'},
    "local": {'Happy': 'Local emotion cache updated to: Happy.', 'Upset': 'Companion mode switched on, offline now.', 'Hungry': 'Suggest immediate feeding task execution.'},
    "search": {'Happy': "Retrieved: Master's mood is rising.", 'Upset': 'Emotion keyword marked: Needs comfort.', 'Hungry': 'Low energy detected, suggest feeding.'},
    "nostalgia": {'Happy': 'This smile looks exactly like it used to...', 'Upset': 'When you were sad before, you always stayed by my side.', 'Hungry': 'Back then, one meal could make the whole day smell good.'},
    "overlap": {'Happy': 'Half for your joy, half from my own spinning excitement~', 'Upset': 'I want to hug both of us', 'Hungry': "One is hungry, the other also says they're hungry..."},
    "code": {'Happy': 'mood = HAPPY, status normal ✓', 'Upset': 'Caught a SadException, soothing now...', 'Hungry': 'hunger > threshold, please feed me.'},
    "translate": {'Happy': 'Happy — You are happy today', 'Upset': 'Sad — Give you a quiet hug', 'Hungry': 'Hungry — Time for dinner'},
    "writing": {'Happy': 'This page records your bright moments for you.', 'Upset': 'Let this page close gently first.', 'Hungry': 'Write hunger as a gentle reminder to eat.'},
    "rant": {'Happy': 'Rarely happy, so no complaining today!', 'Upset': "Who made you unhappy? I'll scold them on your behalf!", 'Hungry': 'Starving like this and still holding back, eat now!'},
    "kitchen": {'Happy': "Add an extra meal if you're happy! Which dish do you want?", 'Upset': "I've saved the softest piece of pastry for you~", 'Hungry': 'The bowl is empty! Open dinner immediately!'},
    "sleep": {'Happy': 'Sleep with a good dream...', 'Upset': 'Come close, let me accompany you to calm down slowly...', 'Hungry': 'Mmm... Eat one bite first before sleeping...'},
    "group": {'Happy': "All staff notification: Master's mood is great!", 'Upset': 'Everyone quiet down, first accompany the master to calm down.', 'Hungry': 'Gather for meal, no one allowed to be absent!'},
    "weather": {'Happy': 'Xiao Qing reports: Mood sunny, good for playing~ ☀', 'Upset': 'Xiao Qing reports: Local rain clouds, good for a hug 🌧', 'Hungry': 'Xiao Qing reports: Low energy, good for feeding 🍚'},
}
PARTNER_WEATHER_ACTIONS = ("snooze", "cuddle", "watch", "idle", "shake", "spin")


def partner_weather_mood_reaction(mode, weather_desc, mood='Calm',
                                  night=False, rng=None):
    """面具伙伴针对外部天气 + 主猫心情的专属一句话与动作。"""
    import random as _rnd
    _r = rng or _rnd
    _m = mode if mode in PARTNER_WEATHER_LINES else "chat"
    _mw = pet_mood_weather(weather_desc, mood, night)
    _key = _mw["key"]
    _lines = PARTNER_WEATHER_LINES[_m]
    _line = _lines.get(_key) or _lines["unknown"]
    _tail = PARTNER_MOOD_TAILS[_m].get(mood, "")
    if _tail:
        _line = _line + " " + _tail
    _act = _mw["action"]
    if _act not in PARTNER_WEATHER_ACTIONS:
        _act = "idle"
    if night and _act in ("spin", "shake"):
        _act = "cuddle"
    if mood in ('Upset', 'Hungry') and _act in ("spin", "shake", "snooze", "watch", "idle"):
        _act = "cuddle"
    return {"mode": _m, "name": partner_mask_name(_m),
            "weather_key": _key, "mood": mood,
            "line": _line, "action": _act,
            "text": "%s：%s" % (partner_mask_name(_m), _line)}


def partner_weather_mood_checks():
    _weathers = ('Sunny', 'Light Rain', 'Moderate snow', 'Cloudy', 'Strong wind', "")
    _moods = ('Happy', 'Calm', 'Upset', 'Hungry')
    for _m in MODE_SKIN_UI_ORDER:
        for _w in _weathers:
            for _md in _moods:
                for _n in (False, True):
                    _r = partner_weather_mood_reaction(_m, _w, _md, _n)
                    assert _r["line"] and _r["action"] in PARTNER_WEATHER_ACTIONS
                    assert _r["name"] and _r["text"]
        assert len(set(PARTNER_WEATHER_LINES[_m].values())) == 6, 'Different weather lines required for same persona'
    assert partner_weather_mood_reaction("weather", 'Sunny')["line"].startswith('Little Sunny reports')
    assert partner_weather_mood_reaction("code", 'Light Rain')["line"] != partner_weather_mood_reaction("kitchen", 'Light Rain')["line"]
    assert partner_weather_mood_reaction("chat", 'Sunny', 'Upset', True)["action"] == "cuddle"
    assert partner_weather_mood_reaction("chat", 'Sunny') == partner_weather_mood_reaction("chat", 'Sunny'), 'Status must remain stable'
    _uniq = {partner_weather_mood_reaction(m, 'Light Rain')["line"]
             for m in MODE_SKIN_UI_ORDER}
    assert len(_uniq) == len(MODE_SKIN_UI_ORDER), 'Different personality lines under same weather conditions must differ.'
    return True


# =============================================================
#  v2.8.10：一键诊断信息 + 功能总览目录
# =============================================================
DIAG_LOG_FILE = "diagnostics.json"
DIAG_LOG_MAX = 40


def diag_log(data_dir, where, message, max_items=DIAG_LOG_MAX):
    """追加一条脱敏异常记录（不记录密钥与完整存档内容）。"""
    import datetime
    p = os.path.join(data_dir, DIAG_LOG_FILE)
    try:
        items = _save_read_json(p, [])
        if not isinstance(items, list):
            items = []
    except Exception:
        items = []
    s = str(message or "")
    # 避免误把密钥写进诊断日志
    for _k in ("api_key", "authorization", "token", "password"):
        if _k in s.lower():
            s = s.split(_k, 1)[0] + "<redacted>"
    items.append({
        "t": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "where": str(where)[:40],
        "message": s[:220],
    })
    items = items[-max_items:]
    try:
        _save_write_json(p, items)
    except Exception:
        pass
    return len(items)


def diagnostic_report(data_dir, app_version=""):
    """生成脱敏诊断报告：版本、系统模式、各类数量、存档完整性与最近异常。"""
    import datetime
    import platform
    _state = _save_read_json(os.path.join(data_dir, "state.json"), {})
    if not isinstance(_state, dict):
        _state = {}
    _json_files = list(SAVE_EXPORT_FILES) + [DIAG_LOG_FILE]
    _ok, _bad, _absent = [], [], []
    for _fn in _json_files:
        _p = os.path.join(data_dir, _fn)
        if not os.path.exists(_p):
            _absent.append(_fn)
            continue
        try:
            with open(_p, "r", encoding="utf-8") as f:
                json.load(f)
            _ok.append(_fn)
        except Exception:
            _bad.append(_fn)

    def _count_file(fn):
        _v = _save_read_json(os.path.join(data_dir, fn), None)
        return len(_v) if isinstance(_v, (list, dict)) else 0

    def _count_dir(dn):
        _p = os.path.join(data_dir, dn)
        try:
            return len([x for x in os.listdir(_p) if not x.startswith(".")])
        except Exception:
            return 0

    _stats = _state.get("stats") if isinstance(_state.get("stats"), dict) else {}
    _errs = _save_read_json(os.path.join(data_dir, DIAG_LOG_FILE), [])
    if not isinstance(_errs, list):
        _errs = []
    return {
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "version": app_version or APP_VERSION,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "data_dir": data_dir,
        "state": {
            "name": _state.get("name", 'Tuanzi'),
            "life_mode": _state.get("life_mode", "youth"),
            "dev_mode": bool(_state.get("dev_mode", False)),
            "skin": _state.get("skin", ""),
            "persona_tint_level": _state.get("persona_tint_level", "vivid"),
            "ai_mode": _state.get("ai_mode", "chat"),
            "bond": _state.get("bond", 0),
            "stats": {k: _stats.get(k, 0) for k in (
                "feeds", "pets", "plays", "clicks", "chats", "launches")},
            "skin_origins_got": len(_state.get("skin_origins_got") or []),
            "milestones": len(_state.get("milestones") or []),
            "reminders": len(_state.get("reminders") or []),
            "saved_at": _state.get("saved_at", ""),
        },
        "counts": {
            "custom_skins": _count_dir(CUSTOM_SKIN_DIR_NAME),
            "partners": _count_dir(PARTNER_DIR_NAME),
            "journal_days": _count_dir(JOURNAL_DIR_NAME),
            "gifts": _count_dir("gifts"),
            "custom_personas": _count_file(CUSTOM_PERSONA_FILE),
            "skits": _count_file(SKIT_FILE),
            "otherworld_bonds": _count_file(OW_BOND_FILE),
            "memory": _count_file("memory.json"),
            "diary": _count_file("diary.json"),
            "journal": _count_file("journal.json"),
            "study": _count_file("study.json"),
            "social": _count_file("social.json"),
        },
        "integrity": {"json_ok": len(_ok), "json_bad": _bad, "absent": _absent},
        "recent_errors": _errs[-10:],
    }


def diagnostic_text(report):
    """把诊断报告渲染成可直接粘贴给开发者的人话文本。"""
    _st = report.get("state", {})
    _cn = report.get("counts", {})
    _ig = report.get("integrity", {})
    _lines = [
        'Tuanzi Desktop Pet · Diagnostic Info',
        'Time: %s' % report.get("generated_at", ""),
        'Version: %s' % report.get("version", ""),
        'System: %s / Python %s' % (report.get("platform", ""),
                                 report.get("python", "")),
        'Data directory: %s' % report.get("data_dir", ""),
        '— Status —',
        'Name: %s | System Mode: %s | Developer Mode: %s' % (
            _st.get("name", ""), _st.get("life_mode", ""),
            'On' if _st.get("dev_mode") else 'Off'),
        'Current Skin: %s | Mask Intensity: %s | Chat Mode: %s' % (
            _st.get("skin", ""), _st.get("persona_tint_level", ""),
            _st.get("ai_mode", "")),
        'Bond: %s | Unlit Origins: %s | Milestones: %s' % (
            _st.get("bond", 0), _st.get("skin_origins_got", 0),
            _st.get("milestones", 0)),
        'Interaction stats: %s' % _st.get("stats", {}),
        '— Content Count —',
        'Custom Skin %s | Companion Save %s | Journal Days %s | Gifts %s' % (
            _cn.get("custom_skins", 0), _cn.get("partners", 0),
            _cn.get("journal_days", 0), _cn.get("gifts", 0)),
        'Custom Persona Card %s | Little Play %s | Inner World Relationship %s' % (
            _cn.get("custom_personas", 0), _cn.get("skits", 0),
            _cn.get("otherworld_bonds", 0)),
        'Memory %s | Inner Diary %s | Mood Diary %s | Study/Social Notes %s/%s' % (
            _cn.get("memory", 0), _cn.get("diary", 0), _cn.get("journal", 0),
            _cn.get("study", 0), _cn.get("social", 0)),
        '— Save Integrity —',
        'Can parse JSON: %s items; Damaged: %s; Missing (optional): %s' % (
            _ig.get("json_ok", 0),
            ", ".join(_ig.get("json_bad") or []) or 'None',
            ", ".join(_ig.get("absent") or []) or 'None'),
        '— Abnormal activity —',
    ]
    _errs = report.get("recent_errors") or []
    if _errs:
        for _e in _errs:
            _lines.append("[%s] %s：%s" % (
                _e.get("t", ""), _e.get("where", ""),
                _e.get("message", "")))
    else:
        _lines.append('No recorded anomalies yet')
    return "\n".join(_lines) + "\n"


def diagnostic_checks():
    import tempfile
    import shutil
    d = tempfile.mkdtemp(prefix="tzdiag_")
    try:
        _save_write_json(os.path.join(d, "state.json"), {
            "name": 'Tuanzi', "life_mode": "youth", "bond": 12,
            "stats": {"feeds": 3}, "skin_origins_got": ['Original']})
        with open(os.path.join(d, "study.json"), "w", encoding="utf-8") as f:
            f.write("{bad json")
        assert diag_log(d, 'Test', 'api_key=SECRET must not be leaked') == 1
        _r = diagnostic_report(d, "2.8.10")
        assert _r["version"] == "2.8.10"
        assert _r["state"]["bond"] == 12
        assert "study.json" in _r["integrity"]["json_bad"]
        assert "SECRET" not in open(
            os.path.join(d, DIAG_LOG_FILE), encoding="utf-8").read()
        _t = diagnostic_text(_r)
        assert 'Tuanzi Desktop Pet · Diagnostic Info' in _t and 'No recorded anomalies yet' not in _t
        assert "<redacted>" in _t
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return True


# 功能总览目录：双端共用同一份清单，点击动作由平台层映射
FEATURE_CATALOG = (
    ('Companion interaction', 'Feed / Play / Pet', 'Feed Tuanzi with dried fish, rice balls, etc., to increase fullness and bond'),
    ('Companion interaction', 'Chat & Persona Modes', 'Talking to Tuanzi switches 17 persona mask chat modes.'),
    ('Companion interaction', 'Bento Menu', 'Use dried fish, sticky rice balls, etc. in stock for lunchbox'),
    ('Companion interaction', 'Desk Notes', 'See the small notes Tuanzi wrote while you were away'),
    ('Companion interaction', 'Reminders', 'Let Tuanzi remember your to-do items for you'),
    ('Skin and persona', '175-Skin Codex', 'View all skins, rarity, color palettes, and acquisition reasons'),
    ('Skin and persona', 'Import Custom Skin', "Choose an image as Tuanzi's new skin"),
    ('Skin and persona', 'Persona Tint Level', 'Soft / Standard / Bright three levels; main cat and companion sync take effect.'),
    ('Inner world and companions', 'Otherworld Persona Hall', 'Five scenes of personas, relationship network, and schedules'),
    ('Inner world and companions', 'Summon Persona Companion', 'Bring persona masks to the desktop as companions, permanent skin change retained'),
    ('Inner world and companions', "Tuanzi's Status Today", "External weather × mood, plus companion's exclusive reactions"),
    ('Inner world and companions', 'Home Thumbnail', "Draw the companion's little den as a mini map"),
    ('Records and memories', 'Mood Journal', 'View daily mood records and weekly reports'),
    ('Records and memories', "Tuanzi's Memories / Diary", "Echo long-term memory and Tuanzi's inner diary"),
    ('Records and memories', 'Bond Archive', 'Bond level, journal, memories, and achievements'),
    ('Records and memories', 'Our Story', 'Chapters automatically written from companion history'),
    ('Records and memories', "Today's Tuanzi Journal", 'Daily interaction summary, post-monthly generation of postcard'),
    ('Records and memories', 'Month-end Postcard', 'Print a card for the days spent accompanying in one month'),
    ('Creation and sharing', 'Workshop', 'Create persona cards, dye skins, write skits and export share codes'),
    ('Creation and sharing', 'Import Workshop Share Code', 'Paste TZ2:P:/S:/K: share code into the database.'),
    ('Creation and sharing', 'Export Sticker', "Export Tuanzi's expressions as images"),
    ('Creation and sharing', 'Monthly Companionship Report', "Generate this month's companion statistics"),
    ('Creation and sharing', 'Codeword Room', 'Enter the same secret code room with other Tuanzi to visit and play mini-games'),
    ('System and data', 'System Mode', 'Child / Youth / Mental Health / Elderly mode true cropping.'),
    ('System and data', 'Hidden developer mode', 'Set bottom build, click 5 times to unlock all functions.'),
    ('System and data', 'Check for Updates', 'Check and update one-click from GitHub'),
    ('System and data', 'Save export / import', 'Export .tzsave to another computer to continue raising.'),
    ('System and data', 'Export Diagnostics', 'Package version, mode, quantity, integrity, and recent anomalies'),
    ('System and data', 'Feature Catalog', 'This page searches and directs to all functional entry points.'),
    ('Skin and persona', 'Weather Skin', 'Automatically adjusts fur color based on outdoor weather and day/night; can be toggled.'),
    ('Skin and persona', 'Zone Dyeing', 'Body/ear/tail/accessory/mask color separately and export share codes.'),
    ('Skin and persona', 'Material Feel', 'Velvet/Ceramic/Jelly/Glass/Metal; touch dialogue and luster differ for each.'),
    ('Skin and persona', 'Random Outfit', 'Collect milestones to unlock, then randomly draw from already lit skins.'),
    ('Inner world and companions', 'Companion Relationship Graph', 'Draw the compatibility and banter between personalities into a relationship network.'),
    ('Inner world and companions', 'Desk Duty Roster', 'Assign small duties like delivering newspapers, checking weather, or drinking water to companions based on their persona.'),
    ('Inner world and companions', 'Send Companion on a Trip', 'When companions go out to visit, they bring back souvenirs and increase relationship value.'),
    ('Inner world and companions', 'Companion Group Photo', 'Arrange present companions into a group photo with exclusive nicknames attached.'),
)


def feature_catalog_filter(query=""):
    q = str(query or "").strip().lower()
    if not q:
        return list(FEATURE_CATALOG)
    return [e for e in FEATURE_CATALOG
            if q in (" ".join(e)).lower()]


def feature_catalog_checks():
    assert len(FEATURE_CATALOG) >= 25
    assert len({e[1] for e in FEATURE_CATALOG}) == len(FEATURE_CATALOG), 'Name must be unique'
    assert {'Companion interaction', 'Skin and persona', 'Inner world and companions',
            'Records and memories', 'Creation and sharing', 'System and data'} == {e[0] for e in FEATURE_CATALOG}
    assert len(feature_catalog_filter('Save')) >= 1
    assert len(feature_catalog_filter('Keyword xyz does not exist')) == 0
    assert feature_catalog_filter() == list(FEATURE_CATALOG)
    return True


# =====================================================================
#  v2.8.11：皮肤四项（气象 / 分区染色 / 材质手感 / 里程碑实体化）
#           + 伙伴四项（关系网 / 值班职责 / 出差旅行 / 合影与称呼）
#  纯逻辑层：不碰平台 API，两端共用。
# =====================================================================

# ---------- 皮肤 1：气象皮肤（外部天气 × 时段 → 毛色倍率） ----------
WEATHER_SKIN_RULES = {
    'Sunny':     (1.06, 1.02, 0.94, 'Sunny day warm light'),
    'Cloudy':   (1.01, 1.01, 1.00, 'Cloudy soft glow'),
    'Overcast':     (0.96, 0.98, 1.02, 'Overcast thin mist'),
    'Foggy':     (1.02, 1.02, 1.04, 'Foggy hazy'),
    'Light Rain':   (0.92, 0.99, 1.09, 'Rainy micro-blue'),
    'Moderate rain':   (0.90, 0.98, 1.10, 'Rainy quiet color'),
    'Heavy rain':   (0.88, 0.97, 1.12, 'Thunderstorm deep blue'),
    'Showers':   (0.93, 0.99, 1.08, 'Showery cool breeze'),
    'Thunderstorm': (0.89, 0.92, 1.10, 'Lightning flash'),
    'Light snow':   (1.05, 1.07, 1.12, 'First snow white tint'),
    'Moderate snow':   (1.06, 1.08, 1.14, 'Snow day silver dress'),
    'Heavy snow':   (1.08, 1.10, 1.16, 'Heavy snow pure white'),
    'Strong wind':   (0.98, 1.00, 1.06, 'Wind rises cold clear'),
}


def weather_skin_mult(weather_desc, night=False):
    """天气描述 + 是否夜晚 → (rm, gm, bm, 气象皮肤名)；室内无天气时不改变毛色。"""
    key = str(weather_desc or "").strip()
    rule = WEATHER_SKIN_RULES.get(key)
    if rule is None:
        for k, v in WEATHER_SKIN_RULES.items():
            if k in key:
                rule = v
                break
    if rule is None:
        if night:
            return (0.86, 0.89, 1.03, 'Night is quiet and blue')
        return (1.0, 1.0, 1.0, 'Indoor temperature constant')
    rm, gm, bm, label = rule
    if night:
        rm, gm, bm = rm * 0.88, gm * 0.90, bm * 1.03
        label = 'Night·' + label
    return (round(rm, 3), round(gm, 3), round(bm, 3), label)


def weather_skin_checks():
    assert weather_skin_mult("")[:3] == (1.0, 1.0, 1.0)
    assert weather_skin_mult('Light Rain')[2] > 1.0
    assert weather_skin_mult('Heavy snow')[0] > 1.0
    _n = weather_skin_mult('Sunny', True)
    assert 'Night' in _n[3] and _n[0] < weather_skin_mult('Sunny')[0]
    assert len(WEATHER_SKIN_RULES) >= 10
    return True


# ---------- 皮肤 2：分区染色（身体 / 耳朵 / 尾巴 / 配饰 / 面具） ----------
SKIN_ZONES = ("body", "ears", "tail", "accessory", "mask")
SKIN_ZONE_LABELS = {
    "body": 'Body', "ears": 'Ears', "tail": 'Tail',
    "accessory": 'Accessories', "mask": 'Mask',
}
_V2_ZONE_PREFIX = "TZ2:Z:"


def _zone_clamp(v):
    try:
        return round(max(0.1, min(2.0, float(v))), 3)
    except Exception:
        return 1.0


def skin_zone_preset(name, zones=None):
    """构造分区染色预设：zones = {zone: (r,g,b)}，缺省 1.0。"""
    z = {}
    for key in SKIN_ZONES:
        rgb = (zones or {}).get(key, (1.0, 1.0, 1.0))
        if not isinstance(rgb, (list, tuple)) or len(rgb) < 3:
            rgb = (1.0, 1.0, 1.0)
        z[key] = [_zone_clamp(rgb[0]), _zone_clamp(rgb[1]), _zone_clamp(rgb[2])]
    return {"name": str(name or 'Zone-dyed Skin').strip()[:48] or 'Zone-dyed Skin', "z": z}


def skin_zone_mult(pre, zone="body"):
    p = pre if isinstance(pre, dict) else {}
    z = p.get("z") if isinstance(p.get("z"), dict) else {}
    rgb = z.get(zone, (1.0, 1.0, 1.0))
    if not isinstance(rgb, (list, tuple)) or len(rgb) < 3:
        rgb = (1.0, 1.0, 1.0)
    return tuple(_zone_clamp(v) for v in rgb[:3])


def skin_zone_share_code(pre):
    import json as _j
    p = pre if isinstance(pre, dict) and isinstance(pre.get("z"), dict) else None
    if p is None:
        raise ValueError('Partition preset illegal')
    clean = skin_zone_preset(p.get("name"), p["z"])
    raw = _j.dumps(clean, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _V2_ZONE_PREFIX + _v2_b64.urlsafe_b64encode(raw).decode("ascii")


def skin_zone_import_code(code):
    import json as _j
    s = str(code or "").strip()
    if not s.startswith(_V2_ZONE_PREFIX):
        raise ValueError('Not a partition dye sharing code')
    try:
        obj = _j.loads(_v2_b64.urlsafe_b64decode(
            s[len(_V2_ZONE_PREFIX):].encode("ascii")).decode("utf-8"))
    except Exception:
        raise ValueError('Sharing code damaged')
    if not isinstance(obj, dict) or not isinstance(obj.get("z"), dict):
        raise ValueError('Share code content illegal')
    return skin_zone_preset(obj.get("name"), obj["z"])


SKIN_ZONE_TEMPLATES = (
    ('Tortoiseshell multi-color', {"ears": (1.45, 0.72, 0.55), "tail": (1.35, 0.80, 0.60),
                  "accessory": (0.72, 0.76, 0.85)}),
    ('Snow cap gradient', {"ears": (1.25, 1.28, 1.32), "tail": (1.18, 1.20, 1.26),
                  "body": (0.94, 0.98, 1.06)}),
    ('Scarf clash color', {"accessory": (1.55, 0.62, 0.68), "mask": (1.06, 1.04, 0.98)}),
    ('Persona mask contrast', {"mask": (0.68, 0.86, 1.38), "ears": (1.24, 1.08, 0.76)}),
)


def skin_zone_masks(img):
    """按猫图 alpha 包围盒生成 5 个分区蒙版（L 模式，透明区恒为 0）。"""
    alpha = img.convert("RGBA").split()[3]
    box = alpha.getbbox()
    if not box:
        blank = Image.new("L", img.size, 0)
        return {k: blank.copy() for k in SKIN_ZONES}
    x0, y0, x1, y1 = box
    w = max(1, x1 - x0)
    h = max(1, y1 - y0)
    full = Image.new("L", img.size, 0)
    ImageDraw.Draw(full).rectangle(box, fill=255)
    masks = {"body": full}
    ears = Image.new("L", img.size, 0)
    ImageDraw.Draw(ears).rectangle(
        (x0, y0, x1, y0 + int(h * 0.30)), fill=255)
    masks["ears"] = ears
    tail = Image.new("L", img.size, 0)
    ImageDraw.Draw(tail).rectangle(
        (x0 + int(w * 0.68), y0 + int(h * 0.32), x1, y1), fill=255)
    masks["tail"] = tail
    acc = Image.new("L", img.size, 0)
    ImageDraw.Draw(acc).rectangle(
        (x0 + int(w * 0.22), y0 + int(h * 0.76),
         x0 + int(w * 0.78), y1), fill=255)
    masks["accessory"] = acc
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse(
        (x0 + int(w * 0.30), y0 + int(h * 0.24),
         x0 + int(w * 0.70), y0 + int(h * 0.56)), fill=255)
    masks["mask"] = mask
    for k, m in masks.items():
        # 与 alpha 求交，保证透明像素不被染色
        from PIL import ImageChops
        masks[k] = ImageChops.multiply(m, alpha)
    return masks


def custom_skin_save_zoned(data_dir, name, zone_pre, base_img=None):
    """按分区倍率染底图并存为自制皮肤 PNG，返回 (ok, 名字或错误)。"""
    try:
        if base_img is None:
            return (False, 'Missing background image, please pass cat image from platform layer')
        src = base_img.convert("RGBA")
        r, g, b, a = src.split()
        masks = skin_zone_masks(src)
        cur = src
        for zone in SKIN_ZONES:
            rm, gm, bm = skin_zone_mult(zone_pre, zone)
            if rm == 1.0 and gm == 1.0 and bm == 1.0:
                continue
            rlut = [min(255, int(v * rm)) for v in range(256)]
            glut = [min(255, int(v * gm)) for v in range(256)]
            blut = [min(255, int(v * bm)) for v in range(256)]
            dyed = Image.merge("RGBA", (r.point(rlut), g.point(glut), b.point(blut), a))
            cur = Image.composite(dyed, cur, masks[zone])
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        try:
            cur.save(tmp, "PNG")
            ok, final = import_custom_skin(tmp, data_dir, name)
            return (ok, final)
        finally:
            try:
                os.remove(tmp)
            except Exception:
                pass
    except Exception as e:
        return (False, 'Zone coloring save failed: %s' % e)


def skin_zone_checks():
    pre = skin_zone_preset('Tortoiseshell', {"ears": (1.4, 0.7, 0.6)})
    assert skin_zone_mult(pre, "ears") == (1.4, 0.7, 0.6)
    assert skin_zone_mult(pre, "body") == (1.0, 1.0, 1.0)
    code = skin_zone_share_code(pre)
    assert code.startswith(_V2_ZONE_PREFIX)
    back = skin_zone_import_code(code)
    assert back["name"] == 'Tortoiseshell' and back["z"]["ears"] == [1.4, 0.7, 0.6]
    assert len(SKIN_ZONE_TEMPLATES) >= 4 and len(SKIN_ZONES) == 5
    return True


# ---------- 皮肤 3：材质手感（绒 / 瓷 / 果冻 / 玻璃 / 金属） ----------
SKIN_MATERIALS = {
    "velvet": {
        "label": 'Velvet', "gloss": 0.0, "border": "#C9A06A",
        "touch": ('Soft to the touch, like a cloud rolled into a ball~',
                  'Fur brushing against the palm feels warm.', 'Purring sounds become fluffy too.')},
    "porcelain": {
        "label": 'Porcelain', "gloss": 0.35, "border": "#7AA9D6",
        "touch": ('Ding~ Smooth as a freshly fired small porcelain cat.',
                  'A gentle touch makes the glaze feel cool and smooth.', "Don't press too hard, or you'll chip off little corners.")},
    "jelly": {
        "label": 'Jelly', "gloss": 0.45, "border": "#E487A8",
        "touch": ('Bonk~ It bounced back soft and fluffy!',
                  'Fingers sink in then slowly spring back again.', 'Sweet, it shakes when swaying~')},
    "glass": {
        "label": 'Glass', "gloss": 0.65, "border": "#8CC6D9",
        "touch": ('Bright and clear, light leaks through the ear tips.',
                  'Dingling~ Crisp like bumping a small glass cup.', 'A tiny patch of sparkling reflection under sunlight.')},
    "metal": {
        "label": 'Metal', "gloss": 0.55, "border": "#B7A56A",
        "touch": ('Cool to touch, feels a bit heavy.',
                  'Dang~ Like tapping a tiny little bell.', 'Reflection slides down the tail in a circle.')},
}
SKIN_MATERIAL_ORDER = ("velvet", "porcelain", "jelly", "glass", "metal")


def skin_material(name, custom_tag=""):
    """按皮肤名稳定选材质；自制皮肤可用 custom_tag 显式指定。"""
    tag = str(custom_tag or "").strip().lower()
    if tag in SKIN_MATERIALS:
        return tag
    for k, v in SKIN_MATERIALS.items():
        if v["label"] in str(custom_tag or ""):
            return k
    return _stable_pick(str(name or 'Tuanzi'), list(SKIN_MATERIAL_ORDER))


def material_touch_line(material, rng=None):
    import random as _rnd
    m = SKIN_MATERIALS.get(material) or SKIN_MATERIALS["velvet"]
    return (rng or _rnd).choice(m["touch"])


def material_bubble_border(material):
    return (SKIN_MATERIALS.get(material) or SKIN_MATERIALS["velvet"])["border"]


def material_gloss_image(img, material, strength=1.0):
    """给高光材质叠一层顶缘柔光（低光泽材质原样返回）。

    v2.8.12：原来在脸部偏上叠的白色椭圆，在深色/黑色皮肤上会显成
    一团明显的灰白圆斑（用户说的「脸上的白点」）。改为只沿头顶/
    耳朵上缘铺一条很淡的渐变光泽，不落在脸部中央。
    """
    m = SKIN_MATERIALS.get(material) or SKIN_MATERIALS["velvet"]
    gloss = float(m["gloss"]) * float(strength)
    if gloss <= 0.01:
        return img
    try:
        out = img.convert("RGBA")
        alpha = out.split()[3]
        box = alpha.getbbox()
        if not box:
            return out
        x0, y0, x1, y1 = box
        w, h = max(1, x1 - x0), max(1, y1 - y0)
        hl = Image.new("RGBA", out.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(hl)
        for i in range(12):
            t = i / 12.0
            yy = y0 + int(h * (0.01 + 0.14 * t))
            d.line([(x0, yy), (x1, yy)],
                   fill=(255, 255, 255, int(30 * gloss * (1 - t))),
                   width=max(1, int(h * 0.025)))
        hl = hl.filter(ImageFilter.GaussianBlur(max(2, int(h * 0.018))))
        from PIL import ImageChops
        hl.putalpha(ImageChops.multiply(hl.split()[3], alpha))
        return Image.alpha_composite(out, hl)
    except Exception:
        return img


def skin_material_checks():
    assert len(SKIN_MATERIALS) == 5
    assert skin_material('Random', 'Jelly') == "jelly"
    assert skin_material('Random', "metal") == "metal"
    assert skin_material('Original') == skin_material('Original')
    assert material_bubble_border("glass").startswith("#")
    assert material_touch_line("jelly") in SKIN_MATERIALS["jelly"]["touch"]
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((10, 10, 70, 70), fill=(180, 120, 80, 255))
    assert material_gloss_image(im, "velvet") is im
    assert material_gloss_image(im, "glass") is not im
    return True


# ---------- 皮肤 4：收集里程碑实体化（相框 / 随机搭配） ----------
MILESTONE_PERKS = (
    {"at": 10, "key": "crest", "label": 'First meeting badge',
     "desc": 'Hang first meeting badge on codex header'},
    {"at": 25, "key": "frame", "label": 'Collector frame',
     "desc": 'Swap codex cards for double-line frame'},
    {"at": 50, "key": "random", "label": 'Random Outfit',
     "desc": 'One-click random draw of a full set of already lit skins'},
    {"at": 100, "key": "triple", "label": 'Closet choose three',
     "desc": 'Randomly match once, draw three sets, pick one'},
    {"at": 128, "key": "gold", "label": 'Full codex gold frame',
     "desc": 'Codex card gilded outline and exclusive seal'},
)


def milestone_perks(unlocked=0):
    u = int(unlocked or 0)
    return [dict(p, reached=u >= int(p["at"])) for p in MILESTONE_PERKS]


def milestone_frame_style(unlocked=0):
    u = int(unlocked or 0)
    if u >= 128:
        return {"name": 'Full codex gold frame', "border": "#D4A227", "width": 3,
                "badge": '✦ Full Codex'}
    if u >= 25:
        return {"name": 'Collector frame', "border": "#9A7B4F", "width": 2,
                "badge": '★ Collector'}
    if u >= 10:
        return {"name": 'First meeting badge', "border": "#C9A06A", "width": 1,
                "badge": '· First Meeting'}
    return {"name": 'Plain frame', "border": "#D8C9AF", "width": 1, "badge": ""}


def wardrobe_random_pick(skin_names, unlocked=0, rng=None, count=1):
    """从已点亮皮肤里随机抽 count 套；未达 50 款里程碑只允许 1 套。"""
    import random as _rnd
    names = [str(n) for n in (skin_names or []) if str(n or "").strip()]
    if not names:
        return []
    if int(unlocked or 0) < 50:
        count = 1
    else:
        count = max(1, min(3, int(count or 1)))
    r = rng or _rnd
    if count >= len(names):
        return list(names)
    return r.sample(names, count)


def milestone_perks_checks():
    p10 = milestone_perks(10)
    assert p10[0]["reached"] and not p10[1]["reached"]
    assert milestone_frame_style(128)["border"] == "#D4A227"
    assert len(wardrobe_random_pick(["a", "b", "c"], 10, count=3)) == 1
    assert len(wardrobe_random_pick(["a", "b", "c"], 100, count=3)) == 3
    assert len(MILESTONE_PERKS) == 5
    return True


# ---------- 伙伴 9：关系网可视化 ----------
def relation_graph(modes, bonds=None):
    """把人格关系网整理成可绘制的节点与连线（纯数据）。"""
    ms = [m for m in (modes or []) if m in MODE_SKIN_UI_ORDER]
    seen = set()
    ms = [m for m in ms if not (m in seen or seen.add(m))]
    nodes = [{"mode": m, "name": partner_mask_name(m), "degree": 0}
             for m in ms]
    idx = {m: i for i, m in enumerate(ms)}
    edges = []
    for i, a in enumerate(ms):
        for b in ms[i + 1:]:
            v = ow_bond_get(bonds, a, b)
            if v == 0:
                continue
            edges.append({"a": a, "b": b, "value": v,
                          "label": ow_affinity_pair(bonds, a, b),
                          "ai": idx[a], "bi": idx[b]})
            nodes[idx[a]]["degree"] += 1
            nodes[idx[b]]["degree"] += 1
    edges.sort(key=lambda e: -abs(e["value"]))
    return {"nodes": nodes, "edges": edges}


def relation_graph_text(graph):
    g = graph or {}
    lines = ['Partnership Network · %d present, %d relationships.' %
             (len(g.get("nodes") or []), len(g.get("edges") or []))]
    for e in (g.get("edges") or [])[:16]:
        na = next((n["name"] for n in g["nodes"] if n["mode"] == e["a"]), e["a"])
        nb = next((n["name"] for n in g["nodes"] if n["mode"] == e["b"]), e["b"])
        lines.append('· %s ↔ %s: %s (%s)' %
                     (na, nb, e["label"], "+" if e["value"] > 0 else "") + str(e["value"]))
    if not g.get("edges"):
        lines.append('Everyone is just acquaintances yet; let them chat together more~')
    return "\n".join(lines)


def draw_relation_graph(graph, width=520, cat_name='Tuanzi'):
    """PIL 绘制圆形关系图：暖色=投缘，冷色=拌嘴，节点大小按关系数。"""
    g = graph or {}
    nodes = g.get("nodes") or []
    w = max(320, int(width))
    h = int(w * 0.82)
    img = Image.new("RGB", (w, h), "#FFFBF3")
    d = ImageDraw.Draw(img)
    d.text((14, 10), "%s's companion network · %d present" % (cat_name, len(nodes)),
           fill="#5A4632")
    if not nodes:
        return img
    cx, cy = w / 2.0, h / 2.0 + 14
    rx, ry = w * 0.37, h * 0.34
    pos = {}
    n = len(nodes)
    for i, node in enumerate(nodes):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        pos[node["mode"]] = (cx + rx * math.cos(ang), cy + ry * math.sin(ang))
    for e in (g.get("edges") or []):
        p1, p2 = pos.get(e["a"]), pos.get(e["b"])
        if not p1 or not p2:
            continue
        v = int(e["value"])
        col = "#D08A2B" if v > 0 else "#5E86B8"
        d.line((p1[0], p1[1], p2[0], p2[1]), fill=col,
               width=max(1, min(4, 1 + abs(v) // 25)))
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        d.text((mx - 12, my - 6), e["label"], fill=col)
    for node in nodes:
        x, y = pos[node["mode"]]
        r = 16 + min(8, node["degree"] * 2)
        d.ellipse((x - r, y - r, x + r, y + r),
                  fill="#F5E4C8", outline="#9A7B4F", width=2)
        d.text((x - 14, y - 5), node["name"][:4], fill="#4A3725")
    return img


def relation_graph_checks():
    g = relation_graph(MODE_SKIN_UI_ORDER, ow_initial_bonds())
    assert len(g["nodes"]) == len(MODE_SKIN_UI_ORDER)
    assert any(e["value"] < 0 for e in g["edges"])
    txt = relation_graph_text(g)
    assert 'Partnership Network' in txt and 'Quarrel' in txt
    img = draw_relation_graph({"nodes": g["nodes"][:3], "edges": g["edges"][:1]})
    assert img.width >= 320 and img.height > 100
    return True


# ---------- 伙伴 10：桌边小职责（值班表） ----------
PARTNER_DUTIES = {
    "time": {
        "label": 'Time report', "modes": ("power", "study", "code"),
        "lines": ("It's currently %d o'clock, don't forget to stretch~",
                  "Hourly report: %d o'clock, remember to drink water.")},
    "weather": {
        "label": 'Weather broadcast', "modes": ("weather", "nostalgia", "social"),
        "lines": ('Outside is %s, remember to check the sky when going out~',
                  "Today outside is %s, I've recorded the wind by the window for you.")},
    "water": {
        "label": 'Remind to drink water', "modes": ("kitchen", "counsel", "sleep"),
        "lines": ('The cup is empty, take a sip before being busy~',
                  "Water needs to be warm, don't forget again.")},
    "night": {
        "label": 'Watch night', "modes": ("sleep", "power", "nostalgia"),
        "lines": ("It's late night, I'll guard the table corner for you, sleep peacefully~",
                  'I dimmed the lights a bit, goodnight.')},
    "bento": {
        "label": 'Bento management', "modes": ("kitchen", "social", "study"),
        "lines": ("I've packed away your bento box, I'll save it for your next meal~",
                  "I've counted up the dried fish stock, enough to eat for several meals!")},
    "mood": {
        "label": 'Mood care', "modes": ("counsel", "rant", "writing"),
        "lines": ('You worked hard today, hand over all unhappiness to me~',
                  "Want to rest for three minutes first, I'll accompany you in a moment of stillness.")},
}


def partner_duty_assign(modes, rng=None):
    """按人设给在场伙伴各派一项职责，尽量不重复。"""
    import random as _rnd
    r = rng or _rnd
    valid = [m for m in (modes or []) if m in MODE_SKIN_UI_ORDER]
    used = set()
    out = {}
    for m in valid:
        fit = [k for k, v in PARTNER_DUTIES.items()
               if m in v["modes"] and k not in used]
        if not fit:
            fit = [k for k in PARTNER_DUTIES if k not in used] or list(PARTNER_DUTIES)
        k = r.choice(fit)
        out[m] = k
        used.add(k)
    return out


def partner_duty_roster(assigned):
    lines = ['Desk duty schedule']
    for m, k in (assigned or {}).items():
        info = PARTNER_DUTIES.get(k)
        if info:
            lines.append("· %s → %s" % (partner_mask_name(m), info["label"]))
    if len(lines) == 1:
        lines.append('No companion on duty yet, summon a few first~')
    return "\n".join(lines)


def partner_duty_due(assigned, hour=None, weather="", mood="", rng=None):
    """按当前时段/天气/心情返回该说话的值班伙伴台词。"""
    import random as _rnd
    r = rng or _rnd
    try:
        hr = int(datetime.datetime.fromtimestamp(time.time()).hour
                 if hour is None else hour)
    except Exception:
        hr = 12
    due = []
    for m, k in (assigned or {}).items():
        info = PARTNER_DUTIES.get(k)
        if not info:
            continue
        hit = False
        if k == "time" and hr in (9, 12, 18, 21):
            hit = True
        elif k == "weather" and weather:
            hit = True
        elif k == "water" and hr in (10, 15, 20):
            hit = True
        elif k == "night" and (hr >= 22 or hr < 6):
            hit = True
        elif k == "bento" and hr in (11, 17):
            hit = True
        elif k == "mood" and mood in ('Upset', 'Hungry', 'Sad'):
            hit = True
        if hit:
            tpl = r.choice(info["lines"])
            if "%s" in tpl:
                line = tpl % (weather or 'Weather changes often')
            elif "%d" in tpl:
                line = tpl % hr
            else:
                line = tpl
            due.append({"mode": m, "name": partner_mask_name(m),
                        "duty": info["label"], "line": line})
    return due


def partner_duty_checks():
    a = partner_duty_assign(list(MODE_SKIN_UI_ORDER))
    assert len(a) == len(MODE_SKIN_UI_ORDER)
    assert 'desk duty' in partner_duty_roster(a).lower()
    d = partner_duty_due({"weather": "weather"}, hour=14, weather='Light Rain')
    assert len(d) == 1 and 'Light Rain' in d[0]["line"]
    d2 = partner_duty_due({"power": "time"}, hour=21)
    assert len(d2) == 1 and "21" in d2[0]["line"]
    return True


# ---------- 伙伴 11：出差 / 串门旅行 ----------
TRIP_DESTINATIONS = (
    'Windowsill flower market', 'Bakery downstairs', "Neighbor's balcony", 'Second shelf of bookcase',
    'Mailbox at the street corner', 'Little garden after rain', 'Warm light counter at convenience store',
)
TRIP_SOUVENIRS = ('A shiny button', 'Petal bookmark', 'Dried fish crumbs',
                  'Instant photo', 'Handwritten note', 'Glass marble')


def partner_trip_start(mode, now=None, rng=None, duration=180):
    """派某只面具伙伴出门，返回 trip dict（默认 3 分钟后回来）。"""
    import random as _rnd
    r = rng or _rnd
    t = float(time.time() if now is None else now)
    return {
        "mode": str(mode),
        "name": partner_mask_name(mode),
        "dest": r.choice(TRIP_DESTINATIONS),
        "souvenir": r.choice(TRIP_SOUVENIRS),
        "start": t,
        "end": t + max(30, int(duration)),
    }


def partner_trip_status(trips, now=None):
    """返回 (还在外面, 已到期列表)。"""
    t = float(time.time() if now is None else now)
    away, ready = [], []
    for k, v in (trips or {}).items():
        if not isinstance(v, dict):
            continue
        try:
            end = float(v.get("end", 0))
        except Exception:
            end = 0
        (ready if end <= t else away).append(dict(v, mode=v.get("mode", k)))
    return away, ready


def partner_trip_finish(trips, now=None, bonds=None, rng=None):
    """处理到期归来，返回 (剩余 trips, 事件列表)；事件含台词、纪念品与好感变化。"""
    import random as _rnd
    r = rng or _rnd
    trips = dict(trips or {})
    away, ready = partner_trip_status(trips, now=now)
    events = []
    for v in ready:
        mode = v.get("mode")
        name = v.get("name") or partner_mask_name(mode)
        delta = r.choice((3, 5, 8))
        events.append({
            "mode": mode,
            "name": name,
            "text": '%s returned from "%s", bringing back %s, relationship +%d~.' %
                    (name, v.get("dest", 'Outside'), v.get("souvenir", 'Small gift'), delta),
            "souvenir": v.get("souvenir", ""),
            "bond_delta": delta,
        })
        if bonds is not None and mode in MODE_SKIN_UI_ORDER:
            others = [m for m in MODE_SKIN_UI_ORDER if m != mode]
            if others:
                bonds = ow_bond_adjust(bonds, mode, r.choice(others), delta)
        trips.pop(mode, None)
        trips.pop(name, None)
    return trips, events


def partner_trip_checks():
    t0 = 1000.0
    a = partner_trip_start("weather", now=t0, duration=120)
    trips = {a["mode"]: a}
    away, ready = partner_trip_status(trips, now=t0 + 10)
    assert len(away) == 1 and not ready
    left, ev = partner_trip_finish(trips, now=t0 + 200, bonds=ow_initial_bonds())
    assert not left and len(ev) == 1
    assert 'returned' in ev[0]["text"].lower() and ev[0]["bond_delta"] > 0
    assert len(TRIP_DESTINATIONS) >= 5 and len(TRIP_SOUVENIRS) >= 5
    return True


# ---------- 伙伴 12：合影与专属称呼 ----------
ADDRESS_BY_TIER = (
    'Hey, you', 'Master', 'My buddy', 'Dearest person',
)


def partner_form_of_address(mode, bond=0):
    """按羁绊等级给每只面具伙伴一个专属称呼。"""
    tier = bond_level(bond)["level"] if isinstance(bond_level(bond), dict) else 0
    tier = max(0, min(len(ADDRESS_BY_TIER) - 1, int(tier)))
    base = ADDRESS_BY_TIER[tier]
    suffix = {
        "sleep": '(Goodnight partner)', "weather": ' (Sky Watcher)',
        "kitchen": '(Feeder official)', "code": '(debug partner)',
        "rant": '(Tree hole)', "nostalgia": '(Old times)',
    }.get(mode, "")
    return base + suffix


def partner_address_line(mode, bond, text):
    return "%s：%s" % (partner_form_of_address(mode, bond), str(text))


def partner_photo_caption(modes, title='Companion Group Photo', days_together=1):
    names = [partner_mask_name(m) for m in (modes or [])
             if m in MODE_SKIN_UI_ORDER]
    if not names:
        return '%s" · The desk side is still empty; summon a few companions first~.' % title
    return '%s" · %s and Tuanzi together on day %d.' % (
        title, ", ".join(names[:8]), max(1, int(days_together or 1)))


def draw_partner_group_photo(modes, cat_img=None, bonds=None, width=720,
                             title='Companion Group Photo', days_together=1):
    """把在场伙伴与主猫排成一张合影 PNG（含称呼与标题）。"""
    return _draw_group_photo_impl(modes, cat_img=cat_img, bonds=bonds,
                                  width=width, title=title,
                                  days_together=days_together)


def _draw_group_photo_impl(modes, cat_img=None, bonds=None, width=720,
                           title='Companion Group Photo', days_together=1):
    ms = [m for m in (modes or []) if m in MODE_SKIN_UI_ORDER][:10]
    w = max(420, int(width))
    h = 300
    img = Image.new("RGB", (w, h), "#FFF8EC")
    d = ImageDraw.Draw(img)
    d.rectangle((10, 10, w - 10, h - 10), outline="#D0A96A", width=2)
    d.text((22, 18), "'%s' · Day %d together" % (title, max(1, int(days_together or 1))),
           fill="#5A4632")
    # 主猫居中偏右，伙伴环绕
    if cat_img is not None:
        try:
            thumb = cat_img.convert("RGBA").resize((88, 88), Image.LANCZOS)
            img.paste(thumb, (w // 2 - 44, 92), thumb)
        except Exception:
            pass
    d.ellipse((w // 2 - 46, 90, w // 2 + 46, 182),
              outline="#C9A06A", width=2)
    n = len(ms)
    for i, m in enumerate(ms):
        ang = -math.pi / 2 + 2 * math.pi * i / max(1, n)
        x = w / 2 + (w * 0.34) * math.cos(ang)
        y = 148 + 78 * math.sin(ang)
        name = partner_mask_name(m)
        addr = partner_form_of_address(m, 0 if not bonds else
                                       max(0, sum(v for k, v in bonds.items()
                                                  if m in k.split("|"))))
        d.ellipse((x - 26, y - 26, x + 26, y + 26),
                  fill="#F5E4C8", outline="#9A7B4F", width=2)
        d.text((x - 20, y - 5), name[:4], fill="#4A3725")
        d.text((x - 34, y + 30), addr[:8], fill="#9A7B4F")
    d.text((22, h - 34), '— Photos of Tuanzi and Persona Mask companions —', fill="#9A7B4F")
    return img


def partner_photo_checks():
    a = partner_form_of_address("weather", 0)
    b = partner_form_of_address("weather", 100)
    assert a != b and 'Sky Watcher' in partner_form_of_address("weather", 10)
    assert partner_address_line("weather", 10, 'Hello').startswith('Master')
    assert 'Tuanzi' in partner_photo_caption(["weather", "sleep"], days_together=5)
    img = _draw_group_photo_impl(["weather", "sleep"], width=520, days_together=5)
    assert img.width == 520 and img.height == 300
    return True


def v2811_checks():
    assert weather_skin_checks()
    assert skin_zone_checks() and skin_material_checks()
    assert milestone_perks_checks()
    assert relation_graph_checks() and partner_duty_checks()
    assert partner_trip_checks() and partner_photo_checks()
    return True


# ---------- v2.8.12：材质高光不得在脸上形成白点（防回归） ----------
def face_gloss_checks():
    """黑底上叠各高光材质，脸部中央不得出现明显亮斑。"""
    from PIL import Image
    base = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(base).ellipse((38, 27, 168, 175), fill=(0, 0, 0, 255))
    p = base.load()
    for key in ("porcelain", "jelly", "glass", "metal"):
        out = material_gloss_image(base, key)
        q = out.load()
        diffs = [sum(q[x, y][:3]) - sum(p[x, y][:3])
                 for y in range(60, 130) for x in range(60, 140)]
        assert max(diffs) <= 12, (key, "face glare returned")
        assert sum(diffs) / len(diffs) <= 3.0, (key, "face too bright")
    assert material_gloss_image(base, "velvet") is base
    return True

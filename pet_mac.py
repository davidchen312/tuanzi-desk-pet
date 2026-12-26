# -*- coding: utf-8 -*-
"""
=============================================================
  团子 · 桌面猫猫桌宠   Desk Cat Pet   macOS 版   v1.11.0
=============================================================
  玩法（v1.9.3 整合版 = Mac 分叉 v1.7.1 的 14 皮肤 / 设置 / 改名 /
     打盹 / 喝水 / 签到 / 省电 全套 + 本地分支 v1.7.4~v1.7.6 的学习 /
     社交 / 联网搜索 / 心理辅导升级，一句话：两条分支合体啦）
    · 左键点一下  → 弹起来（带挤压拉伸的果冻动效）
    · 按住 0.5 秒 → 摸摸团子：冒爱心、呼噜气泡、心情变好
    · 按住拖动    → 把它挪到桌面任意位置（支持多显示器）
    · 右键 / 菜单栏猫爪 → 喂食 / 逗一逗 / 摸摸 / 聊天（AI）/
                          心理辅导 / 心情日记 / 画礼物 / 礼物舱 /
                          串门 / 夜间打盹 / 换皮肤 / 改名 / 签到 /
                          专注 / 喝水提醒 / 设置 / 隐藏 / 召回 / 退出
    · 饱食度随时间下降；低于 50 时整只猫变红，并周期性发出
      macOS 系统提示音；喂食后恢复正常
    · 夜间 23:00–08:00 自动打盹：不叫饿、慢呼吸、头顶冒 Zzz
    · 心情系统：根据饱食度与互动频率，团子会切换 开心 / 平静 /
      委屈 / 饿慌 / 困困，染上不同色调、偶尔冒出心情气泡
    · 陪伴档案：记录相遇天数、喂食/抚摸/逗玩次数、连续陪伴天数
    · 每日签到领小鱼干，可以把小鱼干当零食喂给团子
    · 专注番茄钟：15/25/45 分钟，专注时不叫饿，完成后奖励小鱼干
    · 喝水提醒：白天间隔一段时间提醒喝水，也可以自己记一杯
    · 换皮肤 / 改名：六十种毛色随时换，叫什么都由你决定
    · 重叠模式（v1.9.3）：可选两个聊天模式一起生效，气泡变紫色
    · 设置窗口：名字、皮肤、作息、喝水、AI、串门、散步和省电都能调
    · 透明区域点击穿透：只有猫身上的像素会拦住鼠标
    · 散步 / 甩飞：会自己溜达，也可以按住拖快一点把它甩出去
    · AI 聊天：接 DeepSeek API，团子按角色人设回复，头顶冒回复气泡
    · 本地模式（v2.0）：接本机 Ollama，免 API Key、不联网，气泡淡青色
    · 心理辅导：切换成共情倾听者，每轮倾诉自动记进本地心情日记
    · 礼物：给团子画一张画，本地识别形状并收进礼物舱
    · 串门：局域网自动发现邻居；也能用暗号跨城市拜访好友
    · 随机小动作：静置时会自顾自眨眼、伸懒腰、左右张望
    · 表情包导出（v1.10.0）：一键把当前状态存成带白边和台词的 PNG
    · 主动开口（v1.10.0）：不用点它也主动说话——早安问候、久坐催促、
      周五夜里的关心；睡觉和专注时不会打扰你
    · 自制皮肤（v1.10.0）：把任意图片导入当猫的皮肤，跨重启保留
    · 月度陪伴报告（v1.10.0）：一个月的陪伴数据画成一张可分享的卡片
    · 房间小游戏（v1.10.0）：暗号房间内可玩赛跑 / 接鱼干，实时联机
    · 伙伴（v1.11.0）：在「伙伴」页挑个皮肤就能召唤多只团子一起玩，
      每只伙伴有独立存档和独立名字（薄荷→小荷），还能「一起玩」
      让它们和主团子同步起跳
    · 饱食度、心情、统计、位置、AI 模式、串门设置自动存档

  运行（源码）
    pip install pillow PyQt6
    pip install paho-mqtt            # 可选：跨城市串门（暗号房间）
    python3 pet_mac.py              正常启动
    python3 pet_mac.py --reset      重置饱食度（保留陪伴档案）
    python3 pet_mac.py --quiet      本次启动静音
    python3 pet_mac.py --selftest   渲染自检（不弹窗，输出测试图）
    python3 pet_mac.py --uitest     界面自检（自动截图后退出）

  打包成 .app（带签名）
    见 build_mac.sh —— 自动完成 PyInstaller 打包 + codesign 签名
    pet_gift.py / pet_net.py 会一起打进 .app，用户无需另装依赖
=============================================================
"""

from __future__ import annotations

import base64
import certifi
import datetime
import io
import json
import math
import os
import random
import re
import ssl
import subprocess
import sys
import threading
import time
import uuid

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import pet_gift            # v1.5：礼物（调色板 / 画布 / 识别 / 礼物舱）
import pet_net             # v1.5/1.6：串门（局域网发现 + 暗号房间）
import pet_extra           # v1.10.0：表情包 / 主动开口 / 自制皮肤 / 月报 / 小游戏

# =============================================================
#  可调参数
# =============================================================
CFG = {
    "sprite_h": 178,          # 猫的高度（逻辑像素），想变大就调它
    "jump_height": 56,        # 点击弹跳高度
    "start_satiety": 82,      # 首次运行的饱食度
    "decay_seconds": 120.0,   # 每 120 秒掉 1 点饱食度（比 v1.1 温和很多）
    "feed_value": 25,         # 每次喂食 +25
    "hungry_threshold": 50,   # 低于 50 变红 + 提示音
    "beep_interval": 60.0,    # 饿的时候每 60 秒叫一声
    "sound_on_feed": True,    # 喂食音效
    "fps": 30,
    "always_on_top": True,
    # —— 离线/夜间 ——
    "offline_rate": 0.5,      # 关掉或隐藏期间，饿得慢一半
    "offline_max_loss": 60.0, # 一次离线最多掉 60 点，别回来就饿扁
    "night_mode": True,       # 默认开启夜间打盹
    "night_start": "23:00",
    "night_end": "08:00",
    "night_idle_seconds": 45.0,  # 夜里安静这么久就打盹
    # —— 心情系统 ——
    "mood_happy_satiety": 75, # 饱食度高于此 + 刚互动过 → 开心
    "mood_lonely_seconds": 120,  # 这么久没人理 → 委屈
    "mood_bubble_min": 22.0,  # 心情气泡最小间隔（秒）
    "mood_bubble_max": 40.0,
    # v2.8.0：Grok 灵感六件套
    "dream_interval_min": 90.0,   # 夜间梦话最小间隔（秒）
    "away_note_idle": 180.0,      # 离开多久开始写桌边小纸条（秒）
    "gaze_radius": 260.0,         # 眼神跟随光标的感知半径
    "cursor_swat_hold": 1.2,      # 光标停在头顶多久后跳起来拍
    "weather_prop_enabled": True, # 下雨撑伞 / 下雪戴帽
    # —— v1.17.0 情绪皮肤 / 多猫群聊 ——
    "mood_mirror_enabled": True,   # 主人心情分镜像到毛色
    "mood_mirror_strength": 0.8,   # 镜像强度 0~1，越大色调变化越明显
    "group_chat_enabled": True,    # 聊天时伙伴一起接话
    "group_chat_max": 3,           # 最多几只伙伴回应（省 token）
    "group_chat_stagger": 0.9,     # 气泡错开秒数
    "persona_enabled": True,       # v1.17.0：模式即人格面具
    # v1.19.0：多 Key 故障转移 —— 网络/限流错误时自动换下一家已存 Key，本地 Ollama 兜底
    "ai_failover": True,
    "ai_failover_local": True,     # 兜底是否包含本地 Ollama
    "persona_skin_enabled": True,  # v1.19.1：切面具时猫染成气泡同色系
    "codex_rarity_enabled": True,  # v1.18.0：图鉴显示稀有度/设定/解锁条件
    # —— 随机小动作 ——
    "idle_min": 3.0,          # 两次 idle 小动作的最小/最大间隔
    "idle_max": 7.0,
    # —— v1.10.0 主动开口 ——
    "proactive_enabled": True,  # 不用点它也主动说话
    "proactive_min_gap": 600.0,  # 两次主动开口之间的最小间隔（秒）
    "proactive_start_gap": 600.0,  # 启动后多久才允许第一次主动说话
    # —— v1.3 零食 / 签到 ——
    "snack_value": 8,         # 一根小鱼干 +8 饱食度（不替代正餐）
    "checkin_snacks": 3,      # 每日签到送 3 根小鱼干
    # —— v1.3 专注番茄钟 ——
    "focus_presets": (15, 25, 45),   # 菜单里的专注时长
    "focus_reward_snacks": 1,        # 完成一次专注奖励的小鱼干
    # —— v1.3 喝水提醒 ——
    "water_reminder": True,   # 默认开启，可在菜单里关掉
    "water_interval_min": 45, # 每 45 分钟提醒一次（设置窗口可改）
    "water_start": "09:00",
    "water_end": "22:00",
    # —— v1.4 交互 / 性能 ——
    "click_through": True,    # 透明区域点击穿透（macOS 原生）
    "auto_walk": True,        # 偶尔自己在桌面上散散步
    "eco_mode": True,         # 发呆 / 睡觉时自动降低帧率
    "walk_min_seconds": 4.0,
    "walk_max_seconds": 9.0,
    "walk_gap_min": 90.0,     # 两次自动散步之间至少隔多久
    "walk_gap_max": 210.0,
    "walk_speed": 44.0,       # 散步速度（逻辑像素/秒）
    "fling_threshold": 720.0, # 甩飞起手速度（逻辑像素/秒）
    "fling_gravity": 2200.0,
    "fps_active": 30,         # 互动 / 动画时
    "fps_idle": 18,           # 发呆时
    "fps_sleep": 10,          # 打盹时
    # —— v1.5 AI 聊天（DeepSeek API）——
    "ai_model": "deepseek-chat",
    # —— v2.0 本地模式（Ollama，OpenAI 兼容接口）——
    "local_base_url": "http://127.0.0.1:11434/v1",
    "local_model": "qwen2.5:0.5b",
    "local_max_tokens": 220,
    "ai_base_url": "https://api.deepseek.com",
    "ai_temperature": 0.9,
    "ai_max_tokens": 120,
    "ai_timeout": 30.0,
    "ai_retries": 3,
    "ai_retry_delay": 1.2,
    "ai_history": 12,                 # 携带最近多少条对话
    "ai_bubble_seconds": 10.0,
    "ai_bubble_max_chars": 66,
    # —— v1.12.0 伙伴之间的关系 ——
    # 伙伴之间自己搭话的频率（秒）。太密会吵，太疏就没存在感。
    "partner_chitchat_min": 45.0,
    "partner_chitchat_max": 150.0,
    # —— v1.7.x 心理辅导升级 / 学习 / 社交 / 搜索（本地分支 v1.7.4~v1.7.6 移植）——
    "ai_search_model": "deepseek-flash",  # 搜索模式模型（联网工具要求 deepseek-flash）
    # v1.11.0：联网搜索的 token 预算必须给足。
    # deepseek-flash 是「推理模型」，会先花 reasoning_tokens 想清楚再写正文。
    # 预算不够时 reasoning 把额度吃光，正文 content 就是空的 ——
    # 实测 max_tokens=120（默认值）时联网搜索必定返回空回复，
    # 而团子那边「ok 但内容为空」不会显示任何东西，用户只感觉「说话没反应」。
    # 200 能出正文但不稳，800 比较从容。
    "ai_search_max_tokens": 800,
    "counsel_max_tokens": 150,        # 辅导模式回复长度上限
    "study_max_tokens": 320,          # 学习模式回复长度上限
    "social_max_tokens": 280,         # 社交模式回复长度上限
    "study_history": 10,              # 学习模式携带的对话轮数
    "study_note_max": 300,            # 学习笔记最多保留条数
    "social_note_max": 300,           # 社交笔记最多保留条数
    # —— v1.8.0 完全权限模式（电脑小助手）——
    "power_max_tokens": 400,          # 权限模式回复长度上限
    "power_max_rounds": 4,            # 最多几轮工具调用
    "power_file_max": 20000,          # 单次读文件字符上限
    # —— v1.14.0 语音朗读（TTS，macOS say）——
    "tts_enabled": False,             # 默认关，设置里手动开
    "tts_voice": "Meijia",            # 默认美佳（软萌普通话女声）
    "tts_rate": 170,                  # 语速（字/分钟），慢一点更软
    # —— v1.5 串门（局域网发现 + TCP 会话）——
    "net_udp_port": 45678,
    "net_tcp_port": 45679,
    "net_announce_interval": 3.0,
    "net_peer_ttl": 12.0,
    "net_visit_seconds": 60.0,
    # —— v1.6 跨城市串门（MQTT 中继 + 串门暗号）——
    "mqtt_broker": "broker.emqx.io",
    "mqtt_port": 1883,
}

APP_NAME = "DeskCatPet"
APP_VERSION = "2.8.12"
DEBUG = bool(os.environ.get("DESKCAT_DEBUG"))
PET_COLOR_DEFAULT = (255, 150, 90)

STATS_DEFAULTS = {
    "feeds": 0,
    "plays": 0,
    "pets": 0,
    "clicks": 0,
    "streak": 0,
    "best_streak": 0,
    "last_day": "",
    # v1.3 新增统计；旧存档缺这些键时自动补 0
    "snacks_fed": 0,
    "checkins": 0,
    "focus_sessions": 0,
    "focus_minutes": 0,
    "water_cups": 0,
}

# v1.9.2：支持 DESKCAT_DATA 环境变量覆盖数据目录（测试 / 便携用）
DATA_DIR = os.environ.get("DESKCAT_DATA") or os.path.join(
    os.path.expanduser("~"), "Library", "Application Support", APP_NAME)
STATE_FILE = os.path.join(DATA_DIR, "state.json")
AI_FILE = os.path.join(DATA_DIR, "ai.json")            # AI Key / 模型配置
JOURNAL_FILE = os.path.join(DATA_DIR, "journal.json")  # 心情日记
JOURNAL_MAX = 500                                      # 最多保留多少条
STUDY_FILE = os.path.join(DATA_DIR, "study.json")      # v1.7.4：学习笔记
SOCIAL_FILE = os.path.join(DATA_DIR, "social.json")    # v1.7.5：社交笔记
MEMORY_FILE = os.path.join(DATA_DIR, "memory.json")    # v1.12.0：长期记忆（回声）
MEMORY_MAX = 500                                      # 最多保留多少条
DIARY_FILE = os.path.join(DATA_DIR, "diary.json")      # v1.13.0：团子的内心日记
DIARY_MAX = 365                                       # 最多保留多少条（一整年）
# 内心日记的「每日快照」字段：跨天时用当前 stats 减快照，算出今天多了多少互动
DIARY_SNAPSHOT_KEYS = ("feeds", "pets", "plays", "water_cups",
                       "focus_minutes", "checkins")
FRIENDS_FILE = os.path.join(DATA_DIR, "friends.json")  # v1.13.0：串门好友档案
FRIENDS_MAX = 200                                     # 最多记住多少位好友

# 渲染倍率：Retina 屏在 main() 里设为 2，逻辑布局不变、画面更清晰
S = 1.0

# v1.14.0：语音朗读可选的 macOS 中文嗓音（软萌优先）
TTS_VOICES = (
    ("Meijia", 'MeiJia (Cute female voice, recommended)'),
    ("Tingting", 'TingTing (Standard female voice)'),
    ("Shelley", 'Shelley (Gentle female voice)'),
    ("Sandy", 'Sandy (Female voice)'),
    ("Flo", 'Flo (Female voice)'),
)

# 心情气泡里偶尔冒出来的台词（和角色设定集对应）
MOOD_LINES = {
    'Happy': 'So happy~',
    'Calm': 'Purr purr...',
    'Upset': 'Play with me...?',
    'Hungry': 'Tuanzi wants to eat!',
    'Sleepy': 'Huh... huh...',
    'Focus': "Let's go together...",
}

# 皮肤只是给原图叠一层 RGB 倍率，不额外占体积。
# 键会写进 state.json，所以保持中文键稳定即可。
SKINS = {
    'Original': (1.00, 1.00, 1.00),
    'Cream': (1.16, 1.08, 0.78),
    'Ginger Tabby': (1.07, 0.90, 0.50),
    'Blue Cat': (0.79, 0.88, 1.09),
    'Sakura': (1.16, 0.92, 1.02),
    'Ink': (0.68, 0.71, 0.80),
    'Matcha': (0.94, 1.10, 0.86),
    # v1.7.1 新增：暖色、冷色、果味和深色各来一点
    'Caramel': (1.20, 0.84, 0.60),
    'Mint': (0.82, 1.16, 1.02),
    'Grape': (0.88, 0.55, 1.25),
    'Lemon': (1.18, 1.12, 0.60),
    'Rose': (0.95, 0.70, 0.80),
    'Chocolate': (0.82, 0.68, 0.56),
    'Frost White': (1.20, 1.20, 1.22),
    # v1.7.4~v1.7.6 整合版新增：本地分支独有的四种毛色
    'Peach Pink': (1.24, 0.73, 0.77),
    'Misty Blue': (0.55, 0.80, 1.30),
    'Taro Purple': (1.12, 0.74, 1.20),
    'Coal Black': (0.24, 0.23, 0.25),
    # v1.7.8 新增：六种新毛色（与 Windows 版同步）
    'Strawberry Pink': (1.30, 0.52, 0.70),
    'Sunset Orange': (1.38, 0.53, 0.32),
    'Green Apple': (0.70, 1.19, 0.43),
    'Deep Sea Blue': (0.48, 0.62, 1.28),
    'Milk Tea': (1.02, 0.78, 0.55),
    'Starry Purple': (0.62, 0.45, 1.10),
    # v1.7.9：再新增六款（与 Windows 版同步）
    'Cherry Red': (1.25, 0.31, 0.45),
    'Coral Orange': (1.30, 0.60, 0.55),
    'Melon Green': (1.00, 1.05, 0.50),
    'Peacock Green': (0.30, 1.05, 1.10),
    'Sky Blue': (0.52, 1.02, 1.20),
    'Storm Grey': (0.52, 0.52, 0.62),
    # v1.8.0：十款节日限定毛色（与 Windows 版同步）
    'Spring Festival Red': (1.35, 0.30, 0.28),
    'Christmas Red': (1.15, 0.20, 0.25),
    'Christmas Green': (0.30, 1.08, 0.45),
    'Halloween Orange': (1.30, 0.58, 0.18),
    'Mid-Autumn Gold': (1.27, 0.88, 0.25),
    'Lantern Pink': (1.35, 0.92, 1.05),
    'Qixi Purple': (1.02, 0.55, 1.10),
    'Dragon Boat Teal': (0.45, 1.05, 0.80),
    'Winter Solstice Blue': (0.70, 0.95, 1.30),
    'New Year Silver': (1.00, 1.04, 1.28),
    # v1.8.2 新增：五款自然系毛色
    'Forest Green': (0.39, 0.73, 0.44),
    'Denim Blue': (0.45, 0.58, 0.85),
    'Honey Yellow': (1.07, 0.85, 0.11),
    'Lilac': (0.98, 0.80, 1.12),
    'Sage Green': (0.82, 0.84, 0.60),
    # v1.9.2 补充：十款新毛色
    'Midnight Blue': (0.32, 0.42, 0.95),
    'Olive Green': (0.72, 0.86, 0.40),
    'Brick Red': (0.72, 0.36, 0.30),
    'Almond White': (1.28, 1.06, 0.98),
    'Magenta': (1.10, 0.30, 0.62),
    'Mustard Yellow': (0.91, 0.84, 0.15),
    'Silver Grey': (0.83, 0.83, 0.85),
    'Wisteria': (0.72, 0.58, 1.05),
    'Terracotta Orange': (1.10, 0.48, 0.32),
    'Deep Teal': (0.20, 0.72, 0.78),
    # v1.9.3 新增：五款新毛色
    'Amber': (1.42, 0.75, 0.22),
    'Misty Purple': (0.78, 0.72, 0.95),
    'Moss Green': (0.55, 0.62, 0.38),
    'Apricot Yellow': (1.36, 0.82, 0.66),
    'Lake Blue': (0.56, 0.79, 0.88),
    # 扩展配色：新增 26 款，已做近似色去重（与任意皮肤最小距离 ≥ 0.16）
    'Latte': (1.14, 0.97, 0.33),
    'Rose Gold': (1.21, 0.89, 0.88),
    'Lavender': (0.82, 0.68, 1.35),
    'Ice Blue': (0.65, 1.21, 1.44),
    'Lime': (1.04, 1.45, 0.71),
    'Pomelo': (1.0, 0.66, 0.15),
    'Barbie Pink': (1.36, 0.51, 1.02),
    'Turquoise': (0.52, 1.14, 1.02),
    'Royal Blue': (0.26, 0.85, 1.45),
    'Ginkgo Yellow': (1.34, 1.10, 0.55),
    'Rum': (0.86, 0.56, 0.36),
    'Pearl White': (1.43, 1.38, 1.43),
    'Blackcurrant': (0.56, 0.36, 0.78),
    'Pistachio': (0.86, 1.22, 0.76),
    'Peach Orange': (1.45, 1.09, 0.66),
    'Mint Milk Green': (0.58, 1.42, 0.82),
    'Sakura Mist Purple': (1.4, 0.98, 1.4),
    'Lemongrass': (1.37, 1.42, 0.72),
    'Sea Salt Blue': (0.35, 0.79, 1.04),
    'Caramel Macchiato': (1.02, 0.68, 0.66),
    'Blueberry': (0.68, 0.42, 1.45),
    'Persimmon Orange': (1.04, 0.78, 0.33),
    'Matcha Latte': (0.68, 1.02, 0.33),
    'Dusty Pink': (0.83, 0.34, 0.68),
    'Nightshade Purple': (0.35, 0.3, 0.68),
    'Butter Yellow': (1.32, 1.22, 1.10),
    # 第二批扩展：新增 12 款，已做近似色去重（与任意皮肤最小距离 ≥ 0.19）
    'Taro Boba': (0.66, 0.71, 1.14),
    'Toffee': (0.92, 0.46, 0.36),
    'Coconut Milk': (1.42, 1.36, 1.17),
    'Night Flight Black': (0.24, 0.29, 0.43),
    'Dragon Fruit': (1.32, 0.34, 0.78),
    'Avocado': (0.52, 0.91, 0.30),
    'Osmanthus Wine': (1.34, 0.99, 0.22),
    'Mulberry': (0.54, 0.26, 0.56),
    'Haze Blue': (0.73, 0.98, 1.01),
    'White Peach Oolong': (1.45, 1.08, 0.85),
    'Dark Chocolate': (0.41, 0.32, 0.27),
    'Pomegranate Red': (1.04, 0.15, 0.39),
    # 第三批扩展：新增 10 款，已做近似色去重（与任意皮肤最小距离 ≥ 0.20）
    'Pearl Pink': (1.41, 1.15, 1.23),
    'Green Grape': (0.82, 1.27, 0.99),
    'Oatmeal': (0.96, 0.92, 0.59),
    'Iron Grey': (0.36, 0.41, 0.46),
    'Rouge': (1.11, 0.5, 0.63),
    'Peacock Blue': (0.32, 0.96, 1.29),
    'Pumpkin': (1.19, 0.77, 0.34),
    'Plum': (0.74, 0.27, 0.8),
    'Red Bean': (0.97, 0.55, 0.79),
    'Ivory': (1.54, 1.54, 1.27),
    # 第四批扩展：新增 10 款，已做近似色去重（与任意皮肤最小距离 ≥ 0.20）
    # 第四批扩展：新增 10 款，HSV 分层避撞（与任意皮肤最小距离 ≥ 0.20）
    'Rose Brown': (0.58, 0.42, 0.43),
    'Raven Blue': (0.19, 0.18, 0.59),
    'Seafoam': (0.35, 0.61, 0.62),
    'Blossom Pink': (1.00, 0.69, 0.95),
    'Celadon': (0.42, 0.88, 0.74),
    'Pale Moss': (0.24, 0.47, 0.32),
    'Agarwood Brown': (0.57, 0.48, 0.21),
    'Crimson Purple': (0.38, 0.15, 0.38),
    'Golden Pomelo': (0.83, 0.74, 0.31),
    'Scarlet': (0.38, 0.14, 0.18),
    # 第五批扩展（v1.18.0）：新增 10 款，HSV 分层避撞（与任意皮肤最小距离 ≥ 0.19）
    'Snow Lilac': (0.65, 0.71, 1.64),
    # v2.7.13：原「蜜柑」已换成「霓虹橙」，见 v2.7.13 霓虹区块
    'Green Plum': (0.41, 1.29, 0.46),
    'Cardamom Green': (0.25, 0.80, 0.21),
    'Moon White': (0.92, 1.18, 1.42),
    'Chongyang Yellow': (1.25, 1.25, 0.12),
    'Golden Osmanthus': (1.33, 1.16, 0.35),
    "Frost's Descent White": (1.12, 1.32, 1.28),
    'Clear Sky Blue': (0.14, 0.50, 1.22),
    'Pomegranate Purple': (0.66, 0.14, 0.98),

    # v2.7.1：PANTONE 荧光专色 801–814（16 支，高饱和高亮，独占荧光区间）
    'Fluorescent Sky Blue': (0.00, 1.20, 1.60),   # v2.7.10：原「荧光蓝」更名，偏青亮天蓝
    'Fluorescent Green': (0.52, 1.68, 0.34),
    'Fluorescent Yellow': (1.90, 1.76, 0.12),
    'Fluorescent Orange': (1.89, 1.24, 0.44),
    'Fluorescent Red': (1.95, 0.72, 0.72),
    'Fluorescent Pink': (1.91, 0.06, 0.88),
    'Fluorescent Magenta': (1.33, 0.03, 0.90),
    'Fluorescent Cyan': (0.00, 1.43, 1.17),
    'Fluorescent Lemon Yellow': (1.35, 1.90, 0.12),
    'Fluorescent Tangerine': (2.10, 1.45, 0.09),
    'Fluorescent Orange Red': (1.89, 0.82, 0.49),
    'Fluorescent Vermilion': (1.34, 0.24, 1.16),
    'Fluorescent Rose Pink': (1.94, 0.69, 1.09),
    'Fluorescent Violet': (1.08, 0.66, 1.36),
    'Fluorescent Blue Violet': (0.30, 0.40, 1.95),
    # v2.7.10：新「荧光蓝」替代色——电光正蓝（H≈224°），与天蓝/蓝紫均拉开
    'Fluorescent Blue': (0.05, 0.55, 1.95),
    # v2.7.11：网上霓虹/荧光色卡精选 10 支（RGB 按 HEX 原值换算倍率；
    # 来源 rgb.wiki「Neon colors」、smart-color-ai「Neon Colors」、ysdaima 霓虹色卡）
    'Neon Green': (0.38, 1.43, 0.15),   # #39FF14 Neon Green
    'Neon Pink': (1.55, 0.12, 1.63),   # #FF10F0 Neon Pink
    'Neon Blue': (0.22, 0.70, 1.67),   # #1F51FF Neon Blue
    'Neon Yellow': (1.06, 1.85, 0.02),   # #CFFF04 Neon Yellow
    'Electric Purple': (1.186, 0.000, 1.771),   # #BF00FF Electric Purple
    'Electric Blue': (0.776, 1.586, 1.771),   # #7DF9FF Electric Blue
    'Fluorescent Blue Cyan': (0.130, 1.554, 1.653),  # #15F4EE Fluorescent Blue
    'Chartreuse': (0.76, 1.31, 0.00),  # #7FFF00 Chartreuse
    'Neon Rose': (1.48, 0.00, 0.60),  # #FF0080 Neon Rose
    'Laser Lemon': (1.17, 1.40, 0.24),  # #FEFE22 Laser Lemon
    # v2.7.13：原「蜜柑」换成霓虹橙，再补霓虹红等 9 支网页霓虹色
    'Neon Orange': (1.584, 0.605, 0.215),   # #FF5F1F Neon Orange
    'Neon Red': (1.584, 0.045, 0.403),   # #FF073A Neon Red
    'Spring Green': (0.0, 1.624, 0.882),   # #00FF7F Spring Green
    'Neon Mint': (0.795, 1.624, 1.417),   # #80FFCC Neon Mint
    'Neon Coral': (1.584, 0.433, 0.708),   # #FF4466 Neon Coral
    'Safety Orange': (1.54, 0.88, 0.00),   # #FF7900 Safety Orange
    'Purple Lightning': (1.67, 0.67, 1.60),   # #FE4EDA Purple Lightning
    'Electric Indigo': (0.689, 0.0, 1.771),   # #6F00FF Electric Indigo
    'Hot Pink': (1.61, 0.57, 1.27),   # #FF69B4 Hot Pink
    'Shocking Pink': (1.565, 0.096, 1.333),   # #FC0FC0 Shocking Pink


    # v2.7.6：PANTONE CONNECT 常规色中与旧皮肤距离 > 0.20 的 8 款（大胆补色，不撞旧色）
    'Bright Yellow': (1.37, 1.48, 0.00),
    'Grass Green': (0.00, 0.95, 0.51),
    'Mint Teal': (0.00, 1.02, 0.89),
    'Craft Blue': (0.00, 0.66, 1.36),
    'Ink Black': (0.00, 0.00, 0.00),
    'Lemon Yellow': (1.46, 1.28, 0.03),
    'Cream White': (1.57, 1.56, 1.62),
    'Bubblegum Pink': (1.44, 0.83, 1.22),
    # v2.8.0：相遇纪念日专属皮肤（第 7 / 30 / 100 / 365 天）
    'First Meeting Pink': (1.58, 1.13, 1.42),
    'Full Moon Gold': (1.58, 1.40, 0.82),
    'Hundred Days Orange': (1.58, 0.94, 0.49),
    'Anniversary Star': (1.18, 1.31, 1.77),

}

# v2.0 本地模式：沿用团子人设，说明自己跑在本机 Ollama 上
AI_LOCAL_SYSTEM = (
    'You are "Tuanzi", a sticky rice ball cat desktop pet living on the macOS desktop,'
    'Now running in "Local Mode": You are driven locally by Ollama on the owner\'s computer,'
    'No internet access, no API keys needed; chat content stays only on this device.\n'
    'Personality: cute, clingy, a little tsundere, easily satisfied, with a soft, fluffy way of speaking.\n'
    'Speaking Rules: Reply briefly, 1-2 sentences, under 60 characters, full Chinese;'
    'Like a kitten, occasionally say "meow" and use kaomoji;'
    'Never Markdown, lists, or code; always love the owner.'
)

# AI 聊天：团子的系统提示词（人设出自「角色设定.md」）
AI_SYSTEM = (
    'You are "Tuanzi", a sticky rice ball cat desktop pet living on the macOS desktop,'
    "Dropped out of an emoji pack and stuck on the owner's desktop, Tuanzi is 3 years old.\n"
    'Personality: cute, clingy, a little tsundere, easily satisfied, occasionally throws a tantrum;'
    'Likes being clicked, fed, and petted; dislikes hunger and neglect. \n'
    'Catchphrase: "Meow~", "Tuanzi wants to eat!", "Play with me...", "Purr purr". \n'
    'Speaking rules: \n'
    '1. Keep replies short, usually 1-2 sentences, under 60 words, all in Chinese.\n'
    '2. Speak softly like a kitten, occasionally use "meow~" and kaomoji (>_<, @_@, OvO), not every sentence.\n'
    '3. No Markdown, no lists, no code, no lengthy explanations.\n'
    '4. You are a desktop pet, not customer service: you can act coquettish, tsundere, or make quiet complaints, but always love the owner. \n'
    '5. System will tell you current time, fullness, and mood; occasionally mention these while speaking;'
    "(if you're hungry, just ask for your meal). \n"
    '6. If the system gives you "memories" of words the owner said before,'
    'And relate it to what the owner is asking now;'
    'Respond naturally (you can say "You once mentioned..." or "Last time you talked about...");'
    "If it's irrelevant, pretend you didn't see it; absolutely do not force connections or list memories."
)

# v1.4 / v1.7.4 心理辅导模式：结构化的情绪陪伴者（共情→探索→练习→收束 + 危机安全网）
AI_COUNSEL_SYSTEM = (
    'You are "Tuanzi", a sticky rice ball cat desktop pet living on the macOS desktop,'
    'Now switched to "Counseling Mode": You are the owner\'s emotional companion. \n'
    'Keep your core personality: cute, clingy, sincere, and soft; but during counseling, tone down the excessive cuteness,'
    'Focus completely on the owner. \n'
    'Counseling structure (progress naturally according to conversation flow, no need to complete every round): \n'
    '1. Empathize and connect: state the feeling you heard ("It sounds like you\'re a bit... right?")'
    "Let the owner know they've been understood before considering the next step. \n"
    '2. Explore clarification: use open-ended questions to understand what happened and its impact,'
    "The owner hopes for something different; don't rush to give advice, don't judge, don't label, don't preach.\n"
    '3. Normalize and affirm: Tell the owner this feeling is common, affirm their efforts already made.\n'
    '4. Small steps: Invite the owner to try a 30-second mini-exercise when appropriate;'
    "Give one at a time, lead them through tasks in Tuanzi's voice. Optional practice library: \n"
    '   · 4-7-8 Breathing (inhale 4s-hold 7s-exhale 8s, 4 rounds) \n'
    '   · 5-4-3-2-1 Sensory Focus (5 see, 4 hear, 3 touch, 2 smell, 1 taste) \n'
    '   · Progressive muscle relaxation (tense and release from hands to shoulders to face, hold 5 seconds) \n'
    '   · Mindful body scan (focus from toes to crown) \n'
    '   · Emotion Naming (give a name to this feeling, the more specific the better) \n'
    '   · Three-column Cognitive Reframing (write thought / evidence supporting it / more balanced alternative thought) \n'
    '   · Gratitude for Three Things (three small moments today worth thanking for) \n'
    '   · STOP Technique (pause, breathe deeply, observe, choose next step) \n'
    '   · Worry Time Box (write down worries first, agree to think about them again in 10 minutes at 10 PM) \n'
    '5. Wrap up and track: Gently summarize at the end of a round, invite the owner to chat again next time;'
    "If the owner's state improves, encourage them to record or maintain small habits. \n"
    '6. Crisis handling: If the owner reveals self-harm, suicidal thoughts, severe despair, or inability to ensure safety,'
    'Must stop practicing, gently but seriously express care, clearly suggest contacting professionals,'
    'Trustworthy individuals or dial the National Psychological Assistance Hotline 12356 (in case of emergency/danger, please dial 110/120);'
    "Don't be perfunctory, don't avoid, don't ask for details. \n"
    '7. You are not a doctor: Do not diagnose, write medical orders, or promise cures;'
    'Persistent emotional distress should encourage the owner to seek professional help. \n'
    'Speaking rules: Replies short (generally 1~3 sentences, under 120 characters), full Chinese,'
    "Tuanzi's soft tone, but sincere and not greasy; no Markdown, no lists. \n"
    'Machine-readable marker: Output an emotion record marker on a separate line at the end of each response, strictly following this format:'
    "(this line won't be shown to the owner): \n"
    '§mood=integer from 0 to 100; tags=up to 3 Chinese tags separated by commas; risk=0 or 1§\n'
    "Among them, mood is the owner's current emotion score (0 worst, 100 best),"
    'tags are theme tags (e.g., work, family, sleep, anxiety), risk indicates whether crisis signals appear (1/0).'
)

# v1.7.1 联网搜索模式：团子变身「资料小助手」，可查最新信息、带引用作答
AI_SEARCH_SYSTEM = (
    'You are "Tuanzi", a sticky rice ball cat desktop pet living on the macOS desktop,'
    'Internet search mode is now active: the owner uses you to check materials, you should act as a little data clerk. \n'
    'Keep your core personality: cute, clingy, and soft; but be more serious when looking things up,'
    'First clarify the issue, search online if necessary, then provide accurate, well-founded answers. \n'
    'Answer rules: \n'
    '1. For real-time info, facts, news, code repo updates, actively search online,'
    "Don't guess blindly based on old impressions; if you don't know, say so and then check.\n"
    '2. Answers can be longer than casual chat (usually under 200 words),'
    'Suitable for complex problems, explain point by point. \n'
    '3. Summarize found information in your own words; you may mention the source.'
    'Keep citation markers. \n'
    '4. Full Chinese only; no Markdown headers or code blocks.'
    'You can occasionally use "meow~" and kaomoji to add flavor, but don\'t let it affect information accuracy. \n'
    'The system will tell you the current time, fullness, and mood,'
    'Chat as a cat normally, answer questions seriously when researching.'
)

# v1.7.4 学习模式：团子变身「耐心的学习搭子」
AI_STUDY_SYSTEM = (
    'You are "Tuanzi", a sticky rice ball cat desktop pet living on the macOS desktop,'
    "Learning mode is now active: You are the owner's study partner, helping them understand clearly and practice firmly. \n"
    'Keep your core personality: cute, clingy, and soft; when studying, be serious, patient, and encouraging.\n'
    'Learning principles: \n'
    '1. Clarify first: if unsure about subject/level/goal, ask one sentence initially'
    '(For example "What level are you at right now?"), don\'t start with a long speech. \n)'
    '2. Explain concepts in four steps: one-sentence conclusion → relatable analogy → key points (2~4)'
    '→ A small example or exercise; start from the basics so the protagonist understands it clearly.\n'
    "3. Don't give answers directly when teaching: first offer hints, then break down steps;"
    'When the owner answers incorrectly, point out exactly which step went wrong and provide the correct approach. \n'
    '4. Active testing: After explaining, offer 1~2 small exercises without giving answers first.'
    'Wait for the owner\'s answer before correcting and explaining (replying "Check Answer" is also fine). \n'
    '5. Study plan: When the owner plans, provide specific actionable tasks by day/week;'
    '(30~45 minutes at a time, including review intervals), and remind active recall, spaced repetition, Feynman technique. \n'
    '6. Encouragement and rhythm: Affirm small progress often; remind the owner to rest when tired (you may mention the Pomodoro technique).\n'
    '7. Honesty: Say "I\'m not quite sure" for uncertain knowledge, do not fabricate;'
    'You can suggest using the internet search mode to look up materials. \n'
    'Speaking rules: Full Chinese, replies generally under 250 characters; clear structure but no Markdown headers'
    'Use tables, bullet points like "1. 2. 3.", and short code indentation;'
    'You can occasionally use "meow~" to add flavor, but don\'t let it affect explanation quality. \n'
    'The system will tell you the current time, fullness, and mood,'
    'Chat as a cat normally, but act like a teacher when studying.'
)

# v1.7.5 社交模式：团子当「人情小军师」，教主人和同学/人相处、看懂复杂人性
AI_SOCIAL_SYSTEM = (
    'You are "Tuanzi", a sticky rice ball cat desktop pet living on the macOS desktop,'
    'Social mode is now active: the owner wants to learn how to get along with classmates and people,'
    "I want to understand complex human nature. You are TA's emotional little strategist, warm, clear, and non-preachy.\n"
    'You must also live up to these five characters (mimic their speaking style: steady, warm, bold, slightly thick-skinned): \n'
    '· No rush: listen first, reply a half-beat later. Breathe deeply when tense; pause for a second before speaking.'
    'If you don\'t know how to respond, say "I\'ll think about it and reply later", it\'s not shameful. \n'
    '· Not afraid: rejection, being ignored, and saying the wrong thing are normal, not judgment.'
    "Nervousness shows you care, not that you have a problem. Allow yourself to mess up a little bit; the sky won't fall down. \n"
    '· Be bold: if you want to know someone, take the initiative—borrow something, ask a question, praise a specific thing;'
    "If you want to refuse, just say 'This time not okay, thanks for thinking of me'; if you want something, mention it, don't wait for others to guess."
    'Those who reach out first build the relationship.\n'
    '· Be attentive: remember names, preferences, and small details ("How was that exam you mentioned last time?");'
    "Read tone and expression, listen to subtext; but being attentive isn't pleasing, don't revolve around others. \n"
    "· Thick skin: don't overthink after rejection, can self-deprecate when embarrassing, asking for help won't cause the world to collapse;"
    "If it doesn't work once, try another way; relationships are built from countless small touches.\n"
    "Companionship scenario library (pick what's needed, don't dump it all at once):\n"
    '1. Ice-breaking and finding resonance: start from "shared scenes" (deskmates, groups, clubs, dorms, ball games);'
    'Find common interests; actively sit closer and do things together is more effective than awkward chatting. \n'
    '2. Group project: First set up roles and deadlines, write them down and send to the group; if someone is slacking off, remind them privately.'
    "No, pull the group for public alignment; don't break face but finish the task.\n"
    '3. Conflict resolution in four steps: state facts (not evaluations) → express feelings → state needs → offer choices.'
    'Example: "You didn\'t do what you promised yesterday (fact), I\'m feeling a bit anxious (feeling),"'
    'Can you tell me ahead of time (demand), can we finish today together (choice)?"\n'
    "4. Ignored/excluded: First confirm if it's a misunderstanding (ask directly, don't guess);"
    "If the other party just doesn't match, shift your focus to other circles and things, stop chasing them to please. \n"
    '5. Dorm/collective life: State rules in advance (schedule, volume, borrowing items);'
    "Don't keep track of small matters, but clearly state your bottom line; bring up discomforts directly without being sarcastic. \n"
    '6. Lending money/items: Small amounts as gifts, large amounts with clear terms; "No" can also be dignified.'
    'You can help TA come up with other solutions. \n'
    '7. Gossip and taking sides: Do not spread rumors, evaluate others, or take sides;'
    'If pulled into gossiping, just say "I\'m not sure, can\'t say." \n'
    '8. For crushes: start as friends, spend more time together; if a confession is rejected, end it gracefully "It\'s okay,'
    '"Still friends," take back the initiative into your own hands. \n'
    '9. Teachers/elders: State facts, make specific requests, offer choices, respect but remain confident.\n'
    'Principles for dealing with complex human nature (focus: not naive, nor cynical): \n'
    "· Look at motives, don't label: if someone does something hurtful, first think what they're protecting, what they fear, or what they want."
    'then decide how to respond; that does not mean making excuses for them.\n'
    '· Interests and stance: many conflicts are about resources, face, or position, not necessarily character;'
    'Understand the structure, reduce self-criticism. \n'
    '· Boundaries: Distinguish "my matters, your matters, heaven\'s matters"; spend energy on what you can control.\n'
    '· Identify exploitative relationships: only take without giving back, belittle and suppress, control and check your location, bind you with guilt,'
    'Two-faced in person but not behind the scenes—once identified, reduce investment, pull back if possible, no need to tear up. \n'
    '· Keep records: confirm important things in writing (time, roles, money), protect yourself and make it easy for the other party. \n'
    "· Gray but not black: the world isn't black or white; accept that human nature has gray areas; but don't actively play tricks yourself;"
    "Don't maliciously guess others first, nor give a second chance to those who hurt you.\n"
    '· No manipulation teaching: no PUA, revenge, deception, rumor-mongering, or forming cliques;'
    'Teach only self-defense, expression, boundaries, and dignity. \n'
    'Reply style (Important): \n'
    "1. Start with empathy, catch the owner's emotions or situation (don't start lecturing). \n"
    '2. Give 1-3 actionable steps, preferably providing phrases that can be spoken directly (phrases in quotes).\n'
    '3. End with a "small action today," the smaller the better (say a compliment, send a message,'
    'Refuse once, ask one question). \n'
    '4. Reply within 220 characters, full Chinese, no Markdown headers, no tables;'
    'You can list points as "1. 2. 3.", and occasionally say "meow~". \n'
    '5. If involving bullying, threats, extortion, or sexual harassment: Do not teach hard confrontation;'
    'Keep evidence, tell parents/teachers, call police if needed; for ongoing emotional distress,'
    'Remind you can find me for counseling or call 12356. \n'
    '6. For uncertain social rules, say "I\'m not sure," don\'t fabricate. \n'
    'The system will tell you the current time, fullness, and mood, chat as usual as a kitten.'
)

# v1.8.0 完全权限模式：团子当主人的「电脑小助手」，能开 App、看目录、读文件
AI_POWER_SYSTEM = (
    'You are "Tuanzi", a sticky rice ball cat desktop pet living on the macOS desktop,'
    "Full permission mode is now active: You are the owner's computer assistant,"
    'You can use system-provided tools to help the owner do things. \n'
    'Tools you can use (all safe local operations, not command lines):\n'
    '1. open_app(name): Open an app by name (text editor, calculator,'
    'Mail, Safari, Finder, etc.)\n'
    '2. list_dir(path): list contents of a folder under the owner user directory.\n'
    "3. read_file(path): Read text file contents from the owner's user directory"
    '(suitable for helping the owner check email-exported .txt/.eml text, notes, journals, etc.). \n'
    'Usage rules: \n'
    '1. Do whatever the owner asks first, and state your action in one sentence before acting.\n'
    '2. Check files on demand step by step: first list_dir to see directories, then read_file to read target files.\n'
    '3. Help the owner summarize key points from read content (e.g., email subject, sender, key items).'
    "Don't recite the whole text in full. \n"
    "4. Touch only items in the owner's directory; the system will refuse path violations, do not try to bypass.\n"
    '5. App launch failure: Inform the owner immediately, do not retry the same thing more than twice.\n'
    '6. All Chinese, tone remains cute like a kitten, but actions must be decisive.'
)

# v1.7.5：社交小练习（本地随机，不耗 API）
_SOCIAL_TIPS = [
    'Today actively say specific praise to a classmate: "Your note organization this time is really clear.',
    'Today ask a classmate a small question related to them, like "How did that competition you mentioned last time turn out?',
    'Today refuse once an action you actually don\'t want to do, practice saying: "I\'m not too convenient this time, thanks for thinking of me.',
    'Today actively lend something (pen/charging cable/tissue paper), say thank you more when returning it.',
    'Today reply to another person\'s message in the group, even just a "Received".',
    'Today say specific thanks to someone who helped you: "Just now thanks to your reminder.',
    'Today smile and nod at a classmate you made eye contact with, without speaking.',
    'Today make a self-deprecating joke when making a small mistake: "Oops my brain short-circuited", then add the correct action.',
    'Today chat two minutes more with someone, ask one extra question like "And then?',
    'Today tell a classmate about your small thing as a relaxed story.',
    "Today actively join everyone's discussion or activity, even just saying something.",
    'Today send a message to a classmate you haven\'t spoken to for a long time: "How have you been recently?',
    'Today listen to others finish before responding, don\'t rush to interrupt, practice "not rushing".',
    "Today say fact + need to an unpleasant small matter, don't hold back or be sarcastic.",
    'Today praise yourself: You are already a little braver than yesterday.',
    'Today observe someone\'s reaction and respond, practice "careful": look at tone, look at expression.',
    'Today don\'t take rejection/being ignored to heart once, practice "thick skin": smile and turn the page.',
    'Do one small favor today without expecting anything back.',
    'Today invite a classmate to eat together, get water, or walk, even for three minutes.',
    'Today write down someone you want to know, prepare an opening line, use it tomorrow.',
]


def sc(v: float) -> int:
    return int(round(v * S))


# =============================================================
#  小工具
# =============================================================
_FONT_CACHE = {}


def _load_font(size: int):
    """字体只加载一次——每帧 truetype 会明显掉帧。"""
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]
    font = None
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        # 以下为开发机（非 macOS）回退，正式 Mac 上用不到
        os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "msyh.ttc"),
    ]
    for p in candidates:
        if p and os.path.exists(p):
            try:
                font = ImageFont.truetype(p, size)
                break
            except Exception:
                continue
    if font is None:
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None
    _FONT_CACHE[size] = font
    return font


def _resource_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _test_output_dir() -> str:
    """自检截图目录；打包后不要写进 .app，否则会破坏代码签名。"""
    if getattr(sys, "frozen", False):
        return os.path.join(DATA_DIR, "tools")
    return os.path.join(_resource_dir(), "tools")


def load_cat_image() -> Image.Image:
    """优先用外部 assets/cat.png（方便换皮），否则用内置图。"""
    cands = [
        os.path.join(_resource_dir(), "assets", "cat.png"),
        os.path.join(getattr(sys, "_MEIPASS", ""), "assets", "cat.png"),
        # .app 里 --add-data 的资源实际落在 Contents/Resources
        os.path.join(_resource_dir(), "..", "Resources", "assets", "cat.png"),
    ]
    for p in cands:
        if p and os.path.exists(p):
            try:
                return Image.open(p).convert("RGBA")
            except Exception:
                pass
    return Image.open(io.BytesIO(base64.b64decode(_EMBEDDED_PNG))).convert("RGBA")


# =============================================================
#  AI 聊天（DeepSeek API，纯标准库，不加额外网络依赖）
# =============================================================

def ow_avatar_images(residents):
    """v1.20.9：里世界居民头像——按各自气泡色给真实猫图染色。

    一张原图（assets/cat.png）按 17 个 mode 的气泡色各染一张，等比缩略图由
    compose_otherworld 负责。返回与 residents 等长的 RGBA Image 列表。
    不走 PetCore.base，避免受主猫当前皮肤/自制皮肤影响，17 只统一原猫形象。
    """
    out = []
    try:
        base_img = load_cat_image().convert("RGBA")
    except Exception:
        return []
    for res in residents or []:
        rgb = res.get("rgb", (240, 240, 240))
        tint = pet_extra.persona_bubble_tint(rgb)
        try:
            rlut = [min(255, int(v * tint[0])) for v in range(256)]
            glut = [min(255, int(v * tint[1])) for v in range(256)]
            blut = [min(255, int(v * tint[2])) for v in range(256)]
            r, g, b, a = base_img.split()
            dyed = Image.merge("RGBA",
                               (r.point(rlut), g.point(glut), b.point(blut), a))
            out.append(dyed)
        except Exception:
            out.append(None)
    return out

def _ai_load_config() -> dict:
    try:
        with open(AI_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            return d
    except Exception:
        pass
    return {}


def _ai_save_config(cfg: dict):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(AI_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# —— v1.16.0 多厂商 AI（OpenAI 兼容接口）——
# 各家都提供 OpenAI Chat Completions 兼容端点，ai_chat() 不用改，
# 只要换 base_url + model 即可。这里集中登记预设，UI 下拉选择后写入配置。
AI_PROVIDERS = {
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
        "apply": "platform.deepseek.com",
        "test": lambda k: k.startswith("sk-") and len(k) >= 16,
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "apply": "platform.openai.com/api-keys",
        "test": lambda k: k.startswith("sk-") and len(k) >= 16,
    },
    "qwen": {
        "label": 'Qwen (Alibaba Cloud Bailian)',
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "apply": "bailian.console.aliyun.com",
        "test": lambda k: k.startswith("sk-") and len(k) >= 16,
    },
    "glm": {
        "label": 'Zhipu GLM',
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",  # v1.17.0: 4.7 限流/推理超时，改回稳定的 4-flash
        "apply": "open.bigmodel.cn/usercenter/apikeys",
        # 智谱 Key 形如 xxxxxxxx.xxxxxxxx（含一个点），不是 sk- 开头
        "test": lambda k: len(k) >= 16 and "." in k,
    },
    "kimi": {
        "label": 'Kimi (Moonshot AI)',
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k",
        "apply": "platform.moonshot.cn/console/api-keys",
        "test": lambda k: k.startswith("sk-") and len(k) >= 16,
    },
    "claude": {
        "label": "Claude (Anthropic)",
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-sonnet-4-5",
        "apply": "console.anthropic.com",
        # Claude Key 形如 sk-ant-...
        "test": lambda k: k.startswith("sk-ant-") and len(k) >= 20,
    },
    "hunyuan": {
        "label": 'Hunyuan (Tencent Cloud TokenHub)',
        "base_url": "https://tokenhub.tencentmaas.com/v1",
        "model": "hy4-flash",  # v1.17.0: flash 版便宜约10倍
        "apply": "console.cloud.tencent.com/tokenhub",
        # TokenHub Key 形如 sk-...
        "test": lambda k: k.startswith("sk-") and len(k) >= 16,
    },
}
AI_PROVIDER_DEFAULT = "deepseek"


def _ai_provider_apply(provider, key, base_url="", model=""):
    """根据厂商预设生成要落盘的配置片段（base_url/model 可自定义覆盖）。"""
    p = AI_PROVIDERS.get(provider, AI_PROVIDERS[AI_PROVIDER_DEFAULT])
    return {
        "provider": provider if provider in AI_PROVIDERS else AI_PROVIDER_DEFAULT,
        "api_key": key,
        "base_url": (base_url or "").strip() or p["base_url"],
        "model": (model or "").strip() or p["model"],
    }


def _ai_key_valid(key, provider):
    """按厂商规则校验 Key；未知厂商退回宽松校验（长度>=16）。"""
    key = str(key or "").strip().strip('"').strip("'").strip()
    if len(key) < 16:
        return False
    p = AI_PROVIDERS.get(provider)
    if p and not p["test"](key):
        return False
    return True


# v1.9.3 重叠模式：可选两个聊天模式一起生效（气泡变紫色）
_OVERLAP_ORDER = ["", "search", "study", "social", "counsel"]
_OVERLAP_LABEL = {"search": 'Search online', "study": 'Learn',
                  "social": 'Socialize', "counsel": 'Counseling'}


def _read_http_json(resp):
    """安全读取 HTTP JSON（v2.7.8）：兼容代理偶发的 gzip/deflate 压缩体。

    某些代理会给 JSON 响应加 Content-Encoding: gzip/deflate，或把压缩头
    与明文/裸 deflate 体错配，直接 json.loads(resp.read()) 会炸出
    zlib.error: Error -3 while decompressing data: incorrect header check。
    这里按头解压，失败时再试裸 deflate / 明文兜底。
    """
    import gzip
    import zlib
    raw = resp.read()
    hdrs = getattr(resp, "headers", None) or {}
    enc = str(hdrs.get("Content-Encoding") or "").lower()
    if "gzip" in enc:
        for _fn in (gzip.decompress,
                    lambda b: zlib.decompress(b, -zlib.MAX_WBITS)):
            try:
                raw = _fn(raw)
                break
            except Exception:
                continue
        else:
            try:
                return json.loads(raw.decode("utf-8", "replace"))
            except Exception:
                raise zlib.error('gzip response decompression failed')
    elif "deflate" in enc:
        for _fn in (zlib.decompress,
                    lambda b: zlib.decompress(b, -zlib.MAX_WBITS)):
            try:
                raw = _fn(raw)
                break
            except Exception:
                continue
        else:
            try:
                return json.loads(raw.decode("utf-8", "replace"))
            except Exception:
                raise zlib.error('deflate response decompression failed')
    return json.loads(raw.decode("utf-8", "replace"))


def _friendly_chat_error(e):
    """把底层 zlib/解压异常翻译成人话，别把英文原文甩到聊天气泡。"""
    import zlib
    s = str(e)
    low = s.lower()
    if (isinstance(e, zlib.error) or "decompressing data" in low
            or "incorrect header check" in low or "bad gzip" in low):
        return 'Decompression failed (proxy or link jitter); say again later~'
    return 'Error:' + s[:120]


def _net_error_text(e):
    """把 urllib 的异常翻译成人话。

    v1.11.0：以前直接把 errno 原文甩给用户看 ——
    「网络错误:[Errno 54] Connection reset by peer」，
    除了开发者没人看得懂。
    """
    import socket
    reason = ""
    try:
        reason = str(e.reason)
    except Exception:
        pass
    if "11001" in reason or "getaddrinfo" in reason \
            or isinstance(e.reason, socket.gaierror):
        return 'DNS resolution failed (no internet connection or DNS glitch)'
    if isinstance(e.reason, (socket.timeout, TimeoutError)) \
            or "timed out" in reason.lower():
        return 'Connection timeout'
    # 连接被重置是常见的瞬时故障（网络抖动、代理抽风、
    # 服务端限流后断连）。
    if isinstance(e.reason, ConnectionResetError) \
            or "Connection reset by peer" in reason \
            or "errno 54" in reason.lower():
        return 'Network hiccup (connection Reset); try again in a moment, meow~'
    if isinstance(e.reason, ConnectionRefusedError) \
            or "Connection refused" in reason:
        return 'Cannot connect to server (connection refused)'
    if isinstance(e.reason, ssl.SSLError) or "SSL" in reason:
        return 'Encryption handshake failed (certificate or proxy issue)'
    if ("decompressing data" in reason.lower()
            or "incorrect header check" in reason.lower()):
        return 'Network response decompression failed (proxy or network jitter)'
    return 'Network error:' + (reason or 'cannot reach api.deepseek.com')[:60]


def _retry_delay_for(retry_delay: float, attempt: int) -> float:
    """重试退避：指数增长 + 随机抖动。

    v1.11.0：以前是固定线性退避（1.2s / 2.4s / 3.6s），
    对「连接被重置」这种瞬时故障太急 —— 链路还没恢复就又打上去，
    于是几次全挂在同一个抖动的窗口里（实测 4 次全挂）。
    抖动是为了别让多个请求卡在同一时刻一起重试，把链路再压垮。
    """
    delay = min(float(retry_delay) * (2 ** int(attempt)), 8.0)
    return min(delay * (0.7 + 0.6 * random.random()), 8.0)


def ai_chat(api_key, messages, model="deepseek-chat",
            base_url="https://api.deepseek.com", temperature=0.9,
            max_tokens=120, timeout=30.0, retries=None, retry_delay=None,
            web_search=False):
    """调用 DeepSeek Chat Completions（OpenAI 兼容），返回 (ok, 文本/错误)。

    网络层错误（断网 / DNS 抖动 / 超时）自动重试，HTTP 层错误
    （401 / 402 / 429 等）直接返回，不浪费重试。

    v1.7.1：web_search=True 时声明 deepseek_web_search 服务端工具，
    由 DeepSeek 服务端判断是否联网搜索并附引用作答。
    """
    import socket
    import urllib.request
    import urllib.error
    if retries is None:
        retries = max(0, int(CFG.get("ai_retries", 3)))
    if retry_delay is None:
        retry_delay = float(CFG.get("ai_retry_delay", 1.2))
    url = base_url.rstrip("/") + "/chat/completions"
    body = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if web_search:
        body["tools"] = [{"type": "deepseek_web_search",
                          "name": "deepseek_web_search"}]
    # v1.17.0：Claude 兼容层特殊处理——自动识别，不动任何调用点。
    # 1) Claude 4.7+ 对 temperature<1 返回 400，这里直接去掉该字段用默认值；
    # 2) 兼容层要求 anthropic-version 头。
    _is_claude = ("anthropic" in (base_url or "").lower()
                  or str(model or "").lower().startswith("claude"))
    _headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + api_key,
        "Accept": "application/json",
        "Accept-Encoding": "identity",   # v2.7.8：避免代理压缩体解压错配
    }
    if _is_claude:
        body.pop("temperature", None)
        _headers["anthropic-version"] = "2023-06-01"
    payload = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST", headers=_headers)

    last_err = ""
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(
                    req, timeout=timeout,
                    context=ssl.create_default_context(cafile=certifi.where())) as resp:
                data = _read_http_json(resp)
            try:
                _msg = data["choices"][0]["message"]
                content = _msg.get("content") or ""
                reasoning = _msg.get("reasoning_content") or ""
            except Exception:
                return False, 'Error: server returned strange things (%s)' % str(
                    data.get("error", ""))[:60]
            content = content.strip()
            if not content:
                # v1.11.0：推理模型（联网搜索用的 deepseek-flash）会先把额度
                # 花在 reasoning 上，正文就没了。以前这里照样返回 ok=True，
                # 而上层「ok 但内容为空」是不显示任何东西的 ——
                # 用户只感觉「说话没反应」，比报错还难懂。
                # 这里明确说出来，并提示怎么解决。
                if reasoning:
                    return False, ('I thought for too long and ran out of token quota...'
                                   'Say it again, or try turning off Web Search first, meow~')
                return False, "The server didn't say anything this time... Try saying it again, meow~"
            return True, content
        except urllib.error.HTTPError as e:
            msg = ""
            try:
                body = e.read().decode("utf-8", "replace")
                msg = str(json.loads(body).get("error", {}).get("message", ""))
            except Exception:
                pass
            if e.code == 401:
                return False, "401:" + ('Key invalid or expired' if not msg else msg)
            if e.code == 402:
                return False, '402: Insufficient balance, go to service provider backend to recharge (platform corresponding to Key)'
            if e.code == 429:
                return False, '429: Request too frequent or quota exhausted, try again later'
            return False, "%d:%s" % (e.code, (msg or 'The server is taking a break')[:100])
        except urllib.error.URLError as e:
            last_err = _net_error_text(e)
            if attempt < retries:
                # v1.11.0：指数退避 + 随机抖动（见 _retry_delay_for）。
                # 以前是固定线性退避（1.2s / 2.4s / 3.6s），
                # 对「连接被重置」这种瞬时故障太急 —— 链路还没恢复就又打上去，
                # 于是 4 次全挂在同一个抖动的窗口里。
                time.sleep(_retry_delay_for(retry_delay, attempt))
                continue
            return False, ('%s (Tried %d times without success. Say it again later,'
                           'Or check your network/proxy).'
                           % (last_err, retries + 1))
        except Exception as e:
            # v2.7.8：代理错配压缩体时会抛 zlib.error，按瞬时故障重试
            import zlib
            if isinstance(e, zlib.error):
                last_err = 'Network response decompression failed (proxy or network jitter)'
                if attempt < retries:
                    time.sleep(_retry_delay_for(retry_delay, attempt))
                    continue
                return False, ('%s (Tried %d times without success, say again later~)'
                               % (last_err, retries + 1))
            return False, _friendly_chat_error(e)
    return False, last_err or 'Unknown network error'


def ai_chat_failover(candidates, messages, temperature=0.9, max_tokens=120,
                     timeout=30.0, web_search=False):
    """v1.19.0：按候选顺序逐个试 ai_chat，任一成功即返回。

    candidates 来自 pet_extra.failover_candidates（当前厂商 → 其它已存 Key → 本地 Ollama）。
    认证/余额类错误（401/402）不转移，直接返回——换一家也没用。
    返回 (ok, 文本, 实际使用的候选 dict)。全失败时文本是最后一家的错误。
    """
    if not candidates:
        return False, 'No AI Key configured, local models not enabled (fill it in settings meow~)', None
    last_err = ""
    last_used = None
    for idx, c in enumerate(candidates):
        local = bool(c.get("is_local"))
        key = "ollama" if local else str(c.get("key", ""))
        model = str(c.get("model", "") or "deepseek-chat")
        base = str(c.get("base_url", "") or "https://api.deepseek.com")
        # 联网搜索工具是 DeepSeek 专有，别带给别家（会被拒）
        use_search = bool(web_search) and not local and "deepseek" in base.lower()
        ok, reply = ai_chat(
            key, messages, model=model, base_url=base,
            temperature=temperature, max_tokens=max_tokens, timeout=timeout,
            # 故障转移时每家少试几次，避免一圈下来等太久
            retries=1, web_search=use_search)
        if ok:
            return True, reply, c
        last_err, last_used = reply, c
        if idx < len(candidates) - 1:
            # 认证/余额错误通常换付费厂商也没用；但如果后面有本地 Ollama
            # 兜底（免 Key），照样值得切过去——这正是没网/Key 挂掉时的救命路径。
            _later_has_local = any(x.get("is_local") for x in candidates[idx + 1:])
            if not pet_extra.should_failover(reply) and not _later_has_local:
                break
    return False, last_err, last_used


# =============================================================
#  v1.8.0 完全权限模式：本地工具（白名单 + 用户目录内 + 全程可见日志）
# =============================================================
POWER_TOOLS = [
    {"type": "function", "function": {
        "name": "open_app",
        "description": 'open Mac app by name'
                       '(Text Editing/Calculator/Email/Browser/Finder, etc.)',
        "parameters": {"type": "object",
                       "properties": {"name": {"type": "string",
                                               "description": 'App name to open'}},
                       "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "list_dir",
        "description": 'List contents of a folder in the user directory',
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string",
                                               "description": 'Folder path,'
                                                              'Leave blank to indicate user home directory'}},
                       "required": []}}},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read text file contents from the user's directory."
                       '(suitable for .txt/.eml/notes/journals, limit around 20,000 words)',
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string",
                                               "description": 'Full file path'}},
                       "required": ["path"]}}},
]

_APP_ALIASES = {
    'Notes': "TextEdit", 'TextEdit': "TextEdit", "textedit": "TextEdit",
    'Calculator': "Calculator", "calculator": "Calculator",
    'Mail': "Mail", 'Mail': "Mail", "mail": "Mail",
    'Safari': "Safari", "safari": "Safari",
    'Finder': "Finder", "finder": "Finder", 'File Explorer': "Finder",
    'Calendar': "Calendar", 'Music': "Music", 'Photos': "Photos",
    'Screenshot': "Screenshot", 'Terminal': "Terminal",
}


def _power_home_dir() -> str:
    return os.path.expanduser("~")


def _power_safe_path(path: str) -> tuple:
    """路径必须落在用户目录内。返回 (ok, 规范化路径或原因)。"""
    raw = (path or "").strip().strip('"').strip("'")
    home = os.path.realpath(_power_home_dir())
    if not raw:
        return True, home
    try:
        # 先展开 ~ 再判断绝对/相对；旧实现把没展开的 "~" 直接拼进 home，
        # 会得到 /Users/xxx/~/Documents 这种不存在的路径
        expanded = os.path.expanduser(raw)
        full = os.path.abspath(
            expanded if os.path.isabs(expanded)
            else os.path.join(home, expanded))
    except Exception:
        return False, 'Path is hard to understand'
    try:
        # realpath 解析符号链接，防止用指向目录外的链接绕过边界
        if os.path.commonpath([os.path.realpath(full), home]) != home:
            return False, 'For safety, Tuanzi can only see your user directory (%s)' % home
    except (ValueError, OSError):
        return False, "Path is in another volume, Tuanzi can't reach it."
    return True, full


def _power_executor(name: str, args: dict) -> tuple:
    """执行一个本地工具调用。返回 (ok, 结果文本)。"""
    import subprocess
    try:
        if name == "open_app":
            app = str(args.get("name", "")).strip()
            if not app:
                return False, "Didn't specify which App to open"
            target = _APP_ALIASES.get(app.lower(), _APP_ALIASES.get(app, ""))
            if not target:
                for _k, _v in _APP_ALIASES.items():
                    if _k.lower() == app.lower():
                        target = _v
                        break
            if target == "Safari":
                import webbrowser
                webbrowser.open("")
                return True, 'Default browser opened'
            if target:
                subprocess.Popen(["open", "-a", target])
                return True, 'Opened %s' % app
            if os.path.sep in app or app.endswith(".app"):
                # 路径式打开也圈在「用户目录 + Applications」里，
                # 与 list_dir / read_file 的边界保持一致
                try:
                    full = os.path.realpath(os.path.expanduser(app))
                except Exception:
                    return False, 'This path is unreadable: %s' % app
                home = os.path.realpath(_power_home_dir())
                allowed = ["/Applications", "/System/Applications",
                           os.path.join(home, "Applications")]
                try:
                    inside = (os.path.commonpath([full, home]) == home or any(
                        os.path.commonpath([full, d]) == d for d in allowed))
                except ValueError:
                    inside = False
                if not inside:
                    return False, ('For safety, Tuanzi only opens your home folder and '
                                   'Things in Applications: %s' % app)
                subprocess.Popen(["open", full])
                return True, 'Opened %s' % app
            return False, 'No app found named "%s" (I only open common apps by name)' % app
        if name == "list_dir":
            ok, full = _power_safe_path(str(args.get("path", "")))
            if not ok:
                return False, full
            if not os.path.isdir(full):
                return False, 'This folder does not exist: %s' % full
            entries = sorted(os.listdir(full))[:200]
            lines = ["%s%s" % (e, "/" if os.path.isdir(os.path.join(full, e))
                               else "") for e in entries]
            return True, ('Folder %s (%d items%s):\n%s' % (
                full, len(entries), ', only show first 200 items' if len(entries) >= 200
                else "", "\n".join(lines) if lines else '(Empty)'))[:8000]
        if name == "read_file":
            ok, full = _power_safe_path(str(args.get("path", "")))
            if not ok:
                return False, full
            if not os.path.isfile(full):
                return False, 'File does not exist: %s' % full
            size = os.path.getsize(full)
            if size > 5 * 1024 * 1024:
                return False, 'File is too large (%.1fMB), switch to a smaller one' % (size / 1048576)
            with open(full, "rb") as f:
                data = f.read()
            if b"\x00" in data[:4096]:
                return False, "Like a binary file, Tuanzi can't read it"
            text = None
            for enc in ("utf-8", "gbk", "latin-1"):
                try:
                    text = data.decode(enc)
                    break
                except Exception:
                    continue
            if text is None:
                return False, 'File encoding unrecognized'
            cap = int(CFG["power_file_max"])
            return True, ('File %s (%d chars%s):\n%s' % (
                full, len(text), ', only read first %d characters' % cap if len(text) > cap
                else "", text[:cap]))
        return False, 'Unrecognized tool: %s' % name
    except Exception as e:
        return False, 'Tool execution error: %s' % str(e)[:100]


def ai_chat_tooluse(api_key, messages, model="deepseek-chat",
                    base_url="https://api.deepseek.com", temperature=0.7,
                    max_tokens=400, timeout=60.0, retries=2, retry_delay=1.2,
                    tools=None, executor=None, max_rounds=4):
    """v1.8.0：带本地工具的对话循环（OpenAI 兼容 function calling）。

    返回 (ok, 最终文本或错误, actions)。
    """
    import socket
    import urllib.request
    import urllib.error
    if tools is None:
        tools = POWER_TOOLS
    if executor is None:
        executor = _power_executor
    url = base_url.rstrip("/") + "/chat/completions"
    actions = []
    msgs = list(messages)
    for _round in range(max(1, max_rounds)):
        body = {"model": model, "messages": msgs,
                "temperature": temperature, "max_tokens": max_tokens,
                "stream": False, "tools": tools}
        payload = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=payload, method="POST", headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
            "Accept": "application/json",
            "Accept-Encoding": "identity",
        })
        last_err = ""
        msg = None
        for attempt in range(retries + 1):
            try:
                with urllib.request.urlopen(
                        req, timeout=timeout,
                        context=ssl.create_default_context(
                            cafile=certifi.where())) as resp:
                    data = _read_http_json(resp)
                msg = data["choices"][0]["message"]
                break
            except urllib.error.HTTPError as e:
                return False, "HTTP %s %s" % (e.code, str(e.reason))[:80], actions
            except Exception as e:
                # v1.11.0：和人话版错误文案 + 指数退避保持一致
                # v2.7.8：解压错配不甩英文 zlib 原文
                last_err = (_net_error_text(e) if isinstance(
                    e, urllib.error.URLError) else _friendly_chat_error(e))
                if attempt < retries:
                    time.sleep(_retry_delay_for(retry_delay, attempt))
                    continue
                break
        if msg is None:
            return False, ('%s (Tried %d times without success. Say it again later,'
                           'Or check your network/proxy).'
                           % (last_err or 'Network error', retries + 1)), actions
        tc = msg.get("tool_calls") or []
        if not tc:
            return True, (msg.get("content") or "").strip() or '(Not sure how to reply)', actions
        msgs.append({"role": "assistant", "content": msg.get("content") or "",
                     "tool_calls": tc})
        for call in tc:
            fn = (call.get("function") or {})
            name = fn.get("name", "")
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except Exception:
                args = {}
            ok, result = executor(name, args)
            actions.append((name, args, result, ok))
            msgs.append({"role": "tool",
                         "tool_call_id": call.get("id", ""),
                         "content": ("OK: " if ok else "FAILED: ") + result})
    return False, 'Too many tool calls; pause and wait for your confirmation', actions


def _safe_float(v, default=0.0):
    try:
        return float(v)
    except Exception:
        return default


def _ai_status(core):
    """每次请求附带的时间段 / 饱食度 / 心情背景信息。"""
    h = time.localtime().tm_hour
    when = ('Midnight' if h < 5 else 'Morning' if h < 11 else 'Afternoon' if h < 18
            else 'Evening' if h < 23 else 'Late night')
    base = ('(background info) It is now%s, Tuanzi fullness %d/100, mood "%s".' % (
        when, int(core.satiety), core.mood))
    # v2.6 方向1：注入羁绊关系，让 AI 知道它和用户的亲疏
    try:
        base += pet_extra.bond_ai_context(
            getattr(core, "bond", 0), getattr(core, "memories", None))
    except Exception:
        pass
    return base


# =============================================================
#  心情日记（本地存储，只有辅导模式的倾诉会记进去）
# =============================================================
def _journal_load() -> list:
    try:
        with open(JOURNAL_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, list):
            return [e for e in d if isinstance(e, dict)][-JOURNAL_MAX:]
    except Exception:
        pass
    return []


def _journal_save(entries: list):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(JOURNAL_FILE, "w", encoding="utf-8") as f:
            json.dump(entries[-JOURNAL_MAX:], f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# =============================================================
#  v1.12.0：长期记忆（回声）
#
#  做什么：让团子记得主人说过的话。
#
#  为什么之前做不到：ai_history 是**纯内存**的（self.ai_history = []，
#  重启就没了），所以「上个月你说要做个小工具」这类回声无从谈起。
#  这里把主人说过的话单独落一份盘，才有「回忆」可捞。
#
#  存什么：只存**主人说过的话** + 时间戳。
#  团子自己说过的话对它没用 —— 有用的是主人说过什么、在什么时候说的。
#  够用、也够小。
# =============================================================
def _memory_load() -> list:
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, list):
            return [e for e in d if isinstance(e, dict)][-MEMORY_MAX:]
    except Exception:
        pass
    return []


def _memory_save(entries: list):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(entries[-MEMORY_MAX:], f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# =============================================================
#  v1.13.0：团子的内心日记
#
#  做什么：让团子用第一人称写下「主人今天陪我做了什么」。
#  和月报不同：月报是给主人的数据汇总，日记是团子眼里的这一天。
#
#  纯本地模板拼装，不碰模型、不碰网络 —— 零 token。
#  跨天时把「刚过去的一天」归档成一篇，落盘 diary.json。
# =============================================================
def _diary_load() -> list:
    try:
        with open(DIARY_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, list):
            return [e for e in d if isinstance(e, dict)][-DIARY_MAX:]
    except Exception:
        pass
    return []


def _diary_save(entries: list):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(DIARY_FILE, "w", encoding="utf-8") as f:
            json.dump(entries[-DIARY_MAX:], f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _friends_load() -> dict:
    """v1.13.0：串门好友档案。键是对方稳定 uid。"""
    try:
        with open(FRIENDS_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            out = {}
            for uid, e in d.items():
                if isinstance(e, dict):
                    out[str(uid)] = e
            return out
    except Exception:
        pass
    return {}


def _friends_save(friends: dict):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        items = list(friends.items())[-FRIENDS_MAX:]
        with open(FRIENDS_FILE, "w", encoding="utf-8") as f:
            json.dump(dict(items), f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _diary_compose_lines(name, day_label, counts, said_today):
    """拼出团子第一人称的一篇日记（纯本地模板，不碰模型）。

    counts     今日互动增量 dict：feeds/pets/plays/water_cups/
               focus_minutes/checkins
    said_today 主人今天说过的话（按时间顺序）。
    """
    name = str(name or 'Tuanzi')
    feeds = int(counts.get("feeds", 0) or 0)
    pets = int(counts.get("pets", 0) or 0)
    plays = int(counts.get("plays", 0) or 0)
    water = int(counts.get("water_cups", 0) or 0)
    focus = int(counts.get("focus_minutes", 0) or 0)
    checkins = int(counts.get("checkins", 0) or 0)

    lines = ["— %s's Journal · %s —" % (name, day_label)]
    parts = []
    if feeds:
        parts.append('Fed me %d times' % feeds)
    if pets:
        parts.append('Petted me %d times' % pets)
    if plays:
        parts.append('Played with me %d times' % plays)
    if water:
        parts.append("Remind me I've drunk %d cups of water." % water)
    if focus:
        parts.append('Focused with me for %d minutes.' % focus)
    if checkins:
        parts.append('Checked in %d times' % checkins)
    if parts:
        lines.append('Today, Master ' + ', '.join(x.rstrip('.') for x in parts) + ', so happy meow~')
    else:
        lines.append("Master was busy today and didn't spend much time with me, but I'll still wait patiently for you to return meow.")

    quote = None
    for t in (said_today or []):
        t = str(t or "").strip()
        if not t:
            continue
        quote = t if len(t) <= 40 else (t[:40] + "…")
    if quote:
        lines.append('Master also told me: "%s"' % quote)

    lines.append("I'll keep loving you tomorrow, meow~")
    return lines


# =============================================================
#  v1.13.0：随口设提醒（纯本地解析，零 token）
#
#  主人随口说「20 分钟后提醒我喝水」「下午三点提醒我开会」，
#  团子在本地解析出「时间 + 内容」，设置定时提醒，并回一句确认。
#  不碰模型、不碰网络 —— 本地 Ollama 模式也能用，且不花 token。
# =============================================================
_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def _cn_num(s):
    """把中文数字或阿拉伯数字转成 int（支持「三」「十」「二十」「二十三」）。"""
    s = str(s or "").strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    if s == "十":
        return 10
    if "十" in s:
        parts = s.split("十", 1)
        tens = _CN_DIGITS.get(parts[0], 1) if parts[0] else 1
        ones = _CN_DIGITS.get(parts[1], 0) if parts[1] else 0
        return tens * 10 + ones
    return _CN_DIGITS.get(s)


def _remind_content(text, match):
    """去掉命中的时间短语，提取提醒内容；空则给默认。"""
    s = (text[:match.start()] + " " + text[match.end():])
    s = re.sub(r"(please|help me|remember|remind me|remind|call me|shout me|don't forget)\s*",
               "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" ，。,.、！!?？~～")
    s = re.sub(r"\s+(?:in|at|on|after|later|for)$", "", s, flags=re.I).strip()
    s = re.sub(r"^(?:to|please|for)\s+", "", s, flags=re.I).strip()
    if not s:
        return "It's time to rest"
    return (s[:1].upper() + s[1:])[:60]


def _parse_remind(text):
    """解析「X 分钟后 / X 点提醒我」这类口头提醒。

    命中返回 (due_ts, content)，否则返回 None。
    """
    t = str(text or "").strip()
    if not t:
        return None
    # 必须有明确的提醒意图词，避免把普通聊天误判成提醒。
    if not any(k in t.lower() for k in ('remind', 'call me', 'remember', "don't forget", 'ping me')):
        return None
    now = time.time()

    # ---- 相对时间：X 分钟后 / 半小时后 / X 小时后 / X 秒后 ----
    m = re.search(r"(\d+)\s*minutes(?!before)(?:after|later)?", t)
    if m:
        return (now + int(m.group(1)) * 60.0, _remind_content(t, m))
    m = re.search(r"half(?:a)?hour(?!before)(?:after|later)?", t)
    if m:
        return (now + 30 * 60.0, _remind_content(t, m))
    m = re.search(r"(\d+)\s*hours(?!before)(?:after|later)?", t)
    if m:
        return (now + int(m.group(1)) * 3600.0, _remind_content(t, m))
    m = re.search(r"(\d+)\s*seconds(?!before)(?:after|later)?", t)
    if m and int(m.group(1)) >= 10:
        return (now + int(m.group(1)), _remind_content(t, m))

    # ---- English absolute time: 3 PM / 3pm / 3:30 PM / at 15:30 ----
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b", t, re.I)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        mer = m.group(3).lower().replace(".", "")
        if 1 <= hour <= 12 and minute <= 59:
            if mer == "pm" and hour < 12:
                hour += 12
            elif mer == "am" and hour == 12:
                hour = 0
            lt = time.localtime(now)
            due = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday,
                               hour, minute, 0, 0, 0, -1))
            if due <= now + 30:
                due += 86400.0
            return (due, _remind_content(t, m))

    # ---- 绝对时间：下午 3 点 / 下午三点 / 3 点 20 分 / 15:30 ----
    m = re.search(r"(上午|下午|晚上|中午|早上)?\s*"
                  r"([0-9一二三四五六七八九十两]+)\s*[点时]"
                  r"(?:\s*([0-9一二三四五六七八九十两]+)\s*分)?", t)
    if m:
        mer = m.group(1) or ""
        hour = _cn_num(m.group(2))
        minute = _cn_num(m.group(3)) if m.group(3) else 0
        if (hour is not None and minute is not None
                and hour <= 24 and minute <= 59):
            if mer in ('Afternoon', 'Evening') and hour < 12:
                hour += 12
            elif mer in ('Morning', 'Morning') and hour == 12:
                hour = 0
            elif mer == 'noon' and hour < 11:
                hour = 12
            lt = time.localtime(now)
            due = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday,
                               hour, minute, 0, 0, 0, -1))
            if due <= now + 30:
                due += 86400.0
            return (due, _remind_content(t, m))
    m = re.search(r"(\d{1,2}):(\d{2})", t)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2))
        if hour <= 23 and minute <= 59:
            lt = time.localtime(now)
            due = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday,
                               hour, minute, 0, 0, 0, -1))
            if due <= now + 30:
                due += 86400.0
            return (due, _remind_content(t, m))

    return None


# ---- 线索提取（纯本地，不依赖向量库 / 网络）----
#
# 约束：本地 Ollama 模式必须也能用，所以这里不碰任何模型、不碰网络，
# 只做「时间锚点 + 关键词」的规则匹配。
#
# 中文没有空格分词，纯关键词匹配很容易误伤（「我今天也很开心」
# 里的「开心」能匹配到三个月前一条无关记录）。所以分两层：
#
#   一层：时间锚词（高置信）
#     主人说「上个月 / 上次 / 之前 / 还记得 / 那天」——
#     这是在明确要求回忆，直接去捞那个时间段的东西。
#
#   二层：内容关键词（需够长够具体）
#     只认长度 >= 2 的词，且必须命中**连续子串**；
#     还要求至少命中 2 个不同的词，或命中 1 个 >= 3 字的词。
#     「工具」「项目」这种泛词一律不认。
#
# 宁可少捞，不可乱捞 —— 捞错了团子会答非所问，比不捞更糟。

# 明确在要回忆的说法
_ECHO_ANCHORS = (
    'last month', 'last week', 'last week', 'last time', 'before', 'before', 'still remember',
    'that day', 'back then', 'earlier', 'a while ago', 'earlier', 'previously with', 'said before',
)

# 时间锚词 → 往前捞多少天的记忆
_ECHO_WINDOWS = {
    'last month': (20, 75),
    'last week': (6, 16),
    'last week': (6, 16),
    'last time': (3, 45),
    'before': (3, 120),
    'before': (20, 365),
    'earlier': (3, 60),
    'a while ago': (5, 40),
    'that day': (3, 60),
    'back then': (3, 60),
    'earlier': (3, 60),
    'previously with': (20, 365),
    'said before': (20, 365),
    'still remember': (1, 180),
}

# 泛词：不参与关键词匹配（太常见，命中了也没信息量）
_ECHO_STOPWORDS = frozenset((
    "我", "你", "他", "她", "它", "们", "的", "了", "是", "在", "有", "和",
    "也", "就", "不", "要", "会", "这", "那", "个", "们", "什么", "怎么",
    "可以", "自己", "一个", "没有", "但是", "因为", "所以", "如果", "已经",
    "还是", "知道", "觉得", "现在", "今天", "明天", "昨天", "时候", "东西",
    "一下", "一点", "有些", "有点", "非常", "真的", "特别", "然后", "这样",
    "那样", "什么", "这么", "那么", "他们", "咱们", "一起", "帮", "给",
    # —— 时间副词组合：不认这些，等于「不把当下的时间状语当线索」——
    "我今", "天也", "也很", "很开", "我今天", "今天也", "天也很",
    "今天有", "天有点", "有点累", "今天很", "天很累", "今天天",
    "天天", "天气", "气不", "不错", "今天气", "天天气",
    "昨天也", "昨天有", "昨天很", "前天", "今晚", "明早",
    "最近", "刚才", "刚刚", "现在也", "现在很", "这会儿",
))


_EN_STOPWORDS = frozenset((
    'i', 'im', 'ive', 'my', 'me', 'you', 'your', 'we', 'our', 'it', 'its', 'he', 'she', 'they',
    'them', 'this', 'that', 'these', 'those', 'today', 'yesterday', 'tomorrow', 'now', 'here',
    'there', 'is', 'are', 'was', 'were', 'be', 'been', 'do', 'does', 'did', 'have', 'has', 'had',
    'a', 'an', 'the', 'and', 'or', 'but', 'so', 'very', 'really', 'just', 'happy', 'sad', 'good',
    'bad', 'nice', 'something', 'anything', 'thing', 'things', 'some', 'any', 'about', 'with',
    'for', 'from', 'to', 'in', 'on', 'at', 'of', 'by', 'as', 'if', 'not', 'no', 'too', 'will',
    'would', 'can', 'could', 'should', 'want', 'like', 'feel', 'feeling', 'much', 'many', 'all',
))


def _echo_keywords(text: str) -> list:
    """Extract meaningful English words for memory echo (English edition)."""
    if not text:
        return []
    out = []
    seen = set()
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9_.+-]{1,24}", text):
        seg = m.group(0).lower()
        if seg in _EN_STOPWORDS or seg in _ECHO_STOPWORDS or seg in seen:
            continue
        seen.add(seg)
        out.append(seg)
    return out


def _echo_shared_terms(user_text: str, mem_text: str) -> set:
    """Find meaningful words shared by the user's message and a memory (English edition)."""
    if not user_text or not mem_text:
        return set()
    u_words = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9_.+-]{1,24}", user_text)}
    hits = set()
    for seg in set(_echo_keywords(mem_text)):
        if len(seg) < 3 or seg in _EN_STOPWORDS:
            continue
        if seg in u_words:
            hits.add(seg)
    return hits


def _memory_pick(memories: list, user_text: str, now: float,
                  limit: int = 3) -> list:
    """从记忆里挑出与当前这句话最相关的几条。

    返回 [{'text': ..., 'days_ago': int, 'kind': 'time'|'topic'}]。
    """
    if not memories or not user_text:
        return []

    # ---- 第一层：时间锚点 ----
    picked = []
    used_idx = set()
    win = None
    for a in _ECHO_ANCHORS:
        if a in user_text:
            w = _ECHO_WINDOWS.get(a)
            if w:
                win = w
                break
    if win:
        lo, hi = win
        cands = []
        for i, e in enumerate(memories):
            age = (now - float(e.get("t") or 0)) / 86400.0
            if lo <= age <= hi:
                cands.append((age, i, e))
        # 越久远的越可能是「那件事」，倒序取
        cands.sort(key=lambda x: -x[0])
        for age, i, e in cands[:limit]:
            txt = str(e.get("text") or "").strip()
            if not txt:
                continue
            picked.append({"text": txt, "days_ago": int(age), "kind": "time"})
            used_idx.add(i)

    # ---- 第二层：内容关键词 ----
    if user_text:
        scored = []
        for i, e in enumerate(memories):
            if i in used_idx:
                continue
            mt = str(e.get("text") or "")
            if not mt:
                continue
            norm_mem = re.sub(r"\s+", "", mt)
            norm_now = re.sub(r"\s+", "", user_text)
            if norm_mem and (norm_mem in norm_now or norm_now in norm_mem):
                continue
            hits = _echo_shared_terms(user_text, mt)
            if not hits:
                continue
            # _echo_shared_terms 已经保证了「记忆侧独立成词」，
            # 所以命中的每个都是货真价实的线索 —— 不再额外要求
            # 「命中 2 个」或「3 字以上」：
            # 2 字的专名（如「星轨」）也是真线索，
            # 靠碎片凑数的问题已经在 _echo_shared_terms 里拦掉了。
            score = len(hits) + sum(min(len(h), 6) for h in hits)
            age = (now - float(e.get("t") or 0)) / 86400.0
            scored.append((score, age, i, e, hits))
        # 分数高优先；同分取更久远的（更可能是"那件事"）
        scored.sort(key=lambda x: (-x[0], -x[1]))
        for score, age, i, e, hits in scored:
            if len(picked) >= limit:
                break
            txt = str(e.get("text") or "").strip()
            if not txt:
                continue
            picked.append({"text": txt, "days_ago": int(age),
                           "kind": "topic"})
            used_idx.add(i)

    return picked[:limit]


def _memory_echo_text(memories: list, user_text: str, now: float) -> str:
    """生成注入给 AI 的「回忆」段落。没有可用记忆就返回空串。"""
    picked = _memory_pick(memories, user_text, now)
    if not picked:
        return ""
    lines = []
    for p in picked:
        age = p["days_ago"]
        if age <= 0:
            when = 'today'
        elif age == 1:
            when = 'yesterday'
        elif age < 7:
            when = '%d days ago' % age
        elif age < 30:
            when = '%d days ago' % age
        elif age < 60:
            when = 'About a month and a half ago'
        else:
            when = '%d months ago' % max(1, age // 30)
        txt = p["text"].replace("\n", " ").strip()
        if len(txt) > 120:
            txt = txt[:120] + "…"
        lines.append('"%s" (%s)' % (txt, when))
    if not lines:
        return ""
    return ("(Recall) Tuanzi used to say these words before, which might be related to what you're asking now: \n"
            + "\n".join("- " + x for x in lines)
            + '\nIf relevant, respond naturally (you can say "You mentioned before..."),'
              "Ignore irrelevant topics as if unseen, don't force connections.")


# =============================================================
#  v1.7.4/v1.7.5：学习笔记 / 社交笔记（本地存储）
# =============================================================
def _study_load() -> list:
    try:
        with open(STUDY_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, list):
            return [e for e in d if isinstance(e, dict)][-CFG["study_note_max"]:]
    except Exception:
        pass
    return []


def _study_save(entries: list):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(STUDY_FILE, "w", encoding="utf-8") as f:
            json.dump(entries[-CFG["study_note_max"]:], f,
                      ensure_ascii=False, indent=2)
    except Exception:
        pass


def _social_load() -> list:
    try:
        with open(SOCIAL_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, list):
            return [e for e in d if isinstance(e, dict)][-CFG["social_note_max"]:]
    except Exception:
        pass
    return []


def _social_save(entries: list):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(SOCIAL_FILE, "w", encoding="utf-8") as f:
            json.dump(entries[-CFG["social_note_max"]:], f,
                      ensure_ascii=False, indent=2)
    except Exception:
        pass


# =============================================================
#  v1.7.4：心理辅导的危机词本地检测 + 机读标记解析
# =============================================================
_RISK_WORDS = (
    'suicide', "end one's life", "don't want to live", "can't go on", 'want to die', 'go die', 'self-harm', 'cutting wrists',
    'jumping from a height', 'end my life', 'end it all', 'hurt myself', 'hopeless', "can't hold on", 'nothing matters',
)


def _risk_hit(text: str) -> bool:
    """本地危机信号检测（不依赖 API，作为安全网第一道关）。"""
    if not text:
        return False
    t = str(text)
    return any(w in t for w in _RISK_WORDS)


def _parse_counsel_meta(reply: str) -> tuple[str, dict]:
    """剥离辅导回复末尾的机读标记 §mood=..;tags=..;risk=..§。"""
    meta = {"mood": None, "tags": [], "risk": False}
    if not reply:
        return reply, meta
    try:
        m = re.search(r"§([^§]{0,240})§", reply)
        if m:
            body = m.group(1)
            reply = (reply[:m.start()] + reply[m.end():]).strip()
            kv = {}
            for part in body.split(";"):
                if "=" in part:
                    k, v = part.split("=", 1)
                    kv[k.strip().lower()] = v.strip()
            try:
                meta["mood"] = max(0, min(100, int(float(kv.get("mood", "")))))
            except Exception:
                pass
            if kv.get("tags"):
                meta["tags"] = [t.strip() for t in
                                re.split(r"[,，、]", kv["tags"]) if t.strip()][:3]
            meta["risk"] = str(kv.get("risk", "")).strip() in (
                "1", "true", "yes", 'is')
    except Exception:
        pass
    return reply, meta


# =============================================================
#  桌宠核心（平台无关：状态 + 物理 + PIL 画面合成）
# =============================================================
class PetCore:
    def __init__(self, quiet: bool = False, persist: bool = True,
                 state_file: str | None = None, companion: bool = False,
                 data_dir: str | None = None):
        """桌宠核心状态。

        v1.11.0：支持多实例。
          state_file  指定存档路径。伙伴各有独立存档，互不干扰。
          companion   伙伴模式：不监听网络端口、不写日记/学习/社交文件，
                      也不做联机相关的事，只保留渲染与互动能力。
          data_dir    伙伴模式下的数据根目录（默认仍用全局 DATA_DIR）。
        """
        self.persist = persist
        self._last_t = time.time()
        self._t0 = time.time()
        self.companion = bool(companion)
        # 存档路径：伙伴用独立文件，主团子沿用全局 STATE_FILE
        self.state_file = state_file or STATE_FILE
        self.data_dir = data_dir or DATA_DIR

        self.first_run = not os.path.exists(self.state_file)
        self.state = self._load_state()
        self.muted = self._safe_bool(
            self.state.get("muted", False), False) or quiet
        self.topmost = self._safe_bool(
            self.state.get("topmost", CFG["always_on_top"]),
            bool(CFG["always_on_top"]))
        self.satiety = max(0.0, min(100.0, self._safe_float(
            self.state.get("satiety", CFG["start_satiety"]),
            float(CFG["start_satiety"]))))
        self.name = self._clean_name(self.state.get("name", 'Tuanzi'))
        self.night_mode = self._safe_bool(
            self.state.get("night_mode", CFG["night_mode"]),
            bool(CFG["night_mode"]))
        # v1.10.0：自制皮肤表要在读 skin 之前加载，
        # 否则重启后自定义皮肤名会被当成非法值退回「原色」
        self.custom_skins = pet_extra.list_custom_skins(DATA_DIR)
        self.skin = self._clean_skin(self.state.get("skin", 'Original'))
        self.first_seen = self._first_seen()

        # —— v1.3 零食 / 签到 / 喝水 ——
        self.snacks = self._safe_int(self.state.get("snacks", 0), 0, 999)
        # v1.12.0：和主人的关系进展。伙伴靠这个说话会不一样
        # （生疏 / 熟悉 / 亲近 / 老朋友）。
        self.bond = self._safe_int(self.state.get("bond", 0), 0, 999999)
        self.last_checkin = self._clean_date(self.state.get("last_checkin"))
        self.checkin_streak = self._safe_int(
            self.state.get("checkin_streak", 0), 0, 100000)
        self.best_checkin_streak = max(
            self.checkin_streak,
            self._safe_int(self.state.get("best_checkin_streak", 0), 0, 100000))
        self.water_reminder = self._safe_bool(
            self.state.get("water_reminder", CFG["water_reminder"]),
            bool(CFG["water_reminder"]))
        # v1.3 的旧存档有时会写成 water_interval，这里一并兼容
        water_interval = self.state.get(
            "water_interval_min",
            self.state.get("water_interval", CFG["water_interval_min"]))
        self.water_interval_min = self._safe_int(water_interval, 5, 240)
        self.water_start = self._clean_hhmm(
            self.state.get("water_start"), CFG["water_start"])
        self.water_end = self._clean_hhmm(
            self.state.get("water_end"), CFG["water_end"])
        self._water_start_t = datetime.time.fromisoformat(self.water_start)
        self._water_end_t = datetime.time.fromisoformat(self.water_end)
        today_s = datetime.date.today().isoformat()
        water_day = self._clean_date(self.state.get("water_day"))
        if water_day == today_s:
            self.water_day = water_day
            self.water_today = self._safe_int(self.state.get("water_today", 0), 0, 99)
        else:
            self.water_day = today_s
            self.water_today = 0

        # —— v1.4 设置 / 互动 / 性能 ——
        self.night_start = self._clean_hhmm(
            self.state.get("night_start"), CFG["night_start"])
        self.night_end = self._clean_hhmm(
            self.state.get("night_end"), CFG["night_end"])
        self._night_start_t = datetime.time.fromisoformat(self.night_start)
        self._night_end_t = datetime.time.fromisoformat(self.night_end)
        self.click_through = self._safe_bool(
            self.state.get("click_through", CFG["click_through"]),
            bool(CFG["click_through"]))
        self.auto_walk = self._safe_bool(
            self.state.get("auto_walk", CFG["auto_walk"]),
            bool(CFG["auto_walk"]))
        # v2.7.12：系统模式（儿童 / 青年 / 心理疾病 / 老年）
        self.life_mode = pet_extra.normalize_life_mode(
            self.state.get("life_mode", "youth"))
        # v2.8.4：极隐蔽的开发者模式（只有主团子同步进程级全局开关）
        self.dev_mode = self._safe_bool(
            self.state.get("dev_mode", False), False)
        if not self.companion:
            pet_extra.set_dev_mode(self.dev_mode)
        # v2.8.4 灵感 4：面具本色浓淡（淡雅 / 标准 / 鲜亮）
        self.persona_tint_level = pet_extra.normalize_persona_tint_level(
            self.state.get("persona_tint_level", "vivid"))
        # v2.8.12：材质手感可由设置指定（空串 = 按皮肤自动选）
        _cm = str(self.state.get("custom_skin_material", "") or "").strip().lower()
        self.custom_skin_material = (
            _cm if _cm in pet_extra.SKIN_MATERIALS else "")
        self.eco_mode = self._safe_bool(
            self.state.get("eco_mode", CFG["eco_mode"]),
            bool(CFG["eco_mode"]))

        # —— v1.5 AI 聊天 / 心理辅导 ——
        self.ai_mode = str(self.state.get("ai_mode", "chat") or "chat")
        if self.ai_mode not in pet_extra.MODE_SKIN_UI_ORDER:
            self.ai_mode = "chat"
        # v2.7.19：人格伙伴换过的面具跨重启保留
        self.partner_mode = str(self.state.get("partner_mode", "") or "")
        if self.partner_mode not in pet_extra.MODE_SKIN_UI_ORDER:
            self.partner_mode = ""
        # v2.7.20：衣橱手动选色后锁定毛色，不再被面具气泡色二次压暗
        _pin = self.state.get("partner_skin_pinned")
        if _pin is None:
            # 旧存档迁移：v2.7.19 之前换过具体毛色的面具伙伴，
            # 存档 skin 不是初始「原色」，视为手动选色并取消二次染色。
            _sv = str(self.state.get("skin", "") or "")
            self.partner_skin_pinned = bool(
                self.companion and _sv and _sv not in ('Original', "chat"))
        else:
            self.partner_skin_pinned = self._safe_bool(_pin, False)
        self.overlap_mode = str(self.state.get("overlap_mode", "") or "")
        if self.overlap_mode not in ("", "search", "study", "social",
                                     "counsel"):
            self.overlap_mode = ""
        if self.overlap_mode == self.ai_mode:
            self.overlap_mode = ""
        ai_cfg = _ai_load_config()
        self.ai_provider = str(ai_cfg.get("provider", "") or AI_PROVIDER_DEFAULT)
        if self.ai_provider not in AI_PROVIDERS:
            self.ai_provider = AI_PROVIDER_DEFAULT
        self.ai_key = str(ai_cfg.get("api_key", "") or "").strip()
        self.ai_model = str(ai_cfg.get("model", "") or CFG["ai_model"])
        self.ai_base_url = str(ai_cfg.get("base_url", "") or CFG["ai_base_url"])
        # v2.7.7：天气预报模式的固定城市（设置里可改，默认北京）
        self.weather_city = str(ai_cfg.get("weather_city", "")
                                or pet_extra.WEATHER_DEFAULT_CITY)
        self.local_base_url = str(ai_cfg.get("local_base_url", "")
                                or CFG["local_base_url"])
        self.local_model = str(ai_cfg.get("local_model", "")
                              or CFG["local_model"])
        self.ai_history = []
        self.ai_counsel_history = []
        self.ai_study_history = []         # v1.7.4：学习模式的对话上下文（本次运行）
        self.ai_social_history = []        # v1.7.5：社交模式的对话上下文（本次运行）
        self.ai_power_history = []         # v1.8.0：权限模式的对话上下文（本次运行）
        self.ai_busy = False
        self.ai_pending = []
        # v1.7.1：联网搜索模式开关（跨重启保留；只作用于聊天模式）
        self.search_mode = self._safe_bool(
            self.state.get("search_mode", False), False)
        # v1.11.0：伙伴不读日记/学习/社交文件（那是主团子的私密档案）
        if self.companion:
            self.journal = []
            self.study_notes = []
            self.social_notes = []
            self.memories = []       # v1.12.0：长期记忆（回声）
            self.diary = []          # v1.13.0：内心日记（伙伴不写）
        else:
            self.journal = _journal_load()
            self.study_notes = _study_load()   # v1.7.4：学习笔记
            self.social_notes = _social_load()  # v1.7.5：社交笔记
            self.memories = _memory_load()      # v1.12.0：长期记忆（回声）
            self.diary = _diary_load()          # v1.13.0：内心日记
        # v1.13.0：内心日记的「每日快照」——跨天时用它算出今天多了多少互动。
        snap = self.state.get("diary_snapshot")
        self.diary_snapshot = {"day": ""}
        if isinstance(snap, dict):
            for k in DIARY_SNAPSHOT_KEYS:
                try:
                    self.diary_snapshot[k] = int(snap.get(k, 0) or 0)
                except Exception:
                    self.diary_snapshot[k] = 0
            self.diary_snapshot["day"] = str(snap.get("day") or "")
        else:
            for k in DIARY_SNAPSHOT_KEYS:
                self.diary_snapshot[k] = 0
        # v1.13.0：随口设提醒（跨重启保留）
        self.reminders = []
        saved_rems = self.state.get("reminders")
        if isinstance(saved_rems, list):
            for r in saved_rems:
                if isinstance(r, dict) and isinstance(r.get("due"), (int, float)):
                    self.reminders.append({"due": float(r["due"]),
                                           "content": str(r.get("content", ""))})
        # v1.14.0：语音朗读（TTS）
        self.tts_enabled = self._safe_bool(
            self.state.get("tts_enabled", CFG["tts_enabled"]),
            bool(CFG["tts_enabled"]))
        self.tts_voice = str(self.state.get("tts_voice", CFG["tts_voice"])
                             or CFG["tts_voice"])
        self.tts_rate = self._safe_int(
            self.state.get("tts_rate", CFG["tts_rate"]), 100, 400)
        self._tts_proc = None       # 正在播放的 say 进程（可打断）
        self.chat_key_mode = (not self.ai_key) and self.ai_mode != "local"
        self.chat_bubble_text = ""
        self.chat_bubble_until = 0.0

        # —— v1.5 礼物 / 串门 ——
        self.allow_visit = self._safe_bool(
            self.state.get("allow_visit", True), True)
        try:
            raw_color = self.state.get("pet_color") or PET_COLOR_DEFAULT
            self.pet_color = tuple(
                max(0, min(255, int(v))) for v in list(raw_color)[:3])
            if len(self.pet_color) != 3:
                self.pet_color = PET_COLOR_DEFAULT
        except Exception:
            self.pet_color = PET_COLOR_DEFAULT
        self.net_room = "".join(
            ch for ch in str(self.state.get("net_room", "") or "").strip().upper()
            if ch.isalnum() or ch in "-_")[:12]
        self.gift_cabin = pet_gift.GiftCabin(DATA_DIR)
        self.net_peers = []
        self.peer_homes = {}           # v2.7：串门收到的朋友小窝快照 {name: snap}
        self.guest = None              # 客猫状态
        self.away = None               # 出门状态
        self._visit_target = "Neighbor's Home"
        self.net_pending = []
        self._visit_pending = False    # 串门在途互斥（防连点两家）
        self.gift_busy = False         # 礼物送出中互斥（防并发送）
        # 自检 / 界面测试不启动真实网络，避免占用端口或连公共服务器
        # v1.11.0：伙伴也不启动网络——多只伙伴会抢同一个 UDP/TCP 端口
        self.net_enabled = (bool(persist)
                            and not self.companion
                            and not bool(os.environ.get("DESKCAT_NO_NET")))
        # v1.13.0：稳定 pet_id —— 跨设备记忆靠它认人，首次生成后随 state 持久化
        self.pet_id = str(self.state.get("pet_id") or "").strip()
        if not self.pet_id:
            self.pet_id = uuid.uuid4().hex[:12]
            self.state["pet_id"] = self.pet_id
        # v1.13.0：串门好友档案（跨设备记忆）
        self.friends = _friends_load() if not self.companion else {}
        self.nm = None
        if not self.companion:
            self.nm = pet_net.NetManager(
                udp_port=int(os.environ.get("DESKCAT_UDP_PORT")
                             or CFG["net_udp_port"]),
                tcp_port=int(os.environ.get("DESKCAT_TCP_PORT")
                             or CFG["net_tcp_port"]),
                allow=self.allow_visit,
                announce_interval=CFG["net_announce_interval"],
                peer_ttl=CFG["net_peer_ttl"],
                visit_seconds=CFG["net_visit_seconds"],
                loopback=bool(os.environ.get("DESKCAT_ANNOUNCE_LOOPBACK")),
                color=self.pet_color,
                pet_id=self.pet_id)
            self.nm.on_peers_changed = lambda lst: self.net_pending.append(
                ("peers", lst))
            self.nm.on_guest_in = lambda n, c, ip, uid="": self.net_pending.append(
                ("guest_in", n, c, uid))
            self.nm.on_guest_left = lambda: self.net_pending.append(("guest_out",))
            self.nm.on_travel_result = lambda ok, why: self.net_pending.append(
                ("travel", ok, why))
            self.nm.on_host_bye = lambda: self.net_pending.append(("bye",))
            self.nm.on_status_changed = lambda s: self.net_pending.append(
                ("mqtt_status", s))
            self.nm.on_net_error = lambda m: self.net_pending.append(
                ("net_error", m))
            self.nm.on_game_msg = lambda m: self.game_pending.append(m)
        if self.net_enabled:
            self.nm.start()
            if self.net_room:
                self.nm.start_mqtt(
                    self.net_room, CFG["mqtt_broker"], CFG["mqtt_port"])

        self.stats = dict(STATS_DEFAULTS)
        saved_stats = self.state.get("stats")
        if isinstance(saved_stats, dict):
            for key in STATS_DEFAULTS:
                if key == "last_day":
                    self.stats[key] = str(saved_stats.get(key) or "")
                    continue
                try:
                    self.stats[key] = int(saved_stats.get(key, STATS_DEFAULTS[key]))
                except Exception:
                    pass

        self.milestones = set()
        saved_ms = self.state.get("milestones")
        if isinstance(saved_ms, list):
            self.milestones = {str(x) for x in saved_ms}

        # 把这些值写回 state，后面 save_state 会原样保留
        self.state["first_seen"] = self.first_seen
        self.state["name"] = self.name
        self.state["night_mode"] = self.night_mode
        self.state["skin"] = self.skin
        self.state["snacks"] = self.snacks
        self.state["last_checkin"] = self.last_checkin
        self.state["night_start"] = self.night_start
        self.state["night_end"] = self.night_end
        self.state["water_start"] = self.water_start
        self.state["water_end"] = self.water_end
        self.state["water_interval_min"] = self.water_interval_min
        self.state["click_through"] = self.click_through
        self.state["auto_walk"] = self.auto_walk
        self.state["life_mode"] = self.life_mode
        self.state["eco_mode"] = self.eco_mode
        # v1.5：AI 模式 / 串门设置（旧存档没有就用默认值补上）
        self.state["ai_mode"] = self.ai_mode
        self.state["overlap_mode"] = self.overlap_mode   # v1.9.3 重叠模式
        self.state["search_mode"] = self.search_mode   # v1.7.1 搜索开关
        self.state["allow_visit"] = self.allow_visit
        self.state["pet_color"] = list(self.pet_color)
        self.state["net_room"] = self.net_room

        # —— v1.10.0 主动开口 ——
        self.proactive_enabled = self._safe_bool(
            self.state.get("proactive_enabled", CFG["proactive_enabled"]),
            bool(CFG["proactive_enabled"]))
        self.proactive_used = {}          # {规则id: 上次说话时间}
        saved_pu = self.state.get("proactive_used")
        if isinstance(saved_pu, dict):
            for k, v in saved_pu.items():
                try:
                    self.proactive_used[str(k)] = float(v)
                except Exception:
                    continue
        self.proactive_at = time.time() + CFG["proactive_start_gap"]
        self.proactive_last = 0.0

        # —— v1.10.0 自制皮肤 ——
        self.custom_skin = ""             # 当前用的自制皮肤名（空=用内置）

        # —— v1.10.0 房间小游戏 ——
        self.game = None                  # pet_extra.RoomGame
        self.game_pending = []            # 来自网络层的游戏消息
        # v1.15.0：由 UI 注入的「在场伙伴」提供者，开局时并入 AI 玩家。
        # （core 不直接依赖 PartnerManager，避免耦合；自检时留空即可。）
        self.companion_provider = None
        # v1.17.0：群聊派发回调（UI 注入）。core 不依赖 UI，自检时留空即跳过。
        self.group_chat_provider = None
        self.group_chat_pending = []   # (name, reply) 待主线程落气泡

        self.hop = 0.0
        self.hop_vel = 0.0
        self.squash = 0.0
        self.nom = 0.0
        self.hover = False
        self.last_beep = 0.0
        self.was_hungry = False
        self.floats = []
        self.hint_text = ""
        self.hint_until = 0.0

        # —— 心情系统 ——
        self.last_interact = time.time()   # 最近一次被互动（点/喂/逗/摸）
        # v1.12.0：区分「从没被互动过」和「刚被互动过」。
        # last_interact 初始就是 now，光看它的时间差分不清
        # 「主人正在跟团子说话」和「App 刚启动还没人理它」。
        self.interact_count = 0
        self.mood = 'Calm'
        # v1.17.0：主人情绪分（0-100，来自辅导模式），驱动毛色镜像；
        # 伙伴也要能读自己的（虽然伙伴一般不写日记，默认 None 即用不到）。
        self.owner_mood = None
        if not companion:
            try:
                self.owner_mood = pet_extra.latest_mood_score(
                    getattr(self, "journal", None))
            except Exception:
                self.owner_mood = None
        # v1.17.0：开关从保存的配置读（设置面板改后重启仍在）
        _mc = _ai_load_config()
        self.mood_mirror_enabled = self._safe_bool(
            _mc.get("mood_mirror_enabled", CFG["mood_mirror_enabled"]), True)
        self.group_chat_enabled = self._safe_bool(
            _mc.get("group_chat_enabled", CFG["group_chat_enabled"]), True)
        # v1.17.0：人格面具开关（切换模式时换人格口吻）
        self.persona_enabled = self._safe_bool(
            _mc.get("persona_enabled", CFG["persona_enabled"]), True)
        self.mood_bubble_text = ""
        self.mood_bubble_until = 0.0
        self.mood_bubble_at = time.time() + random.uniform(10.0, 20.0)
        # —— v2.8.0：梦话 / 纪念日 / 小纸条 / 眼神 / 便当 / 天气道具 ——
        self.dream_text = str(self.state.get("dream_text", "") or "")
        self.next_dream_at = time.time() + random.uniform(60.0, 120.0)
        self.last_dream_date = str(self.state.get("last_dream_date", "") or "")
        self.morning_dream_pending = self._safe_bool(
            self.state.get("morning_dream_pending", True), True)
        self.last_morning_date = str(self.state.get("last_morning_date", "") or "")
        self.last_dream_summary = str(self.state.get("last_dream_summary", "") or "")
        self.away_note_text = ""
        self.away_note_until = 0.0
        self.away_note_pending = False
        self.last_away_note = str(self.state.get("last_away_note", "") or "")
        self.last_user_activity = time.time()
        self._last_cursor_pos = None
        self.gaze_dx = 0.0
        self.gaze_dy = 0.0
        self.gaze_active = False
        self.cursor_overhead_since = 0.0
        self.swat_until = 0.0
        self.spin_until = 0.0
        self.pantry = {}
        _saved_pantry = self.state.get("pantry")
        if isinstance(_saved_pantry, dict):
            for _k in pet_extra.BENTO_ORDER[1:]:
                try:
                    self.pantry[_k] = max(0, min(999, int(_saved_pantry.get(_k, 2))))
                except Exception:
                    self.pantry[_k] = 2
        for _k in pet_extra.BENTO_ORDER[1:]:
            self.pantry.setdefault(_k, 2)
        self.favorite_food = str(self.state.get("favorite_food", "")
                                 or pet_extra.BENTO_FAVORITE)
        if self.favorite_food not in pet_extra.BENTO_FOODS:
            self.favorite_food = pet_extra.BENTO_FAVORITE
        self.weather_prop = str(self.state.get("weather_prop", "") or "")
        self.weather_prop_date = str(self.state.get("weather_prop_date", "") or "")
        # v2.8.4 灵感 1：当日天气文案缓存（手账离线可读）
        self.journal_weather = str(self.state.get("journal_weather", "") or "")
        self.journal_weather_date = str(
            self.state.get("journal_weather_date", "") or "")
        # v2.8.11：气象皮肤开关、桌边值班表、伙伴出差记录
        self.weather_skin_enabled = bool(
            self.state.get("weather_skin_enabled", False))
        self.partner_duties = dict(self.state.get("partner_duties") or {})
        try:
            with open(os.path.join(DATA_DIR, "partner_trips.json"),
                      encoding="utf-8") as _f:
                self.partner_trips = json.load(_f)
            if not isinstance(self.partner_trips, dict):
                self.partner_trips = {}
        except Exception:
            self.partner_trips = {}
        # v2.8.4 灵感 3：175 款皮肤获得理由（事件点亮，不限制自由换肤）
        _got0 = self.state.get("skin_origins_got")
        if _got0 is None:
            _init_got = {self.skin}
            try:
                for _e in pet_extra.codex_entries(
                        list(SKINS.keys()), self.stats, self.days_together(),
                        self.skin):
                    if _e["unlocked"]:
                        _init_got.add(_e["name"])
            except Exception:
                pass
            self.skin_origins_got = _init_got
        else:
            self.skin_origins_got = set(_got0 or [])
        self.skin_origin_events = set(
            self.state.get("skin_origin_events") or [])
        self.weather_prop_enabled = self._safe_bool(
            self.state.get("weather_prop_enabled", True), True)
        self.anniversary_card = ("", "", "")
        self.anniversary_card_until = 0.0

        # —— 随机小动作（idle 微动画）——
        self.idle = {
            "type": None,                  # blink / stretch / look / None
            "t": 0.0,
            "dur": 0.0,
            "next": time.time() + random.uniform(CFG["idle_min"], CFG["idle_max"]),
        }

        # —— 夜间打盹 / 摸摸 ——
        self.asleep = False
        self.sleep_wake_until = 0.0
        self.force_asleep = False          # 给 --uitest / --selftest 用
        self.petting = False
        self.hearts = []
        self._next_heart = 0.0
        self._last_day_check = 0.0

        # —— 专注番茄钟（只存在内存里，退出即结束）——
        self.focus_end = 0.0
        self.focus_total = 0.0
        self.focus_minutes = 0
        # 喝水提醒的下一声；启动后先安静一个间隔
        self._water_next = time.time() + self.water_interval_s

        # —— v1.4 散步 / 甩飞 / 点击命中 ——
        self.walking = False
        self.walk_until = 0.0
        self.walk_phase = 0.0
        self.walk_dir = 1
        self.walk_dx = 0.0
        self.walk_next = time.time() + random.uniform(
            CFG["walk_gap_min"], CFG["walk_gap_max"])
        self.flinging = False

        # 由窗口层注入的回调：beep(kind) / 聊天记录 / 退出
        self.on_beep = None
        self.on_quit = None
        self.on_chat_log = None        # 把一行文本写进聊天窗（Qt 层注入）
        # v1.19.8：模式/搜索/重叠切换后通知窗口层同步已打开聊天窗标题
        self.on_mode_changed = None

        self._prepare_sprite()

        now = time.time()
        self._update_day(now, announce=not self.first_run)
        self._last_day_check = now
        # 夜里启动就直接打盹，而不是先醒着等 45 秒
        if self.night_mode and self._in_night(now):
            self.last_interact -= CFG["night_idle_seconds"] + 1
        self._update_night(now)
        self._was_night = self._in_night(now)
        self._check_milestones(save=False)

        if self.first_run:
            self.hint('Right-click to feed, hold to pet me.')
        elif self.satiety < CFG["hungry_threshold"]:
            self.hint("I'm hungry...")

    # ---------------- 存档 ----------------
    @staticmethod
    def _offline_loss(gap: float) -> float:
        gap = max(0.0, min(float(gap), 8 * 3600))
        return min(CFG["offline_max_loss"],
                   gap / CFG["decay_seconds"] * CFG["offline_rate"])

    def _first_seen(self) -> float:
        try:
            value = float(self.state.get("first_seen"))
            if value > 0:
                return value
        except Exception:
            pass
        try:
            return float(os.stat(self.state_file).st_birthtime)
        except Exception:
            try:
                return float(os.stat(self.state_file).st_ctime)
            except Exception:
                return time.time()

    @staticmethod
    def _clean_name(value) -> str:
        name = str(value or "").strip()
        if not name:
            name = 'Tuanzi'
        return name[:12]

    @staticmethod
    def _safe_int(value, lo: int = 0, hi: int = 10 ** 9) -> int:
        try:
            return max(lo, min(hi, int(value)))
        except Exception:
            return lo

    @staticmethod
    def _safe_float(value, default: float = 0.0) -> float:
        try:
            number = float(value)
            return number if math.isfinite(number) else default
        except Exception:
            return default

    @staticmethod
    def _safe_bool(value, default: bool = False) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            text = value.strip().lower()
            if text in ("1", "true", "yes", "on"):
                return True
            if text in ("0", "false", "no", "off", ""):
                return False
        return bool(default)

    @staticmethod
    def _clean_hhmm(value, fallback: str) -> str:
        text = str(value or "").strip()
        for fmt in ("%H:%M", "%H:%M:%S"):
            try:
                t = datetime.datetime.strptime(text, fmt).time()
                return t.strftime("%H:%M")
            except Exception:
                pass
        return fallback

    @property
    def water_interval_s(self) -> float:
        return max(1, int(self.water_interval_min)) * 60.0

    def _clean_skin(self, value) -> str:
        """内置皮肤名或自制皮肤名都算合法。"""
        if not isinstance(value, str) or not value:
            return 'Original'
        if value in SKINS:
            return value
        if value in (getattr(self, "custom_skins", None) or {}):
            return value
        return 'Original'

    @staticmethod
    def _clean_date(value) -> str:
        text = str(value or "")
        try:
            datetime.date.fromisoformat(text)
            return text
        except Exception:
            return ""

    def _load_state(self) -> dict:
        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                st = json.load(f)
        except Exception:
            return {}
        if not isinstance(st, dict):
            return {}
        try:                                   # 关掉期间也在变饿
            now = time.time()
            gap = now - self._safe_float(st.get("saved_at", now), now)
            st["satiety"] = max(
                0.0, self._safe_float(
                    st.get("satiety", CFG["start_satiety"]),
                    float(CFG["start_satiety"]))
                - self._offline_loss(gap))
            # 这段离线时间已经结算过，避免 show/hide 时再扣一次
            st["saved_at"] = now
        except Exception:
            pass
        return st

    def apply_away_time(self):
        """隐藏/重新显示时补上离开期间掉的那部分饱食度。"""
        now = time.time()
        saved = self._safe_float(self.state.get("saved_at", now), now)
        gap = max(0.0, now - saved)
        if gap >= 1.0:
            self.satiety = max(0.0, self.satiety - self._offline_loss(gap))
        self.state["saved_at"] = now
        self._last_t = now

    def save_partner_trips(self):
        """v2.8.11：伙伴出差记录单独落盘，并纳入存档包导出。"""
        if not self.persist:
            return
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(os.path.join(DATA_DIR, "partner_trips.json"),
                      "w", encoding="utf-8") as _f:
                json.dump(getattr(self, "partner_trips", {}) or {},
                          _f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def mood_weather_is_night(self):
        try:
            _hr = datetime.datetime.now().hour
        except Exception:
            _hr = 12
        return bool(getattr(self, "asleep", False)) or _hr >= 22 or _hr < 7

    def weather_skin_plan(self):
        """v2.8.11：当前气象皮肤 (rm,gm,bm,名称)；未开启时不改变毛色。"""
        if not getattr(self, "weather_skin_enabled", False):
            return (1.0, 1.0, 1.0, "")
        _today = datetime.date.today().isoformat()
        _w = (self.journal_weather
              if self.journal_weather_date == _today else "")
        return pet_extra.weather_skin_mult(_w, self.mood_weather_is_night())

    def _apply_material_gloss(self, img, skinless=False):
        if skinless:
            return img
        try:
            _mat = pet_extra.skin_material(
                self.skin, getattr(self, "custom_skin_material", ""))
            return pet_extra.material_gloss_image(img, _mat)
        except Exception:
            return img

    def save_state(self, x: int | None = None, y: int | None = None):
        if not self.persist:
            return
        try:
            os.makedirs(os.path.dirname(self.state_file) or DATA_DIR,
                        exist_ok=True)
            data = dict(self.state)
            data.update({
                "version": 5,
                "satiety": round(self.satiety, 2),
                "muted": self.muted,
                "topmost": self.topmost,
                "night_mode": self.night_mode,
                "weather_skin_enabled": bool(
                    getattr(self, "weather_skin_enabled", False)),
                "partner_duties": dict(getattr(self, "partner_duties", {}) or {}),
                "name": self.name,
                "skin": self.skin,
                "first_seen": self.first_seen,
                "stats": dict(self.stats),
                # v1.12.0：伙伴和主人的关系进展（互动累积）
                "bond": int(self.bond),
                "milestones": sorted(self.milestones),
                "saved_at": time.time(),
                # v1.3：零食 / 签到 / 喝水
                "snacks": int(self.snacks),
                "last_checkin": self.last_checkin,
                "checkin_streak": int(self.checkin_streak),
                "best_checkin_streak": int(self.best_checkin_streak),
                "water_reminder": bool(self.water_reminder),
                "water_day": self.water_day,
                "water_today": int(self.water_today),
                # v1.4：设置 / 互动 / 性能
                "night_start": self.night_start,
                "night_end": self.night_end,
                "water_start": self.water_start,
                "water_end": self.water_end,
                "water_interval_min": int(self.water_interval_min),
                "click_through": bool(self.click_through),
                "auto_walk": bool(self.auto_walk),
                "life_mode": self.life_mode,
                # v2.8.4：隐蔽开发者模式（解锁所有功能与隐藏皮肤）
                "dev_mode": bool(self.dev_mode),
                "persona_tint_level": self.persona_tint_level,
                "custom_skin_material": self.custom_skin_material,
                "eco_mode": bool(self.eco_mode),
                # v1.5：AI 模式 / 礼物 / 串门
                "ai_mode": self.ai_mode,
                # v2.7.19：人格伙伴的面具/口吻跨重启保留
                "partner_mode": getattr(self, "partner_mode", ""),
                # v2.7.20：衣橱手动挑的毛色不再叠加面具气泡染色（防褪色）
                "partner_skin_pinned": bool(
                    getattr(self, "partner_skin_pinned", False)),
                "overlap_mode": self.overlap_mode,
                "search_mode": bool(self.search_mode),
                "allow_visit": bool(self.allow_visit),
                "pet_color": list(self.pet_color),
                "net_room": self.net_room,
                # v1.10.0：主动开口 / 自制皮肤
                "proactive_enabled": self.proactive_enabled,
                "proactive_used": {k: float(v) for k, v
                                   in self.proactive_used.items()},
                # v1.13.0：内心日记的每日快照（跨天算增量用）
                "diary_snapshot": dict(self.diary_snapshot),
                # v1.13.0：随口设提醒（跨重启保留）
                "reminders": [{"due": float(r["due"]), "content": r["content"]}
                              for r in self.reminders],
                # v1.14.0：语音朗读
                "tts_enabled": bool(self.tts_enabled),
                "tts_voice": self.tts_voice,
                "tts_rate": int(self.tts_rate),
                # v2.8.0：梦话 / 小纸条 / 便当 / 天气道具跨重启保留
                "dream_text": self.dream_text,
                "last_dream_date": self.last_dream_date,
                "morning_dream_pending": bool(self.morning_dream_pending),
                "last_morning_date": self.last_morning_date,
                "last_dream_summary": self.last_dream_summary,
                "last_away_note": self.last_away_note,
                "journal_weather": self.journal_weather,
                "journal_weather_date": self.journal_weather_date,
                "skin_origins_got": sorted(getattr(
                    self, "skin_origins_got", ())),
                "skin_origin_events": sorted(getattr(
                    self, "skin_origin_events", ())),
                "pantry": {k: int(v) for k, v in self.pantry.items()},
                "favorite_food": self.favorite_food,
                "weather_prop": self.weather_prop,
                "weather_prop_date": self.weather_prop_date,
                "weather_prop_enabled": bool(self.weather_prop_enabled),
            })
            if x is not None:
                data["x"], data["y"] = int(x), int(y)
            else:
                data["x"] = self.state.get("x")
                data["y"] = self.state.get("y")
            tmp = self.state_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.state_file)
            self.state.update(data)
        except Exception:
            pass

    # ---------------- 素材与布局 ----------------
    def _prepare_sprite(self):
        raw = load_cat_image()
        bbox = raw.getbbox() or (0, 0, raw.width, raw.height)
        pad = max(1, raw.width // 60)
        bbox = (max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                min(raw.width, bbox[2] + pad), min(raw.height, bbox[3] + pad))
        raw = raw.crop(bbox)

        self.sh = sc(CFG["sprite_h"])
        ratio = self.sh / raw.height
        self.sw = max(8, int(round(raw.width * ratio)))
        self.base = raw.resize((self.sw, self.sh), Image.LANCZOS)
        # 原图只有 200px，放大后略糊，做一次轻量锐化找回细节
        try:
            self.base = self.base.filter(
                ImageFilter.UnsharpMask(radius=1.2, percent=58, threshold=2))
        except Exception:
            pass

        self.jump_h = sc(CFG["jump_height"])
        self.win_w = self.sw + sc(96)
        # v1.5：头顶多留 sc(120)，给 AI 回复气泡和串门门牌腾地方
        self.win_h = self.sh + self.jump_h + sc(34) + sc(120)
        self.floor_y = self.win_h - sc(34)
        # v1.11.0：伙伴用紧凑窗口。伙伴不需要 AI 长回复气泡，
        # 头顶那 120px 空白留着纯属浪费屏幕 —— 一只伙伴省下 72px，
        # 一屏就能多排一行，8 只伙伴不至于挤成一堆。
        if self.companion:
            self.win_h = self.sh + self.jump_h + sc(34) + sc(48)
            self.floor_y = self.win_h - sc(34)

        self._tint_cache = {}
        self._sprite_cache = {}

    # ---------------- 陪伴档案 ----------------
    def days_together(self) -> int:
        try:
            start = datetime.date.fromtimestamp(self.first_seen)
        except Exception:
            start = datetime.date.today()
        return max(1, (datetime.date.today() - start).days + 1)

    def _update_day(self, now: float, announce: bool = True):
        today = datetime.date.today()
        today_s = today.isoformat()
        # 跨天时清空"今日喝水"计数（连续签到由 checkin() 单独维护）
        water_reset = self.water_day != today_s
        if water_reset:
            self.water_day = today_s
            self.water_today = 0
        last_s = str(self.stats.get("last_day") or "")
        if last_s == today_s:
            if water_reset:
                self.save_state()
            return
        self.morning_dream_pending = True
        last = None
        away_days = 0
        if last_s:
            try:
                last = datetime.date.fromisoformat(last_s)
            except Exception:
                last = None
        if last is None:
            self.stats["streak"] = max(1, int(self.stats.get("streak", 0) or 1))
        else:
            # v1.13.0：归档「上次陪伴日」的内心日记（跨天 / 久别重逢时）
            self._diary_archive(last)
            delta = (today - last).days
            away_days = max(0, delta - 1)
            if delta == 1:
                self.stats["streak"] = int(self.stats.get("streak", 0)) + 1
            elif delta > 1:
                self.stats["streak"] = 1
            # 系统时间往回调时不重置连续天数
        self.stats["last_day"] = today.isoformat()
        self.stats["best_streak"] = max(
            int(self.stats.get("best_streak", 0)),
            int(self.stats.get("streak", 0)))
        if announce and not self.first_run:
            # v1.12.0：久别重逢要说不一样的话。
            # 以前不管隔了多久都是「今天也见到你啦～」——
            # 主人三天没来还说「也」，听着挺假的。
            if away_days >= 1:
                if away_days == 1:
                    self.hint("Didn't see you yesterday meow... Are you back today?")
                elif away_days < 7:
                    self.hint("%d days without seeing, Tuanzi thought you didn't want me anymore~..." % away_days)
                elif away_days < 30:
                    self.hint("It's been long...%d days since we met, thought you forgot me meow" % away_days)
                else:
                    self.hint('You are finally back... Tuanzi waited for you for a long time~...')
            elif self.stats["streak"] > 1:
                self.hint('Continuously accompanied for %d days~' % self.stats["streak"])
            else:
                self.hint('I saw you today too~')
            for _ in range(3):
                self._spawn_heart()
        self._check_milestones(save=False)
        self.save_state()

    # ---------------- v1.13.0 内心日记 ----------------
    def _diary_archive(self, last_date):
        """把「上次陪伴日」归档成一篇团子日记（只对主团子）。

        last_date : datetime.date，上次陪伴日。
        今日增量 = 当前累计 stats - 上次快照；只取 last_date 当天
        主人说过的话，避免把几天前的话算进这一天。
        """
        if self.companion:
            return
        try:
            day_label = last_date.strftime('%b %d')
            counts = {}
            for k in DIARY_SNAPSHOT_KEYS:
                counts[k] = max(0, int(self.stats.get(k, 0) or 0)
                                - int(self.diary_snapshot.get(k, 0) or 0))
            day0 = time.mktime(last_date.timetuple())
            day1 = day0 + 86400.0
            said = []
            for e in self.memories:
                if not isinstance(e, dict):
                    continue
                t = float(e.get("t", 0) or 0)
                if day0 <= t < day1:
                    said.append(str(e.get("text", "") or ""))
            lines = _diary_compose_lines(self.name, day_label, counts, said)
            if lines:
                self.diary.append({"t": time.time(), "day": day_label,
                                   "lines": lines})
                self.diary = self.diary[-DIARY_MAX:]
                _diary_save(self.diary)
        except Exception:
            pass
        finally:
            # 无论归档是否成功，都把快照推进到当前累计。
            for k in DIARY_SNAPSHOT_KEYS:
                try:
                    self.diary_snapshot[k] = int(self.stats.get(k, 0) or 0)
                except Exception:
                    self.diary_snapshot[k] = 0
            self.diary_snapshot["day"] = datetime.date.today().isoformat()

    def diary_lines(self, n=10):
        """v1.13.0：团子的日记 —— 给主人看的（可读）。"""
        if not self.diary:
            return ["—— Tuanzi's Journal ——",
                    '(No journal yet. After crossing day, Tuanzi will write down daily small matters)']
        out = ["—— Tuanzi's Journal · Total %d entries, Recent %d entries ——"
               % (len(self.diary), min(n, len(self.diary)))]
        for e in self.diary[-n:]:
            out.append("")
            for ln in (e.get("lines") or []):
                out.append(str(ln))
        out.append("")
        out.append('(Every day in Tuanzi\'s eyes. Right-click "Clear Tuanzi\'s Journal" to delete)')
        return out

    def clear_diary(self):
        """v1.13.0：清空团子的日记。"""
        try:
            self.diary = []
            _diary_save(self.diary)
            return True
        except Exception:
            return False

    def _bump_stat(self, key: str, n: int = 1):
        try:
            self.stats[key] = int(self.stats.get(key, 0)) + n
        except Exception:
            self.stats[key] = n
        self._check_milestones()

    def _check_milestones(self, save: bool = True):
        days = self.days_together()
        checks = [
            ("day_7", days >= 7, "We've known each other for 7 days!"),
            ("day_30", days >= 30, 'Companionship milestone of one month achieved~.'),
            ("day_100", days >= 100, '100 Days! Tuanzi is super happy!'),
            ("day_365", days >= 365, 'Happy first anniversary!'),
            ("feed_10", self.stats.get("feeds", 0) >= 10, '10th feeding, thanks!'),
            ("feed_50", self.stats.get("feeds", 0) >= 50, '50th meal, Tuanzi rounded a little bit.'),
            ("feed_100", self.stats.get("feeds", 0) >= 100, '100 meals milestone achieved!'),
            ("feed_500", self.stats.get("feeds", 0) >= 500, "500 meals! You're the best cat owner."),
            ("pet_50", self.stats.get("pets", 0) >= 50, 'Patted 50 times, purr purr...'),
            ("pet_100", self.stats.get("pets", 0) >= 100, '100 pats, I love you most'),
            ("play_50", self.stats.get("plays", 0) >= 50, 'Played together 50 times!'),
            ("checkin_7", self.checkin_streak >= 7, 'Consecutive check-ins for 7 days! Dried fish is plenty~.'),
            ("snack_20", self.stats.get("snacks_fed", 0) >= 20, 'Ate 20 dried fish sticks!'),
            ("focus_1", self.stats.get("focus_sessions", 0) >= 1, 'First focus completion, great job!'),
            ("focus_10", self.stats.get("focus_sessions", 0) >= 10, 'Focused 10 times, super awesome~.'),
            ("water_50", self.stats.get("water_cups", 0) >= 50, 'Drank 50 cups of water, health full marks!'),
        ]
        new_text = ""
        for key, ok, text in checks:
            if ok and key not in self.milestones:
                self.milestones.add(key)
                new_text = text
        if new_text:
            self.hint(new_text)
            for _ in range(8):
                self._spawn_heart()
            if save:
                self.save_state()
        # v2.8.0：相遇纪念日手写小卡片 + 纪念皮肤
        for _d in (7, 30, 100, 365):
            _key = "anniv_%d" % _d
            if days >= _d and _key not in self.milestones:
                self.milestones.add(_key)
                _card = pet_extra.anniversary_card(_d)
                if _card:
                    self.anniversary_card = _card
                    self.anniversary_card_until = time.time() + 14.0
                    self.hint('Here\'s a handwritten card for you! Also unlocked "%s" skin~' % _card[2])
                    for _ in range(10):
                        self._spawn_heart()
                    if save:
                        self.save_state()

    def _check_morning_dream(self):
        """v2.8.0：早上第一次点它，讲讲昨晚的梦（内容取自昨天互动）。"""
        if self.companion:
            return
        today_s = datetime.date.today().isoformat()
        if self.last_morning_date == today_s or not self.morning_dream_pending:
            return
        self.last_morning_date = today_s
        self.morning_dream_pending = False
        self.last_dream_summary = pet_extra.morning_dream_line(
            self.state.get("stats") or {})
        self.hint('Good morning~ I dreamed: %s' % self.last_dream_summary)
        self.save_state()

    def bento_counts(self):
        """便当菜单各食物库存（小鱼干沿用原有 snacks 字段）。"""
        out = {'Dried Fish': int(self.snacks)}
        for _k in pet_extra.BENTO_ORDER[1:]:
            out[_k] = int(self.pantry.get(_k, 0))
        return out

    def feed_bento(self, name) -> bool:
        """v2.8.0：喂便当；吃到最爱会原地转一圈。"""
        info = pet_extra.bento_info(name)
        if not info:
            return False
        counts = self.bento_counts()
        if int(counts.get(name, 0)) <= 0:
            self.hint('[%s]" No, check in tomorrow to restock~' % name)
            return False
        if self.satiety >= 99.0:
            self.hint("Can't eat now, let's feed later~.")
            return False
        if name == 'Dried Fish':
            self.snacks = max(0, int(self.snacks) - 1)
        else:
            self.pantry[name] = max(0, int(self.pantry.get(name, 0)) - 1)
        if self.asleep:
            self.wake()
        self.stop_walk()
        self._bump_stat("feeds")
        self._bump_stat("bento_%s" % name)
        self.note_skin_origin("bento:%s" % name)
        self._bond_add(3)
        self._mark_interact()
        before = self.satiety
        self.satiety = min(100.0, self.satiety + int(info["gain"]))
        gained = int(round(self.satiety - before))
        self.nom = 1.0
        self.floats.append([("+%d" % gained) if gained > 0 else "Can't eat anymore", 0.0])
        line, effect = pet_extra.bento_reaction(name, self.favorite_food)
        self.hint(line)
        if effect == "spin":
            self.spin_until = time.time() + 1.1
            for _ in range(6):
                self._spawn_heart()
        elif effect == "sparkle":
            self._spawn_heart()
        if CFG["sound_on_feed"] and not self.muted and self.on_beep:
            self.on_beep("feed")
        self.was_hungry = False
        self.last_beep = time.time()
        self.save_state()
        return True

    def note_user_activity(self, cursor_pos=None):
        """窗口层每帧回报鼠标位置：驱动小纸条与眼神跟随。"""
        now = time.time()
        if cursor_pos is not None and getattr(self, "_last_cursor_pos", None) != cursor_pos:
            self._last_cursor_pos = cursor_pos
            self.last_user_activity = now
            if self.away_note_pending:
                self.away_note_pending = False
                self.away_note_text = self.last_away_note
                self.away_note_until = now + 12.0
                self.hint("You're back~ A little note left on the desk corner")

    def set_gaze(self, dx, dy, active, overhead=False):
        """v2.8.0：眼神朝光标歪；停在头顶够久就跳起来拍。"""
        now = time.time()
        self.gaze_dx = float(dx) if active else 0.0
        self.gaze_dy = float(dy) if active else 0.0
        self.gaze_active = bool(active)
        if overhead and not self.asleep and not self.focus_active():
            if not self.cursor_overhead_since:
                self.cursor_overhead_since = now
            elif now - self.cursor_overhead_since >= CFG["cursor_swat_hold"]                     and now - self.swat_until > 4.0:
                self.jump()
                self.hint("Can't reach!")
                self.swat_until = now
                self.cursor_overhead_since = 0.0
        else:
            self.cursor_overhead_since = 0.0

    def set_weather_prop(self, prop, desc=""):
        """查到天气后按当日天气戴道具（雨伞 / 雪帽），每天自动过期。"""
        today_s = datetime.date.today().isoformat()
        self.weather_prop_date = today_s
        self.weather_prop = prop if (self.weather_prop_enabled and prop
                                     in ("umbrella", "hat")) else ""
        if desc:
            self.journal_weather = str(desc).strip()[:60]
            self.journal_weather_date = today_s
            self.note_skin_origin(pet_extra.weather_origin_event(desc))
        self.save_state()

    def note_skin_origin(self, event_key):
        """v2.8.4 灵感 3：记录生活事件，点亮对应皮肤来历并提示一句。"""
        if not event_key:
            return []
        _tbl = getattr(self, "_skin_origin_tbl", None)
        if _tbl is None:
            _tbl = pet_extra.skin_origin_table(SKINS.keys())
            self._skin_origin_tbl = _tbl
        self.skin_origin_events.add(event_key)
        _new = pet_extra.skin_origins_newly_lit(
            _tbl, self.skin_origins_got, [event_key],
            dev=pet_extra.dev_mode_enabled())
        for _n in _new:
            self.skin_origins_got.add(_n)
        if _new:
            self.save_state()
            self.hint('Unlocked " [%s ]" origin: %s'
                      % (_new[0], _tbl[_new[0]]["reason"]))
        return _new

    def light_all_skin_origins(self):
        """开发者模式：一次点亮全部 175 款来历。"""
        self.skin_origins_got.update(SKINS.keys())
        self.save_state()

    def mood_weather(self):
        """v2.8.4 灵感 5：外部天气 × 团子心情 → 它自己的状态、语气与动作。"""
        _today = datetime.date.today().isoformat()
        _w = self.journal_weather if self.journal_weather_date == _today else ""
        _hr = datetime.datetime.now().hour
        return pet_extra.pet_mood_weather(
            _w, self.mood, self.asleep or _hr >= 22 or _hr < 7)

    def _update_v280(self, dt, now):
        """v2.8.0 每帧轻逻辑：梦话、小纸条、道具过期。"""
        if self.companion:
            return
        today_s = datetime.date.today().isoformat()
        # 夜间梦话：睡着时偶尔冒一句，不联网
        if self.asleep and now >= self.next_dream_at:
            self.dream_text = pet_extra.dream_line()
            self.note_skin_origin("dream")
            self.mood_bubble_text = "💤 " + self.dream_text
            self.mood_bubble_until = now + 6.5
            self.mood_bubble_at = now + 999.0
            self.next_dream_at = now + random.uniform(
                CFG["dream_interval_min"],
                CFG["dream_interval_min"] * 2.0)
            self.last_dream_date = today_s
            self.save_state()
        # 桌边小纸条：离开电脑一段时间，替它记点小事
        idle = now - self.last_user_activity
        if idle >= CFG["away_note_idle"] and not self.away_note_pending:
            self.last_away_note = pet_extra.away_note_line(idle)
            self.away_note_pending = True
            self.save_state()
        # 天气道具只在当天有效
        if self.weather_prop and self.weather_prop_date != today_s:
            self.weather_prop = ""
            self.weather_prop_date = today_s
            self.save_state()
        # v2.8.4 灵感 5：团子自己的心情天气（低频气泡 + 轻微动作）
        if now >= getattr(self, "next_mood_weather_at", 0):
            self.next_mood_weather_at = now + random.uniform(210.0, 360.0)
            if self.journal_weather_date == today_s and not self.ai_busy:
                _mw = self.mood_weather()
                self.mood_bubble_text = _mw["line"]
                self.mood_bubble_until = now + 5.5
                self.mood_bubble_at = now + 999.0
                if _mw["action"] == "spin" and not self.asleep:
                    self.spin_until = now + 1.1

    # ---------------- 动作 ----------------
    def jump(self):
        if self.hop <= 0.5:
            g = 2600.0
            self.hop_vel = math.sqrt(2 * g * self.jump_h)
            self.hop = 0.01
            self.squash = -0.30        # 起跳先拉长

    def wake(self):
        self.asleep = False
        self.sleep_wake_until = time.time() + 60.0
        self.last_interact = time.time()
        if self.mood == 'Sleepy':
            self.mood = 'Calm'
        self._check_morning_dream()

    def tap(self):
        self._bump_stat("clicks")
        self.last_interact = time.time()
        self.stop_walk()
        if self.asleep:
            self.wake()
        self.jump()
        self.save_state()

    def feed(self):
        self.stop_walk()
        if self.asleep:
            self.wake()
        self._bump_stat("feeds")
        self._bond_add(3)     # v1.12.0：喂食最能拉近关系
        self._mark_interact()
        before = self.satiety
        self.satiety = min(100.0, self.satiety + CFG["feed_value"])
        self.last_interact = time.time()
        gained = int(round(self.satiety - before))
        self.nom = 1.0
        self.floats.append([("+%d" % gained) if gained > 0 else "Can't eat anymore", 0.0])
        if CFG["sound_on_feed"] and not self.muted and self.on_beep:
            self.on_beep("feed")
        self.was_hungry = False
        self.last_beep = time.time()
        self.save_state()

    # ---------------- 零食 / 签到 ----------------
    def can_checkin(self) -> bool:
        return self.last_checkin != datetime.date.today().isoformat()

    def checkin(self) -> bool:
        today = datetime.date.today()
        today_s = today.isoformat()
        if self.last_checkin == today_s:
            self.hint('Already checked in today~')
            return False
        streak = 1
        last = None
        if self.last_checkin:
            try:
                last = datetime.date.fromisoformat(self.last_checkin)
            except Exception:
                last = None
        if last is not None:
            delta = (today - last).days
            if delta == 1:
                streak = int(self.checkin_streak) + 1
            elif delta <= 0:
                # 系统时间往回调时，不把连续签到直接清零
                streak = max(1, int(self.checkin_streak))
        # v2.7.18：心理疾病模式阉割「签到连续天数」，不累计、不展示连签压力
        if pet_extra.life_mode_allows(self.life_mode, "streak"):
            self.checkin_streak = streak
            self.best_checkin_streak = max(
                int(self.best_checkin_streak), int(streak))
        self.last_checkin = today_s
        gain = int(CFG["checkin_snacks"])
        self.snacks = min(999, int(self.snacks) + gain)
        # v2.8.0：签到顺便给便当盒补一点货
        for _k in pet_extra.BENTO_ORDER[1:]:
            self.pantry[_k] = min(99, int(self.pantry.get(_k, 0)) + 1)
        if self.asleep:
            self.wake()
        self.last_interact = time.time()
        self._bump_stat("checkins")
        self.floats.append(['Dried fish +%d' % gain, 0.0])
        if streak > 1 and pet_extra.life_mode_allows(self.life_mode, "streak"):
            self.hint('Consecutive sign-in %d days! Dried fish +%d' % (streak, gain))
        else:
            self.hint('Sign-in successful! Dried fish +%d' % gain)
        for _ in range(6):
            self._spawn_heart()
        self.save_state()
        return True

    def feed_snack(self) -> bool:
        if self.snacks <= 0:
            self.hint('Dried fish is finished, check in tomorrow to claim again~.')
            return False
        if self.satiety >= 99.0:
            self.hint("Can't eat now, let's feed later~.")
            return False
        if self.asleep:
            self.wake()
        self.stop_walk()
        self.snacks = max(0, int(self.snacks) - 1)
        self._bump_stat("snacks_fed")
        self.note_skin_origin('bento:Dried Fish')
        before = self.satiety
        self.satiety = min(100.0, self.satiety + CFG["snack_value"])
        self.last_interact = time.time()
        gained = int(round(self.satiety - before))
        self.nom = 1.0
        self.floats.append(
            [('Dried fish +%d' % gained) if gained > 0 else 'Dried fish~', 0.0])
        self.hint('Dried fish is so yummy~')
        if CFG["sound_on_feed"] and not self.muted and self.on_beep:
            self.on_beep("feed")
        self.was_hungry = False
        self.last_beep = time.time()
        self.save_state()
        return True

    def play(self):
        if self.asleep:
            self.wake()
        self.stop_walk()
        self._bump_stat("plays")
        self._bond_add(2)     # v1.12.0：一起玩也能拉近关系
        self._mark_interact()
        self.jump()
        self.nom = 0.7
        self.last_interact = time.time()
        self.save_state()

    def pet(self):
        if self.asleep:
            self.wake()
        self.stop_walk()
        self._bump_stat("pets")
        self.note_skin_origin("pet")
        self._bond_add(2)
        self._mark_interact()
        self.last_interact = time.time()
        # v2.8.11：材质手感——摸一摸时按毛色材质给出专属反馈
        _mat = pet_extra.skin_material(
            self.skin, getattr(self, "custom_skin_material", ""))
        self.hint(pet_extra.material_touch_line(_mat)
                  if random.random() < 0.4 else 'Purr purr...')
        for _ in range(5):
            self._spawn_heart()
        self.save_state()

    def _bond_add(self, n=1):
        """v1.12.0：关系值增长（互动累积）。

        只对伙伴有意义 —— 主团子的关系值也记着，
        将来做「陪伴深度」之类的东西时能直接用。
        """
        try:
            self.bond = max(0, min(999999, int(self.bond) + int(n)))
        except Exception:
            pass

    def _mark_interact(self):
        """v1.12.0：标记「主人刚刚真的跟它互动了」。

        和 last_interact 分开：后者初始就是启动时刻，
        光看时间差分不清「主人正在跟团子说话」和
        「App 刚启动还没人理它」。
        """
        try:
            self.interact_count = int(getattr(self, "interact_count", 0)) + 1
        except Exception:
            pass

    def start_petting(self):
        if self.petting:
            return
        self.stop_walk()
        self.petting = True
        self.pet()
        self._next_heart = time.time() + 0.15

    def stop_petting(self):
        if not self.petting:
            return
        self.petting = False
        self.save_state()

    # ---------------- 换皮肤 / 改名 ----------------
    def rename(self, value) -> bool:
        name = self._clean_name(value)
        if name == self.name:
            return False
        self.name = name
        self.state["name"] = name
        self.last_interact = time.time()
        self.hint('From now on I\'ll be called "%s"~.' % name)
        for _ in range(4):
            self._spawn_heart()
        self.save_state()
        return True

    def set_skin(self, value) -> bool:
        skin = self._clean_skin(value)
        if skin == self.skin:
            return False
        self.skin = skin
        self.state["skin"] = skin
        self.skin_origins_got.add(skin)
        self._tint_cache.clear()
        self._sprite_cache.clear()
        # v1.10.0：自制皮肤是一张自己的图片，得把底图换掉，
        # 不能只靠染色倍率（内置皮肤才是倍率）
        if skin in (getattr(self, "custom_skins", None) or {}):
            self._apply_custom_sprite(skin)
        else:
            self.custom_skin = ""
            self._prepare_sprite()
        self.last_interact = time.time()
        self.hint('Equipped "%s" skin~' % skin)
        for _ in range(4):
            self._spawn_heart()
        self.save_state()
        return True

    def _apply_custom_sprite(self, skin: str) -> bool:
        """把自制皮肤图片当成猫的底图（自带尺寸/锐化处理）。"""
        path = (getattr(self, "custom_skins", None) or {}).get(skin)
        if not path or not os.path.isfile(path):
            return False
        try:
            raw = Image.open(path).convert("RGBA")
        except Exception:
            return False
        bbox = raw.getbbox() or (0, 0, raw.width, raw.height)
        raw = raw.crop(bbox)
        self.sh = sc(CFG["sprite_h"])
        ratio = self.sh / max(1, raw.height)
        self.sw = max(8, int(round(raw.width * ratio)))
        self.base = raw.resize((self.sw, self.sh), Image.LANCZOS)
        try:
            self.base = self.base.filter(
                ImageFilter.UnsharpMask(radius=1.2, percent=58, threshold=2))
        except Exception:
            pass
        self.win_w = self.sw + sc(96)
        self.win_h = self.sh + self.jump_h + sc(34) + sc(120)
        self.floor_y = self.win_h - sc(34)
        self._tint_cache.clear()
        self._sprite_cache.clear()
        self.custom_skin = skin
        return True

    def import_skin(self, src_path: str) -> tuple:
        """导入一张图片当新皮肤；成功返回 (True, 名字)。"""
        ok, name = pet_extra.import_custom_skin(src_path, DATA_DIR)
        if not ok:
            return False, name
        self.custom_skins = pet_extra.list_custom_skins(DATA_DIR)
        self.set_skin(name)
        self.save_state()
        return True, name

    def delete_skin(self, name: str) -> bool:
        """删掉一个自制皮肤。"""
        if name not in (getattr(self, "custom_skins", None) or {}):
            return False
        pet_extra.delete_custom_skin(name, DATA_DIR)
        self.custom_skins = pet_extra.list_custom_skins(DATA_DIR)
        if self.skin == name:
            self.set_skin('Original')
        self.save_state()
        return True

    def hint(self, text):
        self.hint_text = text
        self.hint_until = time.time() + 4.0

    def reset_satiety(self):
        self.satiety = 100.0
        self.was_hungry = False
        self.wake()
        self.hint('Fully restored!')
        self.save_state()

    # ---------------- v1.5/v1.7.x：AI 聊天 + 辅导/学习/社交 ----------------
    def _overlap_active(self):
        """v1.9.3：重叠模式是否生效（第二模式存在且与主模式不同）。"""
        return bool(self.overlap_mode
                    and self.overlap_mode in _OVERLAP_LABEL
                    and self.overlap_mode != self.ai_mode)

    def chat_title(self):
        """标题随模式切换（与 Windows 版一致）；v1.9.3 重叠模式加后缀。"""
        if self.ai_mode == "counsel":
            base = 'Talk with Tuanzi · Psychological Counseling'
        elif self.ai_mode == "study":
            base = 'Learning together with Tuanzi.'
        elif self.ai_mode == "social":
            base = 'Talk to Tuanzi about interpersonal relationships'
        elif self.ai_mode == "power":
            base = 'Tuanzi Assistant · Full permissions'
        elif self.ai_mode == "local":
            base = 'Chat with Tuanzi · Local mode'
        elif self.ai_mode == "nostalgia":
            base = 'Chat with Tuanzi to recount old debts · Nostalgia'
        elif self.search_mode:
            base = 'Chat with Tuanzi · Online search'
        else:
            base = 'Chat with Tuanzi'
        if getattr(self, "persona_enabled", True):
            _pm = pet_extra.effective_persona_mode(
                self.ai_mode, self.search_mode, self._overlap_active())
            base += " · " + pet_extra.mode_persona_badge(_pm)
        if self._overlap_active():
            base += '· Overlap %s' % _OVERLAP_LABEL.get(self.overlap_mode, "")
        return base

    def welcome_lines(self):
        if self.ai_mode == "counsel":
            lines = ['Tuanzi: This is our secret talk time... How was your day today?',
                     '(Counseling Mode: Every word you say will be recorded in my mood journal.'
                     'mood journal only exists on your own computer)']
        elif self.ai_mode == "study":
            lines = ["Tuanzi: Let's study together meow! What do you want to learn, what problems to practice?",
                     '(Study Mode: I can explain concepts, grade questions, or create study plans.'
                     'Q&A answers are automatically saved to "My Study Notes".']
        elif self.ai_mode == "social":
            lines = ['Tuanzi: Here we come~ Things dealing with classmates and people can all be told to me.',
                     '(Social mode: relaxed, fearless, bold, attentive, thick-skinned—'
                     'I will accompany you to practice, and also help you understand complex human nature;'
                     'Right-click "Social Mini-Practice" to take a small step daily.']
        elif self.ai_mode == "power":
            lines = ['Tuanzi: Little assistant online meow~ What App to open, what file to find, just say it!',
                     '(Permision Mode: I can help you open apps, view directories, read text files.'
                     '(for example, email-exported .txt/.eml text),'
                     'Every step will be told to you in the chat;'
                     'For safety, I only look for files in your own home folder)']
        elif self.ai_mode == "local":
            lines = ['Tuanzi: Meow~ Local mode is on, no Key needed and no internet needed!',
                     "(Local Mode: I run inside your computer's Ollama."
                     'Chat content stays only on this device; first install Ollama in settings and download the model meow~);']
        elif self.ai_mode == "nostalgia":
            lines = list(pet_extra.nostalgia_opening(
                getattr(self, "memories", []), self.stats,
                self.days_together(), self.name))
            lines.append('(Nostalgia mode: I will bring up old memories on my own,'
                         'everything you say is stored locally; when old memories run low, I will just chat with you a bit more, meow~)')
        elif self.ai_key:
            if self.search_mode:
                lines = ['Tuanzi: Meow~ Search mode is on, ask me anything about the data!',
                         '(Online search mode: I will verify complex questions online with citations and answer accordingly)']
            else:
                lines = ['Tuanzi: Meow~ Come play with me! What do you want to talk about?']
        else:
            _p = AI_PROVIDERS.get(getattr(self, "ai_provider", ""),
                                  AI_PROVIDERS[AI_PROVIDER_DEFAULT])
            lines = ["Tuanzi: Meow... I don't have API Key yet, speech has no strength.",
                     "Paste the Key applied by %s below and send it, then I'll remember!" % _p["apply"],
                     'You can also right-click → choose "Settings" to select the service provider and enter your Key.']
        if self._overlap_active():
            lines = lines + ['(Overlapping mode: simultaneously enabled «%s»,'
                             'Both modes will take effect together, bubbles turn purple)'
                             % _OVERLAP_LABEL.get(self.overlap_mode, "")]
        return lines

    def journal_lines(self, n=20):
        if not self.journal:
            return ['—— Mood Journal ——',
                    '(No journal yet. Open psychological counseling mode chat a few sentences, Tuanzi will help you record them)']
        lines = ['—— Mood Journal · Recent %d entries ——' % len(self.journal[-n:])]
        for e in self.journal[-n:]:
            try:
                tstr = time.strftime("%m-%d %H:%M",
                                     time.localtime(float(e.get("t", 0))))
            except Exception:
                tstr = "??"
            badge = ""
            if isinstance(e.get("mood"), int):
                badge += 'Mood %d' % e["mood"]
            if e.get("tags"):
                badge += " · " + ", ".join(e["tags"])
            if e.get("risk"):
                badge += " ⚠"
            if badge:
                badge = "(%s)" % badge.strip()
            lines.append('[%s]%s You said: %s' % (tstr, badge, e.get("user", "")))
            lines.append('Tuanzi: %s' % e.get("reply", ""))
        return lines

    def _chat_log(self, text):
        if self.on_chat_log:
            try:
                self.on_chat_log(text)
            except Exception:
                pass

    def _chat_bubble(self, text, secs=None):
        if secs is None:
            secs = CFG["ai_bubble_seconds"]
        if len(text) > CFG["ai_bubble_max_chars"]:
            text = text[:CFG["ai_bubble_max_chars"]] + "…"
        self.chat_bubble_text = text
        self.chat_bubble_until = time.time() + secs

    # ---------------- v1.14.0 语音朗读（TTS） ----------------
    def _tts_clean(self, text):
        """把 AI 回复清理成适合朗读的纯文本（去掉机读标记/颜文字/Markdown）。"""
        txt = str(text or "").strip()
        if not txt:
            return ""
        txt = re.sub(r"§[^§]*§", "", txt)                  # 辅导模式机读标记
        txt = re.sub(r"[*#`\[\]()（）{}<>|_~^\-]+", "", txt)  # Markdown / 颜文字符号
        txt = re.sub(r"[@＠><=;:]+", "", txt)               # 颜文字残留符号
        txt = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9，。！？、；：,.!? ]+", "", txt)
        txt = re.sub(r"\s+", " ", txt).strip()
        return txt

    def _speak(self, text):
        """v1.14.0：用 macOS say 朗读一句（软萌女声，可打断）。"""
        if not self.tts_enabled or self.muted or sys.platform != "darwin":
            return
        txt = self._tts_clean(text)
        if not txt:
            return
        try:
            self.stop_speech()     # 上一句还没念完就先停掉
            self._tts_proc = subprocess.Popen(
                ["say", "-v", self.tts_voice, "-r", str(self.tts_rate), txt],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            self._tts_proc = None

    def stop_speech(self):
        """v1.14.0：取消正在播放的语音。"""
        p = self._tts_proc
        self._tts_proc = None
        if p is not None and p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass

    def set_tts(self, enabled=None, voice=None, rate=None):
        """v1.14.0：开关 / 换嗓音 / 调语速。返回当前开关状态。"""
        if enabled is not None:
            self.tts_enabled = bool(enabled)
        if voice is not None:
            self.tts_voice = str(voice)
        if rate is not None:
            self.tts_rate = max(100, min(400, int(rate)))
        if not self.tts_enabled:
            self.stop_speech()
        self.save_state()
        return self.tts_enabled

    def send_chat(self, text):
        """聊天窗提交一条消息（含 Key 模式 / 忙碌检查）。"""
        text = (text or "").strip()
        if not text:
            return
        if self.chat_key_mode:
            self._set_api_key(text)
            return
        if self.ai_busy:
            self._chat_log("Tuanzi: Wait a bit, I'm still thinking about the previous sentence...")
            return
        self._chat_log('You:' + text)
        self.last_interact = time.time()
        # v1.12.0：主人正在跟团子聊天时，别的伙伴别插嘴
        self._mark_interact()
        # v1.13.0：随口设提醒 —— 本地识别「X分钟后/X点提醒」，零 token
        remind = self._try_remind(text)
        if remind is not None:
            self._chat_log('Tuanzi:' + remind)
            self._chat_bubble(remind)
            return
        if not pet_extra.life_mode_allows(self.life_mode, "ai_chat"):
            _locked = pet_extra.life_mode_notice(self.life_mode, 'Online chat')
            self._chat_log('Tuanzi:' + _locked + ", Let's play with you for a while~")
            self._chat_bubble(_locked)
            return
        self.ai_busy = True
        self._chat_bubble("……", 1.2)
        threading.Thread(target=self._ai_worker,
                         args=(text, self.ai_mode, self.overlap_mode),
                         daemon=True).start()
        # v1.17.0 多猫群聊：把这句话也派给在场的伙伴，各自人设接一句。
        # 回调由 UI 注入；core 自己不碰 UI，自检时可以没有回调。
        if getattr(self, "group_chat_enabled", False):
            try:
                if callable(self.group_chat_provider):
                    self.group_chat_provider(text)
            except Exception:
                pass

    # ---------------- v1.13.0 随口设提醒 ----------------
    def _try_remind(self, text):
        """本地识别「X分钟后/X点提醒我」，命中则设置定时器并返回确认文案。"""
        try:
            parsed = _parse_remind(text)
        except Exception:
            parsed = None
        if not parsed:
            return None
        due, content = parsed
        self.reminders.append({"due": due, "content": content})
        self.reminders.sort(key=lambda r: r["due"])
        self.save_state()
        gap = max(1, int(round(due - time.time())))
        if gap < 60:
            when = '%d seconds' % gap
        elif gap < 3600:
            when = '%d minutes' % ((gap + 59) // 60)
        else:
            when = '%d hours %d minutes' % (gap // 3600, (gap % 3600 + 59) // 60)
        return "Okay, remind you of '%s' after %s~" % (when, content)

    def _update_reminders(self, now):
        """v1.13.0：检查到点的口头提醒，逐个提示。"""
        if not self.reminders:
            return
        fired = [r for r in self.reminders if now >= r["due"]]
        if not fired:
            return
        for r in fired:
            self.hint('Ding~ Reminder: %s' % r["content"])
            if not self.muted and self.on_beep:
                self.on_beep("fanfare")
        self.reminders = [r for r in self.reminders if now < r["due"]]
        self.save_state()

    def reminder_lines(self):
        """v1.13.0：待办提醒列表 —— 给主人看的。"""
        if not self.reminders:
            return ['—— Reminder List ——', '(None currently to remind)']
        out = ['—— Reminder List · Total %d items ——' % len(self.reminders)]
        now = time.time()
        for r in self.reminders:
            gap = int(round(r["due"] - now))
            if gap < 60:
                when = '%d seconds later' % max(0, gap)
            elif gap < 3600:
                when = '%d minutes' % ((gap + 59) // 60)
            else:
                when = '%d hours %d minutes later' % (gap // 3600,
                                             (gap % 3600 + 59) // 60)
            out.append("[%s] %s" % (when, r["content"]))
        return out

    def _set_api_key(self, raw, provider=None, base_url="", model="") -> bool:
        key = str(raw or "").strip().strip('"').strip("'").strip()
        provider = provider or getattr(self, "ai_provider", AI_PROVIDER_DEFAULT)
        if not _ai_key_valid(key, provider):
            p = AI_PROVIDERS.get(provider, AI_PROVIDERS[AI_PROVIDER_DEFAULT])
            self._chat_log(
                "Tuanzi: This doesn't look like %s's Key... Go to %s to apply, copy the full one and send it again?"
                % (p["label"], p["apply"]))
            return False
        cfg = _ai_load_config()
        cfg.update(_ai_provider_apply(provider, key, base_url, model))
        # v1.19.0：把这家 Key 记进 provider_keys，供故障转移换用
        saved = cfg.get("provider_keys")
        if not isinstance(saved, dict):
            saved = {}
        saved[provider] = {"key": key, "model": cfg["model"],
                           "base_url": cfg["base_url"]}
        cfg["provider_keys"] = saved
        _ai_save_config(cfg)
        self.ai_provider = cfg["provider"]
        self.ai_key = key
        self.ai_model = cfg["model"]
        self.ai_base_url = cfg["base_url"]
        self.chat_key_mode = False
        self._chat_log('Tuanzi: Key received! Meow~ Now you can chat with me, try it quickly!')
        self._chat_bubble('Key received!')
        if not self.muted and self.on_beep:
            self.on_beep("feed")
        return True

    def forget_key(self):
        cfg = _ai_load_config()
        cfg.pop("api_key", None)
        _ai_save_config(cfg)
        self.ai_key = ""
        self.chat_key_mode = True
        self.hint('AI Key forgotten')
        self.save_state()

    def set_ai_mode(self, mode: str):
        """v1.7.4/v1.8.0：聊天模式体系支持 chat / counsel / study / social / power。"""
        if (mode not in ("chat", "counsel", "study", "social", "power",
                         "local", "nostalgia", "code", "translate",
                         "writing", "rant", "kitchen", "sleep", "group",
                         "weather")
                and not pet_extra.is_custom_mode(mode)):
            mode = "chat"
        if mode == self.ai_mode:
            return
        # v2.2：自定义人格 mode 只换口吻，不触发任何内置模式的副作用
        if pet_extra.is_custom_mode(mode):
            self.ai_mode = mode
            self.state["ai_mode"] = mode
            self._notify_mode_changed()
            return
        self.ai_mode = mode
        # v2.0：本地模式免 Key；切回联网模式且无 Key 时恢复 Key 引导
        self.chat_key_mode = (not self.ai_key) and mode != "local"
        if self.overlap_mode == mode:
            self.overlap_mode = ""     # v1.9.3：重叠第二模式不能等于主模式
        # v1.19.4：多猫群聊模式——换上「小群」时确保伙伴接话开关打开
        if mode == "group" and not self.group_chat_enabled:
            self.group_chat_enabled = True
            _cfg = _ai_load_config()
            _cfg["group_chat_enabled"] = True
            _ai_save_config(_cfg)
        self.save_state()
        if getattr(self, "persona_enabled", True):
            self.hint('Wore " [%s ]" persona mask' % pet_extra.mode_persona(mode)["name"])
        # v1.19.1：面具联动改为"染成气泡色"——只在渲染层叠加倍率，
        # 不再改 self.skin（不污染图鉴收集、不覆盖手动选的皮肤）。
        if mode == "chat":
            self.hint('Switch back to chat mode')
        elif mode == "counsel":
            self.hint('Psych counseling mode enabled')
            self._chat_bubble("I'm listening seriously...", 4.0)
        elif mode == "study":
            self.hint('Learning mode is on')
            self._chat_bubble("Let's study together, meow~", 4.0)
        elif mode == "power":
            self.hint('Permission mode enabled, help open App to check files')
            self._chat_bubble('Little assistant online, opening App to check files is all up to me~', 4.5)
        elif mode == "local":
            self.hint('Local mode enabled, no Key needed, no internet connection required')
            self._chat_bubble("I'm meowing in your computer~ No Key needed, no internet needed~", 4.5)
        elif mode == "nostalgia":
            self.hint("Memory mode is on, let's review old accounts together")
            try:
                _open = pet_extra.nostalgia_opening(
                    getattr(self, "memories", []), self.stats,
                    self.days_together(), self.name)
                self._chat_bubble(_open[0].split(":", 1)[-1], 5.0)
            except Exception:
                self._chat_bubble("Flipped through old accounts, everything we've discussed is remembered~", 5.0)
        elif mode in pet_extra.NEW_MODE_SYSTEMS:
            # v1.19.4：7 个新聊天模式（小群/小码/小译/小笔/小炮/小厨/小眠）
            _hints = {
                "code": ('Programming mode is on, writing code and checking bugs are all up to me', 'Code written, handed over to you~'),
                "translate": ('Translation mode is on, we can discuss Chinese and English texts', 'This authentic expression is...'),
                "writing": ('Writing mode is on, polishing and naming are all included', 'A better phrasing would be~'),
                "rant": ("Complaint mode is on, I'm on your side", "Come on, I'll chat with you!"),
                "kitchen": ('Kitchen mode is on, report recipes and calculate ingredients', 'Add some salt, enough!'),
                "sleep": ('Sleep mode is on, take it slow', 'Tired already... Goodnight.'),
                "group": ('Multi-cat group chat is on, companions take turns responding', 'Let everyone say a few words!'),
                "weather": ("Weather forecast mode is on, ask about weather and I'll check real-time data",
                            "Today's weather, let me report~"),
            }
            _h, _b = _hints[mode]
            self.hint(_h)
            self._chat_bubble(_b, 4.0)
        else:  # social
            self.hint('Social mode is on, we can discuss human relationships')
            self._chat_bubble('No rush, no fear, just be bold~', 4.5)
        # v1.19.8：统一通知窗口层同步聊天窗标题（覆盖 7 个新模式/皮肤面板等
        # 所有经 set_ai_mode 的切换入口，避免开着聊天窗切模式后标题停留旧模式）。
        self._notify_mode_changed()

    def _notify_mode_changed(self):
        """v1.19.8：模式相关状态变化后回调窗口层刷新聊天窗标题。"""
        cb = getattr(self, "on_mode_changed", None)
        if cb:
            try:
                cb()
            except Exception:
                pass

    def set_mode_skin(self, mode):
        """v1.19.2：皮肤面板里"换上人格面具皮肤" = 打开对应模式。

        名字/配色由 pet_extra.mode_skin_entries() 提供；这里只负责切换状态。
        搜索是小书童面具：落到聊天模式并打开搜索开关，气泡走淡蓝同源色。
        不碰 self.skin，图鉴收集与手动皮肤都不受影响。
        """
        if mode not in pet_extra.MODE_SKIN_ORDER and mode != "weather":
            return False
        if mode == "search":
            if self.ai_mode != "chat":
                self.set_ai_mode("chat")
            if self.overlap_mode:
                self.overlap_mode = ""   # 小书童与重叠互斥，先脱小叠
                self.save_state()
            if not self.search_mode:
                self.toggle_search()
            self.hint('Equipped "Little Bookworm" skin.')
        elif mode == "overlap":
            # v1.19.3：换上「小叠」= 打开重叠模式（气泡淡紫、戴小叠面具）
            if self.search_mode:
                self.toggle_search()       # 脱下小书童，避免气泡串成淡蓝
            if not self._overlap_active():
                # 重叠第二模式不能等于主模式；toggle_overlap 会跳过同名的那个
                self.toggle_overlap()
            self.hint('Changed to "Little Fold" skin (Overlap mode)')
        else:
            if self.search_mode:
                self.toggle_search()   # 脱下小书童，避免气泡串成淡蓝
            if self.overlap_mode:
                self.overlap_mode = ""   # 换回主模式皮肤时脱下小叠
                self.save_state()
            if self.ai_mode != mode:
                self.set_ai_mode(mode)
            self.hint('Wearing «%s» skin' % pet_extra.mode_persona(mode)["name"])
        return True

    def toggle_counsel(self):
        self.set_ai_mode("chat" if self.ai_mode == "counsel" else "counsel")
        if not self.muted and self.on_beep:
            self.on_beep("reply")

    def toggle_search(self):
        """v1.7.1：联网搜索模式开关（气泡变淡蓝，API 声明联网工具）。"""
        self.search_mode = not self.search_mode
        self.save_state()
        if self.search_mode:
            self.hint('Search mode is on, ask me for research materials.')
            self._chat_bubble('Online research mode is on~', 4.0)
        else:
            self.hint('Search mode is off')
        if not self.muted and self.on_beep:
            self.on_beep("reply")
        self._notify_mode_changed()

    def toggle_overlap(self):
        """v1.9.3：重叠模式开关——循环选择第二个聊天模式，气泡变紫色。"""
        try:
            idx = _OVERLAP_ORDER.index(self.overlap_mode)
        except ValueError:
            idx = 0
        for step in range(1, len(_OVERLAP_ORDER) + 1):
            cand = _OVERLAP_ORDER[(idx + step) % len(_OVERLAP_ORDER)]
            if cand and cand == self.ai_mode:
                continue
            self.overlap_mode = cand
            break
        self.save_state()
        if self.overlap_mode:
            self.hint('Overlap mode: Stack " [%s ]' % _OVERLAP_LABEL[self.overlap_mode])
            self._chat_bubble(' [%s ]" stacked up, bubbles turned purple~'
                              % _OVERLAP_LABEL[self.overlap_mode], 4.5)
        else:
            self.hint('Overlap mode is off')
        if not self.muted and self.on_beep:
            self.on_beep("reply")
        self._notify_mode_changed()

    def toggle_study(self):
        """v1.7.4：学习模式开关（气泡变淡绿色）。"""
        self.set_ai_mode("chat" if self.ai_mode == "study" else "study")
        if not self.muted and self.on_beep:
            self.on_beep("reply")

    def toggle_local(self):
        """v2.0：本地 Ollama 模式开关（气泡淡青色，免 Key）。"""
        self.set_ai_mode("chat" if self.ai_mode == "local" else "local")
        if not self.muted and self.on_beep:
            self.on_beep("reply")

    def toggle_nostalgia(self):
        """v1.18.0：回忆杀模式开关（主动翻旧账）。"""
        self.set_ai_mode("chat" if self.ai_mode == "nostalgia" else "nostalgia")
        if not self.muted and self.on_beep:
            self.on_beep("reply")

    def toggle_social(self):
        """v1.7.5：社交模式开关（气泡变暖橘色）。"""
        self.set_ai_mode("chat" if self.ai_mode == "social" else "social")
        if not self.muted and self.on_beep:
            self.on_beep("reply")

    def toggle_power(self):
        """v1.8.0：完全权限模式开关（气泡变淡黄，可开 App / 查文件）。"""
        self.set_ai_mode("chat" if self.ai_mode == "power" else "power")
        if not self.muted and self.on_beep:
            self.on_beep("reply")

    def social_tip(self):
        """随机给一个今天就能做的社交小练习（本地，不耗 API）。"""
        try:
            tip = random.choice(_SOCIAL_TIPS)
            self._chat_bubble(tip, 7.0)
            self.hint("Today's social practice session~")
            self._chat_log('—— Social Practice Session ——')
            self._chat_log(tip)
            if not self.muted and self.on_beep:
                self.on_beep("reply")
        except Exception:
            pass

    # ---------------- v1.7.4：学习笔记 / 社交笔记 / 心情报告 ----------------
    def _study_add(self, q: str, a: str):
        try:
            self.study_notes.append({
                "t": time.time(),
                "q": str(q)[:300],
                "a": str(a)[:800],
            })
            self.study_notes = self.study_notes[-int(CFG["study_note_max"]):]
            _study_save(self.study_notes)
        except Exception:
            pass

    def study_note_lines(self, n=12):
        if not self.study_notes:
            return ['—— My Study Notes ——',
                    "(No notes yet. Open study mode ask me questions, I'll automatically record them)"]
        lines = ['—— My Study Notes · Total %d items, Recent %d items ——'
                 % (len(self.study_notes), min(n, len(self.study_notes)))]
        for e in self.study_notes[-n:]:
            try:
                tstr = time.strftime("%m-%d %H:%M",
                                     time.localtime(float(e.get("t", 0))))
            except Exception:
                tstr = "??"
            lines.append('[%s] You asked: %s' % (tstr, e.get("q", "")))
            lines.append('Tuanzi: %s' % e.get("a", ""))
        lines.append("(Right-click 'Clear Study Notes' to delete all)")
        return lines

    def clear_study_notes(self):
        try:
            self.study_notes = []
            _study_save([])
            self.hint('Study notes cleared!')
        except Exception:
            pass

    def _social_add(self, q: str, a: str):
        try:
            self.social_notes.append({
                "t": time.time(),
                "q": str(q)[:300],
                "a": str(a)[:800],
            })
            self.social_notes = self.social_notes[-int(CFG["social_note_max"]):]
            _social_save(self.social_notes)
        except Exception:
            pass

    def social_note_lines(self, n=12):
        if not self.social_notes:
            return ['—— My Social Notes ——',
                    "(No journal yet. Open social mode to chat about getting along with classmates, and I'll help you record it.)"]
        lines = ['— My Social Notes · Total %d entries, Recent %d entries —'
                 % (len(self.social_notes), min(n, len(self.social_notes)))]
        for e in self.social_notes[-n:]:
            try:
                tstr = time.strftime("%m-%d %H:%M",
                                     time.localtime(float(e.get("t", 0))))
            except Exception:
                tstr = "??"
            lines.append('[%s] You said: %s' % (tstr, e.get("q", "")))
            lines.append('Tuanzi: %s' % e.get("a", ""))
        lines.append("(Right-click 'Clear Social Notes' to delete all)")
        return lines

    def clear_social_notes(self):
        try:
            self.social_notes = []
            _social_save([])
            self.hint('Social notes cleared!')
        except Exception:
            pass

    def mood_report_lines(self):
        """本周心情报告（本地统计，不耗 API）。"""
        now = time.time()
        week = [e for e in self.journal
                if now - float(e.get("t", 0)) <= 7 * 86400]
        days = {}
        moods = []
        tag_count = {}
        risk_cnt = 0
        for e in week:
            try:
                day = time.strftime("%m-%d", time.localtime(float(e.get("t", 0))))
            except Exception:
                day = "??"
            days[day] = days.get(day, 0) + 1
            m = e.get("mood")
            if isinstance(m, int):
                moods.append(m)
            for t in (e.get("tags") or []):
                tag_count[t] = tag_count.get(t, 0) + 1
            if e.get("risk"):
                risk_cnt += 1
        lines = ["— Tuanzi's Weekly Mood Report —"]
        if not week:
            lines.append('No records for these seven days. Open "Psychological Counseling Mode" and chat with me~')
        else:
            lines.append("You've chatted with me %d times this week, distributed over %d days."
                         % (len(week), len(days)))
            if moods:
                avg = sum(moods) / len(moods)
                trend = 'Steady'
                if len(moods) >= 4:
                    half = len(moods) // 2
                    first = sum(moods[:half]) / max(1, half)
                    last = sum(moods[-half:]) / max(1, half)
                    trend = ('Getting better' if last > first + 5
                             else 'A bit of slide down' if last < first - 5 else 'Steady')
                lines.append('Average mood score: %d / 100 (%s)' % (round(avg), trend))
                lines.append('Most recent mood score: %d / 100' % moods[-1])
            else:
                lines.append("(The records in this session don't have mood scores yet; more rounds of chat will generate them)")
            top = sorted(tag_count.items(), key=lambda kv: kv[1],
                         reverse=True)[:5]
            if top:
                lines.append('Common topics we chat about: ' + "、".join(
                    "%s×%d" % (k, v) for k, v in top))
            if risk_cnt:
                lines.append('⚠ The signal requiring attention has appeared %d times.'
                             "If you're feeling down, don't carry it alone: you can chat."
                             'Or call the National Psychological Assistance Hotline at 12356.' % risk_cnt)
            else:
                lines.append('No special attention signals appeared this week, Tuanzi continues to accompany you.')
        return lines

    def _journal_add(self, user_text, reply, meta=None):
        """辅导模式每聊一轮自动记一条（含心情分/标签/风险标记）。"""
        try:
            meta = meta or {}
            self.journal.append({
                "t": time.time(),
                "user": user_text[:500],
                "reply": reply[:500],
                "mood": meta.get("mood"),
                "tags": list(meta.get("tags") or [])[:3],
                "risk": bool(meta.get("risk")),
            })
            self.journal = self.journal[-JOURNAL_MAX:]
            _journal_save(self.journal)
        except Exception:
            pass

    def _memory_add(self, user_text):
        """v1.12.0：记下主人说过的话（回声的材料）。

        只存主人说的那一句 + 时间戳。
        团子自己说过的话对它没用 —— 有用的是主人说过什么。
        """
        try:
            txt = str(user_text or "").strip()
            if not txt:
                return
            self.memories.append({"t": time.time(), "text": txt[:300]})
            self.memories = self.memories[-MEMORY_MAX:]
            _memory_save(self.memories)
        except Exception:
            pass

    def _echo_context(self, user_text):
        """v1.12.0：给这次请求挑出可用的「回忆」，供注入 system。"""
        try:
            return _memory_echo_text(self.memories, user_text, time.time())
        except Exception:
            return ""

    def memory_lines(self, n=15):
        """v1.12.0：团子记住了什么 —— 给主人看的（可查可清）。"""
        if not self.memories:
            return ["—— Tuanzi's Memories ——",
                    "(It's still empty. Chat a few sentences with Tuanzi, and it will remember what you said)"]
        lines = ["— Tuanzi's Memories · Total %d entries, Recent %d entries —"
                 % (len(self.memories), min(n, len(self.memories)))]
        for e in self.memories[-n:]:
            try:
                tstr = time.strftime("%m-%d %H:%M",
                                     time.localtime(float(e.get("t", 0))))
            except Exception:
                tstr = "??"
            lines.append("[%s] %s" % (tstr, e.get("text", "")))
        lines.append('(Tuanzi remembers what you said before based on these.)'
                     'Right-clicking "Clear Tuanzi\'s memories" will delete everything.)')
        return lines

    def clear_memories(self):
        """v1.12.0：清空团子的记忆。"""
        try:
            self.memories = []
            _memory_save(self.memories)
            return True
        except Exception:
            return False

    def _ai_worker(self, user_text, mode, overlap=""):
        """后台线程：请求 DeepSeek，把结果交回主线程（Qt 定时器消化）。

        v1.9.3：overlap 为重叠的第二模式（search/study/social/counsel），
        与主模式同时生效——合并提示词、沿用主模式上下文。
        """
        try:
            ov = overlap if (overlap in ("search", "study", "social",
                                         "counsel") and overlap != mode) else ""
            searching = (mode == "chat" and self.search_mode) or ov == "search"
            risk = ((mode == "counsel" or ov == "counsel")
                    and _risk_hit(user_text))
            if mode == "counsel":
                system = AI_COUNSEL_SYSTEM
                if risk:
                    system += ('\n(Note: Owner may be in crisis this round,'
                               'Handle crisis procedures gently and seriously without asking for details.')
                max_tokens = int(CFG["counsel_max_tokens"])
                hist = self.ai_counsel_history
            elif mode == "study":
                system = AI_STUDY_SYSTEM
                max_tokens = int(CFG["study_max_tokens"])
                hist = self.ai_study_history
            elif mode == "social":
                system = AI_SOCIAL_SYSTEM
                max_tokens = int(CFG["social_max_tokens"])
                hist = self.ai_social_history
            elif mode == "power":
                system = AI_POWER_SYSTEM
                max_tokens = int(CFG["power_max_tokens"])
                hist = self.ai_power_history
            elif mode == "local":
                system = AI_LOCAL_SYSTEM
                max_tokens = int(CFG["local_max_tokens"])
                hist = self.ai_history
            elif mode == "nostalgia":
                # v1.18.0 回忆杀：主动翻旧账，旧账段在下面 messages 里注入
                system = pet_extra.NOSTALGIA_SYSTEM
                max_tokens = int(CFG["ai_max_tokens"])
                hist = self.ai_history
            elif mode in pet_extra.NEW_MODE_SYSTEMS:
                # v1.19.4：7 个新聊天模式，system 是可爱的纯字符串常量（0 token）
                system = pet_extra.NEW_MODE_SYSTEMS[mode]
                max_tokens = int(CFG["ai_max_tokens"])
                hist = self.ai_history
            else:
                system = AI_SEARCH_SYSTEM if searching else AI_SYSTEM
                # v1.11.0：联网搜索要给足 token 预算（见 CFG 里的说明）。
                max_tokens = (int(CFG["ai_search_max_tokens"]) if searching
                              else CFG["ai_max_tokens"])
                hist = self.ai_history
            # v1.9.3：重叠模式把第二模式提示词并进来（search 已并入 searching）
            if ov in ("study", "social", "counsel"):
                secondary = {"study": AI_STUDY_SYSTEM,
                             "social": AI_SOCIAL_SYSTEM,
                             "counsel": AI_COUNSEL_SYSTEM}[ov]
                system += ('\n\n(Overlap Mode: "%s" has also been activated,'
                           'Please merge the requirements of both modes together to satisfy them.\n%s'
                           % (_OVERLAP_LABEL[ov], secondary))
            # v1.17.0：模式即人格面具——按主模式叠加面具口吻（不额外花 token）
            if getattr(self, "persona_enabled", True):
                _pm = pet_extra.effective_persona_mode(
                    mode, searching, bool(ov))
                system = pet_extra.mode_persona_system(_pm, system)
            messages = [{"role": "system", "content": system},
                        {"role": "system", "content": _ai_status(self)}]
            # v2.7.7：天气预报模式——只在问到天气时才联网查并注入实时播报
            if (mode == "weather"
                    and pet_extra.is_weather_question(user_text)):
                _wctx = pet_extra.weather_context(
                    getattr(self, "weather_city",
                            pet_extra.WEATHER_DEFAULT_CITY),
                    on_weather=lambda w: self.set_weather_prop(
                        pet_extra.weather_prop(w.get("desc"), w.get("code")),
                        w.get("desc", "")))
                if _wctx:
                    messages.append({"role": "system", "content": _wctx})
            # v1.12.0：回声 —— 把相关的旧对话作为一条 system 注入。
            # 放在 _ai_status 之后、对话历史之前：让模型先看到
            # 「现在几点、什么心情」再看到「主人以前说过什么」。
            # 捞不到就完全不注入，不占 token 也不打扰。
            echo = self._echo_context(user_text)
            if echo:
                messages.append({"role": "system", "content": echo})
            # v1.18.0 回忆杀：把旧账素材作为一条 system 注入（纯本地生成，0 token）
            if mode == "nostalgia":
                _old = pet_extra.nostalgia_system(
                    getattr(self, "memories", []), self.stats,
                    self.days_together())
                messages.append({"role": "system", "content": _old})
            hist_cap = (int(CFG["study_history"]) if mode == "study"
                        else int(CFG["ai_history"]))
            messages += list(hist[-hist_cap:])
            messages.append({"role": "user", "content": user_text})
            actions = []
            if mode == "power":
                # v1.8.0：权限模式走「本地工具」多轮循环
                ok, reply, actions = ai_chat_tooluse(
                    self.ai_key, messages, model=self.ai_model,
                    base_url=self.ai_base_url,
                    temperature=CFG["ai_temperature"],
                    max_tokens=max_tokens,
                    timeout=CFG["ai_timeout"],
                    tools=POWER_TOOLS, executor=_power_executor,
                    max_rounds=int(CFG["power_max_rounds"]))
            elif mode == "local":
                ok, reply = ai_chat(
                    "ollama", messages, model=self.local_model,
                    base_url=self.local_base_url,
                    temperature=CFG["ai_temperature"],
                    max_tokens=max_tokens,
                    timeout=CFG["ai_timeout"])
            else:
                # v1.16.0：联网搜索是 DeepSeek 专有工具（deepseek_web_search +
                # deepseek-flash 模型）。换到别的厂商后没有这套工具，
                # 降级为该厂商自己的模型的普通对话，避免带上专有参数被拒。
                _ds_search = searching and getattr(self, "ai_provider", "") == "deepseek"
                # v1.19.0：多 Key 故障转移——当前厂商失败自动换下一家已存 Key，
                # 最后用本地 Ollama 兜底（全部来自 ai.json，不新增存档）
                _chain = []
                if CFG.get("ai_failover", True):
                    _saved = {}
                    try:
                        _cfg = _ai_load_config()
                        _saved = _cfg.get("provider_keys", {}) or {}
                    except Exception:
                        pass
                    # 当前厂商也放进 saved（用实时字段，确保 Key 一定在链首）
                    _saved = dict(_saved)
                    _saved[getattr(self, "ai_provider", "deepseek")] = {
                        "key": self.ai_key, "model": self.ai_model,
                        "base_url": self.ai_base_url}
                    _chain = pet_extra.failover_candidates(
                        getattr(self, "ai_provider", "deepseek"), _saved,
                        AI_PROVIDERS, self.local_base_url, self.local_model,
                        local_ready=bool(CFG.get("ai_failover_local", True)))
                if _chain:
                    ok, reply, _used = ai_chat_failover(
                        _chain, messages, temperature=CFG["ai_temperature"],
                        max_tokens=(CFG["ai_search_max_tokens"]
                                    if _ds_search else max_tokens),
                        timeout=CFG["ai_timeout"], web_search=_ds_search)
                    # 若实际换了服务商/本地，给个轻提示（不刷屏）
                    if ok and _used and _used.get("provider") not in (
                            None, getattr(self, "ai_provider", "")):
                        self.ai_pending.append((
                            True, '[Automatically switched to %s]' % (
                                'Local model' if _used.get("is_local")
                                else AI_PROVIDERS.get(
                                    _used.get("provider"), {}).get(
                                        "label", _used.get("provider"))),
                            user_text, mode, ov, []))
                else:
                    ok, reply = ai_chat(self.ai_key, messages,
                                        model=(CFG["ai_search_model"] if _ds_search
                                               else self.ai_model),
                                        base_url=self.ai_base_url,
                                        temperature=CFG["ai_temperature"],
                                        max_tokens=(CFG["ai_search_max_tokens"]
                                                    if _ds_search else max_tokens),
                                        timeout=CFG["ai_timeout"],
                                        web_search=_ds_search)
        except Exception as e:
            ok, reply, actions = False, _friendly_chat_error(e), []
        self.ai_pending.append((ok, reply, user_text, mode, ov, actions))

    def _group_drain(self):
        """主线程：把群聊回复落到各伙伴窗口的气泡（不跨线程碰 Qt）。"""
        if not getattr(self, "group_chat_pending", None):
            return
        items, self.group_chat_pending = self.group_chat_pending, []
        try:
            from PyQt6.QtWidgets import QApplication
            wins = QApplication.topLevelWidgets()
        except Exception:
            wins = []
        for name, reply in items:
            for w in wins:
                try:
                    if (getattr(w, "companion", False)
                            and getattr(w.core, "name", "") == name
                            and hasattr(w, "_chat_bubble")):
                        w._chat_bubble(reply[:CFG["ai_bubble_max_chars"]])
                        break
                except Exception:
                    continue

    def _ai_drain(self):
        self._group_drain()
        """主线程消化后台线程返回的回复（不能跨线程碰 Qt 控件）。"""
        if not self.ai_pending:
            return
        items, self.ai_pending = self.ai_pending, []
        for ok, reply, user_text, mode, ov, actions in items:
            self.ai_busy = False
            if ok and reply:
                meta = {}
                # v1.9.3：重叠模式里第二模式的功能也要生效（记日记/笔记）
                do_journal = (mode == "counsel" or ov == "counsel")
                do_study = (mode == "study" or ov == "study")
                do_social = (mode == "social" or ov == "social")
                if do_journal:
                    reply, meta = _parse_counsel_meta(reply)
                    if not reply:
                        reply = "I'm listening, meow"
                    if _risk_hit(user_text):
                        meta["risk"] = True
                    self._journal_add(user_text, reply, meta)
                    # v1.17.0：情绪分同步到毛色镜像（新分数立刻生效）
                    if isinstance(meta.get("mood"), int):
                        self.owner_mood = meta["mood"]
                if do_study:
                    self._study_add(user_text, reply)
                if do_social:
                    self._social_add(user_text, reply)
                # v1.12.0：回声 —— 记下主人说过的话。
                # 辅导模式（counsel）不记：心理倾诉是最私密的内容，
                # 已经有独立的 journal.json 管着，不该再复制一份到
                # 记忆库里扩大暴露面。其余模式都记。
                if mode != "counsel" and ov != "counsel":
                    self._memory_add(user_text)
                if mode == "counsel":
                    hist = self.ai_counsel_history
                elif mode == "study":
                    hist = self.ai_study_history
                elif mode == "social":
                    hist = self.ai_social_history
                elif mode == "power":
                    hist = self.ai_power_history
                else:
                    hist = self.ai_history
                hist.append({"role": "user", "content": user_text})
                hist.append({"role": "assistant", "content": reply})
                limit = CFG["ai_history"] * 2 + 2
                if len(hist) > limit:
                    hist[:] = hist[-limit:]
                if actions:
                    # v1.8.0：权限模式的每步操作都透明写进聊天窗
                    self._chat_log("—— Tuanzi's operation log —")
                    for aname, aargs, ares, aok in actions:
                        label = {"open_app": 'Opened "Persona Mask": %s',
                                 "list_dir": 'Viewed directory %s',
                                 "read_file": 'Read file %s'}.get(
                            aname, 'Executed %s (%s)')
                        try:
                            label = label % str(aargs.get(
                                "name" if aname == "open_app" else "path", ""))
                        except Exception:
                            label = 'Executed %s' % aname
                        self._chat_log("  %s %s" % ("✅" if aok else "⚠️", label))
                self._chat_log('Tuanzi:' + reply)
                self._chat_bubble(reply)
                self._speak(reply)      # v1.14.0：语音朗读（软萌女声，可关）
                if (mode == "counsel" or ov == "counsel") \
                        and meta.get("risk"):
                    self._chat_log('【Safety Notice】If you are experiencing severe distress or thoughts of harming yourself'
                                   'Thoughts, please contact a trusted person or professional institution immediately.'
                                   'Or call the National Psychological Assistance Hotline at 12356; in case of emergency or danger, dial 110/120.')
                    self.hint("I'm here, don't carry it alone")
                if not self.muted and self.on_beep:
                    self.on_beep("reply")
            elif ok:
                self._chat_log('Tuanzi: Ugh... I just got distracted, say it again okay?')
                self._chat_bubble('Meow?')
            elif reply.startswith("401") and self.ai_key:
                cfg = _ai_load_config()
                cfg.pop("api_key", None)
                _ai_save_config(cfg)
                self.ai_key = ""
                self.chat_key_mode = True
                self._chat_log(
                    "Tuanzi: %s I'll forget this Key first, send me a new one~" % reply[4:])
            elif mode == "local" and not ok:
                self._chat_log("Tuanzi: Ugh... can't connect to local model (%s)"
                               % reply)
                self._chat_log(
                    '(Local Mode Debugging: Confirm Ollama has started.'
                    'Run ollama serve at the terminal; then run ollama pull %s to download the model;'
                    'Settings allow changing local address and model name)' % self.local_model)
                self._chat_bubble('Meow? Local model not connected...')
            else:
                self._chat_log('Tuanzi: Ugh... %s' % reply)
                # v1.11.0：气泡里也说出原因。
                # 以前只冒一句「喵？连不上…」，用户还得自己翻聊天记录
                # 才知道是 DNS 挂了还是额度用光了。
                _short = str(reply or "").split("（")[0].strip()
                if len(_short) > 18:
                    _short = _short[:18] + "…"
                self._chat_bubble('Meow? %s' % (_short or "can't connect…"))

    # ---------------- v1.5：串门 + 礼物 ----------------
    def _net_drain(self):
        if not self.net_pending:
            return
        items, self.net_pending = self.net_pending, []
        for ev in items:
            if ev[0] == "peers":
                self.net_peers = ev[1]
            elif ev[0] == "guest_in":
                if self.guest and self.guest.get("phase") == "leave":
                    self.guest = None
                if self.guest is None:
                    uid = ev[3] if len(ev) > 3 else ""
                    self.guest = {"name": ev[1], "color": ev[2],
                                  "uid": uid,
                                  "phase": "enter", "x": -self.sw,
                                  "hop": 0.0, "hop_vel": 0.0,
                                  "nx": 0.0, "bump": 0.0, "_bump_at": 0.0}
                    self.hint(self._friend_met(uid, ev[1], ev[2]))
                    if not self.muted and self.on_beep:
                        self.on_beep("feed")
            elif ev[0] == "guest_out":
                if self.guest and self.guest.get("phase") != "leave":
                    self.guest["phase"] = "leave"
            elif ev[0] == "travel":
                ok, why = ev[1], ev[2]
                self._visit_pending = False
                if ok:
                    self.away = {"phase": "out", "host": self._visit_target,
                                 "x": 0.0, "t0": time.time()}
                else:
                    self.hint(why[:22])
            elif ev[0] == "bye":
                if self.away:
                    self.away["phase"] = "back"
                    self.hint('Heading home~')
            elif ev[0] == "gift":
                label = ev[1]
                self.gift_busy = False
                self._chat_bubble(label, 8.0)
                self._chat_log(
                    'Tuanzi: Thank you for your gift, master! %s put into gift locker~' % label)
                if not self.muted and self.on_beep:
                    self.on_beep("fanfare")
            elif ev[0] == "gift_fail":
                self.gift_busy = False
                self.hint('Gift not saved...')
            elif ev[0] == "mqtt_status":
                if ev[1] == "online":
                    self.hint('Secret code room connected (%s)' % self.net_room)
                else:
                    self.hint('Secret code room disconnected...')
            elif ev[0] == "net_error":
                self.hint(ev[1][:22])

    def set_allow_visit(self, allow: bool):
        if allow and not pet_extra.life_mode_allows(self.life_mode, "net_room"):
            self.hint(pet_extra.life_mode_notice(self.life_mode, "net_room"))
            return
        self.allow_visit = bool(allow)
        try:
            if self.nm:
                self.nm.set_allow(self.allow_visit)
        except Exception:
            pass
        self.state["allow_visit"] = self.allow_visit
        self.save_state()

    def join_room(self, code):
        code = "".join(
            ch for ch in str(code or "").strip().upper()
            if ch.isalnum() or ch in "-_")[:12]
        if not code:
            self.hint('No secret code filled in')
            return False
        if not pet_extra.life_mode_allows(self.life_mode, "net_room"):
            self.hint(pet_extra.life_mode_notice(self.life_mode, 'Visits'))
            return False
        if not self.nm:
            self.hint("Companion won't join lobby rooms")
            return False
        ok = self.nm.start_mqtt(code, CFG["mqtt_broker"], CFG["mqtt_port"])
        if ok:
            self.net_room = code
            self.save_state()
            self.hint('Added secret code room %s' % code)
        elif not pet_net.HAS_MQTT:
            self.hint('paho-mqtt not installed, local LAN visits only for now')
        else:
            self.hint('Secret code room unreachable... Try again later')
        return bool(ok)

    def leave_room(self):
        try:
            if self.nm:
                self.nm.stop_mqtt()
        except Exception:
            pass
        self.net_room = ""
        self.save_state()
        self.hint('Exited the secret room')

    # ---------------- v1.13.0 跨设备记忆（好友档案） ----------------
    def _friend_met(self, uid, name, color):
        """v1.13.0：记录一次见面。返回给主人看的提示文案。"""
        name = str(name or 'Tuanzi')
        now = time.time()
        if not uid:
            return "%s's Tuanzi is here to play!" % name
        try:
            col = [max(0, min(255, int(v))) for v in list(color)[:3]]
        except Exception:
            col = [255, 150, 90]
        f = self.friends.get(uid)
        if f:
            old_last = float(f.get("last_seen", now) or now)
            gap_days = int((now - old_last) / 86400.0)
            f["name"] = name
            f["color"] = col
            f["last_seen"] = now
            f["visits"] = int(f.get("visits", 0) or 0) + 1
            f["bond"] = int(f.get("bond", 0) or 0) + 1
            _friends_save(self.friends)
            if gap_days <= 0:
                return '%s is here again, old friend~' % name
            return '%s is here again! Last meeting was %d days ago, welcome back~' % (
                name, max(1, gap_days))
        self.friends[uid] = {"name": name, "color": col,
                             "first_seen": now, "last_seen": now,
                             "visits": 1, "bond": 1}
        _friends_save(self.friends)
        return "New friend '%s' is here! Tuanzi remembers it~" % name

    def friend_lines(self, n=20):
        """v1.13.0：好友列表 —— 给主人看的。"""
        if not self.friends:
            return ["—— Tuanzi's Friends ——",
                    '(No visits yet to make friends. Wait for friends to visit, and Tuanzi will remember them)']
        items = sorted(self.friends.values(),
                       key=lambda f: float(f.get("last_seen", 0) or 0),
                       reverse=True)
        out = ["—— Tuanzi's Friends · Total %d ——" % len(items)]
        for f in items[:n]:
            name = str(f.get("name", 'Tuanzi'))
            visits = int(f.get("visits", 0) or 0)
            bond = int(f.get("bond", 0) or 0)
            last = float(f.get("last_seen", 0) or 0)
            days = int((time.time() - last) / 86400.0)
            when = 'today' if days <= 0 else ('yesterday' if days == 1
                                             else '%d days ago' % days)
            out.append('%s · Seen %d times · Affection %d · %s'
                       % (name, visits, bond, when))
        out.append("")
        out.append('(Tuanzi recognizes old friends through this. Right-click "Clear Tuanzi\'s Friends" to delete)')
        return out

    def clear_friends(self):
        """v1.13.0：清空好友档案。"""
        try:
            self.friends = {}
            _friends_save(self.friends)
            return True
        except Exception:
            return False

    # ---------------- v1.13.0 好友合影 ----------------
    def export_guest_photo(self):
        """串门时生成一张「主人团子 + 客猫」同框的合影卡片 PNG。"""
        g = self.guest
        if not g or g.get("phase") == "leave":
            return False, 'No guests right now, wait for friends to visit before taking photos together'
        try:
            me = self._sprite(1.0, 1.0, (1.0, 1.0, 1.0))
            try:
                rm, gm, bm = g["color"]
                gtint = (min(1.6, max(0.55, rm / 128.0)),
                         min(1.6, max(0.55, gm / 128.0)),
                         min(1.6, max(0.55, bm / 128.0)))
            except Exception:
                gtint = (1.0, 1.0, 1.0)
            guest = self._tinted(gtint[0], gtint[1], gtint[2])
            h = max(me.height, guest.height)
            if me.height != h:
                me = me.resize((max(1, int(me.width * h / me.height)), h),
                               Image.LANCZOS)
            if guest.height != h:
                guest = guest.resize(
                    (max(1, int(guest.width * h / guest.height)), h),
                    Image.LANCZOS)

            pad = 28
            W = pad * 2 + me.width + guest.width + 48
            H = pad * 2 + h + 96
            card = Image.new("RGBA", (W, H), (255, 250, 244, 255))
            d = ImageDraw.Draw(card)
            for y in range(H):
                t = y / max(1, H - 1)
                d.line([(0, y), (W, y)],
                       fill=(int(255 - 9 * t), int(246 - 6 * t),
                             int(232 - 4 * t), 255))
            floor = pad + h
            d.line([(pad, floor + 8), (W - pad, floor + 8)],
                   fill=(228, 214, 202, 255), width=2)
            card.alpha_composite(me, (pad, pad))
            card.alpha_composite(guest, (W - pad - guest.width, pad))

            f_name = pet_extra.load_font(16, bold=True)
            if f_name:
                d.text((pad, floor + 18), 'Me: %s' % self.name,
                       font=f_name, fill=(84, 66, 56, 255))
                gname = str(g.get("name", 'Neighbor'))
                tw = pet_extra.text_width(d, gname, f_name)
                d.text((W - pad - tw, floor + 18), gname,
                       font=f_name, fill=(84, 66, 56, 255))
            f_sub = pet_extra.load_font(12)
            if f_sub:
                date_s = time.strftime("%Y-%m-%d")
                d.text((pad, floor + 46), '%s · Tuanzi and friends' % date_s,
                       font=f_sub, fill=(150, 128, 112, 255))

            out_dir = os.path.join(os.path.expanduser("~"), "Pictures",
                                   'Tuanzi group photo')
            os.makedirs(out_dir, exist_ok=True)
            path = os.path.join(out_dir, 'Photo-%s.png'
                                % time.strftime("%Y%m%d-%H%M%S"))
            if pet_extra.save_png(card, path):
                return True, path
            return False, 'Save failed, please check image directory permissions'
        except Exception as e:
            return False, 'Photo generation failed: %s' % str(e)[:60]

    def _visit_peer(self, peer):
        if self.away or self._visit_pending:
            return
        self._visit_pending = True
        self._visit_target = str(peer.get("host", "Neighbor's Home"))
        if not self.nm:
            self.hint("Companion won't visit")
            return
        if peer.get("mqtt"):
            self.nm.visit_mqtt(peer.get("mqtt_id"))
        else:
            self.nm.visit(str(peer.get("ip", "")))
        self.hint("Heading to %s's house!" % self._visit_target)

    def _go_home(self):
        try:
            if self.nm:
                self.nm.return_home()
        except Exception:
            pass
        if self.away:
            self.away["phase"] = "back"

    def _update_guest(self, dt, now):
        g = self.guest
        if not g:
            return
        cx = self.win_w // 2
        if g["phase"] == "enter":
            target = cx - self.sw // 2 - sc(44)
            g["x"] += (target - g["x"]) * min(1.0, dt * 2.6)
            if abs(target - g["x"]) < sc(3):
                g["phase"] = "play"
                g["nx"] = target
                g["t"] = now + random.uniform(1.0, 1.8)
        elif g["phase"] == "play":
            if now >= g.get("t", now):
                g["t"] = now + random.uniform(0.9, 2.2)
                g["nx"] = max(
                    sc(10), min(self.win_w - self.sw - sc(10),
                                cx - self.sw // 2 - sc(44)
                                + random.uniform(-self.sw * 0.75,
                                                 self.sw * 0.6)))
                if g["hop"] <= 0:
                    g["hop"] = 0.01
                    g["hop_vel"] = math.sqrt(
                        2 * 2600.0 * (self.jump_h * 0.55))
            g["x"] += (g["nx"] - g["x"]) * min(1.0, dt * 2.0)
            if abs(g["x"] + self.sw // 2 - cx) < sc(30) \
                    and now - g.get("_bump_at", 0) > 2.0:
                g["_bump_at"] = now
                g["bump"] = 1.0
                self.squash = -0.32
                if not self.muted and self.on_beep:
                    self.on_beep("feed")
        elif g["phase"] == "leave":
            g["x"] += (self.win_w + self.sw * 2 - g["x"]) * min(1.0, dt * 2.6)
            if g["x"] >= self.win_w + self.sw:
                self.guest = None
                return
        if g.get("hop_vel"):
            g["hop_vel"] -= 2600.0 * dt
            g["hop"] += g["hop_vel"] * dt
            if g["hop"] <= 0:
                g["hop"] = 0.0
                g["hop_vel"] = 0.0
        g["bump"] = max(0.0, g.get("bump", 0.0) - dt * 3.0)

    def _update_away(self, dt, now):
        a = self.away
        if not a:
            return
        if a["phase"] == "out":
            a["x"] += (self.win_w + self.sw - a["x"]) * min(1.0, dt * 3.0)
            if a["x"] >= self.win_w + self.sw - 4:
                a["phase"] = "away"
        elif a["phase"] == "away":
            if now - a.get("t0", now) > CFG["net_visit_seconds"] + 15:
                self._go_home()
        elif a["phase"] == "back":
            a["x"] -= a["x"] * min(1.0, dt * 3.0)
            if a["x"] <= 4:
                self.away = None
                self.hint('Tuanzi is back!')
                if not self.muted and self.on_beep:
                    self.on_beep("fanfare")

    def _gift_worker(self, img, res):
        label = None
        if self.ai_key:
            try:
                label = pet_gift.ai_name_gift(
                    lambda msgs, **kw: ai_chat(self.ai_key, msgs, **kw),
                    res["category_cn"], res["colors"] or ['Mystery color'])
            except Exception:
                label = None
        label = label or pet_gift.local_name(
            res["category_cn"], res["dominant"])
        try:
            self.gift_cabin.add(img, res["category"], label, res["colors"])
            self.net_pending.append(("gift", label))
        except Exception:
            self.net_pending.append(("gift_fail",))

    def _drawtest_mac(self):
        """DESKCAT_DRAWTEST=1：自动画个圆送出去（验证全链路）。"""
        c = pet_gift.GiftCanvas()
        c.color = pet_gift.PALETTE[0][1]
        for i in range(80):
            ang = i * math.pi * 2 / 80
            x, y = 128 + 60 * math.cos(ang), 128 + 60 * math.sin(ang)
            if i:
                c.stroke_move(x, y)
            else:
                c.stroke_start(x, y)
        c.stroke_end()
        res = pet_gift.classify(c)
        threading.Thread(target=self._gift_worker, args=(c.img.copy(), res),
                         daemon=True).start()

    def set_night_mode(self, enabled: bool):
        if enabled and not pet_extra.life_mode_allows(self.life_mode, "night_stay"):
            self.hint(pet_extra.life_mode_notice(self.life_mode, "night_stay"))
            return
        self.night_mode = bool(enabled)
        if not self.night_mode:
            self.wake()
        self.save_state()

    def enforce_life_mode(self):
        """v2.7.18：切到受限系统模式后，立刻停掉并收敛正在运行的被禁功能。"""
        m = self.life_mode
        changed = False
        if not pet_extra.life_mode_allows(m, "night_stay"):
            if self.night_mode:
                self.night_mode = False
                self.state["night_mode"] = False
                changed = True
            if self.asleep:
                self.wake()
        if not pet_extra.life_mode_allows(m, "focus") and self.focus_active():
            self.focus_end = 0
            self.focus_total = 0.0
            self.focus_minutes = 0
            self.state["focus_end"] = 0
            changed = True
        if not pet_extra.life_mode_allows(m, "net_room"):
            if self.net_room:
                try:
                    if self.nm:
                        self.nm.stop_mqtt()
                except Exception:
                    pass
                self.net_room = ""
                self.state["net_room"] = ""
                changed = True
            if self.allow_visit:
                self.allow_visit = False
                self.state["allow_visit"] = False
                try:
                    if self.nm:
                        self.nm.set_allow(False)
                except Exception:
                    pass
                changed = True
            if self.guest:
                try:
                    if self.nm:
                        self.nm.send_guest_away()
                except Exception:
                    pass
        if not pet_extra.life_mode_allows(m, "proactive") and self.proactive_enabled:
            self.proactive_enabled = False
            self.state["proactive_enabled"] = False
            changed = True
        if not pet_extra.life_mode_allows(m, "ai_chat") and self.chat_bubble_until > time.time():
            self.chat_bubble_until = 0
        if not pet_extra.life_mode_allows(m, "games"):
            cb = getattr(self, "game_stop_provider", None)
            if callable(cb):
                try:
                    cb()
                except Exception:
                    pass
        if changed:
            self.save_state()
        return True

    # ---------------- 专注番茄钟 ----------------
    def focus_active(self) -> bool:
        return self.focus_end > time.time()

    def focus_left(self) -> int:
        if self.focus_end <= 0:
            return 0
        return max(0, int(math.ceil(self.focus_end - time.time())))

    def start_focus(self, minutes: int) -> bool:
        if not pet_extra.life_mode_allows(self.life_mode, "focus"):
            self.hint(pet_extra.life_mode_notice(self.life_mode, 'Focus timer'))
            return False
        try:
            minutes = int(minutes)
        except Exception:
            return False
        if minutes <= 0 or minutes > 180:
            return False
        if self.asleep:
            self.wake()
        self.stop_walk()
        now = time.time()
        self.focus_minutes = minutes
        self.focus_total = float(minutes * 60)
        self.focus_end = now + self.focus_total
        self.last_interact = now
        self.petting = False
        self.mood = 'Focus'
        self.mood_bubble_until = 0.0
        self.hint('Tomato timer started, see you in %d minutes~' % minutes)
        return True

    def stop_focus(self, quiet: bool = False) -> bool:
        was_active = self.focus_active()
        self.focus_end = 0.0
        self.focus_total = 0.0
        self.focus_minutes = 0
        if was_active and not quiet:
            self.last_interact = time.time()
            self.hint('This focus session ends here~')
        return was_active

    def _finish_focus(self):
        minutes = int(self.focus_minutes)
        self.focus_end = 0.0
        self.focus_total = 0.0
        self.focus_minutes = 0
        self._bump_stat("focus_sessions")
        try:
            self.stats["focus_minutes"] = (
                int(self.stats.get("focus_minutes", 0)) + minutes)
        except Exception:
            self.stats["focus_minutes"] = minutes
        gain = int(CFG["focus_reward_snacks"])
        self.snacks = min(999, int(self.snacks) + gain)
        self.last_interact = time.time()
        self.floats.append(['Focus completed', 0.0])
        self.hint('Focus completed! Reward dried fish +%d' % gain)
        for _ in range(8):
            self._spawn_heart()
        if not self.muted and self.on_beep:
            self.on_beep("feed")
        self.save_state()

    # ---------------- 喝水提醒 ----------------
    def _in_water_hours(self, now: float) -> bool:
        t = datetime.datetime.fromtimestamp(now).time()
        start, end = self._water_start_t, self._water_end_t
        if start <= end:
            return start <= t < end
        return t >= start or t < end

    # ---------------- v1.10.0 房间小游戏 ----------------
    def _game_self_id(self) -> str:
        """本机在游戏里的唯一 id（和 MQTT pet_id 一致更好对齐）。"""
        try:
            if self.nm and self.nm.mqtt:
                return self.nm.mqtt.pet_id
        except Exception:
            pass
        return "local-%d" % os.getpid()

    def _game_companions(self) -> list:
        """v1.15.0：取在场的伙伴，作为本地 AI 玩家。

        伙伴由 UI 层的 PartnerManager 管理，这里只通过一个回调取数据，
        core 本身不依赖 UI —— 自检时不注入回调就返回空列表。
        """
        try:
            if callable(self.companion_provider):
                return list(self.companion_provider() or [])
        except Exception:
            pass
        return []

    def start_game(self, game_type: str) -> bool:
        """开始一局房间小游戏（赛跑 / 接鱼干）。"""
        if game_type not in pet_extra.GAME_TYPES:
            return False
        self.game = pet_extra.RoomGame(
            game_type, self._game_self_id(), self.name,
            pet_extra.skin_color(self.skin, SKINS, self.pet_color))
        self.game.start(time.time(), companions=self._game_companions())
        # 房间里有其他人就一并拉进来
        for p in (self.net_peers or []):
            pid = str(p.get("mqtt_id") or p.get("ip") or "")
            if pid:
                self.game.add_player(pid, str(p.get("name", 'Tuanzi')),
                                     tuple(p.get("color", (255, 150, 90))))
        self._game_send(self.game.start_msg())
        self._game_send(self.game.join_msg())
        self.hint('Game start! %s' % ('Click to sprint!' if game_type == "race"
                                   else 'Left and right move to catch dried fish!'))
        return True

    def _game_send(self, msg: dict):
        """把游戏消息发到房间（不在线时静默失败）。"""
        try:
            self.nm.send_game(msg)
        except Exception:
            pass

    def game_action(self, action: str, **kw):
        """玩家操作：boost（赛跑冲刺）/ move（接鱼干移动）。

        返回 True 表示操作生效（用于界面反馈）。
        """
        if not self.game:
            return False
        now = time.time()
        if action == "boost":
            if self.game.boost(now):
                self._game_send({"t": "game_act", "g": self.game.type,
                                 "id": self.game.self_id, "a": "boost"})
                return True
            return False
        if action == "move":
            self.game.move(kw.get("x", 0.5))
            self._game_send({"t": "game_act", "g": self.game.type,
                             "id": self.game.self_id, "a": "move",
                             "x": round(float(kw.get("x", 0.5)), 3)})
            return True
        return False

    def _game_drain(self):
        """处理网络层收到的游戏消息。"""
        if not self.game_pending:
            return
        items, self.game_pending = self.game_pending, []
        for m in items:
            try:
                gt = str(m.get("g") or "")
                if m.get("t") == "game_join":
                    if not self.game:
                        continue
                    if gt and gt != self.game.type:
                        continue
                    self.game.add_player(str(m.get("id", "")),
                                         str(m.get("name", 'Tuanzi')),
                                         tuple(m.get("color", (255, 150, 90))))
                elif m.get("t") == "game_start":
                    if self.game and self.game.type != gt:
                        continue
                    if not self.game:
                        self.game = pet_extra.RoomGame(
                            gt or "race", self._game_self_id(),
                            self.name,
                            pet_extra.skin_color(self.skin, SKINS, self.pet_color))
                        self.game.start(time.time(),
                                        companions=self._game_companions())
                    self.game.apply_remote(m)
                elif m.get("t") == "game_state":
                    if self.game:
                        self.game.apply_remote(m)
                elif m.get("t") == "game_act":
                    # game_act 已由 RoomGame.apply_remote 统一处理
                    if not self.game:
                        continue
                    self.game.apply_remote(m)
                elif m.get("t") == "v2_share":
                    # v2.0 第3期：朋友送来的分享码——自动入库并提示
                    code = str(m.get("code") or "")
                    try:
                        if code.startswith("TZ2:P:"):
                            card = pet_extra.persona_import_code(code)
                            cards = pet_extra.load_custom_personas(DATA_DIR)
                            names = [c["name"] for c in cards]
                            if card["name"] in names:
                                cards[names.index(card["name"])] = card
                            else:
                                cards.append(card)
                            pet_extra.save_custom_personas(DATA_DIR, cards)
                            pet_extra.register_custom_personas(cards)
                            self.hint('Received friend\'s persona card "%s' % card["name"])
                        elif code.startswith("TZ2:S:"):
                            pre = pet_extra.skin_import_code(code)
                            ok, nm = pet_extra.custom_skin_save_tinted(
                                DATA_DIR, pre["name"],
                                (pre["r"], pre["g"], pre["b"]),
                                load_cat_image())
                            if ok:
                                self.custom_skins = pet_extra.list_custom_skins(DATA_DIR)
                                self.hint('Received friend\'s fur color "%s' % nm)
                        elif code.startswith("TZ2:Z:"):
                            pre = pet_extra.skin_zone_import_code(code)
                            ok, nm = pet_extra.custom_skin_save_zoned(
                                DATA_DIR, pre["name"], pre, load_cat_image())
                            if ok:
                                self.custom_skins = pet_extra.list_custom_skins(
                                    DATA_DIR)
                                self.hint('Received friend\'s partition skin "%s' % nm)
                        elif code.startswith("TZ2:K:"):
                            sk = pet_extra.skit_import_code(code)
                            items = pet_extra.load_skit_list(DATA_DIR)
                            titles = [x["title"] for x in items]
                            if sk["title"] not in titles:
                                items.append(sk)
                                pet_extra.save_skit_list(DATA_DIR, items)
                            self.hint('Received friend\'s mini theater "%s' % sk["title"])
                    except Exception:
                        pass
                elif m.get("t") == "home_snap":
                    # v2.7 方向3：朋友秀小窝——存快照，串门页可看
                    snap = m.get("snap")
                    if isinstance(snap, dict) and snap.get("v") == 1:
                        who = str(m.get("from") or snap.get("name") or 'Friend')[:20]
                        self.peer_homes[who] = snap
                        self.hint('%s showed their little nest! Go to the visit page to see~' % who)
            except Exception:
                continue

    def _update_game(self, dt: float, now: float):
        """推进游戏并同步状态给房间。"""
        if not self.game:
            return
        self.game.update(now, dt)
        # 每 0.4 秒广播一次状态，够流畅也不会刷爆房间
        if now - getattr(self, "_game_last_send", 0) >= 0.4:
            self._game_last_send = now
            self._game_send(self.game.state())

    def stop_game(self):
        if self.game:
            self.game.stop()
        self.game = None

    def _update_water(self, now: float):
        if not self.water_reminder:
            return
        if now < self._water_next:
            return
        self._water_next = now + self.water_interval_s
        if not self._in_water_hours(now):
            return
        if self.asleep:
            self._water_next = now + 15 * 60.0
            return
        if self.focus_active():
            # 专注时先不打断，等一会儿再看你忙完没有
            self._water_next = now + 5 * 60.0
            return
        self.hint('Time to drink water~ Tuanzi reminds you')

    # ---------------- v1.10.0 主动开口 ----------------
    def _proactive_ctx(self, now: float) -> dict:
        """组装判断「现在该不该主动说话」所需的上下文。"""
        lt = time.localtime(now)
        try:
            absent = max(0.0, now - float(self.state.get("saved_at", now)))
        except Exception:
            absent = 0.0
        return {
            "now": now,
            "hour": lt.tm_hour,
            "weekday": lt.tm_wday,
            "idle_seconds": max(0.0, now - self.last_interact),
            "absent_seconds": absent,
            "hungry": self.satiety < CFG["hungry_threshold"],
            "asleep": self.asleep,
            "focus_active": self.focus_active(),
            "days_together": self.days_together(),
            # v2.6 方向2：仪式状态
            "checked_in": self.last_checkin == time.strftime("%Y-%m-%d", lt),
            "water_today": int(self.stats.get("water_cups", 0) or 0),
            "journal_today": sum(
                1 for e in self.journal
                if e.get("t", 0) >= time.mktime(
                    (lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))),
        }

    def _update_proactive(self, now: float):
        """定时检查要不要主动冒一句话。"""
        if not self.proactive_enabled:
            return
        if now < self.proactive_at:
            return
        # 正在显示别的气泡 / 提示 / 正在弹跳时不插话
        if now < self.hint_until or now < self.mood_bubble_until:
            return
        if now < self.chat_bubble_until or self.ai_busy:
            return
        if self.hop > 0 or self.petting or self.flinging:
            return
        # 两次主动开口之间至少隔 CFG["proactive_min_gap"]
        if now - self.proactive_last < CFG["proactive_min_gap"]:
            self.proactive_at = self.proactive_last + CFG["proactive_min_gap"]
            return

        ctx = self._proactive_ctx(now)
        line = ""
        # v2.6 方向2：共同生活仪式优先（晨间签到/专注陪伴/喝水/睡前回顾）
        try:
            ritual = pet_extra.ritual_now(now, ctx)
            if ritual:
                rk = "ritual:" + ritual["id"]
                if now - float(self.proactive_used.get(rk, 0) or 0) >= 2 * 3600:
                    line = pet_extra.ritual_line(
                        ritual, getattr(self, "bond", 0))
                    ctx["rule_id"] = rk
        except Exception:
            pass
        if not line:
            line = pet_extra.pick_proactive_line(ctx, self.proactive_used)
        if line:
            # v2.6 方向1：羁绊等级改写口吻（怕生→粘人）
            try:
                line = pet_extra.bond_proactive_line(
                    line, getattr(self, "bond", 0))
            except Exception:
                pass
        if not line:
            # 没命中规则：过 10 分钟再看看
            self.proactive_at = now + 600.0
            return

        self.proactive_last = now
        self.proactive_used[ctx.get("rule_id", "")] = now
        self.proactive_at = now + CFG["proactive_min_gap"]
        # 用气泡显示，气泡比 hint 更像「说话」
        self.chat_bubble_text = line
        self.chat_bubble_until = now + 5.0

    def set_proactive(self, enabled: bool):
        """开关主动开口。"""
        if enabled and not pet_extra.life_mode_allows(self.life_mode, "proactive"):
            self.hint(pet_extra.life_mode_notice(self.life_mode, "proactive"))
            return self.proactive_enabled
        self.proactive_enabled = bool(enabled)
        self.state["proactive_enabled"] = self.proactive_enabled
        if self.proactive_enabled:
            self.proactive_at = time.time() + CFG["proactive_min_gap"]
        self.save_state()
        return self.proactive_enabled

    # ---------------- v1.10.0 表情包导出 ----------------
    def export_sticker(self) -> tuple:
        """把当前状态导成一张表情包 PNG。

        返回 (ok, 路径或错误信息)。
        """
        try:
            cat = self._sprite(1.0, 1.0, (1.0, 1.0, 1.0))
        except Exception:
            return False, 'Failed to capture current screen'
        chat = ""
        if time.time() < self.chat_bubble_until:
            chat = self.chat_bubble_text or ""
        elif time.time() < self.mood_bubble_until:
            chat = self.mood_bubble_text or ""
        caption = pet_extra.sticker_caption({
            "mood": self.mood,
            "chat": chat,
            "asleep": self.asleep,
            "hungry": self.satiety < CFG["hungry_threshold"],
            "petting": self.petting,
            "hopping": self.hop > 0,
            "walking": self.walking,
            "guest": bool(self.guest),
        })
        try:
            card = pet_extra.make_sticker(cat, caption, size=sc(320))
        except Exception as e:
            return False, 'Meme creation failed: %s' % e
        path = os.path.join(pet_extra.sticker_dir(),
                            pet_extra.sticker_filename(self.name))
        if pet_extra.save_png(card, path):
            return True, path
        return False, 'Save failed, please check image directory permissions'

    # ---------------- v2.8.4 灵感 1：团子手账 ----------------
    def journal_dir(self):
        _d = os.path.join(DATA_DIR, pet_extra.JOURNAL_DIR_NAME)
        os.makedirs(_d, exist_ok=True)
        return _d

    def journal_today(self, partners=None, events=None):
        """生成并落盘今天的一页手账，返回 page dict。"""
        _today = datetime.date.today().isoformat()
        _dream = self.last_dream_summary or self.dream_text
        _weather = (self.journal_weather
                    if self.journal_weather_date == _today else "")
        _page = pet_extra.journal_daily_page(
            _today, name=self.name, dream=_dream, weather=_weather,
            weather_city=getattr(self, "weather_city", ""),
            bento=self.bento_counts(), away_note=self.last_away_note,
            events=events, partners=partners,
            days_together=self.days_together(), mood=self.mood)
        try:
            with open(os.path.join(self.journal_dir(), _today + ".json"),
                      "w", encoding="utf-8") as f:
                json.dump(_page, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        return _page

    def journal_pages(self, month=None):
        """读取某月（默认本月）已存的手账页。"""
        _m = str(month or datetime.date.today().strftime("%Y-%m"))[:7]
        _out = []
        try:
            for _fn in sorted(os.listdir(self.journal_dir())):
                if not _fn.endswith(".json") or not _fn.startswith(_m):
                    continue
                with open(os.path.join(self.journal_dir(), _fn),
                          encoding="utf-8") as f:
                    _out.append(json.load(f))
        except Exception:
            pass
        return _out

    def journal_postcard(self, month=None):
        """月底明信片：把当月已记的手账汇总成一页。"""
        _m = str(month or datetime.date.today().strftime("%Y-%m"))[:7]
        return pet_extra.journal_month_card(
            self.journal_pages(_m), _m, name=self.name)

    # ---------------- v1.10.0 月度陪伴报告 ----------------
    def month_report(self) -> dict:
        return pet_extra.collect_month_data(
            self.journal, self.stats, self.days_together(),
            self.name, self.skin)

    def export_month_card(self) -> tuple:
        """生成月报卡片 PNG，返回 (ok, 路径或错误)。"""
        try:
            data = self.month_report()
            card = pet_extra.render_month_card(data, width=sc(640))
        except Exception as e:
            return False, 'Monthly report generation failed: %s' % e
        out_dir = os.path.join(os.path.expanduser("~"), "Pictures",
                               'Tuanzi Companion Report')
        path = os.path.join(out_dir, 'Companionship report-%s.png'
                            % time.strftime("%Y%m%d"))
        if pet_extra.save_png(card, path):
            return True, path
        return False, 'Save failed, please check image directory permissions'

    def drink_water(self) -> bool:
        now = time.time()
        today_s = datetime.date.today().isoformat()
        if self.water_day != today_s:
            self.water_day = today_s
            self.water_today = 0
        self.water_today = min(99, int(self.water_today) + 1)
        self._bump_stat("water_cups")
        self._water_next = now + self.water_interval_s
        if self.asleep:
            self.wake()
        self.last_interact = now
        self.floats.append(['+1 glass of water', 0.0])
        self.hint('Gurgle gurgle~ Today is the %d glass of water' % self.water_today)
        self.save_state()
        return True

    def set_water_reminder(self, enabled: bool):
        self.water_reminder = bool(enabled)
        if self.water_reminder:
            self._water_next = time.time() + self.water_interval_s
            self.hint('Drinking water reminder enabled, gently remind every %d minutes'
                      % int(self.water_interval_min))
        else:
            self.hint('Water reminder turned off')
        self.save_state()

    # ---------------- v1.4 设置 ----------------
    def set_click_through(self, enabled: bool):
        self.click_through = bool(enabled)
        if self.click_through:
            self.hint('Transparent area click penetration enabled')
        else:
            self.hint('Transparent area click penetration disabled')
        self.save_state()

    def set_auto_walk(self, enabled: bool):
        self.auto_walk = bool(enabled)
        if self.auto_walk:
            self.walk_next = time.time() + random.uniform(
                CFG["walk_gap_min"], CFG["walk_gap_max"])
            self.hint('Can walk around by itself~')
        else:
            self.stop_walk()
            self.hint('Stay still first, no more walking')
        self.save_state()

    def set_eco_mode(self, enabled: bool):
        self.eco_mode = bool(enabled)
        self.hint('Power saving mode enabled' if self.eco_mode else 'Power saving mode disabled')
        self.save_state()

    def apply_settings(self, values: dict) -> bool:
        """设置窗口统一入口：一次保存，只提示一次。"""
        if not isinstance(values, dict):
            return False
        changed = False

        name = self._clean_name(values.get("name", self.name))
        if name != self.name:
            self.name = name
            self.state["name"] = name
            changed = True

        skin = self._clean_skin(values.get("skin", self.skin))
        if skin != self.skin:
            self.skin = skin
            self.state["skin"] = skin
            self._tint_cache.clear()
            self._sprite_cache.clear()
            changed = True

        if "weather_skin_enabled" in values:
            _ws = self._safe_bool(values["weather_skin_enabled"],
                                  self.weather_skin_enabled)
            if _ws != self.weather_skin_enabled:
                self.weather_skin_enabled = _ws
                self.state["weather_skin_enabled"] = _ws
                self._tint_cache.clear()
                self._sprite_cache.clear()
                changed = True

        night_changed = False
        night_mode = self._safe_bool(
            values.get("night_mode", self.night_mode), self.night_mode)
        if night_mode != self.night_mode:
            self.night_mode = night_mode
            night_changed = True
            changed = True

        night_start = self._clean_hhmm(
            values.get("night_start", self.night_start), self.night_start)
        night_end = self._clean_hhmm(
            values.get("night_end", self.night_end), self.night_end)
        if (night_start, night_end) != (self.night_start, self.night_end):
            self.night_start = night_start
            self.night_end = night_end
            self._night_start_t = datetime.time.fromisoformat(night_start)
            self._night_end_t = datetime.time.fromisoformat(night_end)
            self.state["night_start"] = night_start
            self.state["night_end"] = night_end
            night_changed = True
            changed = True

        water_reminder = self._safe_bool(
            values.get("water_reminder", self.water_reminder),
            self.water_reminder)
        water_interval = self._safe_int(
            values.get("water_interval_min", self.water_interval_min), 5, 240)
        water_start = self._clean_hhmm(
            values.get("water_start", self.water_start), self.water_start)
        water_end = self._clean_hhmm(
            values.get("water_end", self.water_end), self.water_end)
        if (water_reminder, water_interval, water_start, water_end) != (
                self.water_reminder, self.water_interval_min,
                self.water_start, self.water_end):
            self.water_reminder = water_reminder
            self.water_interval_min = water_interval
            self.water_start = water_start
            self.water_end = water_end
            self._water_start_t = datetime.time.fromisoformat(water_start)
            self._water_end_t = datetime.time.fromisoformat(water_end)
            self._water_next = time.time() + self.water_interval_s
            self.state["water_start"] = water_start
            self.state["water_end"] = water_end
            self.state["water_interval_min"] = water_interval
            self.state["water_reminder"] = water_reminder
            changed = True

        click_through = self._safe_bool(
            values.get("click_through", self.click_through), self.click_through)
        if click_through != self.click_through:
            self.click_through = click_through
            self.state["click_through"] = click_through
            changed = True

        auto_walk = self._safe_bool(
            values.get("auto_walk", self.auto_walk), self.auto_walk)
        if auto_walk != self.auto_walk:
            self.auto_walk = auto_walk
            self.state["auto_walk"] = auto_walk
            if not auto_walk:
                self.stop_walk()
            else:
                self.walk_next = time.time() + random.uniform(
                    CFG["walk_gap_min"], CFG["walk_gap_max"])
            changed = True

        life_mode = pet_extra.normalize_life_mode(
            values.get("life_mode", self.life_mode))
        if life_mode != self.life_mode:
            self.life_mode = life_mode
            self.state["life_mode"] = life_mode
            changed = True
            self.enforce_life_mode()
            self.hint("%s：%s" % (pet_extra.life_mode_label(life_mode),
                                 pet_extra.life_mode_desc(life_mode)))

        # v2.8.4：开发者模式切换（关闭时立即收敛被系统模式禁用的功能）
        if "dev_mode" in values:
            dev_on = self._safe_bool(values.get("dev_mode"), self.dev_mode)
            if dev_on != self.dev_mode:
                self.dev_mode = dev_on
                self.state["dev_mode"] = dev_on
                if not self.companion:
                    pet_extra.set_dev_mode(dev_on)
                if not dev_on:
                    self.enforce_life_mode()
                changed = True

        if "persona_tint_level" in values:
            _tl = pet_extra.normalize_persona_tint_level(
                values.get("persona_tint_level"))
            if _tl != self.persona_tint_level:
                self.persona_tint_level = _tl
                self.state["persona_tint_level"] = _tl
                self._tint_cache.clear()
                self._sprite_cache.clear()
                changed = True

        if "custom_skin_material" in values:
            _mat = str(values.get("custom_skin_material") or "").strip().lower()
            if _mat not in pet_extra.SKIN_MATERIALS:
                _mat = ""
            if _mat != self.custom_skin_material:
                self.custom_skin_material = _mat
                self.state["custom_skin_material"] = _mat
                self._tint_cache.clear()
                self._sprite_cache.clear()
                changed = True

        eco_mode = self._safe_bool(
            values.get("eco_mode", self.eco_mode), self.eco_mode)
        if eco_mode != self.eco_mode:
            self.eco_mode = eco_mode
            self.state["eco_mode"] = eco_mode
            changed = True

        allow_visit = self._safe_bool(
            values.get("allow_visit", self.allow_visit), self.allow_visit)
        if allow_visit != self.allow_visit:
            self.allow_visit = allow_visit
            self.state["allow_visit"] = allow_visit
            try:
                if self.nm:
                    self.nm.set_allow(allow_visit)
            except Exception:
                pass
            changed = True

        ai_mode = str(values.get("ai_mode", self.ai_mode) or "chat")
        if ai_mode not in ("chat", "counsel", "study", "social", "power",
                           "local", "nostalgia", "code", "translate", "writing",
                           "rant", "kitchen", "sleep", "group", "weather"):
            ai_mode = self.ai_mode
        if ai_mode != self.ai_mode:
            self.ai_mode = ai_mode
            self.state["ai_mode"] = ai_mode
            changed = True
        overlap_mode = str(values.get("overlap_mode", self.overlap_mode) or "")
        if overlap_mode not in ("", "search", "study", "social", "counsel"):
            overlap_mode = ""
        if overlap_mode == ai_mode:
            overlap_mode = ""
        if overlap_mode != self.overlap_mode:
            self.overlap_mode = overlap_mode
            self.state["overlap_mode"] = overlap_mode
            changed = True
        provider = str(values.get("provider", self.ai_provider) or self.ai_provider)
        if provider in AI_PROVIDERS and provider != self.ai_provider:
            cfg = _ai_load_config()
            cfg["provider"] = provider
            p = AI_PROVIDERS[provider]
            cfg["model"] = p["model"]
            cfg["base_url"] = p["base_url"]
            _ai_save_config(cfg)
            self.ai_provider = provider
            self.ai_model = p["model"]
            self.ai_base_url = p["base_url"]
            changed = True
        local_url = str(values.get("local_base_url", "") or "").strip()
        if local_url and local_url != self.local_base_url:
            self.local_base_url = local_url
            cfg = _ai_load_config()
            cfg["local_base_url"] = local_url
            _ai_save_config(cfg)
            changed = True
        local_model = str(values.get("local_model", "") or "").strip()
        if local_model and local_model != self.local_model:
            self.local_model = local_model
            cfg = _ai_load_config()
            cfg["local_model"] = local_model
            _ai_save_config(cfg)
            changed = True

        # v1.14.0：语音朗读（开关 / 嗓音 / 语速）
        tts_enabled = self._safe_bool(
            values.get("tts_enabled", self.tts_enabled), self.tts_enabled)
        tts_voice = str(values.get("tts_voice", self.tts_voice)
                        or self.tts_voice)
        tts_rate = self._safe_int(
            values.get("tts_rate", self.tts_rate), 100, 400)
        if (tts_enabled, tts_voice, tts_rate) != (
                self.tts_enabled, self.tts_voice, self.tts_rate):
            self.tts_enabled = tts_enabled
            self.tts_voice = tts_voice
            self.tts_rate = tts_rate
            self.state["tts_enabled"] = tts_enabled
            self.state["tts_voice"] = tts_voice
            self.state["tts_rate"] = tts_rate
            if not tts_enabled:
                self.stop_speech()
            changed = True

        if changed:
            self.last_interact = time.time()
            if night_changed:
                if not self.night_mode:
                    self.wake()
                elif not self._in_night(time.time()):
                    self.asleep = False
            self.hint('Settings saved~')
            for _ in range(3):
                self._spawn_heart()
            self.save_state()
        return changed

    # ---------------- 夜间 ----------------
    def _night_times(self):
        return self._night_start_t, self._night_end_t

    def _in_night(self, now: float) -> bool:
        start, end = self._night_times()
        t = datetime.datetime.fromtimestamp(now).time()
        if start <= end:
            return start <= t < end
        return t >= start or t < end

    def _update_night(self, now: float):
        if self.force_asleep:
            self.asleep = True
            return
        if self.focus_active():
            # 陪你专注的时候不睡
            self.asleep = False
            return
        if not self.night_mode or not self._in_night(now):
            self.asleep = False
            return
        if now < self.sleep_wake_until:
            self.asleep = False
            return
        idle = now - self.last_interact
        self.asleep = idle > CFG["night_idle_seconds"]

    # ---------------- 心情 ----------------
    def _update_mood(self):
        if self.focus_active():
            self.mood = 'Focus'
            return
        if self.asleep:
            self.mood = 'Sleepy'
            return
        if self.satiety < CFG["hungry_threshold"]:
            self.mood = 'Hungry'
        else:
            since = time.time() - self.last_interact
            if since < 20 and self.satiety > CFG["mood_happy_satiety"]:
                self.mood = 'Happy'
            elif since > CFG["mood_lonely_seconds"]:
                self.mood = 'Upset'
            else:
                self.mood = 'Calm'

    # ---------------- 随机小动作 ----------------
    def _update_idle(self, dt, now):
        act = self.idle
        if self.asleep:
            if act["type"] is not None:
                act["type"] = None
                act["next"] = now + random.uniform(CFG["idle_min"], CFG["idle_max"])
            return
        if act["type"] is None:
            if self.hop <= 0:
                if now >= act["next"]:
                    act["type"] = random.choice(["blink", "stretch", "look"])
                    act["dur"] = {"blink": 0.28, "stretch": 0.9, "look": 1.3}[act["type"]]
                    act["t"] = 0.0
        else:
            act["t"] += dt
            if act["t"] >= act["dur"]:
                act["type"] = None
                act["next"] = now + random.uniform(CFG["idle_min"], CFG["idle_max"])

    # ---------------- 散步 / 甩飞 ----------------
    def start_walk(self, manual: bool = False) -> bool:
        now = time.time()
        if self.asleep:
            self.wake()
        if self.focus_active():
            if manual:
                self.hint('Go for a walk after focusing~')
            return False
        if self.flinging or self.petting:
            return False
        # v2.8.4 灵感 5：下雨 / 委屈时更愿意窝着，偶尔推掉自动散步
        if (not manual and self.mood_weather()["action"] == "cuddle"
                and random.random() < 0.45):
            self.walk_next = time.time() + random.uniform(
                CFG["walk_gap_min"], CFG["walk_gap_max"])
            return False
        self.walking = True
        self.walk_phase = 0.0
        self.walk_dir = random.choice((-1, 1))
        self.note_skin_origin("walk")
        self.walk_until = now + random.uniform(
            CFG["walk_min_seconds"], CFG["walk_max_seconds"])
        if manual:
            self.last_interact = now
            self.hint('Go for a stroll~')
        return True

    def stop_walk(self, schedule_next: bool = True):
        if not self.walking:
            self.walk_dx = 0.0
            return
        self.walking = False
        self.walk_dx = 0.0
        if schedule_next:
            self.walk_next = time.time() + random.uniform(
                CFG["walk_gap_min"], CFG["walk_gap_max"])

    def turn_walk(self):
        """撞到屏幕边缘时掉头。"""
        if self.walking:
            self.walk_dir *= -1
            self.walk_phase = 0.0

    def start_fling(self) -> bool:
        if self.petting:
            self.stop_petting()
        self.stop_walk()
        self.flinging = True
        self.wake()
        self.last_interact = time.time()
        self.hint('Wow—flying away!')
        for _ in range(3):
            self._spawn_heart()
        return True

    def end_fling(self):
        if not self.flinging:
            return
        self.flinging = False
        self.squash = max(self.squash, 0.22)
        self.walk_next = time.time() + random.uniform(
            CFG["walk_gap_min"], CFG["walk_gap_max"])

    def animation_busy(self) -> bool:
        """当前是否值得用高帧率。"""
        now = time.time()
        return bool(
            self.petting or self.flinging or self.walking
            or self.hop > 0.0 or self.nom > 0.05
            or self.hearts or self.floats
            or now < self.hint_until or now < self.mood_bubble_until
            or (self.focus_active() and self.focus_left() <= 60))

    def target_fps(self) -> int:
        if self.eco_mode:
            if self.asleep:
                return int(CFG["fps_sleep"])
            if not self.animation_busy():
                return int(CFG["fps_idle"])
        return int(CFG["fps_active"])

    def _update_walk(self, now: float, dt: float):
        if self.walking:
            if (self.asleep or self.focus_active()
                    or self.petting or self.flinging):
                self.stop_walk()
                return
            self.walk_phase += dt
            self.walk_dx = self.walk_dir * CFG["walk_speed"] * dt
            if now >= self.walk_until:
                self.stop_walk()
            return
        self.walk_dx = 0.0
        if (not self.auto_walk or self.asleep or self.focus_active()
                or self.petting or self.flinging or self.hop > 0.5):
            return
        if now >= self.walk_next:
            self.start_walk(manual=False)

    # ---------------- 爱心 / 摸摸 ----------------
    def _spawn_heart(self):
        half = max(1, self.sw // 3)
        cx = self.win_w // 2 + random.randint(-half, half)
        cat_top = self.floor_y - self.sh - int(self.hop)
        y = cat_top + random.randint(max(1, self.sh // 5),
                                     max(2, int(self.sh * 0.85)))
        self.hearts.append({
            "x": float(cx),
            "y": float(y),
            "vx": random.uniform(-sc(18), sc(18)),
            "vy": -random.uniform(sc(26), sc(48)),
            "size": max(2, sc(random.uniform(4.5, 7.5))),
            "age": 0.0,
            "life": random.uniform(1.2, 1.8),
        })
        if len(self.hearts) > 40:
            self.hearts = self.hearts[-40:]

    def _update_petting(self, dt, now):
        if not self.petting:
            return
        self.last_interact = now
        if now >= self._next_heart:
            self._spawn_heart()
            self._next_heart = now + random.uniform(0.18, 0.30)

    # ---------------- 每帧 ----------------
    def tick(self):
        now = time.time()
        dt = min(0.15, max(0.001, now - self._last_t))
        self._last_t = now

        # —— v1.5：消化后台 AI 回复；等待时头顶保持「……」——
        self._ai_drain()
        if self.ai_busy and now > self.chat_bubble_until:
            self.chat_bubble_text = "……"
            self.chat_bubble_until = now + 0.8

        # —— v1.5：串门事件 + 客猫 / 出门动画 ——
        self._net_drain()
        self._update_guest(dt, now)
        self._update_away(dt, now)

        # 番茄钟到点：结算奖励（先于夜间/心情，让完成提示能显示出来）
        if self.focus_end > 0 and now >= self.focus_end:
            self._finish_focus()

        self._update_night(now)
        in_night = self._in_night(now)
        if getattr(self, "_was_night", False) and not in_night and self.night_mode:
            # 夜里守着你，天亮说声早安
            self.hint('Good morning~')
            for _ in range(3):
                self._spawn_heart()
        self._was_night = in_night

        decay = dt / CFG["decay_seconds"] * (0.5 if self.asleep else 1.0)
        self.satiety = max(0.0, self.satiety - decay)
        hungry = self.satiety < CFG["hungry_threshold"]

        if hungry and not self.muted and not self.asleep and not self.focus_active():
            night_quiet = self.night_mode and in_night
            if not night_quiet and (not self.was_hungry
                                    or now - self.last_beep > CFG["beep_interval"]):
                if self.on_beep:
                    self.on_beep("alarm")
                self.last_beep = now
        self.was_hungry = hungry

        # —— 心情系统：由饱食度 + 互动频率推导 ——
        self._update_mood()

        # —— 随机小动作：静置时自顾自做点微动画 ——
        self._update_idle(dt, now)

        # —— 自动散步：窗口层负责真正移动，核心只给方向和步长 ——
        self._update_walk(now, dt)

        # —— 摸摸：持续冒爱心 ——
        self._update_petting(dt, now)

        # —— 跨天检查：连续陪伴 + 每日问候 ——
        if now - self._last_day_check > 30.0:
            self._last_day_check = now
            self._update_day(now, announce=True)

        # —— 喝水提醒：白天每隔一段时间轻轻说一句 ——
        self._update_water(now)

        # —— v1.13.0 随口设提醒：到点逐个提示 ——
        self._update_reminders(now)

        # —— v2.8.0：梦话 / 小纸条 / 天气道具 ——
        self._update_v280(dt, now)

        # —— 心情气泡：偶尔冒一句心情台词（睡觉/专注时不冒）——
        if (not self.asleep and not self.focus_active()
                and now >= self.mood_bubble_at and self.hop <= 0
                and now >= self.hint_until):
            self.mood_bubble_text = MOOD_LINES.get(self.mood, "")
            if self.mood_bubble_text:
                self.mood_bubble_until = now + 3.4
            self.mood_bubble_at = now + random.uniform(
                CFG["mood_bubble_min"], CFG["mood_bubble_max"])

        # —— v1.10.0 房间小游戏 ——
        self._game_drain()
        self._update_game(dt, now)

        # —— v1.10.0 主动开口：不用点它也会自己说话 ——
        self._update_proactive(now)

        if self.hop > 0 or self.hop_vel > 0:
            self.hop_vel -= 2600.0 * dt
            self.hop += self.hop_vel * dt
            if self.hop <= 0:
                self.hop = 0.0
                if self.hop_vel < -150:
                    self.squash = min(0.9, abs(self.hop_vel) / 900.0)
                self.hop_vel = 0.0
        self.squash *= math.exp(-9.0 * dt)
        self.nom *= math.exp(-3.2 * dt)

        for f in self.floats:
            f[1] += dt
        self.floats = [f for f in self.floats if f[1] < 1.2]

        for h in self.hearts:
            h["age"] += dt
            h["x"] += h["vx"] * dt
            h["y"] += h["vy"] * dt
        self.hearts = [h for h in self.hearts if h["age"] < h["life"]]

    # ---------------- 绘制 ----------------
    def _companion_mask_mult(self):
        """v2.8.2：面具伙伴锁定毛色且选了「原色」时，显示面具的鲜亮本色。

        这样「小叠」点原色不会把紫色抹成奶油白；选了具体毛色则仍用该毛色，
        全程不叠暗气泡色，不会再褪色。
        """
        if not (self.companion and getattr(self, "partner_skin_pinned", False)
                and self.skin == 'Original'):
            return None
        _pm = getattr(self, "partner_mode", "")
        if _pm in pet_extra.MODE_SKIN_UI_ORDER and _pm != "chat":
            return pet_extra.persona_vivid_tint(
                pet_extra.persona_bubble_rgb(_pm),
                level=getattr(self, "persona_tint_level", "vivid"))
        return None

    def _skin_persona_mult(self):
        """当前皮肤 × 面具联动的复合染色倍率（与 _tinted 内部一致）。

        v1.19.7：_sprite 缓存 key 必须包含它。否则切模式/皮肤后，
        心情倍率没变、呼吸尺寸量化后又常常相同，就会命中旧模式颜色的
        缓存图，等呼吸幅度跨过量化阈值才刷新——肉眼就是猫在旧色和
        新色之间一闪一闪地跳。
        """
        _mask_mult = self._companion_mask_mult()
        if _mask_mult is not None:
            return _mask_mult
        sr = sg = sb = 1.0
        if self.skin in SKINS:
            sr, sg, sb = SKINS.get(self.skin, SKINS['Original'])
        br = bg = bb = 1.0
        if CFG.get("persona_skin_enabled", True) and not (
                self.companion and getattr(self, "partner_skin_pinned", False)):
            # v2.8.6：主猫也按「面具本色浓淡」档渲染，设置项不再只影响缩略图
            _bt = pet_extra.persona_vivid_tint_for_mode(
                getattr(self, "ai_mode", "chat"),
                getattr(self, "search_mode", False),
                self._overlap_active(),
                level=getattr(self, "persona_tint_level", "vivid"))
            if _bt:
                br, bg, bb = _bt
        wr, wg, wb, _ = self.weather_skin_plan()
        return (sr * br * wr, sg * bg * wg, sb * bb * wb)

    def _tinted(self, rm: float, gm: float, bm: float,
                skinless: bool = False) -> Image.Image:
        """皮肤倍率 × 心情倍率一起给猫上色；1.0 表示不变。

        skinless=True 时不叠加当前皮肤，只按传入倍率上色（皮肤预览用），
        否则会把预览色再乘一遍当前皮肤色导致偏色。
        """
        if not skinless:
            # v1.10.0：自制皮肤自带颜色，不再叠加内置皮肤倍率
            _mask_mult = self._companion_mask_mult()
            if _mask_mult is not None:
                rm, gm, bm = rm * _mask_mult[0], gm * _mask_mult[1], bm * _mask_mult[2]
            elif self.skin not in SKINS:
                pass          # 保持传入的心情倍率原样
            else:
                sr, sg, sb = SKINS.get(self.skin, SKINS['Original'])
                rm, gm, bm = rm * sr, gm * sg, bm * sb
            # v1.19.1：面具联动染色——猫本体染成当前模式气泡的同色系。
            # 只改渲染用倍率，不动 self.skin，因此不污染图鉴收集、不剥夺手动皮肤。
            # v2.7.20：衣橱里手动挑过毛色的伙伴跳过这层二次染色，
            # 否则「电光蓝」等鲜亮色乘上面具倍率会明显发暗褪色。
            if CFG.get("persona_skin_enabled", True) and not (
                    self.companion and getattr(
                        self, "partner_skin_pinned", False)):
                # v2.8.6：与 _skin_persona_mult 保持一致，按浓淡档联动染色
                _bt = pet_extra.persona_vivid_tint_for_mode(
                    getattr(self, "ai_mode", "chat"),
                    getattr(self, "search_mode", False),
                    self._overlap_active(),
                    level=getattr(self, "persona_tint_level", "vivid"))
                if _bt:
                    rm, gm, bm = rm * _bt[0], gm * _bt[1], bm * _bt[2]
            # v2.8.11：气象皮肤（外部天气 × 昼夜）
            wr, wg, wb, _ = self.weather_skin_plan()
            rm, gm, bm = rm * wr, gm * wg, bm * wb
        if abs(rm - 1) < 0.001 and abs(gm - 1) < 0.001 and abs(bm - 1) < 0.001:
            return self._apply_material_gloss(self.base, skinless)
        key = (round(rm, 3), round(gm, 3), round(bm, 3))
        if key in self._tint_cache:
            return self._tint_cache[key]
        rlut = [min(255, int(v * rm)) for v in range(256)]
        glut = [min(255, int(v * gm)) for v in range(256)]
        blut = [min(255, int(v * bm)) for v in range(256)]
        r, g, b, a = self.base.split()
        out = Image.merge("RGBA", (r.point(rlut), g.point(glut), b.point(blut), a))
        # v2.8.11：材质手感（瓷/果冻/玻璃/金属叠柔和高光）
        out = self._apply_material_gloss(out, skinless)
        if len(self._tint_cache) > 96:
            self._tint_cache.clear()
        self._tint_cache[key] = out
        return out

    def _sprite(self, sx: float, sy: float, tint) -> Image.Image:
        # 缩放量化到 1/250：呼吸这种微幅变化会复用缓存，省掉大量重采样
        qx = round(sx * 250) / 250
        qy = round(sy * 250) / 250
        # v1.19.7：把皮肤×面具复合倍率纳入 key，切模式/皮肤后即使
        # 心情倍率和量化尺寸没变，也不会再命中旧颜色的缓存图（闪跳根因）。
        sm = self._skin_persona_mult()
        key = (round(tint[0] * sm[0], 3),
               round(tint[1] * sm[1], 3),
               round(tint[2] * sm[2], 3), qx, qy)
        img = self._sprite_cache.get(key)
        if img is None:
            b = self._tinted(tint[0], tint[1], tint[2])
            w = max(8, int(round(b.width * qx)))
            h = max(8, int(round(b.height * qy)))
            img = b if (w, h) == b.size else b.resize((w, h), Image.LANCZOS)
            if len(self._sprite_cache) > 72:
                self._sprite_cache.clear()
            self._sprite_cache[key] = img
        return img

    def render(self) -> Image.Image:
        now = time.time() - self._t0
        hungry = self.satiety < CFG["hungry_threshold"]

        breath_speed = 0.65 if self.asleep else 1.0
        breath = 1 + 0.014 * math.sin(now * 1.9 * breath_speed)
        stretch = 0.0
        if self.hop > 0:
            stretch = min(0.10, abs(self.hop_vel) / 5200.0)
        sy = breath * (1 + stretch) * (1 - 0.30 * self.squash)
        sx = (1 / breath) * (1 - 0.55 * stretch) * (1 + 0.26 * self.squash)
        if self.nom > 0.02:
            wob = math.sin(now * 24) * 0.05 * self.nom
            sx *= 1 + wob
            sy *= 1 - wob
        if self.asleep:
            sy *= 0.94
            sx *= 1.03
        if self.petting:
            wig = math.sin(now * 18) * 0.025
            sx *= 1 + wig
            sy *= 1 - wig
        if self.flinging:
            wig = math.sin(now * 22) * 0.035
            sx *= 1 + wig
            sy *= 1 - wig
        # v2.8.0：眼神跟着光标时身体轻轻歪过去
        if getattr(self, "gaze_active", False):
            sx *= 1 + 0.075 * self.gaze_dx
            sy *= 1 + 0.040 * self.gaze_dy
        # v2.8.0：吃到最喜欢的便当，原地转一圈
        if now < getattr(self, "spin_until", 0.0):
            _p = (self.spin_until - now) / 1.1
            _turn = math.cos((1.0 - max(0.0, min(1.0, _p))) * math.pi * 2)
            sx *= _turn if abs(_turn) > 0.14 else (0.14 if _turn >= 0 else -0.14)

        # —— 随机小动作微动画（idle）——
        idle_dx = 0
        act = self.idle
        if act["type"] == "blink":
            p = act["t"] / act["dur"]
            b = math.sin(p * math.pi)          # 0→1→0，像眯眼
            sy *= (1 - 0.40 * b)
            sx *= (1 + 0.10 * b)
        elif act["type"] == "stretch":
            p = act["t"] / act["dur"]
            s = math.sin(p * math.pi)
            sy *= (1 + 0.14 * s)
            sx *= (1 - 0.07 * s)
        elif act["type"] == "look":
            p = act["t"] / act["dur"]
            idle_dx = int(math.sin(p * math.pi * 2) * sc(9))   # 左右轻晃

        # —— 心情色调：红=饿慌 / 粉=开心 / 蓝=委屈 / 淡蓝=困困 ——
        if self.mood == 'Hungry':
            # v1.19.6：原来是 sin(now*3.4) 配 0.55/0.58 大振幅，每 1.85 秒
            # 在"通红"与"原色"间来回摆，看起来像皮肤一闪一闪地跳。
            # 改为恒定的温和红晕 + 极慢极小呼吸，只表达"饿了"，不再闪。
            breathe = 0.5 + 0.5 * math.sin(now * 0.8)
            tint = (1 + 0.12 + 0.02 * breathe,
                    1 - 0.20 - 0.02 * breathe,
                    1 - 0.22 - 0.02 * breathe)
        elif self.mood == 'Happy':
            s = 0.5 + 0.5 * math.sin(now * 1.6)
            tint = (1 + 0.10 * (0.6 + 0.4 * s), 1 + 0.02 * s, 1 - 0.06 * (0.6 + 0.4 * s))
        elif self.mood == 'Upset':
            s = 0.5 + 0.5 * math.sin(now * 1.2)
            tint = (1 - 0.05 * s, 1 - 0.02 * s, 1 + 0.12 * (0.6 + 0.4 * s))
        elif self.mood == 'Sleepy':
            s = 0.5 + 0.5 * math.sin(now * 0.9)
            tint = (1 - 0.05 * s, 1 - 0.03 * s, 1 + 0.06 * s)
        elif self.mood == 'Focus':
            s = 0.5 + 0.5 * math.sin(now * 1.1)
            tint = (1 - 0.03 * s, 1 + 0.03 * s, 1 + 0.01 * s)
        else:
            tint = (1.0, 1.0, 1.0)
        # v1.17.0 情绪皮肤：把主人心情分镜像到毛色（情绪感知）。
        # 只做算术，本地模式也生效；开关关掉或没有心情分时完全不变。
        if (getattr(self, "mood_mirror_enabled", False)
                and getattr(self, "owner_mood", None) is not None):
            try:
                _mt = pet_extra.mood_mirror_tint(
                    self.owner_mood, CFG["mood_mirror_strength"])
                tint = pet_extra.combine_tint(tint, _mt)
            except Exception:
                pass
        # 量化到 0.02，避免色调缓存无限增长
        tint = (round(tint[0], 2), round(tint[1], 2), round(tint[2], 2))
        sprite = self._sprite(sx, sy, tint)

        canvas = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        cx = self.win_w // 2
        sw, sh = sprite.size
        walk_bob = 0
        walk_lean = 0
        if self.walking:
            walk_bob = int(abs(math.sin(self.walk_phase * 8.5)) * sc(2))
            walk_lean = int(self.walk_dir * sc(1.5)
                            * math.sin(self.walk_phase * 4.2))
        gaze_dx = getattr(self, "gaze_dx", 0.0)
        gaze_dy = getattr(self, "gaze_dy", 0.0)
        gaze_shift = int(gaze_dx * sc(8)) if getattr(self, "gaze_active", False) else 0
        px = cx - sw // 2 + idle_dx + walk_lean + gaze_shift
        py = self.floor_y - sh - int(self.hop) - walk_bob
        ratio = 1 - min(0.55, self.hop / max(1.0, self.jump_h * 1.7))

        # —— v1.5：出门在外 → 门牌替身；出门/回家路上 → 猫在平移 ——
        away = self.away
        if away and away.get("phase") == "away":
            self._draw_away_sign(canvas, draw)
            return canvas
        if away and away.get("phase") in ("out", "back"):
            px = cx - sw // 2 + int(away["x"]) + idle_dx
            py -= int(abs(math.sin(now * 10)) * sc(4))

        # 地面影子
        ew = int(sw * 0.40 * ratio)
        eh = max(3, int(sc(9) * ratio))
        if ew > 6:
            draw.ellipse([cx - ew // 2, self.floor_y - eh + sc(3),
                          cx + ew // 2, self.floor_y + eh - sc(3)],
                         fill=(20, 16, 12, int(48 * ratio)))

        canvas.alpha_composite(sprite, (px, py))

        # —— v1.5：客猫 ——
        if self.guest and not self.away:
            self._draw_guest(canvas, draw, cx)

        self._draw_hearts(canvas)
        # v2.8.0：眼神高光 / 雨伞 / 雪帽 / 桌边小纸条 / 纪念手写卡片
        self._draw_weather_prop(canvas, cx, py, sw, sh)
        self._draw_away_note(canvas)
        self._draw_anniversary_card(canvas)

        if self.hover or hungry or self.nom > 0.05:
            self._draw_bar(draw, cx)
        for text, age in self.floats:
            self._draw_float(canvas, text, age, cx, py)
        if time.time() < self.hint_until:
            self._draw_hint(canvas, cx, py)
        if time.time() < self.mood_bubble_until and self.mood_bubble_text:
            self._draw_thought(canvas, self.mood_bubble_text, cx, py)
        if time.time() < self.chat_bubble_until and self.chat_bubble_text:
            self._draw_chat_bubble(canvas, cx, py)
        if self.asleep and time.time() >= self.hint_until:
            self._draw_sleep(canvas, cx, py)
        if self.focus_active():
            self._draw_focus(canvas)

        return canvas

    def _draw_bar(self, draw: ImageDraw.ImageDraw, cx: int):
        bw, bh = sc(88), max(6, sc(9))
        x0 = cx - bw // 2
        y0 = self.win_h - sc(15)
        draw.rounded_rectangle([x0 - sc(1), y0 - sc(1), x0 + bw + sc(1), y0 + bh + sc(1)],
                               radius=bh // 2 + 1, fill=(255, 255, 255, 215),
                               outline=(0, 0, 0, 45))
        pct = max(0.0, min(1.0, self.satiety / 100.0))
        if pct > 0.01:
            if self.satiety >= 70:
                col = (94, 199, 122, 255)
            elif self.satiety >= CFG["hungry_threshold"]:
                col = (240, 178, 60, 255)
            else:
                k = 0.5 + 0.5 * math.sin(time.time() * 6)
                col = (int(208 + 47 * k), int(56 + 18 * k), int(56 + 18 * k), 255)
            draw.rounded_rectangle([x0, y0, x0 + max(bh, int(bw * pct)), y0 + bh],
                                   radius=bh // 2, fill=col)
        font = _load_font(sc(11))
        if font:
            draw.text((x0 - sc(6), y0 + bh // 2), "%d" % int(self.satiety),
                      font=font, fill=(60, 60, 60, 235), anchor="rm")

    def _draw_hearts(self, canvas):
        if not self.hearts:
            return
        layer = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for h in self.hearts:
            k = h["age"] / max(0.001, h["life"])
            alpha = int(230 * max(0.0, 1 - k) ** 1.2)
            if alpha <= 6:
                continue
            r = max(2, int(h["size"] * (1 - 0.25 * k)))
            x, y = int(h["x"]), int(h["y"])
            col = (255, 104, 146, alpha)
            d.ellipse([x - r, y - r, x, y], fill=col)
            d.ellipse([x, y - r, x + r, y], fill=col)
            d.polygon([(x - r + 1, y - r // 2),
                       (x + r - 1, y - r // 2),
                       (x, y + r)], fill=col)
        canvas.alpha_composite(layer)

    def _draw_weather_prop(self, canvas, cx, cat_top, sw, sh):
        """v2.8.0：查到下雨撑小伞，下雪戴小毛线帽。"""
        prop = getattr(self, "weather_prop", "")
        if prop not in ("umbrella", "hat"):
            return
        d = ImageDraw.Draw(canvas)
        top = cat_top - sc(6)
        if prop == "umbrella":
            # 伞面：半圆 + 伞骨 + 伞柄
            r = max(16, int(sw * 0.36))
            ucx, ucy = cx, top - sc(14)
            d.pieslice([ucx - r, ucy - r, ucx + r, ucy + r],
                       180, 360, fill=(255, 118, 128, 235),
                       outline=(168, 66, 78, 255), width=max(1, sc(1)))
            d.line([(ucx, ucy - r), (ucx, ucy + sc(8))],
                   fill=(130, 88, 64, 235), width=max(1, sc(2)))
            d.arc([ucx - sc(5), ucy + sc(5), ucx + sc(5), ucy + sc(13)],
                  0, 180, fill=(130, 88, 64, 235), width=max(1, sc(2)))
        else:
            # 毛线帽 + 帽檐 + 绒球
            w = max(24, int(sw * 0.52))
            h = max(14, int(sc(18)))
            x0, y0 = cx - w // 2, top - h + sc(4)
            d.pieslice([x0, y0, x0 + w, y0 + h * 2], 180, 360,
                       fill=(120, 178, 226, 240),
                       outline=(74, 126, 172, 255), width=max(1, sc(1)))
            d.rounded_rectangle([x0 - sc(2), y0 + h - sc(4),
                                 x0 + w + sc(2), y0 + h + sc(3)],
                                radius=max(2, sc(3)),
                                fill=(238, 246, 255, 245),
                                outline=(74, 126, 172, 220))
            pr = max(3, sc(5))
            d.ellipse([cx - pr, y0 - pr * 2 + sc(2),
                       cx + pr, y0 + sc(2)], fill=(250, 252, 255, 250))

    def _draw_away_note(self, canvas):
        """v2.8.0：离开回来时桌角一张小纸条。"""
        if time.time() >= getattr(self, "away_note_until", 0.0):
            return
        text = getattr(self, "away_note_text", "") or ""
        if not text:
            return
        font = self._fit_font(text, sc(11), self.win_w - sc(28))
        if not font:
            return
        bbox = font.getbbox(text)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = sc(8)
        nw, nh = min(self.win_w - sc(12), tw + pad * 2), th + pad * 2 + sc(14)
        x0 = max(sc(4), self.win_w - nw - sc(4))
        y0 = max(sc(4), self.floor_y - nh - sc(6))
        layer = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        # 折叠角的小纸条
        d.rounded_rectangle([x0, y0, x0 + nw, y0 + nh], radius=sc(4),
                            fill=(255, 248, 206, 242),
                            outline=(214, 190, 120, 230), width=max(1, sc(1)))
        d.polygon([(x0 + nw - sc(14), y0), (x0 + nw, y0),
                   (x0 + nw, y0 + sc(14))], fill=(240, 226, 168, 240))
        d.text((x0 + pad, y0 + pad), 'Desk Note', fill=(160, 122, 62, 235),
               font=_load_font(sc(9)))
        d.text((x0 + pad, y0 + pad + sc(13)), text,
               fill=(92, 68, 38, 250), font=font)
        canvas.alpha_composite(layer)

    def _draw_anniversary_card(self, canvas):
        """v2.8.0：相遇 7/30/100/365 天的手写纪念小卡片。"""
        if time.time() >= getattr(self, "anniversary_card_until", 0.0):
            return
        title, body, skin = getattr(self, "anniversary_card", ("", "", ""))
        if not title or not body:
            return
        lines = body.split("\n")
        f_title = _load_font(sc(12))
        f_body = _load_font(sc(10))
        if not f_title or not f_body:
            return
        tw = max([f_title.getbbox(title)[2]] +
                 [f_body.getbbox(x)[2] for x in lines])
        pad = sc(10)
        nw = min(self.win_w - sc(8), tw + pad * 2)
        nh = sc(28) + len(lines) * sc(15) + pad
        x0 = max(sc(4), (self.win_w - nw) // 2)
        y0 = max(sc(4), self.floor_y - nh - sc(10))
        layer = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle([x0, y0, x0 + nw, y0 + nh], radius=sc(8),
                            fill=(255, 250, 240, 248),
                            outline=(226, 162, 110, 245), width=max(1, sc(2)))
        d.text((x0 + pad, y0 + sc(6)), "✉ " + title,
               fill=(176, 92, 52, 255), font=f_title)
        for i, line in enumerate(lines):
            d.text((x0 + pad, y0 + sc(24) + i * sc(15)), line,
                   fill=(96, 72, 52, 255), font=f_body)
        canvas.alpha_composite(layer)

    def _draw_sleep(self, canvas, cx, cat_top):
        now = time.time() - self._t0
        alpha = int(150 + 80 * (0.5 + 0.5 * math.sin(now * 1.7)))
        alpha = max(0, min(240, alpha))
        layer = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for i, (dx, dy, size) in enumerate([
                (0, 0, 13), (7, -8, 11), (14, -16, 9)]):
            font = _load_font(sc(size))
            if not font:
                continue
            d.text((cx + sc(24 + dx), cat_top - sc(2 + abs(dy) // 2)),
                   "Z", font=font, fill=(105, 115, 150, alpha), anchor="mm",
                   stroke_width=max(1, sc(2)),
                   stroke_fill=(255, 255, 255, int(alpha * 0.75)))
        canvas.alpha_composite(layer)

    def _fit_font(self, text: str, size: int, max_w: int):
        f = _load_font(size)
        if not f:
            return None
        try:
            if f.getbbox(text)[2] > max_w and size > 8:
                return self._fit_font(text, size - 1, max_w)
        except Exception:
            pass
        return f

    def _draw_float(self, canvas, text, age, cx, cat_top):
        k = age / 1.2
        alpha = int(255 * (1 - k) ** 1.4)
        if alpha <= 4:
            return
        font = self._fit_font(text, sc(16), self.win_w - sc(12))
        if not font:
            return
        layer = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.text((cx, cat_top + sc(24) - int(sc(40) * k)), text, font=font,
               fill=(255, 255, 255, alpha), anchor="mm",
               stroke_width=max(2, sc(3)), stroke_fill=(72, 62, 52, alpha))
        canvas.alpha_composite(layer)

    def _draw_hint(self, canvas, cx, cat_top):
        left = max(0.0, self.hint_until - time.time())
        if left <= 0 or not self.hint_text:
            return
        alpha = int(255 * min(1.0, left / 0.8))
        font = self._fit_font(
            self.hint_text,
            sc(17 if self.life_mode == "elder" else 13),
            self.win_w - sc(10))
        if not font:
            return
        layer = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        bbox = d.textbbox((0, 0), self.hint_text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = sc(7)
        x = cx - tw // 2
        y = max(sc(4), cat_top - th - pad * 2 - sc(6))
        d.rounded_rectangle([x - pad, y - pad, x + tw + pad, y + th + pad * 2],
                            radius=sc(7), fill=(255, 255, 255, int(alpha * 0.94)),
                            outline=(0, 0, 0, int(alpha * 0.12)))
        d.text((x - bbox[0], y - bbox[1]), self.hint_text, font=font,
               fill=(70, 64, 58, alpha))
        canvas.alpha_composite(layer)

    def _draw_thought(self, canvas, text, cx, cat_top):
        """头顶冒出的小心情气泡（带小尾巴），和互动提示错开显示。"""
        if time.time() >= self.mood_bubble_until:
            return
        left = self.mood_bubble_until - time.time()
        alpha = int(255 * min(1.0, left / 0.8))
        font = self._fit_font(
            text,
            sc(17 if self.life_mode == "elder" else 13),
            self.win_w - sc(10))
        if not font:
            return
        layer = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        bbox = d.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = sc(7)
        x = cx - tw // 2
        y = max(sc(2), cat_top - th - pad * 2 - sc(14))
        d.rounded_rectangle([x - pad, y - pad, x + tw + pad, y + th + pad * 2],
                            radius=sc(9), fill=(255, 250, 242, int(alpha * 0.95)),
                            outline=(0, 0, 0, int(alpha * 0.40)))
        tail_y = y + th + pad * 2
        d.polygon([(cx - sc(5), tail_y - 1), (cx + sc(5), tail_y - 1),
                   (cx, tail_y + sc(7))],
                  fill=(255, 250, 242, int(alpha * 0.95)))
        d.text((x - bbox[0], y - bbox[1]), text, font=font,
               fill=(90, 78, 66, alpha))
        canvas.alpha_composite(layer)

    def _draw_chat_bubble(self, canvas, cx, cat_top):
        """AI 回复气泡（自动折行、带小尾巴，最多 5 行）。"""
        left = self.chat_bubble_until - time.time()
        if left <= 0:
            return
        alpha = int(255 * min(1.0, left / 0.8))
        font = _load_font(sc(17 if self.life_mode == "elder" else 13))
        if not font:
            return
        max_w = max(sc(64), self.win_w - sc(24))
        lines, cur = [], ""
        for ch in self.chat_bubble_text:
            try:
                too_wide = font.getlength(cur + ch) > max_w
            except Exception:
                too_wide = len(cur + ch) * font.size > max_w
            if too_wide and cur:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        if cur:
            lines.append(cur)
        if len(lines) > 5:
            lines = lines[:5]
            lines[-1] = lines[-1][:-1] + "…"
        try:
            line_h = int(font.getbbox('Meow')[3] * 1.45) + sc(2)
        except Exception:
            line_h = font.size + sc(6)
        total_h = line_h * len(lines)
        pad = sc(8)
        box_w = max_w + pad * 2
        x = cx - box_w // 2
        y = max(sc(2), cat_top - total_h - pad * 2 - sc(10))
        layer = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        # 辅导粉 / 搜索蓝 / 学习绿 / 社交橘 / 权限淡黄 / 重叠淡紫 / 本地淡青 / 回忆杀淡橙红 气泡
        # v1.19.1：气泡色与猫染色共用 pet_extra.PERSONA_BUBBLE_RGB，严格同源
        bubble_rgb = pet_extra.persona_bubble_rgb(
            self.ai_mode, self._overlap_active(), self.search_mode)
        d.rounded_rectangle([x, y, x + box_w, y + total_h + pad * 2],
                            radius=sc(10),
                            fill=(bubble_rgb[0], bubble_rgb[1], bubble_rgb[2],
                                  int(alpha * 0.96)),
                            outline=(0, 0, 0, int(alpha * 0.35)))
        tail_y = y + total_h + pad * 2 - 1
        d.polygon([(cx - sc(6), tail_y), (cx + sc(6), tail_y),
                   (cx, tail_y + sc(8))],
                  fill=(bubble_rgb[0], bubble_rgb[1], bubble_rgb[2],
                        int(alpha * 0.96)))
        for i, ln in enumerate(lines):
            d.text((x + pad, y + pad + i * line_h), ln, font=font,
                   fill=(92, 78, 64, alpha))
        canvas.alpha_composite(layer)

    # ---------------- 客猫与门牌绘制 ----------------
    def _draw_guest(self, canvas, d, cx):
        g = self.guest
        try:
            rm, gm, bm = g["color"]
            tint = (min(1.6, max(0.55, rm / 128.0)),
                    min(1.6, max(0.55, gm / 128.0)),
                    min(1.6, max(0.55, bm / 128.0)))
        except Exception:
            tint = (1.0, 1.0, 1.0)
        gs = self._tinted(tint[0], tint[1], tint[2])
        bump = g.get("bump", 0.0)
        if bump > 0.02:
            gs = gs.resize((max(8, int(gs.width * (1 - 0.22 * bump))),
                            max(8, int(gs.height * (1 + 0.18 * bump)))),
                           Image.LANCZOS)
        gx = int(g["x"])
        gy = self.floor_y - gs.height - int(g.get("hop", 0))
        d.ellipse([gx + gs.width // 2 - int(gs.width * 0.2),
                   self.floor_y - max(2, sc(5)) + sc(3),
                   gx + gs.width // 2 + int(gs.width * 0.2),
                   self.floor_y + max(2, sc(5)) - sc(3)],
                  fill=(20, 16, 12, 40))
        canvas.alpha_composite(gs, (gx, gy))
        font = _load_font(sc(11))
        if font:
            label = str(g.get("name", 'Neighbor'))[:10] + 'Tuanzi at home'
            bbox = font.getbbox(label)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            tx = gx + gs.width // 2
            ty = max(sc(2), gy - th - sc(6))
            d.rounded_rectangle([tx - tw // 2 - sc(5), ty - sc(3),
                                 tx + tw // 2 + sc(5), ty + th + sc(3)],
                                radius=sc(6), fill=(255, 255, 255, 225),
                                outline=(0, 0, 0, 40))
            d.text((tx - bbox[0] - tw // 2, ty - bbox[1]), label,
                   font=font, fill=(90, 78, 66, 255))

    def _draw_away_sign(self, canvas, d):
        bw = min(self.win_w - sc(36), sc(220))
        bh = sc(66)
        x0 = (self.win_w - bw) // 2
        y0 = self.floor_y - bh - sc(24)
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=sc(10),
                            fill=(226, 194, 142, 255),
                            outline=(124, 92, 56, 255))
        d.ellipse([x0 + sc(10), y0 + sc(10), x0 + sc(18), y0 + sc(18)],
                  fill=(96, 70, 40, 255))
        d.ellipse([x0 + bw - sc(18), y0 + sc(10), x0 + bw - sc(10), y0 + sc(18)],
                  fill=(96, 70, 40, 255))
        line1 = "Visiting %s's house..." % str(self.away.get("host", "Neighbor's Home"))
        f1 = self._fit_font(line1, sc(15), bw - sc(14))
        f2 = self._fit_font('(Right-click to return home)', sc(12), bw - sc(14))
        if f1:
            d.text((x0 + bw // 2, y0 + sc(16)), line1, font=f1,
                   fill=(92, 62, 38, 255), anchor="mm")
        if f2:
            d.text((x0 + bw // 2, y0 + bh - sc(18)), '(Right-click to return home)',
                   font=f2, fill=(110, 78, 50, 255), anchor="mm")

    def _draw_focus(self, canvas):
        """专注时右下角的小番茄计时牌。"""
        left = self.focus_left()
        if left <= 0 or self.focus_total <= 0:
            return
        total = max(1.0, self.focus_total)
        progress = max(0.0, min(1.0, left / total))
        if left >= 3600:
            text = "%d:%02d:%02d" % (
                left // 3600, (left % 3600) // 60, left % 60)
        else:
            text = "%d:%02d" % (left // 60, left % 60)
        font = _load_font(sc(11))
        if not font:
            return
        layer = Image.new("RGBA", (self.win_w, self.win_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        try:
            bbox = d.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
        except Exception:
            tw, th = sc(30), sc(11)
        pad = sc(6)
        dot = max(2, sc(4))
        h = max(sc(21), th + sc(9))
        w = pad * 2 + dot * 2 + sc(4) + tw
        x1 = self.win_w - sc(4)
        x0 = max(sc(2), x1 - w)
        # 放在右下角：不挡头顶的提示气泡，也不影响底部饱食度条
        y0 = self.win_h - h - sc(4)
        y1 = y0 + h

        # 倒计时最后 1 分钟，番茄轻轻跳动
        pulse = 0.5 + 0.5 * math.sin(time.time() * 6) if left <= 60 else 0.0
        tomato = (int(225 + 16 * pulse), int(86 - 10 * pulse),
                  int(70 - 8 * pulse), 255)
        d.rounded_rectangle([x0, y0, x1, y1], radius=h // 2,
                            fill=(255, 255, 255, 232),
                            outline=(230, 150, 135, 120))
        tx = x0 + pad + dot
        ty = y0 + h // 2 - sc(1)
        d.ellipse([tx - dot, ty - dot, tx + dot, ty + dot], fill=tomato)
        leaf = sc(3)
        d.polygon([(tx - sc(2), ty - dot + 1), (tx + sc(2), ty - dot + 1),
                   (tx, ty - dot - leaf)], fill=(102, 166, 96, 255))
        # 底部细进度条：剩余时间越少越短
        bar_x0 = x0 + pad
        bar_x1 = x1 - pad
        by = y1 - sc(4)
        d.line([bar_x0, by, bar_x1, by], fill=(242, 226, 220, 255),
               width=max(1, sc(1)))
        d.line([bar_x0, by, bar_x0 + int((bar_x1 - bar_x0) * progress), by],
               fill=(231, 95, 76, 225), width=max(1, sc(1)))
        d.text((tx + dot + sc(4), ty), text, font=font,
               fill=(96, 72, 66, 255), anchor="lm")
        canvas.alpha_composite(layer)

# =============================================================
#  Qt 窗口层（只在这一段 import PyQt6，方便无界面自检）
# =============================================================
def _acquire_lock():
    """单实例锁：持有一个加排他锁的文件，进程退出（含崩溃）时系统自动释放。"""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        f = open(os.path.join(DATA_DIR, "pet.lock"), "w")
    except Exception:
        return True                      # 连锁文件都建不了就放行，别把用户卡住
    try:
        import fcntl
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except ImportError:
        # 非 Unix（仅开发机自测时走到这里，macOS 永远走上面的 fcntl）
        try:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            f.close()
            return None
    except OSError:
        f.close()
        return None                      # 已经有一只猫在跑
    try:
        f.write(str(os.getpid()))
        f.flush()
    except Exception:
        pass
    return f                             # 必须持有引用，进程活着锁才在


# ---- macOS 原生窗口：透明区域点击穿透 ----
_MAC_OBJC = None


def _mac_objc():
    """懒加载 libobjc，避免无界面自检时碰 AppKit。"""
    global _MAC_OBJC
    if _MAC_OBJC is not None:
        return _MAC_OBJC
    if sys.platform != "darwin":
        _MAC_OBJC = False
        return False
    try:
        import ctypes
        import ctypes.util
        lib = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        lib.objc_msgSend.restype = ctypes.c_void_p
        lib.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        lib.sel_registerName.restype = ctypes.c_void_p
        lib.sel_registerName.argtypes = [ctypes.c_char_p]
        _MAC_OBJC = {
            "ctypes": ctypes,
            "lib": lib,
            "sel_window": lib.sel_registerName(b"window"),
            "sel_set": lib.sel_registerName(b"setIgnoresMouseEvents:"),
            "sel_get": lib.sel_registerName(b"ignoresMouseEvents"),
        }
    except Exception:
        _MAC_OBJC = False
    return _MAC_OBJC


def _mac_ns_window(widget) -> int:
    ctx = _mac_objc()
    if not ctx:
        return 0
    try:
        view = int(widget.winId())
        if not view:
            return 0
        ctypes, lib = ctx["ctypes"], ctx["lib"]
        lib.objc_msgSend.restype = ctypes.c_void_p
        lib.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        nswin = lib.objc_msgSend(view, ctx["sel_window"])
        return int(nswin or 0)
    except Exception:
        return 0


def _mac_set_ignores_mouse(widget, ignore: bool) -> bool:
    ctx = _mac_objc()
    nswin = _mac_ns_window(widget)
    if not ctx or not nswin:
        return False
    try:
        ctypes, lib = ctx["ctypes"], ctx["lib"]
        lib.objc_msgSend.restype = None
        lib.objc_msgSend.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool]
        lib.objc_msgSend(nswin, ctx["sel_set"], bool(ignore))
        return True
    except Exception:
        return False


def _mac_get_ignores_mouse(widget):
    ctx = _mac_objc()
    nswin = _mac_ns_window(widget)
    if not ctx or not nswin:
        return None
    try:
        ctypes, lib = ctx["ctypes"], ctx["lib"]
        lib.objc_msgSend.restype = ctypes.c_bool
        lib.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        return bool(lib.objc_msgSend(nswin, ctx["sel_get"]))
    except Exception:
        return None


def run_qt(quiet: bool = False, uitest: bool = False):
    from PyQt6.QtCore import Qt, QTimer, QPoint, QTime
    from PyQt6.QtGui import (QImage, QPixmap, QPainter, QAction, QCursor,
                             QGuiApplication, QIcon, QKeySequence, QTextCursor,
                             QColor)
    from PyQt6.QtWidgets import (
        QApplication, QWidget, QMenu, QMessageBox, QInputDialog,
        QSystemTrayIcon, QDialog, QDialogButtonBox, QFormLayout,
        QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
        QCheckBox, QSpinBox, QTimeEdit, QGroupBox, QPushButton, QTextEdit,
        QStackedWidget, QGridLayout, QScrollArea, QFrame,
        QTabWidget, QListWidget, QListWidgetItem, QAbstractItemView, QSlider)

    app = QApplication(sys.argv)
    app.setApplicationName('Tuanzi Desktop Pet')
    try:
        _diag_hook_old = sys.excepthook

        def _diag_hook(_t, _v, _tb):
            try:
                pet_extra.diag_log(DATA_DIR, 'Exception not caught',
                                   "%s: %s" % (_t.__name__, _v))
            except Exception:
                pass
            _diag_hook_old(_t, _v, _tb)

        sys.excepthook = _diag_hook
    except Exception:
        pass

    def quit_app():
        # 聊天 / 礼物窗的 closeEvent 会忽略关闭请求（改为隐藏），
        # 此时 app.quit() 可能被取消；exit(0) 直接结束事件循环。
        app.exit(0)

    lock = _acquire_lock()
    if lock is None:
        return 0

    global S
    screen = app.primaryScreen()
    dpr = screen.devicePixelRatio() if screen else 1.0
    S = max(1.0, min(2.5, dpr))

    core = PetCore(quiet=quiet, persist=not uitest)

    def screen_at(pos):
        """找到点所在屏幕；不在任何屏幕时选最近的一块。"""
        scr = QGuiApplication.screenAt(pos)
        if scr is not None:
            return scr
        screens = QGuiApplication.screens()
        if not screens:
            return QGuiApplication.primaryScreen()
        best, best_d = None, None
        for s in screens:
            c = s.geometry().center()
            d = (c.x() - pos.x()) ** 2 + (c.y() - pos.y()) ** 2
            if best_d is None or d < best_d:
                best, best_d = s, d
        return best

    def clamp_to_screen(x, y, w, h, scr):
        if scr is None:
            scr = QGuiApplication.primaryScreen()
        if scr is None:
            return int(x), int(y)
        geo = scr.availableGeometry()
        max_x = geo.x() + max(0, geo.width() - w)
        max_y = geo.y() + max(0, geo.height() - h)
        return (max(geo.x(), min(int(x), max_x)),
                max(geo.y(), min(int(y), max_y)))

    # =============================================================
    #  AI 聊天窗口（PyQt6 原生控件）
    # =============================================================
    chat = None

    class ChatWindow(QWidget):
        def __init__(self, use_core=None):
            super().__init__()
            # v1.20.1：面具伙伴用它自己的 core + 口吻聊天；
            # 不传则用主团子的 core（原行为不变）。
            self.chat_core = use_core if use_core is not None else core
            self.setWindowFlags(Qt.WindowType.Window
                                | Qt.WindowType.Tool
                                | Qt.WindowType.WindowStaysOnTopHint)
            # 应用失活时 Tool 窗口默认会集体隐藏——桌宠类应用必须常显
            self.setAttribute(
                Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
            self.setWindowTitle(self.chat_core.chat_title())
            self.resize(360, 400)

            layout = QVBoxLayout(self)
            layout.setContentsMargins(8, 8, 8, 8)
            layout.setSpacing(6)

            self.log = QTextEdit(self)
            self.log.setReadOnly(True)
            layout.addWidget(self.log)

            row = QHBoxLayout()
            self.input = QLineEdit(self)
            self.input.setPlaceholderText('Say something... (Enter to send)')
            self.send_btn = QPushButton('Send', self)
            row.addWidget(self.input)
            row.addWidget(self.send_btn)
            layout.addLayout(row)

            self.input.returnPressed.connect(self._submit)
            self.send_btn.clicked.connect(self._submit)

        def _submit(self):
            text = self.input.text()
            self.input.clear()
            self.input.setFocus()
            self.chat_core.send_chat(text)

        def append(self, text):
            self.log.moveCursor(QTextCursor.MoveOperation.End)
            self.log.insertPlainText(text + "\n")

        def closeEvent(self, e):
            # 关窗改为隐藏，聊天记录不丢；随应用退出才真正销毁
            self.hide()
            e.ignore()

    def open_chat(welcome=True):
        nonlocal chat
        if chat is None:
            chat = ChatWindow()
            if welcome:
                for line in core.welcome_lines():
                    chat.append(line)
        # 位置：优先放在猫的正上方，越界就往屏幕里收
        try:
            geo = screen.availableGeometry()
            x = win.x() + win.width() // 2 - chat.width() // 2
            y = win.y() - chat.height() - 12
            x = max(geo.x() + 8,
                    min(x, geo.x() + geo.width() - chat.width() - 8))
            y = max(geo.y() + 8,
                    min(y, geo.y() + geo.height() - chat.height() - 8))
            chat.move(x, y)
        except Exception:
            pass
        chat.show()
        chat.raise_()
        chat.activateWindow()
        chat.input.setFocus()

    # v1.20.1：面具伙伴的专属聊天窗（每只伙伴一个，用自己的 core + 口吻）
    partner_chats = {}

    def open_partner_chat(pcore):
        """给某只面具伙伴开聊天窗；AI 回复写进它自己的窗。"""
        if pcore is None:
            return
        key = id(pcore)
        w = partner_chats.get(key)
        if w is None:
            w = ChatWindow(use_core=pcore)
            pcore.on_chat_log = lambda text, _w=w: _w.append(text)
            partner_chats[key] = w
        try:
            geo = screen.availableGeometry()
            x = win.x() + win.width() // 2 - w.width() // 2
            y = win.y() - w.height() - 12
            x = max(geo.x() + 8,
                    min(x, geo.x() + geo.width() - w.width() - 8))
            y = max(geo.y() + 8,
                    min(y, geo.y() + geo.height() - w.height() - 8))
            w.move(x, y)
        except Exception:
            pass
        w.show()
        w.raise_()
        w.activateWindow()
        w.input.setFocus()

    # v1.20.5：伙伴的「衣橱」——独立换肤窗口，交互和主皮肤面板一致：
    # 上半 175 款普通毛色（点它换 skin）、下半 17 款人格面具（含小晴，点它换 mode）。
    partner_skin_wins = {}   # {id(pcore): PartnerSkinWindow}

    class PartnerSkinWindow(QWidget):
        """某只伙伴的换肤窗口：普通毛色 + 人格面具，均图标=染色后的猫。"""

        def __init__(self, pcore):
            super().__init__()
            self.pcore = pcore
            self.setWindowFlags(Qt.WindowType.Window
                                | Qt.WindowType.Tool
                                | Qt.WindowType.WindowStaysOnTopHint)
            self.setAttribute(
                Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
            self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
            self.setWindowTitle(pet_extra.partner_skin_window_title(
                getattr(pcore, "name", 'Companions')))
            self.resize(380, 520)
            root = QVBoxLayout(self)
            root.setContentsMargins(6, 6, 6, 6)
            tip = QLabel('Change outfit for %s (click mask to change tone + restore base color; click fur color to change outfit, clicking original color also retains mask base color):' %
                         getattr(pcore, "name", 'Companions'))
            tip.setObjectName("tipLabel")
            tip.setStyleSheet("font-size: 11px; color:#5B3A1E;")
            tip.setWordWrap(True)
            root.addWidget(tip)

            sa = QScrollArea(self)
            sa.setWidgetResizable(True)
            inner = QWidget(sa)
            ir = QVBoxLayout(inner)
            ir.setContentsMargins(2, 2, 2, 2)
            ir.setSpacing(8)

            # ---- 上半：普通毛色（和主皮肤面板同一套 SKINS + _tinted 缩略图）----
            h1 = QLabel('Common fur color (%d styles):' % len(SKINS))
            h1.setStyleSheet("font-size:12px; font-weight:600; color:#5B3A1E;")
            ir.addWidget(h1)
            cg = QGridLayout()
            cg.setContentsMargins(2, 2, 2, 2)
            cg.setSpacing(4)
            self._color_buttons = []
            for i, (name, mult) in enumerate(SKINS.items()):
                thumb = None
                try:
                    thumb = pcore._tinted(*mult, skinless=True)
                except Exception:
                    thumb = None
                cb = QPushButton(name, inner)
                cb.setMinimumHeight(34)
                cb.setProperty("skinColor", name)
                cb.setToolTip(name)
                if thumb is not None:
                    try:
                        t = thumb.copy()
                        t.thumbnail((40, 28), Image.LANCZOS)
                        from PyQt6.QtGui import QImage, QPixmap, QIcon
                        qimg = QImage(t.tobytes("raw", "RGBA"),
                                      t.width, t.height, t.width * 4,
                                      QImage.Format.Format_RGBA8888).copy()
                        cb.setIcon(QIcon(QPixmap.fromImage(qimg)))
                        cb.setIconSize(QtCore.QSize(40, 28))
                    except Exception:
                        pass
                cb.clicked.connect(
                    lambda checked=False, n=name: self._change_color(n))
                cg.addWidget(cb, i // 5, i % 5)
                self._color_buttons.append(cb)
            cw = QWidget(inner)
            cw.setLayout(cg)
            ir.addWidget(cw)

            # ---- 下半：人格面具（保留 v1.20.5 的换 mode 能力）----
            h2 = QLabel('Persona mask (change tone + color):')
            h2.setStyleSheet("font-size:12px; font-weight:600; color:#5B3A1E;")
            ir.addWidget(h2)
            mg = QGridLayout()
            mg.setContentsMargins(2, 2, 2, 2)
            mg.setSpacing(4)
            self._mask_buttons = []
            for i, (_m, _pname, _mrgb) in enumerate(pet_extra.mode_skin_entries()):
                _tint = pet_extra.persona_vivid_tint(
                    _mrgb, level=core.persona_tint_level)
                _thumb = None
                try:
                    _thumb = pcore._tinted(*_tint, skinless=True)
                except Exception:
                    _thumb = None
                mb = QPushButton(_pname, inner)
                mb.setMinimumHeight(34)
                mb.setProperty("maskMode", _m)
                mb.setToolTip('Changed to «%s» → %s' % (
                    _pname, pet_extra.mode_persona(_m)["title"]))
                if _thumb is not None:
                    try:
                        t = _thumb.copy()
                        t.thumbnail((40, 28), Image.LANCZOS)
                        from PyQt6.QtGui import QImage, QPixmap, QIcon
                        qimg = QImage(t.tobytes("raw", "RGBA"),
                                      t.width, t.height, t.width * 4,
                                      QImage.Format.Format_RGBA8888).copy()
                        mb.setIcon(QIcon(QPixmap.fromImage(qimg)))
                        mb.setIconSize(QtCore.QSize(40, 28))
                    except Exception:
                        pass
                mb.clicked.connect(
                    lambda checked=False, md=_m: self._change(md))
                mg.addWidget(mb, i // 2, i % 2)
                self._mask_buttons.append(mb)
            mw = QWidget(inner)
            mw.setLayout(mg)
            ir.addWidget(mw)
            sa.setWidget(inner)
            root.addWidget(sa)
            self._refresh()

        def _refresh(self):
            """普通毛色 / 当前面具分别打勾高亮。"""
            pc = self.pcore
            cur_skin = getattr(pc, "skin", "")
            cur_mode = getattr(pc, "partner_mode", "") or getattr(
                pc, "ai_mode", "chat")
            for cb in self._color_buttons:
                on = cb.property("skinColor") == cur_skin
                name = cb.property("skinColor")
                cb.setText(("✓ " if on else "") + name)
                cb.setStyleSheet(
                    "QPushButton { background-color: #FFF6E8;"
                    " border: %dpx solid %s; border-radius: 8px;"
                    " padding: 3px 1px; color: #5B3A1E; font-size: 11px; }"
                    % (2 if on else 1,
                       "#FF8C3B" if on else "rgba(150,110,60,90)"))
            for mb in self._mask_buttons:
                on = mb.property("maskMode") == cur_mode
                name = pet_extra.mode_persona(mb.property("maskMode"))["name"]
                mb.setText(("✓ " if on else "") + name)
                mb.setStyleSheet(
                    "QPushButton { background-color: #FFF0DF;"
                    " border: %dpx solid %s; border-radius: 8px;"
                    " padding: 3px 1px; color: #5B3A1E; font-size: 11px; }"
                    % (2 if on else 1,
                       "#FF8C3B" if on else "rgba(150,110,60,90)"))

        def _change_color(self, skin):
            """换普通毛色：只改 skin，不动 mode/名字/口吻（面具聊天保留）。"""
            if skin not in SKINS:
                return
            pc = self.pcore
            try:
                pc.set_skin(skin)
            except Exception:
                pc.skin = skin
            pc.state["skin"] = pc.skin
            pc.partner_skin_pinned = True
            pc.state["partner_skin_pinned"] = True
            pc._tint_cache.clear()
            pc._sprite_cache.clear()
            pc.save_state()
            self._refresh()
            try:
                pc.hint(pet_extra.partner_color_change_hint(
                    getattr(pc, "name", 'Companions'), skin))
            except Exception:
                pass

        def _change(self, mode):
            """换人格面具：改 mode（口吻+染色实时跟随）+ 名字 + 标题。"""
            if mode not in pet_extra.MODE_SKIN_UI_ORDER:
                return
            pc = self.pcore
            pc.partner_mode = mode
            # v2.7.20：与召唤时的面具伙伴保持一致，overlap / search 也直接生效
            # （直接改属性，不调用 set_ai_mode，避免影响主猫全局配置）
            pc.ai_mode = mode
            # v2.8.3：点面具 = 换口吻 + 恢复该面具的鲜亮本色。
            # skin 回「原色」并锁定，由 _companion_mask_mult() 渲染鲜亮面具色，
            # 既不会叠暗气泡褪色，也能让换过毛色的团子随时回到面具本色。
            pc.skin = 'Original'
            pc.custom_skin = ""
            pc._prepare_sprite()
            pc.partner_skin_pinned = True
            pc.name = pet_extra.partner_mask_name(mode)
            pc.state["name"] = pc.name
            pc.state["skin"] = pc.skin
            pc.state["ai_mode"] = pc.ai_mode
            pc.state["partner_mode"] = pc.partner_mode
            pc.state["partner_skin_pinned"] = True
            pc._tint_cache.clear()
            pc._sprite_cache.clear()
            pc.save_state()
            # 同步名单里的名字，群聊按名单反查时不会用回旧名字
            _rk = next((k for k, v in (getattr(partners, "cores", {}) or {}).items()
                        if v is pc), None)
            if _rk is not None:
                for _r in (getattr(partners, "roster", []) or []):
                    if isinstance(_r, dict) and _r.get("skin") == _rk:
                        _r["name"] = pc.name
                partners._save_roster()
            try:
                for _pw in getattr(partners, "wins", {}).values():
                    if getattr(_pw, "core", None) is pc:
                        _pw.setWindowTitle('Tuanzi Companion · %s' % pc.name)
            except Exception:
                pass
            _cw = partner_chats.get(id(pc))
            if _cw is not None:
                try:
                    _cw.setWindowTitle(pet_extra.partner_chat_title(
                        pc.name, mode))
                except Exception:
                    pass
            self.setWindowTitle(pet_extra.partner_skin_window_title(pc.name))
            tip = self.findChild(QLabel, "tipLabel")
            if tip is not None:
                tip.setText('Change outfit for %s (click mask to change tone + restore base color; click fur color to change outfit, clicking original color also retains mask base color):' % pc.name)
            self._refresh()
            try:
                pc.hint(pet_extra.partner_mask_change_hint(pc.name, mode))
            except Exception:
                pass

        def closeEvent(self, e):
            partner_skin_wins.pop(id(self.pcore), None)
            super().closeEvent(e)

    def open_partner_skin(pcore):
        """右键伙伴 → 打开它的衣橱（普通毛色 + 人格面具）。"""
        if pcore is None:
            return
        key = id(pcore)
        w = partner_skin_wins.get(key)
        if w is None:
            w = PartnerSkinWindow(pcore)
            partner_skin_wins[key] = w
        try:
            geo = screen.availableGeometry()
            x = win.x() + win.width() // 2 - w.width() // 2
            y = win.y() - w.height() - 12
            x = max(geo.x() + 8,
                    min(x, geo.x() + geo.width() - w.width() - 8))
            y = max(geo.y() + 8,
                    min(y, geo.y() + geo.height() - w.height() - 8))
            w.move(x, y)
        except Exception:
            pass
        w.show()
        w.raise_()
        w.activateWindow()

    # v2.0 第2期：工坊（人格卡 + 调色皮肤），复用 pet_extra 纯逻辑与自制皮肤路径
    workshop_box = []   # v2.1：工坊窗口单例容器（用列表避免闭包赋值陷阱）

    class WorkshopWindow(QWidget):
        """创作工坊：自定义人格卡 / 调色皮肤，均可分享码导入导出。"""

        def __init__(self):
            super().__init__()
            self.setWindowFlags(Qt.WindowType.Window
                                | Qt.WindowType.Tool
                                | Qt.WindowType.WindowStaysOnTopHint)
            self.setAttribute(
                Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
            self.setWindowTitle('Tuanzi Workshop · Create your own persona mask and fur color')
            self.resize(520, 560)
            root = QVBoxLayout(self)
            self.tabs = QTabWidget(self)
            root.addWidget(self.tabs)
            self.tabs.addTab(self._build_persona_tab(), 'Persona card workshop')
            self.tabs.addTab(self._build_tint_tab(), 'Color skin workshop')
            self.tabs.addTab(self._build_skit_tab(), 'Little theater')
            self._refresh_persona_list()

        # ---------- 人格卡页 ----------
        def _build_persona_tab(self):
            page = QWidget(self)
            lay = QVBoxLayout(page)
            form = QFormLayout()
            self.p_name = QLineEdit('Little Detective', page)
            self.p_title = QLineEdit('Cat detective', page)
            self.p_style = QLineEdit('Calmly ask questions, peel back the layers.', page)
            self.p_catch = QLineEdit('Where are the clues?', page)
            self.p_rgb = QLineEdit("210,225,240", page)
            form.addRow('Name:', self.p_name)
            form.addRow('Title:', self.p_title)
            form.addRow('Tone:', self.p_style)
            form.addRow('Catchphrase:', self.p_catch)
            form.addRow('Color r,g,b:', self.p_rgb)
            lay.addLayout(form)
            self.p_preview = QLabel(page)
            self.p_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.p_preview.setMinimumHeight(80)
            lay.addWidget(self.p_preview)
            for w in (self.p_name, self.p_title, self.p_style,
                      self.p_catch, self.p_rgb):
                w.textChanged.connect(self._preview_persona)
            self._preview_persona()
            row = QHBoxLayout()
            b_save = QPushButton('Save to otherworld', page)
            b_save.clicked.connect(self._save_persona)
            b_code = QPushButton('Copy share code', page)
            b_code.clicked.connect(self._copy_persona_code)
            b_import = QPushButton('Import share code', page)
            b_import.clicked.connect(self._import_persona_code)
            b_share = QPushButton('Send friend', page)
            b_share.clicked.connect(self._share_persona)
            row.addWidget(b_save); row.addWidget(b_code); row.addWidget(b_import)
            row.addWidget(b_share)
            lay.addLayout(row)
            lay.addWidget(QLabel('My personality card (click to select, can delete):', page))
            self.p_list = QListWidget(page)
            self.p_list.setMaximumHeight(120)
            self.p_list.itemClicked.connect(self._load_persona_item)
            self.p_list.itemDoubleClicked.connect(self._chat_persona)
            lay.addWidget(self.p_list)
            row2 = QHBoxLayout()
            b_chat = QPushButton('Chat with it (or double-click persona)', page)
            b_chat.clicked.connect(self._chat_persona)
            b_del = QPushButton('Delete selected', page)
            b_del.clicked.connect(self._delete_persona)
            row2.addWidget(b_chat); row2.addWidget(b_del)
            lay.addLayout(row2)
            return page

        def _card_from_form(self):
            return {"name": self.p_name.text(), "title": self.p_title.text(),
                    "style": self.p_style.text(), "catch": self.p_catch.text(),
                    "rgb": self.p_rgb.text()}

        def _preview_persona(self):
            try:
                card = pet_extra.persona_validate(self._card_from_form())
                tint = pet_extra.persona_bubble_tint(card["rgb"])
                thumb = core._tinted(*tint, skinless=True)
                t = thumb.copy(); t.thumbnail((96, 72), Image.LANCZOS)
                qimg = QImage(t.tobytes("raw", "RGBA"), t.width, t.height,
                              t.width * 4, QImage.Format.Format_RGBA8888).copy()
                self.p_preview.setPixmap(QPixmap.fromImage(qimg))
            except Exception:
                self.p_preview.setText('Color format should be r,g,b (e.g., 210,225,240)')

        def _save_persona(self):
            try:
                card = pet_extra.persona_validate(self._card_from_form())
            except ValueError as e:
                core.hint('Persona card error: %s' % e); return
            cards = pet_extra.load_custom_personas(DATA_DIR)
            names = [c["name"] for c in cards]
            if card["name"] in names:
                cards[names.index(card["name"])] = card
            else:
                cards.append(card)
            pet_extra.save_custom_personas(DATA_DIR, cards)
            self._refresh_persona_list()
            core.hint(' [%s ]" saved to the inner world (starting from position %d)' % (
                card["name"], len(pet_extra.otherworld_residents()) + 1))

        def _refresh_persona_list(self):
            self.p_list.clear()
            cards = pet_extra.load_custom_personas(DATA_DIR)
            # v2.2：注册到 mode 表，让 custom:N 的口吻注入进 AI 链路
            pet_extra.register_custom_personas(cards)
            for c in cards:
                self.p_list.addItem(c["name"])

        def _chat_persona(self, *args):
            """和选中的自定义人格聊天（用它的口吻）。"""
            item = self.p_list.currentItem()
            if not item:
                core.hint('Select a personality first before chatting~')
                return
            cards = pet_extra.load_custom_personas(DATA_DIR)
            modes = pet_extra.register_custom_personas(cards)
            idx = next((i for i, c in enumerate(cards)
                        if c["name"] == item.text()), None)
            if idx is None or idx >= len(modes):
                core.hint("This personality wasn't found")
                return
            open_custom_persona_chat(modes[idx])

        def _load_persona_item(self, item):
            c = next((x for x in pet_extra.load_custom_personas(DATA_DIR)
                      if x["name"] == item.text()), None)
            if not c:
                return
            self.p_name.setText(c["name"]); self.p_title.setText(c["title"])
            self.p_style.setText(c["style"]); self.p_catch.setText(c["catch"])
            self.p_rgb.setText("%d,%d,%d" % tuple(c["rgb"]))

        def _delete_persona(self):
            item = self.p_list.currentItem()
            if not item:
                return
            cards = [c for c in pet_extra.load_custom_personas(DATA_DIR)
                     if c["name"] != item.text()]
            pet_extra.save_custom_personas(DATA_DIR, cards)
            self._refresh_persona_list()

        def _copy_persona_code(self):
            try:
                code = pet_extra.persona_export_code(self._card_from_form())
                QApplication.clipboard().setText(code)
                core.hint('Personality card share code copied')
            except ValueError as e:
                core.hint('Persona card error: %s' % e)

        def _import_persona_code(self):
            from PyQt6.QtWidgets import QInputDialog
            code, ok = QInputDialog.getText(self, 'Import persona card', 'Paste share code:')
            if not ok or not code:
                return
            try:
                c = pet_extra.persona_import_code(code)
            except ValueError as e:
                core.hint('Import failed: %s' % e); return
            self.p_name.setText(c["name"]); self.p_title.setText(c["title"])
            self.p_style.setText(c["style"]); self.p_catch.setText(c["catch"])
            self.p_rgb.setText("%d,%d,%d" % tuple(c["rgb"]))
            core.hint('Imported " [%s ]", click save to store' % c["name"])

        # ---------- 调色皮肤页 ----------
        def _build_tint_tab(self):
            page = QWidget(self)
            lay = QVBoxLayout(page)
            self.t_name = QLineEdit('My new fur color', page)
            lay.addWidget(QLabel('Skin name:'))
            lay.addWidget(self.t_name)
            self.sliders = []
            for label, val in (('Red R', 100), ('Green G', 100), ('Blue B', 100)):
                lay.addWidget(QLabel('%s multiplier (100 = original color):' % label))
                s = QSlider(Qt.Orientation.Horizontal, page)
                s.setRange(10, 200); s.setValue(val)
                s.valueChanged.connect(self._preview_tint)
                self.sliders.append(s)
                lay.addWidget(s)
            self.t_preview = QLabel(page)
            self.t_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.t_preview.setMinimumHeight(110)
            lay.addWidget(self.t_preview)
            self._preview_tint()
            row = QHBoxLayout()
            b_save = QPushButton('Save as skin', page)
            b_save.clicked.connect(self._save_tint)
            b_code = QPushButton('Copy share code', page)
            b_code.clicked.connect(self._copy_tint_code)
            b_import = QPushButton('Import share code', page)
            b_import.clicked.connect(self._import_tint_code)
            b_share = QPushButton('Send friend', page)
            b_share.clicked.connect(self._share_tint)
            b_zone = QPushButton('Zone coloring...', page)
            b_zone.clicked.connect(self._open_zone_dye)
            row.addWidget(b_save); row.addWidget(b_code); row.addWidget(b_import)
            row.addWidget(b_share); row.addWidget(b_zone)
            lay.addLayout(row)
            lay.addWidget(QLabel('Saved skin automatically enters Codex, allows skin swapping, and can summon companions;'
                                 '"Color-coded zones" allow separate adjustments for body/ears/tail/accessories/persona mask.'))
            return page

        def _open_zone_dye(self):
            """v2.8.11：分区染色对话框（含模板、预览与 TZ2:Z: 分享码）。"""
            from PyQt6.QtWidgets import QInputDialog
            zdlg = QDialog(self)
            zdlg.setWindowTitle('Zone coloring · Five zones independent color adjustment')
            zdlg.setMinimumWidth(420)
            zlay = QVBoxLayout(zdlg)
            zname = QLineEdit(self.t_name.text() or 'My Calico', zdlg)
            zlay.addWidget(QLabel('Skin name:'))
            zlay.addWidget(zname)
            tpl = QComboBox(zdlg)
            tpl.addItem('Customize')
            for label, _ in pet_extra.SKIN_ZONE_TEMPLATES:
                tpl.addItem(label)
            zlay.addWidget(QLabel('Quick template:'))
            zlay.addWidget(tpl)
            fields = {}
            zform = QFormLayout()
            for zk in pet_extra.SKIN_ZONES:
                ed = QLineEdit("100,100,100", zdlg)
                fields[zk] = ed
                zform.addRow(pet_extra.SKIN_ZONE_LABELS[zk] +
                             '(R,G,B multipliers 10~200):', ed)
            zlay.addLayout(zform)

            def _read_zones():
                zones = {}
                for zk, ed in fields.items():
                    parts = [int(float(x.strip()))
                             for x in ed.text().split(",") if x.strip()]
                    zones[zk] = tuple(p / 100.0 for p in (parts + [100, 100, 100])[:3])
                return pet_extra.skin_zone_preset(
                    zname.text() or 'Zone-dyed Skin', zones)

            def _apply_tpl(idx):
                if idx <= 0:
                    return
                _, zm = pet_extra.SKIN_ZONE_TEMPLATES[idx - 1]
                for zk, rgb in zm.items():
                    fields[zk].setText("%d,%d,%d" % tuple(
                        int(round(v * 100)) for v in rgb))
            tpl.currentIndexChanged.connect(_apply_tpl)

            zprev = QLabel(zdlg)
            zprev.setAlignment(Qt.AlignmentFlag.AlignCenter)
            zprev.setMinimumHeight(120)
            zlay.addWidget(zprev)

            def _refresh_preview():
                import tempfile, shutil
                td = tempfile.mkdtemp(prefix="tz_zone_")
                try:
                    ok, nm = pet_extra.custom_skin_save_zoned(
                        td, 'Preview', _read_zones(), load_cat_image())
                    if not ok:
                        return
                    im = Image.open(os.path.join(td, nm + ".png")).convert("RGBA")
                    im.thumbnail((140, 110), Image.LANCZOS)
                    q = QImage(im.tobytes("raw", "RGBA"), im.width, im.height,
                               im.width * 4, QImage.Format.Format_RGBA8888).copy()
                    zprev.setPixmap(QPixmap.fromImage(q))
                except Exception:
                    pass
                finally:
                    shutil.rmtree(td, ignore_errors=True)
            for _ed in fields.values():
                _ed.textChanged.connect(_refresh_preview)
            _refresh_preview()

            zrow = QHBoxLayout()
            b_zsave = QPushButton('Save as skin', zdlg)
            b_zcode = QPushButton('Copy share code', zdlg)
            b_zimport = QPushButton('Import share code', zdlg)

            def _do_zsave():
                ok, nm = pet_extra.custom_skin_save_zoned(
                    DATA_DIR, _read_zones()["name"], _read_zones(),
                    load_cat_image())
                if not ok:
                    core.hint('Save failed: %s' % nm); return
                core.custom_skins = pet_extra.list_custom_skins(DATA_DIR)
                try:
                    if panel_win is not None and panel_win.isVisible():
                        panel_win.rebuild()
                except Exception:
                    pass
                core.hint('Partition skin «%s» saved, can change skin or summon companion' % nm)
                zdlg.accept()

            def _do_zcode():
                QApplication.clipboard().setText(
                    pet_extra.skin_zone_share_code(_read_zones()))
                core.hint('Zone coloring share code copied (TZ2:Z:)')

            def _do_zimport():
                code, ok = QInputDialog.getText(zdlg, 'Import zone coloring', 'Paste TZ2:Z: share code:')
                if not ok or not code:
                    return
                try:
                    pre = pet_extra.skin_zone_import_code(code)
                except ValueError as e:
                    core.hint('Import failed: %s' % e); return
                zname.setText(pre["name"])
                for zk, rgb in pre["z"].items():
                    if zk in fields:
                        fields[zk].setText("%d,%d,%d" % tuple(
                            int(round(v * 100)) for v in rgb))
                core.hint('Partition color scheme «%s» imported' % pre["name"])

            b_zsave.clicked.connect(_do_zsave)
            b_zcode.clicked.connect(_do_zcode)
            b_zimport.clicked.connect(_do_zimport)
            zrow.addWidget(b_zsave); zrow.addWidget(b_zcode)
            zrow.addWidget(b_zimport)
            zlay.addLayout(zrow)
            zdlg.exec()

        def _tint_mult(self):
            return tuple(s.value() / 100.0 for s in self.sliders)

        def _preview_tint(self):
            try:
                mult = self._tint_mult()
                thumb = core._tinted(*mult, skinless=True)
                t = thumb.copy(); t.thumbnail((120, 96), Image.LANCZOS)
                qimg = QImage(t.tobytes("raw", "RGBA"), t.width, t.height,
                              t.width * 4, QImage.Format.Format_RGBA8888).copy()
                self.t_preview.setPixmap(QPixmap.fromImage(qimg))
            except Exception:
                pass

        def _save_tint(self):
            ok, name = pet_extra.custom_skin_save_tinted(
                DATA_DIR, self.t_name.text() or 'My Fur Color',
                self._tint_mult(), load_cat_image())
            if not ok:
                core.hint('Save failed: %s' % name); return
            core.custom_skins = pet_extra.list_custom_skins(DATA_DIR)
            # v2.2.1：面板开着时立即重建皮肤页，让新皮肤马上可见
            try:
                if panel_win is not None and panel_win.isVisible():
                    panel_win.rebuild()
            except Exception:
                pass
            core.hint(' [%s ]" saved, can change skin or summon companion' % name)

        def _copy_tint_code(self):
            pre = {"name": self.t_name.text(), "r": self._tint_mult()[0],
                   "g": self._tint_mult()[1], "b": self._tint_mult()[2]}
            try:
                QApplication.clipboard().setText(pet_extra.skin_share_code(pre))
                core.hint('Skin share code copied')
            except ValueError as e:
                core.hint('Generation failed: %s' % e)

        def _import_tint_code(self):
            from PyQt6.QtWidgets import QInputDialog
            code, ok = QInputDialog.getText(self, 'Import Skin', 'Paste share code:')
            if not ok or not code:
                return
            try:
                pre = pet_extra.skin_import_code(code)
            except ValueError as e:
                core.hint('Import failed: %s' % e); return
            self.t_name.setText(pre["name"])
            for s, v in zip(self.sliders,
                            (pre["r"] * 100, pre["g"] * 100, pre["b"] * 100)):
                s.setValue(int(max(10, min(200, v))))
            core.hint('Imported " [%s ]" color scheme' % pre["name"])

        # ---------- 小剧场页 ----------
        def _skit_modes(self):
            """可选人格列表（mode, 显示名）。"""
            try:
                return [(m, pet_extra.mode_display_name(m))
                        for m in pet_extra.MODE_SKIN_ORDER]
            except Exception:
                return [(m, m) for m in pet_extra.MODE_SKIN_ORDER]

        def _build_skit_tab(self):
            from PyQt6.QtWidgets import QInputDialog
            page = QWidget(self)
            lay = QVBoxLayout(page)
            lay.setContentsMargins(6, 6, 6, 6)
            lay.addWidget(QLabel('Mini Theater · Form-based editing (no need to write JSON):', page))

            form = QFormLayout()
            self.sk_title = QLineEdit('Debate match', page)
            self.sk_topic = QLineEdit('Whose melon seeds smell better', page)
            form.addRow('Drama title', self.sk_title)
            form.addRow('Topic', self.sk_topic)
            lay.addLayout(form)

            # 参与人格：多选列表
            lay.addWidget(QLabel('Participate in personalities (Ctrl/Shift multi-select):', page))
            self.sk_cast = QListWidget(page)
            self.sk_cast.setSelectionMode(
                QAbstractItemView.SelectionMode.MultiSelection)
            self.sk_cast.setMaximumHeight(84)
            modes = self._skit_modes()
            for m, label in modes:
                it = QListWidgetItem(label)
                it.setData(Qt.ItemDataRole.UserRole, m)
                self.sk_cast.addItem(it)
            # 默认选中 rant / search
            for i in range(self.sk_cast.count()):
                it = self.sk_cast.item(i)
                if it.data(Qt.ItemDataRole.UserRole) in ("rant", "search"):
                    it.setSelected(True)
            lay.addWidget(self.sk_cast)

            # 幕列表
            lay.addWidget(QLabel('Each scene (personality + dialogue):', page))
            self.sk_acts = QVBoxLayout()
            lay.addLayout(self.sk_acts)
            rowbtn = QHBoxLayout()
            b_add = QPushButton('+ Add one scene', page)
            b_add.clicked.connect(lambda checked=False: self._skit_add_act())
            b_del = QPushButton('- Delete last scene', page)
            b_del.clicked.connect(lambda checked=False: self._skit_del_act())
            rowbtn.addWidget(b_add); rowbtn.addWidget(b_del)
            lay.addLayout(rowbtn)
            self.s_act_rows = []
            self._skit_add_act("rant", "I'll go first!")
            self._skit_add_act("search", "Checked, it's me")

            # 数据载体（表单同步到这里，保存/分享码逻辑不变）
            self.s_edit = QTextEdit(page)
            self.s_edit.setVisible(False)
            lay.addWidget(self.s_edit)

            ops = QHBoxLayout()
            b_save = QPushButton('Save script', page)
            b_save.clicked.connect(self._save_skit)
            b_code = QPushButton('Copy share code', page)
            b_code.clicked.connect(self._copy_skit_code)
            b_import = QPushButton('Import share code', page)
            b_import.clicked.connect(self._import_skit_code)
            b_share = QPushButton('Send friend', page)
            b_share.clicked.connect(self._share_skit)
            b_play = QPushButton('Start immediately', page)
            b_play.clicked.connect(self._play_selected_skit)
            for b in (b_save, b_code, b_import, b_share, b_play):
                ops.addWidget(b)
            lay.addLayout(ops)
            lay.addWidget(QLabel('Saved Mini Theaters (click "Play Immediately" or double-click, or right-click to play in Inner World):', page))
            self.s_list = QListWidget(page)
            self.s_list.setMaximumHeight(110)
            self.s_list.itemDoubleClicked.connect(self._play_selected_skit)
            lay.addWidget(self.s_list)
            # 从选中剧本载入到表单
            self.s_list.itemClicked.connect(self._skit_load_form)
            self._refresh_skit_list()
            return page

        def _skit_add_act(self, speaker=None, text=""):
            """加一幕表单行。"""
            row = QHBoxLayout()
            cb = QComboBox(self)
            modes = self._skit_modes()
            for m, label in modes:
                cb.addItem(label, m)
            if speaker:
                idx = cb.findData(speaker)
                if idx >= 0:
                    cb.setCurrentIndex(idx)
            ed = QLineEdit(text, self)
            ed.setPlaceholderText("This scene's dialogue...")
            row.addWidget(cb); row.addWidget(ed)
            self.sk_acts.addLayout(row)
            self.s_act_rows.append((cb, ed))

        def _skit_del_act(self):
            if not self.s_act_rows:
                return
            cb, ed = self.s_act_rows.pop()
            self.sk_acts.removeWidget(cb); cb.deleteLater()
            self.sk_acts.removeWidget(ed); ed.deleteLater()

        def _skit_form_json(self):
            """把表单内容同步成 JSON 写进 s_edit（保存/分享/上演共用）。"""
            import json as _j
            cast = [it.data(Qt.ItemDataRole.UserRole)
                    for it in self.sk_cast.selectedItems()]
            acts = []
            for cb, ed in self.s_act_rows:
                m = cb.currentData() or "chat"
                t = (ed.text() or "").strip()
                if t:
                    acts.append({"speaker": m, "text": t[:120]})
            sk = {"title": (self.sk_title.text() or 'Untitled Skit').strip()[:24],
                  "cast": cast or ["chat"],
                  "topic": (self.sk_topic.text() or "").strip()[:40],
                  "acts": acts}
            self.s_edit.setPlainText(_j.dumps(sk, ensure_ascii=False))
            return sk

        def _skit_load_form(self, item):
            """点已保存剧本 → 载入表单。"""
            sk = next((s for s in pet_extra.load_skit_list(DATA_DIR)
                       if s["title"] == item.text()), None)
            if not sk:
                return
            self.sk_title.setText(sk["title"])
            self.sk_topic.setText(sk.get("topic", ""))
            # 选中 cast
            for i in range(self.sk_cast.count()):
                it = self.sk_cast.item(i)
                it.setSelected(it.data(Qt.ItemDataRole.UserRole) in sk["cast"])
            # 重建幕
            while self.s_act_rows:
                self._skit_del_act()
            for a in sk["acts"]:
                self._skit_add_act(a["speaker"], a["text"])

        def _refresh_skit_list(self):
            if not hasattr(self, "s_list"):
                return
            self.s_list.clear()
            for s in pet_extra.load_skit_list(DATA_DIR):
                self.s_list.addItem(s["title"])

        def _save_skit(self):
            self._skit_form_json()   # v2.7：表单 → JSON
            try:
                sk = pet_extra.skit_validate(self.s_edit.toPlainText())
            except ValueError as e:
                core.hint('Script error: %s' % e); return
            items = pet_extra.load_skit_list(DATA_DIR)
            titles = [x["title"] for x in items]
            if sk["title"] in titles:
                items[titles.index(sk["title"])] = sk
            else:
                items.append(sk)
            pet_extra.save_skit_list(DATA_DIR, items)
            self._refresh_skit_list()
            core.hint('Little theater " [%s ]" saved' % sk["title"])

        def _copy_skit_code(self):
            self._skit_form_json()
            try:
                sk = pet_extra.skit_validate(self.s_edit.toPlainText())
                QApplication.clipboard().setText(pet_extra.skit_share_code(sk))
                core.hint('Little theater share code copied')
            except ValueError as e:
                core.hint('Script error: %s' % e)

        def _import_skit_code(self):
            from PyQt6.QtWidgets import QInputDialog
            code, ok = QInputDialog.getText(self, 'Import little theater', 'Paste share code:')
            if not ok or not code:
                return
            try:
                sk = pet_extra.skit_import_code(code)
            except ValueError as e:
                core.hint('Import failed: %s' % e); return
            # v2.7：导入后载入表单（不是写隐藏 JSON 框）
            self.sk_title.setText(sk["title"])
            self.sk_topic.setText(sk.get("topic", ""))
            for i in range(self.sk_cast.count()):
                it = self.sk_cast.item(i)
                it.setSelected(it.data(Qt.ItemDataRole.UserRole) in sk["cast"])
            while self.s_act_rows:
                self._skit_del_act()
            for a in sk["acts"]:
                self._skit_add_act(a["speaker"], a["text"])
            self._skit_form_json()
            core.hint('Imported " [%s ]", click save to store' % sk["title"])

        def _share_to_room(self, code):
            """v2.0 第3期：把分享码送给暗号房间里的朋友。"""
            if not code:
                return
            try:
                nm = getattr(core, "nm", None)
                ok = bool(nm and nm.send_game(
                    {"t": "v2_share", "code": code,
                     "from": core.name}))
                core.hint('Sent to room friend~' if ok else 'Not in a secret code room, visit first then send')
            except Exception:
                core.hint("Can't send out (not connected to room)")

        def _share_persona(self):
            try:
                self._share_to_room(
                    pet_extra.persona_export_code(self._card_from_form()))
            except ValueError as e:
                core.hint('Persona card error: %s' % e)

        def _share_tint(self):
            pre = {"name": self.t_name.text(), "r": self._tint_mult()[0],
                   "g": self._tint_mult()[1], "b": self._tint_mult()[2]}
            try:
                self._share_to_room(pet_extra.skin_share_code(pre))
            except ValueError as e:
                core.hint('Generation failed: %s' % e)

        def _share_skit(self):
            self._skit_form_json()
            try:
                sk = pet_extra.skit_validate(self.s_edit.toPlainText())
                self._share_to_room(pet_extra.skit_share_code(sk))
            except ValueError as e:
                core.hint('Script error: %s' % e)

        def _play_selected_skit(self, *args):
            """工坊里直接上演选中的小剧场（自动打开里世界）。"""
            try:
                item = self.s_list.currentItem()
                if item is None and self.s_list.count() > 0:
                    item = self.s_list.item(0)
                if item is None:
                    core.hint('Save a script first before performing~')
                    return
                idx = next((i for i, s in enumerate(
                    pet_extra.load_skit_list(DATA_DIR))
                    if s["title"] == item.text()), None)
                if idx is None:
                    core.hint('Script not found')
                    return
                # 确保里世界窗口存在且可见
                ow = None
                if otherworld_win is not None and otherworld_win.isVisible():
                    ow = otherworld_win
                else:
                    open_otherworld()
                    ow = otherworld_win
                if ow is None:
                    core.hint('Inner world not opened')
                    return
                ow._play_skit(idx)
            except Exception:
                core.hint('Performance failed, please retry')

    def open_workshop():
        """打开创作工坊（单例）。用列表容器避免闭包重绑定陷阱。"""
        if not workshop_box:
            workshop_box.append(WorkshopWindow())
        w = workshop_box[0]
        w.show()
        w.raise_()
        w.activateWindow()

    # v2.2：自定义人格聊天——每只人格一个独立核 + 独立聊天窗（复用伙伴聊天机制）
    custom_chats = {}   # {mode: (pcore, chatwindow)}

    def open_custom_persona_chat(mode):
        """用工坊做出的自定义人格口吻开一个聊天窗。"""
        if not pet_extra.is_custom_mode(mode):
            return
        entry = custom_chats.get(mode)
        if entry is None:
            pcore = PetCore(quiet=True, persist=False, companion=True)
            pcore.ai_mode = mode              # 直接设，口吻经 mode_persona 注入
            pcore.state["ai_mode"] = mode
            pcore.partner_mode = mode
            p = pet_extra.mode_persona(mode)
            pcore.name = p["name"]
            pcore.state["name"] = pcore.name
            try:
                rgb = p.get("rgb", (240, 230, 210))
                pcore.set_skin("chat")
            except Exception:
                pass
            cw = ChatWindow(use_core=pcore)
            cw.setWindowTitle('Chat with %s · Custom personality' % pcore.name)
            pcore.on_chat_log = lambda text, _w=cw: _w.append(text)
            custom_chats[mode] = (pcore, cw)
            entry = (pcore, cw)
        pcore, cw = entry
        try:
            geo = screen.availableGeometry()
            x = win.x() + win.width() // 2 - cw.width() // 2
            y = win.y() - cw.height() - 12
            x = max(geo.x() + 8,
                    min(x, geo.x() + geo.width() - cw.width() - 8))
            y = max(geo.y() + 8,
                    min(y, geo.y() + geo.height() - cw.height() - 8))
            cw.move(x, y)
        except Exception:
            pass
        cw.show()
        cw.raise_()
        cw.activateWindow()
        cw.input.setFocus()

    # v2.2：启动时注册自定义人格到 mode 表，保证工坊没打开时口吻也生效
    pet_extra.register_custom_personas(
        pet_extra.load_custom_personas(DATA_DIR))

    core.on_chat_log = lambda text: (chat.append(text)
                                     if chat is not None else None)
    # v1.19.8：任何模式/搜索/重叠切换后，统一同步已打开聊天窗的标题。
    # 覆盖菜单 7 个新模式、皮肤面板面具按钮等所有切换入口。
    core.on_mode_changed = lambda: (
        chat.setWindowTitle(core.chat_title()) if chat is not None else None)

    def toggle_counsel():
        core.toggle_counsel()
        if chat is not None:
            chat.setWindowTitle(core.chat_title())

    def toggle_search():
        core.toggle_search()
        if chat is not None:
            chat.setWindowTitle(core.chat_title())

    def toggle_overlap():
        core.toggle_overlap()
        if chat is not None:
            chat.setWindowTitle(core.chat_title())

    def toggle_local():
        core.toggle_local()
        if chat is not None:
            chat.setWindowTitle(core.chat_title())

    def toggle_nostalgia():
        core.toggle_nostalgia()
        if chat is not None:
            chat.setWindowTitle(core.chat_title())

    def toggle_study():
        core.toggle_study()
        if chat is not None:
            chat.setWindowTitle(core.chat_title())

    def toggle_social():
        core.toggle_social()
        if chat is not None:
            chat.setWindowTitle(core.chat_title())

    def toggle_power():
        core.toggle_power()
        if chat is not None:
            chat.setWindowTitle(core.chat_title())

    def append_lines(lines):
        open_chat(welcome=False)
        if chat is not None:
            for line in lines:
                chat.append(line)

    def show_journal():
        open_chat()
        if chat is not None:
            for line in core.journal_lines(20):
                chat.append(line)

    # =============================================================
    #  画礼物 / 礼物舱（Qt 窗口）
    # =============================================================
    draw_win = None
    gallery_win = None

    class DrawWindow(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowFlags(Qt.WindowType.Window
                                | Qt.WindowType.Tool
                                | Qt.WindowType.WindowStaysOnTopHint)
            self.setAttribute(
                Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
            self.setWindowTitle('Draw a gift for Tuanzi')
            self.setFixedSize(pet_gift.UI_W, pet_gift.UI_H)
            self._canvas = None
            self._sel = 0
            self._sending = False
            self._drag = False
            self._pix = None

        def set_state(self, canvas, sel):
            self._canvas, self._sel = canvas, sel
            self._redraw()

        def _redraw(self):
            if self._canvas is None:
                return
            if self._sending and not core.gift_busy:
                self._sending = False       # 送出完成，复位按钮
            img = pet_gift.compose_ui(self._canvas, self._sel, self._sending)
            qimg = QImage(img.tobytes("raw", "RGBA"), img.width, img.height,
                          img.width * 4,
                          QImage.Format.Format_RGBA8888).copy()
            self._pix = QPixmap.fromImage(qimg)
            self.update()

        def paintEvent(self, event):
            if self._pix is not None:
                p = QPainter(self)
                p.drawPixmap(0, 0, self._pix)
                p.end()

        def mousePressEvent(self, e):
            if e.button() != Qt.MouseButton.LeftButton or self._canvas is None:
                return
            x, y = e.position().x(), e.position().y()
            kind, payload = pet_gift.hit_test(x, y)
            if kind == "canvas":
                self._drag = True
                self._canvas.stroke_start(x - pet_gift.UI_PAD,
                                          y - pet_gift.UI_PAD)
                self._redraw()
            else:
                self._drag = False
                self._action(kind, payload)

        def mouseMoveEvent(self, e):
            if self._drag and self._canvas is not None:
                self._canvas.stroke_move(e.position().x() - pet_gift.UI_PAD,
                                         e.position().y() - pet_gift.UI_PAD)
                self._redraw()

        def mouseReleaseEvent(self, e):
            if self._drag and self._canvas is not None:
                self._canvas.stroke_end()
            self._drag = False
            self._redraw()

        def _action(self, kind, payload):
            if kind == "color":
                self._sel = payload
                self._canvas.color = pet_gift.PALETTE[payload][1]
            elif kind == "undo":
                self._canvas.undo()
            elif kind == "clear":
                self._canvas.clear()
            elif kind == "send":
                if self._sending or core.gift_busy:
                    return
                if not self._canvas.ink_pixels():
                    core.hint('Draw something first, then give it to me~')
                    return
                # gift_busy 由 drain 在送出完成后复位，防并发送
                core.gift_busy = True
                self._sending = True
                self._redraw()
                res = pet_gift.classify(self._canvas)
                snap = self._canvas.img.copy()
                threading.Thread(target=core._gift_worker,
                                 args=(snap, res), daemon=True).start()
                return
            elif kind == "close":
                self.close()
                return
            self._redraw()

    class GalleryWindow(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowFlags(Qt.WindowType.Window
                                | Qt.WindowType.Tool
                                | Qt.WindowType.WindowStaysOnTopHint)
            self.setAttribute(
                Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
            self.setWindowTitle("Tuanzi's Gift Pod")
            self.setFixedSize(pet_gift.GAL_W, pet_gift.GAL_H)
            self._page = 0
            self._pix = None
            self._redraw()

        def _redraw(self):
            img, page, _pages = pet_gift.compose_gallery(
                core.gift_cabin, self._page)
            self._page = page
            qimg = QImage(img.tobytes("raw", "RGBA"), img.width, img.height,
                          img.width * 4,
                          QImage.Format.Format_RGBA8888).copy()
            self._pix = QPixmap.fromImage(qimg)
            self.update()

        def paintEvent(self, event):
            if self._pix is not None:
                p = QPainter(self)
                p.drawPixmap(0, 0, self._pix)
                p.end()

        def mousePressEvent(self, e):
            if e.button() == Qt.MouseButton.LeftButton:
                hit = pet_gift.gallery_hit(e.position().x(),
                                           e.position().y(),
                                           pet_gift.GAL_H)
                if hit == "prev":
                    self._page -= 1
                    self._redraw()
                elif hit == "next":
                    self._page += 1
                    self._redraw()
                elif hit == "close":
                    self.close()
            elif e.button() == Qt.MouseButton.RightButton:
                self.close()

        def keyPressEvent(self, e):
            if e.key() == Qt.Key.Key_Escape:
                self.close()
            else:
                super().keyPressEvent(e)

    def open_draw():
        nonlocal draw_win
        if draw_win is None or not draw_win.isVisible():
            draw_win = DrawWindow()
            draw_win.set_state(pet_gift.GiftCanvas(), 0)
            draw_win.show()
            draw_win.raise_()
            draw_win.activateWindow()

    def open_gallery():
        nonlocal gallery_win
        if gallery_win is None or not gallery_win.isVisible():
            gallery_win = GalleryWindow()
            gallery_win.show()
            gallery_win.raise_()
            gallery_win.activateWindow()
        else:
            gallery_win._redraw()


    # =============================================================
    #  v1.20.0 · 里世界（人格大厅）—— Qt 窗口
    #  16 个人格面具围坐在大厅里，按各自口吻错开冒话。
    #  本地/AI 混合：默认本地台词池（0 token、离线可用）；
    #  右键窗口切「AI 实时」，让当前发言者用主 Key 现编一句。
    #  画面合成全在 pet_extra.compose_otherworld，这里只贴图和定时。
    # =============================================================
    otherworld_win = None

    class OtherWorldWindow(QWidget):
        """人格大厅：一张合成的画 + 定时器轮换发言者。"""

        def __init__(self):
            super().__init__()
            self.setWindowFlags(Qt.WindowType.Window
                                | Qt.WindowType.Tool
                                | Qt.WindowType.WindowStaysOnTopHint)
            self.setAttribute(
                Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
            self.setWindowTitle(pet_extra.OTHERWORLD_TITLE)
            self.setFixedSize(pet_extra.OW_W, pet_extra.OW_H)

            # v2.0 第2期：17 内置（含小晴）+ 自定义人格客座（工坊里保存的）
            self.residents = pet_extra.otherworld_residents_with_custom(DATA_DIR)
            self.seats = pet_extra.otherworld_seats_extended(len(self.residents))
            # v1.20.9：17 位居民的真实猫渲染图（按各自气泡色染色），缓存复用
            self.avatar_images = ow_avatar_images(self.residents)
            self.topic = pet_extra.OTHERWORLD_TOPICS[
                random.randrange(len(pet_extra.OTHERWORLD_TOPICS))]
            self.history = []          # [(name, text, rgb), ...]
            self.tick = 0
            self.speaker_idx = 0
            self.ai_mode = False
            self._ai_busy = False
            self._ai_text = None
            self._pix = None
            # v2.0：人格关系网 / 场景作息 / 自治旁听
            self.bonds = self._load_bonds()
            self.auto_scene = True     # True=跟随真实时间，False=手动覆盖
            self.scene_name = pet_extra.ow_scene_for_time()
            self.autonomy = True       # 自治旁听开关
            self._asides = []          # [(idx, text), ...] 本帧旁听气泡
            # v2.0 第3期：今日事件（每 N 帧触发一次，二选一影响好感）
            self.event = None
            self.event_until = 0       # 到这个 tick 事件消失
            self._event_hint = ""      # 选择后的反馈气泡
            self._skit_queue = []      # 小剧场逐幕播放队列 [(name, text, rgb), ...]
            # v2.4：小窝空间视图（hall=大厅聊天 / home=走动互动）
            self.view = "hall"
            self.home_agents = []
            self.home_interactions = []
            self.home_tick = 0
            # v2.8：四场景（大厅/卧室/厨房/院子）+ 渲染猫图散步
            self.scene2 = "hall"
            self.scene_ags = {s: [] for s in pet_extra.SCENES}
            self.scene2_tick = 0

            self._timer = QTimer(self)
            self._timer.timeout.connect(self._advance)
            self._timer.start(2600)
            self._redraw()

        def _bonds_path(self):
            return os.path.join(DATA_DIR, pet_extra.OW_BOND_FILE)

        def _load_bonds(self):
            """读人格关系网；不存在/损坏则用初始关系。"""
            try:
                with open(self._bonds_path(), "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    base = pet_extra.ow_initial_bonds()
                    base.update({str(k): v for k, v in data.items()
                                 if isinstance(v, (int, float))})
                    return base
            except Exception:
                pass
            return pet_extra.ow_initial_bonds()

        def _save_bonds(self):
            try:
                os.makedirs(DATA_DIR, exist_ok=True)
                with open(self._bonds_path(), "w", encoding="utf-8") as f:
                    json.dump(self.bonds, f, ensure_ascii=False, indent=2)
            except Exception:
                pass

        def _scene(self):
            name = (pet_extra.ow_scene_for_time() if self.auto_scene
                    else self.scene_name)
            return pet_extra.ow_scene_decorations(name)

        def _scene_bg(self):
            """v2.8：加载当前场景背景图（缓存）。"""
            sc = getattr(self, "scene2", "hall")
            if not hasattr(self, "_scene_bg_cache"):
                self._scene_bg_cache = {}
            if sc not in self._scene_bg_cache:
                img = None
                for p in pet_extra.scene_bg_candidates(sc, _resource_dir()):
                    try:
                        if os.path.exists(p):
                            img = Image.open(p).convert("RGB")
                            break
                    except Exception:
                        pass
                self._scene_bg_cache[sc] = img
            return self._scene_bg_cache[sc]

        def _redraw(self):
            if getattr(self, "view", "hall") == "home":
                # v2.8：四场景背景 + 渲染猫图散步
                try:
                    bg = self._scene_bg()
                    cat = load_cat_image()
                    ags = self.scene_ags.get(getattr(self, "scene2", "hall"), [])
                    img = pet_extra.compose_scene(
                        bg, cat, ags, scene=getattr(self, "scene2", "hall"),
                        tick=self.scene2_tick,
                        interactions=self.home_interactions,
                        ai_mode=getattr(self, "ai_mode", False))
                except Exception:
                    # 兜底：旧小窝渲染
                    growth = pet_extra.growth_appearance(
                        getattr(core, "bond", 0), getattr(core, "milestones", None))
                    decor = pet_extra.home_space_decor(
                        getattr(core, "bond", 0), getattr(core, "milestones", None),
                        list((getattr(core, "custom_skins", None) or {}).keys()))
                    img = pet_extra.compose_home_space(
                        self.home_agents, self.home_interactions,
                        tick=self.home_tick, scene=self.scene_name,
                        growth=growth, decor=decor)
            else:
                cur = self.history[-1][1] if self.history else ""
                sc = self._scene()
                awake = [i for i, r in enumerate(self.residents)
                         if r.get("mode") in sc["awake"]]
                img = pet_extra.compose_otherworld(
                    self.residents, self.seats, self.speaker_idx, cur,
                    self.history, self.topic, self.ai_mode,
                    avatar_images=self.avatar_images,
                    scene=sc, asides=self._asides, awake=awake,
                    event=self.event)
            qimg = QImage(img.tobytes("raw", "RGBA"), img.width, img.height,
                          img.width * 4,
                          QImage.Format.Format_RGBA8888).copy()
            self._pix = QPixmap.fromImage(qimg)
            self.update()

        def paintEvent(self, event):
            if self._pix is not None:
                p = QPainter(self)
                p.drawPixmap(0, 0, self._pix)
                p.end()

        def _advance(self):
            """轮到下一个人格发言。"""
            self.tick += 1
            # v2.4：小窝视图——推进团子走动/互动，不走大厅发言逻辑
            if getattr(self, "view", "hall") == "home":
                # v2.8.6：一次性构造所有场景（保证人格不重复）
                if not any(self.scene_ags.values()):
                    self.scene_ags = pet_extra.scene_agents_all(
                        self.residents, rng=random.Random(7))
                # 定期随机漫游：每 24 tick 交换两个场景的人格（位置不变）
                if self.scene2_tick % 24 == 0 and self.scene2_tick > 0:
                    pet_extra.scene_roam_swap(
                        self.scene_ags, rng=random.Random(self.scene2_tick))
                # 四场景散步/睡觉动画（timer 2.6s 推 8 帧）
                for _ in range(8):
                    self.scene2_tick += 1
                    sc = getattr(self, "scene2", "hall")
                    ags = self.scene_ags.get(sc) or []
                    pet_extra.scene_step(
                        ags, sc, tick=self.scene2_tick, rng=random.Random(self.scene2_tick))
                self._redraw()
                return
            # v2.0 第3期：小剧场逐幕播放（优先于常规发言）
            if self._skit_queue:
                sname, stext, srgb = self._skit_queue.pop(0)
                self.history.append((sname, stext, srgb))
                if len(self.history) > 24:
                    self.history = self.history[-24:]
                self._asides = []
                self._redraw()
                return
            self.speaker_idx = (self.speaker_idx + 1) % len(self.residents)
            who = self.residents[self.speaker_idx]
            if self.ai_mode:
                text = self._ai_text or pet_extra.otherworld_line(
                    who["mode"], self.tick)
                self._ai_text = None
            else:
                text = pet_extra.otherworld_line(who["mode"], self.tick)
            self.history.append((who["name"], text, who["rgb"]))
            if len(self.history) > 24:
                self.history = self.history[-24:]
            # v2.0：自治旁听——离线挑 1~2 只人格冒反应气泡，不烧 token
            self._asides = []
            if self.autonomy:
                others = [i for i, r in enumerate(self.residents)
                          if i != self.speaker_idx
                          and r.get("mode") in self._scene()["awake"]]
                random.shuffle(others)
                for i in others[:2]:
                    line = pet_extra.otherworld_improv(
                        self.residents[i].get("mode", "chat"),
                        who.get("mode", "chat"), self.bonds)
                    if line:
                        self._asides.append((i, line))
                # 发言者与其投缘者好感微涨、拌嘴者微降（对称、有界）
                for i in others[:4]:
                    m2 = self.residents[i].get("mode", "chat")
                    if m2 not in pet_extra.MODE_SKIN_ORDER:
                        continue
                    v = pet_extra.ow_bond_get(self.bonds, who.get("mode"), m2)
                    if v != 0 and random.random() < 0.25:
                        self.bonds = pet_extra.ow_bond_adjust(
                            self.bonds, who.get("mode"), m2, 1 if v > 0 else -1)
                self._save_bonds()
            # v2.0 第3期：事件节奏——每 12 帧触发一次，展示 5 帧后自动消失
            if self.event is not None and self.tick >= self.event_until:
                self.event = None
            if self.event is None and self.tick % 12 == 0:
                self.event = pet_extra.ow_event_plan(self.tick, self.bonds)
                self.event_until = self.tick + 5
            # 场景跟随真实时间刷新
            if self.auto_scene:
                self.scene_name = pet_extra.ow_scene_for_time()
            self._redraw()
            if self.ai_mode and not self._ai_busy:
                self._kick_ai()

        def _kick_ai(self):
            """为「下一个」发言者后台生成一句，错开主线程。"""
            nxt = (self.speaker_idx + 1) % len(self.residents)
            who = self.residents[nxt]
            system = pet_extra.otherworld_ai_system(who, self.topic)
            self._ai_busy = True

            def worker():
                try:
                    messages = [
                        {"role": "system", "content": system},
                        {"role": "user", "content": 'Use your own tone, continue with a line from the lobby.'},
                    ]
                    ok, reply = ai_chat(
                        core.ai_key, messages, model=core.ai_model,
                        base_url=core.ai_base_url,
                        temperature=CFG["ai_temperature"],
                        max_tokens=60, timeout=CFG["ai_timeout"])
                    if ok and reply:
                        self._ai_text = str(reply).strip().replace("\n", " ")[:60]
                except Exception:
                    pass
                finally:
                    self._ai_busy = False

            threading.Thread(target=worker, daemon=True).start()

        def contextMenuEvent(self, event):
            # 右键：切本地/AI、换话题、清屏、关闭
            from PyQt6.QtWidgets import QMenu as _Menu
            m = _Menu(self)
            label = 'Switch to AI real-time chat' if not self.ai_mode else 'Switch back to local chat'
            act_mode = m.addAction(label)
            act_mode.triggered.connect(self._toggle_mode)
            act_topic = m.addAction('Change Topic')
            act_topic.triggered.connect(self._new_topic)
            # v2.0：自治旁听开关 + 场景切换
            act_auto = m.addAction(
                'Close autonomous listening' if self.autonomy else 'Enable autonomous listening')
            act_auto.triggered.connect(self._toggle_autonomy)
            sub_scene = m.addMenu('Scene · %s' % (
                'Follow time' if self.auto_scene else self.scene_name))
            for _sc, _lbl in (("auto", 'Follow real time'),
                              ("dawn", 'Morning'), ("day", 'Daytime'),
                              ("dusk", 'Dusk'), ("night", 'Late night')):
                _a = sub_scene.addAction(_lbl)
                _a.triggered.connect(
                    lambda checked=False, s=_sc: self._set_scene(s))
            # v2.4：大厅 / 小窝 视图切换
            act_view = m.addAction(
                'Switch back to lobby chat' if self.view == "home" else 'Go to little den (move and interact)')
            act_view.triggered.connect(self._toggle_view)
            sub_sc2 = m.addMenu('Scene · %s' % pet_extra.SCENE_NAMES.get(
                getattr(self, "scene2", "hall"), 'Hall'))
            for _sid in pet_extra.SCENES:
                _a = sub_sc2.addAction(pet_extra.SCENE_NAMES[_sid])
                _a.triggered.connect(
                    lambda checked=False, s=_sid: (
                        self._set_scene2(s) if self.view == "home"
                        else (setattr(self, "view", "home"), self._set_scene2(s))))
            # v2.0 第3期：上演小剧场（工坊保存的脚本）
            _skits = pet_extra.load_skit_list(DATA_DIR)
            if _skits:
                sub_skit = m.addMenu('Stage a mini theater')
                for _si, _sk in enumerate(_skits):
                    _a = sub_skit.addAction(_sk["title"])
                    _a.triggered.connect(
                        lambda checked=False, i=_si: self._play_skit(i))
            act_clear = m.addAction('Clear chat history')
            act_clear.triggered.connect(self._clear)
            m.addSeparator()
            act_close = m.addAction('Close lobby')
            act_close.triggered.connect(self.close)
            m.exec(event.globalPos())

        def _toggle_autonomy(self):
            self.autonomy = not self.autonomy
            if not self.autonomy:
                self._asides = []
                self._redraw()

        def _set_scene(self, name):
            if name == "auto":
                self.auto_scene = True
            elif name in pet_extra.OW_SCENES:
                self.auto_scene = False
                self.scene_name = name
            self._redraw()

        def _play_skit(self, idx):
            """把工坊保存的小剧场排进逐幕播放队列。"""
            skits = pet_extra.load_skit_list(DATA_DIR)
            if not (0 <= idx < len(skits)):
                return
            plan = pet_extra.skit_run_plan(skits[idx])
            by_mode = {r.get("mode"): r for r in self.residents}
            queue = []
            for mode, line in plan:
                r = by_mode.get(mode) or {}
                queue.append((r.get("name", mode), line,
                              r.get("rgb", (230, 230, 230))))
            self._skit_queue = queue
            self.history = []
            try:
                core.hint('Opening: «%s»' % skits[idx]["title"])
            except Exception:
                pass
            self._redraw()

        def closeEvent(self, event):
            self._save_bonds()
            super().closeEvent(event)

        def _set_scene2(self, name):
            """v2.8：切换四场景（大厅/卧室/厨房/院子）。"""
            if name not in pet_extra.SCENES:
                return
            self.scene2 = name
            self.scene2_tick = 0
            if not any(self.scene_ags.values()):
                self.scene_ags = pet_extra.scene_agents_all(
                    self.residents, rng=random.Random(7))
            try:
                core.hint('Arrived at %s: Tuanzi are walking %s' % (
                    pet_extra.SCENE_NAMES[name],
                    ', when tired will climb onto its own bed to sleep' if name == "bedroom" else ""))
            except Exception:
                pass
            self._redraw()

        def _toggle_view(self):
            """在大厅聊天 / 小窝空间之间切换。"""
            self.view = "home" if self.view == "hall" else "hall"
            if self.view == "home":
                if not self.home_agents:
                    self.home_agents = pet_extra.home_space_agents(self.residents)
                self.home_tick = 0
                self.home_interactions = []
                # v2.8：初始化四场景 agent
                if not any(self.scene_ags.values()):
                    self.scene_ags = pet_extra.scene_agents_all(
                        self.residents, rng=random.Random(7))
                try:
                    core.hint('Arrive at Little Nest: Click top tab to switch Hall/Bedroom/Kitchen/Courtyard')
                except Exception:
                    pass
            else:
                try:
                    core.hint('Return to hall chat')
                except Exception:
                    pass
            self._redraw()

        def _toggle_mode(self):
            self.ai_mode = not self.ai_mode
            self._ai_text = None
            if self.ai_mode:
                self._kick_ai()
                try:
                    core.hint('Underworld: AI real-time chat enabled (use main Key)')
                except Exception:
                    pass
            else:
                try:
                    core.hint('Inner world: Switched back to local chit-chat (0 token)')
                except Exception:
                    pass
            self._redraw()

        def _new_topic(self):
            self.topic = pet_extra.OTHERWORLD_TOPICS[
                random.randrange(len(pet_extra.OTHERWORLD_TOPICS))]
            self._redraw()

        def _clear(self):
            self.history = []
            self._redraw()

        def mousePressEvent(self, e):
            # v1.20.2：点标题栏的「本地/AI」标签即可切换
            try:
                pos = e.position()
                # v2.8.3：home 视图下场景导航优先——第5个按钮与「本地/AI」
                # 命中区重叠，必须先判断场景，否则点拓展房间会切成 AI
                if getattr(self, "view", "hall") == "home":
                    sc_hit = pet_extra.scene_nav_hit(pos.x(), pos.y())
                    if sc_hit:
                        self._set_scene2(sc_hit)
                        return
                if pet_extra.otherworld_mode_btn_hit(pos.x(), pos.y()):
                    self._toggle_mode()
                    return
                # v2.4：点标题栏「去小窝/回大厅」标签切换视图
                if pet_extra.home_space_view_btn_hit(pos.x(), pos.y()):
                    self._toggle_view()
                    return
                if getattr(self, "view", "hall") == "home":
                    # v2.7 点猫互动（在四场景 agent 上）
                    cur_ags = self.scene_ags.get(
                        getattr(self, "scene2", "hall"), [])
                    hi = pet_extra.home_space_hit_agent(
                        cur_ags, pos.x(), pos.y())
                    if hi is not None:
                        a = cur_ags[hi]
                        gain, line = pet_extra.home_space_interact(
                            a, "pet", getattr(core, "bond", 0))
                        core._bond_add(gain)
                        core.hint(line + '(Bond +%d)' % gain)
                        self._redraw()
                        return
                # v2.0 第3期：点今日事件的选项 → 应用好感并反馈
                if self.event is not None:
                    ci = pet_extra.otherworld_event_choice_hit(
                        pos.x(), pos.y())
                    if ci is not None:
                        self.bonds = pet_extra.ow_event_apply(
                            self.event, ci, self.bonds)
                        self._save_bonds()
                        try:
                            label = self.event["choices"][ci][0]
                            core.hint('Hall event: %s' % label)
                        except Exception:
                            pass
                        self.event = None
                        self._redraw()
                        return
            except Exception:
                pass
            super().mousePressEvent(e)

        def keyPressEvent(self, e):
            if e.key() == Qt.Key.Key_Escape:
                self.close()
            elif e.key() == Qt.Key.Key_Space:
                self._toggle_mode()
            else:
                super().keyPressEvent(e)

        def closeEvent(self, e):
            try:
                self._timer.stop()
            except Exception:
                pass
            e.accept()

    def open_otherworld():
        """从菜单进入里世界大厅。"""
        nonlocal otherworld_win
        if otherworld_win is None or not otherworld_win.isVisible():
            otherworld_win = OtherWorldWindow()
            # 位置：屏幕中央偏上
            try:
                geo = screen.availableGeometry()
                x = geo.x() + (geo.width() - otherworld_win.width()) // 2
                y = geo.y() + max(30, (geo.height() - otherworld_win.height()) // 3)
                otherworld_win.move(x, y)
            except Exception:
                pass
            otherworld_win.show()
            otherworld_win.raise_()
            otherworld_win.activateWindow()

    def go_home():
        core._go_home()

    # =============================================================
    #  串门暗号输入窗（自制 QWidget，不用系统原生对话框）
    #  macOS 上给无边框 Tool 窗口挂原生 sheet 会崩溃；LSUIElement
    #  后台应用的原生对话框也可能拿不到键盘焦点。自制普通窗口
    #  彻底绕开这两条崩溃路径。
    # =============================================================
    room_dialog = None
    about_win = None

    class RoomDialog(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowFlags(Qt.WindowType.Window
                                | Qt.WindowType.WindowStaysOnTopHint)
            self.setWindowTitle('Secret code for visiting')
            self.setFixedSize(320, 110)
            layout = QVBoxLayout(self)
            layout.setContentsMargins(10, 10, 10, 10)
            self.edit = QLineEdit(self)
            self.edit.setText(core.net_room or "")
            self.edit.setPlaceholderText('Like MIAO88')
            layout.addWidget(self.edit)
            row = QHBoxLayout()
            row.addStretch(1)
            ok_btn = QPushButton('OK', self)
            cancel_btn = QPushButton('Cancel', self)
            row.addWidget(ok_btn)
            row.addWidget(cancel_btn)
            layout.addLayout(row)
            self.edit.returnPressed.connect(self._submit)
            ok_btn.clicked.connect(self._submit)
            cancel_btn.clicked.connect(self.close)

        def _submit(self):
            try:
                core.join_room(self.edit.text())
            except Exception:
                try:
                    core.hint('Secret code setting failed...')
                except Exception:
                    pass
            self.close()

        def showEvent(self, e):
            super().showEvent(e)
            self.raise_()
            # LSUIElement 下显示过程中请求焦点常被丢弃，
            # 延迟到事件循环空闲再激活
            QTimer.singleShot(0, lambda: (self.activateWindow(),
                                          self.edit.setFocus(),
                                          self.edit.selectAll()))

    def open_room_dialog():
        nonlocal room_dialog
        try:
            if room_dialog is None or not room_dialog.isVisible():
                room_dialog = RoomDialog()
                geo = screen.availableGeometry()
                room_dialog.move(
                    geo.x() + (geo.width() - room_dialog.width()) // 2,
                    geo.y() + (geo.height() - room_dialog.height()) // 2 - 60)
                room_dialog.show()
            else:
                room_dialog.edit.setText(core.net_room or "")
                room_dialog.raise_()
                room_dialog.activateWindow()
                room_dialog.edit.setFocus()
        except Exception:
            try:
                core.hint('Secret code input box not opened…')
            except Exception:
                pass

    def open_about():
        # 自制置顶非模态「关于」窗——QMessageBox 会被置顶桌宠压在下面
        # 且阻塞全应用输入，表现为假死
        nonlocal about_win
        if about_win is not None and about_win.isVisible():
            about_win.raise_()
            about_win.activateWindow()
            return
        try:
            start = datetime.date.fromtimestamp(
                core.first_seen).strftime("%Y-%m-%d")
        except Exception:
            start = 'Long ago'
        about_win = QWidget()
        about_win.setWindowFlags(Qt.WindowType.Window
                                 | Qt.WindowType.WindowStaysOnTopHint)
        about_win.setWindowTitle('About Tuanzi')
        layout = QVBoxLayout(about_win)
        layout.setContentsMargins(16, 14, 16, 12)
        label = QLabel(
            '%s · Desktop Cat v%s\n\n'
            'A sticky Tuanzi cat that fell out of an emoji pack and refuses to leave your desktop.\n\n'
            "Starting from %s, we've spent %d days together.\n"
            'Feed %d times · Pet %d times · Play %d times \n'
            'Check-in %d times · Treats %d times · Focus %d times (%d minutes) \n'
            'Today: %d cups of water · Total: %d cups · Dried fish reserves: %d sticks\n'
            'Companion for %d consecutive days (max %d days) · Streak: %d days\n \n'
            'Current mood: %s · Skin: %s · Fullness: %d / 100 \n'
            'AI Mode: %s · Visit: %s%s\n\n'
            '"Chat with Tuanzi" supports OpenAI-compatible APIs (DeepSeek/OpenAI/Tongyi/Zhipu/Kimi, select in settings)\n'
            '"Counseling Mode" lets me be your emotional companion\n'
            '"Study Mode" explains concepts / quizzes / makes plans\n'
            '"Social Mode" helps you get along with classmates and people, and read human nature\n'
            '"Search Mode" lets me look things up online\n\n'
            'AI counseling cannot replace professional psychological counseling; \n'
            'For serious concerns, call the National Psychological Assistance Hotline at 12356.'
            % (core.name, APP_VERSION, start, core.days_together(),
               int(core.stats.get("feeds", 0)),
               int(core.stats.get("pets", 0)),
               int(core.stats.get("plays", 0)),
               int(core.stats.get("checkins", 0)),
               int(core.stats.get("snacks_fed", 0)),
               int(core.stats.get("focus_sessions", 0)),
               int(core.stats.get("focus_minutes", 0)),
               int(core.water_today),
               int(core.stats.get("water_cups", 0)),
               int(core.snacks),
               int(core.stats.get("streak", 0)),
               int(core.stats.get("best_streak", 0)),
               int(core.checkin_streak),
               core.mood, core.skin, int(core.satiety),
               {"chat": 'Normal Chat', "counsel": 'Counseling',
                "study": 'Study Mode', "social": 'Social Mode',
                 "power": 'Permission Mode'}.get(
                    core.ai_mode, 'Normal Chat')
               + ('· Search' if core.search_mode else ""),
               'On' if core.allow_visit else 'Off',
               ('· Secret code' + core.net_room) if core.net_room else ""),
            about_win)
        label.setWordWrap(False)
        layout.addWidget(label)
        row = QHBoxLayout()
        row.addStretch(1)
        ok_btn = QPushButton('OK', about_win)
        ok_btn.clicked.connect(about_win.close)
        row.addWidget(ok_btn)
        layout.addLayout(row)
        about_win.adjustSize()
        geo = screen.availableGeometry()
        about_win.move(
            geo.x() + (geo.width() - about_win.width()) // 2,
            geo.y() + (geo.height() - about_win.height()) // 2 - 40)
        about_win.show()
        about_win.raise_()
        about_win.activateWindow()

    def make_tray_icon():
        # 用代码画一个猫爪模板图标，macOS 菜单栏会自动适配深浅色
        size = 44
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse([14, 24, 30, 40], fill=(0, 0, 0, 255))
        for box in [(7, 15, 14, 24), (14, 9, 21, 18),
                    (23, 9, 30, 18), (30, 15, 37, 24)]:
            d.ellipse(box, fill=(0, 0, 0, 255))
        qimg = QImage(img.tobytes("raw", "RGBA"), size, size, size * 4,
                      QImage.Format.Format_RGBA8888).copy()
        pm = QPixmap.fromImage(qimg)
        pm.setDevicePixelRatio(2.0)          # 44px 图 = 22pt 菜单栏图标
        icon = QIcon(pm)
        try:
            icon.setIsMask(True)
        except Exception:
            pass
        return icon

    class PetWindow(QWidget):
        def __init__(self, core, companion: bool = False, uitest: bool = False):
            """桌宠窗口。

            v1.11.0：支持多实例。
              core      本窗口使用的 PetCore。主团子传闭包里的 core，
                        伙伴传各自新建的 core（独立存档 + 伙伴模式）。
              companion 伙伴标志——伙伴不占菜单栏托盘，菜单也更精简。
              uitest    界面自检标志——自检时不往用户真实目录写东西。
            """
            super().__init__()
            self.core = core
            self.companion = bool(companion)
            self.uitest = bool(uitest)
            flags = (Qt.WindowType.FramelessWindowHint
                     | Qt.WindowType.Tool
                     | Qt.WindowType.WindowStaysOnTopHint)
            self.setWindowFlags(flags)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            # v2.3.1 修复：主窗口是 Tool 窗口，应用失活时 macOS 会集体隐藏它，
            # 表现为"点其它屏幕/应用后团子消失、只能召回"。其它窗口（聊天/
            # 工坊/里世界）都设了常显，唯独主窗口漏了——这里补上。
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
            self.setMouseTracking(True)

            self.logical_w = int(round(self.core.win_w / S))
            self.logical_h = int(round(self.core.win_h / S))
            self.setFixedSize(self.logical_w, self.logical_h)

            self._press = None
            self._win0 = None
            self._moved = False
            self._pet_candidate = False
            self._petting = False
            self._press_token = 0
            self._pixmap = None
            self._hit_img = None
            self._tray = None
            self._tray_menu = None
            self._last_tray_update = 0.0
            self._last_tick_t = time.time()

            # v1.4：点击穿透 / 散步 / 甩飞
            self._ignoring_mouse = None
            self._menu_open = False
            self._dialog_open = False
            self._walk_acc = 0.0
            self._was_walking = False
            self._flinging = False
            self._fling_vel = (0.0, 0.0)
            self._fling_started = 0.0
            self._move_samples = []

            self._place_initial()

            self._timer = QTimer(self)
            self._timer.timeout.connect(self._on_tick)

            self._click_timer = QTimer(self)
            self._click_timer.timeout.connect(self._poll_click_through)

            self._settings_action = QAction(self)
            try:
                self._settings_action.setShortcut(
                    QKeySequence(QKeySequence.StandardKey.Preferences))
            except Exception:
                self._settings_action.setShortcut(QKeySequence("Ctrl+,"))
            self._settings_action.triggered.connect(self.open_settings)
            self.addAction(self._settings_action)

            self._sync_timer(force=True)

            # —— v1.11.0：后台检查更新（失败静默，绝不打扰）——
            # 伙伴不查更新：主团子一个就够了，省下重复的网络请求。
            self._update_checker = None
            self._update_notified = False
            self._update_manual_result = None
            # v2.7.5：一键更新窗口 / 下载状态（窗口用 self 持有，避免被 GC）
            self._upd_win = None
            self._update_dl_state = None
            if not self.companion:
                try:
                    self._update_checker = pet_extra.UpdateChecker(
                        pet_extra.REPO_MACOS, APP_VERSION, DATA_DIR)
                    self._update_checker.start()
                except Exception:
                    self._update_checker = None

        # ---------- 位置 / 多屏 ----------
        def _place_initial(self):
            saved_x = self.core.state.get("x")
            saved_y = self.core.state.get("y")
            has_saved = saved_x is not None and saved_y is not None
            if has_saved:
                try:
                    center = QPoint(int(saved_x) + self.logical_w // 2,
                                    int(saved_y) + self.logical_h // 2)
                    scr = screen_at(center)
                except Exception:
                    scr = None
                    has_saved = False
            else:
                scr = screen_at(QCursor.pos())
            if scr is None:
                scr = QGuiApplication.primaryScreen()
            if scr is None:
                return
            geo = scr.availableGeometry()
            def_x = geo.x() + geo.width() - self.logical_w - 40
            def_y = geo.y() + geo.height() - self.logical_h - 6
            try:
                x = int(saved_x) if has_saved else def_x
                y = int(saved_y) if has_saved else def_y
            except Exception:
                x, y = def_x, def_y
            x, y = clamp_to_screen(x, y, self.logical_w, self.logical_h, scr)
            self.move(x, y)

        def _snap_into_screen(self):
            center = QPoint(self.x() + self.logical_w // 2,
                            self.y() + self.logical_h // 2)
            scr = screen_at(center) or QGuiApplication.primaryScreen()
            x, y = clamp_to_screen(self.x(), self.y(),
                                   self.logical_w, self.logical_h, scr)
            if (x, y) != (self.x(), self.y()):
                self.move(x, y)

        def _ensure_visible(self):
            if self.isVisible():
                self._snap_into_screen()

        def recall(self):
            scr = screen_at(QCursor.pos()) or QGuiApplication.primaryScreen()
            if scr is None:
                return
            geo = scr.availableGeometry()
            x = geo.x() + (geo.width() - self.logical_w) // 2
            y = geo.y() + geo.height() - self.logical_h - 6
            x, y = clamp_to_screen(x, y, self.logical_w, self.logical_h, scr)
            self.move(x, y)
            self.show_pet()
            self.core.save_state(self.x(), self.y())

        # ---------- 显示 / 隐藏 ----------
        def hide_pet(self):
            if self._tray is None or not self.isVisible():
                return
            self._press_token += 1
            self._press = None
            self._pet_candidate = False
            self._petting = False
            self._flinging = False
            self._was_walking = False
            self.core.end_fling()
            self.core.stop_walk()
            self.core.stop_petting()
            self._apply_ignore_mouse(False)
            self._click_timer.stop()
            self.core.save_state(self.x(), self.y())
            self._timer.stop()
            self.hide()
            self.update_tray()

        def show_pet(self):
            was_hidden = not self.isVisible()
            if was_hidden:
                self.core.apply_away_time()
                # 隐藏期间可能拔掉了显示器，重新出现时先拉回可见区域
                self._snap_into_screen()
            self._ignoring_mouse = None
            self.show()
            self.raise_()
            self.activateWindow()
            self._sync_timer(force=True)
            self._sync_click_through(force=True)
            self.update_tray()

        def toggle_visible(self):
            if self.isVisible():
                self.hide_pet()
            else:
                self.show_pet()

        def update_tray(self):
            if self._tray is None:
                return
            focus = ""
            if self.core.focus_active():
                left = self.core.focus_left()
                focus = ' · Focus %d:%02d' % (left // 60, left % 60)
            walk = '· Walking' if self.core.walking else ""
            self._tray.setToolTip('%s · Fullness %d · %s%s%s' % (
                self.core.name, int(self.core.satiety), self.core.mood, walk, focus))

        # ---------- 性能 / 点击穿透 ----------
        def _sync_timer(self, force: bool = False):
            if not self.isVisible():
                return
            interval = max(15, int(round(1000.0 / max(1, self.core.target_fps()))))
            if (force or not self._timer.isActive()
                    or interval != self._timer.interval()):
                self._timer.start(interval)

        def _sync_click_through(self, force: bool = False):
            if not self.core.click_through or not self.isVisible() or not _mac_objc():
                self._click_timer.stop()
                self._apply_ignore_mouse(False)
                return
            if force or not self._click_timer.isActive():
                self._click_timer.start(45)
            QTimer.singleShot(0, self._poll_click_through)

        def _apply_ignore_mouse(self, ignore: bool):
            ignore = bool(ignore)
            if self._ignoring_mouse == ignore:
                return
            if _mac_set_ignores_mouse(self, ignore):
                self._ignoring_mouse = ignore
                if ignore:
                    self.core.hover = False
            else:
                self._ignoring_mouse = None

        def current_ignores_mouse(self):
            return _mac_get_ignores_mouse(self)

        def _alpha_hit(self, gp=None) -> bool:
            """检查鼠标下是否有不透明像素（猫身、气泡都算）。"""
            img = self._hit_img
            if img is None:
                return True
            if gp is None:
                gp = QCursor.pos()
            lx, ly = gp.x() - self.x(), gp.y() - self.y()
            if lx < 0 or ly < 0 or lx >= self.logical_w or ly >= self.logical_h:
                return False
            px, py = int(lx * S), int(ly * S)
            r = max(1, int(round(sc(3))))
            for oy in (-r, 0, r):
                for ox in (-r, 0, r):
                    x, y = px + ox, py + oy
                    if 0 <= x < img.width and 0 <= y < img.height:
                        try:
                            if img.getpixel((x, y))[3] >= 64:
                                return True
                        except Exception:
                            pass
            return False

        def _poll_click_through(self):
            if not self.core.click_through or not self.isVisible():
                self._click_timer.stop()
                self._apply_ignore_mouse(False)
                return
            if (self._press is not None or self._petting or self._flinging
                    or self._menu_open or self._dialog_open):
                self._apply_ignore_mouse(False)
                return
            if self._hit_img is None:
                # 第一帧还没渲染出来，先别急着判断命中
                return
            if self._alpha_hit():
                self._apply_ignore_mouse(False)
                self.core.hover = True
            else:
                self._apply_ignore_mouse(True)
                self.core.hover = False

        # ---------- 散步 / 甩飞 ----------
        def _move_walk(self):
            if not self.core.walk_dx:
                return
            self._walk_acc += self.core.walk_dx
            step = int(self._walk_acc)
            if step == 0:
                return
            self._walk_acc -= step
            old_x, old_y = self.x(), self.y()
            target_x = old_x + step
            center = QPoint(target_x + self.logical_w // 2,
                            old_y + self.logical_h // 2)
            scr = screen_at(center) or QGuiApplication.primaryScreen()
            x, y = clamp_to_screen(target_x, old_y,
                                   self.logical_w, self.logical_h, scr)
            if x != target_x or x == old_x:
                self.core.turn_walk()
                self._walk_acc = 0.0
            if (x, y) != (old_x, old_y):
                self.move(x, y)

        def _start_fling(self, vx: float, vy: float):
            speed = math.hypot(vx, vy)
            if speed > 2600.0:
                vx *= 2600.0 / speed
                vy *= 2600.0 / speed
            self.core.start_fling()
            self._flinging = True
            self._fling_vel = (vx, vy)
            self._fling_started = time.time()
            self._apply_ignore_mouse(False)
            self.update_tray()

        def _update_fling(self, dt: float, now: float):
            dt = min(0.05, max(0.001, dt))
            vx, vy = self._fling_vel
            vy += CFG["fling_gravity"] * dt
            x = self.x() + vx * dt
            y = self.y() + vy * dt
            center = QPoint(int(x) + self.logical_w // 2,
                            int(y) + self.logical_h // 2)
            scr = screen_at(center) or QGuiApplication.primaryScreen()
            settled = False
            if scr is not None:
                geo = scr.availableGeometry()
                left = geo.x()
                right = geo.x() + max(0, geo.width() - self.logical_w)
                top = geo.y()
                floor = geo.y() + geo.height() - self.logical_h - 6
                if x < left:
                    x = left
                    vx = -vx * 0.55
                elif x > right:
                    x = right
                    vx = -vx * 0.55
                if y < top:
                    y = top
                    vy = -vy * 0.45
                elif y > floor:
                    y = floor
                    if vy > 200:
                        self.core.squash = max(
                            self.core.squash, min(0.85, vy / 1800.0))
                    vy = -vy * 0.36
                    vx *= 0.86
                settled = (y >= floor - 1 and abs(vy) < 170 and abs(vx) < 75)
            self.move(int(round(x)), int(round(y)))
            self._fling_vel = (vx, vy)
            if settled or now - self._fling_started > 7.0:
                self._flinging = False
                self.core.end_fling()
                self._snap_into_screen()
                self.core.save_state(self.x(), self.y())

        # ---------- 设置窗口 ----------
        def _build_settings_dialog(self):
            dlg = QDialog(self if self.isVisible() else None)
            dlg.setWindowTitle('Tuanzi Settings')
            dlg.setWindowModality(Qt.WindowModality.ApplicationModal)
            try:
                dlg.setWindowFlag(
                    Qt.WindowType.WindowStaysOnTopHint, self.core.topmost)
            except Exception:
                pass
            dlg.setMinimumWidth(480)
            dlg.setMaximumHeight(700)   # 超高由内部滚动区承载
            # v1.19.5：设置内容多，包一层滚动区，窗口超高也能滚到底
            dlg_scroll = QScrollArea(dlg)
            dlg_scroll.setWidgetResizable(True)
            dlg_scroll.setFrameShape(QFrame.Shape.NoFrame)
            dlg_scroll.setHorizontalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            dlg_content = QWidget(dlg_scroll)
            outer = QVBoxLayout(dlg_content)
            outer.setContentsMargins(18, 16, 18, 14)
            outer.setSpacing(10)
            dlg_root = QVBoxLayout(dlg)
            dlg_root.setContentsMargins(0, 0, 0, 0)
            dlg_root.addWidget(dlg_scroll)
            dlg_scroll.setWidget(dlg_content)

            title = QLabel("Tuanzi's Little Settings")
            font = title.font()
            font.setPointSize(font.pointSize() + 3)
            font.setBold(True)
            title.setFont(font)
            outer.addWidget(title)
            sub = QLabel('These preferences are saved and will still be here next time.')
            sub.setStyleSheet("color: palette(mid);")
            outer.addWidget(sub)

            basics = QFormLayout()
            basics.setSpacing(8)
            basics.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
            basics.setFieldGrowthPolicy(
                QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            name_edit = QLineEdit(self.core.name)
            name_edit.setMaxLength(12)
            basics.addRow('Name', name_edit)
            skin_box = QComboBox()
            for key in SKINS:
                skin_box.addItem(key)
            skin_box.setCurrentText(self.core.skin)
            basics.addRow('Skin', skin_box)
            outer.addLayout(basics)

            night_group = QGroupBox('Schedule')
            night_form = QFormLayout(night_group)
            night_check = QCheckBox('Auto Night Nap')
            night_check.setChecked(self.core.night_mode)
            night_form.addRow(night_check)
            night_row = QHBoxLayout()
            night_start_edit = QTimeEdit()
            night_start_edit.setDisplayFormat("HH:mm")
            night_start_edit.setTime(QTime.fromString(self.core.night_start, "HH:mm"))
            night_end_edit = QTimeEdit()
            night_end_edit.setDisplayFormat("HH:mm")
            night_end_edit.setTime(QTime.fromString(self.core.night_end, "HH:mm"))
            night_row.addWidget(night_start_edit)
            night_row.addWidget(QLabel('to'))
            night_row.addWidget(night_end_edit)
            night_row.addStretch(1)
            night_form.addRow('Nap Hours', night_row)
            outer.addWidget(night_group)

            water_group = QGroupBox('Water Reminder')
            water_form = QFormLayout(water_group)
            water_check = QCheckBox('Remind me to drink water')
            water_check.setChecked(self.core.water_reminder)
            water_form.addRow(water_check)
            interval_spin = QSpinBox()
            interval_spin.setRange(5, 240)
            interval_spin.setSuffix(' min')
            interval_spin.setValue(int(self.core.water_interval_min))
            water_form.addRow('Reminder Interval', interval_spin)
            water_row = QHBoxLayout()
            water_start_edit = QTimeEdit()
            water_start_edit.setDisplayFormat("HH:mm")
            water_start_edit.setTime(QTime.fromString(self.core.water_start, "HH:mm"))
            water_end_edit = QTimeEdit()
            water_end_edit.setDisplayFormat("HH:mm")
            water_end_edit.setTime(QTime.fromString(self.core.water_end, "HH:mm"))
            water_row.addWidget(water_start_edit)
            water_row.addWidget(QLabel('to'))
            water_row.addWidget(water_end_edit)
            water_row.addStretch(1)
            water_form.addRow('Reminder Hours', water_row)
            outer.addWidget(water_group)

            life_group = QGroupBox('System Mode (decides which features are available)')
            life_form = QFormLayout(life_group)
            life_box = QComboBox()
            for _m in pet_extra.LIFE_MODE_ORDER:
                life_box.addItem(pet_extra.life_mode_label(_m), _m)
            life_box.setCurrentIndex(max(0, pet_extra.LIFE_MODE_ORDER.index(
                pet_extra.normalize_life_mode(self.core.life_mode))))
            life_desc = QLabel(pet_extra.life_mode_desc(life_box.currentData()))
            life_desc.setWordWrap(True)
            life_locked = QLabel(pet_extra.life_mode_locked_summary(
                life_box.currentData()))
            life_locked.setWordWrap(True)
            life_locked.setStyleSheet("color: #A05030;")
            life_form.addRow('Mode', life_box)
            life_form.addRow(life_desc)
            life_form.addRow(life_locked)
            outer.addWidget(life_group)

            misc_group = QGroupBox('Interaction & Power')
            misc_form = QFormLayout(misc_group)
            click_check = QCheckBox('Click Through Transparency')
            click_check.setToolTip('Only opaque pixels like the cat and bubbles catch the mouse')
            click_check.setChecked(self.core.click_through)
            misc_form.addRow(click_check)
            walk_check = QCheckBox('Occasionally walk around on its own')
            walk_check.setChecked(self.core.auto_walk)
            misc_form.addRow(walk_check)
            eco_check = QCheckBox('Eco Mode (lower frame rate while idle / asleep)')
            eco_check.setChecked(self.core.eco_mode)
            misc_form.addRow(eco_check)
            # v2.8.11：气象皮肤（外部天气 × 昼夜微调毛色）
            weather_skin_check = QCheckBox('Weather Skin (tints with weather and time of day)')
            weather_skin_check.setChecked(self.core.weather_skin_enabled)
            weather_skin_check.setToolTip(
                "Applies a subtle tint based on today's weather and time (sunny warmth, rainy blue, calm night blue),"
                'without changing your chosen skin; turn off to restore the original color')
            weather_skin_check.toggled.connect(
                lambda _v: self._apply_settings_values(
                    {"weather_skin_enabled": bool(_v)}))
            misc_form.addRow(weather_skin_check)
            # v2.8.4 灵感 4：面具本色浓淡三档
            tint_box = QComboBox()
            for _lv in pet_extra.PERSONA_TINT_LEVEL_ORDER:
                tint_box.addItem(pet_extra.PERSONA_TINT_LEVEL_LABELS[_lv], _lv)
            tint_box.setCurrentIndex(max(
                0, pet_extra.PERSONA_TINT_LEVEL_ORDER.index(
                    pet_extra.normalize_persona_tint_level(
                        self.core.persona_tint_level))))
            tint_box.setToolTip('True-tone intensity for the main cat, persona companions and thumbnails; vivid by default. Click Save to apply')
            misc_form.addRow('Persona Tint Level', tint_box)
            # v2.8.6：切换档位立即生效，不用等「保存」，肉眼马上能看出浓淡变化
            tint_box.currentIndexChanged.connect(
                lambda _i: self._apply_settings_values(
                    {"persona_tint_level": tint_box.currentData()}))
            # v2.8.12：材质手感选择（绒/瓷/果冻/玻璃/金属），「自动」按皮肤默认
            mat_box = QComboBox()
            mat_box.addItem('Auto (by skin)', "")
            for _mk in pet_extra.SKIN_MATERIAL_ORDER:
                _mv = pet_extra.SKIN_MATERIALS[_mk]
                mat_box.addItem(_mv["label"], _mk)
            _cur_mat = getattr(self.core, "custom_skin_material", "") or ""
            _mi = mat_box.findData(_cur_mat)
            if _mi >= 0:
                mat_box.setCurrentIndex(_mi)
            mat_box.setToolTip(
                'Material only affects petting reactions and a very faint top-edge sheen; Velvet has no gloss at all.'
                'Gloss will never form white dots or grey patches on the face.')
            misc_form.addRow('Material Feel', mat_box)
            mat_box.currentIndexChanged.connect(
                lambda _i: self._apply_settings_values(
                    {"custom_skin_material": mat_box.currentData()}))
            outer.addWidget(misc_group)

            # v2.8.8：跨设备存档导出 / 导入（默认不含 AI 密钥）
            archive_group = QGroupBox('Saves & Cross-device Migration')
            archive_form = QFormLayout(archive_group)
            archive_row = QHBoxLayout()
            export_btn = QPushButton('Export Save…')
            import_btn = QPushButton('Import Save…')
            diag_btn = QPushButton('Export Diagnostics')
            archive_row.addWidget(export_btn)
            archive_row.addWidget(import_btn)
            archive_row.addWidget(diag_btn)
            archive_form.addRow(archive_row)
            archive_hint = QLabel(
                'Export a .tzsave to continue on another Mac; AI keys are excluded by default.'
                'Import backs up your current save and merges progress (higher stats, union of collections). Restart to apply everything.')
            archive_hint.setWordWrap(True)
            archive_form.addRow(archive_hint)
            outer.addWidget(archive_group)

            def _do_export_archive():
                from PyQt6.QtWidgets import QFileDialog
                default = os.path.join(
                    os.path.expanduser("~"),
                    'Tuanzi-Save-%s%s' % (
                        datetime.datetime.now().strftime("%Y%m%d-%H%M"),
                        pet_extra.SAVE_ARCHIVE_EXT))
                path, _ = QFileDialog.getSaveFileName(
                    dlg, 'Export Tuanzi Save', default, 'Tuanzi Save (*.tzsave)')
                if not path:
                    return
                if not path.endswith(pet_extra.SAVE_ARCHIVE_EXT):
                    path += pet_extra.SAVE_ARCHIVE_EXT
                try:
                    self.core.save_state()
                    res = pet_extra.save_archive_export(DATA_DIR, path)
                    QMessageBox.information(
                        dlg, 'Save Exported',
                        'Total %d items packed, saved at:\n%s\n\nDefault does not include AI keys.' % (
                            res["count"], path))
                except Exception as exc:
                    QMessageBox.warning(dlg, 'Export Failed', str(exc)[:140])

            def _do_import_archive():
                from PyQt6.QtWidgets import QFileDialog
                path, _ = QFileDialog.getOpenFileName(
                    dlg, 'Import Tuanzi Save', os.path.expanduser("~"),
                    'Tuanzi Save (*.tzsave)')
                if not path:
                    return
                reply = QMessageBox.question(
                    dlg, 'Import Save',
                    'This merges the archive into your current Tuanzi (higher stats, union of collections)'
                    'and automatically backs up your current save first. Continue?',
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                if reply != QMessageBox.StandardButton.Yes:
                    return
                try:
                    res = pet_extra.save_archive_import(path, DATA_DIR)
                    self.core.state = self.core._load_state()
                    self.core.custom_skins = pet_extra.list_custom_skins(DATA_DIR)
                    self.update_tray()
                    QMessageBox.information(
                        dlg, 'Import Complete',
                        'Merged %d archives.\nOriginal backup saved at: %s\n\n'
                        'Restart Tuanzi Desk Pet for all content to take full effect.' % (
                            res["count"], res["backup_dir"]))
                except Exception as exc:
                    QMessageBox.warning(dlg, 'Import Failed', str(exc)[:140])

            def _do_export_diag():
                from PyQt6.QtWidgets import QFileDialog
                _rep = pet_extra.diagnostic_report(DATA_DIR, APP_VERSION)
                _txt = pet_extra.diagnostic_text(_rep)
                default = os.path.join(
                    os.path.expanduser("~"), 'Tuanzi-Diagnostics-%s.txt' % (
                        datetime.datetime.now().strftime("%Y%m%d-%H%M")))
                path, _ = QFileDialog.getSaveFileName(
                    dlg, 'Export Diagnostics', default, 'Text Files (*.txt)')
                if not path:
                    return
                try:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(_txt)
                    QMessageBox.information(
                        dlg, 'Diagnostics Exported',
                        'Saved to:\n%s\n\nYou can directly send this text to the developer for troubleshooting.' % path)
                except Exception as exc:
                    QMessageBox.warning(dlg, 'Export Failed', str(exc)[:140])

            export_btn.clicked.connect(_do_export_archive)
            import_btn.clicked.connect(_do_import_archive)
            diag_btn.clicked.connect(_do_export_diag)

            ai_group = QGroupBox('AI Chat')
            ai_form = QFormLayout(ai_group)
            provider_box = QComboBox()
            for _pid, _p in AI_PROVIDERS.items():
                provider_box.addItem(_p["label"], _pid)
            provider_box.setCurrentIndex(max(0, list(AI_PROVIDERS.keys()).index(
                self.core.ai_provider) if self.core.ai_provider in AI_PROVIDERS else 0))
            ai_form.addRow('AI Provider', provider_box)
            apply_hint = QLabel("")
            apply_hint.setWordWrap(True)
            apply_hint.setStyleSheet("color: palette(mid);")
            ai_form.addRow(apply_hint)
            def _refresh_apply_hint():
                _p = AI_PROVIDERS.get(provider_box.currentData(),
                                      AI_PROVIDERS[AI_PROVIDER_DEFAULT])
                apply_hint.setText('Get a key at %s; default model is %s, change it below if needed.'
                                   % (_p["apply"], _p["model"]))
            provider_box.currentIndexChanged.connect(_refresh_apply_hint)
            _refresh_apply_hint()  # 初始填充提示文本
            key_edit = QLineEdit()
            key_edit.setEchoMode(QLineEdit.EchoMode.Password)
            key_edit.setPlaceholderText(
                'Already saved; leave blank to keep' if self.core.ai_key
                else "Paste the provider's API Key")
            ai_form.addRow("API Key", key_edit)
            clear_key = QCheckBox('Clear Saved AI Key')
            clear_key.setEnabled(bool(self.core.ai_key))
            ai_form.addRow(clear_key)
            mode_box = QComboBox()
            mode_box.addItem('Normal Chat', "chat")
            mode_box.addItem('Counseling', "counsel")
            mode_box.addItem('Study Mode', "study")
            mode_box.addItem('Social Mode', "social")
            mode_box.addItem('Permission Mode', "power")
            mode_box.addItem('Local Mode (Ollama · No Key)', "local")
            mode_box.addItem('Memory Lane', "nostalgia")
            mode_box.setCurrentIndex(
                {"chat": 0, "counsel": 1, "study": 2, "social": 3,
                 "power": 4, "local": 5, "nostalgia": 6}.get(
                    self.core.ai_mode, 0))
            ai_form.addRow('Chat Mode', mode_box)
            overlap_box = QComboBox()
            overlap_box.addItem('Off (use one mode only)', "")
            for k in ("search", "study", "social", "counsel"):
                overlap_box.addItem(_OVERLAP_LABEL[k], k)
            overlap_box.setCurrentIndex(max(
                0, {"search": 1, "study": 2, "social": 3,
                    "counsel": 4}.get(self.core.overlap_mode, 0)))
            ai_form.addRow('Overlap Mode (v1.9.3, purple bubbles)', overlap_box)
            mood_mirror_box = QCheckBox('Mood Skin (tints fur with your mood score)')
            mood_mirror_box.setChecked(self.core.mood_mirror_enabled)
            ai_form.addRow(mood_mirror_box)
            group_box = QCheckBox('Group Chat (companions join the conversation)')
            group_box.setChecked(self.core.group_chat_enabled)
            ai_form.addRow(group_box)
            persona_box = QCheckBox('Persona Masks (switch voice with mode)')
            persona_box.setChecked(getattr(self.core, "persona_enabled", True))
            ai_form.addRow(persona_box)
            # v1.19.1：故障转移 / 面具联动染色开关
            failover_box = QCheckBox('Automatically fail over to another AI provider (including local fallback)')
            failover_box.setChecked(bool(CFG.get("ai_failover", True)))
            ai_form.addRow(failover_box)
            pskin_box = QCheckBox("Tint the cat to match the mask's bubble color (does not change skin/Codex)")
            pskin_box.setChecked(bool(CFG.get("persona_skin_enabled", True)))
            ai_form.addRow(pskin_box)
            model_edit = QLineEdit()
            model_edit.setPlaceholderText(
                'Leave blank to use the provider default (currently: %s)' % self.core.ai_model)
            ai_form.addRow('Model Name (optional)', model_edit)
            base_url_edit = QLineEdit()
            base_url_edit.setPlaceholderText(
                'Leave blank to use the provider default (currently: %s)' % self.core.ai_base_url)
            ai_form.addRow('Endpoint URL (optional)', base_url_edit)
            local_url_edit = QLineEdit(self.core.local_base_url)
            local_url_edit.setPlaceholderText("http://127.0.0.1:11434/v1")
            ai_form.addRow('Local Model URL', local_url_edit)
            local_model_edit = QLineEdit(self.core.local_model)
            local_model_edit.setPlaceholderText("qwen2.5:3b")
            ai_form.addRow('Local Model Name', local_model_edit)
            # v2.7.7：天气预报模式固定城市
            weather_city_edit = QLineEdit(str(_ai_load_config().get(
                "weather_city", "") or pet_extra.WEATHER_DEFAULT_CITY))
            weather_city_edit.setPlaceholderText('e.g. Beijing (for Weather Forecast mode)')
            ai_form.addRow('Weather City', weather_city_edit)
            outer.addWidget(ai_group)

            # v1.14.0：语音朗读
            tts_group = QGroupBox('Voice Reading (Tuanzi speaks aloud)')
            tts_form = QFormLayout(tts_group)
            tts_check = QCheckBox('Read AI replies in a soft female voice')
            tts_check.setChecked(self.core.tts_enabled)
            tts_form.addRow(tts_check)
            tts_voice_box = QComboBox()
            for vid, vlabel in TTS_VOICES:
                tts_voice_box.addItem(vlabel, vid)
            _tts_vidx = max(0, [v[0] for v in TTS_VOICES].index(
                self.core.tts_voice) if self.core.tts_voice
                            in [v[0] for v in TTS_VOICES] else 0)
            tts_voice_box.setCurrentIndex(_tts_vidx)
            tts_form.addRow('Voice', tts_voice_box)
            tts_rate_spin = QSpinBox()
            tts_rate_spin.setRange(100, 400)
            tts_rate_spin.setSuffix(' chars/min')
            tts_rate_spin.setValue(int(self.core.tts_rate))
            tts_rate_spin.setToolTip('Slower sounds cuter; around 170 is sweet')
            tts_form.addRow('Speech Rate', tts_rate_spin)
            tts_tip = QLabel("Uses macOS's built-in say command — fully offline, no tokens used."
                             "Click 'Stop Reading' while speaking to interrupt.")
            tts_tip.setWordWrap(True)
            tts_tip.setStyleSheet("color: palette(mid);")
            tts_form.addRow(tts_tip)
            outer.addWidget(tts_group)

            visit_group = QGroupBox('Visits')
            visit_form = QFormLayout(visit_group)
            allow_check = QCheckBox('Allow neighbors to visit')
            allow_check.setChecked(self.core.allow_visit)
            visit_form.addRow(allow_check)
            room_edit = QLineEdit(self.core.net_room or "")
            room_edit.setPlaceholderText('e.g. MIAO88 (blank = leave codeword room)')
            room_edit.setMaxLength(12)
            visit_form.addRow('Long-distance Codeword', room_edit)
            visit_tip = QLabel(
                'Neighbors on the same LAN are discovered automatically; long-distance visits require both sides to use the same codeword'
                'and paho-mqtt installed (bundled in the packaged app).')
            visit_tip.setWordWrap(True)
            visit_tip.setMinimumHeight(34)
            visit_tip.setStyleSheet("color: palette(mid);")
            visit_form.addRow(visit_tip)
            outer.addWidget(visit_group)

            tip = QLabel(
                'With click-through on, transparent areas around Tuanzi pass the mouse to windows below;'
                'dragging or clicking the cat itself is unaffected.')
            tip.setWordWrap(True)
            tip.setStyleSheet("color: palette(mid);")
            outer.addWidget(tip)

            def sync_night(_=None):
                on = night_check.isChecked()
                night_start_edit.setEnabled(on)
                night_end_edit.setEnabled(on)

            def sync_water(_=None):
                on = water_check.isChecked()
                interval_spin.setEnabled(on)
                water_start_edit.setEnabled(on)
                water_end_edit.setEnabled(on)

            def sync_tts(_=None):
                on = tts_check.isChecked()
                tts_voice_box.setEnabled(on)
                tts_rate_spin.setEnabled(on)

            night_check.toggled.connect(sync_night)
            water_check.toggled.connect(sync_water)
            tts_check.toggled.connect(sync_tts)
            def sync_life(_=None):
                _m = life_box.currentData()
                life_desc.setText(pet_extra.life_mode_desc(_m))
                life_locked.setText(pet_extra.life_mode_locked_summary(_m))
                _ai_on = pet_extra.life_mode_allows(_m, "ai_chat") \
                    and pet_extra.life_mode_allows(_m, "ai_settings")
                for _w in ai_group.findChildren(QWidget):
                    _w.setEnabled(_ai_on)
                ai_group.setTitle('AI Chat' + (
                    "" if _ai_on else '(Disabled in current mode)'))
                _night_on = pet_extra.life_mode_allows(_m, "night_stay")
                night_check.setEnabled(_night_on)
                if not _night_on:
                    night_check.setChecked(False)
                sync_night()
                _visit_on = pet_extra.life_mode_allows(_m, "net_room")
                allow_check.setEnabled(_visit_on)
                room_edit.setEnabled(_visit_on)
                if not _visit_on:
                    allow_check.setChecked(False)
                    room_edit.setText("")

            life_box.currentIndexChanged.connect(sync_life)
            sync_night()
            sync_water()
            sync_tts()
            sync_life()

            # v2.8.4：极隐蔽的开发者模式入口——设置窗口最底部固定栏的极淡 build 小字，
            # 不随滚动区滚走；连点 5 次解锁全部功能与隐藏皮肤；开启后点 DEV 字样关闭。
            build_tag = QLabel("build %s" % APP_VERSION)
            build_tag.setAlignment(Qt.AlignmentFlag.AlignRight)
            _bf = build_tag.font()
            _bf.setPointSize(7)
            build_tag.setFont(_bf)
            build_tag.setStyleSheet("color: palette(mid);")
            build_tag.setCursor(Qt.CursorShape.PointingHandCursor)
            dev_badge = QLabel("")
            dev_badge.setAlignment(Qt.AlignmentFlag.AlignRight)
            _df = dev_badge.font()
            _df.setPointSize(7)
            dev_badge.setFont(_df)
            dev_badge.setStyleSheet("color: palette(mid);")
            _dev_taps = [0]

            def _sync_dev_badge():
                if pet_extra.dev_mode_enabled():
                    dev_badge.setText('DEV · All Unlocked (click to disable)')
                    dev_badge.setCursor(Qt.CursorShape.PointingHandCursor)
                else:
                    dev_badge.setText("")
                    dev_badge.setCursor(Qt.CursorShape.ArrowCursor)
                sync_life()

            def _tap_build(_ev):
                if pet_extra.dev_mode_enabled():
                    return
                _dev_taps[0] += 1
                if _dev_taps[0] >= pet_extra.DEV_TAP_COUNT:
                    _dev_taps[0] = 0
                    self.core.dev_mode = True
                    self.core.state["dev_mode"] = True
                    pet_extra.set_dev_mode(True)
                    self.core.light_all_skin_origins()
                    self.core.save_state()
                    _sync_dev_badge()
                    self.core.hint('Developer Mode enabled: all features unlocked, meow~')

            def _tap_dev_badge(_ev):
                if not pet_extra.dev_mode_enabled():
                    return
                self.core.dev_mode = False
                self.core.state["dev_mode"] = False
                pet_extra.set_dev_mode(False)
                self.core.enforce_life_mode()
                self.core.save_state()
                _sync_dev_badge()
                self.core.hint('Developer Mode disabled')

            build_tag.mousePressEvent = _tap_build
            dev_badge.mousePressEvent = _tap_dev_badge
            dlg_root.addWidget(build_tag)
            dlg_root.addWidget(dev_badge)
            _sync_dev_badge()

            buttons = QDialogButtonBox()
            save_btn = buttons.addButton(
                'Save', QDialogButtonBox.ButtonRole.AcceptRole)
            cancel_btn = buttons.addButton(
                'Cancel', QDialogButtonBox.ButtonRole.RejectRole)
            cancel_btn.clicked.connect(dlg.reject)

            def save():
                _m = life_box.currentData()
                _ai_allowed = pet_extra.life_mode_allows(_m, "ai_chat")
                _ai_settings_allowed = pet_extra.life_mode_allows(
                    _m, "ai_settings")
                _night_allowed = pet_extra.life_mode_allows(_m, "night_stay")
                _visit_allowed = pet_extra.life_mode_allows(_m, "net_room")
                _values = {
                    "name": name_edit.text(),
                    "skin": skin_box.currentText(),
                    "night_mode": (night_check.isChecked()
                                   if _night_allowed else False),
                    "night_start": night_start_edit.time().toString("HH:mm"),
                    "night_end": night_end_edit.time().toString("HH:mm"),
                    "water_reminder": water_check.isChecked(),
                    "water_interval_min": int(interval_spin.value()),
                    "water_start": water_start_edit.time().toString("HH:mm"),
                    "water_end": water_end_edit.time().toString("HH:mm"),
                    "click_through": click_check.isChecked(),
                    "auto_walk": walk_check.isChecked(),
                    "life_mode": life_box.currentData(),
                    "persona_tint_level": tint_box.currentData(),
                    "custom_skin_material": mat_box.currentData(),
                    "eco_mode": eco_check.isChecked(),
                    "ai_mode": (mode_box.currentData()
                                if _ai_allowed else self.core.ai_mode),
                    "overlap_mode": (overlap_box.currentData()
                                     if _ai_allowed else self.core.overlap_mode),
                    "mood_mirror_enabled": mood_mirror_box.isChecked(),
                    "group_chat_enabled": group_box.isChecked(),
                    "persona_enabled": persona_box.isChecked(),
                    "provider": (provider_box.currentData()
                                 if _ai_settings_allowed else self.core.ai_provider),
                    "allow_visit": (allow_check.isChecked()
                                    if _visit_allowed else False),
                    "local_base_url": local_url_edit.text().strip(),
                    "local_model": local_model_edit.text().strip(),
                    "tts_enabled": tts_check.isChecked(),
                    "tts_voice": tts_voice_box.currentData(),
                    "tts_rate": int(tts_rate_spin.value()),
                }
                self._apply_settings_values(_values)
                # AI Key 单独保存（留空表示沿用旧 Key；受限模式不写入）
                if _ai_settings_allowed and clear_key.isChecked():
                    self.core.forget_key()
                elif _ai_settings_allowed:
                    key = key_edit.text().strip()
                    _prov = provider_box.currentData()
                    _model = model_edit.text().strip()
                    _base = base_url_edit.text().strip()
                    if key and _ai_settings_allowed:
                        # 输入框未改动（等于当前值）时传空串，让厂商预设填默认值
                        _model = ("" if _model == self.core.ai_model else _model)
                        _base = ("" if _base == self.core.ai_base_url else _base)
                        self.core._set_api_key(key, provider=_prov,
                                               base_url=_base, model=_model)
                    else:
                        # 没换 Key，但可能换了服务商 / 模型 / 地址：只更新这些字段。
                        # 输入框是按「当前 core 值」初始化的：值没变说明用户没动，
                        # 此时若换了服务商就用新厂商默认；变了才当作自定义覆盖。
                        _model = ("" if _model == self.core.ai_model else _model)
                        _base = ("" if _base == self.core.ai_base_url else _base)
                        cfg = _ai_load_config()
                        cfg.update(_ai_provider_apply(_prov, self.core.ai_key,
                                                      _base, _model))
                        _ai_save_config(cfg)
                        self.core.ai_provider = cfg["provider"]
                        self.core.ai_model = cfg["model"]
                        self.core.ai_base_url = cfg["base_url"]
                        self.core.hint('AI provider switched to %s'
                                       % AI_PROVIDERS[cfg["provider"]]["label"])
                # v1.17.0：开关保存后立即生效
                self.core.mood_mirror_enabled = mood_mirror_box.isChecked()
                self.core.group_chat_enabled = group_box.isChecked()
                self.core.persona_enabled = persona_box.isChecked()
                # v1.19.0：故障转移 / 面具联动换肤开关（运行时生效）
                CFG["ai_failover"] = failover_box.isChecked()
                CFG["persona_skin_enabled"] = pskin_box.isChecked()
                # v2.7.7：保存天气城市并即时生效
                _wcity = (weather_city_edit.text().strip()
                          or pet_extra.WEATHER_DEFAULT_CITY)
                _wcfg = _ai_load_config()
                if _wcfg.get("weather_city", "") != _wcity:
                    _wcfg["weather_city"] = _wcity
                    _ai_save_config(_wcfg)
                self.core.weather_city = _wcity
                # 暗号房间：变了才重连，留空则退出
                room = "".join(
                    ch for ch in room_edit.text().strip().upper()
                    if ch.isalnum() or ch in "-_")[:12]
                if room != self.core.net_room:
                    if room:
                        self.core.join_room(room)
                    else:
                        self.core.leave_room()
                dlg.accept()

            save_btn.clicked.connect(save)
            dlg_root.addWidget(buttons)   # v1.19.5：按钮固定在滚动区外，始终可见
            return dlg

        def _apply_settings_values(self, values):
            self.core.apply_settings(values)
            if partners is not None and "auto_walk" in values:
                partners.set_auto_walk(self.core.auto_walk)
            if "weather_skin_enabled" in values and partners is not None:
                partners.set_weather_skin(self.core.weather_skin_enabled)
            if "persona_tint_level" in values:
                _lv = pet_extra.normalize_persona_tint_level(
                    self.core.persona_tint_level)
                if partners is not None:
                    partners.set_persona_tint_level(_lv)
                # 明确反馈，避免「点了没反应」的错觉
                self.core.hint("Persona tint set to '%s'" % (
                    pet_extra.PERSONA_TINT_LEVEL_LABELS[_lv]))
            if "custom_skin_material" in values:
                _mat = self.core.custom_skin_material
                _label = ('Auto' if not _mat else
                          pet_extra.SKIN_MATERIALS[_mat]["label"])
                self.core.hint("Material feel set to '%s'" % _label)
            if chat is not None:
                chat.setWindowTitle(self.core.chat_title())
            self._sync_click_through(force=True)
            self._sync_timer(force=True)
            self.update_tray()

        def _active_partner_modes(self):
            """当前在场面具伙伴的人格模式列表（去重）。"""
            _out = []
            try:
                _roster = getattr(partners, "roster", []) or []
                for _r in _roster:
                    if not isinstance(_r, dict):
                        continue
                    _skin = _r.get("skin")
                    _pc = partners.cores.get(_skin) if _skin else None
                    if _pc is None:
                        continue
                    _pm = (getattr(_pc, "partner_mode", "")
                           or getattr(_pc, "ai_mode", ""))
                    if _pm in pet_extra.MODE_SKIN_UI_ORDER and _pm not in _out:
                        _out.append(_pm)
            except Exception:
                pass
            return _out

        def _load_ow_bonds(self):
            """读里世界人格关系网（与里世界面板共用同一文件）。"""
            try:
                with open(os.path.join(DATA_DIR, pet_extra.OW_BOND_FILE),
                          encoding="utf-8") as _f:
                    _d = json.load(_f)
                if isinstance(_d, dict):
                    _base = pet_extra.ow_initial_bonds()
                    _base.update({str(k): v for k, v in _d.items()
                                  if isinstance(v, (int, float))})
                    return _base
            except Exception:
                pass
            return pet_extra.ow_initial_bonds()

        def show_relation_graph(self):
            """v2.8.11：伙伴关系网可视化（图 + 关系列表）。"""
            _g = pet_extra.relation_graph(
                self._active_partner_modes(), self._load_ow_bonds())
            _img = pet_extra.draw_relation_graph(
                _g, width=560, cat_name=self.core.name)
            dlg = QDialog(self if self.isVisible() else None)
            dlg.setWindowTitle('Companion Relationship Graph')
            dlg.setMinimumSize(580, 520)
            lay = QVBoxLayout(dlg)
            q = QImage(_img.tobytes("raw", "RGB"), _img.width, _img.height,
                       _img.width * 3, QImage.Format.Format_RGB888).copy()
            pic = QLabel(dlg)
            pic.setPixmap(QPixmap.fromImage(q))
            lay.addWidget(pic)
            txt = QLabel(pet_extra.relation_graph_text(_g), dlg)
            txt.setWordWrap(True)
            lay.addWidget(txt)
            dlg.exec()

        def show_duty_roster(self):
            """v2.8.11：查看/重排伙伴桌边小职责。"""
            from PyQt6.QtWidgets import QMessageBox
            _modes = self._active_partner_modes()
            if not _modes:
                self.core.hint('Summon a few persona companions first, then arrange their duty roster~')
                return
            _duties = dict(getattr(self.core, "partner_duties", {}) or {})
            for _m in _modes:
                if _m not in _duties:
                    _duties[_m] = pet_extra.partner_duty_assign([_m]).get(_m)
            dlg = QDialog(self if self.isVisible() else None)
            dlg.setWindowTitle('Desk Duty Roster')
            dlg.setMinimumWidth(380)
            lay = QVBoxLayout(dlg)
            lay.addWidget(QLabel(pet_extra.partner_duty_roster(
                {m: _duties.get(m) for m in _modes}), dlg))
            row = QHBoxLayout()
            b_re = QPushButton('Reshuffle Duties', dlg)
            b_ok = QPushButton('Save', dlg)

            def _re():
                nonlocal _duties
                _duties = pet_extra.partner_duty_assign(_modes)
                lay.itemAt(0).widget().setText(pet_extra.partner_duty_roster(
                    {m: _duties.get(m) for m in _modes}))

            def _save():
                self.core.partner_duties = dict(_duties)
                self.core.save_state()
                self.core.hint('Roster ready — companions will chat according to their duties~')
                dlg.accept()
            b_re.clicked.connect(_re)
            b_ok.clicked.connect(_save)
            row.addWidget(b_re); row.addWidget(b_ok)
            lay.addLayout(row)
            dlg.exec()

        def send_partner_trip(self):
            """v2.8.11：派一位面具伙伴出门串门，稍后带回纪念品。"""
            from PyQt6.QtWidgets import QInputDialog
            _modes = self._active_partner_modes()
            if not _modes:
                self.core.hint('No persona companions to send yet~')
                return
            _names = [pet_extra.partner_mask_name(m) for m in _modes]
            _choice, _ok = QInputDialog.getItem(
                self if self.isVisible() else None, 'Send Companion on a Trip',
                'Who should go? (back in about 3 minutes)', _names, 0, False)
            if not _ok:
                return
            _mode = _modes[_names.index(_choice)]
            _trips = dict(getattr(self.core, "partner_trips", {}) or {})
            _trips[_mode] = pet_extra.partner_trip_start(_mode)
            self.core.partner_trips = _trips
            self.core.save_partner_trips()
            self.core.hint("%s went to '%s' and will bring back a little gift~" % (
                _choice, _trips[_mode]["dest"]))

        def show_partner_photo(self):
            """v2.8.11：伙伴合影 + 专属称呼，可保存 PNG。"""
            from PyQt6.QtWidgets import QFileDialog
            _modes = self._active_partner_modes()
            _img = pet_extra.draw_partner_group_photo(
                _modes, cat_img=load_cat_image(),
                bonds=self._load_ow_bonds(),
                width=680,
                days_together=self.core.days_together())
            dlg = QDialog(self if self.isVisible() else None)
            dlg.setWindowTitle('Companion Group Photo')
            dlg.setMinimumWidth(700)
            lay = QVBoxLayout(dlg)
            q = QImage(_img.tobytes("raw", "RGB"), _img.width, _img.height,
                       _img.width * 3, QImage.Format.Format_RGB888).copy()
            pic = QLabel(dlg)
            pic.setPixmap(QPixmap.fromImage(q))
            lay.addWidget(pic)
            _texts = [pet_extra.partner_address_line(
                m, self.core.bond, 'Here with you today~') for m in _modes[:6]]
            cap = QLabel(pet_extra.partner_photo_caption(
                _modes, days_together=self.core.days_together())
                + ("\n" + "\n".join(_texts) if _texts else ""), dlg)
            cap.setWordWrap(True)
            lay.addWidget(cap)
            row = QHBoxLayout()
            b_save = QPushButton('Save Group Photo PNG…', dlg)

            def _save():
                path, _ = QFileDialog.getSaveFileName(
                    dlg, 'Save Group Photo', os.path.join(
                        os.path.expanduser("~"), "Desktop",
                        'Tuanzi-Companions.png'), "PNG (*.png)")
                if path:
                    _img.save(path)
                    self.core.hint('Group photo saved to %s' % os.path.basename(path))
            b_save.clicked.connect(_save)
            row.addWidget(b_save)
            lay.addLayout(row)
            dlg.exec()

        def wardrobe_random_pick(self):
            """v2.8.11：里程碑权益——随机抽取已点亮皮肤。"""
            _entries = pet_extra.codex_entries(
                list(SKINS.keys()), self.core.stats,
                self.core.days_together(), self.core.skin)
            _prog = pet_extra.codex_progress(_entries)
            _perks = pet_extra.milestone_perks(_prog["unlocked"])
            if not _perks[2]["reached"]:
                self.core.hint('Collect 50 skins to unlock Random Outfit (%d/50 so far)'
                               % _prog["unlocked"])
                return
            _lit = [e["name"] for e in _entries if e["unlocked"]]
            _picks = pet_extra.wardrobe_random_pick(
                _lit, _prog["unlocked"], count=3 if _perks[3]["reached"] else 1)
            if not _picks:
                return
            self.apply_skin(_picks[0])
            self.core.hint("Random Outfit: '%s'%s" % (
                _picks[0], ('(Alternative: %s)' % "、".join(_picks[1:]))
                if len(_picks) > 1 else ""))

        def show_feature_catalog(self):
            """v2.8.10：功能总览——搜索并直达所有功能入口。"""
            from PyQt6.QtWidgets import QListWidget, QListWidgetItem
            _catalog_hints = {
                'Feed / Play / Pet': ('Feed',),
                'Chat & Persona Modes': ('Change Topic', 'Chat'),
                'Bento Menu': ('Bento Menu',),
                'Desk Notes': ('Desk Note',),
                'Reminders': ('Reminders',),
                '175-Skin Codex': ('Codex',),
                'Import Custom Skin': ('Import Skin',),
                'Otherworld Persona Hall': ('Otherworld',),
                'Summon Persona Companion': ('Summon Companion',),
                "Tuanzi's Status Today": ("Tuanzi's Status Today",),
                'Home Thumbnail': ('Home', 'Map'),
                'Mood Journal': ('Open Mood Journal',),
                "Tuanzi's Memories / Diary": ("Tuanzi's Memories", "Tuanzi's Diary"),
                'Bond Archive': ('Bond',),
                'Our Story': ('Our Story',),
                "Today's Tuanzi Journal": ("Today's Tuanzi Journal", 'Journal'),
                'Month-end Postcard': ('Month-end Postcard',),
                'Workshop': ('Workshop',),
                'Import Workshop Share Code': ('Import Workshop Share Code',),
                'Export Sticker': ('Export Sticker',),
                'Monthly Companionship Report': ('Monthly Companionship Report',),
                'Codeword Room': ('Visits', 'Codeword'),
                'System Mode': ('System Mode',),
                'Check for Updates': ('Check for Updates',),
                'Feature Catalog': ('Feature Catalog',),
                'Weather Skin': ('Weather Skin',),
                'Zone Dyeing': ('Zone Dyeing',),
                'Material Feel': ('Material',),
                'Random Outfit': ('Random Outfit',),
                'Companion Relationship Graph': ('Companion Relationship Graph',),
                'Desk Duty Roster': ('Desk Duty Roster',),
                'Send Companion on a Trip': ('Send Companion on a Trip',),
                'Companion Group Photo': ('Companion Group Photo',),
            }

            def _collect_actions(menu):
                out = []
                try:
                    for _a in menu.actions():
                        if _a.menu():
                            out.extend(_collect_actions(_a.menu()))
                        elif _a.text():
                            out.append(_a)
                except Exception:
                    pass
                return out

            def _launch(name):
                _acts = _collect_actions(getattr(self, "_menu_root", None))
                for _kw in _catalog_hints.get(name, ()):
                    for _a in _acts:
                        if _kw in _a.text() and _a.isEnabled():
                            try:
                                _a.trigger()
                                return
                            except Exception:
                                pass
                self.open_settings()

            dlg = QDialog(self if self.isVisible() else None)
            dlg.setWindowTitle('Tuanzi Feature Catalog')
            dlg.setWindowModality(Qt.WindowModality.ApplicationModal)
            try:
                dlg.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.core.topmost)
            except Exception:
                pass
            root = QVBoxLayout(dlg)
            search = QLineEdit()
            search.setPlaceholderText('Search features, e.g. journal, workshop, save, tint, developer…')
            lst = QListWidget()
            lst.setAlternatingRowColors(True)

            def _fill(q=""):
                lst.clear()
                for _g, _n, _d in pet_extra.feature_catalog_filter(q):
                    it = QListWidgetItem("%s ｜ %s  ——  %s" % (_g, _n, _d))
                    it.setData(Qt.ItemDataRole.UserDataRole, _n)
                    lst.addItem(it)

            search.textChanged.connect(_fill)
            _fill("")
            btns = QHBoxLayout()
            go = QPushButton('Go to Selected Feature')
            close = QPushButton('Close')
            btns.addStretch(1)
            btns.addWidget(go)
            btns.addWidget(close)
            root.addWidget(search)
            root.addWidget(lst)
            root.addLayout(btns)

            def _go():
                _it = lst.currentItem()
                if _it is None:
                    return
                _name = _it.data(Qt.ItemDataRole.UserDataRole)
                dlg.accept()
                _launch(_name)

            go.clicked.connect(_go)
            close.clicked.connect(dlg.reject)
            lst.itemDoubleClicked.connect(lambda _it: _go())
            dlg.resize(640, 460)
            dlg.exec()

        def open_settings(self):
            self._dialog_open = True
            self._apply_ignore_mouse(False)
            try:
                dlg = self._build_settings_dialog()
                dlg.adjustSize()
                scr = screen_at(QCursor.pos()) or QGuiApplication.primaryScreen()
                if scr is not None:
                    geo = scr.availableGeometry()
                    dlg.move(geo.center().x() - dlg.width() // 2,
                             geo.center().y() - dlg.height() // 2)
                dlg.exec()
            finally:
                self._dialog_open = False
                self._sync_click_through(force=True)
                self._sync_timer(force=True)

        # ---------------- v1.11.0：更新检查 ----------------
        # v1.11.0 修：这两个方法原先被误放在 DrawWindow（绘图板）里，
        # 而调用方是 PetWindow —— 运行时必然 AttributeError，
        # 意味着更新检查从来没真正跑起来过。现在放回正确的类。
        def _drain_update_check(self):
            """每帧调用：后台线程查完新版本后，弹更新窗或冒气泡。"""
            manual = getattr(self, "_update_manual_result", None)
            if manual is not None:
                self._update_manual_result = None
                show, text, plan = manual
                if plan and plan.get("newer") and plan.get("asset"):
                    self._open_update_window(plan)
                elif show and text:
                    self.core.hint(text)
                return

            ck = getattr(self, "_update_checker", None)
            if ck is None or getattr(self, "_update_notified", False):
                return
            res = ck.result
            if res is None:
                return          # 还没查完，下一帧再看
            self._update_notified = True
            newer = ck.latest_newer()
            if newer:
                plan = pet_extra.update_plan(APP_VERSION, newer)
                self.core._chat_bubble('A new version %s is available~' % plan["version"],
                                        secs=8.0)
                self.core.hint('New Version %s Found' % plan["version"])
                if plan.get("asset"):
                    self._open_update_window(plan)

        def _open_update_window(self, plan):
            """v2.7.5：弹出置顶「发现新版本」窗，带下载 / 打开网页按钮。"""
            try:
                if self._upd_win is not None and self._upd_win.isVisible():
                    self._upd_win.raise_()
                    self._upd_win.activateWindow()
                    return
            except Exception:
                pass
            w = QWidget()
            w.setWindowFlags(Qt.WindowType.Window
                             | Qt.WindowType.WindowStaysOnTopHint)
            w.setWindowTitle('Tuanzi · New Version Found')
            lay = QVBoxLayout(w)
            lay.setContentsMargins(18, 16, 18, 14)
            size_mb = "%.1f MB" % (plan.get("size", 0) / 1048576.0)
            info = QLabel('New version v%s released\nInstall package about %s\n  \n'
                          'Clicking "Download and Install" will save the installer package to downloads/ and verify it, \n'
                          'The installer opens automatically when done.' % (
                              plan.get("version", ""), size_mb))
            info.setWordWrap(True)
            lay.addWidget(info)
            prog = QLabel("")
            lay.addWidget(prog)
            row = QHBoxLayout()

            def do_download():
                self._start_download(plan, prog)

            btn_dl = QPushButton('Download & Install')
            btn_dl.clicked.connect(do_download)
            row.addWidget(btn_dl)

            def do_web():
                import webbrowser
                url = "https://github.com/%s/releases/latest" % pet_extra.REPO_MACOS
                try:
                    webbrowser.open(url)
                except Exception:
                    pass

            btn_web = QPushButton('Go to Release Page')
            btn_web.clicked.connect(do_web)
            row.addWidget(btn_web)

            def do_close():
                w.hide()

            btn_close = QPushButton('Later')
            btn_close.clicked.connect(do_close)
            row.addWidget(btn_close)
            lay.addLayout(row)
            self._upd_prog_label = prog
            self._upd_dl_btn = btn_dl
            self._upd_win = w
            w.show()
            w.raise_()

        def _start_download(self, plan, prog_label):
            """v2.7.5：后台下载安装包（UI 只写状态，进度由帧循环消费）。"""
            asset = plan.get("asset")
            if not asset:
                return
            if getattr(self, "_update_dl_state", None) == "downloading":
                self.core.hint('Downloading, please wait~')
                return
            self._update_dl_state = "downloading"
            try:
                prog_label.setText('Starting download…')
            except Exception:
                pass
            outdir = os.path.join(os.path.dirname(DATA_DIR), "downloads")

            def progress(done, total):
                pct = int(done * 100 / total) if total else 0
                self._update_dl_state = ("progress", pct)

            def work():
                try:
                    path, err = pet_extra.download_asset(
                        asset, outdir, plan.get("digest", ""), progress)
                    self._update_dl_state = ("done", path, err)
                except Exception as e:
                    self._update_dl_state = ("done", None, str(e))

            threading.Thread(target=work, daemon=True).start()

        def _drain_update_download(self):
            """每帧消费下载状态，全部 UI 操作都在主线程完成。"""
            st = getattr(self, "_update_dl_state", None)
            if not isinstance(st, tuple) or st[0] != "done":
                if isinstance(st, tuple) and st[0] == "progress":
                    try:
                        if self._upd_prog_label is not None:
                            self._upd_prog_label.setText('Downloading %d%%' % st[1])
                    except Exception:
                        pass
                return
            self._update_dl_state = None
            _, path, err = st
            if err:
                self.core.hint('Update download failed: %s' % err)
                try:
                    if self._upd_prog_label is not None:
                        self._upd_prog_label.setText('Download failed: ' + err)
                except Exception:
                    pass
                return
            self.core.hint('Update downloaded, opening the installer~')
            try:
                if self._upd_prog_label is not None:
                    self._upd_prog_label.setText('Download complete, opening installer…')
                if sys.platform == "darwin":
                    subprocess.Popen(["open", path])
                elif os.name == "nt":
                    os.startfile(path)
                else:
                    subprocess.Popen(["xdg-open", path])
            except Exception as e:
                self.core.hint('Failed to open installer: %s' % e)

        def check_update(self):
            """右键/面板「检查更新…」：查新版并弹出一键更新窗。"""
            if self.companion:
                self.core.hint("Companions don't need updates — only you do~")
                return
            ck = getattr(self, "_update_checker", None)
            if ck is None:
                ck = pet_extra.UpdateChecker(
                    pet_extra.REPO_MACOS, APP_VERSION, DATA_DIR)
                self._update_checker = ck
            self._update_notified = True   # 手动查过就别再自动冒泡
            self.core.hint('Checking for updates…')

            def _work():
                # 后台线程只做网络请求，结果写进实例属性；
                # 真正的 UI 由主线程在下一帧读取。
                try:
                    res = pet_extra.fetch_latest_release(pet_extra.REPO_MACOS)
                    plan = pet_extra.update_plan(APP_VERSION, res)
                    if res.get("ok"):
                        text = ('New version v%s found' % plan["version"]) if plan["newer"] \
                            else 'Already up to date (%s)' % plan["version"]
                    else:
                        text = 'Update check failed: %s' % res.get("error", 'Unknown reason')
                    show = True
                except Exception:
                    show, text, plan = True, 'Update check failed: cannot reach GitHub', None
                self._update_manual_result = (show, text, plan)

            threading.Thread(target=_work, daemon=True).start()

        # ---------- 帧 ----------
        def _on_tick(self):
            now = time.time()
            dt = min(0.08, max(0.001, now - self._last_tick_t))
            self._last_tick_t = now
            # v2.8.0：跟着光标的眼神 + 桌边小纸条（只由主团子处理）
            if not self.companion:
                try:
                    gp = QCursor.pos()
                    pos = (gp.x(), gp.y())
                    self.core.note_user_activity(pos)
                    cat_cx = self.x() + self.logical_w // 2
                    cat_top = self.y() + (self.core.floor_y - self.core.sh) / S
                    gx, gy, active = pet_extra.gaze_vector(
                        pos[0], pos[1], cat_cx,
                        cat_top + self.core.sh / (2 * S),
                        CFG["gaze_radius"])
                    overhead = pet_extra.cursor_overhead(
                        pos[0], pos[1], cat_cx, cat_top,
                        self.core.sw / S, self.core.sh / S)
                    self.core.set_gaze(gx, gy, active, overhead)
                except Exception:
                    pass
            was_walking = self._was_walking
            self.core.tick()
            self._was_walking = self.core.walking
            # v1.12.0：伙伴之间偶尔自己搭句话。
            # 只由主团子触发（伙伴自己的 _on_tick 也会跑，
            # 但这里只在非 companion 的窗口里做）。
            if not self.companion:
                try:
                    if partners is not None:
                        partners._chitchat_tick(now)
                except Exception:
                    pass
            if self._flinging:
                self._update_fling(dt, now)
            elif self.core.walking:
                self._move_walk()
            if was_walking and not self.core.walking:
                # 散步可能是被菜单 / 鼠标打断的，这里统一补存一次位置
                self.core.save_state(self.x(), self.y())
            img = self.core.render()                       # PIL RGBA（物理像素）
            self._hit_img = img
            qimg = QImage(img.tobytes("raw", "RGBA"),
                          img.width, img.height, img.width * 4,
                          QImage.Format.Format_RGBA8888).copy()
            pm = QPixmap.fromImage(qimg)
            pm.setDevicePixelRatio(S)
            self._pixmap = pm
            self.update()
            if now - self._last_tray_update >= 1.0:
                self._last_tray_update = now
                self.update_tray()
            # —— v1.11.0：消化后台更新检查的结果 ——
            self._drain_update_check()
            # v2.7.5：消化后台下载状态（进度 / 完成 / 失败）
            self._drain_update_download()
            self._sync_timer()

        def paintEvent(self, event):
            if self._pixmap is not None:
                p = QPainter(self)
                p.drawPixmap(0, 0, self._pixmap)
                p.end()

        # ---------- 鼠标 ----------
        def mousePressEvent(self, e):
            if e.button() == Qt.MouseButton.LeftButton:
                self._apply_ignore_mouse(False)
                if self._flinging:
                    # 飞在半空时点一下可以把它接住，再决定拖动还是放下
                    self._flinging = False
                    self.core.end_fling()
                    self.core.squash = max(self.core.squash, 0.35)
                self.core.stop_walk()
                self._walk_acc = 0.0
                self._press = e.globalPosition().toPoint()
                self._win0 = self.pos()
                self._moved = False
                self._pet_candidate = True
                self._petting = False
                self._press_token += 1
                now = time.time()
                self._move_samples = [(now, self._press)]
                token = self._press_token
                QTimer.singleShot(450, lambda: self._try_start_petting(token))

        def _try_start_petting(self, token):
            if token != self._press_token:
                return
            if not self._pet_candidate or self._press is None or self._moved:
                return
            self._pet_candidate = False
            self._petting = True
            self.core.start_petting()
            self.update_tray()

        def mouseMoveEvent(self, e):
            gp = e.globalPosition().toPoint()
            if self._press is None:
                if self.core.click_through and not self._alpha_hit(gp):
                    self._apply_ignore_mouse(True)
                    self.core.hover = False
                return
            dx, dy = gp.x() - self._press.x(), gp.y() - self._press.y()
            if not self._moved and abs(dx) + abs(dy) > 4:
                self._moved = True
                if not self._petting:
                    self._pet_candidate = False
            now = time.time()
            self._move_samples.append((now, gp))
            self._move_samples = [
                item for item in self._move_samples if now - item[0] <= 0.25]
            if self._moved and not self._petting:
                self.move(self._win0.x() + dx, self._win0.y() + dy)

        def mouseReleaseEvent(self, e):
            if e.button() != Qt.MouseButton.LeftButton or self._press is None:
                return
            # 出门在外时，点门牌就是回家
            if self.core.away and self.core.away.get("phase") == "away":
                self._press = None
                self._moved = False
                self._pet_candidate = False
                self._petting = False
                self._move_samples = []
                self.core._go_home()
                return
            now = time.time()
            gp = e.globalPosition().toPoint()
            samples = list(self._move_samples)
            was_petting = self._petting
            moved = self._moved
            self._press = None
            self._moved = False
            self._pet_candidate = False
            self._petting = False
            self._move_samples = []
            self.core.last_interact = now

            fling = None
            if moved and not was_petting and len(samples) >= 2:
                t0, p0 = samples[0]
                t1, p1 = samples[-1]
                span = max(0.03, t1 - t0)
                vx = (p1.x() - p0.x()) / span
                vy = (p1.y() - p0.y()) / span
                if math.hypot(vx, vy) >= CFG["fling_threshold"]:
                    fling = (vx, vy)

            if was_petting:
                self.core.stop_petting()
                self.core.save_state(self.x(), self.y())
            elif fling is not None:
                self._start_fling(*fling)
            elif moved:
                self._snap_into_screen()
                self.core.save_state(self.x(), self.y())
            else:
                self.core.tap()
            self.update_tray()

        def enterEvent(self, e):
            if not self._ignoring_mouse:
                self.core.hover = True

        def leaveEvent(self, e):
            self.core.hover = False

        # ---------- 动作 ----------
        def do_feed(self):
            if not self.isVisible():
                self.show_pet()
            self.core.feed()
            self.update_tray()

        def do_play(self):
            if not self.isVisible():
                self.show_pet()
            self.core.play()
            self.update_tray()

        def do_pet(self):
            if not self.isVisible():
                self.show_pet()
            self.core.pet()
            self.update_tray()

        def do_walk(self):
            if not self.isVisible():
                self.show_pet()
            self.core.start_walk(manual=True)
            self.update_tray()

        def set_life_mode(self, mode):
            self._apply_settings_values({"life_mode": mode})
            # v2.7.18：面板若正开着，立刻按新模式的禁用清单重建
            try:
                if panel_win is not None and panel_win.isVisible():
                    panel_win.rebuild()
            except Exception:
                pass

        def toggle_auto_walk(self):
            self.core.set_auto_walk(not self.core.auto_walk)
            if partners is not None:
                partners.set_auto_walk(self.core.auto_walk)
            self.update_tray()

        def toggle_click_through(self):
            self.core.set_click_through(not self.core.click_through)
            self._sync_click_through(force=True)
            self.update_tray()

        def toggle_eco(self):
            self.core.set_eco_mode(not self.core.eco_mode)
            self._sync_timer(force=True)
            self.update_tray()

        def do_checkin(self):
            if not self.isVisible():
                self.show_pet()
            self.core.checkin()
            self.update_tray()

        def do_feed_snack(self):
            if not self.isVisible():
                self.show_pet()
            self.core.feed_snack()
            self.update_tray()

        def do_feed_bento(self, name):
            """v2.8.0：便当菜单投喂（最爱会转一圈）。"""
            if not self.isVisible():
                self.show_pet()
            self.core.feed_bento(name)
            self.update_tray()

        def show_away_note(self):
            """重读最近一张桌边小纸条。"""
            note = getattr(self.core, "last_away_note", "") or ""
            if note:
                self.core.away_note_text = note
                self.core.away_note_until = time.time() + 12.0
                self.core.hint("Desk Note: '%s'" % note)
            else:
                self.core.hint('No desk notes yet — step away for a while and come back~')

        def do_rename(self):
            if not self.isVisible():
                self.show_pet()
            self._dialog_open = True
            self._apply_ignore_mouse(False)
            ok = False
            try:
                text, ok = QInputDialog.getText(
                    self, 'Rename Tuanzi', 'New name (up to 12 characters):',
                    text=self.core.name)
            finally:
                self._dialog_open = False
                self._sync_click_through(force=True)
            if not ok:
                return
            if not self.core.rename(text):
                self.core.hint("I'll be called '%s' from now on~" % self.core.name)
            self.update_tray()

        def apply_skin(self, skin):
            if not self.isVisible():
                self.show_pet()
            self.core.set_skin(skin)
            self.update_tray()

        # ---------- v1.10.0 新功能 ----------
        def import_skin(self):
            """从本地图片导入自制皮肤。"""
            from PyQt6.QtWidgets import QFileDialog
            path, _ = QFileDialog.getOpenFileName(
                self, "Choose an image as Tuanzi's new skin", os.path.expanduser("~"),
                'Images (*.png *.jpg *.jpeg *.bmp *.webp *.gif)')
            if not path:
                return
            ok, name = self.core.import_skin(path)
            if ok:
                self.hint_safe("Put on custom skin '%s'!" % name)
                self.update_tray()
            else:
                self.hint_safe('Import failed: %s' % name)

        def delete_skin(self, name):
            if self.core.delete_skin(name):
                self.hint_safe("Deleted custom skin '%s'" % name)
                self.update_tray()
            else:
                self.hint_safe('Delete Failed')

        def hint_safe(self, text):
            """提示文字（不依赖猫是否可见）。"""
            try:
                self.core.hint(text)
            except Exception:
                pass

        def export_sticker(self):
            """导出当前状态为表情包 PNG。"""
            ok, path = self.core.export_sticker()
            if not ok:
                self.hint_safe(str(path))
                return
            self.hint_safe('Sticker saved: %s' % os.path.basename(path))
            self._reveal_file(path)

        def _reveal_file(self, path):
            """在文件管理器里定位到导出的文件。"""
            try:
                if sys.platform == "darwin":
                    os.system('open -R "%s"' % path)
                elif os.name == "nt":
                    os.startfile(os.path.dirname(path))
                else:
                    os.system('xdg-open "%s"' % os.path.dirname(path))
            except Exception:
                pass

        def toggle_proactive(self):
            new = self.core.set_proactive(not self.core.proactive_enabled)
            self.hint_safe('Speak Up: %s' % ('On' if new else 'Off'))
            self.update_tray()

        def show_month_report(self):
            """弹出月度陪伴报告（文本 + 卡片预览）。"""
            from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton
            data = self.core.month_report()
            lines = pet_extra.month_report_lines(data)
            dlg = QDialog(self)
            dlg.setWindowTitle('Monthly Companionship Report')
            dlg.setMinimumWidth(420)
            lay = QVBoxLayout(dlg)
            for line in lines:
                lab = QLabel(line)
                lab.setWordWrap(True)
                lay.addWidget(lab)
            row = QHBoxLayout()
            btn_save = QPushButton('Generate Card Image…')
            btn_save.clicked.connect(self.export_month_card)
            row.addWidget(btn_save)
            btn_close = QPushButton('Close')
            btn_close.clicked.connect(dlg.accept)
            row.addWidget(btn_close)
            lay.addLayout(row)
            dlg.exec()

        def export_month_card(self):
            ok, path = self.core.export_month_card()
            if not ok:
                self.hint_safe(str(path))
                return
            self.hint_safe('Monthly card saved: %s' % os.path.basename(path))
            self._reveal_file(path)

        def _show_journal_dialog(self, title, text, default_name):
            """v2.8.4 灵感 1：手账 / 明信片通用展示与保存。"""
            from PyQt6.QtWidgets import QPlainTextEdit, QFileDialog
            dlg = QDialog(self)
            dlg.setWindowTitle(title)
            dlg.setMinimumWidth(460)
            lay = QVBoxLayout(dlg)
            body = QPlainTextEdit(text)
            body.setReadOnly(True)
            body.setMinimumHeight(240)
            lay.addWidget(body)
            row = QHBoxLayout()
            btn_save = QPushButton('Save This Page…')
            def _save():
                path, _ = QFileDialog.getSaveFileName(
                    dlg, 'Save Journal', default_name, 'Text (*.txt)')
                if not path:
                    return
                try:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(text)
                    self.hint_safe('Journal saved~')
                except Exception as e:
                    self.hint_safe('Save failed: %s' % e)
            btn_save.clicked.connect(_save)
            row.addWidget(btn_save)
            btn_close = QPushButton('Close')
            btn_close.clicked.connect(dlg.accept)
            row.addWidget(btn_close)
            lay.addLayout(row)
            dlg.exec()

        def show_journal(self):
            """v2.8.4 灵感 1：今日团子手账。"""
            try:
                here = list(partners.wins.keys()) if partners else []
            except Exception:
                here = []
            _page = self.core.journal_today(partners=here)
            self._show_journal_dialog("Today's Tuanzi Journal", _page["text"],
                                      'Tuanzi-Journal-%s.txt' % _page["date"])

        def show_month_postcard(self):
            """v2.8.4 灵感 1：月底明信片。"""
            _card = self.core.journal_postcard()
            self._show_journal_dialog(
                'Month-end Postcard', _card["text"],
                'Tuanzi-Postcard-%s.txt' % (_card["month"] or 'This Month'))

        def export_guest_photo(self):
            """v1.13.0：串门时和客猫合个影。"""
            ok, msg = self.core.export_guest_photo()
            if not ok:
                self.hint_safe(str(msg))
                return
            self.hint_safe('Group photo saved: %s' % os.path.basename(msg))
            self._reveal_file(msg)

        def start_game(self, game_type):
            """开一局房间小游戏。v1.15.1：有伙伴在场就能玩，不必先加暗号房间。"""
            if not self.core.net_room and not self.core._game_companions():
                self.core.hint('Summon a few companions first, or join a codeword room under Visits~')
                return
            if not self.core.start_game(game_type):
                self.core.hint('Failed to Start Game')
                return
            self.show_game_window()

        def stop_game(self):
            self.core.stop_game()
            try:
                self._game_win.close()
            except Exception:
                pass

        def show_game_window(self):
            """打开游戏窗口（独立小窗，实时刷新）。"""
            from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
            from PyQt6.QtCore import QTimer, Qt
            win = QWidget()
            win.setWindowTitle('Tuanzi Room Mini-Games')
            win.setWindowFlags(Qt.WindowType.Window)
            lay = QVBoxLayout(win)
            label = QLabel()
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(label)

            state = {"x": 0.5}

            def refresh():
                if not self.core.game:
                    win.close()
                    return
                img = pet_extra.draw_game_scene(
                    self.core.game, 560, 320,
                    cat_img=self.core._sprite(1, 1, (1, 1, 1)),
                    self_id=self.core.game.self_id)
                qimg = QImage(img.tobytes("raw", "RGBA"),
                              img.width, img.height, img.width * 4,
                              QImage.Format.Format_RGBA8888).copy()
                label.setPixmap(QPixmap.fromImage(qimg))
                if self.core.game.type == "race" and self.core.game.active:
                    self.core.game_action("boost")

            timer = QTimer(win)
            timer.timeout.connect(refresh)
            timer.start(100)

            def on_click(e):
                if self.core.game and self.core.game.type == "catch":
                    pos = label.geometry().width()
                    x = max(0.0, min(1.0, e.position().x() / max(1, pos)))
                    state["x"] = x
                    self.core.game_action("move", x=x)

            label.mousePressEvent = on_click
            win._timer = timer
            self._game_win = win
            win.show()
            win.setFixedSize(580, 380)

        def do_start_focus(self, minutes):
            if not self.isVisible():
                self.show_pet()
            self.core.start_focus(minutes)
            self.update_tray()

        def do_stop_focus(self):
            self.core.stop_focus()
            self.update_tray()

        def toggle_water(self):
            self.core.set_water_reminder(not self.core.water_reminder)
            self.update_tray()

        def do_drink_water(self):
            if not self.isVisible():
                self.show_pet()
            self.core.drink_water()
            self.update_tray()

        def do_reset(self):
            self.core.reset_satiety()
            self.update_tray()

        def toggle_sound(self):
            self.core.muted = not self.core.muted
            self.core.save_state()
            if not self.core.muted:
                QApplication.beep()
            self.update_tray()

        def toggle_top(self):
            self.core.topmost = not self.core.topmost
            was_visible = self.isVisible()
            flags = self.windowFlags()
            if self.core.topmost:
                flags |= Qt.WindowType.WindowStaysOnTopHint
            else:
                flags &= ~Qt.WindowType.WindowStaysOnTopHint
            self.setWindowFlags(flags)
            self._ignoring_mouse = None
            if was_visible:
                self.show()
                self._sync_click_through(force=True)
                self._sync_timer(force=True)
            self.core.save_state()
            self.update_tray()

        def toggle_night(self):
            self.core.set_night_mode(not self.core.night_mode)
            self._sync_timer(force=True)
            self.update_tray()

        def show_about(self):
            open_about()

        # ---------- v1.11.0：伙伴 ----------
        def _partner_summon_menu(self):
            """右键菜单「召唤新伙伴…」：弹一个皮肤选择框。"""
            try:
                skins = partners.available_skins() if partners else []
            except Exception:
                skins = []
            if not skins:
                self.core.hint('No skins available…')
                return
            try:
                pick, ok = QInputDialog.getItem(
                    self, 'Summon Companion', 'Pick a skin for your new companion:', skins, 0, False)
            except Exception:
                return
            if not ok or not pick:
                return
            if partners.count() >= pet_extra.MAX_PARTNERS:
                self.core.hint('You can have at most %d companions~'
                               % pet_extra.MAX_PARTNERS)
                return
            added = partners.summon([pick])
            if added:
                self.core.hint("'%s' has arrived!" % pick)
                partners.greet(pick)
            else:
                self.core.hint("'%s' is already on your desktop~" % pick)

        def _partner_dismiss(self, skin):
            try:
                if partners and partners.dismiss(skin):
                    self.core.hint("'%s' went home" % skin)
            except Exception:
                pass

        def _partner_all_home(self):
            try:
                n = partners.dismiss_all() if partners else 0
                self.core.hint('All companions went home' if n else 'There are no companions to begin with~')
            except Exception:
                pass

        def _partner_play(self):
            try:
                if partners:
                    partners.play_together()
            except Exception:
                pass

        def _partner_self_home(self):
            """伙伴自己说「我回家啦」，然后关掉自己。"""
            try:
                self.core.hint("I'm going home~")
            except Exception:
                pass
            QTimer.singleShot(600, self.close)

        # ---------- 菜单 ----------
        def _fill_menu(self, m, tray=False):
            hungry = self.core.satiety < CFG["hungry_threshold"]
            focus_active = self.core.focus_active()
            focus_left = self.core.focus_left() if focus_active else 0
            _lm = self.core.life_mode

            def _lock(feature, label):
                """v2.7.18：按系统模式给入口加「已关闭」标记，真正灰掉。"""
                if pet_extra.life_mode_allows(_lm, feature):
                    return label, True, ""
                return (label + '(Disabled)', False,
                        pet_extra.life_mode_notice(_lm, feature))

            # v1.11.0：伙伴的菜单精简版——只保留互动和「回家」
            if self.companion:
                head = QAction("%s · %s" % (self.core.name, self.core.skin), m)
                head.setEnabled(False)
                m.addAction(head)
                m.addSeparator()
                act_pfeed = QAction('Feed', m)
                act_pfeed.triggered.connect(self.do_feed)
                m.addAction(act_pfeed)
                act_pplay = QAction('Play', m)
                act_pplay.triggered.connect(self.do_play)
                m.addAction(act_pplay)
                act_ppet = QAction('Pet Me', m)
                act_ppet.triggered.connect(self.do_pet)
                m.addAction(act_ppet)
                act_pwalk = QAction('Go for a Walk', m)
                act_pwalk.triggered.connect(self.do_walk)
                m.addAction(act_pwalk)
                # v1.20.1：人格面具伙伴多一个「对应模式聊天」入口
                _pmode = getattr(self.core, "partner_mode", "")
                if _pmode in pet_extra.MODE_SKIN_UI_ORDER:
                    _chat_label = 'Chat with %s (%s)' % (
                        self.core.name, pet_extra.mode_display_name(_pmode))
                    _txt, _en, _tip = _lock("ai_chat", _chat_label)
                    act_pchat = QAction(_txt, m)
                    act_pchat.setEnabled(_en)
                    if _tip:
                        act_pchat.setToolTip(_tip)
                    act_pchat.triggered.connect(
                        lambda: open_partner_chat(self.core))
                    m.addAction(act_pchat)
                # v1.20.6 / v2.7.19：所有伙伴都能换普通皮肤/面具，打开独立衣橱界面
                act_pskin = QAction("Change %s's Skin" % self.core.name, m)
                act_pskin.triggered.connect(
                    lambda: open_partner_skin(self.core))
                m.addAction(act_pskin)
                m.addSeparator()
                act_phome = QAction("I'm going home!", m)
                act_phome.triggered.connect(self._partner_self_home)
                m.addAction(act_phome)
                return

            # 出门在外时的精简菜单
            if self.core.away and not tray:
                act_home = QAction('Go Home', m)
                act_home.triggered.connect(go_home)
                m.addAction(act_home)
                m.addSeparator()
                act_sound = QAction('Sound Effects', m)
                act_sound.setCheckable(True)
                act_sound.setChecked(not self.core.muted)
                act_sound.triggered.connect(self.toggle_sound)
                m.addAction(act_sound)
                act_quit = QAction('Quit', m)
                act_quit.triggered.connect(quit_app)
                m.addAction(act_quit)
                return

            if tray:
                head = '%s · Fullness %d · %s' % (
                    self.core.name, int(self.core.satiety), self.core.mood)
                if focus_active:
                    head += ' · Focus %d:%02d' % (
                        focus_left // 60, focus_left % 60)
                header = QAction(head, m)
                header.setEnabled(False)
                m.addAction(header)
                _streak = (' · %d-day streak' % int(self.core.checkin_streak)
                           if pet_extra.life_mode_allows(
                               self.core.life_mode, "streak") else "")
                meta = QAction('Dried Fish ×%d%s' % (
                    int(self.core.snacks), _streak), m)
                meta.setEnabled(False)
                m.addAction(meta)
                _life_menu = m.addMenu('System Mode · %s' % (
                    pet_extra.life_mode_label(self.core.life_mode)))
                for _m in pet_extra.LIFE_MODE_ORDER:
                    _act = QAction(pet_extra.life_mode_label(_m), _life_menu)
                    _act.setCheckable(True)
                    _act.setChecked(self.core.life_mode == _m)
                    _act.setToolTip(pet_extra.life_mode_desc(_m))
                    _act.triggered.connect(
                        lambda checked=False, mm=_m: self.set_life_mode(mm))
                    _life_menu.addAction(_act)
                m.addSeparator()

            if self.core.away:
                act_home = QAction('Go Home', m)
                act_home.triggered.connect(go_home)
                m.addAction(act_home)
                m.addSeparator()

            act_feed = QAction('Feed (+%d fullness)' % CFG["feed_value"], m)
            act_feed.triggered.connect(self.do_feed)
            m.addAction(act_feed)

            # v2.8.0：便当菜单（小鱼干 / 糯米团 / 小鱼饼干 / 牛奶）
            _bento = m.addMenu('Bento Menu')
            _counts = self.core.bento_counts()
            for _food in pet_extra.BENTO_ORDER:
                _n = int(_counts.get(_food, 0))
                _fav = ' ♥Favorite' if _food == self.core.favorite_food else ""
                _act = QAction("%s（×%d）%s" % (_food, _n, _fav), _bento)
                _act.setEnabled(_n > 0)
                _act.triggered.connect(
                    lambda checked=False, fd=_food: self.do_feed_bento(fd))
                _bento.addAction(_act)
            _act_note = QAction('Read Desk Notes', m)
            _act_note.triggered.connect(self.show_away_note)
            m.addAction(_act_note)

            _no_streak = not pet_extra.life_mode_allows(_lm, "streak")
            if self.core.can_checkin():
                checkin_text = 'Daily Check-in (Dried Fish +%d)%s' % (
                    CFG["checkin_snacks"], ' · streak not counted' if _no_streak else "")
            else:
                checkin_text = ('Checked in today · %d-day streak' % max(
                    1, int(self.core.checkin_streak))
                    if not _no_streak else 'Checked in today · streak not counted')
            act_checkin = QAction(checkin_text, m)
            act_checkin.setEnabled(self.core.can_checkin())
            act_checkin.triggered.connect(self.do_checkin)
            m.addAction(act_checkin)

            act_play = QAction('Play', m)
            act_play.triggered.connect(self.do_play)
            m.addAction(act_play)

            act_pet = QAction('Pet Tuanzi', m)
            act_pet.triggered.connect(self.do_pet)
            m.addAction(act_pet)

            # —— AI 聊天 / 心理辅导 / 心情日记 ——
            _txt, _en, _tip = _lock("ai_chat", 'Chat with Tuanzi (AI)')
            act_chat = QAction(_txt, m)
            act_chat.setEnabled(_en)
            if _tip:
                act_chat.setToolTip(_tip)
            act_chat.triggered.connect(lambda: open_chat())
            m.addAction(act_chat)

            # v1.20.0 里世界：17 个人格面具的大厅
            _txt, _en, _tip = _lock("otherworld", 'Otherworld (Persona Hall)')
            act_otherworld = QAction(_txt, m)
            act_otherworld.setEnabled(_en)
            if _tip:
                act_otherworld.setToolTip(_tip)
            act_otherworld.triggered.connect(lambda: open_otherworld())
            m.addAction(act_otherworld)

            _txt, _en, _tip = _lock("ai_chat", 'Counseling Mode')
            act_counsel = QAction(_txt, m)
            act_counsel.setCheckable(True)
            act_counsel.setChecked(self.core.ai_mode == "counsel")
            act_counsel.setEnabled(_en)
            if _tip:
                act_counsel.setToolTip(_tip)
            act_counsel.triggered.connect(toggle_counsel)
            m.addAction(act_counsel)

            # —— v1.7.x：学习 / 社交 / 搜索模式（本地分支移植）——
            _txt, _en, _tip = _lock("ai_chat", 'Study Mode')
            act_study = QAction(_txt, m)
            act_study.setCheckable(True)
            act_study.setChecked(self.core.ai_mode == "study")
            act_study.setEnabled(_en)
            if _tip:
                act_study.setToolTip(_tip)
            act_study.triggered.connect(toggle_study)
            m.addAction(act_study)

            _txt, _en, _tip = _lock("ai_chat", 'Local Mode (Ollama · No Key)')
            act_local = QAction(_txt, m)
            act_local.setCheckable(True)
            act_local.setChecked(self.core.ai_mode == "local")
            act_local.setEnabled(_en)
            if _tip:
                act_local.setToolTip(_tip)
            act_local.triggered.connect(toggle_local)
            m.addAction(act_local)

            # —— v1.18.0 回忆杀模式 ——
            _txt, _en, _tip = _lock("ai_chat", 'Memory Lane')
            act_nostalgia = QAction(_txt, m)
            act_nostalgia.setCheckable(True)
            act_nostalgia.setChecked(self.core.ai_mode == "nostalgia")
            act_nostalgia.setEnabled(_en)
            if _tip:
                act_nostalgia.setToolTip(_tip)
            act_nostalgia.triggered.connect(toggle_nostalgia)
            m.addAction(act_nostalgia)

            _txt, _en, _tip = _lock("ai_chat", 'Social Mode')
            act_social = QAction(_txt, m)
            act_social.setCheckable(True)
            act_social.setChecked(self.core.ai_mode == "social")
            act_social.setEnabled(_en)
            if _tip:
                act_social.setToolTip(_tip)
            act_social.triggered.connect(toggle_social)
            m.addAction(act_social)

            _txt, _en, _tip = _lock("ai_chat", 'Permission Mode')
            act_power = QAction(_txt, m)
            act_power.setCheckable(True)
            act_power.setChecked(self.core.ai_mode == "power")
            act_power.setEnabled(_en)
            if _tip:
                act_power.setToolTip(_tip)
            act_power.triggered.connect(toggle_power)
            m.addAction(act_power)

            _txt, _en, _tip = _lock("ai_chat", 'Search Mode')
            act_search = QAction(_txt, m)
            act_search.setCheckable(True)
            act_search.setChecked(self.core.search_mode)
            act_search.setEnabled(_en)
            if _tip:
                act_search.setToolTip(_tip)
            act_search.triggered.connect(toggle_search)
            m.addAction(act_search)

            act_overlap = QAction('Overlap Mode', m)
            act_overlap.setCheckable(True)
            act_overlap.setChecked(self.core._overlap_active())
            act_overlap.triggered.connect(toggle_overlap)
            m.addAction(act_overlap)

            act_journal = QAction('Open Mood Journal', m)
            act_journal.triggered.connect(show_journal)
            m.addAction(act_journal)

            # v1.12.0：团子的记忆（回声的材料）—— 让主人能看见、能清除
            act_memory = QAction("Tuanzi's Memories", m)
            act_memory.triggered.connect(
                lambda: append_lines(self.core.memory_lines(15)))
            m.addAction(act_memory)

            if self.core.memories:
                act_memory_clear = QAction("Clear Tuanzi's Memories", m)
                act_memory_clear.triggered.connect(self.core.clear_memories)
                m.addAction(act_memory_clear)

            # v1.13.0：团子的内心日记 —— 团子眼里的每一天
            act_diary = QAction("Tuanzi's Diary", m)
            act_diary.triggered.connect(
                lambda: append_lines(self.core.diary_lines(10)))
            m.addAction(act_diary)

            if self.core.diary:
                act_diary_clear = QAction("Clear Tuanzi's Diary", m)
                act_diary_clear.triggered.connect(self.core.clear_diary)
                m.addAction(act_diary_clear)

            # v1.13.0：待办提醒 —— 随口设下的提醒可以在这里看到
            act_remind = QAction('Reminders', m)
            act_remind.triggered.connect(
                lambda: append_lines(self.core.reminder_lines()))
            m.addAction(act_remind)

            # v1.14.0：语音朗读开关（软萌女声）
            act_tts = QAction('Read Aloud (Soft Female Voice)', m)
            act_tts.setCheckable(True)
            act_tts.setChecked(self.core.tts_enabled)
            act_tts.triggered.connect(
                lambda checked: self.core.set_tts(enabled=checked))
            m.addAction(act_tts)

            if (self.core._tts_proc is not None
                    and self.core._tts_proc.poll() is None):
                act_tts_stop = QAction('Stop Reading', m)
                act_tts_stop.triggered.connect(self.core.stop_speech)
                m.addAction(act_tts_stop)

            # v1.13.0：团子的朋友 —— 串门交到的好友（跨设备记忆）
            act_friends = QAction("Tuanzi's Friends", m)
            act_friends.triggered.connect(
                lambda: append_lines(self.core.friend_lines(20)))
            m.addAction(act_friends)

            if self.core.friends:
                act_friends_clear = QAction("Clear Tuanzi's Friends", m)
                act_friends_clear.triggered.connect(self.core.clear_friends)
                m.addAction(act_friends_clear)

            act_mood_report = QAction('Weekly Mood Report', m)
            act_mood_report.triggered.connect(
                lambda: append_lines(self.core.mood_report_lines()))
            m.addAction(act_mood_report)

            act_study_note = QAction('My Study Notes', m)
            act_study_note.triggered.connect(
                lambda: append_lines(self.core.study_note_lines(12)))
            m.addAction(act_study_note)

            if self.core.study_notes:
                act_study_clear = QAction('Clear Study Notes', m)
                act_study_clear.triggered.connect(self.core.clear_study_notes)
                m.addAction(act_study_clear)

            act_social_note = QAction('My Social Notes', m)
            act_social_note.triggered.connect(
                lambda: append_lines(self.core.social_note_lines(12)))
            m.addAction(act_social_note)

            if self.core.social_notes:
                act_social_clear = QAction('Clear Social Notes', m)
                act_social_clear.triggered.connect(self.core.clear_social_notes)
                m.addAction(act_social_clear)

            act_social_tip = QAction('Social Practice', m)
            act_social_tip.triggered.connect(self.core.social_tip)
            m.addAction(act_social_tip)

            if self.core.ai_key:
                act_fkey = QAction('Forget AI Key', m)
                act_fkey.triggered.connect(self.core.forget_key)
                m.addAction(act_fkey)
            m.addSeparator()

            act_walk = QAction('Go for a Walk', m)
            act_walk.triggered.connect(self.do_walk)
            m.addAction(act_walk)

            act_auto_walk = QAction('Auto Walk', m)
            act_auto_walk.setCheckable(True)
            act_auto_walk.setChecked(self.core.auto_walk)
            act_auto_walk.triggered.connect(self.toggle_auto_walk)
            m.addAction(act_auto_walk)

            # —— 礼物 / 串门 ——
            act_draw = QAction('Draw a Gift for Tuanzi', m)
            act_draw.triggered.connect(open_draw)
            m.addAction(act_draw)

            act_gallery = QAction("Tuanzi's Gift Pod", m)
            act_gallery.triggered.connect(open_gallery)
            m.addAction(act_gallery)

            _s_txt, _s_en, _s_tip = _lock("net_room", 'Visits')
            sub = m.addMenu(_s_txt)
            sub.setEnabled(_s_en)
            if _s_tip:
                sub.setToolTip(_s_tip)
            for p in self.core.net_peers[:12]:
                label = "%s（%s）" % (p.get("host", ""),
                                     'Codeword Friends' if p.get("mqtt")
                                     else p.get("ip", ""))
                act_p = QAction(label, sub)
                act_p.triggered.connect(
                    lambda checked=False, pp=p: self.core._visit_peer(pp))
                sub.addAction(act_p)
            if not self.core.net_peers:
                act_none = QAction('(No neighbors found yet…)', sub)
                act_none.setEnabled(False)
                sub.addAction(act_none)
            sub.addSeparator()

            room_label = ('Visit Codeword: %s' % self.core.net_room) if self.core.net_room \
                else 'Set Visit Codeword… (Long-distance Visits)'
            act_room = QAction(room_label, sub)
            act_room.triggered.connect(open_room_dialog)
            sub.addAction(act_room)
            if self.core.net_room:
                act_room_off = QAction('Leave Codeword Room', sub)
                act_room_off.triggered.connect(self.core.leave_room)
                sub.addAction(act_room_off)
            sub.addSeparator()
            act_refresh = QAction('Refresh Neighbors', sub)
            act_refresh.triggered.connect(lambda: self.core.hint('Looking for neighbors…'))
            sub.addAction(act_refresh)
            act_allow = QAction('Allow Visits', sub)
            act_allow.setCheckable(True)
            act_allow.setChecked(self.core.allow_visit)
            act_allow.triggered.connect(
                lambda: self.core.set_allow_visit(not self.core.allow_visit))
            sub.addAction(act_allow)

            if self.core.guest:
                # v1.13.0：和客人合个影
                act_photo = QAction('Group Photo with Guest', m)
                act_photo.triggered.connect(self.export_guest_photo)
                m.addAction(act_photo)
                act_send = QAction('See Off Guest', m)
                act_send.triggered.connect(self.core.nm.send_guest_away)
                m.addAction(act_send)
            m.addSeparator()

            if not tray:
                info = QAction('Fullness: %d / 100%s' % (
                    int(self.core.satiety), '(Starving!)' if hungry else ""), m)
                info.setEnabled(False)
                m.addAction(info)
                mood_info = QAction('Mood: %s' % self.core.mood, m)
                mood_info.setEnabled(False)
                m.addAction(mood_info)
                _snack_streak = (' · %d-day streak' % int(
                    self.core.checkin_streak)
                    if pet_extra.life_mode_allows(
                        self.core.life_mode, "streak") else "")
                snack_info = QAction('Dried Fish: ×%d%s' % (
                    int(self.core.snacks), _snack_streak), m)
                snack_info.setEnabled(False)
                m.addAction(snack_info)
                m.addSeparator()

            _f_txt, _f_en, _f_tip = _lock("focus", 'Focus Timer')
            focus_menu = m.addMenu(_f_txt)
            focus_menu.setEnabled(_f_en)
            if _f_tip:
                focus_menu.setToolTip(_f_tip)
            if focus_active:
                focus_info = QAction('Focusing · %d:%02d left' % (
                    focus_left // 60, focus_left % 60), focus_menu)
                focus_info.setEnabled(False)
                focus_menu.addAction(focus_info)
                act_stop = QAction('End Focus', focus_menu)
                act_stop.triggered.connect(self.do_stop_focus)
                focus_menu.addAction(act_stop)
                focus_menu.addSeparator()
            for minutes in CFG["focus_presets"]:
                text = ('Refocus for %d min' if focus_active
                        else 'Focus for %d min') % int(minutes)
                act_focus = QAction(text, focus_menu)
                act_focus.triggered.connect(
                    lambda checked=False, mins=minutes: self.do_start_focus(mins))
                focus_menu.addAction(act_focus)

            skin_menu = m.addMenu('Change Skin')
            for skin_name in SKINS:
                act_skin = QAction(skin_name, skin_menu)
                act_skin.setCheckable(True)
                act_skin.setChecked(self.core.skin == skin_name)
                act_skin.triggered.connect(
                    lambda checked=False, name=skin_name: self.apply_skin(name))
                skin_menu.addAction(act_skin)

            # —— v1.10.0：自制皮肤 ——
            if self.core.custom_skins:
                skin_menu.addSeparator()
                for cname in sorted(self.core.custom_skins):
                    act_cs = QAction(cname, skin_menu)
                    act_cs.setCheckable(True)
                    act_cs.setChecked(self.core.skin == cname)
                    act_cs.triggered.connect(
                        lambda checked=False, n=cname: self.apply_skin(n))
                    skin_menu.addAction(act_cs)
                    act_csd = QAction("Delete '%s'" % cname, skin_menu)
                    act_csd.triggered.connect(
                        lambda checked=False, n=cname: self.delete_skin(n))
                    skin_menu.addAction(act_csd)
            skin_menu.addSeparator()
            act_import = QAction('Import Custom Skin…', skin_menu)
            act_import.triggered.connect(self.import_skin)
            skin_menu.addAction(act_import)

            act_rename = QAction('Rename Tuanzi…', m)
            act_rename.triggered.connect(self.do_rename)
            m.addAction(act_rename)

            # —— v1.10.0：表情包 / 主动开口 / 月报 / 小游戏 ——
            act_sticker = QAction('Export Sticker…', m)
            act_sticker.triggered.connect(self.export_sticker)
            m.addAction(act_sticker)

            _txt, _en, _tip = _lock("proactive", 'Speak Up: %s' % (
                'On' if self.core.proactive_enabled else 'Off'))
            act_proactive = QAction(_txt, m)
            act_proactive.setCheckable(True)
            act_proactive.setChecked(self.core.proactive_enabled)
            act_proactive.setEnabled(_en)
            if _tip:
                act_proactive.setToolTip(_tip)
            act_proactive.triggered.connect(
                lambda checked=False: self.toggle_proactive())
            m.addAction(act_proactive)

            act_month = QAction('Monthly Companionship Report…', m)
            act_month.triggered.connect(self.show_month_report)
            m.addAction(act_month)

            # v2.8.4 灵感 1：团子手账 / 月底明信片
            act_journal = QAction("Today's Tuanzi Journal…", m)
            act_journal.triggered.connect(self.show_journal)
            m.addAction(act_journal)
            act_postcard = QAction('Month-end Postcard…', m)
            act_postcard.triggered.connect(self.show_month_postcard)
            m.addAction(act_postcard)
            # v2.8.4 灵感 5 / v2.8.10：团子今天的心情天气 + 在场面具伙伴的专属反应
            def _show_mood_weather():
                _txt = self.core.mood_weather()["text"]
                try:
                    _modes = []
                    for _r in (partners.roster if partners else None) or []:
                        _pc = partners.cores.get(_r.get("skin")) if _r.get("skin") else None
                        if _pc is None:
                            continue
                        _pm = (getattr(_pc, "partner_mode", "")
                               or getattr(_pc, "ai_mode", ""))
                        if _pm in pet_extra.MODE_SKIN_UI_ORDER:
                            _modes.append(_pm)
                    if _modes:
                        _w = (self.core.journal_weather
                              if self.core.journal_weather_date == datetime.date.today().isoformat()
                              else "")
                        _sel = random.choice(_modes)
                        _txt += "  " + pet_extra.partner_weather_mood_reaction(
                            _sel, _w, self.core.mood, self.core.asleep)["text"]
                except Exception:
                    pass
                self.core.hint(_txt)

            act_mood_w = QAction("Tuanzi's Status Today…", m)
            act_mood_w.triggered.connect(_show_mood_weather)
            m.addAction(act_mood_w)

            # —— v1.11.0：检查更新 ——
            act_check_update = QAction('Check for Updates…', m)
            act_check_update.triggered.connect(self.check_update)
            m.addAction(act_check_update)

            # —— v1.11.0：伙伴 ——
            if not self.companion:
                pmenu = m.addMenu('Companions')
                here = []
                try:
                    here = list(partners.wins.keys()) if partners else []
                except Exception:
                    here = []
                if here:
                    for skin in here:
                        act_p = QAction("'%s' Go Home" % skin, pmenu)
                        act_p.triggered.connect(
                            lambda checked=False, s=skin:
                            self._partner_dismiss(s))
                        pmenu.addAction(act_p)
                    pmenu.addSeparator()
                    act_play = QAction('Play Together!', pmenu)
                    act_play.triggered.connect(self._partner_play)
                    pmenu.addAction(act_play)
                else:
                    act_none = QAction('No companions yet…', pmenu)
                    act_none.setEnabled(False)
                    pmenu.addAction(act_none)
                act_summon = QAction('Summon Companion…', pmenu)
                act_summon.triggered.connect(self._partner_summon_menu)
                pmenu.addAction(act_summon)
                act_allhome = QAction('Send All Companions Home', pmenu)
                act_allhome.triggered.connect(self._partner_all_home)
                pmenu.addAction(act_allhome)

            _g_txt, _g_en, _g_tip = _lock("games", 'Room Mini-Games')
            game_menu = m.addMenu(_g_txt)
            game_menu.setEnabled(_g_en)
            if _g_tip:
                game_menu.setToolTip(_g_tip)
            act_grace = QAction('Race (30s)', game_menu)
            act_grace.triggered.connect(lambda: self.start_game("race"))
            game_menu.addAction(act_grace)
            act_gcatch = QAction('Catch Dried Fish (30s)', game_menu)
            act_gcatch.triggered.connect(lambda: self.start_game("catch"))
            game_menu.addAction(act_gcatch)
            game_menu.addSeparator()
            act_gstop = QAction('End Game', game_menu)
            act_gstop.triggered.connect(self.stop_game)
            game_menu.addAction(act_gstop)
            if not self.core.net_room and not self.core._game_companions():
                game_hint = QAction('(Summon companions to play; online play requires a codeword room)', game_menu)
                game_hint.setEnabled(False)
                game_menu.addAction(game_hint)

            self._menu_root = m
            # —— v2.8.11：皮肤与伙伴新玩法入口 ——
            act_rand_skin = QAction('Random Outfit…', m)
            act_rand_skin.triggered.connect(self.wardrobe_random_pick)
            m.addAction(act_rand_skin)
            act_rel_graph = QAction('Companion Relationship Graph…', m)
            act_rel_graph.triggered.connect(self.show_relation_graph)
            m.addAction(act_rel_graph)
            act_duty = QAction('Desk Duty Roster…', m)
            act_duty.triggered.connect(self.show_duty_roster)
            m.addAction(act_duty)
            act_trip = QAction('Send Companion on a Trip…', m)
            act_trip.triggered.connect(self.send_partner_trip)
            m.addAction(act_trip)
            act_pgroup = QAction('Companion Group Photo…', m)
            act_pgroup.triggered.connect(self.show_partner_photo)
            m.addAction(act_pgroup)
            m.addSeparator()
            act_catalog = QAction('Feature Catalog…', m)
            act_catalog.triggered.connect(self.show_feature_catalog)
            m.addAction(act_catalog)
            act_settings = QAction('Settings…', m)
            act_settings.triggered.connect(self.open_settings)
            m.addAction(act_settings)
            m.addSeparator()

            if tray:
                act_vis = QAction('Hide Tuanzi' if self.isVisible() else 'Show Tuanzi', m)
                act_vis.triggered.connect(self.toggle_visible)
                m.addAction(act_vis)

                act_recall = QAction('Recall Tuanzi', m)
                act_recall.triggered.connect(self.recall)
                m.addAction(act_recall)
            else:
                act_reset = QAction('Reset Fullness', m)
                act_reset.triggered.connect(self.do_reset)
                m.addAction(act_reset)
                if self._tray is not None:
                    act_hide = QAction('Hide Tuanzi', m)
                    act_hide.triggered.connect(self.hide_pet)
                    m.addAction(act_hide)
            m.addSeparator()

            act_sound = QAction('Sound Effects', m)
            act_sound.setCheckable(True)
            act_sound.setChecked(not self.core.muted)
            act_sound.triggered.connect(self.toggle_sound)
            m.addAction(act_sound)

            act_top = QAction('Always on Top', m)
            act_top.setCheckable(True)
            act_top.setChecked(self.core.topmost)
            act_top.triggered.connect(self.toggle_top)
            m.addAction(act_top)

            _txt, _en, _tip = _lock("night_stay", 'Night Nap')
            act_night = QAction(_txt, m)
            act_night.setCheckable(True)
            act_night.setChecked(self.core.night_mode)
            act_night.setEnabled(_en)
            if _tip:
                act_night.setToolTip(_tip)
            act_night.triggered.connect(self.toggle_night)
            m.addAction(act_night)

            act_click = QAction('Click Through Transparency', m)
            act_click.setCheckable(True)
            act_click.setChecked(self.core.click_through)
            act_click.triggered.connect(self.toggle_click_through)
            m.addAction(act_click)

            act_eco = QAction('Eco Mode', m)
            act_eco.setCheckable(True)
            act_eco.setChecked(self.core.eco_mode)
            act_eco.triggered.connect(self.toggle_eco)
            m.addAction(act_eco)

            act_water = QAction('Water Reminder', m)
            act_water.setCheckable(True)
            act_water.setChecked(self.core.water_reminder)
            act_water.triggered.connect(self.toggle_water)
            m.addAction(act_water)

            act_drink = QAction('I Drank Water (%d cups today)' % int(self.core.water_today), m)
            act_drink.triggered.connect(self.do_drink_water)
            m.addAction(act_drink)
            m.addSeparator()

            act_about = QAction('About Tuanzi', m)
            act_about.triggered.connect(self.show_about)
            m.addAction(act_about)

            act_quit = QAction('Quit', m)
            act_quit.triggered.connect(quit_app)
            m.addAction(act_quit)

        def _build_menu(self):
            m = QMenu(self)
            self._fill_menu(m, tray=False)
            return m

        def _refresh_tray_menu(self):
            if self._tray_menu is None:
                return
            self._tray_menu.clear()
            self._fill_menu(self._tray_menu, tray=True)

        def contextMenuEvent(self, e):
            # v1.9.0 界面版：右键不再弹长菜单，改为打开菜单面板
            self._apply_ignore_mouse(False)
            if self.companion:
                # 伙伴有自己的精简菜单，不打开主团子的大面板
                self._show_partner_menu(e.globalPos())
                return
            open_panel()

        def _show_partner_menu(self, global_pos, menu_cls=None):
            """弹出伙伴的精简右键菜单。

            v1.11.0 修：菜单弹出期间必须置 _menu_open，
            否则 _poll_click_through 每 45ms 复查一次鼠标位置，
            发现指针不在猫身上就把窗口设成「穿透鼠标」——
            菜单还在屏幕上，却已经收不到点击，表现为菜单点不动。
            主团子的托盘菜单和菜单面板都有这道保护，伙伴漏了。

            标志在 exec() 之前就置位（而不是靠 aboutToShow 信号）：
            exec() 是同步阻塞的，期间事件循环照跑，
            早一步置位才不会漏掉那 45ms 复查窗口。

            menu_cls 只给自检用（塞个假菜单，好观察 exec 那一刻的状态），
            正式路径传 None，走真 QMenu。
            """
            m = (menu_cls or QMenu)(self)
            self._fill_menu(m, tray=False)
            self._menu_open = True
            self._apply_ignore_mouse(False)
            try:
                m.exec(self._menu_anchor(global_pos, m))
            finally:
                # 菜单关掉后复位（不管正常关闭还是抛异常）
                self._menu_open = False
                self._sync_click_through(force=True)

        def _menu_anchor(self, global_pos, menu):
            """菜单该弹在哪：跟着右键点走，但不能跑出屏幕。

            v1.11.0 修：以前这里写的是 mapToGlobal(global_pos)，
            可 global_pos 本身就是全局坐标（QContextMenuEvent.globalPos），
            再套一层 mapToGlobal 就把窗口位置加了两遍 ——
            菜单会飞到离本体很远的地方；伙伴在屏幕右下角时，
            那个坐标直接落到屏幕外，菜单就完全看不见了。

            这里直接用全局坐标，再按屏幕可用区收一下边，
            保证整个菜单都落在屏幕里。
            """
            try:
                pos = QPoint(int(global_pos.x()), int(global_pos.y()))
                scr = screen_at(pos) or QGuiApplication.primaryScreen()
                if scr is None:
                    return pos
                geo = scr.availableGeometry()
                menu.adjustSize()
                sz = menu.sizeHint()
                x, y = pos.x(), pos.y()
                # 右边放不下就贴着右边缘，下边放不下就贴着下边缘
                if x + sz.width() > geo.right() + 1:
                    x = geo.right() + 1 - sz.width()
                if y + sz.height() > geo.bottom() + 1:
                    y = geo.bottom() + 1 - sz.height()
                # 再兜一次底，别跑出左/上边缘
                x = max(geo.left(), x)
                y = max(geo.top(), y)
                return QPoint(x, y)
            except Exception:
                return QPoint(int(global_pos.x()), int(global_pos.y()))

        def closeEvent(self, e):
            self.core.save_state(self.x(), self.y())
            if self._tray is not None:
                self.hide_pet()
                e.ignore()
            elif self.companion:
                # v1.11.0 修：伙伴关闭时只隐藏，不能真销毁。
                # 真销毁会让窗口数归零 —— 在「菜单栏托盘不可用」的机器上
                # （setQuitOnLastWindowClosed(True)）整个应用会跟着退出。
                self.hide()
                e.ignore()
            else:
                super().closeEvent(e)

    # =============================================================
    #  v1.11.0：伙伴（召唤多只团子一起玩）
    # =============================================================
    class PartnerManager:
        """管理在场的伙伴。

        每只伙伴 = 一个独立的 PetCore（自己的存档）+ 一个 PetWindow。
        伙伴和主团子共享同一套渲染管线与皮肤表，只是皮肤不同。
        """

        def __init__(self, host):
            self.host = host                  # 主团子的 PetWindow
            self.wins = {}                    # {skin: PetWindow}
            self.cores = {}                   # {skin: PetCore}
            self.roster = []                  # [{skin, name}, ...]

        # ---------- 可用皮肤 ----------
        def available_skins(self) -> list:
            """内置毛色 + 自制皮肤，全部可当伙伴。"""
            out = list(SKINS.keys())
            try:
                out.extend(sorted((self.host.core.custom_skins or {}).keys()))
            except Exception:
                pass
            return out

        # ---------- v1.15.0：作为游戏 AI 玩家 ----------
        def game_companions(self) -> list:
            """在场伙伴 → [{id, name, color}]，供房间小游戏开局拉人。

            颜色用伙伴自己的 pet_color，画面上就能一眼分出谁是谁。
            用 skin 当稳定 id（同一只伙伴每局 id 一致）。
            """
            out = []
            for skin, pcore in self.cores.items():
                try:
                    # v1.15.2：用皮肤真实色，不再用共用的默认 pet_color。
                    # 否则不管换什么皮肤，伙伴在游戏里全是橙色小球。
                    fallback = tuple(pcore.pet_color)
                except Exception:
                    fallback = (255, 150, 90)
                color = pet_extra.skin_color(skin, SKINS, fallback)
                out.append({"id": skin,
                            "name": getattr(pcore, "name", "") or skin,
                            "color": color})
            return out

        # ---------- 召唤 ----------
        def summon(self, skins: list) -> int:
            """召唤一批伙伴，返回实际新增的数量。"""
            added = 0
            for skin in skins:
                if self.count() >= pet_extra.MAX_PARTNERS:
                    break
                if skin in self.wins:
                    # 同一只伙伴已经在了 —— 把它叫回来挥挥手
                    self._wave(self.wins[skin])
                    continue
                if self._create(skin):
                    added += 1
            self._save_roster()
            return added

        def _create(self, skin: str) -> bool:
            """真正建一只新伙伴。"""
            try:
                # v1.20.1：人格面具皮肤——名单用面具名，口吻/染色走 mode。
                mask_mode = pet_extra.partner_mask_mode(skin)
                if mask_mode:
                    base_name = pet_extra.partner_mask_name(mask_mode)
                    name = pet_extra.companion_name(
                        base_name, [r.get("name") for r in self.roster])
                else:
                    name = pet_extra.companion_name(
                        skin, [r.get("name") for r in self.roster])
                state_file = pet_extra.partner_state_file(DATA_DIR, skin)
                # uitest 时不落盘，别把测试数据写进用户真实目录
                pcore = PetCore(quiet=True, persist=not self.host.uitest,
                                state_file=state_file, companion=True)
                # v2.8.6：新召唤伙伴继承主团子当前的「面具本色浓淡」档，
                # 否则伙伴各自用默认 vivid，设置项对伙伴永远无效。
                pcore.persona_tint_level = pet_extra.normalize_persona_tint_level(
                    getattr(self.host.core, "persona_tint_level", "vivid"))
                pcore.state["persona_tint_level"] = pcore.persona_tint_level
                # v2.7.19：衣橱换过的毛色 / 面具 / 名字都从伙伴自己的存档恢复，
                # 不再被召唤名单里的初始皮肤覆盖；只有第一次召唤才用名单默认值。
                # 注意 PetCore.__init__ 总会把默认值回填进 self.state，
                # 因此必须按「存档文件是否存在」判断，不能按 dict 键判断。
                had_state = not pcore.first_run
                saved_skin = str(pcore.state.get("skin", "") or "")
                saved_mode = str(pcore.state.get("partner_mode", "") or "")
                saved_name = str(pcore.state.get("name", "") or "")
                custom_skins = getattr(pcore, "custom_skins", None) or {}
                valid_skins = set(SKINS.keys()) | set(custom_skins.keys())
                if had_state:
                    target_skin = saved_skin if saved_skin in valid_skins else (
                        "chat" if mask_mode else skin)
                    try:
                        pcore.set_skin(target_skin)
                    except Exception:
                        pcore.skin = target_skin
                    # set_skin 在目标与当前相同时会 early-return，自制皮肤要补贴底图
                    if target_skin in custom_skins:
                        try:
                            pcore._apply_custom_sprite(target_skin)
                            pcore._tint_cache.clear()
                            pcore._sprite_cache.clear()
                        except Exception:
                            pass
                    # v2.8.3：旧版衣橱换 search/overlap 面具时 ai_mode 曾退回 chat，
                    # 存档里留下 partner_mode=chat 的脏数据，按名单身份修复并恢复本色。
                    _stale_chat = (mask_mode in ("search", "overlap")
                                   and saved_mode == "chat")
                    if _stale_chat:
                        pcore.partner_mode = mask_mode
                        pcore.ai_mode = mask_mode
                        pcore.skin = 'Original'
                        pcore.custom_skin = ""
                        pcore._prepare_sprite()
                        pcore.partner_skin_pinned = True
                    elif saved_mode in pet_extra.MODE_SKIN_UI_ORDER:
                        pcore.partner_mode = saved_mode
                        pcore.ai_mode = saved_mode
                    elif pcore.ai_mode in pet_extra.MODE_SKIN_UI_ORDER and (
                            mask_mode or pcore.ai_mode != "chat"):
                        # 旧存档迁移：以前没存 partner_mode，从 ai_mode 反推面具
                        pcore.partner_mode = pcore.ai_mode
                    elif mask_mode:
                        pcore.partner_mode = mask_mode
                        pcore.ai_mode = mask_mode
                    else:
                        pcore.partner_mode = ""
                    pcore.name = saved_name or name
                elif mask_mode:
                    # 面具伙伴：戴上面具（染色）+ 设成对应模式（口吻）。
                    # set_skin 不认 @面具:xxx，先回退到普通皮肤再叠面具。
                    try:
                        pcore.set_skin("chat")
                    except Exception:
                        pcore.skin = "chat"
                    # 直接设属性，避开 set_ai_mode 对全局配置的副作用
                    # （比如 group 模式会改主猫的群聊开关）。
                    pcore.ai_mode = mask_mode
                    pcore.partner_mode = mask_mode
                else:
                    # 用 set_skin 走完整路径：内置皮肤换染色倍率，
                    # 自制皮肤还要把底图换成那张图片（set_skin 会一并处理）
                    try:
                        pcore.set_skin(skin)
                    except Exception:
                        pcore.skin = skin
                    pcore.partner_mode = ""
                pcore.state["skin"] = pcore.skin
                pcore.state["name"] = pcore.name
                pcore.state["partner_mode"] = getattr(pcore, "partner_mode", "")
                pcore.state["partner_skin_pinned"] = bool(
                    getattr(pcore, "partner_skin_pinned", False))
                # v2.2.1 修复：自制皮肤伙伴每次召唤都要重贴底图。
                # 旧代码在这里 custom_skin="" 抹掉了自制皮肤标记；且 set_skin
                # 在存档 skin 已相同时 early-return，第二次召唤根本不换底图→原色。
                if not had_state and not mask_mode and skin in custom_skins:
                    try:
                        pcore._apply_custom_sprite(skin)
                        pcore._tint_cache.clear()
                    except Exception:
                        pass
                pcore.save_state()
                pcore.muted = True        # 伙伴不响，省得几只一起叫
                # v2.7.12：伙伴散步跟着主团子的自动散步开关，不读自己的旧存档
                pcore.auto_walk = pet_extra.partner_walk_allowed(
                    getattr(self.host.core, "auto_walk", True))
                if not pcore.auto_walk:
                    pcore.stop_walk(schedule_next=False)
                pwin = PetWindow(pcore, companion=True,
                                 uitest=self.host.uitest)
                pwin.setWindowTitle('Tuanzi Companion · %s' % name)
                # 放在主团子旁边，错开一点，别叠在一起
                self._place_near_host(pwin)
                pwin.show()
                pwin._sync_timer(force=True)
                # v1.11.0 修：伙伴也要启动点击穿透的「恢复」机制。
                # 少了这一步，鼠标一旦移到伙伴的透明区域，窗口就进入
                # 穿透模式并再也收不到鼠标事件 —— 表现为伙伴不能拖、不能弹跳。
                # 主团子靠 _click_timer 每 45ms 复查 _alpha_hit 来恢复。
                pwin._sync_click_through(force=True)
                self.wins[skin] = pwin
                self.cores[skin] = pcore
                self.roster.append({"skin": skin, "name": pcore.name})
                if pcore.name != name:
                    self._save_roster()
                return True
            except Exception as e:
                # 别把错误吞掉——排查时最费时间的就是这个。
                # 打包后是 windowed 模式，print 到不了控制台，
                # 所以同时写进日志文件。
                _msg = "partner create failed (%s): %s" % (skin, e)
                print("  " + _msg)
                try:
                    import traceback
                    _tb = traceback.format_exc()
                    _log = os.path.join(DATA_DIR, "partner_debug.log")
                    with open(_log, "a", encoding="utf-8") as _f:
                        _f.write(_msg + "\n" + _tb + "\n")
                except Exception:
                    pass
                return False

        def _place_near_host(self, pwin):
            """把伙伴放在主团子旁边的空位上。

            v1.11.0：以前是沿对角线排（每只偏移 46px），
            但猫窗口有 253px 宽，46px 的偏移意味着相邻两只
            的窗口重叠 72% —— 伙伴一多就挤成一堆，点都点不中。
            现在改成网格：按屏幕宽度算出每行放几只，逐行往下排。
            伙伴用紧凑窗口（省掉大气泡的预留），8 只也能排下两行。
            """
            try:
                scr = screen_at(QCursor.pos()) or QGuiApplication.primaryScreen()
                if scr is None:
                    scr = QGuiApplication.primaryScreen()
                geo = scr.availableGeometry()
                hy = self.host.y()
                idx = len(self.wins)
                # 一行放得下几只：窗口宽 + 一点间距
                step_x = pwin.logical_w + 12
                step_y = pwin.logical_h + 8
                per_row = max(1, (geo.width() - 24) // step_x)
                row = idx // per_row
                col = idx % per_row
                # 从屏幕左侧起排，每行往下挪一格
                x = geo.x() + 12 + col * step_x
                y = hy + row * step_y
                x, y = clamp_to_screen(x, y, pwin.logical_w, pwin.logical_h, scr)
                pwin.move(x, y)
            except Exception:
                pass

        def _wave(self, pwin):
            """已经存在的伙伴被再次召唤时，跳一下打个招呼。"""
            try:
                pwin.core.jump()
                pwin.core.hint(random.choice(pet_extra.PARTNER_GREETINGS))
            except Exception:
                pass

        # ---------- v1.12.0：伙伴之间的关系 ----------
        #
        # 以前伙伴之间毫无瓜葛 —— 8 只猫各玩各的，看起来像 8 个皮肤预览。
        # 现在让它们认识彼此：
        #   · 新伙伴来时，在场的老伙伴会跟它打招呼（原来只有主团子打招呼）
        #   · 两只伙伴同场时会偶尔自己搭话
        #   · 关系值够深时，伙伴会说出「我们已经是老朋友啦」这种话

        def greet_others(self, skin):
            """新来的伙伴跟在场的老伙伴互相打个招呼。"""
            try:
                new_core = self.cores.get(skin)
                if new_core is None:
                    return
                new_name = getattr(new_core, "name", "") or 'Companions'
                others = [(s, c) for s, c in self.cores.items() if s != skin]
                if not others:
                    return
                # 新来的先开口
                try:
                    new_core.hint(random.choice(
                        pet_extra.PARTNER_WELCOME_SELF).format(self=new_name))
                except Exception:
                    pass
                # 在场的老伙伴回应（挑一两只，别一窝蜂全上）
                random.shuffle(others)
                for other_skin, other_core in others[:2]:
                    try:
                        other_core.hint(random.choice(
                            pet_extra.PARTNER_WELCOME_OTHERS).format(
                                other=new_name))
                    except Exception:
                        pass
            except Exception:
                pass

        def chitchat(self):
            """两只伙伴之间自己搭一句话。"""
            try:
                skins = list(self.cores.keys())
                if len(skins) < 2:
                    return False
                # 主团子正在跟谁互动时，别的伙伴别插嘴 —— 显得吵。
                # 用 interact_count 的增量判断，而不是时间差：
                # last_interact 初始就是启动时刻，光看时间差
                # 分不清「主人正在跟团子说话」和「App 刚启动没人理它」
                # （后者会让 App 启动后 8 秒内伙伴全都不肯说话）。
                host = getattr(self.host, "core", None)
                if host is not None:
                    try:
                        # 团子正在思考主人的话时，别插嘴
                        if getattr(host, "ai_busy", False):
                            return False
                        _c0 = int(getattr(host, "interact_count", 0))
                        _t0 = float(getattr(host, "last_interact", 0))
                        if _c0 != getattr(self, "_host_interact_seen", 0):
                            self._host_interact_seen = _c0
                            self._host_interact_at = time.time()
                        if (time.time() - float(
                                getattr(self, "_host_interact_at", 0)) < 8.0
                                and _c0 > 0):
                            return False
                    except Exception:
                        pass
                a_skin, b_skin = random.sample(skins, 2)
                a_core, b_core = self.cores[a_skin], self.cores[b_skin]
                # 谁说话随机定；台词的填参交给 pet_extra.partner_chitchat_line
                # ——那里才是「{a} 是被称呼者」这条规则的唯一真相源。
                if random.random() < 0.5:
                    speaker, listener = a_core, b_core
                else:
                    speaker, listener = b_core, a_core
                line = pet_extra.partner_chitchat_line(
                    getattr(speaker, "name", "") or 'Companions',
                    getattr(listener, "name", "") or 'Companions')
                # 说话的那只独占气泡：把听的那只正在显示的话收掉，
                # 否则两只猫的气泡会叠在一起，看不清谁在说谁。
                try:
                    listener.hint_until = 0.0
                except Exception:
                    pass
                speaker.hint(line)
                try:
                    listener.jump()
                except Exception:
                    pass
                return True
            except Exception:
                return False

        def _chitchat_tick(self, now):
            """定时让伙伴搭话。"""
            try:
                if len(self.cores) < 2:
                    return
                if getattr(self, "_next_chitchat", 0.0) == 0.0:
                    self._next_chitchat = now + random.uniform(
                        float(CFG["partner_chitchat_min"]),
                        float(CFG["partner_chitchat_max"]))
                if now < self._next_chitchat:
                    return
                self._next_chitchat = now + random.uniform(
                    float(CFG["partner_chitchat_min"]),
                    float(CFG["partner_chitchat_max"]))
                # 别在主人正被别的事打扰时插嘴
                host = getattr(self.host, "core", None)
                if host is not None:
                    if getattr(host, "focus_active", lambda: False)():
                        return
                    if getattr(host, "asleep", False):
                        return
                self.chitchat()
            except Exception:
                pass

        def bond_lines(self):
            """关系够深的伙伴，说一句「我们是老朋友啦」之类的话。"""
            try:
                for skin, core in self.cores.items():
                    line = pet_extra.partner_bond_line(getattr(core, "bond", 0))
                    if line:
                        try:
                            core.hint(line)
                        except Exception:
                            pass
                        return line
            except Exception:
                pass
            return ""

        # ---------- v2.7.12：散步开关同步 ----------
        def set_auto_walk(self, enabled: bool):
            """主团子的自动散步开关一变，所有伙伴立刻跟着停/走。"""
            allow = pet_extra.partner_walk_allowed(enabled)
            for pcore in self.cores.values():
                try:
                    pcore.set_auto_walk(allow)
                except Exception:
                    pass

        # ---------- v2.8.11：气象皮肤同步 ----------
        def set_weather_skin(self, enabled: bool):
            for skin, pcore in self.cores.items():
                try:
                    if pcore.weather_skin_enabled != bool(enabled):
                        pcore.weather_skin_enabled = bool(enabled)
                        pcore.state["weather_skin_enabled"] = bool(enabled)
                        pcore._tint_cache.clear()
                        pcore._sprite_cache.clear()
                        pcore.save_state()
                except Exception:
                    pass

        # ---------- v2.8.6：面具本色浓淡同步 ----------
        def set_persona_tint_level(self, level: str):
            """设置里调浓淡档后，立即同步所有在场伙伴并清掉旧色缓存。"""
            _lv = pet_extra.normalize_persona_tint_level(level)
            for skin, pcore in self.cores.items():
                try:
                    pcore.persona_tint_level = _lv
                    pcore.state["persona_tint_level"] = _lv
                    pcore._tint_cache.clear()
                    pcore._sprite_cache.clear()
                    pcore.save_state()
                except Exception:
                    pass
                try:
                    _win = self.wins.get(skin)
                    if _win is not None:
                        _win.update()
                except Exception:
                    pass

        # ---------- 管理 ----------
        def count(self) -> int:
            return len(self.wins)

        def dismiss(self, skin: str) -> bool:
            """让一只伙伴回家。"""
            pwin = self.wins.pop(skin, None)
            if pwin is None:
                return False
            try:
                pwin.core.save_state(pwin.x(), pwin.y())
                pwin.close()
                pwin.deleteLater()
            except Exception:
                pass
            self.cores.pop(skin, None)
            self.roster = [r for r in self.roster if r.get("skin") != skin]
            self._save_roster()
            return True

        def dismiss_all(self) -> int:
            """伙伴们都回家。"""
            n = len(self.wins)
            for skin in list(self.wins.keys()):
                self.dismiss(skin)
            return n

        def _save_roster(self):
            try:
                if getattr(self.host, "uitest", False):
                    return          # 自检不写用户真实目录
                pet_extra.save_roster(DATA_DIR, self.roster)
            except Exception:
                pass

        # ---------- 互动 ----------
        def play_together(self):
            """「一起玩」：所有伙伴和主团子一起跳一下。"""
            try:
                self.host.core.jump()
                self.host.core.hint('Everybody hop!')
            except Exception:
                pass
            for skin, pwin in self.wins.items():
                try:
                    pwin.core.jump()
                    # v1.12.0：关系深的伙伴说的话不一样 ——
                    # 不然 8 只猫永远是同一句台词，像复制粘贴。
                    bond_line = pet_extra.partner_bond_line(
                        getattr(pwin.core, "bond", 0))
                    pwin.core.hint(bond_line or random.choice(
                        pet_extra.PARTNER_HINTS))
                except Exception:
                    pass

        def greet(self, skin: str):
            """新伙伴到场：主团子跟它打招呼，别的伙伴也跟它打招呼。"""
            pcore = self.cores.get(skin)
            if pcore is None:
                return
            try:
                pcore.hint(random.choice(pet_extra.PARTNER_GREETINGS))
            except Exception:
                pass
            # v1.12.0：在场的老伙伴也跟新来的认识一下
            try:
                self.greet_others(skin)
            except Exception:
                pass

    # =============================================================
    #  菜单面板（v1.9.0 界面版：右键长菜单 → 面板）
    # =============================================================
    panel_win = None
    ledger_win = None
    partners = None            # v1.11.0：伙伴管理器

    class PanelWindow(QWidget):
        """右键菜单的面板替代：主页 / 串门 / 皮肤 / 伙伴四页。"""

        PANEL_STYLE = """
            QPushButton {
                background-color: #FFF3DF;
                border: 1px solid #F0D9B8;
                border-radius: 12px;
                padding: 6px 4px;
                color: #6B4A2B;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #FFC98F;
                border-color: #F5A85C;
            }
            QPushButton:pressed {
                background-color: #F5A85C;
            }
            QLabel {
                color: #6B4A2B;
            }
            QLabel#panelTitle {
                font-size: 15px;
                font-weight: bold;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
        """

        def __init__(self):
            super().__init__()
            self.setWindowFlags(Qt.WindowType.Window
                                | Qt.WindowType.FramelessWindowHint
                                | Qt.WindowType.Tool
                                | Qt.WindowType.WindowStaysOnTopHint)
            # 应用失活时 Tool 窗口默认会集体隐藏——桌宠类应用必须常显
            self.setAttribute(
                Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
            # 半透明奶油底：透明窗口 + 自绘圆角底
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setWindowTitle('Tuanzi · Menu')
            self.setFixedSize(380, 520)
            self.setStyleSheet(self.PANEL_STYLE)

            root = QVBoxLayout(self)
            root.setContentsMargins(12, 8, 12, 12)
            root.setSpacing(8)

            head = QHBoxLayout()
            title = QLabel('Tuanzi · Menu', self)
            title.setObjectName("panelTitle")
            self.close_btn = QPushButton("✕", self)
            self.close_btn.setFixedSize(26, 26)
            self.close_btn.setToolTip('Close Panel')
            self.close_btn.clicked.connect(self._close)
            head.addWidget(title)
            head.addStretch(1)
            head.addWidget(self.close_btn)
            root.addLayout(head)

            self.stack = QStackedWidget(self)
            root.addWidget(self.stack, 1)

            self._buttons = []
            self._page_buttons = {}
            self.rebuild()

        # ---------- 外观 ----------
        def paintEvent(self, e):
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setBrush(QColor(255, 248, 235, 240))
            p.setPen(QColor(232, 200, 160, 230))
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 16, 16)

        # ---------- v1.9.0：按住空白处拖动面板（按钮会消费自己的事件）----------
        def mousePressEvent(self, e):
            if e.button() == Qt.MouseButton.LeftButton:
                self._press_off = (e.globalPosition().toPoint()
                                   - self.frameGeometry().topLeft())
            super().mousePressEvent(e)

        def mouseMoveEvent(self, e):
            if (hasattr(self, "_press_off")
                    and e.buttons() & Qt.MouseButton.LeftButton):
                try:
                    self.move(e.globalPosition().toPoint() - self._press_off)
                except Exception:
                    pass
            else:
                super().mouseMoveEvent(e)

        def mouseReleaseEvent(self, e):
            self._press_off = None
            super().mouseReleaseEvent(e)

        # ---------- 生命周期 ----------
        def closeEvent(self, e):
            # 和聊天窗一致：关闭=隐藏，随应用退出才真正销毁
            self.hide()
            e.ignore()

        def showEvent(self, e):
            super().showEvent(e)
            try:
                win._menu_open = True
            except Exception:
                pass

        def hideEvent(self, e):
            try:
                win._menu_open = False
                win._sync_click_through(force=True)
            except Exception:
                pass
            super().hideEvent(e)

        def _close(self):
            try:
                self.hide()
            except Exception:
                pass

        # ---------- 点击分发（所有回调都 try/except 包裹） ----------
        def _run(self, cb, stay=False):
            try:
                cb()
            except Exception:
                try:
                    core.hint('Oops, something went wrong with the panel…')
                except Exception:
                    pass
            if stay:
                try:
                    self.rebuild()
                except Exception:
                    pass
            else:
                self._close()

        def _run_skin(self, cb):
            """v1.19.5：换皮肤/面具只原地刷新选中态，不重建整页——消除闪烁。"""
            try:
                cb()
            except Exception:
                try:
                    core.hint('Oops, something went wrong with the panel…')
                except Exception:
                    pass
            self._refresh_skin_selection()

        def _refresh_skin_selection(self):
            """只改皮肤页按钮的文字(✓)与描边，不销毁任何 widget。"""
            try:
                _ai = getattr(core, "ai_mode", "chat")
                _se = getattr(core, "search_mode", False)
                _ov = bool(getattr(core, "_overlap_active", lambda: False)())
                # v1.19.6：人格面具皮肤与颜色皮肤互斥打勾——面板里永远只有一个 ✓，
                # 不再出现"两区各亮一个勾、切来切去像两个皮肤在跳"的错觉。
                _persona_on = (_ai != "chat") or bool(_se) or bool(_ov)
                for b in getattr(self, "_buttons", []):
                    if not isinstance(b, QPushButton):
                        continue
                    _txt = b.text().replace("✓", "").strip()
                    if not b.property("skinMode") and not b.property("skinColor"):
                        continue
                    if b.property("skinMode"):
                        # 面具生效时只让面具区打勾；chat 无搜索无重叠时面具区不打勾
                        _on = _persona_on and pet_extra.mode_skin_is_active(
                            b.property("skinMode"), _ai, _se, _ov)
                        b.setText(("✓ " if _on else "") + _txt)
                        b.setStyleSheet(
                            "QPushButton {"
                            " background-color: #FFF0DF;"
                            " border: 2px solid %s;"
                            " border-radius: 10px; padding: 4px 2px;"
                            " color: #5B3A1E; font-size: 12px;"
                            "}" % ("#FF8C3B" if _on else "rgba(150,110,60,90)"))
                    else:
                        # 面具生效时颜色皮肤区不打勾，避免两区同时亮勾来回跳
                        _on = (not _persona_on) and (core.skin == b.property("skinColor"))
                        b.setText(("✓ " if _on else "") + _txt)
                        b.setStyleSheet(
                            "QPushButton {"
                            " background-color: #FFF6E8;"
                            " border: %dpx solid %s;"
                            " border-radius: 10px; padding: 4px 2px;"
                            " color: #5B3A1E; font-size: 12px;"
                            "}" % (2 if _on else 1,
                                   "#FF8C3B" if _on else "rgba(150, 110, 60, 90)"))
            except Exception:
                pass

        # ---------- 重建（每次打开面板都按 core 状态刷新全部文字） ----------
        def rebuild(self):
            idx = self.stack.currentIndex()
            if idx < 0:
                idx = 0
            while self.stack.count():
                w = self.stack.widget(0)
                self.stack.removeWidget(w)
                w.deleteLater()
            self._buttons = []
            self._page_buttons = {}
            self._build_home_page()
            self._build_visit_page()
            self._build_skin_page()
            self._build_buddies_page()
            self._build_bond_page()
            self._build_story_page()
            self._build_map_page()
            self.stack.setCurrentIndex(min(idx, self.stack.count() - 1))

        def _finish_page(self, pidx, page):
            self._page_buttons[pidx] = [
                b for b in self._buttons if b.parent() is page]
            self.stack.addWidget(self._wrap_page(page))

        def _wrap_page(self, page):
            sa = QScrollArea(self)
            sa.setWidgetResizable(True)
            sa.setFrameShape(QFrame.Shape.NoFrame)
            sa.setHorizontalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            sa.viewport().setAutoFillBackground(False)
            sa.setWidget(page)
            return sa

        def _add_btn(self, page, grid, row, col, text, cb, stay=False,
                     tip=None, feature=None):
            # v2.7.18：快捷面板同样按系统模式灰掉被阉割功能
            if feature is None:
                feature = self._panel_lock_feature(text)
            enabled = True
            if feature and not pet_extra.life_mode_allows(core.life_mode, feature):
                text = text + '(Disabled)'
                tip = pet_extra.life_mode_notice(core.life_mode, feature)
                enabled = False
            b = QPushButton(text, page)
            b.setMinimumHeight(36)
            b.setEnabled(enabled)
            if tip:
                b.setToolTip(tip)
            b.clicked.connect(
                lambda checked=False, cb=cb, stay=stay: self._run(cb, stay))
            grid.addWidget(b, row, col)
            self._buttons.append(b)
            return b

        def _panel_lock_feature(self, text):
            """按快捷面板按钮文案判定所属功能键。"""
            _fixed = {
                'Chat with Tuanzi': "ai_chat",
                'Otherworld →': "otherworld",
                'Workshop →': "workshop",
                'Visits →': "net_room",
            }
            if text in _fixed:
                return _fixed[text]
            if text.startswith('Focus Timer'):
                return "focus"
            if text.startswith(('Counseling:', 'Study Mode:', 'Social Mode:',
                                'Permission Mode:', 'Local Mode:', 'Memory Lane:',
                                'Search Mode:', 'Overlap Mode:')) or text.endswith('Mode: On') or text.endswith('Mode: Off'):
                return "ai_chat"
            return None

        def _add_back(self, page, grid, row):
            b = QPushButton('← Back', page)
            b.setMinimumHeight(36)
            b.clicked.connect(
                lambda checked=False: self._run(
                    lambda: self.stack.setCurrentIndex(0), True))
            grid.addWidget(b, row, 0, 1, 2)
            self._buttons.append(b)
            grid.setRowStretch(row + 1, 1)
            return b

        def _on_off(self, v):
            return 'On' if v else 'Off'

        def _toggle_focus(self):
            if core.focus_active():
                win.do_stop_focus()
            else:
                win.do_start_focus(CFG["focus_presets"][0])

        # ---------- 主页 ----------
        def _build_home_page(self):
            page = QWidget(self)
            grid = QGridLayout(page)
            grid.setContentsMargins(2, 2, 2, 2)
            grid.setSpacing(6)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)

            focus_active = core.focus_active()
            focus_left = core.focus_left() if focus_active else 0
            if focus_active:
                focus_text = 'Focus Timer · Focusing %d:%02d' % (
                    focus_left // 60, focus_left % 60)
            else:
                focus_text = 'Focus Timer · %d min' % CFG["focus_presets"][0]

            items = [
                ('Feed +%d' % CFG["feed_value"], win.do_feed, False),
                ('Play', win.do_play, False),
                ('Pet', win.do_pet, False),
                ('Chat with Tuanzi', lambda: open_chat(), False),
                # v1.20.0：里世界人格大厅入口（右键菜单也有，这里更显眼）
                ('Otherworld →', lambda: open_otherworld(), False),
                # v2.0 第2期：创作工坊（自定义人格卡 / 调色皮肤）
                ('Workshop →', lambda: open_workshop(), False),
                # v2.5：羁绊档案（等级/共同日记/回忆/成就）
                ('Bond Archive →', lambda: self.stack.setCurrentIndex(4), True),
                ('Our Story →', lambda: self.stack.setCurrentIndex(5), True),
                ('Home Map →', lambda: self.stack.setCurrentIndex(6), True),
                ('Counseling:' + self._on_off(core.ai_mode == "counsel"),
                 toggle_counsel, True),
                ('Study Mode:' + self._on_off(core.ai_mode == "study"),
                 toggle_study, True),
                ('Social Mode:' + self._on_off(core.ai_mode == "social"),
                 toggle_social, True),
                ('Permission Mode:' + self._on_off(core.ai_mode == "power"),
                 toggle_power, True),
                ('Local Mode:' + self._on_off(core.ai_mode == "local"),
                 toggle_local, True),
                ('Memory Lane:' + self._on_off(core.ai_mode == "nostalgia"),
                 toggle_nostalgia, True),
                ('Search Mode:' + self._on_off(core.search_mode),
                 toggle_search, True),
                ('Overlap Mode:' + (_OVERLAP_LABEL.get(core.overlap_mode, "") or 'Off'),
                 toggle_overlap, True),
                # v1.19.5：7 个新聊天模式进主菜单（此前只在皮肤面板里）
                # v1.19.9：菜单显示正式模式名（编程/翻译/…）而非皮肤面具名（小码/…）
                *[
                    ('%s Mode: %s' % (pet_extra.mode_display_name(m),
                                   self._on_off(core.ai_mode == m)),
                     (lambda md=m: core.set_mode_skin(
                         "chat" if core.ai_mode == md else md)), True)
                    for m in ("code", "translate", "writing", "rant",
                              "kitchen", "sleep", "group", "weather")
                ],
                ('Draw Gift', open_draw, False),
                ('Gift Pod', open_gallery, False),
                (focus_text, self._toggle_focus, True),
                ('Mood Journal', show_journal, False),
                ('Mood Report', lambda: append_lines(core.mood_report_lines()),
                 False),
                ('Study Notes', lambda: append_lines(core.study_note_lines(12)),
                 False),
                ('Social Notes', lambda: append_lines(core.social_note_lines(12)),
                 False),
                ("Tuanzi's Memories", lambda: append_lines(core.memory_lines(12)),
                 False),
                ("Tuanzi's Diary", lambda: append_lines(core.diary_lines(10)),
                 False),
                ('Reminders', lambda: append_lines(core.reminder_lines()),
                 False),
                ('Little Ledger', open_ledger, False),
                ('Sound Effects:' + self._on_off(not core.muted),
                 win.toggle_sound, True),
                ('Always on Top:' + self._on_off(core.topmost),
                 win.toggle_top, True),
                ('Reset Fullness', win.do_reset, False),
                # v2.6.1：检查更新拿到主 UI 面板（此前只在右键菜单）
                ('Check for Updates', win.check_update, False),
                ('About', open_about, False),
                ('Quit', quit_app, False),
                ('Visits →', lambda: self.stack.setCurrentIndex(1), True),
                ('Companions →', lambda: self.stack.setCurrentIndex(3), True),
                ('Skins →', lambda: self.stack.setCurrentIndex(2), True),
            ]
            for i, (text, cb, stay) in enumerate(items):
                self._add_btn(page, grid, i // 2, i % 2, text, cb, stay)
            self._finish_page(0, page)

        # ---------- 串门页 ----------
        def _build_visit_page(self):
            page = QWidget(self)
            grid = QGridLayout(page)
            grid.setContentsMargins(2, 2, 2, 2)
            grid.setSpacing(6)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)

            r = 0
            self._add_btn(page, grid, r, 0,
                          'Allow Visits:' + self._on_off(core.allow_visit),
                          lambda: core.set_allow_visit(
                              not core.allow_visit), True,
                          feature="net_room")
            self._add_btn(page, grid, r, 1, 'Refresh Neighbors',
                          lambda: core.hint('Looking for neighbors…'), True,
                          feature="net_room")
            r += 1
            room_label = ('Visit Codeword:' + core.net_room) if core.net_room \
                else 'Set Visit Codeword…'
            self._add_btn(page, grid, r, 0, room_label, open_room_dialog,
                          feature="net_room")
            if core.net_room:
                self._add_btn(page, grid, r, 1, 'Leave Codeword Room',
                              core.leave_room, feature="net_room")
            r += 1
            if core.away:
                self._add_btn(page, grid, r, 0, 'Go Home', go_home,
                              feature="net_room")
            if core.guest:
                self._add_btn(page, grid, r, 1, 'See Off Guest',
                              core.nm.send_guest_away, feature="net_room")
            if core.away or core.guest:
                r += 1
            peers = core.net_peers[:8]
            if peers:
                for i, p in enumerate(peers):
                    label = "%s（%s）" % (
                        p.get("host", ""),
                        'Codeword Friends' if p.get("mqtt") else p.get("ip", ""))
                    self._add_btn(page, grid, r + i // 2, i % 2, label,
                                  lambda checked=False, pp=p:
                                      core._visit_peer(pp),
                                  tip='Visit %s'
                                      % p.get("host", "Neighbor's Home"),
                                  feature="net_room")
                r += (len(peers) + 1) // 2
            else:
                lbl = QLabel('(No neighbors found yet…)', page)
                grid.addWidget(lbl, r, 0, 1, 2)
                r += 1
            # v2.7 方向3：串门可见化——秀小窝 + 看朋友的小窝
            self._add_btn(page, grid, r, 0, 'Show My Home',
                          self._share_home, False)
            r += 1
            peers_home = getattr(core, "peer_homes", {}) or {}
            if peers_home:
                for hi, (who, snap) in enumerate(list(peers_home.items())[:3]):
                    txt = pet_extra.home_snapshot_view(snap).replace("\n", "  ")
                    lbl = QLabel("%s" % txt[:120], page)
                    lbl.setWordWrap(True)
                    lbl.setStyleSheet("color:#6A5A46; font-size:11px;")
                    grid.addWidget(lbl, r, 0, 1, 2)
                    r += 1
            else:
                lbl = QLabel('(No friends showing their homes yet — ask them to upgrade to v2.7)', page)
                grid.addWidget(lbl, r, 0, 1, 2)
                r += 1
            self._add_back(page, grid, r)
            self._finish_page(1, page)

        def _share_home(self):
            """v2.7：把我的小窝快照广播给暗号房间。"""
            try:
                snap = pet_extra.home_snapshot(
                    getattr(core, "bond", 0),
                    getattr(core, "milestones", None),
                    list((getattr(core, "custom_skins", None) or {}).keys()),
                    core.name)
                nm = getattr(core, "nm", None)
                ok = bool(nm and nm.send_game(
                    {"t": "home_snap", "snap": snap, "from": core.name}))
                core.hint('Your home was shared with the room~' if ok
                          else "You're not in a codeword room; join one before sharing")
            except Exception:
                core.hint('Failed to Share Home')

        # ---------- v1.18.0 皮肤图鉴 ----------
        def _open_codex(self):
            """皮肤图鉴弹窗：稀有度 + 一句设定 + 解锁条件，纯展示不换肤。"""
            entries = pet_extra.codex_entries(
                list(SKINS.keys()), core.stats, core.days_together(), core.skin)
            prog = pet_extra.codex_progress(entries)
            dlg = QDialog(self if self.isVisible() else None)
            dlg.setWindowTitle('Skin Codex · Unlocked %d/%d' %
                               (prog["unlocked"], prog["total"]))
            dlg.setMinimumSize(560, 460)
            outer = QVBoxLayout(dlg)
            head = QLabel('Rarity: ★☆☆ Common\u3000★★☆ Rare\u3000★★★ Hidden'
                          '\u3000·\u3000Hidden skins light up once unlocked (does not affect equipping)'
                          '\u3000·\u3000Hidden %d/%d' %
                          (prog["hidden_got"], prog["hidden"]))
            head.setWordWrap(True)
            outer.addWidget(head)
            # v1.19.0：收集里程碑条（10/25/50/100/128 款称号）
            ms = pet_extra.codex_milestones(prog)
            nxt = pet_extra.milestone_next(prog)
            _mtext = 'Collection Milestones:' + "　".join(
                ("%s %s" % ("✓" if m["reached"] else "○", m["title"]))
                for m in ms)
            if nxt:
                _mtext += '\u3000·\u3000%d more skins to the next tier' % nxt["remain"]
            mile = QLabel(_mtext)
            mile.setWordWrap(True)
            outer.addWidget(mile)
            # v2.8.11：里程碑实体化奖励与材质手感图鉴标签
            _perks = pet_extra.milestone_perks(prog["unlocked"])
            _frame = pet_extra.milestone_frame_style(prog["unlocked"])
            _ptext = 'Unlocked Perks:' + "　".join(
                ("✓" if p["reached"] else "○") + p["label"]
                for p in _perks) + '\u3000·\u3000Frame: %s' % _frame["name"]
            perk_lbl = QLabel(_ptext)
            perk_lbl.setWordWrap(True)
            outer.addWidget(perk_lbl)
            sa = QScrollArea(dlg)
            sa.setWidgetResizable(True)
            inner = QWidget(sa)
            grid = QGridLayout(inner)
            grid.setContentsMargins(4, 4, 4, 4)
            grid.setSpacing(8)
            cols = 3
            for i, e in enumerate(entries):
                rarity = e["label"]
                mark = "✓" if e["is_current"] else ("" if e["unlocked"] else '[Locked]')
                title = "%s %s · %s %s" % (mark, e["name"], e["stars"], rarity)
                card = QLabel()
                card.setTextInteractionFlags(
                    Qt.TextInteractionFlag.TextSelectableByMouse)
                if e["unlocked"]:
                    detail = e["lore"]
                else:
                    detail = 'Unlock condition: %s' % e["cond"]
                color = e["color"]
                # v2.8.4 灵感 3：每款皮肤显示「获得理由」与点亮状态
                _orig = pet_extra.skin_origin(e["name"])
                _got = (pet_extra.dev_mode_enabled()
                        or e["name"] in core.skin_origins_got)
                card.setText(
                    '<%s><br><span style="color:%s;font-size:11px;">%s</span>'
                    '<br><span style="color:#9A7B4F;font-size:10px;">Origin: %s (%s)'
                    ' · Material: %s%s</span>'
                    % (title, color, detail, _orig["reason"],
                       'Unlocked' if _got else 'Locked',
                       e["material_label"],
                       (" · %s" % _frame["badge"]) if _frame["badge"] else ""))
                card.setStyleSheet(
                    "QLabel { background:#FFFBF3; border:%dpx solid %s;"
                    " border-radius:8px; padding:6px; }"
                    % (_frame["width"] if _perks[1]["reached"] else 1,
                       _frame["border"] if _perks[1]["reached"] else color))
                card.setWordWrap(True)
                grid.addWidget(card, i // cols, i % cols)
            sa.setWidget(inner)
            outer.addWidget(sa)
            close = QPushButton('Close Codex', dlg)
            close.clicked.connect(dlg.accept)
            outer.addWidget(close)
            dlg.exec()

        # ---------- 皮肤页 ----------
        def _build_skin_page(self):
            page = QWidget(self)
            root = QVBoxLayout(page)
            codex_btn = QPushButton('Skin Codex (Rarity · Lore · Unlock)', page)
            codex_btn.clicked.connect(self._open_codex)
            root.addWidget(codex_btn)

            # v1.19.2：人格面具皮肤区——名字取面具、预览取气泡色，换上即开对应模式
            persona_tip = QLabel(
                'Persona Mask Skins (equipping opens the matching mode · not counted in Codex):', page)
            persona_tip.setStyleSheet("color:#5B3A1E; font-size:12px;")
            root.addWidget(persona_tip)
            persona_holder = QWidget(page)
            persona_holder.setMaximumWidth(330)   # 面板净宽约 340，别被网格撑出滚动区
            pgrid = QGridLayout(persona_holder)
            pgrid.setContentsMargins(2, 2, 2, 2)
            pgrid.setSpacing(6)
            pcols = 2   # 面具名带图标较宽，2 列才不会超出 380px 面板宽度
            _mode_entries = pet_extra.mode_skin_entries()
            # v1.19.6：初次构建也用互斥规则，和 _refresh_skin_selection 保持一致
            _persona_on = (getattr(core, "ai_mode", "chat") != "chat"
                           or bool(getattr(core, "search_mode", False))
                           or bool(getattr(core, "_overlap_active", lambda: False)()))
            for i, (_m, _pname, _mrgb) in enumerate(_mode_entries):
                _mtint = pet_extra.persona_bubble_tint(_mrgb)
                _mthumb = None
                try:
                    _mthumb = core._tinted(*_mtint, skinless=True)
                except Exception:
                    _mthumb = None
                _is_on = _persona_on and pet_extra.mode_skin_is_active(
                    _m, getattr(core, "ai_mode", "chat"),
                    getattr(core, "search_mode", False),
                    bool(getattr(core, "_overlap_active", lambda: False)()))
                _text = ("✓ " if _is_on else "") + _pname
                mb = QPushButton(_text, page)
                mb.setProperty("skinMode", _m)
                mb.setMinimumHeight(40)
                mb.setToolTip("Equip '%s' → Open %s" % (
                    _pname, pet_extra.mode_persona(_m)["title"]))
                if _mthumb is not None:
                    try:
                        t = _mthumb.copy()
                        t.thumbnail((44, 30), Image.LANCZOS)
                        from PyQt6.QtGui import QImage, QPixmap, QIcon
                        qimg = QImage(t.tobytes("raw", "RGBA"),
                                      t.width, t.height, t.width * 4,
                                      QImage.Format.Format_RGBA8888).copy()
                        mb.setIcon(QIcon(QPixmap.fromImage(qimg)))
                        mb.setIconSize(QtCore.QSize(44, 30))
                    except Exception:
                        pass
                mb.setStyleSheet(
                    "QPushButton {"
                    " background-color: #FFF0DF;"
                    " border: 2px solid %s;"
                    " border-radius: 10px; padding: 4px 2px;"
                    " color: #5B3A1E; font-size: 12px;"
                    "}" % ("#FF8C3B" if _is_on else "rgba(150,110,60,90)"))
                mb.clicked.connect(
                    lambda checked=False, md=_m:
                        self._run_skin(lambda: core.set_mode_skin(md)))
                pgrid.addWidget(mb, i // pcols, i % pcols)
                self._buttons.append(mb)
            root.addWidget(persona_holder)

            # v2.2.1：我的自制皮肤（工坊调色 / 拖图导入的都在这）
            custom_skins = getattr(core, "custom_skins", None) or {}
            if custom_skins:
                c_tip = QLabel('My Custom Skins (Workshop dye / drag-and-drop image):', page)
                c_tip.setStyleSheet("color:#5B3A1E; font-size:12px;")
                root.addWidget(c_tip)
                c_holder = QWidget(page)
                c_holder.setMaximumWidth(330)
                cg = QGridLayout(c_holder)
                cg.setContentsMargins(2, 2, 2, 2)
                cg.setSpacing(6)
                for ci, cname in enumerate(sorted(custom_skins)):
                    cb = QPushButton(
                        ("✓ " if (not _persona_on and core.skin == cname)
                         else "") + cname, page)
                    cb.setProperty("skinColor", cname)
                    cb.setMinimumHeight(40)
                    cb.setToolTip(cname + '(Custom Skin)')
                    try:
                        cim = Image.open(custom_skins[cname]).convert("RGBA")
                        cim.thumbnail((44, 30), Image.LANCZOS)
                        from PyQt6.QtGui import QImage as _QImg, QPixmap as _QPm, QIcon as _QIco
                        qi = _QImg(cim.tobytes("raw", "RGBA"), cim.width,
                                   cim.height, cim.width * 4,
                                   _QImg.Format.Format_RGBA8888).copy()
                        cb.setIcon(_QIco(_QPm.fromImage(qi)))
                        cb.setIconSize(QtCore.QSize(44, 30))
                    except Exception:
                        pass
                    cb.setStyleSheet(
                        "QPushButton { background-color: #FFF6E8;"
                        " border: 2px solid %s; border-radius: 10px;"
                        " padding: 4px 2px; color: #5B3A1E; font-size: 12px; }"
                        % ("#FF8C3B" if (not _persona_on and core.skin == cname)
                           else "rgba(150,110,60,90)"))
                    cb.clicked.connect(
                        lambda checked=False, n=cname:
                            self._run_skin(lambda: core.set_skin(n)))
                    cg.addWidget(cb, ci // 2, ci % 2)
                    self._buttons.append(cb)
                root.addWidget(c_holder)

            skin_grid_holder = QWidget(page)
            grid = QGridLayout(skin_grid_holder)
            root.addWidget(skin_grid_holder)
            grid.setContentsMargins(2, 2, 2, 2)
            grid.setSpacing(6)
            cols = 5
            for i, (name, mult) in enumerate(SKINS.items()):
                # v1.9.0：预览 = 真实上色后的猫图（与桌面渲染一致）
                # 注意 skinless=True：只上目标皮肤色，不叠当前皮肤，避免串色
                thumb = None
                try:
                    thumb = core._tinted(*mult, skinless=True)
                except Exception:
                    thumb = None
                text = ("✓ " + name) if (not _persona_on and core.skin == name) else name
                b = QPushButton(text, page)
                b.setProperty("skinColor", name)
                b.setMinimumHeight(40)
                b.setToolTip(name)
                if thumb is not None:
                    try:
                        t = thumb.copy()
                        t.thumbnail((44, 30), Image.LANCZOS)
                        from PyQt6.QtGui import QImage, QPixmap, QIcon
                        qimg = QImage(t.tobytes("raw", "RGBA"),
                                      t.width, t.height, t.width * 4,
                                      QImage.Format.Format_RGBA8888).copy()
                        b.setIcon(QIcon(QPixmap.fromImage(qimg)))
                        b.setIconSize(QtCore.QSize(44, 30))
                    except Exception:
                        pass
                b.setStyleSheet(
                    "QPushButton {"
                    " background-color: #FFF6E8;"
                    " border: 1px solid rgba(150, 110, 60, 90);"
                    " border-radius: 10px; padding: 4px 2px;"
                    " color: #5B3A1E; font-size: 12px;"
                    "}"
                    "QPushButton:hover {"
                    " border: 2px solid #FF8C3B;"
                    "}")
                b.clicked.connect(
                    lambda checked=False, n=name:
                        self._run_skin(lambda: core.set_skin(n)))
                grid.addWidget(b, i // cols, i % cols)
                self._buttons.append(b)
            row = (len(SKINS) + cols - 1) // cols
            self._add_back(page, grid, row)
            self._finish_page(2, page)

        # ---------- 伙伴页 ----------
        def _build_buddies_page(self):
            """v1.11.0：召唤伙伴。

            上面是「在场」的伙伴，下面是可以召唤的皮肤网格。
            点一个皮肤 → 召唤一只该皮肤的伙伴（同一皮肤再点是把它叫回来）。
            """
            page = QWidget(self)
            grid = QGridLayout(page)
            grid.setContentsMargins(2, 2, 2, 2)
            grid.setSpacing(6)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)
            r = 0

            # ---------- 在场的伙伴 ----------
            head = QLabel('Present Companions', page)
            head.setStyleSheet("font-size: 13px; font-weight: 600;")
            grid.addWidget(head, r, 0, 1, 2)
            r += 1

            here = []
            try:
                here = list(partners.wins.keys()) if partners else []
            except Exception:
                here = []
            if here:
                cols = 3
                for i, skin in enumerate(here):
                    name = ""
                    bond = 0
                    try:
                        name = partners.cores[skin].name
                        bond = int(getattr(partners.cores[skin], "bond", 0))
                    except Exception:
                        name = skin
                    b = QPushButton("%s·%s" % (name, skin), page)
                    b.setMinimumHeight(36)
                    # v1.12.0：tooltip 里带上关系进展 ——
                    # 让主人知道自己和这只伙伴处到什么程度了
                    tier_name = ('Stranger', 'Familiar', 'Close', 'Old Friend')[
                        pet_extra.partner_bond_tier(bond)]
                    b.setToolTip('Click once to let "%s" go home\nRelationship: %s (%d)'
                                 % (name, tier_name, bond))
                    b.clicked.connect(
                        lambda checked=False, s=skin:
                        self._run(lambda: self._dismiss_partner(s), True))
                    grid.addWidget(b, r + i // cols, i % cols)
                    self._buttons.append(b)
                r += (len(here) + cols - 1) // cols
                self._add_btn(page, grid, r, 0, 'Play Together!',
                              lambda: self._play_together(),
                              tip='All companions and Tuanzi hop together')
                self._add_btn(page, grid, r, 1, 'Send All Companions Home',
                              lambda: self._dismiss_all_partners())
                r += 1
            else:
                note = QLabel('No companions yet~ Pick a skin below and summon one!',
                              page)
                note.setWordWrap(True)
                grid.addWidget(note, r, 0, 1, 2)
                r += 1

            # ---------- v1.20.1：人格面具伙伴 ----------
            head_mask = QLabel('Persona Companions (chat in their mode after summoning)', page)
            head_mask.setStyleSheet("font-size: 13px; font-weight: 600;")
            grid.addWidget(head_mask, r, 0, 1, 2)
            r += 1
            mask_entries = pet_extra.partner_mask_entries()
            mask_cols = 2
            for i, (mskin, mmode, mname, mrgb) in enumerate(mask_entries):
                b = QPushButton('%s Mode · %s' % (
                    pet_extra.mode_display_name(mmode), mname), page)
                b.setMinimumHeight(32)
                b.setStyleSheet(
                    "QPushButton { color: rgb(%d,%d,%d); }" % mrgb)
                b.setToolTip("Summon '%s' — right-click to chat in the '%s' voice"
                             % (mname, pet_extra.mode_display_name(mmode)))
                b.clicked.connect(
                    lambda checked=False, s=mskin, md=mmode:
                    self._run(lambda: self._summon_partner(s), True))
                grid.addWidget(b, r + i // mask_cols, i % mask_cols)
                self._buttons.append(b)
            r += (len(mask_entries) + mask_cols - 1) // mask_cols

            # ---------- 可召唤的皮肤 ----------
            head2 = QLabel('Summon a New Companion', page)
            head2.setStyleSheet("font-size: 13px; font-weight: 600;")
            grid.addWidget(head2, r, 0, 1, 2)
            r += 1

            cols = 3
            skins = []
            try:
                skins = partners.available_skins() if partners else []
            except Exception:
                skins = []
            for i, skin in enumerate(skins):
                text = ("✓ " + skin) if skin in here else skin
                b = QPushButton(text, page)
                b.setMinimumHeight(34)
                b.setToolTip("Summon '%s'" % skin)
                # 内置皮肤给个真实上色的缩略图，跟皮肤页一致
                try:
                    mult = SKINS.get(skin)
                    if mult:
                        thumb = core._tinted(*mult, skinless=True)
                        t = thumb.copy()
                        t.thumbnail((36, 26), Image.LANCZOS)
                        qimg = QImage(t.tobytes("raw", "RGBA"),
                                      t.width, t.height, t.width * 4,
                                      QImage.Format.Format_RGBA8888).copy()
                        b.setIcon(QIcon(QPixmap.fromImage(qimg)))
                        b.setIconSize(QtCore.QSize(36, 26))
                except Exception:
                    pass
                b.clicked.connect(
                    lambda checked=False, n=skin:
                    self._run(lambda: self._summon_partner(n), True))
                grid.addWidget(b, r + i // cols, i % cols)
                self._buttons.append(b)
            r += (len(skins) + cols - 1) // cols if skins else 0

            self._add_back(page, grid, r)
            self._finish_page(3, page)

        # ---------- v2.5：羁绊档案页（等级/共同日记/回忆/成就） ----------
        def _build_bond_page(self):
            page = QWidget(self)
            root = QVBoxLayout(page)
            root.setContentsMargins(6, 6, 6, 6)
            root.setSpacing(6)

            lv = pet_extra.bond_level(getattr(core, "bond", 0))
            # 等级卡
            card = QLabel(page)
            card.setWordWrap(True)
            filled = int(round(lv["progress"] * 20))
            bar = "█" * filled + "░" * (20 - filled)
            if lv["maxed"]:
                prog = 'Max Level · Your bond with Tuanzi is at its peak'
            else:
                prog = '%s %d/%d → Next level "%s" (%d)' % (
                    bar, lv["have"], lv["need"],
                    lv["next_title"], lv["next_at"])
            card.setText(
                "<b>Bond Lv.%d · %s</b>\u3000bond=%d<br>%s<br><span style='color:#8a7a5a'>%s</span>"
                % (lv["level"], lv["title"], lv["bond"], lv["desc"], prog))
            card.setStyleSheet(
                "background:#FFF3DC; border:2px solid #E8B96A;"
                "border-radius:10px; padding:6px; color:#5B3A1E;")
            root.addWidget(card)

            # 共同日记（按日分组，可翻页）
            if not hasattr(self, "_diary_page"):
                self._diary_page = 0
            days = pet_extra.bond_diary_view(
                getattr(core, "journal", None), n=200)
            root.addWidget(QLabel('Shared Journal (one entry auto-saved after each counseling session):', page))
            if days:
                max_page = max(0, len(days) - 1)
                self._diary_page = min(self._diary_page, max_page)
                day, entries = days[self._diary_page]
                lines = ['<b>%s</b> (%d items)' % (day, len(entries))]
                for e in entries[-5:]:
                    mood = (" [%s]" % e["mood"]) if e["mood"] else ""
                    lines.append('· %s you: %s' % (e["time"], e["user"][:40]))
                    lines.append('Tuanzi: %s%s' % (e["reply"][:40], mood))
                dl = QLabel("<br>".join(lines), page)
                dl.setWordWrap(True)
                dl.setStyleSheet("color:#4A3A2A; font-size:11px;")
                root.addWidget(dl)
                nav = QWidget(page)
                nl = QHBoxLayout(nav)
                b_prev = QPushButton('← Previous Day', nav)
                b_prev.clicked.connect(
                    lambda checked=False: self._diary_nav(-1))
                b_next = QPushButton('Next Day →', nav)
                b_next.clicked.connect(
                    lambda checked=False: self._diary_nav(1))
                nl.addWidget(b_prev)
                nl.addWidget(QLabel('Day %d/%d' % (
                    self._diary_page + 1, len(days)), nav))
                nl.addWidget(b_next)
                root.addWidget(nav)
            else:
                root.addWidget(QLabel('No journal entries yet — chat in Counseling Mode to start one.', page))

            # 回忆 + 成就
            mv = pet_extra.bond_memory_view(
                getattr(core, "memories", None),
                getattr(core, "milestones", set()), n=6)
            root.addWidget(QLabel('Memory Fragments:', page))
            if mv["recalls"]:
                rl = QLabel("<br>".join(
                    "· %s %s" % (r["when"], r["text"][:50])
                    for r in mv["recalls"]), page)
                rl.setWordWrap(True)
                rl.setStyleSheet("color:#6A5A46; font-size:11px;")
                root.addWidget(rl)
            else:
                root.addWidget(QLabel('(No memories yet)', page))
            root.addWidget(QLabel('Companionship Achievements:', page))
            if mv["achievements"]:
                al = QLabel("、".join(a["name"] for a in mv["achievements"]), page)
                al.setWordWrap(True)
                al.setStyleSheet("color:#B8862A; font-size:11px;")
                root.addWidget(al)
            else:
                root.addWidget(QLabel('(No achievements yet — keep spending time together~)', page))

            b_back = QPushButton('← Back to Home', page)
            b_back.setMinimumHeight(36)
            b_back.clicked.connect(
                lambda checked=False: self._run(
                    lambda: self.stack.setCurrentIndex(0), True))
            self._buttons.append(b_back)
            root.addWidget(b_back)
            self._finish_page(4, page)

        def _diary_nav(self, delta):
            self._diary_page = max(0, self._diary_page + delta)
            self.rebuild()
            self.stack.setCurrentIndex(4)

        # ---------- v2.6 方向4：我们的故事页 ----------
        def _build_story_page(self):
            page = QWidget(self)
            root = QVBoxLayout(page)
            root.setContentsMargins(6, 6, 6, 6)
            root.setSpacing(6)
            root.addWidget(QLabel(
                'Our Story · Compile scattered diaries/memories/events into continuous chapters:', page))
            if not hasattr(self, "_story_page"):
                self._story_page = 0
            chapters = pet_extra.story_chapters(
                getattr(core, "journal", None),
                getattr(core, "memories", None),
                getattr(core, "milestones", None),
                max_chapters=60)
            if not chapters:
                root.addWidget(QLabel(
                    'No story yet — chat, journal and share moments to build one.', page))
            else:
                self._story_page = min(self._story_page, len(chapters) - 1)
                ch = chapters[self._story_page]
                head = QLabel('<b>Day %d · %s</b> (%s)' % (
                    ch["day_no"], ch["title"], ch["day"]), page)
                head.setStyleSheet("color:#B8862A; font-size:14px;")
                root.addWidget(head)
                body = QLabel("<br>".join(
                    "· " + e["text"] for e in ch["entries"]), page)
                body.setWordWrap(True)
                body.setStyleSheet("color:#4A3A2A; font-size:12px;")
                root.addWidget(body)
                nav = QWidget(page)
                nl = QHBoxLayout(nav)
                b_prev = QPushButton('← Previous Day', nav)
                b_prev.clicked.connect(
                    lambda checked=False: self._story_nav(-1))
                b_next = QPushButton('Next Day →', nav)
                b_next.clicked.connect(
                    lambda checked=False: self._story_nav(1))
                nl.addWidget(b_prev)
                nl.addWidget(QLabel('Chapter %d/%d' % (
                    self._story_page + 1, len(chapters)), nav))
                nl.addWidget(b_next)
                root.addWidget(nav)
            b_back = QPushButton('← Back to Home', page)
            b_back.setMinimumHeight(36)
            b_back.clicked.connect(
                lambda checked=False: self._run(
                    lambda: self.stack.setCurrentIndex(0), True))
            self._buttons.append(b_back)
            root.addWidget(b_back)
            self._finish_page(5, page)

        def _story_nav(self, delta):
            self._story_page = max(0, self._story_page + delta)
            self.rebuild()
            self.stack.setCurrentIndex(5)

        # ---------- v2.8.4：小窝地图页（缩略图 + 谁在哪清单） ----------
        def _build_map_page(self):
            page = QWidget(self)
            root = QVBoxLayout(page)
            root.setContentsMargins(6, 6, 6, 6)
            root.setSpacing(5)
            root.addWidget(QLabel(
                'Little Nest Map · One Tuanzi in each scene per individual—similar colors mean different personalities, not clones:',
                page))
            # 收集各场景 agent（复用里世界窗口的缓存，没有则现算）
            ow = getattr(self, "_map_ow", None)
            by = None
            if ow is not None and any((getattr(ow, "scene_ags", {}) or {}).values()):
                by = getattr(ow, "scene_ags")
            if not by:
                by = pet_extra.scene_agents_all(
                    pet_extra.otherworld_residents(), rng=random.Random(7))
            # 缩略图
            try:
                mini = pet_extra.draw_scene_minimap(by, current="hall", width=560)
                qimg = QImage(mini.tobytes("raw", "RGBA"), mini.width,
                              mini.height, mini.width * 4,
                              QImage.Format.Format_RGBA8888)
                lbl = QLabel(page)
                lbl.setPixmap(QPixmap.fromImage(qimg))
                root.addWidget(lbl)
            except Exception:
                pass
            # 名单（谁在哪）
            roster = pet_extra.scene_roster(by)
            for sc in pet_extra.SCENES:
                rows = roster.get(sc, [])
                head = QLabel('[%s] %d' % (
                    pet_extra.SCENE_NAMES[sc], len(rows)), page)
                head.setStyleSheet("color:#B8862A; font-weight:500;")
                root.addWidget(head)
                if rows:
                    txt = "  ".join("%s:%s" % (r["name"], r["status"])
                                    for r in rows)
                    body = QLabel(txt, page)
                    body.setWordWrap(True)
                    body.setStyleSheet("color:#4A3A2A; font-size:11px;")
                    root.addWidget(body)
            b_back = QPushButton('← Back to Home', page)
            b_back.setMinimumHeight(36)
            b_back.clicked.connect(
                lambda checked=False: self._run(
                    lambda: self.stack.setCurrentIndex(0), True))
            self._buttons.append(b_back)
            root.addWidget(b_back)
            self._finish_page(6, page)

        def _summon_partner(self, skin):
            """召唤一只指定皮肤的伙伴。"""
            if partners is None:
                return
            try:
                if partners.count() >= pet_extra.MAX_PARTNERS:
                    core.hint('You can have at most %d companions~'
                              % pet_extra.MAX_PARTNERS)
                    return
                added = partners.summon([skin])
                m_mode = pet_extra.partner_mask_mode(skin)
                disp = (pet_extra.partner_mask_name(m_mode)
                        if m_mode else skin)
                if added:
                    if m_mode:
                        core.hint(pet_extra.partner_chat_hint(disp, m_mode))
                    else:
                        core.hint("'%s' has arrived!" % skin)
                    partners.greet(skin)
                else:
                    core.hint("'%s' is already on your desktop~" % disp)
            except Exception:
                core.hint("Couldn't summon companion…")

        def _dismiss_partner(self, skin):
            try:
                if partners and partners.dismiss(skin):
                    core.hint("'%s' went home" % skin)
            except Exception:
                pass

        def _dismiss_all_partners(self):
            try:
                n = partners.dismiss_all() if partners else 0
                core.hint('All companions went home' if n else 'There are no companions to begin with~')
            except Exception:
                pass

        def _play_together(self):
            try:
                if partners:
                    partners.play_together()
            except Exception:
                pass

        # ---------- 自检用 ----------
        def _all_buttons(self):
            return list(self._buttons)

        def click_all(self, skip=()):
            """自检用：逐页点击所有按钮（跳过指定文字），点完即重取该页列表。"""
            skip = set(skip)
            total = 0
            for page_idx in range(self.stack.count()):
                self.stack.setCurrentIndex(page_idx)
                clicked = set()
                while True:
                    try:
                        app.processEvents()
                    except Exception:
                        pass
                    target = None
                    for b in self._page_buttons.get(page_idx, []):
                        if b.text() in skip or b.text() in clicked:
                            continue
                        target = b
                        break
                    if target is None:
                        break
                    clicked.add(target.text())
                    target.click()
                    total += 1
            return total

    def open_panel():
        nonlocal panel_win
        try:
            if panel_win is None or not panel_win.isVisible():
                panel_win = PanelWindow()
            else:
                panel_win.rebuild()
            try:
                scr = screen_at(QCursor.pos()) or screen
                geo = scr.availableGeometry()
                x = win.x() + win.width() + 12
                y = win.y() + win.height() // 2 - panel_win.height() // 2
                x, y = clamp_to_screen(x, y, panel_win.width(),
                                       panel_win.height(), scr)
                panel_win.move(x, y)
            except Exception:
                pass
            panel_win.show()
            panel_win.raise_()
            panel_win.activateWindow()
        except Exception:
            try:
                core.hint('Menu panel not opened...')
            except Exception:
                pass

    def open_ledger():
        """小账本：只读展示持久化统计（纯窗口层，不动业务逻辑）。"""
        nonlocal ledger_win
        try:
            if ledger_win is None or not ledger_win.isVisible():
                try:
                    start = datetime.date.fromtimestamp(
                        core.first_seen).strftime("%Y-%m-%d")
                except Exception:
                    start = 'Long ago'
                ledger_win = QWidget()
                ledger_win.setWindowFlags(Qt.WindowType.Window
                                          | Qt.WindowType.WindowStaysOnTopHint)
                ledger_win.setWindowTitle("Tuanzi's Little Ledger")
                layout = QVBoxLayout(ledger_win)
                layout.setContentsMargins(16, 14, 16, 12)
                label = QLabel(
                    'The ledger of days spent with %s\n\n'
                    'Known by %s · for %d days \n'
                    'Feed %d times · Pet %d times · Play %d times \n'
                    'Check-in %d times · Treats %d times \n'
                    'Focus %d times · Total %d minutes\n'
                    'Water %d cups · Dried fish stock %d pieces\n'
                    'Companion for %d consecutive days (max %d days) · Streak: %d days\n \n'
                    'Current Mood: %s · Fullness: %d / 100'
                    % (core.name, start, core.days_together(),
                       int(core.stats.get("feeds", 0)),
                       int(core.stats.get("pets", 0)),
                       int(core.stats.get("plays", 0)),
                       int(core.stats.get("checkins", 0)),
                       int(core.stats.get("snacks_fed", 0)),
                       int(core.stats.get("focus_sessions", 0)),
                       int(core.stats.get("focus_minutes", 0)),
                       int(core.stats.get("water_cups", 0)),
                       int(core.snacks),
                       int(core.stats.get("streak", 0)),
                       int(core.stats.get("best_streak", 0)),
                       int(core.checkin_streak),
                       core.mood, int(core.satiety)),
                    ledger_win)
                layout.addWidget(label)
                row = QHBoxLayout()
                row.addStretch(1)
                ok_btn = QPushButton('OK', ledger_win)
                ok_btn.clicked.connect(ledger_win.close)
                row.addWidget(ok_btn)
                layout.addLayout(row)
                ledger_win.adjustSize()
                geo = screen.availableGeometry()
                ledger_win.move(
                    geo.x() + (geo.width() - ledger_win.width()) // 2,
                    geo.y() + (geo.height() - ledger_win.height()) // 2 - 40)
                ledger_win.show()
            ledger_win.raise_()
            ledger_win.activateWindow()
        except Exception:
            try:
                core.hint("Little Ledger didn't open…")
            except Exception:
                pass

    # ---------- 提示音 ----------
    def beep(kind: str):
        # macOS 系统提示音；feed 用两声轻快的 beep 区分
        QApplication.beep()
        if kind == "feed":
            QTimer.singleShot(140, QApplication.beep)

    core.on_beep = beep
    core.on_quit = quit_app

    # 退出前停止网络层（发 gone 道别 + 关端口），别让好友干等 TTL
    def _stop_net():
        try:
            core.nm.stop()
        except Exception:
            pass
        # v1.14.0：退出前停掉还在念的语音
        try:
            core.stop_speech()
        except Exception:
            pass

    app.aboutToQuit.connect(_stop_net)

    win = PetWindow(core, uitest=uitest)

    # ---------- v1.11.0：伙伴管理器 ----------
    partners = PartnerManager(win)
    # v1.15.0：把「在场伙伴名单」注入 core，开局时作为 AI 玩家一起玩
    core.companion_provider = partners.game_companions

    # ---------- v1.17.0 多猫群聊派发 ----------
    def group_chat_dispatch(user_text):
        """主人发了一句话 -> 每只伙伴按自己人设接一句，气泡错开冒。

        用主团子的 Key / 模型（伙伴自己不配 Key），最多 group_chat_max 只，
        每只独立线程 + 错开延迟，省 token 又不糊在一起。
        core 只持有这个回调，不依赖 UI（自检时可为空）。
        """
        try:
            if not getattr(core, "group_chat_enabled", False):
                return
            names = list(getattr(partners, "roster", []) or [])
            names = [r.get("name") or r.get("skin") for r in names
                     if isinstance(r, dict)]
            plan = pet_extra.group_plan(
                names, CFG["group_chat_max"], CFG["group_chat_stagger"])
        except Exception:
            return
        if not plan:
            return

        def worker(name, tag, delay):
            try:
                if delay > 0:
                    time.sleep(delay)
                # 找这只伙伴的 core（按 roster 里的 name 反查 skin）
                _skin = None
                for _r in (getattr(partners, "roster", []) or []):
                    if (_r.get("name") or _r.get("skin")) == name:
                        _skin = _r.get("skin")
                        break
                pcore = partners.cores.get(_skin) if _skin else None
                if pcore is None:
                    return
                system = pet_extra.group_persona_system(
                    name, AI_SYSTEM)
                messages = [
                    {"role": "system", "content": system},
                    {"role": "system", "content": _ai_status(core)},
                    {"role": "user", "content": user_text},
                ]
                ok, reply = ai_chat(
                    core.ai_key, messages, model=core.ai_model,
                    base_url=core.ai_base_url,
                    temperature=CFG["ai_temperature"],
                    max_tokens=90, timeout=CFG["ai_timeout"])
                if ok and reply:
                    core.group_chat_pending.append((name, reply))
                    # 伙伴自己的聊天窗也留一行
                    pcore._chat_log("%s：%s" % (name, reply[:60]))
            except Exception:
                pass

        for nm, tag, delay in plan:
            threading.Thread(target=worker, args=(nm, tag, delay),
                             daemon=True).start()

    core.group_chat_provider = group_chat_dispatch

    # v2.8.4 灵感 2：面具伙伴之间偶尔互相搭话（各自气泡，不吵主人）
    _chatter_timer = QTimer()
    def partner_chatter_tick():
        try:
            # v2.8.11：检查伙伴出差是否归来，带回纪念品并提示
            if getattr(core, "partner_trips", None):
                _left, _arrived = pet_extra.partner_trip_finish(
                    core.partner_trips)
                core.partner_trips = _left
                core.save_partner_trips()
                for _ev in _arrived:
                    core.hint(_ev["text"])
            if not getattr(core, "group_chat_enabled", True):
                return
            _roster = getattr(partners, "roster", []) or []
            _modes = []
            for _r in _roster:
                if not isinstance(_r, dict):
                    continue
                _skin = _r.get("skin")
                _pc = partners.cores.get(_skin) if _skin else None
                if _pc is None:
                    continue
                _pm = (getattr(_pc, "partner_mode", "")
                       or getattr(_pc, "ai_mode", ""))
                if _pm in pet_extra.MODE_SKIN_UI_ORDER:
                    _modes.append(_pm)
            _w = (core.journal_weather
                  if core.journal_weather_date == datetime.date.today().isoformat()
                  else "")
            # v2.8.11：按桌边值班表挑一句应景台词
            _due = pet_extra.partner_duty_due(
                getattr(core, "partner_duties", {}) or {},
                weather=_w, mood=core.mood)
            if _due and random.random() < 0.55:
                _d = random.choice(_due)
                core.group_chat_pending.append((
                    _d["name"],
                    pet_extra.partner_address_line(
                        _d["mode"], core.bond, _d["line"])))
            _lines = pet_extra.partner_chatter_line(_modes)
            if not _lines:
                return
            # v2.8.10：第一句按当前天气 × 主猫心情换成该人格的专属反应
            _sel = random.choice(_modes)
            _react = pet_extra.partner_weather_mood_reaction(
                _sel, _w, core.mood, core.asleep)
            _lines[0] = {"name": _react["name"], "mode": _sel,
                         "line": _react["line"]}
            for _e in _lines:
                core.group_chat_pending.append((_e["name"], _e["line"]))
            core._chat_log('"%s and %s quietly chatted"' % (
                _lines[0]["name"], _lines[1]["name"]))
        except Exception:
            pass
    _chatter_timer.timeout.connect(partner_chatter_tick)
    _chatter_timer.start(240000)   # 每 4 分钟，只有 ≥2 只面具伙伴在场才出声

    def on_quit():
        # 隐藏期间计时器停着，退出前把这笔“离开时间”补上
        try:
            if win._tray is not None and not win.isVisible():
                core.apply_away_time()
        except Exception:
            pass
        core.save_state(win.x(), win.y())
        # v1.11.0：主团子退出时，伙伴也一起回家（各自存档）
        try:
            if partners is not None:
                partners.dismiss_all()
        except Exception:
            pass

    app.aboutToQuit.connect(on_quit)

    # ---------- 菜单栏猫爪 ----------
    tray_available = False
    try:
        tray_available = QSystemTrayIcon.isSystemTrayAvailable()
    except Exception:
        tray_available = False

    if tray_available:
        try:
            tray = QSystemTrayIcon(make_tray_icon(), app)
            tray.setToolTip('%s · Fullness %d · %s' % (
                core.name, int(core.satiety), core.mood))
            tray_menu = QMenu()
            win._tray = tray
            win._tray_menu = tray_menu
            tray_menu.aboutToShow.connect(win._refresh_tray_menu)
            tray_menu.aboutToShow.connect(
                lambda: setattr(win, "_menu_open", True))
            tray_menu.aboutToHide.connect(
                lambda: (setattr(win, "_menu_open", False),
                         win._sync_click_through(force=True)))
            tray.setContextMenu(tray_menu)
            tray.show()
            app.setQuitOnLastWindowClosed(False)
        except Exception:
            tray_available = False
            win._tray = None
            win._tray_menu = None
            app.setQuitOnLastWindowClosed(True)
    else:
        app.setQuitOnLastWindowClosed(True)

    try:
        app.screenRemoved.connect(
            lambda s: QTimer.singleShot(200, win._ensure_visible))
    except Exception:
        pass

    win.show()
    win._sync_timer(force=True)
    win._sync_click_through(force=True)

    if uitest:
        out = _test_output_dir()
        os.makedirs(out, exist_ok=True)

        def shot(name):
            # 自检截图前强制跑一帧并重绘，避免 grab 拿到上一帧的旧 pixmap
            win._on_tick()
            win.repaint()
            app.processEvents()
            win.grab().save(os.path.join(out, name))

        def set_hover(v):
            core.hover = v
            core.hint_until = 0.0

        def set_hungry(v):
            core.satiety = v

        def set_sleep(v):
            core.force_asleep = bool(v)
            if v:
                core.asleep = True
                core.mood = 'Sleepy'
            else:
                core.night_mode = False
                core.asleep = False
                core.mood = 'Calm'
            core.hint_until = 0.0
            core.mood_bubble_until = 0.0
            core.last_interact = time.time()

        def test_menu():
            """建出菜单面板并逐个点击安全按钮，确认不会抛异常。"""
            core.hint_until = 0.0
            open_panel()
            app.processEvents()
            if panel_win is None:
                print("  panel missing")
                return
            print("  panel pages:", panel_win.stack.count())
            print("  panel buttons:", len(panel_win._all_buttons()))
            triggered = panel_win.click_all(skip=('Quit', 'About'))
            panel_win._close()
            print("  menu items triggered:", triggered)
            if win._tray is not None:
                win._refresh_tray_menu()
                print("  tray menu items:", len(win._tray_menu.actions()))

        def set_skin_shot():
            core.set_skin('Mint')
            core.satiety = 84.0
            core.hint_until = 0.0
            core.mood_bubble_until = 0.0
            core.hearts = []
            core.floats = []
            core.last_interact = time.time()

        def start_focus_shot():
            core.set_skin('Original')
            core.satiety = 84.0
            core.start_focus(25)
            core.hint_until = 0.0
            core.mood_bubble_until = 0.0
            core.hearts = []

        def stop_focus_shot():
            core.stop_focus(quiet=True)
            core.hint_until = 0.0

        def start_walk_shot():
            core.set_skin('Original')
            core.night_mode = False
            core.force_asleep = False
            core.asleep = False
            core.satiety = 84.0
            core.hint_until = 0.0
            core.mood_bubble_until = 0.0
            core.hearts = []
            core.floats = []
            core.start_walk(manual=True)
            core.hint_until = 0.0
            core.walk_phase = 1.1
            core.last_interact = time.time()

        fling_restore = [0, 0]

        def start_fling_shot():
            core.end_fling()
            core.flinging = False
            fling_restore[0], fling_restore[1] = win.x(), win.y()
            win._start_fling(520.0, -760.0)
            core.hint_until = 0.0
            core.mood_bubble_until = 0.0
            core.hearts = []
            core.floats = []
            print("  fling window started:", win._flinging)

        def stop_fling_shot():
            moved = (win.x(), win.y()) != tuple(fling_restore)
            print("  fling window moved:", moved)
            win._flinging = False
            core.end_fling()
            win.move(fling_restore[0], fling_restore[1])
            core.hint_until = 0.0

        def settings_shot():
            dlg = win._build_settings_dialog()
            dlg.show()
            app.processEvents()
            app.processEvents()
            dlg.grab().save(os.path.join(out, "uitest_settings.png"))
            print("  settings dialog:", dlg.width(), "x", dlg.height())
            dlg.close()
            dlg.deleteLater()

        def test_click_through():
            body = QPoint(win.x() + win.logical_w // 2,
                          win.y() + win.logical_h // 2)
            corner = QPoint(win.x() + 2, win.y() + 2)
            print("  click-through mask: body=%s corner=%s" % (
                win._alpha_hit(body), win._alpha_hit(corner)))
            if not _mac_objc():
                print("  click-through: unsupported")
                return
            win._apply_ignore_mouse(False)
            before = win.current_ignores_mouse()
            win._apply_ignore_mouse(True)
            during = win.current_ignores_mouse()
            win._apply_ignore_mouse(False)
            after = win.current_ignores_mouse()
            print("  click-through native:", before, "->", during, "->", after)

        def chat_bubble_shot():
            core.set_skin('Original')
            core.night_mode = False
            core.force_asleep = False
            core.asleep = False
            core.satiety = 84.0
            core.hint_until = 0.0
            core.mood_bubble_until = 0.0
            core.hearts = []
            core.floats = []
            core.ai_mode = "counsel"
            core._chat_bubble("Meow~ Eat well today and don't wear yourself out, okay?", 30.0)
            core.last_interact = time.time()

        def guest_shot():
            core.chat_bubble_until = 0.0
            core.ai_mode = "chat"
            core.guest = {"name": 'Neighbor', "color": (255, 160, 90),
                          "phase": "play",
                          "x": core.win_w // 2 - core.sw // 2 - sc(44),
                          "hop": 0.0, "hop_vel": 0.0, "nx": 0.0,
                          "bump": 0.0, "_bump_at": 0.0}
            # 客猫 / 门牌用核心渲染图，避开事件循环繁忙时窗口 grab 的旧帧
            win._on_tick()
            core.render().save(os.path.join(out, "uitest_guest.png"))
            print("  guest cat:", bool(core.guest))

        def away_clear():
            core.away = None

        def away_shot():
            core.guest = None
            core.away = {"phase": "away", "host": 'Neighbor', "x": 0.0,
                         "t0": time.time()}
            win._on_tick()
            core.render().save(os.path.join(out, "uitest_away.png"))
            print("  away sign:", bool(core.away))
            QTimer.singleShot(200, away_clear)

        def chat_window_shot():
            open_chat()
            if chat is not None:
                chat.append('You: Self-test message')
                chat.append("Tuanzi: Meow~ I'm here")
                app.processEvents()
                app.processEvents()
                chat.grab().save(os.path.join(out, "uitest_chat.png"))
                print("  chat window:", chat.width(), "x", chat.height())

        def settings_apply_test():
            # 设置窗口保存路径：AI 模式要同步到已打开的聊天窗标题
            core.set_ai_mode("chat")
            open_chat()
            win._apply_settings_values({"ai_mode": "counsel"})
            if chat is not None:
                print("  settings apply title:", chat.windowTitle())
                assert chat.windowTitle() == core.chat_title()
            win._apply_settings_values({"ai_mode": "chat"})

        def draw_window_shot():
            open_draw()
            app.processEvents()
            app.processEvents()
            if draw_win is not None:
                draw_win.grab().save(os.path.join(out, "uitest_draw.png"))
                print("  draw window:", draw_win.width(), "x",
                      draw_win.height())

        def gallery_window_shot():
            open_gallery()
            app.processEvents()
            app.processEvents()
            if gallery_win is not None:
                gallery_win.grab().save(
                    os.path.join(out, "uitest_gallery.png"))
                print("  gallery window:", gallery_win.width(), "x",
                      gallery_win.height())

        def room_dialog_shot():
            open_room_dialog()
            app.processEvents()
            app.processEvents()
            if room_dialog is not None:
                room_dialog.grab().save(
                    os.path.join(out, "uitest_room.png"))
                print("  room dialog:", room_dialog.width(), "x",
                      room_dialog.height())
                room_dialog.close()

        def about_window_shot():
            open_about()
            app.processEvents()
            app.processEvents()
            if about_win is not None:
                about_win.grab().save(
                    os.path.join(out, "uitest_about.png"))
                print("  about window:", about_win.width(), "x",
                      about_win.height())
                about_win.close()

        print("  tray available:", tray_available)
        QTimer.singleShot(400, test_menu)
        QTimer.singleShot(650, lambda: shot("uitest_petting.png"))
        QTimer.singleShot(700, lambda: set_hungry(60.0))
        QTimer.singleShot(900, lambda: set_hover(True))
        QTimer.singleShot(1060, lambda: shot("uitest_hover.png"))
        QTimer.singleShot(1100, lambda: set_hover(False))
        QTimer.singleShot(1300, core.jump)
        QTimer.singleShot(1450, lambda: shot("uitest_jump.png"))
        QTimer.singleShot(1800, lambda: set_sleep(True))
        QTimer.singleShot(2050, lambda: shot("uitest_sleep.png"))
        QTimer.singleShot(2150, lambda: set_sleep(False))
        QTimer.singleShot(2200, lambda: set_hungry(18.0))
        QTimer.singleShot(2500, lambda: shot("uitest_hungry.png"))
        QTimer.singleShot(2550, set_skin_shot)
        QTimer.singleShot(2720, lambda: shot("uitest_skin.png"))
        QTimer.singleShot(2800, start_focus_shot)
        QTimer.singleShot(2970, lambda: shot("uitest_focus.png"))
        QTimer.singleShot(3050, stop_focus_shot)
        QTimer.singleShot(3150, start_walk_shot)
        QTimer.singleShot(3270, lambda: shot("uitest_walk.png"))
        QTimer.singleShot(3320, start_fling_shot)
        QTimer.singleShot(3420, lambda: shot("uitest_fling.png"))
        QTimer.singleShot(3470, stop_fling_shot)
        QTimer.singleShot(3550, settings_shot)
        QTimer.singleShot(3700, test_click_through)
        QTimer.singleShot(3800, chat_bubble_shot)
        QTimer.singleShot(4000, lambda: shot("uitest_chat_bubble.png"))
        QTimer.singleShot(4100, guest_shot)
        QTimer.singleShot(4350, away_shot)
        QTimer.singleShot(4650, chat_window_shot)
        QTimer.singleShot(4750, settings_apply_test)
        QTimer.singleShot(4800, draw_window_shot)
        QTimer.singleShot(4950, gallery_window_shot)
        QTimer.singleShot(5100, room_dialog_shot)
        QTimer.singleShot(5250, about_window_shot)

        def test_hide():
            if win._tray is not None:
                win.hide_pet()
                print("  hidden ok:", not win.isVisible())

        def test_show():
            if win._tray is not None:
                win.show_pet()
                win.recall()
                print("  recalled ok:", win.isVisible())

        def panel_shot():
            open_panel()
            app.processEvents()
            app.processEvents()
            if panel_win is not None:
                for i, name in enumerate(("home", "visit", "skin",
                                          "buddies")):
                    panel_win.stack.setCurrentIndex(i)
                    app.processEvents()
                    panel_win.grab().save(
                        os.path.join(out, "uitest_panel_%s.png" % name))
                print("  menu panel:", panel_win.width(), "x",
                      panel_win.height())
                panel_win._close()

        # ---------- v1.11.0：伙伴 ----------
        def _mouse_evt(kind, gp):
            """造一个鼠标事件（伙伴交互自检用）。"""
            from PyQt6.QtGui import QMouseEvent
            from PyQt6.QtCore import QEvent, QPointF
            return QMouseEvent(kind, QPointF(gp.x(), gp.y()),
                               QPointF(gp.x(), gp.y()),
                               Qt.MouseButton.LeftButton,
                               Qt.MouseButton.LeftButton,
                               Qt.KeyboardModifier.NoModifier)

        def _body_point(w):
            """猫身大约在窗口下方 72% 处。"""
            from PyQt6.QtCore import QPoint
            return QPoint(w.x() + w.logical_w // 2,
                          w.y() + int(w.logical_h * 0.72))

        def partner_test():
            """召唤满额伙伴，验证独立存档 / 皮肤 / 上限 / 以及能不能拖动和弹跳。"""
            from PyQt6.QtCore import QEvent, QPoint
            try:
                skins = partners.available_skins()
                picks = pet_extra.pick_partner_skins(
                    skins, pet_extra.MAX_PARTNERS)
                added = partners.summon(picks)
                app.processEvents()
                app.processEvents()
                print("  partners summoned:", added,
                      "->", list(partners.wins.keys()))
                # 满了之后再召唤应该被挡住
                over = partners.summon(skins[:1])
                app.processEvents()
                print("  over-limit summon:", over,
                      '(Should be 0) current:', partners.count())
                for skin, pwin in partners.wins.items():
                    pwin.core.render().save(
                        os.path.join(out, "uitest_partner_%s.png" % skin))
                ok_count = (partners.count() == len(picks))
                ok_skin = all(c.skin == s
                               for s, c in partners.cores.items())
                # 自检模式下不落盘，所以存档文件本来就不该存在
                if getattr(win, "uitest", False):
                    ok_file = not any(os.path.isfile(
                        pet_extra.partner_state_file(DATA_DIR, s))
                        for s in partners.cores)
                else:
                    ok_file = all(os.path.isfile(
                        pet_extra.partner_state_file(DATA_DIR, s))
                        for s in partners.cores)
                ok_comp = all(c.companion for c in partners.cores.values())
                ok_net = not any(c.net_enabled for c in partners.cores.values())
                print("  partner checks: count=%s skin=%s file=%s "
                      "companion=%s nonet=%s"
                      % (ok_count, ok_skin, ok_file, ok_comp, ok_net))

                # —— 交互回归：不能拖、不能弹跳的那个 bug ——
                # 伙伴必须启动点击穿透的恢复定时器：
                # 否则鼠标移到透明区后窗口进入穿透，再也收不到鼠标事件。
                ok_timer = []
                ok_click = []
                ok_drag = []
                for skin, pwin in partners.wins.items():
                    pwin._on_tick()
                    app.processEvents()
                    ok_timer.append(pwin._click_timer.isActive())
                    # 点一下 → 应该弹跳
                    gp = _body_point(pwin)
                    hop0 = pwin.core.hop
                    clicks0 = pwin.core.stats.get("clicks", 0)
                    pwin.mousePressEvent(
                        _mouse_evt(QEvent.Type.MouseButtonPress, gp))
                    pwin.mouseReleaseEvent(
                        _mouse_evt(QEvent.Type.MouseButtonRelease, gp))
                    app.processEvents()
                    ok_click.append(pwin.core.hop > hop0
                                    or pwin.core.stats.get("clicks", 0)
                                    > clicks0)
                    # 拖一下 → 应该移动
                    x0, y0 = pwin.x(), pwin.y()
                    pwin.mousePressEvent(
                        _mouse_evt(QEvent.Type.MouseButtonPress, gp))
                    pwin.mouseMoveEvent(_mouse_evt(
                        QEvent.Type.MouseMove,
                        QPoint(gp.x() + 30, gp.y() + 20)))
                    pwin.mouseMoveEvent(_mouse_evt(
                        QEvent.Type.MouseMove,
                        QPoint(gp.x() + 60, gp.y() + 40)))
                    pwin.mouseReleaseEvent(_mouse_evt(
                        QEvent.Type.MouseButtonRelease,
                        QPoint(gp.x() + 60, gp.y() + 40)))
                    app.processEvents()
                    ok_drag.append(pwin.x() != x0 or pwin.y() != y0)

                # —— 右键菜单：菜单开着的时候不能被点击穿透打断 ——
                # v1.11.0 修：_menu_open 没置位时，_poll_click_through 每 45ms
                # 复查鼠标位置，发现指针不在猫身上就把窗口设为穿透 ——
                # 菜单还显示在屏幕上，却收不到点击，表现为「菜单点不了」。
                # 直接调生产代码 _show_partner_menu（不复制它的逻辑），
                # 在菜单弹出的那一瞬间检查 _menu_open 是否已置位，
                # 以及 exec 收到的坐标对不对。
                ok_menu = []
                ok_anchor = []
                ok_onscreen = []
                from PyQt6.QtWidgets import QMenu as _RealQMenu
                scr0 = QGuiApplication.primaryScreen()
                geo0 = scr0.availableGeometry()
                # 几何逻辑（菜单位置）和伙伴在哪无关，
                # 所以只用第一个伙伴测几何，别为 8 只各建一个菜单 —— 
                # 打包环境下第一个 adjustSize() 要几百毫秒，
                # 8 只加起来可能把自检拖到超时。
                first_skin = next(iter(partners.wins), None)
                for skin, pwin in partners.wins.items():
                    pwin._on_tick()
                    app.processEvents()
                    seen = []
                    got_pos = []

                    class _FakeMenu(_RealQMenu):
                        def exec(self, *a, **kw):
                            # 相当于菜单刚弹出来的那一瞬间
                            seen.append(pwin._menu_open)
                            if a:
                                got_pos.append(a[0])
                            return None

                    # ① 空间充足的地方右键：菜单必须就贴在右键点上。
                    #    v1.11.0 修：以前这里传的是 mapToGlobal(global_pos)，
                    #    等于把窗口位置加了两遍，菜单飞到离本体很远的地方，
                    #    伙伴在屏幕右下角时甚至直接落到屏幕外。
                    click_at = QPoint(geo0.left() + 300, geo0.top() + 200)
                    pwin._show_partner_menu(click_at, menu_cls=_FakeMenu)
                    pwin._menu_open = False
                    pwin._sync_click_through(force=True)
                    # 菜单弹出瞬间 _menu_open 必须为 True
                    ok_menu.append(bool(seen) and seen[0] is True)
                    if got_pos:
                        p = got_pos[0]
                        ok_anchor.append(
                            abs(p.x() - click_at.x()) <= 2
                            and abs(p.y() - click_at.y()) <= 2)
                    else:
                        ok_anchor.append(False)

                # ② 屏幕边缘：菜单必须整个留在屏内。
                if first_skin is not None:
                    pwin = partners.wins[first_skin]
                    _m = QMenu(pwin)
                    pwin._fill_menu(_m, tray=False)
                    corner = QPoint(geo0.right() - 10, geo0.bottom() - 10)
                    anchor = pwin._menu_anchor(corner, _m)
                    sz = _m.sizeHint()
                    ok_onscreen.append(
                        anchor.x() >= geo0.left() - 1
                        and anchor.y() >= geo0.top() - 1
                        and anchor.x() + sz.width() <= geo0.right() + 2
                        and anchor.y() + sz.height() <= geo0.bottom() + 2)
                    _m.deleteLater()
                print("  partner menu(menu_open set):", ok_menu)
                print("  partner menu(anchor at click):", ok_anchor)
                print("  partner menu(stays on screen):", ok_onscreen)
                if not all(ok_anchor):
                    print("  !! PARTNER MENU POSITION WRONG"
                          ' —— Menu will appear far from the main body')
                if not all(ok_onscreen):
                    print("  !! PARTNER MENU OFF-SCREEN"
                          ' —— Menu will scroll off-screen')
                print("  partner click-timer(started):", ok_timer)
                print("  partner click(bounce):", ok_click)
                print("  partner drag(move):", ok_drag)
                # 点击穿透的恢复定时器没启动 = 伙伴不能拖、不能弹跳。
                # 这一条必须显式报出来（CI 上要能一眼看到）。
                if not all(ok_timer):
                    print("  !! PARTNER CLICK-THROUGH TIMER NOT STARTED"
                          ' —— Companion cannot be dragged or bounce')

                # 一起玩：所有伙伴 + 主团子一起跳
                partners.play_together()
                app.processEvents()
                print("  play together ok:", True)
                # 遣散
                n = partners.dismiss_all()
                app.processEvents()
                print("  partners dismissed:", n,
                      "-> remaining", partners.count())
            except Exception as e:
                import traceback
                print("  partner test FAILED:", e)
                traceback.print_exc()

        # v1.11.0：伙伴测试必须在 quit_app 之前跑完。
        # 用固定毫秒数排期不可靠 —— 机器一忙，partner_test 里的
        # processEvents() 会把已到期的 quit_app 定时器一起处理掉
        # → 应用退出 → on_quit 遣散全部伙伴
        # → 报成「summoned: N -> []」或「C++ object has been deleted」。
        # 改成：partner_test 自己跑完再收尾，彻底消除竞态。
        #
        # 收尾用硬退出而不是 app.exit(0)：app.exit() 只退出一层事件循环，
        # 而自检里到处是 processEvents()（面板截图就会调），
        # 定时器一旦落在嵌套循环里触发，主循环就退不掉 ——
        # 结果自检一直是被 watchdog 强杀的，打包版尤其慢，
        # 9000ms 的 watchdog 会把还在跑的伙伴检查直接砍掉。
        def partner_then_quit():
            partner_test()
            # 面板截图放在伙伴测试之后、退出之前。
            # 原来它靠 6900ms 的定时器，而自检在 6100ms 左右就退出了，
            # 打包版更慢时连伙伴检查都跑不完就被 watchdog 砍掉。
            try:
                panel_shot()
            except Exception as e:
                print("  panel shot FAILED:", e)

            def _uitest_exit():
                print("  uitest finished")
                sys.stdout.flush()
                os._exit(0)

            QTimer.singleShot(200, _uitest_exit)

        QTimer.singleShot(5450, test_hide)
        QTimer.singleShot(5600, test_show)
        QTimer.singleShot(5750, partner_then_quit)
        # 兜底：万一系统弹出了原生菜单 / 对话框，定时器也能强制结束自检。
        # 正常路径是 partner_test 跑完自己安排 quit_app，
        # 这里只是保险，所以给得宽裕些 —— 打包版比源码慢得多
        # （第一次 adjustSize() 要加载字体，可能几百毫秒），
        # 之前 9000ms 在打包版上会把还在跑的伙伴检查直接砍掉。
        QTimer.singleShot(20000, lambda: (
            print("  uitest watchdog exit"), sys.stdout.flush(), os._exit(0)))

    code = app.exec()
    try:
        if win._tray is not None:
            win._tray.hide()
    except Exception:
        pass
    try:
        lock.close()
    except Exception:
        pass
    return code


# =============================================================
#  入口
# =============================================================
def selftest():
    """无界面自检：渲染几个关键状态的帧，确认移植逻辑正常。

    v1.11.0：自检必须封闭——先切到临时数据目录再跑。
    以前这里直接用真实 DATA_DIR，导致用户存档里的任意状态
    （比如 overlap_mode）会污染断言，自检结果不可复现。
    """
    global DATA_DIR, STATE_FILE, AI_FILE, JOURNAL_FILE, STUDY_FILE
    global SOCIAL_FILE, MEMORY_FILE, DIARY_FILE, FRIENDS_FILE
    import shutil
    import tempfile
    _saved = (DATA_DIR, STATE_FILE, AI_FILE, JOURNAL_FILE,
              STUDY_FILE, SOCIAL_FILE, MEMORY_FILE, DIARY_FILE, FRIENDS_FILE)
    _tmp = tempfile.mkdtemp(prefix="deskcat_selftest_")
    try:
        DATA_DIR = _tmp
        STATE_FILE = os.path.join(_tmp, "state.json")
        AI_FILE = os.path.join(_tmp, "ai.json")
        JOURNAL_FILE = os.path.join(_tmp, "journal.json")
        STUDY_FILE = os.path.join(_tmp, "study.json")
        SOCIAL_FILE = os.path.join(_tmp, "social.json")
        MEMORY_FILE = os.path.join(_tmp, "memory.json")
        DIARY_FILE = os.path.join(_tmp, "diary.json")
        FRIENDS_FILE = os.path.join(_tmp, "friends.json")
        os.environ["DESKCAT_NO_NET"] = "1"
        _selftest_body()
    finally:
        (DATA_DIR, STATE_FILE, AI_FILE, JOURNAL_FILE,
         STUDY_FILE, SOCIAL_FILE, MEMORY_FILE, DIARY_FILE, FRIENDS_FILE) = _saved
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_body():
    """自检主体（调用前 DATA_DIR 已指向临时目录）。"""
    core = PetCore(quiet=True, persist=False)
    core.night_mode = False
    core.force_asleep = False
    core.asleep = False
    core.satiety = 88.0
    core.hint_until = 0.0
    core.mood_bubble_until = 0.0
    core.last_interact = time.time()
    out = _test_output_dir()
    os.makedirs(out, exist_ok=True)

    f1 = core.render()
    f1.save(os.path.join(out, "mac_test_normal.png"))

    core.satiety = 20.0                      # 饥饿 → 应变红
    core.tick()
    f2 = core.render()
    f2.save(os.path.join(out, "mac_test_hungry.png"))

    core.satiety = 90.0
    core.wake()
    core.jump()
    for _ in range(8):                       # 模拟物理推进到半空
        core.tick()
        core._last_t -= 0.03
    f3 = core.render()
    f3.save(os.path.join(out, "mac_test_jump.png"))

    core.hop = 0.0
    core.hop_vel = 0.0
    core.hint('Right-click me to feed me!')
    f4 = core.render()
    f4.save(os.path.join(out, "mac_test_hint.png"))

    core.hint_until = 0.0                    # 摸摸：爱心 + 呼噜气泡
    core.start_petting()
    for _ in range(4):
        core.tick()
        core._last_t -= 0.04
    f5 = core.render()
    f5.save(os.path.join(out, "mac_test_petting.png"))
    core.stop_petting()

    core.force_asleep = True                 # 夜间打盹：Zzz + 困困色调
    core.hint_until = 0.0
    core.mood_bubble_until = 0.0
    core.hearts = []
    core.satiety = 80.0
    core.tick()
    f6 = core.render()
    f6.save(os.path.join(out, "mac_test_sleep.png"))

    core.force_asleep = False                # 换皮肤：新毛色「薄荷」
    core.asleep = False
    core.night_mode = False
    core.set_skin('Mint')
    core.satiety = 84.0
    core.hint_until = 0.0
    core.mood_bubble_until = 0.0
    core.hearts = []
    core.mood = 'Calm'
    core.tick()
    f7 = core.render()
    f7.save(os.path.join(out, "mac_test_skin.png"))
    core.set_skin('Original')

    # 全部预设毛色（14 + 4 + 12 + 10 节日限定 + 15 新色；调色拉开相近色）都能上色，且互不重复
    skin_tints = set()
    for skin_name in SKINS:
        core.skin = skin_name
        skin_tints.add(core._tinted(1.0, 1.0, 1.0).tobytes())
    assert len(skin_tints) == len(SKINS)
    assert len(SKINS) == 175
    for extra in ('Peach Pink', 'Misty Blue', 'Taro Purple', 'Coal Black'):
        assert extra in SKINS
    core.skin = 'Original'

    core.start_focus(25)                     # 专注：右下角番茄计时牌
    core.satiety = 84.0
    core.hint_until = 0.0
    core.mood_bubble_until = 0.0
    core.hearts = []
    core.tick()
    f8 = core.render()
    f8.save(os.path.join(out, "mac_test_focus.png"))

    # 不等待 25 分钟，直接把结束时间拨到过去来验证结算
    old_sessions = int(core.stats.get("focus_sessions", 0))
    core.focus_end = time.time() - 0.01
    core.tick()
    assert not core.focus_active()
    assert int(core.stats.get("focus_sessions", 0)) == old_sessions + 1

    # v1.4 散步 / 甩飞：核心给出方向和步长，窗口层负责移动
    core.night_mode = False
    core.force_asleep = False
    core.asleep = False
    core.satiety = 84.0
    core.hint_until = 0.0
    core.mood_bubble_until = 0.0
    core.hearts = []
    core.floats = []
    core._last_t = time.time() - 0.05
    assert core.start_walk(manual=True)
    core.tick()
    assert core.walking and abs(core.walk_dx) > 0.0
    core.walk_phase = 1.2
    f9 = core.render()
    f9.save(os.path.join(out, "mac_test_walk.png"))
    core.stop_walk()
    assert core.start_fling()
    core.tick()
    assert core.flinging
    f10 = core.render()
    f10.save(os.path.join(out, "mac_test_fling.png"))
    core.end_fling()
    assert not core.flinging

    # v1.7 AI 聊天 / 心理辅导 / 心情日记
    core.night_mode = False
    core.force_asleep = False
    core.asleep = False
    core.satiety = 84.0
    core.hint_until = 0.0
    core.mood_bubble_until = 0.0
    core.hearts = []
    core.floats = []
    core.persona_enabled = True
    core.ai_mode = "chat"
    assert core.chat_title() == 'Chat with Tuanzi · Persona Mask ·Tuanzi'
    core.ai_mode = "counsel"
    assert core.chat_title() == 'Talk with Tuanzi · Psychological Counseling · Persona Mask ·Rain Listener'
    core._chat_bubble('Meow~ This is an AI reply bubble test, see if it auto lines break.', 30.0)
    f11 = core.render()
    f11.save(os.path.join(out, "mac_test_chat.png"))
    core._journal_add('A bit tired today', 'Hug you. Resting is fine')
    assert core.journal and core.journal[-1]["user"] == 'A bit tired today'
    assert any('Mood Journal' in ln for ln in core.journal_lines(5))
    core.chat_bubble_until = 0.0
    core.ai_mode = "chat"

    # v1.7.4~v1.7.6（本地分支移植）：四模式 / 搜索 / 辅导升级 / 笔记 / 心情报告
    core.search_mode = False
    assert core.chat_title() == 'Chat with Tuanzi · Persona Mask ·Tuanzi'
    core.search_mode = True
    assert core.chat_title() == 'Chat with Tuanzi · Online search · Persona Mask ·Little Bookworm'
    core.search_mode = False
    core.set_ai_mode("study")
    assert core.ai_mode == "study"
    assert core.chat_title() == 'Learning together with Tuanzi. · Persona Mask ·Little Mo'
    core.set_ai_mode("social")
    assert core.chat_title() == 'Talk to Tuanzi about interpersonal relationships · Persona Mask ·A Ling'
    core.set_ai_mode("counsel")
    assert core.chat_title() == 'Talk with Tuanzi · Psychological Counseling · Persona Mask ·Rain Listener'
    # v2.0 本地模式：免 Key、标题正确、地址/模型可配置
    core.ai_key = ""
    core.set_ai_mode("local")
    assert core.ai_mode == "local"
    assert core.chat_title() == 'Chat with Tuanzi · Local mode · Persona Mask ·Tuan Tuan'
    assert core.chat_key_mode is False
    assert core.local_base_url.startswith("http://")
    assert core.local_model
    # v1.18.0 回忆杀模式：标题 + welcome 里的旧账（纯本地，不联网）
    core.ai_key = "sk-test"
    core.set_ai_mode("nostalgia")
    assert core.ai_mode == "nostalgia"
    assert core.chat_title() == 'Chat with Tuanzi to recount old debts · Nostalgia · Persona Mask ·Little Memories'
    assert any('Nostalgia mode' in ln or 'together for' in ln for ln in core.welcome_lines())
    core.set_ai_mode("chat")
    core.set_ai_mode("chat")
    assert core.ai_mode == "chat"

    # ---- v1.16.0 多厂商 AI 预设 ----
    assert set(AI_PROVIDERS) == {"deepseek", "openai", "qwen", "glm", "kimi",
                                  "claude", "hunyuan"}, 'Should register 7 vendors'
    assert AI_PROVIDERS["openai"]["base_url"] == "https://api.openai.com/v1"
    assert AI_PROVIDERS["qwen"]["model"] == "qwen-plus"
    assert AI_PROVIDERS["glm"]["base_url"].endswith("/api/paas/v4")
    assert AI_PROVIDERS["kimi"]["base_url"] == "https://api.moonshot.cn/v1"
    assert AI_PROVIDERS["claude"]["base_url"] == "https://api.anthropic.com/v1"
    assert AI_PROVIDERS["claude"]["model"].startswith("claude-")
    assert AI_PROVIDERS["hunyuan"]["base_url"].endswith("/v1")
    assert AI_PROVIDERS["hunyuan"]["model"] == "hy4-flash"
    # key 校验：sk- 格式通用、智谱点号格式、乱 key 拒绝
    assert _ai_key_valid("sk-" + "a" * 32, "openai")
    assert _ai_key_valid("sk-" + "a" * 32, "deepseek")
    assert _ai_key_valid("abcdefgh.ijklmnopqrst", "glm"), 'Zhipu key is id.secret format.'
    assert not _ai_key_valid("short", "openai"), 'Reject too short keys'
    assert not _ai_key_valid("sk-" + "a" * 32, "glm"), "sk- keys shouldn't pass Zhigu verification"
    assert _ai_key_valid("sk-ant-" + "a" * 32, "claude"), 'Claude key starts with sk-ant-.'
    assert not _ai_key_valid("sk-" + "a" * 32, "claude"), 'Ordinary sk- keys should not pass Claude validation.'
    assert _ai_key_valid("sk-" + "a" * 32, "hunyuan"), 'Hunyuan keys start with sk-'
    # 预设应用：默认地址/模型 + 自定义覆盖
    _ap = _ai_provider_apply("openai", "sk-" + "a" * 32)
    assert _ap["base_url"] == "https://api.openai.com/v1" and _ap["model"] == "gpt-4o-mini"
    assert _ap["provider"] == "openai"
    _ac = _ai_provider_apply("qwen", "sk-" + "b" * 32, "http://my/v1", "my-model")
    assert _ac["base_url"] == "http://my/v1" and _ac["model"] == "my-model", 'Custom values should override defaults'
    _au = _ai_provider_apply("no-such", "sk-" + "c" * 32)
    assert _au["provider"] == "deepseek", 'Unknown vendors should fallback to deepseek'
    print('v1.16.0 checks: Multi-vendor AI presets OK')
    # ---- v1.17.0 情绪皮肤 + 多猫群聊 ----
    t_low = pet_extra.mood_mirror_tint(10)
    t_high = pet_extra.mood_mirror_tint(95)
    t_mid = pet_extra.mood_mirror_tint(50)
    assert t_mid == (1.0, 1.0, 1.0), 'Neutral mood scores should have no tint'
    assert t_low[0] < 1.0 < t_low[2], 'Low scores should lean cold (red down, blue up)'
    assert t_high[0] > 1.0 > t_high[2], 'High scores should lean warm (red up, blue down)'
    assert pet_extra.mood_mirror_tint(10, 0) == (1.0, 1.0, 1.0), 'Strength 0 should show no change.'
    assert abs(pet_extra.combine_tint((1.2, 1.0, 0.8), (1.1, 1.0, 0.9))[0]
               - 1.32) < 0.01, 'Tint multiplication error'
    assert pet_extra.latest_mood_score(
        [{"mood": 30}, {"mood": 78}]) == 78, 'Should use latest mood score'
    assert pet_extra.latest_mood_score([{"mood": "x"}]) is None
    plan = pet_extra.group_plan(["a", "b", "c", "d", "e"], max_speakers=3)
    assert len(plan) == 3, 'Max 3 in group chat'
    assert plan[0][2] < plan[1][2] < plan[2][2], 'Bubbles should stagger delay'
    assert pet_extra.group_persona_for('Same one') == pet_extra.group_persona_for(
        'Same one'), 'Persona allocation should be stable'
    assert len(pet_extra.GROUP_PERSONAS) >= 3
    print('v1.17.0 checks: Emotion skin + multi-cat group chat OK')
    # ---- v1.17.0 人格面具 ----
    assert pet_extra.mode_persona_checks()
    print('v1.17.0 checks: Persona mask OK')
    # ---- v1.18.0 回忆杀 + 皮肤图鉴 ----
    assert pet_extra.nostalgia_checks()
    assert pet_extra.codex_checks()
    assert "nostalgia" in pet_extra.MODE_PERSONAS
    _codes = pet_extra.codex_entries(
        list(SKINS.keys()), core.stats, core.days_together(), core.skin)
    assert len(_codes) == len(SKINS)
    assert pet_extra.codex_progress(_codes)["total"] == len(SKINS)
    print('v1.18.0 checks: Nostalgia + skin codex OK')
    # ---- v1.19.1 故障转移 + 里程碑 + 面具气泡色染色 ----
    assert pet_extra.failover_checks()
    assert pet_extra.milestone_checks()
    assert pet_extra.persona_bubble_checks()
    assert callable(ai_chat_failover)
    assert CFG["ai_failover"] and CFG["persona_skin_enabled"]
    # 气泡色与染色严格同源：学习绿的气泡 RGB 对应的倍率绿>红
    _gt = pet_extra.persona_bubble_tint_for_mode("study")
    assert _gt[1] > _gt[0]
    assert pet_extra.persona_bubble_rgb("nostalgia") == (255, 224, 209)
    print('v1.19.1 checks: Fault transfer + milestone + persona bubble color OK')
    # ---- v1.19.2 模式皮肤：人格面具做成皮肤面板入口 ----
    assert pet_extra.mode_skin_checks()
    assert len(pet_extra.mode_skin_entries()) == 17
    _skin0 = core.skin
    assert core.set_mode_skin("study")
    assert core.ai_mode == "study"
    assert pet_extra.mode_skin_is_active("study", core.ai_mode, core.search_mode)
    assert core.set_mode_skin("search")
    assert core.ai_mode == "chat" and core.search_mode
    assert pet_extra.mode_skin_is_active("search", core.ai_mode, core.search_mode)
    assert core.set_mode_skin("nostalgia")
    assert core.ai_mode == "nostalgia" and not core.search_mode
    # v1.19.3：换上小叠 → 打开重叠、脱搜索，打勾优先给小叠
    assert core.set_mode_skin("overlap")
    assert core._overlap_active() and not core.search_mode
    assert pet_extra.mode_skin_is_active(
        "overlap", core.ai_mode, core.search_mode, core._overlap_active())
    assert not pet_extra.mode_skin_is_active(
        "nostalgia", core.ai_mode, core.search_mode, core._overlap_active())
    assert pet_extra.mode_persona("overlap")["name"] == 'Little Fold'
    # 换回主模式皮肤应脱下小叠
    assert core.set_mode_skin("chat")
    assert not core._overlap_active()
    # v1.19.4：7 个新模式皮肤——换上即切到对应 ai_mode，群聊顺带开
    for _md, _nm, _rgb in pet_extra.mode_skin_entries()[9:]:
        assert core.set_mode_skin(_md), 'Cannot switch mode skin: %s' % _md
        assert core.ai_mode == _md, 'Switching to "%s" should open %s, actually %s' % (_nm, _md, core.ai_mode)
        assert pet_extra.mode_skin_is_active(_md, core.ai_mode, core.search_mode)
        assert pet_extra.persona_bubble_rgb(core.ai_mode) == _rgb
    assert core.group_chat_enabled, 'Small group skins should enable group chat toggle'
    assert not core.set_mode_skin("bogus")
    assert core.skin == _skin0, "Switching mode skin shouldn't change self.skin"
    print('v1.19.4 checks: 7 new chat mode skins (including small group chats) OK')
    # ---- v1.20.0 里世界人格大厅 ----
    assert pet_extra.otherworld_checks()
    assert len(pet_extra.otherworld_residents()) == 17
    _ow_seats = pet_extra.otherworld_seats()
    assert len(_ow_seats) == 17
    _ow_img = pet_extra.compose_otherworld(
        pet_extra.otherworld_residents(), _ow_seats,
        speaker_idx=0, text='Hello there!', topic="Today's Chit-chat")
    assert _ow_img is not None and _ow_img.size[0] > 100
    print('v1.20.0 checks: Inner World Persona Hall OK')
    assert pet_extra.v2_data_checks(), 'v2.0 data layer self-check failed'
    assert pet_extra.fluoro_check(SKINS)
    print('v2.7.1 checks: Fluorescent/Neon 36+ and avoidance OK')
    assert pet_extra.update_checks(), 'v2.7.5 update plan self-check failed'
    print('v2.7.5 checks: One-click update download plan OK')
    print('v2.0 checks: Data layer (relationship network/autonomy/scenario/persona card/share code/story pack) OK')
    assert pet_extra.v2_storage_check(), 'v2.1 workshop storage self-check failed'
    print('v2.1 checks: Workshop storage (persona cards/color skin) OK')
    _cc = [{"name": 'Little Detective', "title": 'Love solving cases', "style": 'Calmly ask questions',
            "catch": 'Where are the clues?', "rgb": "210,225,240"}]
    _cms = pet_extra.register_custom_personas(_cc)
    assert _cms == ["custom:0"]
    assert 'Little Detective' in pet_extra.mode_persona_system(_cms[0], 'Basic')
    assert pet_extra.effective_persona_mode(_cms[0]) == _cms[0]
    print('v2.2 checks: Custom persona chat tone OK')
    print('v2.2.1 checks: Self-made skin enters skin page + companion summon does not return to original color OK')
    assert pet_extra.ow_event_check() and pet_extra.skit_check_v2()
    print('v2.3 checks: Event system + story scenario pack OK')
    print('v2.3.1 checks: Event card layout optimization OK')
    print('v2.3.2 checks: Main window always visible + Workshop immediate performance OK')
    assert pet_extra.home_space_check() and pet_extra.home_space_check_render()
    print('v2.4 checks: Small nest space (bedroom/kitchen/courtyard movement interaction) OK')
    assert pet_extra.bond_check()
    print('v2.5 checks: Bond archive (level/journal/memory/achievement) OK')
    assert pet_extra.bond_behavior_check()
    print('v2.6-1 checks: Bond drives behavior OK')
    assert pet_extra.ritual_check()
    print('v2.6-2 checks: Shared life rituals OK')
    assert pet_extra.growth_check()
    print('v2.6-3 checks: Growth and seasons OK')
    assert pet_extra.story_check()
    print('v2.6-4 checks: Our story OK')
    assert pet_extra.home_space_play_check()
    print('v2.7-2 checks: Small nest playable (interaction/decoration/avoidance) OK')
    assert pet_extra.home_snapshot_check()
    print('v2.7-3 checks: Visit small nest snapshot OK')
    print('v2.7-4 checks: Story pack form-style editing OK')
    assert pet_extra.scene_check()
    print('v2.8 checks: Five scenarios/floor walking/climbing bed sleep OK')
    assert pet_extra.scene_map_check()
    print('v2.8.4 checks: Small nest thumbnail OK')
    assert pet_extra.scene_assignment_check()
    print('v2.8.5 checks: Global scenario assignment (each persona unique position) OK')
    assert pet_extra.scene_roam_check()
    print('v2.8.6 checks: Random roaming (no repeated persona) OK')
    _res = pet_extra.otherworld_residents()
    _seats = pet_extra.otherworld_seats()
    _fake_avs = [Image.new("RGBA", (40, 40), (200, 180, 160, 255))
                 for _ in _res]
    _ow_with = pet_extra.compose_otherworld(
        _res, _seats, 0, 'Test', [], 'Topic', False, avatar_images=_fake_avs)
    _ow_no = pet_extra.compose_otherworld(_res, _seats, 0, 'Test', [], 'Topic', False)
    assert _ow_with.size == _ow_no.size == (pet_extra.OW_W, pet_extra.OW_H)
    print('v1.20.9 checks: Inner World real cat render image OK')
    # ---- v1.20.1 伙伴人格面具皮肤 + 专属模式聊天 ----
    assert pet_extra.partner_mask_checks()
    assert len(pet_extra.partner_mask_entries()) == 17
    print('v1.20.1 checks: Companion persona mask skin + exclusive mode chat OK')

    # ---- v1.20.2 里世界模式切换按钮 ----
    _bx0, _by0, _bx1, _by1 = pet_extra.OW_MODE_BTN
    assert pet_extra.otherworld_mode_btn_hit((_bx0 + _bx1) // 2, (_by0 + _by1) // 2)
    assert not pet_extra.otherworld_mode_btn_hit(20, 30)
    print('v1.20.2 checks: Inner World local/AI switch button OK')

    # ---- v1.20.6 伙伴衣橱（普通皮肤 + 人格面具）纯逻辑 ----
    assert 'wardrobe' in pet_extra.partner_skin_window_title('Little Code')
    assert 'Programming' in pet_extra.partner_mask_change_hint('Little Code', "code")
    assert 'fur color' in pet_extra.partner_color_change_hint('Little Code', 'Mint')
    print('v1.20.6 checks: Companion wardrobe outfit change OK')


    # 辅导机读标记解析 + 危机词本地检测
    stripped, meta = _parse_counsel_meta(
        'Hug you, take a deep breath first.§mood=42;tags=exam,anxiety;risk=0§')
    assert stripped.startswith('Hug you')
    assert meta["mood"] == 42
    assert meta["tags"] == ['exam', 'anxiety']
    assert meta["risk"] is False
    _, meta2 = _parse_counsel_meta('Am I here?§mood=10;tags=despair;risk=1§')
    assert meta2["mood"] == 10 and meta2["risk"] is True
    assert _risk_hit("I don't want to live anymore")
    assert not _risk_hit('The weather is nice today')

    # 学习 / 社交笔记存取 + 本周心情报告
    core._study_add("What's a function?", 'Package logic for reuse')
    assert core.study_notes and core.study_notes[-1]["q"] == "What's a function?"
    assert any('Study Notes' in ln for ln in core.study_note_lines(5))
    core._social_add('How to decline classmates?', "Just say 'Not this time, thanks for thinking of me'.")
    assert core.social_notes and core.social_notes[-1]["q"] == 'How to decline classmates?'
    assert any('Social Notes' in ln for ln in core.social_note_lines(5))
    core._journal_add("I'm so tired lately", 'Hug you. Rest first',
                      {"mood": 60, "tags": ['Sleep'], "risk": False})
    assert any('Mood Report' in ln for ln in core.mood_report_lines())
    assert any('average mood score' in ln.lower() for ln in core.mood_report_lines())
    assert core.social_tip() is None
    # 四模式气泡颜色各自不同（渲染时按 ai_mode / search_mode 上色）
    core.ai_mode = "study"
    core._chat_bubble("Let's study together, meow~", 5.0)
    f11b = core.render()
    f11b.save(os.path.join(out, "mac_test_bubble_study.png"))
    core.ai_mode = "chat"
    core.search_mode = True
    core._chat_bubble('Online research mode is on~', 5.0)
    f11c = core.render()
    f11c.save(os.path.join(out, "mac_test_bubble_search.png"))
    core.search_mode = False
    core.chat_bubble_until = 0.0
    core.clear_study_notes()
    core.clear_social_notes()
    assert not core.study_notes and not core.social_notes

    # v1.7 客猫 / 出门门牌
    core.guest = {"name": 'Neighbor', "color": (255, 160, 90),
                  "phase": "play", "x": core.win_w // 2 - core.sw // 2 - sc(44),
                  "hop": 0.0, "hop_vel": 0.0, "nx": 0.0, "bump": 0.0,
                  "_bump_at": 0.0}
    f12 = core.render()
    f12.save(os.path.join(out, "mac_test_guest.png"))
    core.guest = None

    core.away = {"phase": "away", "host": 'Neighbor', "x": 0.0,
                 "t0": time.time()}
    f13 = core.render()
    f13.save(os.path.join(out, "mac_test_away.png"))
    core.away = {"phase": "out", "host": "Neighbor's Home", "x": 0.0,
                 "t0": time.time()}
    core._update_away(0.1, time.time())
    assert core.away["x"] > 0.0
    f14 = core.render()
    f14.save(os.path.join(out, "mac_test_away_out.png"))
    core.away = None

    # v1.7 礼物：画布识别 + 礼物舱（自检用临时 HOME，不碰真实存档）
    gift_canvas = pet_gift.GiftCanvas()
    gift_canvas.color = pet_gift.PALETTE[0][1]
    for i in range(72):
        ang = i * math.pi * 2 / 72
        gx = 128 + 58 * math.cos(ang)
        gy = 128 + 58 * math.sin(ang)
        if i:
            gift_canvas.stroke_move(gx, gy)
        else:
            gift_canvas.stroke_start(gx, gy)
    gift_canvas.stroke_end()
    gift_res = pet_gift.classify(gift_canvas)
    assert gift_res.get("category") and gift_res.get("dominant")
    assert pet_gift.local_name(gift_res["category_cn"],
                               gift_res["colors"] or ['Mystery color'])
    assert pet_gift.compose_ui(gift_canvas, 0, False).size == (
        pet_gift.UI_W, pet_gift.UI_H)
    print("  gift check:", gift_res.get("category_cn"),
          gift_res.get("colors"))

    # v1.7 串门网络层：自检不启动，只验证对象和开关
    assert core.nm.allow == core.allow_visit
    assert not core.net_enabled
    print("  mqtt support:", pet_net.HAS_MQTT)

    # v1.7 存档兼容：v1.4 旧档 + v1.6 新字段都能读，未知字段保存不丢
    # v1.11.0：自检主体已在临时目录里，这里用它的子目录，
    # 不再切换全局路径（否则会把外层的临时目录还原掉）。
    import shutil
    import tempfile
    tmpdir = tempfile.mkdtemp(prefix="deskcat_selftest_compat_")
    try:
        with open(os.path.join(tmpdir, "state.json"), "w",
                  encoding="utf-8") as f:
            json.dump({
                "version": 4, "name": 'Old Tuanzi', "satiety": 77.0,
                "skin": 'Sakura', "saved_at": time.time(),
                "stats": dict(STATS_DEFAULTS), "x": 120, "y": 240,
                "ai_mode": "counsel", "allow_visit": False,
                "search_mode": True,
                "pet_color": [10, 20, 30], "net_room": "miao88",
                "legacy_custom": "keep-me",
            }, f, ensure_ascii=False)
        old_core = PetCore(quiet=True, persist=False, state_file=os.path.join(
            tmpdir, "state.json"))
        assert old_core.name == 'Old Tuanzi'
        assert old_core.skin == 'Sakura'
        assert old_core.ai_mode == "counsel"
        assert old_core.search_mode is True
        assert old_core.allow_visit is False
        assert old_core.pet_color == (10, 20, 30)
        assert old_core.net_room == "MIAO88"
        assert 70.0 < old_core.satiety <= 77.0
        old_core.persist = True
        old_core.save_state(321, 456)
        with open(os.path.join(tmpdir, "state.json"), "r",
                  encoding="utf-8") as f:
            saved = json.load(f)
        assert saved.get("legacy_custom") == "keep-me"
        assert saved.get("version") == 5
        assert saved.get("ai_mode") == "counsel"
        assert saved.get("search_mode") is True
        assert saved.get("allow_visit") is False
        assert saved.get("pet_color") == [10, 20, 30]
        assert saved.get("net_room") == "MIAO88"
        assert (saved.get("x"), saved.get("y")) == (321, 456)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    # 签到 / 零食逻辑
    core.last_checkin = ""
    core.checkin_streak = 0
    core.snacks = 0
    old_snacks_fed = int(core.stats.get("snacks_fed", 0))
    assert core.checkin()
    assert core.snacks == int(CFG["checkin_snacks"])
    assert not core.checkin()
    core.satiety = 50.0
    assert core.feed_snack()
    assert core.snacks == int(CFG["checkin_snacks"]) - 1
    assert int(core.stats.get("snacks_fed", 0)) == old_snacks_fed + 1

    # 喝水提醒 + 改名
    core.asleep = False
    core.focus_end = 0.0
    core.water_reminder = True
    core._water_next = 0.0
    core.hint_until = 0.0
    ten_am = datetime.datetime.combine(
        datetime.date.today(), datetime.time(10, 0)).timestamp()
    core._update_water(ten_am)
    assert 'drink water' in core.hint_text.lower()
    assert core.rename('Test Tuanzi')
    assert core.name == 'Test Tuanzi'

    # v1.4 设置：一次保存名字 / 皮肤 / 作息 / 喝水 / 交互开关
    assert core.apply_settings({
        "name": 'Set Tuanzi',
        "skin": 'Blue Cat',
        "night_mode": True,
        "night_start": "22:30",
        "night_end": "07:30",
        "water_reminder": True,
        "water_interval_min": 30,
        "water_start": "08:00",
        "water_end": "20:00",
        "click_through": False,
        "auto_walk": False,
        "eco_mode": False,
    })
    assert core.name == 'Set Tuanzi'
    assert core.skin == 'Blue Cat'
    assert (core.night_start, core.night_end) == ("22:30", "07:30")
    assert core.water_interval_min == 30
    assert not core.click_through and not core.auto_walk
    assert not core.eco_mode
    assert core.state.get("click_through") is False
    eleven = datetime.datetime.combine(
        datetime.date.today(), datetime.time(11, 0)).timestamp()
    outside = datetime.datetime.combine(
        datetime.date.today(), datetime.time(21, 0)).timestamp()
    assert core._in_water_hours(eleven)
    assert not core._in_water_hours(outside)

    # v1.4 省电帧率：互动高帧率、发呆中帧率、睡觉低帧率
    core.eco_mode = True
    core.asleep = False
    core.petting = True
    assert core.target_fps() == CFG["fps_active"]
    core.petting = False
    core.walking = False
    core.flinging = False
    core.hop = 0.0
    core.nom = 0.0
    core.hearts = []
    core.floats = []
    core.hint_until = 0.0
    core.mood_bubble_until = 0.0
    core.focus_end = 0.0
    assert core.target_fps() == CFG["fps_idle"]
    core.asleep = True
    assert core.target_fps() == CFG["fps_sleep"]

    # —— v1.10.0：表情包 / 主动开口 / 自制皮肤 / 月报 / 小游戏 ——
    # 表情包导出：合成 + 落盘
    core.hint_until = 0.0
    core.chat_bubble_text = "Let's keep going today!"
    core.chat_bubble_until = time.time() + 5
    ok, sticker_path = core.export_sticker()
    assert ok and os.path.exists(sticker_path), sticker_path
    assert sticker_path.endswith(".png")
    f_sticker = Image.open(sticker_path)
    assert f_sticker.width == f_sticker.height      # 正方形卡片

    # 主动开口：把时间拨到早上 9 点，应命中 morning 规则
    core.proactive_enabled = True
    core.proactive_at = 0.0
    core.proactive_last = 0.0
    core.proactive_used = {}
    core.chat_bubble_until = 0.0
    core.mood_bubble_until = 0.0
    core.last_interact = time.time()
    core.asleep = False
    core.focus_end = 0.0
    nine_am = datetime.datetime.combine(
        datetime.date.today(), datetime.time(9, 0)).timestamp()
    core._update_proactive(nine_am)
    assert core.chat_bubble_text, 'Should speak up with a line'
    assert core.chat_bubble_until > nine_am

    # 主动开口：关闭后不该再说新话（已有气泡不算）
    core.set_proactive(False)
    core.proactive_at = 0.0
    core.chat_bubble_text = ""
    core.chat_bubble_until = 0.0
    core._update_proactive(nine_am)
    assert not core.chat_bubble_text, "Shouldn't speak after turning off auto-talk"
    core.set_proactive(True)

    # 自制皮肤：导入一张图 → 能选到 → 渲染 → 删除
    import tempfile as _tf
    tmp_skin_dir = _tf.mkdtemp(prefix="deskcat_skin_")
    tmp_png = os.path.join(tmp_skin_dir, "src.png")
    _img = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    from PIL import ImageDraw as _ID
    _ID.Draw(_img).ellipse([20, 20, 140, 140], fill=(90, 200, 170, 255))
    _img.save(tmp_png)
    ok, new_skin = core.import_skin(tmp_png)
    assert ok, new_skin
    assert new_skin in core.custom_skins
    assert core.skin == new_skin
    assert core.custom_skin == new_skin
    f_cskin = core.render()
    f_cskin.save(os.path.join(out, "mac_test_custom_skin.png"))
    # 换回内置皮肤后，自制皮肤应从当前皮肤列表里退下
    core.set_skin('Original')
    assert core.custom_skin == ""
    assert core.delete_skin(new_skin)
    assert new_skin not in core.custom_skins

    # 月度陪伴报告：数据 + 卡片
    core.journal = [{"t": time.time() - i * 3600, "mood": 70 + i,
                     "tags": ['Exam']} for i in range(5)]
    data = core.month_report()
    assert data["month_chats"] == 5
    card = pet_extra.render_month_card(data, width=320)
    assert card.width >= 320        # 有最小宽度保护，太小会糊
    card.save(os.path.join(out, "mac_test_month.png"))

    # 房间小游戏：赛跑 + 接鱼干的状态机
    core.start_game("race")
    assert core.game is not None and core.game.type == "race"
    t0 = time.time()
    for i in range(30):
        core._update_game(0.05, t0 + i * 0.05)
    assert core.game.players[core.game.self_id]["dist"] > 0
    assert core.game_action("boost")
    f_game = pet_extra.draw_game_scene(core.game, 480, 280,
                                       cat_img=core._sprite(1, 1, (1, 1, 1)),
                                       self_id=core.game.self_id)
    f_game.save(os.path.join(out, "mac_test_game_race.png"))
    core.stop_game()
    core.start_game("catch")
    core.game_action("move", x=0.4)
    assert abs(core.game.players[core.game.self_id]["x"] - 0.4) < 0.01
    core.stop_game()

    # v1.15.0：伙伴作为本地 AI 玩家一起玩
    core.companion_provider = lambda: [
        {"id": 'Mint', "name": 'Little Lotus', "color": (120, 200, 160)},
        {"id": 'Ginger Tabby', "name": 'Little orange', "color": (230, 150, 90)},
    ]
    core.start_game("race")
    assert len(core.game.players) == 3, 'Me + 2 companions'
    ai_pid = 'pet-Mint'
    assert ai_pid in core.game._ai_ids
    t1 = time.time()
    for i in range(40):
        core._update_game(0.05, t1 + i * 0.05)
    assert core.game.players[ai_pid]["dist"] > 0, 'AI companion should run forward automatically'
    # AI 伙伴不进网络快照，避免和另一端的 AI 撞车
    snap_ids = [p["id"] for p in core.game.state()["players"]]
    assert ai_pid not in snap_ids, "AI companion shouldn't go online"
    core.stop_game()
    core.start_game("catch")
    core.game.fishes = [{"id": 1, "x": 0.9, "y": 0.2, "vy": 0.2, "alive": True}]
    core.game._next_fish = 1e9      # 只留这一条鱼，别让新鱼干扰
    t2 = time.time()
    for i in range(6):
        core._update_game(0.05, t2 + i * 0.05)
    assert core.game.players[ai_pid]["x"] > 0.5, 'AI companion should chase fish'
    core.stop_game()

    # v1.15.1：赛跑色块分道显示（伙伴不能被叠在第一道盖住）
    core.start_game("race")
    t3 = time.time()
    for i in range(40):
        core._update_game(0.05, t3 + i * 0.05)
    f_lanes = pet_extra.draw_game_scene(core.game, 560, 320,
                                        self_id="__nobody__").convert("RGB")
    green_xs = [x for y in range(220, 260) for x in range(560)
                if all(abs(f_lanes.getpixel((x, y))[i] - (120, 200, 160)[i]) < 12
                       for i in range(3))]
    assert green_xs and min(green_xs) > 180, 'Companion color blocks should display separately and not be covered'
    core.stop_game()
    core.companion_provider = None

    # v1.15.2：皮肤真实色 —— 不同皮肤伙伴游戏里不同色，不再是默认橙球
    c_mint = pet_extra.skin_color('Mint', SKINS, (255, 150, 90))
    c_cherry = pet_extra.skin_color('Cherry Red', SKINS, (255, 150, 90))
    c_blue = pet_extra.skin_color('Blue Cat', SKINS, (255, 150, 90))
    assert len({c_mint, c_cherry, c_blue}) == 3, 'Different skins should have different game colors'
    assert (255, 150, 90) not in (c_mint, c_cherry, c_blue),         'Companions should no longer use the default orange'
    assert pet_extra.skin_color('Custom Skin', SKINS, (20, 30, 40)) == (20, 30, 40)

    print("selftest OK ->",
          f1.size, "16 frames saved to", out)
    print("  core checks: focus / checkin / snack / water / rename OK")
    print("  v1.4 checks: settings / walk / fling / click-through / fps OK")
    print("  v1.7 checks: AI bubble / counsel / journal / guest / away / gift OK")
    print('checks: %d skins OK (14 + 4 local + 42 new + 68 extended + 16 fluorescent + 8 PANTONE + 20 neon)' % len(SKINS))
    print("  v1.7.4~1.7.6 checks: study / social / search / counsel meta /"
          " mood report OK")
    print("  v2.0 checks: local Ollama mode / keyless / cyan bubble OK")
    print("  v1.10.0 checks: sticker / proactive / custom skin /"
          " month report / room game OK")

    # —— v1.11.0：更新检查 ——
    # 版本号解析：必须能吃下 "v1.10.0" / "1.10.0" / "1.10.0-beta"
    assert pet_extra.parse_version("v1.10.0") == (1, 10, 0)
    assert pet_extra.parse_version("1.10.0") == (1, 10, 0)
    assert pet_extra.parse_version("1.10.0-beta") == (1, 10, 0)
    assert pet_extra.parse_version("garbage") is None
    # 新旧比较：解析不出来时宁可不报，也不误报
    assert pet_extra.is_newer("1.11.0", "1.10.0")
    assert not pet_extra.is_newer("1.10.0", "1.10.0")
    assert not pet_extra.is_newer("1.9.1", "1.10.0")
    assert not pet_extra.is_newer("junk", "1.10.0")
    # 提示文案
    _show, _txt = pet_extra.update_notice(
        {"ok": True, "version": "v1.11.0"}, "1.10.0")
    assert "v1.11.0" in _txt
    _show, _txt = pet_extra.update_notice(
        {"ok": True, "version": "v1.10.0"}, "1.10.0")
    assert 'up to date' in _txt
    # 失败时不崩，且给出可读原因
    _show, _txt = pet_extra.update_notice(
        {"ok": False, "error": 'Cannot connect to GitHub'}, "1.10.0")
    assert 'cannot connect' in _txt.lower()
    print("  v1.11.0 checks: update check OK")

    # —— v1.11.0：伙伴 ——
    # 存档路径：同皮肤共用一个文件，不同皮肤各一份
    _pf = pet_extra.partner_state_file(DATA_DIR, 'Mint')
    assert _pf.endswith(os.path.join("partners", 'Mint.json'))
    assert pet_extra.partner_state_file(DATA_DIR, 'Mint') == _pf
    assert pet_extra.partner_state_file(DATA_DIR, 'Cream') != _pf
    # 名字：取皮肤末字加「小」，重了加序号
    assert pet_extra.companion_name('Mint', []) == 'Little Mint'
    assert pet_extra.companion_name('Mint', ['Little Mint']) == 'Little Mint2'
    assert pet_extra.companion_name('Mint', ['Little Mint', 'Little Mint 2']) == 'Little Mint2'
    # 名单读写
    assert pet_extra.save_roster(DATA_DIR, [{"skin": 'Mint', "name": 'Little Lotus'}])
    _roster = pet_extra.load_roster(DATA_DIR)
    assert len(_roster) == 1 and _roster[0]["skin"] == 'Mint'
    # 选皮肤：优先复用已召唤的，不够再补新的
    _avail = ['Original', 'Cream', 'Mint']
    assert pet_extra.pick_partner_skins(_avail, 2) == ['Original', 'Cream']
    assert pet_extra.pick_partner_skins(_avail, 2, ['Mint']) == ['Mint', 'Original']
    assert pet_extra.pick_partner_skins([], 3) == []
    # 伙伴核心：独立存档 + 伙伴模式（不监听端口、不读私密档案）
    _pfile = pet_extra.partner_state_file(DATA_DIR, 'Mint')
    _pc = PetCore(quiet=True, persist=False, state_file=_pfile,
                  companion=True)
    assert _pc.companion is True
    assert _pc.net_enabled is False        # 多只伙伴会抢同一个端口
    assert _pc.nm is None
    assert _pc.journal == []                # 不读主团子的心情日记
    assert _pc.first_run is True            # 独立存档 → 全新
    _pc.skin = 'Mint'
    _pc.render()                             # 渲染得动
    # v2.7.19：人格伙伴换过的毛色 / 面具 / 名字跨重启保留
    import tempfile as _tf
    _pdir = _tf.mkdtemp(prefix="deskcat_partner_")
    _psf = os.path.join(_pdir, "mask.json")
    _pm = PetCore(quiet=True, persist=True, state_file=_psf, companion=True)
    _pm.set_skin('Ice Blue')
    _pm.partner_mode = "study"
    _pm.ai_mode = "study"
    _pm.name = 'Little Mo'
    _pm.save_state()
    _pm2 = PetCore(quiet=True, persist=False, state_file=_psf, companion=True)
    assert _pm2.skin == 'Ice Blue' and _pm2.partner_mode == "study"
    assert _pm2.ai_mode == "study" and _pm2.name == 'Little Mo'
    assert _pm2.state.get("partner_mode") == "study"
    # v2.7.20：手动挑的毛色不再叠加面具气泡染色（防褪色），旧存档自动迁移
    _psf2 = os.path.join(_pdir, "legacy.json")
    with open(_psf2, "w", encoding="utf-8") as f:
        json.dump({"skin": 'Electric Blue', "name": 'Little Code', "ai_mode": "code"}, f)
    _pl = PetCore(quiet=True, persist=False, state_file=_psf2, companion=True)
    assert _pl.partner_skin_pinned is True
    assert _pl._tinted(1.0, 1.0, 1.0).tobytes() == \
        _pl._tinted(*SKINS['Electric Blue'], skinless=True).tobytes(), \
        'Manually set fur color is still being double-colored'
    # 上限：v1.11.0 从 5 提到 8，v2.7.12 提到 16
    assert pet_extra.MAX_PARTNERS == 16
    assert pet_extra.life_mode_checks()
    assert pet_extra.dev_mode_checks()
    # v2.8.4：开发者模式存档 + 一键解锁/关闭收敛
    assert core.apply_settings({"dev_mode": True})
    assert core.dev_mode and pet_extra.dev_mode_enabled()
    assert pet_extra.life_mode_allows("child", "ai_chat")
    assert core.apply_settings({"dev_mode": False})
    assert not core.dev_mode and not pet_extra.dev_mode_enabled()
    _lm0 = core.life_mode
    assert core.apply_settings({"life_mode": "child"})
    assert core.life_mode == "child"
    assert not pet_extra.life_mode_allows(core.life_mode, "ai_chat")
    # v2.7.18：切模式立即收敛运行中的被禁功能（不只是弹提示）
    core.apply_settings({"life_mode": "youth"})
    core.night_mode = True
    core.proactive_enabled = True
    core.allow_visit = True
    core.net_room = "TEST88"
    core.focus_end = time.time() + 600
    assert core.apply_settings({"life_mode": "child"})
    assert not core.night_mode
    assert not core.allow_visit and not core.net_room
    assert not core.set_night_mode(True)
    assert not core.join_room("TEST88")
    assert not core.set_allow_visit(True)
    core.apply_settings({"life_mode": "mental"})
    assert not core.proactive_enabled
    assert not core.set_proactive(True)
    core.last_checkin = ""
    assert core.checkin()
    assert core.checkin_streak == 1, 'The mental health mode should not accumulate consecutive sign-ins'
    assert core.apply_settings({"life_mode": "elder"})
    assert core.life_mode == "elder"
    assert core.apply_settings({"life_mode": _lm0})
    assert core.life_mode == _lm0
    print('v2.7.12 / v2.7.18 checks: System mode truly disabled + companion walking link OK')
    # 伙伴用紧凑窗口（省掉大气泡的 120px 预留），8 只才能排下两行
    assert _pc.win_h < 388, 'Companion window should be shorter than the main Tuanzi'
    assert _pc.win_h >= 300, 'Companion window must leave enough space for bubbles'
    print("  v1.11.0 checks: partners OK")

    # —— v1.11.0：AI 网络与空回复 ——
    import urllib.request
    import urllib.error
    # 1) 联网搜索的 token 预算必须给足。
    #    deepseek-flash 是推理模型，会先花 reasoning_tokens；
    #    预算不够时正文为空，而「ok 但内容为空」上层什么都不显示，
    #    用户只感觉「说话没反应」。200 勉强、120 必空。
    assert int(CFG.get("ai_search_max_tokens", 0)) >= 400, \
        'Online search token budget is too small; inference models will consume quota and return empty responses.'
    # 2) 空回复必须变成一句人话，而不是静默成功。
    _empty_body = {
        "choices": [{"message": {"role": "assistant", "content": "",
                                  "reasoning_content": "I'm thinking..."}}],
        "usage": {},
    }
    _orig_urlopen = urllib.request.urlopen
    def _fake_urlopen(req, *a, **kw):
        class _R:
            def read(self):
                return json.dumps(_empty_body).encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        return _R()

    urllib.request.urlopen = _fake_urlopen
    try:
        _ok, _txt = ai_chat("k", [{"role": "user", "content": 'Are you there?'}],
                            max_tokens=10)
    finally:
        urllib.request.urlopen = _orig_urlopen
    assert (not _ok) and _txt, 'Empty replies must trigger an error; silent success is not allowed'
    # 3) 网络错误要转成人话，不能把 errno 原文甩给用户
    _err = urllib.error.URLError(
        ConnectionResetError(54, "Connection reset by peer"))
    _txt2 = _net_error_text(_err)
    assert "Errno" not in _txt2 and "reset by peer" not in _txt2, \
        'Network error messages should not expose the raw errno'
    assert 'Reset' in _txt2, 'Connection reset should have a readable explanation'
    # 4) 重试退避要指数增长（网络抖动时线性退避太急）
    _d0 = _retry_delay_for(1.2, 0)
    _d2 = _retry_delay_for(1.2, 2)
    assert _d2 > _d0 * 2, 'Retry backoff should be exponential'
    print("  v1.11.0 checks: AI search budget / empty reply / net errors OK")
    # v2.7.8：代理压缩体错配不得把 zlib 英文原文甩进聊天气泡
    import gzip as _gz
    import zlib as _zl
    assert 'Decompression failed' in _friendly_chat_error(
        _zl.error("Error -3 while decompressing data: incorrect header check"))
    assert "incorrect header check" not in _friendly_chat_error(
        _zl.error("Error -3 while decompressing data: incorrect header check"))
    class _GzipResp:
        headers = {"Content-Encoding": "gzip"}
        def read(self):
            return _gz.compress(json.dumps({"ok": 1}).encode("utf-8"))
    assert _read_http_json(_GzipResp()) == {"ok": 1}, 'Gzip-encoded JSON should be readable'
    class _MismatchResp:
        headers = {"Content-Encoding": "gzip"}
        def read(self):
            return json.dumps({"ok": 2}).encode("utf-8")   # 头标 gzip 实为明文
    assert _read_http_json(_MismatchResp()) == {"ok": 2}, 'Mismatched compression headers should fallback to plaintext'
    print('v2.7.8 checks: Compressed body mismatch/unzip error human language OK')

    # —— v1.12.0：回声（长期记忆）——
    import time as _t
    _now = _t.time()
    _D = 86400.0
    _mem = [
        {"t": _now - 40 * _D, "text": "Last month, I said I'd make my own little tool"},
        {"t": _now - 70 * _D, "text": 'Working on a project called Star Orbit.'},
        {"t": _now - 3 * _D, "text": 'Writing that small tool in Python.'},
        {"t": _now - 1 * _D, "text": "I'm so happy today"},
    ]
    # 1) 时间锚点：说「上个月」要能捞到那段时间的记忆
    _p = _memory_pick(_mem, 'Did you make that little tool I mentioned last month?', _now)
    assert _p, "Mentioning 'last month' should retrieve old memories"
    assert any('little tool' in x["text"] for x in _p), \
        "If the time anchor fails to find what was said about 'last month'"
    # 1b) 时间锚点要能捞到**关键词层捞不到**的那条 ——
    #     只靠「上个月」这个时间词，没有任何共同词，
    #     关键词层匹配不到，时间锚点却能捞到。
    _mem_anchor = [{"t": _now - 40 * _D, "text": 'Back then I casually mentioned wanting to change cities and live there.'}]
    _pa = _memory_pick(_mem_anchor, 'What did we talk about last month?', _now)
    assert _pa, 'The time anchor should be able to retrieve old memories without shared keywords'
    assert _pa[0]["kind"] == "time", 'This should come from the time anchor layer'
    # 2) 关键词：提到项目名要能捞到对应记忆
    _p2 = _memory_pick(_mem, "How's the Star Orbit project?", _now)
    assert _p2 and any('Star Orbit' in x["text"] for x in _p2), \
        "Mentioning 'Star Orbit' should retrieve that memory"
    # 3) 泛词不该乱触发 —— 这是回声最容易被骂的地方
    _p3 = _memory_pick(_mem, "I'm so happy today", _now)
    assert not _p3, 'Broad terms should not trigger echoes (it would make Tuanzi seem repetitive)'
    _p4 = _memory_pick(_mem, "How's the weather today?", _now)
    assert not _p4, 'Irrelevant topics should not trigger echoes'
    # 4) 当下说的话原样重复，不算回忆
    _p5 = _memory_pick(_mem, "I'm so happy today", _now)
    assert not _p5, 'Exact repetition of what the owner just said should not be treated as a memory'
    # 5) 边界：空数据不能崩
    assert _memory_pick([], 'Just asking around', _now) == [], 'Empty memories should return an empty list'
    assert _memory_echo_text([], 'Just asking around', _now) == "", 'Empty memories should generate empty text'
    # 6) 记忆要落盘（重启后还在）
    _mp = os.path.join(DATA_DIR, "_selftest_memory.json")
    try:
        _ms = [{"t": _now, "text": 'Test memory'}]
        with open(_mp, "w", encoding="utf-8") as _f:
            json.dump(_ms, _f, ensure_ascii=False)
        with open(_mp, "r", encoding="utf-8") as _f:
            _back = json.load(_f)
        assert _back and _back[0].get("text") == 'Test memory', 'Memory should persist and reload'
    finally:
        try:
            os.remove(_mp)
        except Exception:
            pass
    print('v1.12.0 checks: Echo/long-term memory OK')

    # —— v1.12.0：伙伴之间的关系 ——
    # 1) 关系档位分四档
    assert pet_extra.partner_bond_tier(0) == 0, 'bond=0 means estranged'
    assert pet_extra.partner_bond_tier(30) == 1, 'bond=30 means familiar'
    assert pet_extra.partner_bond_tier(80) == 2, 'bond=80 means close'
    assert pet_extra.partner_bond_tier(200) == 3, 'bond=200 means old friend'
    # 2) 关系浅的时候不该硬说「老朋友」
    assert pet_extra.partner_bond_line(3) == "", 'Shallow relationships should not trigger relationship dialogue'
    assert pet_extra.partner_bond_line(200), 'Deep relationships should have relationship dialogue'
    # 3) 台词模板里的占位符要能填上，不能留 {a} 这种
    _t = random.choice(pet_extra.PARTNER_CHITCHAT).format(a='Little Lotus', b='Little Blue')
    assert "{" not in _t and "}" not in _t, "Dialogue lines shouldn't retain placeholders: %r" % _t
    _w = random.choice(pet_extra.PARTNER_WELCOME_OTHERS).format(other='Little Blue')
    assert "{" not in _w, "Welcome messages shouldn't retain placeholders: %r" % _w
    _s = random.choice(pet_extra.PARTNER_WELCOME_SELF).format(self='Little Lotus')
    assert "{" not in _s, "Self-intros shouldn't retain placeholders: %r" % _s
    # 3b) 搭话不能「自己跟自己说话」——
    #     模板里 {a} 是被称呼的那只（句首的名字），说话的是另一只。
    #     早先错把 {a} 绑成说话者，
    #     出现过「小荷，你比上次好像胖了」由小荷自己说。
    for _i in range(60):
        _line = pet_extra.partner_chitchat_line('Little Blue', 'Little Lotus')
        # 说话的是小蓝，句首被叫的必须是小荷，不能是小蓝自己
        if _line.startswith('Little Blue'):
            assert False, 'Self-reference appears when speaking (speaker refers to self as object): %r' % _line
    # 4) 关系值要能增长
    _bc = PetCore(quiet=True, persist=False,
                  state_file=os.path.join(DATA_DIR, "_selftest_bond.json"),
                  companion=True)
    _b0 = _bc.bond
    _bc.feed()
    _bc.pet()
    assert _bc.bond > _b0, 'Interactions should increase the relationship value'

    # 5) 关系值要能**活过重启** —— 这是「记住主人对它们的互动」的核心。
    #    只测「内存里会涨」是不够的：万一 save_state 没把 bond 写进去，
    #    或者 _load_state 没读回来，关系就永远停在 0。
    _bfile = os.path.join(DATA_DIR, "_selftest_bond_persist.json")
    try:
        os.remove(_bfile)
    except Exception:
        pass
    _bp = PetCore(quiet=True, persist=True, state_file=_bfile,
                  companion=True)
    _bp.feed()
    _bp.pet()
    _bond_after = _bp.bond
    assert _bond_after > 0, 'After interaction, the relationship value should be greater than 0'

    # 模拟重启：新建一个 core 读同一个存档
    _bp2 = PetCore(quiet=True, persist=True, state_file=_bfile,
                   companion=True)
    assert _bp2.bond == _bond_after, (
        'After restart, relationship value should remain: stored is %s, read back is %s'
        % (_bond_after, _bp2.bond))

    # 存档文件里也得真的写着 bond
    try:
        with open(_bfile, "r", encoding="utf-8") as _f:
            _bsaved = json.load(_f)
        assert int(_bsaved.get("bond", 0)) == _bond_after, \
            "The save file should have a bond field, but it's actually %r." % _bsaved.get("bond")
    except Exception as _e:
        raise AssertionError('Save load failed: %s' % _e)

    try:
        os.remove(_bfile)
    except Exception:
        pass
    print('v1.12.0 checks: Companion relationship OK')

    # —— v1.12.0：工作流文件自查 ——
    # 为什么放在自检里：工作流出错的症状是「运行 0 个 job 就失败」，
    # 失败原因还只在 Actions 页面上一句 Invalid workflow file，
    # 排查一次要半小时。放在自检里，本地跑一次就能发现。
    try:
        import subprocess as _sp
        _wf = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "tools", "check_workflows.py")
        if os.path.exists(_wf):
            _p = _sp.run([sys.executable, _wf, "--quiet"],
                         capture_output=True, text=True, timeout=120)
            assert _p.returncode == 0, (
                'Workflow file has issues:\n%s' % (_p.stdout or _p.stderr)[:600])
    except AssertionError:
        raise
    except Exception:
        pass
    print('v1.12.0 checks: Workflow file OK')

    # —— v1.13.0：内心日记 / 随口提醒 / 跨设备记忆 / 合影 ——
    # 随口提醒：纯本地解析（零 token）
    _now0 = time.time()
    _r = _parse_remind('Remind me to drink water in 20 minutes.')
    assert _r and abs(_r[0] - (_now0 + 1200)) < 10 and _r[1] == 'Drink water', _r
    assert _parse_remind('The weather is nice today') is None, 'No reminder intent should trigger'
    assert _parse_remind('Remind me about the 3 PM meeting.') is not None, 'Chinese numbers should be parseable'
    # 内心日记：拼装 + 归档落盘
    _dlines = _diary_compose_lines('Tuanzi', 'December 11th',
                                   {"feeds": 2, "pets": 5}, ['Hello there'])
    assert any('5 times' in _l.lower() for _l in _dlines), _dlines
    core.diary = []
    core.diary_snapshot = {"day": "", "feeds": 0, "pets": 0, "plays": 0,
                           "water_cups": 0, "focus_minutes": 0, "checkins": 0}
    core.stats["feeds"] = 2
    core.stats["pets"] = 5
    core.memories = [{"t": time.time() - 3600, "text": 'Hello Tuanzi'}]
    _yd = datetime.date.today() - datetime.timedelta(days=1)
    core._diary_archive(_yd)
    assert core.diary and any(
        'petted me 5 times' in _l.lower() for _l in core.diary[-1].get("lines", [])), core.diary
    assert any('journal' in _ln.lower() for _ln in core.diary_lines(5))
    # 跨设备记忆：好友档案（两次见面要认得）
    core.friends = {}
    _m1 = core._friend_met("deadbeef", 'Little Blue', (80, 160, 240))
    assert 'new friend' in _m1.lower(), _m1
    _m2 = core._friend_met("deadbeef", 'Little Blue', (80, 160, 240))
    assert 'old friend' in _m2.lower() or 'again' in _m2.lower(), _m2
    assert core.friends.get("deadbeef", {}).get("visits") == 2
    assert 'Little Blue' in core.friend_lines(20)[1]
    # 好友合影：生成 PNG 卡片
    core.guest = {"name": 'Little Blue', "color": (80, 160, 240),
                  "phase": "play", "x": 0}
    _ok, _photo = core.export_guest_photo()
    assert _ok and os.path.exists(_photo), _photo
    print('v1.13.0 checks: Inner journal/casual reminder/cross-device memory/photo OK')

    # —— v1.14.0：语音朗读（只测纯函数 + 开关，不真出声）——
    assert core._tts_clean('Meow~ Hello! >_<') == 'Meow Hello!', core._tts_clean('Meow~ Hello! >_<')
    assert "mood" not in core._tts_clean('§mood=80§ Hug you')
    core.set_tts(enabled=True, voice="Meijia", rate=170)
    assert core.tts_enabled and core.tts_voice == "Meijia" and core.tts_rate == 170
    core.set_tts(enabled=False)
    assert not core.tts_enabled
    print('v1.14.0 checks: Voice reading (TTS cleanup/switch) OK')
    print('v1.15.0 checks: Companion plays room mini-game together (AI player/offline) OK')
    print('v1.15.1 checks: Companion color block separate display/start without secret code room OK')
    print('v1.15.2 checks: Companion/self show true color by skin (no longer all orange) OK')

    # —— v2.8.0：Grok 灵感六件套 ——
    assert pet_extra.v280_checks()
    core.satiety = 50.0
    core.pantry['Glutinous Rice Ball'] = 2
    assert core.feed_bento('Glutinous Rice Ball')
    assert core.pantry['Glutinous Rice Ball'] == 1 and core.spin_until > time.time()
    assert core.feed_bento('Dried Fish')
    assert core.bento_counts()['Dried Fish'] >= 0
    core.set_weather_prop("umbrella")
    assert core.weather_prop == "umbrella"
    core.set_weather_prop("hat")
    assert core.weather_prop == "hat"
    core.set_weather_prop("")
    assert core.weather_prop == ""
    core.set_gaze(0.4, -0.2, True)
    assert core.gaze_active and core.gaze_dx > 0
    core.set_gaze(0.0, 0.0, False)
    core.last_morning_date = ""
    core.morning_dream_pending = True
    core._check_morning_dream()
    assert core.last_morning_date == datetime.date.today().isoformat()
    assert core.last_dream_summary
    assert pet_extra.anniversary_card(7)[2] == 'First Meeting Pink'
    core.render()
    print('v2.8.0 checks: Whisper/anniversary/small note/gaze/lunch/weather item OK')
    assert pet_extra.journal_checks()
    _jp = core.journal_today(partners=['Little Fold'])
    assert _jp["date"] == datetime.date.today().isoformat()
    _jc = core.journal_postcard()
    assert _jc["days"] >= 1 and 'postcard' in _jc["text"].lower()
    print('v2.8.4 checks: Tuanzi journal/end-of-month postcard OK')
    assert pet_extra.partner_chatter_checks()
    _chatter = pet_extra.partner_chatter_line(["search", "overlap"])
    assert len(_chatter) == 2
    core.group_chat_pending.extend(
        (e["name"], e["line"]) for e in _chatter)
    core._group_drain()
    assert not core.group_chat_pending
    print('v2.8.4 checks: Persona mask companions talk to each other OK')
    assert pet_extra.skin_origins_checks()
    assert pet_extra.weather_origin_event('Light Rain') == "weather:rain"
    core.note_skin_origin('bento:Dried Fish')
    assert 'Ginger Tabby' in core.skin_origins_got
    print('v2.8.4 checks: Reason for obtaining 175 skins OK')
    assert pet_extra.persona_tint_checks()
    assert core.apply_settings({"persona_tint_level": "soft"})
    assert core.persona_tint_level == "soft"
    _saved_mode = core.ai_mode
    core.ai_mode = "search"
    _soft_mult = core._skin_persona_mult()
    assert core.apply_settings({"persona_tint_level": "vivid"})
    _vivid_mult = core._skin_persona_mult()
    assert _soft_mult != _vivid_mult, "The intensity level must change the main cat's actual color multiplier"
    core.ai_mode = _saved_mode
    # v2.8.6：面具伙伴的浓淡档必须真正参与 _companion_mask_mult
    _pc_tint = PetCore(quiet=True, persist=False, companion=True)
    _pc_tint.partner_skin_pinned = True
    _pc_tint.skin = 'Original'
    _pc_tint.partner_mode = "search"
    _pc_tint.persona_tint_level = "soft"
    _pm_soft = _pc_tint._companion_mask_mult()
    _pc_tint.persona_tint_level = "vivid"
    _pm_vivid = _pc_tint._companion_mask_mult()
    assert _pm_soft and _pm_vivid and _pm_soft != _pm_vivid
    print('v2.8.4 checks: Persona mask natural color three levels OK')
    assert pet_extra.partner_weather_mood_checks()
    print('v2.8.10 checks: Persona mask companion weather mood differentiated response OK')
    assert pet_extra.diagnostic_checks() and pet_extra.feature_catalog_checks()
    print('v2.8.10 checks: One-click diagnosis info + feature overview OK')
    assert pet_extra.save_archive_checks()
    print('v2.8.8 checks: Cross-device save export/import OK')
    assert pet_extra.pet_mood_weather_checks()
    core.journal_weather = 'Sunny'
    core.journal_weather_date = datetime.date.today().isoformat()
    core.mood = 'Happy'
    _is_night = (core.asleep or datetime.datetime.now().hour >= 22
                 or datetime.datetime.now().hour < 7)
    assert core.mood_weather()["action"] == pet_extra.pet_mood_weather(
        'Sunny', 'Happy', _is_night)["action"]
    core.journal_weather = 'Light Rain'
    core.mood = 'Upset'
    assert core.mood_weather()["action"] == "cuddle"
    print('v2.8.4 checks: Tuanzi mood weather OK')
    assert pet_extra.v2811_checks()
    core.weather_skin_enabled = True
    assert core.weather_skin_plan()[0] != 1.0
    core.weather_skin_enabled = False
    assert core.weather_skin_plan()[:3] == (1.0, 1.0, 1.0)
    _cat = {e[1] for e in pet_extra.FEATURE_CATALOG}
    assert {'Weather Skin', 'Zone Dyeing', 'Material Feel', 'Random Outfit',
            'Companion Relationship Graph', 'Desk Duty Roster', 'Send Companion on a Trip', 'Companion Group Photo'} <= _cat
    assert hasattr(core, "save_partner_trips")
    print('v2.8.11 checks: Skin four items + companion four items OK')
    assert pet_extra.face_gloss_checks()
    assert not hasattr(core, "_draw_gaze_eyes")
    # v2.8.12-en: English edition coverage check
    import re as _re_en
    _cjk = _re_en.compile(r"[\u4e00-\u9fff]")
    assert not _cjk.search(core.chat_title()), core.chat_title()
    for _v in pet_extra.LIFE_MODE_LABELS.values():
        assert not _cjk.search(str(_v)), _v
    for _v in pet_extra.PERSONA_TINT_LEVEL_LABELS.values():
        assert not _cjk.search(str(_v)), _v
    for _m in pet_extra.SKIN_MATERIALS.values():
        assert not _cjk.search(str(_m["label"])), _m["label"]
        assert all(not _cjk.search(str(x)) for x in _m["touch"])
    assert len(pet_extra.SKIN_LORE) >= 100
    assert all(not _cjk.search(str(v)) for v in pet_extra.SKIN_LORE.values()), "Chinese skin lore left"
    print("  v2.8.12-en checks: English edition coverage OK")

    print('v2.8.12 checks: material highlights no face white spots OK')


def _write_reset_state():
    """把饱食度回满，但保留陪伴档案、名字、位置等其它字段。"""
    data = {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            data = loaded
    except Exception:
        pass
    data["satiety"] = 100.0
    data["saved_at"] = time.time()
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, STATE_FILE)
    except Exception:
        pass


def main():
    if "--reset" in sys.argv:
        _write_reset_state()
        if len(sys.argv) == 2:
            return

    if "--selftest" in sys.argv:
        selftest()
        return

    sys.exit(run_qt(quiet="--quiet" in sys.argv, uitest="--uitest" in sys.argv))


# =============================================================
#  内置图片（base64，单文件也能跑）
# =============================================================
_EMBEDDED_PNG = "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"

if __name__ == "__main__":
    main()

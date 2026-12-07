#!/usr/bin/env python3
"""端到端验证桌宠本地模式：用 pet_mac.ai_chat 走真实 Ollama 接口。"""
import sys, json, urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import pet_mac

BASE = pet_mac.CFG["local_base_url"]     # http://127.0.0.1:11434/v1
MODEL = pet_mac.CFG["local_model"]       # qwen2.5:3b

print("=== 1. Ollama 服务与模型列表 ===")
with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as r:
    tags = json.loads(r.read().decode())
names = [m["name"] for m in tags.get("models", [])]
print("已装模型:", names)
assert any(n.startswith(MODEL.split(":")[0]) for n in names), "模型未就绪"

print("\n=== 2. 桌宠 ai_chat 走本地模式（OpenAI 兼容接口）===")
messages = [
    {"role": "system", "content": pet_mac.AI_LOCAL_SYSTEM},
    {"role": "user", "content": "用一句话跟团子打个招呼吧"},
]
ok, reply = pet_mac.ai_chat(
    "ollama", messages, model=MODEL, base_url=BASE,
    temperature=0.9, max_tokens=80, timeout=60)
print("ok =", ok)
print("reply =", str(reply)[:300])
assert ok, "桌宠本地模式调用失败: " + str(reply)
assert str(reply).strip(), "回复为空"

print("\n=== 3. 本地模式免 Key 状态 ===")
c = pet_mac.PetCore.__new__(pet_mac.PetCore)
c.ai_key = ""
c.ai_model = pet_mac.CFG["ai_model"]
c.ai_base_url = pet_mac.CFG["ai_base_url"]
c.local_base_url = BASE
c.local_model = MODEL
c.ai_mode = "chat"
c.overlap_mode = ""
c.search_mode = False
c.chat_key_mode = True
c.hint = lambda x: None
c._chat_bubble = lambda text, secs=None: print("  气泡:", text)
c.save_state = lambda: None
c.set_ai_mode("local")
print("ai_mode =", c.ai_mode, "| chat_key_mode =", c.chat_key_mode,
      "| title =", c.chat_title())
assert c.ai_mode == "local" and c.chat_key_mode is False
print("\nALL OK — 本地模式端到端验证通过")

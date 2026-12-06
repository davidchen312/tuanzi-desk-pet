#!/usr/bin/env python3
"""给 pet_mac.py 注入 local（本地 Ollama 免 Key）模式，气泡改淡青色。"""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "pet_mac.py"
s = SRC.read_text(encoding="utf-8")


def rep(old, new, count=1):
    global s
    n = s.count(old)
    assert n >= count, "未找到锚点(出现%d次): %s" % (n, old[:70])
    s = s.replace(old, new, count)


# 1) 说明头
rep("    · AI 聊天：接 DeepSeek API，团子按角色人设回复，头顶冒回复气泡\n",
    "    · AI 聊天：接 DeepSeek API，团子按角色人设回复，头顶冒回复气泡\n"
    "    · 本地模式（v2.0）：接本机 Ollama，免 API Key、不联网，气泡淡青色\n")

# 2) 配置项：本地 Ollama 的地址 / 模型 / 回复长度
rep('    "ai_model": "deepseek-chat",\n',
    '    "ai_model": "deepseek-chat",\n'
    '    # —— v2.0 本地模式（Ollama，OpenAI 兼容接口）——\n'
    '    "local_base_url": "http://127.0.0.1:11434/v1",\n'
    '    "local_model": "qwen2.5:3b",\n'
    '    "local_max_tokens": 220,\n')

# 3) 本地模式系统提示词（沿用团子人设，强调本地离线）
rep('# AI 聊天：团子的系统提示词（人设出自「角色设定.md」）\n',
    '# v2.0 本地模式：沿用团子人设，说明自己跑在本机 Ollama 上\n'
    'AI_LOCAL_SYSTEM = (\n'
    '    "你是「团子」，一只住在 macOS 桌面上的糯米团子小猫桌宠，"\n'
    '    "现在运行在「本地模式」：你由主人电脑上的 Ollama 在本地驱动，"\n'
    '    "不联网、不需要任何 API Key，聊天内容只留在本机。\n"\n'
    '    "性格：呆萌、黏人、小傲娇、容易满足，说话软乎乎的。\n"\n'
    '    "说话规则：回复短，1~2 句、不超过 60 字，全程中文；"\n'
    '    "像小猫一样，偶尔「喵～」和颜文字；"\n'
    '    "不要 Markdown、列表、代码；永远喜欢主人。"\n'
    ')\n\n'
    '# AI 聊天：团子的系统提示词（人设出自「角色设定.md」）\n')

# 4) 状态校验：两处模式白名单加 local
rep('        if self.ai_mode not in ("chat", "counsel", "study", "social",\n'
    '                                "power"):\n',
    '        if self.ai_mode not in ("chat", "counsel", "study", "social",\n'
    '                                "power", "local"):\n')
rep('        if ai_mode not in ("chat", "counsel", "study", "social", "power"):\n',
    '        if ai_mode not in ("chat", "counsel", "study", "social", "power",\n'
    '                           "local"):\n')

# 5) 本地地址/模型：从 ai.json 读取，允许用户在设置里改
rep('        self.ai_base_url = str(ai_cfg.get("base_url", "") or CFG["ai_base_url"])\n',
    '        self.ai_base_url = str(ai_cfg.get("base_url", "") or CFG["ai_base_url"])\n'
    '        self.local_base_url = str(ai_cfg.get("local_base_url", "")\n'
    '                                or CFG["local_base_url"])\n'
    '        self.local_model = str(ai_cfg.get("local_model", "")\n'
    '                              or CFG["local_model"])\n')

# 6) local 模式下聊天不需要 Key
rep('        self.chat_key_mode = not self.ai_key\n',
    '        self.chat_key_mode = (not self.ai_key) and self.ai_mode != "local"\n')

# 7) set_ai_mode：白名单 + 提示 + 本地模式免 Key
rep('        if mode not in ("chat", "counsel", "study", "social", "power"):\n',
    '        if mode not in ("chat", "counsel", "study", "social", "power",\n'
    '                        "local"):\n')
rep('        self.ai_mode = mode\n        if self.overlap_mode == mode:\n',
    '        self.ai_mode = mode\n'
    '        # v2.0：本地模式免 Key；切回联网模式且无 Key 时恢复 Key 引导\n'
    '        self.chat_key_mode = (not self.ai_key) and mode != "local"\n'
    '        if self.overlap_mode == mode:\n')
rep('        elif mode == "power":\n'
    '            self.hint("权限模式开啦，帮你开 App 查文件")\n'
    '            self._chat_bubble("小助手上线，开 App 查文件都交给我～", 4.5)\n',
    '        elif mode == "power":\n'
    '            self.hint("权限模式开啦，帮你开 App 查文件")\n'
    '            self._chat_bubble("小助手上线，开 App 查文件都交给我～", 4.5)\n'
    '        elif mode == "local":\n'
    '            self.hint("本地模式开啦，免 Key、不联网")\n'
    '            self._chat_bubble("我在你电脑里喵～ 不用 Key 也不用联网～", 4.5)\n')

# 8) toggle_local 方法
rep('    def toggle_social(self):\n',
    '    def toggle_local(self):\n'
    '        """v2.0：本地 Ollama 模式开关（气泡淡青色，免 Key）。"""\n'
    '        self.set_ai_mode("chat" if self.ai_mode == "local" else "local")\n'
    '        if not self.muted and self.on_beep:\n'
    '            self.on_beep("reply")\n\n'
    '    def toggle_social(self):\n')

# 9) chat_title
rep('        elif self.ai_mode == "power":\n            base = "团子小助手 · 完全权限"\n',
    '        elif self.ai_mode == "power":\n            base = "团子小助手 · 完全权限"\n'
    '        elif self.ai_mode == "local":\n            base = "和团子聊天 · 本地模式"\n')

# 10) welcome_lines：local 分支放在 elif self.ai_key 之前
rep('        elif self.ai_key:\n',
    '        elif self.ai_mode == "local":\n'
    '            lines = ["团子：喵～ 本地模式开啦，不用 Key 也不用联网！",\n'
    '                     "（本地模式：我跑在你电脑上的 Ollama 里，"\n'
    '                     "聊天内容只留在本机；先在设置里装好 Ollama 并下载模型喵～）"]\n'
    '        elif self.ai_key:\n')

# 11) _ai_worker：local 分支
rep('            elif mode == "power":\n'
    '                system = AI_POWER_SYSTEM\n'
    '                max_tokens = int(CFG["power_max_tokens"])\n'
    '                hist = self.ai_power_history\n',
    '            elif mode == "power":\n'
    '                system = AI_POWER_SYSTEM\n'
    '                max_tokens = int(CFG["power_max_tokens"])\n'
    '                hist = self.ai_power_history\n'
    '            elif mode == "local":\n'
    '                system = AI_LOCAL_SYSTEM\n'
    '                max_tokens = int(CFG["local_max_tokens"])\n'
    '                hist = self.ai_history\n')

# 12) _ai_worker 调用：local 用本地地址/模型，Key 用占位符（Ollama 不校验）
rep('            else:\n'
    '                ok, reply = ai_chat(self.ai_key, messages,\n'
    '                                    model=(CFG["ai_search_model"] if searching\n',
    '            elif mode == "local":\n'
    '                ok, reply = ai_chat(\n'
    '                    "ollama", messages, model=self.local_model,\n'
    '                    base_url=self.local_base_url,\n'
    '                    temperature=CFG["ai_temperature"],\n'
    '                    max_tokens=max_tokens,\n'
    '                    timeout=CFG["ai_timeout"])\n'
    '            else:\n'
    '                ok, reply = ai_chat(self.ai_key, messages,\n'
    '                                    model=(CFG["ai_search_model"] if searching\n')

# 13) 气泡颜色：local 淡青色
rep('        elif self.search_mode:\n            bubble_rgb = (222, 238, 255)\n',
    '        elif self.ai_mode == "local":\n'
    '            bubble_rgb = (214, 244, 240)   # v2.0：本地模式淡青色气泡\n'
    '        elif self.search_mode:\n            bubble_rgb = (222, 238, 255)\n')

# 14) _ai_drain：local 用普通聊天历史（else 分支已覆盖），但提示错误时给本地专属指引
rep('            else:\n'
    '                self._chat_log("团子：呜……%s" % reply)\n'
    '                self._chat_bubble("喵？连不上…")\n',
    '            elif mode == "local" and not ok:\n'
    '                self._chat_log("团子：呜……连不上本地模型（%s）"\n'
    '                               % reply)\n'
    '                self._chat_log(\n'
    '                    "（本地模式排错：确认 Ollama 已启动，"\n'
    '                    "终端运行 ollama serve；再运行 ollama pull %s 下载模型；"\n'
    '                    "设置里可改本地地址和模型名）" % self.local_model)\n'
    '                self._chat_bubble("喵？本地模型没连上…")\n'
    '            else:\n'
    '                self._chat_log("团子：呜……%s" % reply)\n'
    '                self._chat_bubble("喵？连不上…")\n')

# 15) 右键菜单：本地模式项
rep('            act_social = QAction("社交模式", m)\n',
    '            act_local = QAction("本地模式（Ollama·免Key）", m)\n'
    '            act_local.setCheckable(True)\n'
    '            act_local.setChecked(core.ai_mode == "local")\n'
    '            act_local.triggered.connect(toggle_local)\n'
    '            m.addAction(act_local)\n\n'
    '            act_social = QAction("社交模式", m)\n')

# 16) Qt 层 toggle_local 包装
rep('    def toggle_study():\n        core.toggle_study()\n',
    '    def toggle_local():\n'
    '        core.toggle_local()\n'
    '        if chat is not None:\n'
    '            chat.setWindowTitle(core.chat_title())\n\n'
    '    def toggle_study():\n        core.toggle_study()\n')

# 17) 设置面板下拉加选项
rep('            mode_box.addItem("权限模式", "power")\n',
    '            mode_box.addItem("权限模式", "power")\n'
    '            mode_box.addItem("本地模式（Ollama·免Key）", "local")\n')
rep('                 "power": 4}.get(core.ai_mode, 0))\n',
    '                 "power": 4, "local": 5}.get(core.ai_mode, 0))\n')

# 18) 设置面板加本地地址/模型输入框
rep('            ai_form.addRow("重叠模式（v1.9.3，气泡变紫）", overlap_box)\n',
    '            ai_form.addRow("重叠模式（v1.9.3，气泡变紫）", overlap_box)\n'
    '            local_url_edit = QLineEdit(core.local_base_url)\n'
    '            local_url_edit.setPlaceholderText("http://127.0.0.1:11434/v1")\n'
    '            ai_form.addRow("本地模型地址", local_url_edit)\n'
    '            local_model_edit = QLineEdit(core.local_model)\n'
    '            local_model_edit.setPlaceholderText("qwen2.5:3b")\n'
    '            ai_form.addRow("本地模型名", local_model_edit)\n')

# 19) 设置保存：本地配置写入 ai.json
rep('                    "overlap_mode": overlap_box.currentData(),\n'
    '                    "allow_visit": allow_check.isChecked(),\n',
    '                    "overlap_mode": overlap_box.currentData(),\n'
    '                    "allow_visit": allow_check.isChecked(),\n'
    '                    "local_base_url": local_url_edit.text().strip(),\n'
    '                    "local_model": local_model_edit.text().strip(),\n')

# 20) apply_settings 消费本地配置
rep('        if overlap_mode != self.overlap_mode:\n'
    '            self.overlap_mode = overlap_mode\n'
    '            self.state["overlap_mode"] = overlap_mode\n'
    '            changed = True\n',
    '        if overlap_mode != self.overlap_mode:\n'
    '            self.overlap_mode = overlap_mode\n'
    '            self.state["overlap_mode"] = overlap_mode\n'
    '            changed = True\n'
    '        local_url = str(values.get("local_base_url", "") or "").strip()\n'
    '        if local_url and local_url != self.local_base_url:\n'
    '            self.local_base_url = local_url\n'
    '            cfg = _ai_load_config()\n'
    '            cfg["local_base_url"] = local_url\n'
    '            _ai_save_config(cfg)\n'
    '            changed = True\n'
    '        local_model = str(values.get("local_model", "") or "").strip()\n'
    '        if local_model and local_model != self.local_model:\n'
    '            self.local_model = local_model\n'
    '            cfg = _ai_load_config()\n'
    '            cfg["local_model"] = local_model\n'
    '            _ai_save_config(cfg)\n'
    '            changed = True\n')

# 21) 气泡颜色注释补充
rep('        # 辅导粉 / 搜索蓝 / 学习绿 / 社交橘 / 权限淡黄 / 重叠淡紫 气泡（与 Windows 版一致）\n',
    '        # 辅导粉 / 搜索蓝 / 学习绿 / 社交橘 / 权限淡黄 / 重叠淡紫 / 本地淡青 气泡\n')

SRC.write_text(s, encoding="utf-8")
print("已注入 local 模式，文件大小", len(s))

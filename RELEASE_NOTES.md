## 团子桌宠 v2.8.1

修正小叠等人格伙伴的残留褪色隐患；取消眼睛白点，改为身体朝光标方向轻轻倾斜。

### 变更
- **小叠褪色隐患修复**：`_skin_persona_mult()` 现在同样尊重 `partner_skin_pinned`（衣橱手动选色后不再把面具气泡倍率混进精灵缓存键）；换色时同步清空 `_sprite_cache` 避免旧色残影；`PetCore` 读取存档时允许 `overlap` / `search` 两种面具 `ai_mode`，不再被重置为 `chat`。小叠（「电光紫」）等手动选色伙伴恢复鲜亮本色。
- **眼神跟随改为身体倾斜**：移除鼠标靠近时眼部的白色高光点，改为身体与位置朝光标方向轻微倾斜（幅度略加大），更自然不突兀；光标停在头顶不动跳起来拍的行为保留。
- **Windows 端自检补齐**：修复 v2.8.0 新增代码在 Win 平台暴露的 `_safe_bool`、`walk_lean`/`walk_bob`、`snacks`、`stop_walk`、`datetime` 缺失，Win 打包 CI 全绿。

### 现有功能（v2.8.0）
- 梦话与晨间说梦、相遇纪念日手写卡片 + 4 款纪念皮肤（共 175 款）、桌边小纸条、跟着光标的眼神、便当菜单（最爱糯米团转圈）、天气小道具（雨伞 / 雪帽）。
- 人格伙伴换肤永久保留 + 防褪色、四种系统模式真禁用、17 位里世界人格、天气预报模式、一键更新。

### 安装
- **macOS arm64（Apple Silicon）**：`TuanziPet-2.8.1-macOS-arm64.dmg`
- **macOS x64（Intel）**：`TuanziPet-2.8.1-macOS-x64.dmg`
- **Windows**：推荐 MSI / 绿色版（免证书）；MSIX 需先装 `TuanziPet-Cert.cer` 到「受信任人」。

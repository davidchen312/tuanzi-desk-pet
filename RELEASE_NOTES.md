## 团子桌宠 v1.16.0 · 多厂商 AI Key 版

以前团子的 AI 聊天只能填 DeepSeek 的 Key。这一版起，**OpenAI / 通义千问 / 智谱 GLM / Kimi** 的 Key 都能用，在设置里选一下服务商就行。

### ✨ 新增

**支持 5 家 AI 服务商（都走 OpenAI 兼容接口）**

| 服务商 | 申请地址 | 默认模型 |
|---|---|---|
| DeepSeek（原有） | platform.deepseek.com | deepseek-chat |
| OpenAI | platform.openai.com/api-keys | gpt-4o-mini |
| 通义千问（阿里云百炼） | bailian.console.aliyun.com | qwen-plus |
| 智谱 GLM | open.bigmodel.cn | glm-4.7-flash |
| Kimi（月之暗面） | platform.moonshot.cn | moonshot-v1-8k |

- **macOS**：设置 →「AI 服务商」下拉选择，填对应平台的 Key；模型名 / 接口地址可留空用默认，也能手动覆盖。
- **Windows**：右键 →「AI 服务商」子菜单选择，再把该平台的 Key 粘给团子。
- 换服务商时 Key 不通用，会自动清掉旧 Key 并引导重新粘贴。

### 🐛 顺带修的

- 联网搜索用的 `deepseek-flash` 模型 + 专有联网工具只对 DeepSeek 启用；换到其他服务商后降级为该厂商模型的普通对话，不再带专有参数导致报错。
- 错误提示 / 申请引导不再写死 "platform.deepseek.com"，改为显示当前所选服务商。
- 智谱 GLM 的 Key 是 `id.secret` 格式（含点、非 `sk-` 开头），校验规则已放宽支持。

### 🛠 验证

- 两版源码语法检查 + 多厂商逻辑 25/25 断言全过（5 家端点/模型、Key 格式、配置生成与覆盖、未知厂商回退）
- CI 自检：Windows 单测含 `v1.16.0` 多厂商预设断言；macOS 自检全绿

### 📥 下载

| 平台 | 文件 |
|---|---|
| macOS (Apple Silicon) | `TuanziPet-1.16.0-macOS-arm64.dmg` |
| macOS (Intel) | `TuanziPet-1.16.0-macOS-x64.dmg` |
| Windows (msix) | `TuanziPet-1.16.0-x64.msix` |
| Windows (msi) | `TuanziDeskPet-Setup-1.16.0.msi` |
| Windows (免安装) | `TuanziPet-1.16.0-green.zip` |

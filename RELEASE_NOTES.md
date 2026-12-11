## 团子桌宠 v1.12.0 · 回声版

这一版的主题是**「记住你」**——团子开始记得聊过什么，也开始认识彼此了。

### 🐾 伙伴关系

伙伴之间现在会自己聊天了。

- 喂食、摸摸、一起玩都会累积**关系值**
- 四档关系：生疏 → 熟悉 → 亲近 → 老朋友
- 关系深了，伙伴会说出「我们已经是老朋友啦～」这样的话
- 有别的伙伴在场时，它们会互相搭话（「大虎，我们要不要一起去晒太阳」）

> macOS 与 Windows 两端行为一致。

### 💬 回声

团子会记得你们聊过的话。

- 说过的内容会被存下来，之后还能翻出来
- 长期记忆跟着你走，卸载重装也能恢复
- 记忆存在本地，不上传

### 🔧 其他

- Windows 版新增自检与单元测试，CI 打包前必跑
- Windows 与 macOS 统一到一个 Release 页面下载
- 修复：统一发布时会把仓库里遗留的旧版安装包一起传上去

---

**下载**

| 平台 | 文件 |
|---|---|
| macOS (Apple Silicon) | `TuanziPet-1.12.0-macOS-arm64.dmg` |
| macOS (Intel) | `TuanziPet-1.12.0-macOS-x64.dmg` |
| Windows (msix) | `TuanziPet-1.12.0-x64.msix` |
| Windows (msi) | `TuanziDeskPet-Setup-1.12.0.msi` |
| Windows (免安装) | `TuanziPet-1.12.0-green.zip` |

> 装 msix 需要先导入 `TuanziPet-Cert.cer` 到「受信任的根证书颁发机构」。

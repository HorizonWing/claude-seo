# 新手指南：不懂 SEO 也能用 claude-seo

这份指南写给**没有任何 SEO 基础**的使用者。你不需要学习任何 SEO 术语或命令语法——插件已经装进 DeepSeek Harness（DSH），你只要用中文跟 DSH 对话，它自己会调用正确的分析工具，并把结果整理成你能看懂的报告。

## 一、你需要知道的（30 秒版）

- SEO（搜索引擎优化）＝ 让网站在 Google/百度等搜索结果里排得更靠前、被 AI 助手（ChatGPT 等）更容易引用。
- 这个插件做的事情：帮你**体检**网站（找问题）、**排优先级**（先修什么最划算）、**给处方**（具体怎么改）、**跟踪**（修完有没有变好）。
- 你只需要回答两个问题：**“体检哪个网站？”** 和 **“接下来想先解决什么？”**

## 二、第一次使用（只做一次）

在 DSH 对话框里依次输入：

```text
/seo setup      # 初始化运行环境（下载分析依赖，几分钟）
/seo doctor     # 体检环境本身，显示 ready 即就绪
```

之后不需要再运行这两个命令，除非提示环境损坏。

## 三、日常使用：直接说人话

| 你想做什么 | 直接对 DSH 说 |
|---|---|
| 全面体检一个网站 | `帮我全面审计 https://example.com`（或 `/seo-audit https://example.com`） |
| 只查某一个页面 | `分析一下 https://example.com/pricing 这个页面` |
| 只看技术问题（打不开、收录不了） | `对这个站做一次技术 SEO 检查` |
| 看内容写得好不好 | `评估 https://example.com/blog/xxx 的内容质量` |
| 想写新文章 | `给"AI 3D 建模"这个主题生成一份内容大纲` |
| 查关键词 | `围绕"3D 打印服务"帮我找关键词机会` |
| 看任务进度 | `/seo-board on` 打开看板，或在对话里问 `现在有哪些待办任务？` |

看不懂结果就继续追问，比如：

```text
用大白话解释一下"canonical 指向 staging"是什么问题，严重吗？
这些问题里哪些我可以自己改，哪些需要找开发？
把最重要的一件事变成一步步的操作清单。
```

## 四、怎么读审计报告

审计完成后，所有文件都在网站项目旁边的 `{域名}-audit/` 文件夹里：

| 文件 | 是什么 | 你只需要看 |
|---|---|---|
| `FULL-AUDIT-REPORT.md` / PDF / HTML | 完整报告 | 开头的"执行摘要"和健康总分（0-100，越高越好） |
| `ACTION-PLAN.md` | 行动计划 | "Quick Wins（速赢项）"——7 天内能做完、见效最快的事 |
| `SEO-Audit-Report-*.xlsx` | 表格版 | 发给同事或老板用 |

问题严重程度从高到低：**严重(Critical) → 高(High) → 中(Medium) → 低(Low)**。新手先只处理"严重"和"高"，其余以后再说。

图形化查看：在对话里输入 `/seo-board on`，浏览器会打开看板，显示每个项目的健康分、问题数量和任务清单；任务可以标记"进行中/已完成"，状态会记住。

## 五、可能遇到的提示

| 提示 | 意思 | 你要做什么 |
|---|---|---|
| "runtime is not ready, run /seo setup" | 分析环境还没初始化 | 输入 `/seo setup` |
| 读取某个配置文件被拦截 | 安全守卫在工作，防止把密钥读进对话 | 正常现象，改用官方命令即可 |
| "DataForSEO MCP not available" | 某项付费数据没接 | 不影响基础审计；需要实时搜索数据时找管理员开通 |
| 报告里有些英文 | 机器字段（URL、代码、参数名）按规范保留英文 | 正文结论一定是中文 |

## 六、想深入时的学习路径

1. 先把每次审计报告里的术语弄懂（直接问 DSH"XX 是什么意思"）。
2. 需要固定动作时再记命令：完整命令表见仓库 `docs/COMMANDS.md`，或直接问 DSH"seo 有哪些命令"。
3. 想系统学习：按 [dsh/docs/LEARNING-PATH.zh.md](LEARNING-PATH.zh.md) 的 8 周计划，边审自己的网站边学；上游英文文档见 [GitHub README](https://github.com/AgriciDaniel/claude-seo) 与博客 [claude-seo.md/blog](https://claude-seo.md/blog/)；社区教程见 [Skool AI Marketing Hub](https://www.skool.com/ai-marketing-hub)。

## 七、给管理员的提示（非新手可跳过）

- 安装/更新/扩展配置见 [dsh/README.md](../README.md)。
- 报告语言默认中文（由 `CLAUDE_SEO_REPORT_LANG=zh-CN` 控制）；要恢复英文模板，启动 DSH 前设置 `CLAUDE_SEO_REPORT_LANG=en`。

**Coding Agent · ASR · 求职招聘**<br>
[博客](https://guanzhengpm.github.io/)&nbsp;·&nbsp;[Google&nbsp;Scholar](https://scholar.google.com/citations?user=QZ43KEIAAAAJ)&nbsp;·&nbsp;[English](README.en.md)

<div><picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/sky-mobile-dark.svg?v=3">
  <source media="(max-width: 600px)" srcset="assets/sky-mobile.svg?v=3">
  <source media="(prefers-color-scheme: dark)" srcset="assets/sky-dark.svg?v=3">
  <img src="assets/sky.svg?v=3" width="100%" align="top" alt="北京天坛祈年殿、央视总部大楼和中国尊，屋顶上有观星的奶牛猫、写代码的小熊猫和听播客翻译的暹罗猫">
</picture><a href="https://tokscale.ai/u/GuanZhengPM"><picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/tokscale-zh-mobile-dark.svg?v=3">
  <source media="(max-width: 600px)" srcset="assets/tokscale-zh-mobile.svg?v=3">
  <source media="(prefers-color-scheme: dark)" srcset="assets/tokscale-zh-dark.svg?v=3">
  <img src="assets/tokscale-zh.svg?v=3" width="100%" align="top" alt="Coding Agent Token 消耗与模型工具分布 · Tokscale">
</picture></a></div>

### Coding Agent

**[agent-merge](https://github.com/GuanZhengPM/agent-merge)**<br>
让多个 Coding Agent <strong>同时尝试不同的解决方案</strong>，通过实际测试筛选和合并代码，并保留每一次尝试的过程，方便回溯和复用。

**[looongtime-agent](https://github.com/GuanZhengPM/looongtime-agent)**<br>
让 Coding Agent 持续执行复杂的长任务，自动保存进度，<strong>中断后继续执行</strong>，并通过实际测试验证任务是否真正完成。

**[agent-learning-gate](https://github.com/GuanZhengPM/agent-learning-gate)**<br>
帮 Coding Agent 判断<strong>哪些经验值得长期记住</strong>，避免把临时要求当成永久规则、反复尝试失败的方案，并在 Codex、Claude Code、Cursor 等工具间同步个人偏好。

### 实用工具

**[喵星座 · Mewstellation](https://github.com/GuanZhengPM/Mewstellation)**<br>
根据你的 GitHub Star 记录，追踪相关开发者的新作与收藏，结合 GitHub 热榜，推荐你可能感兴趣的项目，并说明推荐理由。

**[纸页简历 · paper-resume](https://github.com/GuanZhengPM/paper-resume)**<br>
一款支持 Agent 协作的本地简历编辑器。导入已有简历，直接编辑正文、自动排版并导出 PDF，也可以让 Agent 帮你修改内容和调整版式。

**[暹罗译本 · interview-transcript-zh-pdf](https://github.com/GuanZhengPM/interview-transcript-zh-pdf)**<br>
一款面向播客、圆桌与深度访谈的 Agent Skill。自动溯源并获取完整文字稿（支持本地长录音 `mlx-whisper` 转写与双向热词保护），修正 ASR 术语错词、保留核心英文词汇，并导出极简黑白 A4 中文 PDF。

### 研究论文

**[KeyASRBench](https://arxiv.org/abs/2611.10852)** &nbsp; <sub>arXiv&nbsp;预印本&nbsp;·&nbsp;2026.11</sub><br>
整体识别准确率相近的 ASR 模型，在关键词识别能力上可能存在显著差异。我们构建了中英双语评测基准，量化这一差距。

**[From Matching Models to Recruiting Agents](https://arxiv.org/abs/2609.04286)** &nbsp; <sub>arXiv&nbsp;预印本&nbsp;·&nbsp;2026.09</sub><br>
系统梳理 AI 招聘从人岗匹配模型、推荐系统到自主招聘 Agent 的技术演进，探讨当 AI 开始执行完整招聘任务时，应该如何重新定义和评估它的能力。

# 来源与许可

feg 的词条来自三类材料：公开的文本规律研究、开源词表、以及实际文稿清理中补充的观察。

## 一、规律依据（不直接取用文本）

| 来源 | 用在哪 |
|---|---|
| 维基百科「AI 生成文的特征」（Wikipedia:Signs of AI writing） | 结构八股、无源引用、破折号与排版类 |
| 朱宥勳的 AI 腔分析 | 对举排比、伪人味、收尾套话 |
| 日常 AI 输出观察与软著材料实际改稿 | 全部条目的人工复核 |

## 二、开源词表（均为 MIT）

| 项目 | 许可 | 取用范围 |
|---|---|---|
| [MrGeDiao/shuorenhua](https://github.com/MrGeDiao/shuorenhua) | MIT | 工程师腔、庸医问诊腔、暴力动作腔、咨询腔、元评论、无源引用、洞见感骨架的条目与判定思路 |
| [LifelongLazyLearner/qu-ai-wei](https://github.com/LifelongLazyLearner/qu-ai-wei) | MIT | 开头复述任务、宣布计划、翻译腔、标点承载结构 |
| [Raymondhou0917/speak-human-tw](https://github.com/Raymondhou0917/speak-human-tw) | MIT | 虚假范围、AI 自我指认、知识截止声明、破折号 |
| [VincentOld/stop-slop-zh](https://github.com/VincentOld/stop-slop-zh) | MIT | 禁用词与禁用结构的分类方式 |
| [pencil20388-eng/stop-slop-zh](https://github.com/pencil20388-eng/stop-slop-zh) | MIT | 中文禁用词表的交叉核对 |
| [hardikpandya/stop-slop](https://github.com/hardikpandya/stop-slop) | MIT | 英文 AI tells 的句子层／结构层划分，仅作分类参考 |

被取用的条目在 JSON 里带 `source` 字段，可以逐条追溯。取用方式是**短语与判定思路**，没有复制上游的说明文字。

## 三、原创收录

以下内容在公开词表里没有对应分类，由本项目整理：

- **DeepSeek 腔 / 霸总腔**（`zh-roleplay-boss`）：这些话术在 2025–2026 年的中文对话模型里快速扩散，公开清单几乎没有系统收录。
- **否定堆叠**（`zh-negation`）中「没有……也没有……」一类，来自软著文档的逐句改稿。
- **伪人味**（`zh-pseudo-human`）中「真做起来才发现」「于是有了这个项目」一类，与常见的「去 AI 味」清单互补。

## 四、如果你要引用本项目

```text
feg (fish eight 股), MIT, https://github.com/heyuan29171/feg
```

按 MIT 许可使用即可，无需额外申请。

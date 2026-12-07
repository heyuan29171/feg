# feg · fish eight 股

中文 AI 八股词表。给 AI 的负面提示词，给文稿的扫描器。

17 类、267 条中文 AI 高频表达，每条带判定方式和改法。词表是唯一事实来源，负面提示词、扫描器、目录都由它生成。

```
lexicon/*.json  ──build.py──▶  dist/negative-prompt.zh.md   ← 直接粘进提示词
                                dist/negative-prompt.zh.txt
                                dist/lexicon.json            ← 给别人当依赖
                                dist/catalog.md              ← 人看的完整目录
```

## 为什么不又一个「去 AI 味 Skill」

GitHub 上已经有一批成熟项目：stop-slop（19k★）、说人话（2.8k★）、去 AI 味（9k★）、speak-human-tw（1.2k★）。它们都是 **Skill 形态**——自然语言规则加改写流程，目标是让人或 agent 把一段文字改到像人写的。

feg 不做改写流程，只做**可被程序消费的词表**：

| | 现有项目 | feg |
|---|---|---|
| 形态 | `SKILL.md` + 自然语言规则 | JSON 词表 + 生成器 |
| 主要用途 | 改写一段文字 | 生成负面提示词、扫描全文、当依赖 |
| 能否接 CI | 需要模型参与 | `scan.py` 直接返回退出码 |
| 判定依据 | 散文式说明 | 每条带正则、级别、理由、改法 |
| 覆盖面 | 以通用句式为主 | 含 DeepSeek 腔、工程师腔、咨询腔、翻译腔 |

可以把它当成这些 Skill 的底层数据：`curl` 一份 `dist/lexicon.json`，接进任何管线的前置检查。

## 快速上手

### 1. 当负面提示词

把 `dist/negative-prompt.zh.txt` 贴进 system prompt：

```text
写中文时，不要出现下列表达：

（这里粘贴 dist/negative-prompt.zh.txt 的内容）

如果必须表达同样的意思，写具体的人、时间、数字和动作，
不要换成另一个同义词。
```

`dist/negative-prompt.zh.md` 是带分类说明的版本，适合给人看。

### 2. 扫描文稿

```bash
python tools/scan.py 用户手册.md
python tools/scan.py 材料/ --min-severity high
python tools/scan.py 材料/ --json > hits.json
python tools/scan.py 手册.docx          # 需要可选安装 python-docx
```

输出：

```text
材料/手册.md:12:10 [high] 连接过渡 · 值得注意的是
    值得注意的是 ← 替读者判断「这句重要」。重要不重要，读者读了自然知道。

共 3 处：高 2 · 中 1 · 低 0
```

默认命中 `high` 时退出码为 1，可直接接 CI：`--fail-on high`。

### 3. 当依赖

```bash
# 直连
curl -O https://raw.githubusercontent.com/heyuan29171/feg/main/dist/lexicon.json

# 国内可用的 CDN
curl -O https://cdn.jsdelivr.net/gh/heyuan29171/feg@main/dist/lexicon.json
```

结构：

```json
{
  "name": "feg",
  "version": "0.1.0",
  "categories": [
    {
      "id": "zh-connective",
      "name": "连接过渡",
      "summary": "……",
      "items": [
        {
          "id": "conn-notably",
          "pattern": "值得注意的是",
          "type": "literal",
          "severity": "high",
          "why": "替读者判断「这句重要」。",
          "fix": "删掉四个字，直接写那句话。"
        }
      ]
    }
  ]
}
```

`type` 为 `literal` 时 `pattern` 是纯文本；为 `regex` 时是 Python 正则，另带人类可读的 `label`。

## 收录标准

只收**在模型输出里密度显著高于人类写作**的表达。

- 不收客服腔、自媒体腔、网络流行语。那是体裁和平台问题，不是 AI 指纹。
- 不收「重要」「提升」这类常用词——它们只在高密度时才有意义，属于另一个维度。
- `high`：出现即改，几乎不可能用得恰当。
- `medium`：多半要改，需要结合上下文。
- `low`：提醒。常见于正常写作，靠人判断。
- `fix` 只给方向，不提供「同义词替换表」。把「说白了」换成「坦白讲」不算改。

## 否定类：不换词，改结构

`不用` / `不需要` / `无需` / `无须` / `毋须` / `不必` 是同一条规则的六种写法，词表收成一条（`neg-synonym-family`），换任何一个都会命中。

真正的判定标准是结构：**主句说完，后面是否挂了一个不增加信息的否定分句**（`neg-clause-after-main`）。

> 支持批量导入，不需要写脚本。
> 界面只有三个按钮，没有多余功能。

这两句的后半截都没有新事实。改法只有删掉、改成正面事实、整句重写三种，不是换词。完整判例和十组改写对照见 [docs/negation.md](docs/negation.md)。

确实要保留的否定（条件、警告）在该行加 `feg:ignore`，扫描器会跳过这一行：

```markdown
没有备份时不要删除 window.db。 <!-- feg:ignore -->
```

## 目录结构

```
feg/
├─ lexicon/              17 个 JSON，唯一事实来源
├─ dist/                 生成物，不要手改
│  ├─ negative-prompt.zh.md
│  ├─ negative-prompt.zh.txt
│  ├─ lexicon.json
│  └─ catalog.md
├─ tools/
│  ├─ build.py           词表 → dist
│  └─ scan.py            扫描 md / txt / docx
├─ tests/                词表校验 + 派生文件一致性 + 扫描用例
├─ docs/SOURCES.md       每条依据的出处与许可
└─ VERSION
```

## 维护

```bash
python tools/build.py          # 生成 dist/
python tools/build.py --check  # 检查 dist/ 是否最新（CI 用）
python -m unittest discover -s tests
```

加词条：改 `lexicon/*.json` → 跑 build → 跑测试。分类顺序在 `tools/build.py` 的 `CATEGORY_ORDER` 里。

## 已知局限

- 正则会误杀。`进一步`、`然而`、`破折号` 在正常中文里也常见，所以给了 `low`。
- 只覆盖简体中文，且只认表达，不认作者。命中多不等于 AI 写的，只说明该段读起来像模板。
- 词表是举例，不是边界。换个字做同一个动作，仍然算命中。

## 来源

判定依据包括维基百科「AI 生成文的特征」、朱宥勳的 AI 腔分析，以及几个 MIT 许可的开源词表。逐条出处见 [docs/SOURCES.md](docs/SOURCES.md)。

DeepSeek 腔、霸总腔一类（「这话我记下了」「睡吧，我守着」）目前没有公开词表，是原创收录。

## 许可

MIT。词条是短语，不构成对上游文本的复制；上游项目、许可和取用范围记录在 [docs/SOURCES.md](docs/SOURCES.md)。

# feg · fish eight 股

给中文文稿做风格复核。附可复用词表和提示词，不判断作者是人还是模型。

词表有 17 类、267 条候选表达，带匹配方式和改法。默认扫描只提示两种需要上下文才能成立的段落问题；若要看全部词条匹配，用 `--profile lexicon`。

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
参考下面的表达检查文章，不把它们当作禁词：

（这里粘贴 dist/negative-prompt.zh.txt 的内容）

连着几个抽象承诺或反复套用同一结构时，写清楚动作、依据和适用条件。
专业术语和有实质区别的对照保留。没有事实依据时不编数字，也不只换同义词。
```

`dist/negative-prompt.zh.md` 是带分类说明的版本，适合给人看。

### 2. 扫描文稿

```bash
python tools/scan.py 用户手册.md
python tools/scan.py 材料/ --json
python tools/scan.py 用户手册.md --profile lexicon
python tools/scan.py 手册.docx                 # 需要可选安装 python-docx
```

默认 `editorial` 看两种现象：

- `zh-hollow`：同一句按“抽象立意、抽象动作、抽象成果”依次堆三层。例：“以精细化运营为抓手，打通协同体系，打造智能服务生态。”只出现“闭环”或“协同”不报。
- `zh-contrast`：相邻两句反复用“不是……而是……”抬高结论，而且对照双方都抽象。实际的技术对照和条件说明不报。

扫描按段落复核。附近有可识别的量化结果、出处或具体行为时，会少报一些；这不等于已经验证了这些事实。跳过行内代码、Markdown 围栏和引用块中的示例。`--profile lexicon` 保留原来的逐条词表扫描，适合人工找线索，不建议把每个命中都改掉。

两个模式都支持 `--json`、`--category` 和 `--fail-on`。默认有 `high` 提示时退出码为 1；老流水线若仍需要逐词扫描，请显式加 `--profile lexicon`。只做带提示的人工检查可用 `--fail-on none`。

### 3. 网页、演示稿和 PDF

```bash
python tools/scan.py 报告.html 答辩.pptx --json
python tools/scan.py 论文.pdf --exclude-references
python tools/scan.py 文稿.md --exclude-quotes --exclude-code --config feg.json
```

HTML 和 PPTX 只用 Python 标准库。PDF 另装 `pypdf`，Word 另装 `python-docx>=1.1`。图片里的文字请先用 OCR 提取。读文件失败或配置无效时，命令返回 2，错误写入标准错误流。

- DOCX 扫描正文、表格、页眉和页脚。合并单元格按实际段落读取，共用页眉页脚只扫描一次。JSON 的 `part` 表示正文、页眉或页脚，`paragraph` 是该部分内的段落序号，`in_table` 标记表格内文字。段落序号包含空段落，和排版后的页码不同。
- 纯文本和 HTML 默认按 UTF-8 或带 BOM 的 UTF-16 读取。旧版 Windows 导出的中文文件如出现解码错误，可加 `--encoding gb18030`。输入路径不存在、明确指定的文件格式不支持或没有可扫描文件时返回 2。重复传入同一路径只扫描一次。扫描目录时跳过符号链接和 Office 临时文件。
- HTML 读取静态正文，按文本块起始行定位。会跳过脚本、样式、模板和常见隐藏标签。页面依赖脚本或外部样式时，结果可能与浏览器显示不同。
- PPTX 按放映顺序读取文本框和表格，略过演讲备注。JSON 的 `slide` 表示幻灯片序号。
- PDF 按提取出的文本行扫描，JSON 的 `page` 表示页码。分栏和断行可能影响匹配。PPTX 和 PDF 的列号均相对于当前文本行。
- `--exclude-quotes` 跳过单行引号内容和引用块。`--exclude-code` 跳过行内代码和 HTML 代码块。Markdown 围栏代码默认跳过。
- `--exclude-references` 识别独占一行的“参考文献”“引用文献”“References”及“Bibliography”。Markdown 和 HTML 标题可在同级或更高级标题处恢复扫描，普通文本标题会跳过其后全部内容。

项目配置示例 `feg.json` 如下。

```json
{
  "allow": ["操作系统底层逻辑课程"],
  "ignore_ids": ["conn-notably"],
  "terms": [
    {"text": "暂定名称", "severity": "high", "why": "交稿前填入已确认的项目名称。"}
  ]
}
```

`allow` 遮住允许的原文并保留列号。`ignore_ids` 忽略整条规则。`terms` 只匹配原文，默认级别为 medium。两种扫描模式均会检查项目词条。单独检查项目词条可加 `--category custom`。

### 4. 离线网页和 MCP

下载 [offline.html](dist/offline.html) 并在本地打开，粘贴文稿后点“扫描文稿”。点击结果可选中原句中的对应文字。这个单文件页面使用逐词模式，数据留在浏览器中。上下文复核请用命令行或 MCP。

在虚拟环境中安装 `python -m pip install "mcp>=1.12,<3"`。在支持 stdio 的客户端中填入解释器和脚本的绝对路径，例如下方配置。

```json
{
  "mcpServers": {
    "feg": {
      "command": "D:/code/program/feg/.venv/Scripts/python.exe",
      "args": ["D:/code/program/feg/tools/mcp_server.py"]
    }
  }
}
```

工具 `scan_text` 接收 `text` 和可选的 `profile`，默认按上下文复核。可将 `exclude_quotes`、`exclude_code`、`exclude_references` 分别设为 false 关闭额外过滤。每次最多接收 10 万字符，返回总数和前 300 条结果。客户端只能提交文字，不能指定文件路径。

### 5. 当依赖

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

词表记录常见写作习惯；本项目没有做足以用它判断作者的标注或校验。

- 不收客服腔、自媒体腔、网络流行语。那是体裁和平台问题，不是 AI 指纹。
- 不收「重要」「提升」这类常用词——它们只在高密度时才有意义，属于另一个维度。
- `high`：优先复核。旧词表模式的级别是词条标签，不是上下文结论。
- `medium`、`low`：按语境决定，不能据词定性。
- `fix` 只给方向，不提供「同义词替换表」。把「说白了」换成「坦白讲」不算改。

## 否定类：不换词，改结构

以下规则属于 `--profile lexicon` 的逐词线索，默认 `editorial` 不会因为单个否定词直接报错。

`不用` / `不需要` / `无需` / `无须` / `毋须` / `不必` 是同一条规则的六种写法，词表收成一条（`neg-synonym-family`），逐词模式里换任何一个都会命中。

真正的判定标准是结构：**主句说完，后面是否挂了一个不增加信息的否定分句**（`neg-clause-after-main`）。

> 支持批量导入，不需要写脚本。
> 界面只有三个按钮，没有多余功能。

第二句后半截只作评价。第一句若在解释操作门槛，信息有用，可以写“在导入页上传 CSV 即可批量导入”。是否修改要看原文意图，不是把“不需要”换成同义词。完整判例和十组改写对照见 [docs/negation.md](docs/negation.md)。

确实要保留的否定（条件、警告）在该行加 `feg:ignore`，扫描器会跳过这一行：

```markdown
没有备份时不要删除 window.db。 <!-- feg:ignore -->
```

## 目录结构

```
feg/
├─ lexicon/              17 个 JSON，词表来源
├─ dist/                 生成物，不要手改
│  ├─ negative-prompt.zh.md
│  ├─ negative-prompt.zh.txt
│  ├─ lexicon.json
│  ├─ offline.html
│  └─ catalog.md
├─ tools/
│  ├─ build.py           词表 → dist
│  ├─ mcp_server.py      stdio 服务
│  └─ scan.py            扫描文稿
├─ tests/                词表校验 + 派生文件一致性 + 扫描用例
├─ docs/SOURCES.md       每条依据的出处与许可
└─ VERSION
```

## 维护

```bash
python tools/build.py          # 生成 dist/
python tools/build.py --check  # 检查 dist/ 是否最新（CI 用）
python -m unittest discover -s tests
# 安装 Playwright 后可用本机 Edge 断网验证网页
python tests/check_browser.py msedge
```

加词条：改 `lexicon/*.json` → 跑 build → 跑测试。分类顺序在 `tools/build.py` 的 `CATEGORY_ORDER` 里。

## 已知局限

- 逐词模式会误报；默认模式更保守，也会漏掉变体。只覆盖简体中文的部分结构，不能推断作者身份。
- 不核验引用、数字或结论本身，也不能自动判断术语是否恰当。

## 来源

判定依据包括维基百科「AI 生成文的特征」、朱宥勳的 AI 腔分析，以及几个 MIT 许可的开源词表。逐条出处见 [docs/SOURCES.md](docs/SOURCES.md)。

DeepSeek 腔、霸总腔一类（「这话我记下了」「睡吧，我守着」）目前没有公开词表，是原创收录。

## 许可

MIT。词条是短语，不构成对上游文本的复制；上游项目、许可和取用范围记录在 [docs/SOURCES.md](docs/SOURCES.md)。

# obsidian-wiki-plus 中文使用说明（不会编程也能照做）

这是一个**只读的检查程序**，用来看你的 Obsidian 笔记库有没有毛病：页顶字段缺不缺、
每条事实有没有出处、页面之间该连的连没连。

它**不会改你的库**：只读，报告写到库外面。下面所有命令都在 Windows 的 PowerShell 里跑，
2026-11-30 在一台 Windows 电脑上逐条跑过，贴的都是真实输出。

---

## 一、这是什么（两句话）

- 它是原版 [obsidian-wiki](https://github.com/Ar9av/obsidian-wiki)（MIT）的增强版，
  多了一个命令 `lint-plus`：照**你自己写的规则文件**检查整个库，30 项检查都能开关。
- 它只读你的笔记，不写、不改；有毛病它列清单，改不改、怎么改，你自己定。

---

## 二、Windows 上一步一步装

### 第 0 步：先装两样东西（只装一次）

1. **Python**（3.9 或更新）：打开 https://www.python.org/downloads/ ，下载安装，
   安装第一页**一定要勾上 `Add python.exe to PATH`**。
2. **Git**：打开 https://git-scm.com/download/win ，一路下一步装完。

**看到什么算成功**：关掉所有窗口，重新开一个 PowerShell（键盘 `Win` + `X`，点「终端」或
「Windows PowerShell」），输入下面两行，各能看到版本号：

```powershell
python --version
git --version
```

### 第 1 步：给它一个单独的「房间」

不要装进系统 Python，装到自己一个文件夹里，以后删起来干净：

```powershell
python -m venv "$env:USERPROFILE\obsidian-wiki-plus"
```

**看到什么算成功**：没有红字报错，等几秒回到提示符。
（会在 `C:\Users\你的用户名\obsidian-wiki-plus` 建一堆文件，正常，别手动改。）

### 第 2 步：装

```powershell
& "$env:USERPROFILE\obsidian-wiki-plus\Scripts\python.exe" -m pip install "git+https://github.com/GFX-NN/obsidian-wiki-plus.git"
```

**看到什么算成功**：最后几行里有

```
Successfully built obsidian-wiki-plus
Successfully installed obsidian-wiki-plus-2026.11.9
```

（等一两分钟，它在下载和编译。**不要**输入 `pip install obsidian-wiki-plus`：
这个包没有放到 PyPI 上，那样会报
`ERROR: Could not find a version that satisfies the requirement obsidian-wiki-plus (from versions: none)`。）

**喜欢 uv 的话**，两行等价：

```powershell
uv venv "$env:USERPROFILE\obsidian-wiki-plus"
uv pip install --python "$env:USERPROFILE\obsidian-wiki-plus\Scripts\python.exe" "git+https://github.com/GFX-NN/obsidian-wiki-plus.git"
```

看到 `+ obsidian-wiki-plus==2026.11.9` 就算成功。

### 第 3 步：验一下

```powershell
& "$env:USERPROFILE\obsidian-wiki-plus\Scripts\obsidian-wiki.exe" --version
```

**看到什么算成功**：

```
obsidian-wiki 2026.11.9
```

那个数字是你装到的版本；`0.0.0+dev` 是旧版本的毛病，现在不会了。
再跑一次 `... obsidian-wiki.exe lint-plus --help`，能看到 `--report`、`--json`、`--only`
这些开关，说明装对了。

**以后更新**：把第 2 步那条命令后面加上 ` -U` 再跑一遍就行
（`pip install -U "git+https://github.com/GFX-NN/obsidian-wiki-plus.git"`）。

---

## 三、怎么跑（一条命令）

在 PowerShell 里，一条命令检查一整个库：

```powershell
& "$env:USERPROFILE\obsidian-wiki-plus\Scripts\obsidian-wiki.exe" lint-plus "D:\我的库"
```

（把 `D:\我的库` 换成你的库文件夹，引号要留着，路径里有中文、空格都不怕。）

**规则从哪来**：默认有一套通用规则，不写配置也能先跑一次。想按你的库定规矩，就在库的
根目录建一个 `.obsidian-wiki-plus.yaml`，怎么写在 `README_PLUS.md` 的 Config 一节，
或者参考同目录的 `presets\business-research.zh.yaml`。

**想要一份能一条条勾着改的清单**，加 `--report`，路径必须在库**外面**：

```powershell
& "$env:USERPROFILE\obsidian-wiki-plus\Scripts\obsidian-wiki.exe" lint-plus "D:\我的库" --report "D:\待修.md"
```

看到 `待修清单已写入：D:\待修.md` 就算成功。写库里会被直接拒绝：

```
error: 拒绝写：--report 指向库里面（…\我的库\待修.md）。报告要写到库外面。
```

**只看某一组 / 关掉某一项**（多试几次不会改库，随便跑）：

```powershell
... lint-plus "D:\我的库" --only B7,B8      # 只看「逐条表核对」「漏列」
... lint-plus "D:\我的库" --skip E28        # 不查敏感信息
```

---

## 四、结果怎么看

先看一张表（真实输出，库里有 1 条毛病时）：

```
obsidian-wiki-plus lint-plus  库：D:\我的库
页数：3　跑：22 项　跳过：8 项　用时：0.02s

项  组  检查项                                  条数
----------------------------------------------------------
A1  甲  必须字段（字段名可映射）                0
...
C14 丙  按页面类型必须有的段落                  1
----------------------------------------------------------
合计：1 条

--- 明细（每项最多 10 条，全量用 --report 出 Markdown）---
C14 项目/示例项目.md:1  type: 项目 的页缺「风险表」这一段
```

怎么读：

- **`条数` 是 0 就是没毛病**，不是「没查」；下面那行「跳过」才是没查的项。
- 「明细」里每条都写清**哪个文件、第几行、哪里不对、怎么改**，照着改就行。
- 数字大不代表坏了，先看是哪一项，再看那一项是不是你库的规矩定得太紧（规矩可以改）。

30 项分成五组，每组用一句白话：

| 组 | 查什么（白话） | 数字大了要做什么 |
|---|---|---|
| 甲 A1–A6 | 页顶字段缺不缺、链接有没有歧义、有没有空段落、目录页有没有过期、章节链接对不对 | **要修**：都是硬毛病 |
| 乙 B7–B13 | 你正文里每条事实有没有对应的「逐条表」行、出处有没有快照和原文摘句、摘句是不是原文里连续的一段、有没有判断词没标「推断」 | **要修**：这是「有没有出处」的底账 |
| 丙 C14–C17 | 每种页面该有的段落写了没、页顶字段的取值合不合规矩、关系字段是不是链接、该复查的到期没 | **要修**：照明细补段落、补链接 |
| 丁 D18–D22 | 页面之间的连接：出链太少、孤岛、只靠一条线连着的两坨、名字老被提到却没这页 | **要修**（D22 除外，见下） |
| 戊 E23–E30 | 跟别的规则文件对不对得上、页顶字段走样、双向关系只写一边、过时页、敏感信息、外部死链、有没有人核过 | **要修**；E29（外部网址死链）默认不跑 |

两条特别的：

- **`D22 该连没连` 只是建议，不算错**：它只提示「这两页老被一起提到，可能该连一下」，
  **不会**让退出码变成 1。
- **`E29 外部网址死链` 默认关着**（要联网，慢）。想查加 `--check-urls`；连不上网一律算
  「不知道」，不算死链。

**退出码**（给脚本、给 AI 看的）：

| 码 | 意思 |
|---|---|
| 0 | 没有要修的东西 |
| 1 | 有要修的东西（D22 的建议不算） |
| 2 | 跑不起来：配置写错、库路径不对、报告路径指到库里 |

给 AI 或者别的程序读，加 `--json`（想让人也能读就再加 `--pretty`）：

```powershell
... lint-plus "D:\我的库" --json --pretty
```

里面最要紧的几项：`total` 一共多少条、`counts` 每一项多少条、`findings` 每一条的
`check`（哪一项）、`page`（哪个文件）、`line`（第几行）、`message`（哪里不对）、
`snippet`（原文）、`fix`（怎么改），`checks_run` / `checks_skipped`（跑了哪些、跳过哪些）。

---

## 五、常见报错和怎么办

**`ERROR: Could not find a version that satisfies the requirement obsidian-wiki-plus (from versions: none)`**
你装了 PyPI 上的包，可这个包没在 PyPI 上。用第二节第 2 步那条带
`git+https://github.com/GFX-NN/obsidian-wiki-plus.git` 的命令。

**`obsidian-wiki 2026.11.9 is installed but setup has never been run.`**
新装第一次跑会有这一行，它只是提醒你还没跑过原版的 `setup`。
`lint-plus` 不需要跑 `setup`，不用理它。

**`error: config: unknown check id(s): B14`**
规则文件里检查项编号写错了。只有这 30 个：A1–A6、B7–B13、C14–C17、D18–D22、E23–E30。

**`error: config: allowlist entry 'X' does not start with a check id`**
「允许清单」每行只能写成 `A2`、`A2:目录.md`、`A2:目录.md:12` 这三种之一。

**`error: 拒绝写：--report 指向库里面`**
报告不许写进库。换个库外面的路径。

**`error: config not found: …`**
`--config` 指的路径不存在。要么改对路径，要么别加 `--config`，
把文件命名成库根目录的 `.obsidian-wiki-plus.yaml`。

**`逐条表缺列：原文摘句`**
你那张逐条表的列名和规则里的不一样。改 `tables.columns`，指到你表里真实的列名。

**`快照文件不存在：…`**
「快照文件」那栏的路径，程序在库根目录和 `tables.roots` 里都找不到。写对路径，
或者在 `tables.roots` 里加上快照所在的目录。

**`原文没有这段：摘句在快照正文里找不到`**
摘句必须是快照里**连续的一小段**，一个字都不许改（只忽略空白和换行的差别）。
顺手改过错别字也会被报出来，这是故意的。

**B10 报了一堆「判断词」**（`最`、`适合`、`关键`……）
这些字太常见。要么在那一行标「推断」，要么把这些词从 `checks.B10.words` 里删掉，
要么整项关掉（`enabled: false`）。

**B8 报「漏列」，可那些行我不需要出处**
导航页、目录页写进 `checks.B8.skipPages`；不想查的行按行首写进
`checks.B8.excludePrefixes`；整段是引用的，把标题写进 `checks.B8.skipSections`。

**终端里中文变乱码**
先执行 `chcp 65001` 再跑，或者在 Windows 设置里把「区域设置 → 使用 Unicode UTF-8」
打开。程序本身是按 UTF-8 读写的。

**跑出来 0 条，是不是没生效**
先看表头那行「跑：N 项　跳过：M 项」。如果你用 `--only` 或配置里关掉了大半，数字会很小。
再故意加一条错的内容试一次，确认检查本身是活的。

---

## 六、它不做什么

- 只读，**不改你的页面**。要修自己改。
- 不做语义判断：两页互相矛盾它看不出来。
- 联网只用在 `--check-urls`（E29），而且默认关。

## 七、致谢

原版 obsidian-wiki 是 Ar9av 的（MIT）。这个分支另外参照了几个 MIT 项目，逐条写在
[THIRD_PARTY.md](THIRD_PARTY.md) 和每个检查模块的文件头里：claude-obsidian 的
`wiki-lint`、Graph Analysis 插件、fileclass / mdvs / remark-lint-frontmatter-schema、
lychee、以及几套商业拆解画布模板。

给 AI 看的说明在同仓库的 [`AGENTS_PLUS.md`](AGENTS_PLUS.md) 和
[`skills/obsidian-wiki-plus/SKILL.md`](skills/obsidian-wiki-plus/SKILL.md)。

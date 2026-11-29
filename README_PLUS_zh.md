# obsidian-wiki-plus 中文说明（小白版）

这是 [obsidian-wiki](https://github.com/Ar9av/obsidian-wiki)（MIT）的增强分支。
原版的 `lint` 只认它自己那一套页顶字段，我们这种自己定字段、还带「逐条出处表」的库
跑出来全是没用的错。这个分支加了两个命令：

- `lint-plus`：照**你写的配置文件**检查整个库，30 项检查都能开关。
- `infer-schema`：看完你现有的页面，吐一份初始配置，省得从零手写。

它只读你的库，**不会往库里写任何东西**。报告也是写到库外面。

## 一、装

```bash
pip install obsidian-wiki-plus
# 或者从仓库装：
git clone <这个仓库> && cd obsidian-wiki-plus
uv venv && uv pip install -e .
```

装完之后命令名字还是 `obsidian-wiki`（和原版一样），新命令是它的子命令。
不需要另外装 PyYAML：装了就用 PyYAML，没装就用内置的解析器读同一个文件。

确认装好了：

```bash
obsidian-wiki lint-plus --help
```

## 二、配

在库的根目录建一个 `.obsidian-wiki-plus.yaml`。最小能跑的样子：

```yaml
checks:
  A4:
    pages: [目录.md]          # 哪个文件是目录页
    scope: ["平台/**"]        # 目录要覆盖哪些页
  C14:
    sections:                 # 哪种页必须有哪几段
      平台: [结算, 注册要求]
  B10:
    words: [最, 适合, 关键, 建议, 推荐, 应该, 最好]   # 判断词
```

不会写就先让程序猜：

```bash
obsidian-wiki infer-schema 我的库 --out 初始配置.yaml
```

拿到的文件是**建议**，不是判决：它把「大多数页面都有的字段」当必有，
「取值不超过 12 种的字段」当可选值清单。自己看过再改，然后改名成
`.obsidian-wiki-plus.yaml` 放进库里。

想直接用现成的商业拆解规则：

```bash
obsidian-wiki lint-plus 我的库 --preset business-research.zh
```

`presets/business-research.zh.yaml` 就是那份规则，里面每条都写了参照了谁。
自己的配置会盖过预置。

## 三、跑

```bash
# 最常用：看一遍
obsidian-wiki lint-plus 我的库

# 要一份能一条条改的清单（路径必须在库外面，写库里会被拒绝）
obsidian-wiki lint-plus 我的库 --report D:\报告\待修.md

# 只看某一组
obsidian-wiki lint-plus 我的库 --only B7,B8

# 关掉某项
obsidian-wiki lint-plus 我的库 --skip E30

# 跳过模板、归档这类文件夹（可以写多次）
obsidian-wiki lint-plus 我的库 --exclude '模板/**' --exclude '归档/**'

# 翻译给程序用
obsidian-wiki lint-plus 我的库 --json --pretty

# 联网查死链（默认不查）
obsidian-wiki lint-plus 我的库 --check-urls
```

## 四、看结果

终端会打一张中文表：

```
项  组  检查项                                  条数
A1  甲  必须字段（字段名可映射）                1
...
C14 丙  按页面类型必须有的段落                  3
----------------------------------------------------------
合计：4 条
```

再往下是明细，每条都带「哪个文件、第几行、哪里不对、怎么改」。
`--report` 写出来的 Markdown 是同一份内容的表格版。

退出码（给脚本和提交钩子用）：

| 码 | 意思 |
|---|---|
| 0 | 没有问题 |
| 1 | 有问题 |
| 2 | 跑不起来（配置写错、库路径不对、报告路径在库里） |

`D22 该连没连` 只是建议，不算错，**不会**让退出码变成 1。

## 五、常见报错

**`config: unknown check id(s): B14`**
检查项编号写错了。编号只有 A1–A6、B7–B13、C14–C17、D18–D22、E23–E30 这 30 个。

**`config: allowlist entry 'X' does not start with a check id`**
允许清单每行要写成 `A2`、`A2:目录.md` 或 `A2:目录.md:12` 三种形式之一。

**`error: 拒绝写：--report 指向库里面`**
报告不许写进库。换个库外面的路径。

**`逐条表缺列：原文摘句`**
你的逐条表列的标题和配置里的不一样。改配置 `tables.columns`，
把它指到你自己那张表真实的列名上（例如 `quote: 快照里的原文摘句`）。

**`快照文件不存在：...`**
「快照文件」那一栏的路径，程序在库根目录和 `tables.roots` 里都找不到。
要么把路径写对，要么在 `tables.roots` 里加一个相对配置文件的目录。

**`原文没有这段：摘句在快照正文里找不到`**
摘句必须是快照里**连续的一小段**，一个字都不许改（只忽略空白差异）。
自己顺手改过错别字也会被报出来，这是故意的。

**B10 报了一堆「判断词」**
`最` 这种字太常见。要么在那一行标「推断」，要么把它从
`checks.B10.words` 里删掉，要么把整个 B10 关掉（`enabled: false`）。

**B8 报「漏列」，但那些行我不需要出处**
导航页、目录页放进 `checks.B8.skipPages`；不想查的行写进
`checks.B8.excludePrefixes`（按行首匹配）；整段是引用/出处的，标题写进
`checks.B8.skipSections`。

**跑出来 0 条，是不是没生效？**
先看表头「跑：N 项　跳过：M 项」。如果你 `--only` 或配置里关掉了大半，
数字会很小。再用 `--skip` 反着试一次，确认检查本身是活的。

## 六、它不做什么

- 只读，不改你的页面。要修自己改。
- 不做语义判断：两页互相矛盾它看不出来。
- E29 联网查死链默认关；连不上网一律算「不知道」，不算死链。

## 七、致谢

原版 obsidian-wiki 是 Ar9av 的（MIT）。这个分支另外参照了几个 MIT 项目，
逐条写在 [THIRD_PARTY.md](THIRD_PARTY.md) 和每个检查模块的文件头里：

- claude-obsidian 的 `wiki-lint`：字段映射、歧义链接、空段落、目录过期、标题/块链接
- Graph Analysis 插件：Co-Citations、Adamic-Adar
- fileclass / mdvs / remark-lint-frontmatter-schema：按类型定字段、JSON Schema 互通
- lychee：外部死链
- FounderOS / vc-teardown / venture-studio-os / YJPL 画布模板：商业拆解规则包要页面必须有的东西
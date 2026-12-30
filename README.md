# S26-1 课程知识库

2027 年春季学期（`S26-1_202703`）· 课程学习记录与静态阅读站（自 `S26-1_202609` 派生，仅保留工具链、检查器与站点架构，不含旧学期内容）。

## 在线阅读与界面功能

- **导航树（`#drawer-toggle`）**：左上角汉堡按钮展开或收起课程导航树（侧栏右缘可拖宽），页内右侧附本页小节目录跳转。
- **全站搜索（`#search-toggle`）**：顶栏搜索按钮（快捷键 `/` 或 `Ctrl+K`）打开全站检索面板，中文按字面子串精准匹配；站内跳转由 SPA 路由无刷新切换。
- **调色盘与昼夜（`#palette-toggle`）**：调节强调色色相、明暗主题（昼夜/深浅）与正文字号。
- **渐进折叠提示**：作业页提示与解答分层折叠，需要时逐层展开。

<!-- COURSE-STATUS:START -->

## 课程状态

**本表是各课状态的唯一产地**：课程页与各资料页顶端的状态都从这里继承，不要在别处另写。
只允许两档——**开课**（本学期还在上）与**结课**（已结束）；不设其他档。

| 课程 | 状态 |
| :--- | :--- |

<!-- COURSE-STATUS:END -->

<!-- AUTO-CATALOG:START -->

## 课程目录

| 课程 | 资料数 | 入口 |
| :--- | ---: | :--- |

共 **0** 门课程、**0** 份资料。

<!-- AUTO-CATALOG:END -->

## AGENT 与自动化入口

- [`AGENTS.md`](./AGENTS.md)：仓内常驻规则、检查器入口与工作流总路由
- [`HELPERS.md`](https://isui.ren/repo/S26-1_202703/HELPERS.md)（仓内 `./站点/HELPERS.md`）：页面 `?helpers=1` 便利函数文档
- [`Birthright.html`](https://isui.ren/repo/S26-1_202703/machine/Birthright.html)：全站只读源文镜像树（全文检索在 [`search/index.json`](https://isui.ren/repo/S26-1_202703/search/index.json)）
- [`Pottage.py`](https://isui.ren/repo/S26-1_202703/machine/Pottage.py)（仓内 `./站点/Pottage.py`）：离线整站同步脚本（配套 [`Pottage.tar.zst`](https://isui.ren/repo/S26-1_202703/machine/Pottage.tar.zst)）

## 维护与许可

- **缺件跟踪**：[GitHub issues](https://github.com/ArchivalEra/S26-1_202703/issues)
- **许可（三轨分立）**：原创学习内容按 [CC BY-NC-SA 4.0](./LICENSE-CONTENT) 发布（署名：ArchivalEra, 2027）；Agent Skills 与文档模板（`.agents/skills/`、`模板/`）按 [CC0 1.0](./LICENSE-SKILLS) 奉献至公有领域；自研软件代码（阅读站与构建工具等）按 [AGPL-3.0-only](./LICENSE) 发布（第三方依赖清单见 [`licenses.json`](https://isui.ren/repo/S26-1_202703/licenses.json)）。

# AGENTS.md：常驻规则与路由

本仓为中文「学期课程学习仓库」：`课程总览/` 按课程分类保存学习资料，`站点/` 为自建静态阅读站。

## 真相源与路由

- **文档与状态**：原则与判据住 [PRINCIPLES.md](./PRINCIPLES.md)、[reflect-local/principles.json](./reflect-local/principles.json) 与 `zreflect/doc.py`；活状态与计数住 [STATE.md](./STATE.md) 与 [FACTS.json](./FACTS.json)（引用写 `[[键名]]`，查看跑 `python3 zreflect/facts.py show [--json]`）；闸门列表跑 `python3 zreflect/harness.py --gates [--json]`；人类可读表由 `python3 reflect-local/render_docs.py` 消费上述 JSON 接口渲染；悬案与已定案不变式住 `questions/*.md`；踩坑历史住 [HISTORY.md](./HISTORY.md)；新会话现算状态跑 `python3 zreflect/next.py`。
- **检查器**：全部检查闸门声明在 [knobs.json](./knobs.json) 的 `REFLECT_GATES`，统一入口为 `python3 zreflect/harness.py`；提交与推送钩子位于 `.githooks/` 与 `reflect-local/hook.py`。

## 无法钩子化的常驻红线

1. **钩子兜底与审批面**：排版、白名单、`Walkthrough`、自足、隐私与门禁均由 `git commit` 钩子自动拦停，触发后直接按报错提示修复；若修改 `reflect-local/`、`knobs.json`、`PRINCIPLES.md`、`questions/*.md`，按审批与封缄流程执行（无升级子系统，更新 `zreflect/` 走 `trust.py --verify-attest` + 直接覆盖），且钩子改动须带报错与修法提示。
2. **新学期课表待登记**：接入新学期课程后，在此补充固定课表核对规则；星期或时段对不上时，不打开转写正文、不做解析，直接列文件名给用户确认。
3. **不猜补与单一边界**：缺条件/原图/板书/电路图一律不猜补，收敛到 GitHub Issue 与 `questions/*.md`；页内只在 `## 完成边界` 留唯一 `[issue #N](...)` 指针。
4. **来源区分**：教材原文、整理补充、学生草稿严格区分；正式作业题号与截止时间只认课程平台。
5. **本地 `act` 与推送边界**：不擅自 `git push`；本地 `act` 必须带 `--action-offline-mode`（建议加 `--reuse`）：
   `act push -W .github/workflows/deploy.yml -P ubuntu-latest=catthehacker/ubuntu:act-latest --container-architecture linux/amd64 --action-offline-mode --reuse`

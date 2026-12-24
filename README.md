# 极客阿见应用站：飞书同步

架构：飞书多维表格（后台填数据）→ GitHub Actions 每小时运行 `sync_feishu.py`
→ 生成 `apps.json` + `icons/` 并提交 → 静态托管自动发布网站。

## 已完成（2026-12-24）
- 飞书多维表格「极客阿见应用站」：https://aviqss8kms2.feishu.cn/base/H69KbXP9fanaSnsMcircICNenzg?table=tbl7kdXEN16BF36f&view=vewseBLpAH
  - FEISHU_BASE_TOKEN=H69KbXP9fanaSnsMcircICNenzg
  - FEISHU_TABLE_ID=tbl7kdXEN16BF36f
- 飞书开放平台自建应用「极客阿见应用站同步」已创建并发布 1.0.0（免审核）
  - App ID：cli_aba7b4bb95f81d13
  - App Secret：只在开放平台「凭证与基础信息」页面，由大宝见本人填入 GitHub 仓库 Secrets，不要写进代码或聊天
  - 只读权限：base:app:read、base:table:read、base:field:read、base:record:read
  - 已添加为多维表格的文档应用，权限可阅读
- 同步脚本 `sync_feishu.py` 已写好并通过字段映射测试
- 定时任务 `.github/workflows/sync-feishu.yml` 已备好（每小时 + 手动触发）

## 待完成
1. 建 GitHub 仓库（公开可用免费 GitHub Pages；私有需 Cloudflare Pages 等托管）
2. 大宝见把 FEISHU_APP_ID、FEISHU_APP_SECRET 填入仓库 Settings → Secrets and variables → Actions
3. 把网站前端改成读取 apps.json（无数据时用内置示例兜底）
4. 手动跑一次同步验证，再开启每小时自动同步
5. 选域名并绑定静态托管

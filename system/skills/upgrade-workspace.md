# Upgrade Workspace（安全升级）

> 更新 Hub 管理的系统文件，同时保护用户研究资料和本地修改。

## 触发

用户明确说“升级 AI Workspace Hub / 检查新版本 / 更新工作区”。不要因发现新版本就自动应用。

## 流程

1. 取得新版 Hub 源码目录 `{NEW_HUB_SOURCE}`。
2. 先运行预览，不修改目标：
   `python3 system/scripts/upgrade_workspace.py --source "{NEW_HUB_SOURCE}" --target "{WORKSPACE}"`
3. 向用户解释四类结果：受管文件变化、只新增不覆盖的迁移文件、需要人工合并的混合文件、不会触碰的用户文件。
4. 用户明确确认后，才加 `--apply-managed`。
5. 告知备份目录，并再次运行 `check_workspace.py` 和测试。

## fork 方向警示（2026-12-09 评审 I-9）

本仓库「hub 即工作区」（git 克隆即用）时，升级主路径是 **`git merge`**，不是本脚本。本脚本的 `--source` 必须是**领先于目标**的新版 Hub 源码；判据只比内容 digest、不分方向——把旧树（例如上游 checkout）当 `--source` 对 fork 工作区跑 `--apply-managed`，会把本 fork 领先的受管文件**降级覆盖**（2026-12-09 实测预览：受管变化 35、全为本 fork 自研领先文件；有 `workspace/.hub-backups/` 备份、mixed 六文件须人工合并不受影响，但 git 工作树会变脏）。规则：

- fork 跟上游新版本：`git merge upstream/main`（或按评审流程在独立 worktree 整枝合并），**不用本脚本**。
- 本脚本只用于「安装器装出的工作区」按新版 Hub 源码目录升级，且 `--source` 必须先验证领先于目标。

## 边界

- 用户文件永不自动覆盖。
- `workspace/meta/active-context.md` 和 `friction-log.md` 是实例文件（追加式工作日志），公开仓库不跟踪、不随升级覆盖；新工作区缺失时由安装器从 `system/templates/` 重建，已有条目只属于本地。
- 混合文件只提示人工合并。
- 不删除新版中已不存在的旧文件。
- 不自动 commit、push 或发布。

<!-- 文件说明：基于文件归属清单的可预览、可备份升级流程。 -->

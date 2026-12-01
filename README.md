# 上证指数与创业板指差额 / 比值动态追踪网页

基于 **GitHub Actions + GitHub Pages** 的零成本全自动更新方案：每个交易日收盘后自动拉取最新日线收盘数据并更新 `data/indices.json`，前端静态网页实时读取展示。

## 目录结构

- `index.html`：交互式前端网页（支持「点位与差额」「上证 / 创业板比值」双视图切换与鼠标悬停数值提示）
- `data/indices.json`：行情数据文件（内含初始历史数据，部署后由 Actions 自动替换为日频完整数据）
- `scripts/fetch_indices.py`：使用 `akshare` 拉取上证指数（`000001`）与创业板指（`399006`）近20年日线收盘价
- `.github/workflows/update-data.yml`：定时任务配置（周一至周五北京时间 15:35 自动运行，也支持手动触发）
- `requirements.txt`：Python 依赖

## 3 分钟部署步骤

1. **创建仓库并上传文件**：在 GitHub 新建一个公开仓库（Public），将本压缩包内的所有文件（注意包含隐藏目录 `.github/workflows/`）推送或上传到仓库根目录。
2. **开启 Actions 写入权限**：进入仓库 `Settings` → `Actions` → `General` → 在 `Workflow permissions` 中选择 **Read and write permissions** 并保存。
3. **开启 GitHub Pages**：进入仓库 `Settings` → `Pages` → `Build and deployment` 选择 `Deploy from a branch`，分支选 `main`、目录选 `/ (root)` 并保存。
4. **首次手动触发抓数**：进入仓库 `Actions` → 点击 `Update SSE & ChiNext Index Data` → 点击 `Run workflow`，等待约 1 分钟运行完成后，`data/indices.json` 即会自动更新为完整的近20年日线数据，之后每个交易日收盘后都会自动更新。

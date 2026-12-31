# SuperLyricX Plugins Organization Hub (`SuperLyricX-Plugins/submission`)

Official community plugin submission & zero-PR automatic index hub for [SuperLyricX](https://github.com/HChenX/SuperLyricX), modeled after `Xposed-Modules-Repo`.

> [!CAUTION]
> **安全与风险免责声明 / Risk Disclaimer**
>
> 本组织仅提供社区 `.slxp` 插件的独立托管与自动化格式/校验索引通道。第三方插件包含可执行字节码（其中 `APP_HOOK` / `HYBRID` 插件会在用户确认授权后的目标音乐应用进程内执行）。
> **SuperLyricX 项目组不对第三方插件的安全性、稳定性、隐私行为或合法合规性作任何背书或担保，请用户在安装前自行查阅插件源码仓库并区分风险。**
> 完整声明请参阅 [DISCLAIMER.md](./DISCLAIMER.md)。

## 商店订阅地址 / Store Registry URLs

- **GitHub Raw (Default)**: `https://raw.githubusercontent.com/SuperLyricX-Plugins/submission/main/index.json`
- **GitHub Pages (Primary Mirror)**: `https://superlyricx-plugins.github.io/submission/index.json`
- **jsDelivr Mirror (Fallback)**: `https://cdn.jsdelivr.net/gh/SuperLyricX-Plugins/submission@main/index.json`

## 开发者如何上架与自动更新（完全免 PR）

### 1. 首次入驻（仅需申请一次）
1. 点击本仓库 **Issues -> New issue -> Plugin Submission**，填写你的插件 ID（例如 `com.example.slx.applemusic`）、类型、作用域与 GitHub 用户名。
2. 管理员审核通过并添加 `approved` 标签后，自动化工作流会：
   - 在 `SuperLyricX-Plugins` 组织下基于官方模板创建独立仓库 `SuperLyricX-Plugins/<your.plugin.id>`；
   - 授予你该仓库的 **`maintain`（维护/推送/发版）** 权限，并在 Issue 中通知你。

### 2. 日常开发与零 PR 自动发版
1. 直接向 `SuperLyricX-Plugins/<your.plugin.id>` 推送代码并打 Tag（例如 `git tag v1.0.0 && git push --tags`）。
2. 仓库内置的 `.github/workflows/release.yml` 会校验 `CHANGELOG.md` 中是否存在当前版本的更新日志，自动编译打包 `.slxp` 并发布为 GitHub Release 附件。
3. 本仓库的 `sync-index.yml`（每 30 分钟自动巡检，或通过 `repository_dispatch` 秒级触发）会自动抓取组织内所有插件仓库的最新 Release 与更新日志、严格校验 `.slxp` 合法性（`manifest.id == 仓库名`、SHA-256、Zip-Slip、非空作用域等），并自动更新 `index.json` —— **无需提交任何 PR，无需等待人工合并**。

## 组织管理员配置与治理说明

1. 在组织 `SuperLyricX-Plugins` 的 **Settings -> Secrets -> Actions** 中配置名为 `ORG_ADMIN_TOKEN` 的 Fine-Grained PAT（或 GitHub App Token），授予组织下仓库 `Administration: Read & Write`、`Contents: Read & Write`、`Issues: Read & Write` 权限。
2. **随时管理/下架插件**：
   - 将违规或失效插件仓库设为 **Archived**、改为 **Private**、添加 topic **`slx-delisted`**，或直接删除仓库；
   - 下一次 `sync-index.yml` 运行（或手动点击 Actions -> `Sync Organization Plugin Index` -> Run workflow）时，该插件会自动从 `index.json` 中移除。

## 开源协议 / License

- 本 Hub 仓库（自动化脚本、工作流与商店索引元数据 `index.json`）采用 **[MIT License](./LICENSE)** 开源。
- 组织内各独立插件仓库（`SuperLyricX-Plugins/<plugin-id>`）由对应作者自行选择并维护各自的开源协议。
- 仓库内置自动版权头脚本：`python scripts/license_headers.py --apply`（自动补齐）与 `python scripts/license_headers.py --check`（CI 自动校验）。

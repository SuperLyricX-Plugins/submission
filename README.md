# SuperLyricX Plugins Registry

Official community plugin store index for [SuperLyricX](https://github.com/HChenX/SuperLyricX).

> [!CAUTION]
> **安全与风险免责声明 / Risk Disclaimer**
>
> 本仓库仅作为社区 `.slxp` 插件的索引与自动化格式校验通道。第三方插件包含可执行字节码（其中 `APP_HOOK` / `HYBRID` 插件会在目标音乐应用进程内执行）。
> **SuperLyricX 项目组不对第三方插件的安全性、稳定性、隐私行为或合法合规性作任何背书或担保，请用户在安装前自行查阅插件源码仓库并区分风险。**
> 完整声明请参阅 [DISCLAIMER.md](./DISCLAIMER.md)。

## 商店订阅地址 / Registry URLs

- **GitHub Raw (Default)**: `https://raw.githubusercontent.com/HChenX/SuperLyricX-Plugins/main/index.json`
- **jsDelivr Mirror**: `https://cdn.jsdelivr.net/gh/HChenX/SuperLyricX-Plugins@main/index.json`

## 如何上架插件 / How to Submit a Plugin

1. 使用官方模板仓库 [SuperLyricX-Plugin-Template](https://github.com/HChenX/SuperLyricX-Plugin-Template) 开发并发布带有 `.slxp` 附件的 GitHub Release。
2. Fork 本仓库，在 `plugins/<your.plugin.id>/plugin.json` 下创建描述文件（不要直接修改根目录 `index.json`，该文件由 CI 自动聚合生成）。
3. 提交 Pull Request。GitHub Actions 将自动执行以下校验：
   - JSON Schema 与字段合法性校验
   - 自动下载 `downloadUrl` 对应的 `.slxp` 并核验 `sha256`
   - 解包校验 `manifest.json` 与 `plugin.json` 完全一致、存在 `classes.dex`、无 Zip-Slip 路径穿越、`apiVersion` 兼容且体积不超过 20 MB
4. PR 合并至 `main` 后，工作流将自动重建 `index.json` 并同步至 SuperLyricX 客户端插件商店。

## `plugin.json` 提交模板

```json
{
  "id": "com.example.slx.applemusic",
  "name": "Apple Music TTML",
  "version": "1.0.0",
  "versionCode": 100,
  "apiVersion": 1,
  "minHostVersionCode": 100,
  "kind": "APP_HOOK",
  "targetPackages": ["com.apple.android.music"],
  "author": "YourGitHubName",
  "description": "Extract word-timed TTML lyrics from Apple Music with optional core fallback.",
  "repoUrl": "https://github.com/YourGitHubName/slx-apple-music",
  "downloadUrl": "https://github.com/YourGitHubName/slx-apple-music/releases/download/v1.0.0/com.example.slx.applemusic-v1.0.0.slxp",
  "sha256": "<64-char lowercase hex sha256>",
  "sizeBytes": 32768,
  "permissions": ["HOOK_TARGET_APP", "SUBMIT_LYRIC", "CORE_ONLINE_FETCH", "DEXKIT"],
  "updatedAt": "2026-12-25T00:00:00Z"
}
```

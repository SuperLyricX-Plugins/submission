# Disclaimer / 风险免责声明

## 中文声明

1. **第三方责任独立**：`SuperLyricX-Plugins` 收录的所有第三方插件均由社区开发者独立编写、构建与维护，不代表 SuperLyricX 作者及贡献者的立场或安全保证。
2. **自动化校验局限**：本仓库的 CI 流程仅校验 `.slxp` 归档格式完整性、SHA-256 一致性与 API 兼容性，**不构成人工代码安全审计**。
3. **运行权限风险**：`APP_HOOK` 与 `HYBRID` 类插件会在用户勾选 LSPosed 作用域的目标音乐软件进程内运行代码；`RESOLVER` 类插件运行在独立的 `:plugin` 进程并可能发起网络请求。请在安装前仔细查看插件开源代码仓库、声明权限与作者信誉，自行判断并承担使用风险。
4. **违规下架**：如发现任何插件存在恶意窃取凭据、静默植入后门、破坏系统稳定性或违反开源协议的行为，请提交 Issue 举报，经核实后将立即从索引中下架。

## English Disclaimer

1. **Independent Third-Party Code**: Third-party plugins listed in `SuperLyricX-Plugins` are developed and distributed independently by their respective authors.
2. **Automated Validation Scope**: CI checks verify archive structure, SHA-256 digest matching, and SDK API compatibility only. Inclusion in this registry does **not** constitute a security audit or endorsement.
3. **User Responsibility**: Plugins execute third-party bytecode (and `APP_HOOK` plugins execute inside targeted music applications). Review the linked source repository and declared permissions before installing, and use third-party plugins strictly at your own risk.
4. **Reporting Abuse**: Report malicious or abusive plugins via GitHub Issues for prompt removal from the registry.

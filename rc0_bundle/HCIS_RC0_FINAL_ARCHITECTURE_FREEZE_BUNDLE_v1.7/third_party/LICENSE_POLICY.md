# Third-Party License Policy

本 bundle 不默认重新分发第三方完整源码，而从官方 upstream 获取并锁定 commit/package version。

必须保存 upstream 原始 LICENSE/NOTICE 到：

`third_party/licenses/<component>/`

不得用本文件摘要替代原始许可证。

已锁定核心能力：
- MinerU — 使用其官方 MinerU Open Source License（基于 Apache 2.0 并带附加条件）
- PaddleOCR — Apache-2.0
- DeezyMatch — MIT
- T-Res — MIT
- MapReader — MIT
- NetworkX — BSD-3-Clause

任何版本升级前必须：
1. 重新审许可证；
2. 运行 adapter tests；
3. 运行真实史料回归；
4. 更新 resolved lock；
5. 记录变更。

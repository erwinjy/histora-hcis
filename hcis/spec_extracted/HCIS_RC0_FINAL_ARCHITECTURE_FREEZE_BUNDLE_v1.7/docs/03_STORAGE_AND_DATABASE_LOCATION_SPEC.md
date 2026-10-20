# Storage & Database Location Specification

## 1. First-run

必须提供：

### Simple
选择 `Workspace Root`

建议结构：

```text
<Workspace>/
  workspace.json
  database/hcis.db
  source_vault/
  derived/
  cache/
  logs/
  backups/
```

### Advanced
单独设置：
- Database
- Source Vault
- Derived
- Cache
- Logs
- Backup

## 2. Workspace Identity

`workspace.json` 必须包含：

```json
{
  "workspace_id": "uuid",
  "created_at": "...",
  "schema_version": "...",
  "database_relative_or_absolute_path": "...",
  "source_vault_path": "...",
  "derived_path": "...",
  "cache_path": "..."
}
```

启动时同时校验：
- config path
- workspace_id
- DB workspace_id metadata

避免盘符变化/误指向同名目录。

## 3. 路径支持

必须支持：
- D:/ E:/ 等
- 中文
- 空格
- Unicode
- removable drive

不得强制系统盘。

## 4. Database Relocation

必须：

```text
maintenance lock
→ pause jobs
→ stop new writes
→ WAL checkpoint
→ SQLite backup API
→ target fsync
→ open target
→ PRAGMA integrity_check
→ schema/workspace-id verify
→ atomic config switch
→ resume
```

失败：
- 旧库保持有效；
- 配置仍指向旧库；
- 不删除唯一有效副本；
- 明确错误。

## 5. Source Vault Relocation

- pause ingest
- byte-preserving copy
- checksum verify
- atomic path switch
- rollback on failure

## 6. Derived Relocation

- pause recompute/index
- copy or regenerate
- verify metadata
- atomic switch
- if copy fails, old derived stays active

Derived 可选择“重新生成到新路径”而非复制。

## 7. Cache Relocation

Cache 可直接：
- invalidate old cache
- create target cache
- switch
但不得影响 Source/Knowledge。

## 8. Missing Drive

进入：

`STORAGE_UNAVAILABLE`

只能：
- Retry
- Locate Existing Workspace
- Choose New Location
- Restore Backup

禁止：
- 自动新建空 hcis.db
- 自动创建新的 workspace_id 冒充原工作区

## 9. Backup

必须支持：
- Manual
- Before DB Relocation
- Before Schema Migration

备份元数据：
- app version
- schema version
- workspace_id
- timestamp
- checksum

## 10. Network/NAS

SQLite:
- local disk = supported
- removable local = supported with disconnect guards
- SMB/UNC/NAS = EXPERIMENTAL

检测网络文件系统后明确警告，必要时禁用 WAL。

未来大规模部署可迁 PostgreSQL。

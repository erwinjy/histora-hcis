# Structured Evidence Ingestion

## 1. RC0 Mandatory

必须支持：
- CSV
- XLSX

未来扩展：
- Parquet
- GeoJSON
- Shapefile
- NetCDF
- database import

## 2. Source Vault

CSV/XLSX 原文件与书籍完全一样：
- SHA256
- immutable SourceVersion
- license/provenance
- 不覆盖

## 3. Structured SourceLocation

必须可以定位：
- sheet
- table
- row
- column
- cell

Observation 点击后应回到表格原始单元格/行。

## 4. Mapping Wizard

系统应自动推断列含义，但用户只做可选纠正。

候选列：
- time
- place
- variable
- value
- min/max
- unit
- definition
- population group
- source note

用户不应被迫逐行标注。

## 5. Historical Population / Registered Population

禁止：
`registered_population == real_population`

应生成 Observation：
- type = ADMINISTRATIVE
- definition = registered population
- coverage = source-specific

真实人口若估计，应另建 FactCandidate / Estimate。

## 6. Climate Proxy

树轮/石笋/湖芯等：
- Observation = proxy measurement
- ProxyInterpretation = historical climate interpretation

不得直接等于“某日天气”。

## 7. Units

必须：
- 原始单位永久保存
- normalized unit 可选
- conversion rule/version 有记录
- conversion uncertainty 可保存

## 8. Data Quality

每个 dataset ingestion 生成：
- row count
- parse errors
- missingness summary
- duplicate candidates
- unit conflicts
- time/place unresolved count

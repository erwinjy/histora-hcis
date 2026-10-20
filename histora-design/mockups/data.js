window.HISTORA_DATA = {
 "health": {
  "status": "ok",
  "app_version": "0.2.0",
  "schema_version": "0002"
 },
 "modules": {
  "optional_routers": {
   "model_control": {
    "mounted": true
   },
   "acquisition": {
    "mounted": true
   },
   "philology": {
    "mounted": false,
    "reason": "ModuleNotFoundError: No module named 'hcis.api.routes.philology'"
   },
   "models": {
    "mounted": true,
    "aliases": [
     "/api/models"
    ]
   }
  },
  "adapters": {
   "status": "UNAVAILABLE",
   "reason": "cannot import name 'health_all' from 'hcis.adapters.registry' (D:\\Project\\历史知识库\\hcis\\backend\\hcis\\adapters\\registry.py)"
  },
  "pipeline_stages": {
   "narrative": [
    "CLAIM",
    "CONFLICT",
    "COVERAGE",
    "ENTITY",
    "ENTITY_RESOLUTION",
    "EVENT",
    "EVIDENCE",
    "FACT",
    "GENEALOGY",
    "INDEX",
    "METADATA",
    "OCR",
    "PARSE",
    "PHILOLOGY",
    "PLACE",
    "SEGMENT",
    "SOURCE_CRITICISM",
    "TEXT_LAYER",
    "TIME",
    "VARIANT"
   ],
   "structured": [
    "COLUMN_SEMANTICS",
    "INDEX",
    "OBSERVATION",
    "PARSE_DATASET",
    "PROXY_INTERPRETATION",
    "QUALITY_REPORT",
    "UNIT_TIME_PLACE"
   ]
  },
  "storage": {
   "state": "READY",
   "workspace_id": "cdb97444-3c53-401b-9934-4585e04db843",
   "workspace_root": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\歷史知識庫 工作區",
   "problems": [],
   "warnings": [],
   "first_run_complete": true,
   "maintenance_paused": false,
   "components": {
    "database": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\資料庫\\hcis.db",
    "source_vault": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\史料庫",
    "derived": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\派生庫",
    "cache": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\快取",
    "logs": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\日誌",
    "backups": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\備份"
   },
   "free_bytes": {
    "database": 934389936128,
    "source_vault": 934389936128,
    "derived": 934389936128,
    "cache": 934389936128,
    "logs": 934389936128,
    "backups": 934389936128
   },
   "sizes": {
    "database": 49434624,
    "source_vault": 8363413,
    "derived": 137095,
    "cache": 0,
    "logs": 0,
    "backups": 0
   },
   "allowed_actions": []
  }
 },
 "storage": {
  "state": "READY",
  "workspace_id": "cdb97444-3c53-401b-9934-4585e04db843",
  "workspace_root": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\歷史知識庫 工作區",
  "problems": [],
  "warnings": [],
  "first_run_complete": true,
  "maintenance_paused": false,
  "components": {
   "database": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\資料庫\\hcis.db",
   "source_vault": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\史料庫",
   "derived": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\派生庫",
   "cache": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\快取",
   "logs": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\日誌",
   "backups": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\備份"
  },
  "free_bytes": {
   "database": 934389936128,
   "source_vault": 934389936128,
   "derived": 934389936128,
   "cache": 934389936128,
   "logs": 934389936128,
   "backups": 934389936128
  },
  "sizes": {
   "database": 49434624,
   "source_vault": 8363413,
   "derived": 137095,
   "cache": 0,
   "logs": 0,
   "backups": 0
  },
  "allowed_actions": []
 },
 "graph_meta": {
  "scope": "GLOBAL",
  "node_count": 28777,
  "edge_count": 64225,
  "derived_at": "2026-10-06T03:36:42.584892+00:00",
  "rebuild_required": true,
  "projection_engine": "networkx",
  "snapshot_status": "BUILT_ON_DEMAND",
  "truth_counts": {
   "sources": 10,
   "source_versions": 10,
   "source_locations": 5239,
   "claims": 2742,
   "observations": 66,
   "evidence": 2742,
   "entities": 3051,
   "entity_mentions": 3855,
   "aliases": 3051,
   "event_candidates": 1661,
   "source_relations": 36,
   "fact_candidates": 1128,
   "dependency_edges": 39755,
   "audit_events": 54
  },
  "derived_only": true,
  "note": "the graph is a projection of the knowledge tables; deleting it deletes no truth"
 },
 "question": {
  "id": "7638daea-435e-561a-919c-012686b3b80d",
  "question": "崇禎二年京師戒嚴期間，後金／農民軍兵力數字在不同來源間为何不一致？",
  "status": "OPEN",
  "scope": {
   "time": "崇禎二年",
   "place": "京師/開封",
   "entities": [
    "袁崇焕",
    "毛文龙"
   ]
  }
 },
 "runs": [
  {
   "id": "3062f5d9-4d6c-452d-962a-cbf6f3c7513b",
   "query": "崇禎二年京師戒嚴的兵力記載",
   "question_id": "7638daea-435e-561a-919c-012686b3b80d",
   "evidence_set_hash": "07cb564aec3ec017c9763695fdf2f51d1af89f385f97a3a1be673a1c57a6c753",
   "routing_policy_version": "NO_POLICY",
   "created_at": "2026-10-06T03:12:10.321731"
  },
  {
   "id": "2da186d2-16fb-4ef4-bee1-fccfc18bf8b2",
   "query": "崇禎二年京師戒嚴的兵力記載",
   "question_id": "7638daea-435e-561a-919c-012686b3b80d",
   "evidence_set_hash": "07cb564aec3ec017c9763695fdf2f51d1af89f385f97a3a1be673a1c57a6c753",
   "routing_policy_version": "NO_POLICY",
   "created_at": "2026-10-06T03:12:06.538370"
  }
 ],
 "coverage": {
  "cells": [
   {
    "id": "20808aaa-f850-5d47-aac4-987ca7925db5",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|UNRESOLVED_PLACE",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 8,
    "source_count_independent": 1,
    "claim_count": 2318,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "522f7f61-2410-58fe-a4f7-79c48fcdb451",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|惟關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "702c9204-32dd-5be1-bd7b-4f3d4abcdc5f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|錫老稚以爭入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "201e1a1f-17af-51f4-bc9c-01a47d7e3b08",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|唐貞元二年京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "500011a2-e1c7-5a33-8d50-769015270b03",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四月京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "32a76e76-b2fb-5cc6-985e-cffbbe7ee11b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|六月甲子夜京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a4b0c8d1-bbc2-5373-a90d-aaa30f5a8999",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|撫順城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "dfa50483-02b1-595f-9acf-d8b58dcf46b7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "bac3c1d2-67fa-5bae-bbd1-aa40ee6f6493",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|驅馬五路入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9c17dcbc-b8cd-57ce-9536-8991c53c9d6c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|闔城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "60043913-6a1c-5763-a01a-b56834b4b424",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|報大兵已入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "35be8813-7172-5e80-a30b-e6b01865e1bb",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清河城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4c180369-30b7-534a-a84c-9003d21f982f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|稱建州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "3ed02488-44a3-5fd7-a809-eba7c6883f26",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|白家沖三堡",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "f7bc545f-3376-5eb5-9277-a8dbf1489277",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|從鴉鶻關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "3a0d36ad-3911-50f3-a08f-fb6cb6f6be39",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "dbc79b2f-dca5-5f3a-b93f-d02fe2cf9090",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|參車數十乘入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a6b64546-6040-5482-ad4c-1affc0a4e455",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一軍與北關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "406c7b84-7701-5311-bb79-772df6078f38",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|當征關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "636f61ad-b3b9-5ab3-a5a8-ef941553c119",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|赴司道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "df7efd11-b655-5208-a92c-af694f584ab4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|晨馳至劉將軍營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "74f86700-1087-5f88-9278-20162a33b506",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|幸抵敵城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "177bbfda-ce43-5dfd-b8d0-b5515d3d26eb",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|師抵城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "dd36b396-a1da-5260-bb45-e84a3099bb4c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|此去敵城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 4,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5abbf5f7-e12a-504c-813c-08c1795bddce",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|令諸將拔營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "1bc5b4f8-2f19-5332-9467-748e8681ae17",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|設杜先入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fa0d5bb6-c3d8-5998-8f6a-e9a25b5a887f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|劉綎破播州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "89c50bcb-66d4-5f99-b8c5-1e8cea121879",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|聞滁州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d3a687bb-946d-5e00-aa5e-0bc8161fc40b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|每戰還營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c2affdff-0f52-5ebb-907e-d74298e127ea",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|李如柏總遼鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "3ca3ce3f-70c6-5fed-893b-6cd6656f881c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|海州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c20e51e8-b48c-5c40-972f-23c945b3b737",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|白氣直罩城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "12b4aa54-d63b-538e-aa2f-e0cb421e760d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|從靖安堡",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5702dd23-86c0-5633-abb1-df7d4dfcc588",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|遇節等從撫順關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9f880146-43fa-5a18-b82d-2142029d76f5",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|懷忠等從鴉鶻關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7199d708-f424-51a5-b1f0-1193f3f9bbdd",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二十日京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "951feebd-d531-5622-bf63-50025267cd64",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|杜松越五嶺",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8352047a-6352-5429-9646-c65fbbcc4456",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|林改由三坌出塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "06066a82-0f7d-5302-ae71-d484afddcbc4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|勝兵圍馬林於關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c8ec6bc3-012f-53ed-8c26-6994b64be13f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二寨俱敵營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9ee6a9ab-9903-5b9d-860b-037d39b9a7bf",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|駐營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "f9b22edf-1c66-5834-a73a-f2e0ffc51597",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何不以大將當關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b4b0d020-45b5-56d6-bda8-78e6c5d1f5c8",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|松乃密遣人進關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a633fa58-b73a-5297-953a-b498d2e4e301",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|壞此長城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e435bca2-d9f3-5725-bdba-980f06c6d512",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|孤城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 3,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7a3cae46-459c-5369-9824-9b04b7688756",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以三萬圍鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "deb42475-3a4c-51b2-8e99-14471952d0f9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|南方天上懸一關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "921aa15d-89c7-52b1-b309-f79bae1947ce",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|袁應泰為淮徐道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a0665e72-eb78-5b40-a190-2f3ebea26e6c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|言有馬三道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "78371eae-b221-5953-a924-47691606e6ef",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|此不過借此以塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "810ec085-5b46-5471-b299-02cea6141560",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以萬騎由撫順關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7411a2a1-195a-50a4-b2bd-fd4165a82503",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|臨鞏闌州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 4,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a57eff7f-1587-5d4f-890d-188e97635a99",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一入鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4aa5c5e9-8565-552c-b1bc-b4235a4a1de2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|商船盼不到關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c2fab2e3-6050-578a-9cf6-d4b1a576a8e1",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|所過驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "790d2d98-aca1-555b-88ae-c414d64819cc",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蹌跟出關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "99d18d43-1fbe-5a39-a930-cb79dd9556dd",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|各道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ffc0d2cf-a464-5cfe-95db-aa8294d91b65",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蒲伊汛等城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2496eb7c-c269-5e3d-9f4d-8b648b62cc3a",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|去秋遼城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "72dca88d-dfd2-56a1-96e5-bc9857f6012c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有邊才數年經營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "961d16bc-8025-5227-b956-014b93df83b2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|愀然噤口不敢道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5da1379e-8caa-5c55-a482-36ab872e559a",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何非臺省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "82919ce0-0de9-5c48-938f-eff902d75339",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|若此後議論不省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "704debc5-991d-57ca-8fdc-854b0c0c5b65",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|常熟縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "17c43422-04de-53ab-afc3-bab963ac5717",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|求二官關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d23553c4-91c1-52de-adf8-0f656472d2e7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|太倉州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "1139ebbc-6e87-5f7a-b7a6-a3c59c926896",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|前臨川知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fcf3a1dc-2a7b-5c17-af1b-868b2bc34b57",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而蘇州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "496fdd55-3e8d-56c3-840c-cf62b10f5ff8",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|若夫輔成君道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "cbf8f423-c5d0-5907-8b14-cdc58858b783",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|左諭德黃道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fc384759-2025-5b59-b6df-63ca431355be",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|新安衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c8e44ef1-3a47-581f-b983-8405da9e9ab9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "70e6adfe-ae49-597d-bd83-137473b67778",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|胡爾儀見在關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "37a11fed-fd48-5e4a-a976-bb9c5cc04ef1",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|邊騎兩簿都城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "16127581-6a87-5333-af48-7972bb8504fd",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|永平道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "06b650cb-4c97-5079-a3ce-dc8c78640c07",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|為安廬道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2512bd61-51ad-5fb2-a68a-73cbd3a27aa6",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|丑八月上欲巡城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "42fdf0c1-2749-5f1b-bb97-6fdd87dda130",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|豈不註念城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "776ef8e6-78ec-5f75-9708-2403d60c715b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|親履內外城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "57c0440c-40ea-5d85-b32d-5f4a379fc899",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|究竟於城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "870984b3-a64c-530c-989a-d58862db737b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而圖數十里之城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ac32e761-d29e-52ab-b5d9-24d986c8ab6c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|黃道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 2,
    "source_count_independent": 1,
    "claim_count": 4,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6fe891fd-68f1-5aa2-a43d-dfdb8b40a7e6",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|事中馮元飆言道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "34e0276c-c19d-5532-ba86-ef74aab81e44",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|本縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b7af1a1b-e060-58ff-bdc6-3f9e6a56e4c2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|群赴縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4e83fff5-af15-5258-aa14-1ed84e496e73",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|合各撫鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "713aa15c-cc2c-5961-9df4-c1976a518b88",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|鄖襄賊犯荊州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b599f3ec-27d5-54af-8908-4692254d4230",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8692b6ff-56b3-5c6c-87de-2821704f8edb",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|沿江營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "1da05039-cbaf-566e-b0c0-713fd337e48e",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|玉大破賊於舒城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 3,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8b27d75a-7993-58bd-b427-a225bdeefdbd",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|明敗賊於細石嶺",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d76c9ddb-a661-5669-a9fc-4c04692eb28a",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|始自舒城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5f67c948-a479-5d7a-b998-8262177866e0",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|安慶立營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ac6af0e1-fb2b-5069-bbc8-64305b0eb7ca",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|至城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6b1ed1e9-f5b5-57ff-a13e-e365ca69702c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|攻城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "872ab93e-910a-5cbc-b84f-335e597936de",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|入舒城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "755592d1-06fe-56b5-b72a-851cc9f53f25",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|太監劉斌率京營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "25ffcb6b-2c47-5fff-a4e3-f1fc5f1f5d59",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|授蘇州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7ee00319-dce6-5c60-a18e-b38835056eac",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|程龍營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9dd8e818-febf-5f07-b209-ab752ff0dce4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|擢太湖營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "caf43e2e-2b20-58bd-a135-1cd89b3f4f2c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|猶率部下拔營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "eea71297-0c8b-5010-b8d3-f3f3550d988f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|素無城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "f705d0b3-0447-50bb-ac3e-447a067e8802",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|止建土城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "273a539c-126f-5dd8-8858-8313e7e3c296",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|御史走間道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b3aa2df0-3ccc-51dd-8f87-a52390063bab",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|中道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d3ac4eed-45d6-5b56-9498-404e4313054f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蓋龍津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ef807965-957e-56e8-90a6-24f66204a2b4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|及是充斥於道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b48a07f0-b384-5a04-8e73-65dfbc3ba7bf",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|如欲破遠城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "47095cdc-8cd5-5720-a162-24e75b7b4a42",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|遠者謂近賊之城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "af29dcd2-7c23-5ba6-be12-3b5c6cbf90e2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|豫築堅城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 4,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "764c0eae-338c-5fc8-b51b-617935600881",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|則不思築城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6dcf0b9d-2593-55b0-b17e-8c2d2544f60c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|山西汾州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 3,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "eb12cd2e-679f-59b7-ae03-9d51fce61a4e",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|胸前有元文一道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "1a9bfc7f-f4ae-5407-adf8-c8bd84bc0f58",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|命巡城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9dd89889-863e-514f-bae8-48324516ed75",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|賑京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "db31522e-5416-56c0-9f3a-9ac2d5261247",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|給京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b7d99efd-506c-5c59-9195-c1bdcaccdbcf",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|余每省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "dbbf2b80-5064-512b-ab0e-a180b76fc164",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|推官知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "624d14bc-31e9-526e-b762-21807a989022",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|上遂以道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "092cff9b-7c79-5dc1-a1e7-88460fe699d9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|與道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "192e41be-63f1-565a-846c-0f0554dc713d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|詔道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "bf8ca9dd-d11c-582d-a1da-06198a63f36d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|姚知府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c459ae3e-dc2d-53f9-908d-ed5516e47d33",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7b97d2de-e450-5548-98e4-014eee3ae90f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|持走京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2356dbcb-073b-5a87-a894-4f211d0916b0",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|安民在省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ae4f5677-3af4-5e5d-9777-fe7bc24850e0",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|下鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c73ebd76-be0c-54d5-b662-aebbbacc45f8",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|本邊塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9b2a8a70-6c62-5812-aefa-e75cb0fd8046",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2b8f25c7-f915-54d4-9742-d6731d8c6c4c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|連破四十八塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "879a14dc-5773-5ea8-979e-70b737550bd5",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奔谷城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9f32be00-093c-5253-82d9-5c9b656e3710",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|楊嗣昌奏辟永州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "f1dd21bd-0856-56b4-a53e-8dddc3ae3625",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|立大剿營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a16ad6f1-bc10-5093-b6f0-2b59f2a31234",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|尋陷光州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "74d1a72f-dd35-5c50-b702-89ceedabd9d4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|犯夔州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "bac7de33-f822-5448-a2b4-e1e001403ef9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|發兵援夔州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "624c9e17-9c43-59ae-a3b9-b37d870f5bc3",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|據重慶府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8e23575b-cf29-51b2-b680-02be35942552",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|援夔州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e9c66671-4aba-598f-983f-de38780da1a9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻於太平縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "064ce90f-eb6c-5903-bbda-66e368a33735",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|掃其營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fabca283-4535-57f8-be78-fade3dbbfd4c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|羅田縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "63bfc4af-00c4-5d90-92a1-cfabd8be4b40",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|於夔之土地嶺",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5c676e5c-93e6-57ba-8e8a-5a3fceb916e4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|劍州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9ff498bd-c4eb-5eab-95ee-75a539af75e5",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|張獻忠圍桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8f8dff71-f649-5fae-86b5-48a3653ee9e3",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|樅陽鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "cb6ad67e-44db-5325-9a71-6e0963e3e76b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻忠駐廬州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8325ca02-3404-5a32-9970-269475f11321",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|立營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "1ba2e7c4-e0d9-51c0-a125-494df4ca8384",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|壯勇者驅之攻城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5942a9fb-9f0c-5cc7-ac3a-df95a8634664",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻忠大隊距桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ed2ee362-c0f8-5338-b7b7-bd8a0b6ca776",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|驅至近城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "0228511d-499f-5431-98d2-060c6a1b5b86",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有四大營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6c095d7b-577f-5eca-9264-45c531c38c1d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|各營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2e6e1533-891a-52f1-bdce-5555fdc3f2a4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "251bf575-b07b-5d33-821e-e6b4f386268b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻忠自宿老營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c022f277-2844-56a7-ad1d-7445019002bf",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|勇士固守營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9645362a-9b59-51af-9595-a5fa6a968c7d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有入其老營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ad5c1b67-467b-5a29-a302-90b5261466c0",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|使攻取城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d13f6e41-981f-59ac-8e71-e04b0ae39cc3",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|固守桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "82914bbc-7a7e-522f-a62c-151ce4b399a8",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|逾城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2bfac1b2-9184-564c-8f99-8c6b2eba64de",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|方鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "3cf1153a-1d08-58a4-a0f2-a829cc176648",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|當獻忠犯桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "dfd3b0e5-9523-5fb8-b4d1-53344f85855d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|吾昔日在廬州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "94949064-91a7-558d-a5ed-895f2ea631f9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|九月獻忠圍桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "80e5b079-6ac9-5b30-b025-02d7be59f1bb",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|路梗塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "50bc0542-6e28-53fd-891b-d304d761f664",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|杭州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8f812f7a-c763-52aa-a36d-fe449a947d7f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天下城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "376ec7a8-c94c-5351-8790-d9d61cf40417",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|次謁並及關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "624cc861-74a8-52a5-890b-f8dfba11cbe2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|讀書於洛社道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9d72cfbc-0dd6-5cf2-b26c-0259076040c5",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|經全州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "94089af8-4d29-5738-b76c-0771a608fb90",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|本鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ccc42ae9-6ed1-597d-81bc-92ab355eb14f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|為百姓城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d5cc86db-de02-5aae-9ae6-09443378142b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有一道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "47867b33-9e39-5dd7-a857-40ea283090f3",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|吾錫城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 3,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "3d4e443b-e78a-51c9-a563-c56c28950673",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|鄉城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "abb4248e-91f4-521b-bd36-a57d45a8048f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二十二日知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "3a850be1-7538-56cb-aa16-0d3693c4adb4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "f7c4cf6d-7b45-52b4-afb3-31e12130a67c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蘇州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a2ce3f21-380f-5f03-a974-f4f65091d2ec",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|山東諸省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2e9d676c-1ed8-5a12-aa96-2267051ec83d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|選南城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6dd76082-f2a3-5f5d-85ed-709e60f64500",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|靖鹵邊堡",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "76053aa0-cbdf-5091-ab26-e801d5955194",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|固鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c16c79e4-93f2-5025-8782-39de358374f9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|歷城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "266bd82a-5805-526c-ac5b-63ba4972ab27",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|順天府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 2,
    "source_count_independent": 1,
    "claim_count": 6,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "aff4ffd7-b14e-5dea-8a9a-aa093e4642e1",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四應不給除薊鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "03fd32a1-4874-5851-a0a8-2999d07c2fca",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|報又聞逃兵充塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "96c212ba-6be9-5762-982d-3745d6ace3bc",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|總理河道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d5228846-d801-587e-8e9a-5bd6453b54a3",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|補大同知府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d1eefde6-44d4-57c3-a1dd-b67ec089c470",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|間今已數月各省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "cff71189-64a5-50e1-8c59-327d70357cdf",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|升等當敵兵臨城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8cd87a0f-23c1-5be0-b847-7a0b6ca93d00",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|撫建築錦杏二城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "f2456453-c9f9-5e29-9435-3a253dbc4616",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|社君臣痛加修省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "40506a96-af8b-5ace-82dc-3c71ab711b34",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|関薊督張鳳翼驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2ca300bf-c07f-5093-93aa-cc0c0f53b5a8",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|縂理河道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "aedba6a6-a0c9-52ec-ba7d-1c1398696f1e",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|按秦事竣觧節省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "cabf7bb4-4f8c-5344-a37a-9092098b5ec9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守西便門前府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2b958546-04ec-5279-9fac-090703973e0c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|處永灤規圖天津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fea5a96c-c5eb-5a33-a1de-d0cadcca1553",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|撫許如蘭以薊州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e67dd265-bb92-5460-8b19-e3e656e9f9df",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一千名給永平道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "571bc5dd-f867-5705-8f60-2baac6e1e6fe",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|山東道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "43d81b6b-26d6-54f4-84a2-4e3af3b73dc1",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|若干添入灤州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "eb091ec5-a862-5a63-93c4-c4eb3ac9d487",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守兩著易守之城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fccfc2d2-1388-5719-b447-ad95150eca26",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|來同等挈家出城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5d8d047b-3ffd-59d1-9ce7-d4d4adf0b7eb",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守西便門豊城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "76597fce-0225-5ef8-be02-281d56ed6b50",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|貴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 2,
    "source_count_independent": 1,
    "claim_count": 3,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "52b1500d-e0ba-5fba-aab0-c5499004cb7d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|苗羙於白家嶺",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "15ae4ba2-d53c-5aa2-9fdf-60b906771bd2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|畿輔孔棘而中州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e4c6a66d-0dd3-5100-ae86-fb08921f621e",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 2,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fd192407-adef-5121-afbd-f6326c311a35",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|不失原額在薊州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4aa9f276-45e3-58a1-bfa5-930dd1eebd66",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|龍武中左右三營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2c668ba6-8a8c-514c-9cb5-33a3e4f60c97",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|遵永地方多事省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "da233411-e66e-5f8e-a22c-6a9d1055a283",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|月因再疏請點營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "57bd3267-1d36-5484-a9a9-534fecf91a81",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|谷昌黎豊潤諸縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5b74548b-9629-5598-80e2-5a44ada66b14",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|冠服敕書管理府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "223e3bce-d133-55d9-aaab-1ab2abda5d54",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以二卵而棄干城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "afd2f126-53c1-5068-8e32-c7685b25c67f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|收戶觧有觧戶驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ce356b22-b3f5-5b0a-bb41-8e8038df78ae",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|腳價官委人買驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7fc68309-1ed2-5672-8401-071a75772b13",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何朝宗差錦衣衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6daa96fd-84f6-57e5-9b54-0b2893655dba",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|佳胤張鳳翮年道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "1e48cbae-e9b4-5a5d-bf5c-6ca23611361e",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|學濶奏旌阿迷州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "55fc776d-ed89-5dc7-9ebf-6c2fd3288bf8",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|學濶又疏觧節省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e4ffd7c1-4a7d-542d-b97a-f0fff8fcb6d0",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|宣府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 2,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "73d04d8d-6781-52ec-a186-951994b6255e",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四川按察使常道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "03a03b3b-2ff6-51b1-a9ff-b41e523e14e7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|都察院及錦衣衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "737617df-8e77-5a0d-a33c-dd735ed7586c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|加陞分廵九江道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5b1d14e2-03a0-5f2d-8b2d-b1743b6255fe",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|鳳陽府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "246b0a51-4846-5217-9bfa-32924ed4d4c3",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|陝西援兵過中州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d25186e1-507c-5fef-a2f7-effbeaf0eb72",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|裁餉司以歸兵道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "0ce395a9-4526-5cbd-94c1-8a54a0fd3e1d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|八日新推山海鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "018919a6-a7cc-5c80-8cc3-164c459790f9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|百餘名東防薊州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "f1fb8973-4581-5f1a-abef-052330728a8d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|東城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6e10b432-f560-5833-a078-63f66986cd85",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|度隔營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9876dd52-4762-5070-b29f-9630f7ef41d0",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以分守下川南道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a3aa557f-dcae-5b33-86b3-b39982cc5789",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|封疏請給假歸省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a3c7d27c-15e8-59ad-94c1-f4018069adb7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王純臣大陵衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "bffddd83-787b-5e55-9c6b-a9fdb8d7c356",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王子順攻蒲縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "bbe46601-8b7c-51ec-9653-e40984bc90e4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|良鄉死難除知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4c5dbd0c-d72d-5857-92bb-60af30dbc8a8",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|添額二千匹京營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2aea0e91-80d8-59b2-8cf3-d9bde522c8a8",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|應今天下世道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "19478f3c-b59b-5a56-bc26-2f1e44e3bca1",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|則上下交而其道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e0fed866-351b-5bc5-9ab9-451ea85bd75d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|上召對之際科道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "61a73fa0-b76d-5d03-9d2c-9e813299e55d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|旱風霾委宜修省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c48e27df-51e0-5abb-a863-65d3fd445969",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以登州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "1e90ec04-1649-5c44-b16f-fce3ae762d54",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四川道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6fbaef34-447e-5fbd-8f9e-a723337199fa",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王阿吉哥攻潼關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d4996567-8d1c-5383-a4f3-655a8dc8a656",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|都城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4d723909-6737-5ed5-a183-45c315e6fb7f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|谁谓天道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4a067aa8-9d03-5e6f-b7eb-3423a211141e",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜豫王自孟縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6cb68800-4551-5c9c-8758-ef39797022c2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|盜掠汀州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "3b88926a-ed1c-5abc-be8c-7427c2a5ac55",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|剿河北潼關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4bd11824-7674-5150-8088-7705e7b1bd19",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|起鄒之麟應天府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "35b6d1c5-5e16-59bf-b5e7-be6e6470ba9b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|國殺高傑于睢州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a7f82154-1dd9-5c62-8dd9-0f5a8d82d467",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|掠載道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5be0317e-afb8-56d9-a20e-8dabc31bbebc",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|連攻揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7fddae48-9e69-5903-83db-c7432102c618",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|傑營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c0c9ae6f-e3fc-5a6d-95be-2e05bbdf2315",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|設五省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "faa06270-8530-5973-a18d-43899f205f2b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|張應京",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "0f2e5bae-39b1-59da-965b-0ac613bc45ba",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奏全州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2f00dd85-8d1f-532c-888c-8dbbe11f679c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|賈登聯回貴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "c87b0d87-e8bb-508e-8c7e-99d08844c1e5",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|勇衞營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9d5172fb-ce2e-5482-8f5a-550a049ea491",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|頭軍百餘入杭州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "507748a9-53e9-5e2b-8cff-e59e8986244d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|敗淸虜于陳州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e98399cb-b47e-5445-8e12-5a665a821f7b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|孫元德覈報蘇州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a0a18f27-0b3f-5d7d-a82d-9a5bae0b23a9",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|嚴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "49905440-b798-5c94-8640-5db75a7c7794",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|分別京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "307e691a-e80c-58fe-ac5f-071b31ae4f6f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|舊福府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6a17dae8-4436-5ca6-930f-c2b7574ad294",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|數內五萬供徐州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "31ae8f56-bc4c-5e08-95c8-9a928587b958",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一萬五千供泗州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "131fcc28-205c-580b-b688-2c6b6cf07380",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|議將淮揚兩關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6522947d-d66f-59d6-b1cf-70558a6b67cb",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|佐三分此時北道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ce019aac-ab3d-5b9d-9cb9-0a0c43617884",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奬太監盧九德營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6f929600-c939-5f10-9ebb-66ef8cab4818",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|屯重兵于靑州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2b81255a-cf6c-5e19-bb83-a0ba66fce222",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|監孫元德報常州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "bc5138cf-97e8-5c0e-899a-da7a7d55c635",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|事孫茂英署水營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "1afa4cbf-3e0e-54e8-8ec0-1d7333315a3c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|入京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "320ce1de-8aa1-5a85-9078-721da32722f0",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奉入京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7ae6129c-a84f-589f-989f-d26935b6e000",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|隨戒營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "27bbb4e9-d63d-50bc-864d-121e30537fef",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|日東宮內臣于城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "93deca05-01cf-527f-8334-6ba582b0e1f6",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|少年嘗留杭州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "29a8c978-8727-5ed4-bb79-4e3a45bbefd5",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一時道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4e00c764-a810-58d8-a225-a68d1eeed420",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|夜下中城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "358687b5-93f4-55bc-b279-0ed6cdb0f159",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|臣名總督四省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "cd52ed76-ea79-5477-9e54-47aa13d16f74",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|駉奏淸虜分三道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "33329350-bce5-510c-9453-2d3ef070adfd",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|增雲南貴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "1f8c1070-7e1f-5cf8-ad90-3940dca571cf",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|者三宥八議之道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4c828083-7210-57cb-80bd-753ad8f0779c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|某月日城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "f37e77cd-3617-508b-a2c9-c9ceed43209a",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|振武衞營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d165af67-34af-50ea-bbae-d2c4b4adbe38",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜趨徐州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "500b41ec-7d8f-5887-86d1-02a1f6fa932f",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|願陛下省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "882dc0ba-67a2-58e8-b1ec-6e6f1d5b4ca7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清虜陷潁州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "cf7e7f97-7b92-5ebb-be10-6947be5d52c3",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|此自關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fd9dbb1f-b251-5a62-b3eb-27e9984bb8e1",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|監盧九德往揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "cea381d1-c68e-5105-818e-d429450f1e46",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|其城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e096303d-cfcc-5ca3-be13-a2d98d7fdd9d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清東安縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "928f12eb-e5e7-5189-8247-ab9f85d1f1d1",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜至鳳阿營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "60a52fdf-1574-5df7-a401-7ef53a3fec74",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|令民運米薪入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8501904b-a21f-561e-ab68-ce5426edf28a",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜至泗州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d1ece335-3931-5e29-bca8-af233c835973",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜分道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b18695f6-e83e-5860-b8dd-385d9957f870",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|士元亦踉蹌入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "08cd29cc-e25f-5b76-b17b-343bbddce0ac",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|夜走泰州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "3d235079-91d0-5384-915d-e4194c97d033",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|距揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "6f077b21-a96d-5f9b-9c71-6b57903deecf",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜至揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7376b278-e468-5099-9ca4-109b3b2a78b6",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清虜晨攻揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "cb51d847-4937-5d00-9eea-63cf115f8b2e",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而驅士民于城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fbe44bf2-a110-56bb-a345-338f2a65e4b6",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|左夢庚兵攻池州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ddb55674-bb7c-59b4-a0fe-f07bf0768609",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|馬士英以貴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e28aef75-14d0-5772-b921-8c3c3169f359",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|龍潭驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "907855a4-478a-5102-8a4b-66d760cc1e3d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|沿道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "aa138b67-2bfc-5467-8e60-e9d1a74071ac",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|名馬得功及水營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "115c58b5-6bfd-5c9f-9682-dd7cbb3ff00e",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|諭各城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "73e9b78a-fba5-589c-b171-b2f8f622837d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|之龍禁城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7596d00f-25ed-5ebb-ae9a-3356dab5f1c6",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|余繫中城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e80ce042-d364-5729-9860-94ce1d380d85",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|趙之龍召勇衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "77b04cc3-09cd-55c0-93be-cf50589537e2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|忻城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "bbd76cba-0d48-5433-9bea-d4f08d926846",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|知州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "def5cc83-fc5f-50c8-9786-22a9eaf96d1a",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以其閉城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5757cf69-f5ff-55fe-b8f0-7c97af901cb5",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|叩首請豫王入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "01765783-b818-5a63-bc68-38a76b899d65",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|胡騎五百入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "0c95a297-0989-58d8-a00d-7b8541a5eb41",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|之龍並清騎入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "616e6fe7-e648-50fa-8ac1-0cc7c966f607",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|所掠各還江寧縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9894cd82-2dde-5108-b7d6-c08b1c1cd3f7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|卿黃家鼒等分道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5b4a19ce-f0e3-5bd8-81db-3acf3c1c1398",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|意侯劉孔昭閉城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ab0d1c15-de83-55b3-87b7-55a39ecd22d3",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|國公黃得功行營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "010a6ca8-5480-5e0a-804c-caa868d8c6ca",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|陛下固守京城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "90a55f3c-6e84-5ff9-8e0f-4172139a3e48",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蕪湖知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "7db300e5-502c-53ea-b1bd-6086aef696cc",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|歲躪城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "497c8c87-e405-5893-a027-90f2b2baee7b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|戒一語勿涉關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "fe393549-6de3-5505-84ef-1171249f120a",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|入關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ed86567a-8b27-532c-9883-2863b49165fd",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一時津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "5ea68be1-b179-58c3-8b74-cbb55db6d7e2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一旦城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "63236c8d-5d64-57cd-945a-70b18cf03899",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|背城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d30ee1fe-a8b5-57a5-b6f8-0fea1ef455c7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|如營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2ce61184-e53a-509f-87b9-c342490068da",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|師潰二關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "8910aa9c-90f6-57e0-b584-407b5e0748f0",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|後唐愍帝走衞州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "80baf259-eb22-5674-bc2d-e41761c497cb",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|臣班迎道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "3d41baa5-aa4e-5fa5-b91f-2bc939bcb42b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|黃得功營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "85d66064-d80b-5571-ae29-b4e830cf0efd",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|餫餉不仰藉於縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e33a51cc-757c-5640-ae64-0479080b6a01",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|明一代理財之道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "43486992-fee9-5238-aeb8-95653ac3a01b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|中書省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "73cab6cb-fb9e-5919-84ba-29dfec9f81c3",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|置鄖陽府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "dbb74725-71a8-51b4-8ee2-3eab9c8ded97",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|散處諸府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4a62ab37-2688-5085-9c4b-4885444c0d5c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|江民二萬戶於京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "11d715f8-a9bb-5dc9-a099-07aad84a7225",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天下府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "f93acb51-6a30-5804-8935-b04acd07727b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|應天十八府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 3,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e0309a22-03a5-5fc8-8c38-610a05fea5b7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b79ff0f2-d09d-500f-bbe1-93535ce58f71",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|生武淳等分行州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "332ac527-eff5-5753-a32d-974e00c709b7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|北方近城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 3,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "20f5d74c-d441-5d4c-8568-184db443473c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|每歲中書省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "2b5d946b-5bb5-5210-9514-9e699930e4a7",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|廣東無籓府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "39518b6f-fd87-5546-8d5f-e3e6ce7e23c2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|後福建諸州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "09c4d18d-8ffc-555e-ac1f-47f9e8f077bc",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|立民兵萬戶府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "0d62429f-f205-5a78-8a3c-6a8b1bcbbbfc",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|及直隸淮安諸府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 4,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "109b788c-16a2-50e3-abba-51e47273c776",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四川西南至船城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "a7ccecac-2a73-58ed-b2e5-f02a0fb04eed",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天下衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "0d3adbef-62b6-57a7-98f9-7215a493d522",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|三分守城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "09c939c9-fbfd-5df1-8a77-c1165ad6ebbc",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二分守城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "e7ff5f3f-57df-5fbe-b643-20472f92273a",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|餘糧為本衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "4a0178ca-ca32-543d-97d1-7874d3a5bdf4",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|太原左衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "78e7a700-7466-5afa-be3d-20838a4e1d27",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|湖廣諸衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "39dc6fbb-b917-561e-a65b-b93731c3bd11",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|禁衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d6ade046-74fc-5fde-9d98-36090feb6d14",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|分遼東各衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 2,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "d885c55d-60ef-5e2d-8d74-ffac3527eccd",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|請仿古募民實塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b140aa6e-ddc0-528c-95bf-9101db9689ca",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|李繼貞巡撫天津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "9500ddf2-39e4-5ac7-8f5a-b07cc419e59d",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奉禦趙瑄獻雄縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "690103ea-9d58-5e29-9d94-56bac28cc4a1",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|兗州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "ad2a5866-96a5-5ff0-90da-50fe82679a0c",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "000d22ec-da64-5d20-99f2-0e1cdc57dc1b",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|之際百姓充實府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "b736580e-92c2-5f19-a0c3-e84ba576d505",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|聞及郊祀中書省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   },
   {
    "id": "46a9acb5-1b45-58dd-aa44-1a59d79960b2",
    "dimensions": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|皇莊牧馬草場城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "source_count_raw": 1,
    "source_count_independent": 1,
    "claim_count": 1,
    "observation_count": 0,
    "coverage_level": "VERY_LOW"
   }
  ],
  "total": 367,
  "rule": "coverage counts independent clusters; many copied sources are not abundant evidence"
 },
 "clusters": {
  "clusters": [
   {
    "id": "29db6341-4f50-594c-8979-880ee71fc5e3",
    "scope": "GLOBAL",
    "representative": "e28a563c-99e5-4e8f-939a-6d7c2abf229c",
    "members": [
     "f05f044b-94bf-486a-8714-23bb91e3279e",
     "4fff7d4d-c840-4e27-9539-c1e6a2707752",
     "5061e746-e6a5-43de-bfc5-93c96eedd814",
     "d4b95943-b98c-4bb6-820a-d156758f2cf6",
     "40ac95d5-791c-4af4-bb94-c8d5677445c2",
     "95d9326a-41fa-47eb-b3dd-8dd6d6242c07",
     "41a6ee88-f896-4603-90c7-45137f3535c4",
     "e28a563c-99e5-4e8f-939a-6d7c2abf229c"
    ],
    "confidence": 0.6
   },
   {
    "id": "ea388bdb-f313-576a-957e-5a35eaccbd18",
    "scope": "GLOBAL",
    "representative": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "members": [
     "79ac7563-4686-44de-a8f5-f394fcf99623"
    ],
    "confidence": 0.6
   },
   {
    "id": "8faa3b34-4d72-50bd-ad3a-963be9857dda",
    "scope": "REAL_RUN",
    "representative": "e6545c5b-255e-4665-ad69-bfbd21740574",
    "members": [
     "f05f044b-94bf-486a-8714-23bb91e3279e",
     "4fff7d4d-c840-4e27-9539-c1e6a2707752",
     "5061e746-e6a5-43de-bfc5-93c96eedd814",
     "d4b95943-b98c-4bb6-820a-d156758f2cf6",
     "40ac95d5-791c-4af4-bb94-c8d5677445c2",
     "95d9326a-41fa-47eb-b3dd-8dd6d6242c07",
     "41a6ee88-f896-4603-90c7-45137f3535c4",
     "e28a563c-99e5-4e8f-939a-6d7c2abf229c",
     "e6545c5b-255e-4665-ad69-bfbd21740574"
    ],
    "confidence": 0.6
   },
   {
    "id": "54e5eb19-1029-59ae-af27-b690da3173ca",
    "scope": "REAL_RUN",
    "representative": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "members": [
     "79ac7563-4686-44de-a8f5-f394fcf99623"
    ],
    "confidence": 0.6
   }
  ],
  "note": "raw source count and independent cluster count are both reported everywhere evidence strength is shown"
 },
 "conflicts_head": [
  {
   "id": "7826d28e-8a45-5404-b7e2-e7eb657c53dd",
   "topic": "unassigned:UNCLASSIFIED",
   "status": "DISPUTED",
   "member_count": 96
  },
  {
   "id": "f14313c2-57d3-522d-bc3c-60ea5ad4fb91",
   "topic": "黃衣稱:UNCLASSIFIED",
   "status": "DISPUTED",
   "member_count": 2
  },
  {
   "id": "b5780edf-0f9e-5361-9676-efc72db59143",
   "topic": "夏四日:UNCLASSIFIED",
   "status": "DISPUTED",
   "member_count": 2
  },
  {
   "id": "edb06411-a240-5921-84d9-d5341f1f91fb",
   "topic": "unassigned:下",
   "status": "DISPUTED",
   "member_count": 8
  },
  {
   "id": "f7c50481-d273-5508-8c12-85257ae1ddaa",
   "topic": "unassigned:亂",
   "status": "DISPUTED",
   "member_count": 3
  },
  {
   "id": "ad50f912-f011-5c94-ae10-239494c9bdf4",
   "topic": "唐貞元:UNCLASSIFIED",
   "status": "DISPUTED",
   "member_count": 2
  }
 ],
 "gaps": {
  "gaps": [
   {
    "id": "3cd1a0af-683c-5f03-abb0-5bf62b4b9323",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|UNRESOLVED_PLACE: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|UNRESOLVED_PLACE",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "143bf037-ba7e-5ae0-b566-279bb665f075",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|惟關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|惟關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0c42c687-d18a-51f8-b8ba-7cec933c0e31",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|錫老稚以爭入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|錫老稚以爭入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6a334acf-37cb-5f60-b990-3d722d1a6bf6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|唐貞元二年京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|唐貞元二年京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b6224279-b6f2-57ce-9d41-031056d24074",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四月京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四月京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "908db038-c205-5729-ab50-d73a48a90e58",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|六月甲子夜京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|六月甲子夜京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7ea5bb5c-08a8-50cd-a0e3-e1859176c5af",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|撫順城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|撫順城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ab37eadd-5d73-5d14-9f8e-04ded9de0d4e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c5a34b3d-a3cb-5b0a-8fdc-73ad6a22aad5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|驅馬五路入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|驅馬五路入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "223506dd-6f19-5728-b137-45962408c247",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|闔城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|闔城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "11c21b03-c77c-5cd9-89be-28713222eaf1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|報大兵已入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|報大兵已入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "36c4c1a0-3a3b-578e-81b2-e056803eb016",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|清河城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清河城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "48118754-de9f-5844-9a34-bc2bea31b9e5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|稱建州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|稱建州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a5b6bc2a-67df-50b2-82f1-420c92cd8bc7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|白家沖三堡: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|白家沖三堡",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d241facd-3f5c-517a-9992-35d34b8a3fa8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|從鴉鶻關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|從鴉鶻關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ac81168c-81f9-5adb-831e-d181b021558d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "82660af8-211c-556e-a2cc-5db473f6c88f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|參車數十乘入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|參車數十乘入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b269000f-bb6e-5dbd-8a12-5909d09d00eb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一軍與北關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一軍與北關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c5738ec5-b167-529e-95b0-4798626088c6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|當征關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|當征關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "bd19d133-b09f-5cf2-b3f8-c82016b4554e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|赴司道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|赴司道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "52d43cd4-4734-5d89-a028-71373aa388de",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|晨馳至劉將軍營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|晨馳至劉將軍營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "032a2614-3ab4-59aa-98eb-fa01c9afff17",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|幸抵敵城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|幸抵敵城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "56dc7ffb-8183-584c-b2a0-7625dedc551d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|師抵城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|師抵城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ccf35cd3-cdbf-5fbe-966a-871b53879588",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|此去敵城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|此去敵城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ba5210ad-db48-5624-9c89-d71dac838032",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|令諸將拔營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|令諸將拔營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b7e84a70-1a15-5f12-b012-1eec9033cd4e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|設杜先入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|設杜先入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ed8ea57a-6a4e-58e7-b4b1-418f86137113",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|劉綎破播州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|劉綎破播州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ca774f0d-3306-5092-93e4-06125a3e255b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|聞滁州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|聞滁州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f7882bd2-c94c-58a8-9df0-74b29cbc670b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|每戰還營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|每戰還營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "edd14e73-095f-5e3f-adc2-4f65d567cf2d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|李如柏總遼鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|李如柏總遼鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4fb4c470-0512-5f31-9744-4459509958cc",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|海州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|海州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a790f38f-3de2-58e4-8cdf-574f871534d2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|白氣直罩城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|白氣直罩城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "11caed05-1cb2-5f58-90ac-f55e6f6d522a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|從靖安堡: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|從靖安堡",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3857bf61-3e08-5e88-b06e-7d30f94e206f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|遇節等從撫順關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|遇節等從撫順關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b620f656-a1b3-505f-95cb-8c452402c735",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|懷忠等從鴉鶻關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|懷忠等從鴉鶻關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "53d9f4dd-e913-5703-96ad-b4fdd1fec210",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二十日京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二十日京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6e0e7b65-d774-5543-a96d-e7c91f39495d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|杜松越五嶺: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|杜松越五嶺",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f03b7349-0a4a-5923-8a52-f0c29985e9fc",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|林改由三坌出塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|林改由三坌出塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b56ad178-e042-580e-a571-ca585f4b29ee",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|勝兵圍馬林於關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|勝兵圍馬林於關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "49d057a3-c014-5431-b97f-d174e0d758f0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二寨俱敵營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二寨俱敵營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "49a579f0-1488-5e3a-987d-fc7ca28b59c1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|駐營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|駐營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f97bec2f-76f3-5107-a14c-80039651d08f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何不以大將當關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何不以大將當關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "18a3a18d-1a8a-5157-9b56-2cda608a5f13",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|松乃密遣人進關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|松乃密遣人進關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fc747298-77af-57cf-af8c-d7e24b4d5793",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|壞此長城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|壞此長城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "dcf5797d-3195-5fbe-8864-20b54123116d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|孤城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|孤城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9cd8e59c-f356-54fa-b763-559ff5a4e765",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以三萬圍鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以三萬圍鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6274ba26-f4f4-5b4d-b70f-875935c34b6f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|南方天上懸一關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|南方天上懸一關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6a1d25f6-7028-5d6c-9890-b6037041d446",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|袁應泰為淮徐道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|袁應泰為淮徐道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fa97d86f-b9ad-56cf-87bf-3182b8af908c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|言有馬三道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|言有馬三道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6fff78bb-9e86-5556-a3a9-c7f8d58b80e6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|此不過借此以塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|此不過借此以塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "056ee59b-62cf-528d-b572-8d91f9a0d166",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以萬騎由撫順關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以萬騎由撫順關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "604ba2cf-6e80-5abf-9d86-4f220e98dfa7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|臨鞏闌州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|臨鞏闌州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "658ebffd-5508-5d54-9025-89787b534a99",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一入鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一入鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "57eef2ec-f831-5dc4-9c96-f3114515757c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|商船盼不到關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|商船盼不到關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7affe4c7-49fb-5148-8e48-8c180452f438",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|所過驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|所過驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4a6cf207-2489-5224-97a6-68d54583d53e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蹌跟出關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蹌跟出關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ae6eb112-1acf-5a42-b92c-ee39131498ba",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|各道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|各道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "49209b6d-503c-5f3e-bf99-32dd6b67265e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蒲伊汛等城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蒲伊汛等城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "16a7a3ec-ae76-533d-b3a2-5445db6ca45d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|去秋遼城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|去秋遼城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d3e1aada-4160-5efb-b709-20f457efbda1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|有邊才數年經營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有邊才數年經營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f5695588-11b4-554d-acac-3c5884db55d6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|愀然噤口不敢道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|愀然噤口不敢道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9b2a3710-8d37-5cf0-afab-85cc0b912653",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何非臺省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何非臺省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6def225d-103b-56ff-a5f8-329e271a40c7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|若此後議論不省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|若此後議論不省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fd011ac3-24af-5998-a0c3-76d555b7b410",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|常熟縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|常熟縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9581e2ef-4026-5670-9ab3-633696299247",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|求二官關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|求二官關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9454d589-d6e2-539d-b42b-75a8d8163b97",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|太倉州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|太倉州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5a0f2358-33d8-5e72-9766-c899aefa556c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|前臨川知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|前臨川知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8b52bad2-3c25-5477-b626-e511ac3e355d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而蘇州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而蘇州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1c9ef3b4-7a99-55c4-b3f7-7227eeda8c09",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|若夫輔成君道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|若夫輔成君道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d425300c-9643-5b3a-8664-768f8750378d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|左諭德黃道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|左諭德黃道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "45512ac3-b52d-5575-a57b-37b627dd3547",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|新安衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|新安衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "28949e43-0afd-5034-bd1a-9c2e8e6e0444",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "95755d17-5505-5ec0-a34e-4498eed38bd5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|胡爾儀見在關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|胡爾儀見在關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f69860c1-ec8d-5714-a0a6-f5ae4f9b0d5b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|邊騎兩簿都城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|邊騎兩簿都城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0cf2c108-037c-59a5-ac87-08f5984deec6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|永平道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|永平道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4f7acbbf-a6a5-52ca-ae02-6720e4444fa1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|為安廬道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|為安廬道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d1792445-9b3d-550b-96be-717a5fe79192",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|丑八月上欲巡城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|丑八月上欲巡城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "78b786f3-0201-5600-8fa3-2208850eadc3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|豈不註念城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|豈不註念城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "54c491df-62df-5922-b391-82e251bc3a68",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|親履內外城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|親履內外城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1457945f-a417-5054-892e-83989bcd2d66",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|究竟於城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|究竟於城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "535079a5-6631-522d-8274-8b6c00424dad",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而圖數十里之城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而圖數十里之城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9647f2d8-b39d-5692-931f-24d255897cf1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|黃道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|黃道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "598806ad-4110-597e-b736-e0b29372b7ea",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|事中馮元飆言道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|事中馮元飆言道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7fead879-c323-55ed-bb59-f195e8dd14ec",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|本縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|本縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "df21a009-427d-57fe-9471-2c31886603f5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|群赴縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|群赴縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a6bb21d9-bf06-5eef-9d9d-227f05999dd5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|合各撫鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|合各撫鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7fb5f11c-05d8-5a38-afc1-e0d6d0881c7f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|鄖襄賊犯荊州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|鄖襄賊犯荊州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "aba417eb-3847-579e-b509-7ecb2b85418f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5a64df77-d94e-54a2-bc5f-72421bbdb43c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|沿江營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|沿江營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2552a021-e0fb-5f02-9d60-15ab7ff0f28d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|玉大破賊於舒城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|玉大破賊於舒城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4438b060-49d5-5406-9948-74490a33bf24",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|明敗賊於細石嶺: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|明敗賊於細石嶺",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fee35d00-6f11-5dba-a797-eee8b092f06e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|始自舒城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|始自舒城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e5632242-5c49-5bf2-b717-0e73677d7b89",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|安慶立營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|安慶立營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8cd06ce1-9b39-5a13-ab3d-945e2b4b95e2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|至城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|至城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5592553c-1e85-55cd-b50f-3453e370796b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|攻城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|攻城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cf1437db-786b-5366-89f0-62d019d214d5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|入舒城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|入舒城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "73d0ec88-647d-5963-bc0f-53de7f87de56",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|太監劉斌率京營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|太監劉斌率京營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "32edaa35-0dcb-5dc7-93b4-12abc9059987",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|授蘇州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|授蘇州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "436d48b1-7175-553e-a278-25e0801b1d90",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|程龍營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|程龍營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2d4440b0-610f-5d77-bdda-8fa6862cc3cd",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|擢太湖營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|擢太湖營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c0bf26ea-e843-5479-879c-9e01f93a49f5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|猶率部下拔營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|猶率部下拔營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d9a2936c-6e0c-5b77-99b5-92e1d4689114",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|素無城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|素無城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5a12238c-f8e8-5529-a7c4-0762c30f38a5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|止建土城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|止建土城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8916cea1-77c5-55c3-b853-77501330129f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|御史走間道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|御史走間道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6e5cc9a2-c5a7-596d-815c-c119a4661021",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|中道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|中道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d912b0a8-0e4a-573f-a719-8365a4f8d061",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蓋龍津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蓋龍津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "294e3b69-f163-5e61-8a15-74755b0533ba",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|及是充斥於道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|及是充斥於道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a53b7636-d9c2-540e-847c-22ba72cc6304",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|如欲破遠城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|如欲破遠城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1f946778-8f71-5e47-8003-86e372e3dd81",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|遠者謂近賊之城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|遠者謂近賊之城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6f5e7567-f794-5416-8f67-b5c0cd97fcf3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|豫築堅城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|豫築堅城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4034460e-e63f-5a7b-aa47-a9f93b473bc1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|則不思築城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|則不思築城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "02479d94-7040-52a6-8fe4-fcf2734d4e89",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|山西汾州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|山西汾州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "87d8aa28-5370-55e2-8acc-8d4d3646bcc8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|胸前有元文一道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|胸前有元文一道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ec6f3f41-2b99-523b-99eb-741380af9713",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|命巡城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|命巡城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7ed13d11-74b9-5fb2-8e54-c34641d19a2b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|賑京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|賑京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ee9cde5b-e43c-582a-9c7f-c4e56cb5eecd",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|給京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|給京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "11194a27-d0be-5403-af83-52c42ad5c112",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|余每省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|余每省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e3379156-0648-5c49-9d3f-4881196a178e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|推官知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|推官知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "57ee02b9-accb-5d8f-8680-c6ec266ce5b5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|上遂以道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|上遂以道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b1c36d87-b85c-5fc5-95b4-354f9bdabb6f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|與道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|與道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "66c28f12-af9f-5dba-ad2b-2a9a63f329a8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|詔道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|詔道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "00c591e8-a448-5364-81d3-2af7c3756d00",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|姚知府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|姚知府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "27c1ffba-6201-5269-a9f6-64a0f23d6d0d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|守道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4de7c6d3-4595-515a-a0fe-2ba853c42a02",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|持走京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|持走京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "38959033-bb9d-572d-8741-2ce262635274",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|安民在省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|安民在省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "96920e2e-7566-5d36-abe7-50baabe12242",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|下鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|下鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "85e07350-0871-5668-ab1e-2afe294314c6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|本邊塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|本邊塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "28e3fcbc-10fc-5483-ae8f-ce36d906adab",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "11436166-2f5a-5a3d-921f-fdd1d61405b6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|連破四十八塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|連破四十八塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ce503d2e-2184-5895-914c-087361825faf",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奔谷城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奔谷城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8f4727b8-0bb3-5423-9016-5d0504b233e5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|楊嗣昌奏辟永州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|楊嗣昌奏辟永州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "370bdf19-a679-596a-b44c-6649efd14bbf",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|立大剿營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|立大剿營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3cee5a9a-91ac-586b-9ec4-7a14a50ea904",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|尋陷光州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|尋陷光州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b630bae5-73a6-5b07-985b-5ac3b19f6627",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|犯夔州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|犯夔州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "97068e73-b16d-5a29-b21d-b7864c2a34dc",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|發兵援夔州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|發兵援夔州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b99ab9f0-ac5f-5f9a-854f-1a9fabee40ed",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|據重慶府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|據重慶府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "953e329f-c44e-52f9-be97-29bded6b93b6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|援夔州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|援夔州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2544cb4f-73f2-5400-aa8b-589df526e229",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|獻於太平縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻於太平縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "57826bf7-de9b-5b5b-bc1e-69953be2d85b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|掃其營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|掃其營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e08baf3e-2b6a-52f2-9b87-d143cae8437f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|羅田縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|羅田縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "51836c59-8345-5f2f-8d44-b81699003729",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|於夔之土地嶺: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|於夔之土地嶺",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3a3da95c-bc06-594b-b42e-6452f911b06e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|劍州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|劍州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f7e3bae1-4789-57d2-a211-cabe0a2aaa06",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|張獻忠圍桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|張獻忠圍桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d5ffa6e7-792c-5a7f-a2f0-2fce88647164",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|樅陽鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|樅陽鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "be0c164d-2fcc-5d7b-8c85-5a220da2bbe7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|獻忠駐廬州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻忠駐廬州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "895072a3-89eb-54e3-a64a-d9c949fef827",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|立營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|立營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0ce2b0d7-764c-514a-8629-408efac40c3f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|壯勇者驅之攻城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|壯勇者驅之攻城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c9d11124-c846-57af-95df-0f0e356d63b8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|獻忠大隊距桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻忠大隊距桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "49765f3e-6d43-57e1-b615-ea915e0a987d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|驅至近城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|驅至近城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "08072aad-d3cc-5d98-9d17-5fc327d501d1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|有四大營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有四大營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b578b8a8-e2d3-5914-bdff-b6f20f627b1e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|各營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|各營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4f151871-7b79-5456-9b08-ac665f12a317",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5913c849-45c1-5be6-8350-deafed12309c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|獻忠自宿老營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻忠自宿老營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f38bb383-6237-52e1-8b27-e2ba5e56cd72",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|勇士固守營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|勇士固守營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4a969ec6-cac5-5cda-9dd9-14de24ed3cfa",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|有入其老營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有入其老營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2bebbc9a-9c46-55fb-bf5b-b51d0e1d16c2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|使攻取城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|使攻取城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "698f7e18-0cda-5088-9315-c644962b1fbe",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|固守桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|固守桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "eea424f8-a6c5-5116-904b-8d42052d7bfe",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|逾城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|逾城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0ee19f06-eb3e-55b9-ae7e-54cc31235ce3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|方鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|方鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0305b38a-7f94-5a10-919e-f1f8df1c9dc2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|當獻忠犯桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|當獻忠犯桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "61159c86-9ebd-5a67-a8c6-2a182d7ccdd6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|吾昔日在廬州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|吾昔日在廬州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "998a2a4c-a9c8-5549-872c-d7a2e01d7d0c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|九月獻忠圍桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|九月獻忠圍桐城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "57ed6964-9411-54f6-a250-e23d43f0809a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|路梗塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|路梗塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e04fa292-e513-546d-b1bb-b72991d17c4d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|杭州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|杭州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8761ab3b-bee5-503f-bce7-b53f3e4f16b3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|天下城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天下城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cfd53060-d300-578e-8f22-2c5ac10e07e2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|次謁並及關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|次謁並及關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ac2d959c-7d48-5ae8-8dec-44af3fd73838",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|讀書於洛社道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|讀書於洛社道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9467054c-77d7-5ea2-b391-6d2909dc7b10",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|經全州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|經全州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7826847f-5c11-57bb-a050-5ff1f0cfaca2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|本鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|本鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "259fb677-ff96-514e-a3d8-45a4e16d0088",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|為百姓城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|為百姓城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2bea3ed0-5e5e-54fe-802f-5e0a531bdb6e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|有一道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有一道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1007e67e-3a21-5b6e-a2f4-87091b6a1a75",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|吾錫城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|吾錫城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d102a8a2-31af-5d2d-b819-3ff18384b273",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|鄉城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|鄉城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ae5e2e8d-a3b5-5922-984d-28d903b8566a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二十二日知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二十二日知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2057d9d9-f974-5123-9527-d460c3bef3a6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8d67804e-7da6-56d2-a5f2-8bcab0ebdbf8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蘇州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蘇州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fe07307f-d173-56e4-9b46-78fa58860715",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|山東諸省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|山東諸省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f0a67036-4771-5032-9ab4-22ea4b07e5ed",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|選南城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|選南城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b8499128-9299-589e-bf8e-e3bc1a3cf6ee",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|靖鹵邊堡: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|靖鹵邊堡",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e4576c37-4bf2-5db3-af8f-b66f383341a9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|固鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|固鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e058ff05-1808-57de-af2a-6189fd31aefb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|歷城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|歷城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f6ffdf6e-d637-58f8-b2c5-f24ddd79c940",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|順天府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|順天府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "23bbd2d4-ade5-5666-8e94-da123d10c40b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四應不給除薊鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四應不給除薊鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3ee9cd4a-8048-5b50-a52e-4876bd185cf4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|報又聞逃兵充塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|報又聞逃兵充塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c2a8558e-63bf-54fe-95b8-8896efbdb3a2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|總理河道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|總理河道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2dad0767-3afa-56c9-b9b7-bf4e1e95bf93",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|補大同知府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|補大同知府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f40f6867-fc87-5351-820f-795646adea0c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|間今已數月各省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|間今已數月各省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6ab292b2-68c0-5bf4-b307-eae816dc8701",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|升等當敵兵臨城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|升等當敵兵臨城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "deed74f6-f3e1-5bf0-8042-0a870f6c028e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|撫建築錦杏二城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|撫建築錦杏二城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cecb265e-8725-5b24-874b-e7b642a9eae7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|社君臣痛加修省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|社君臣痛加修省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c57aa76a-b042-5329-8bca-adf1c91f46cf",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|関薊督張鳳翼驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|関薊督張鳳翼驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "50fb9e0a-4f8b-5161-a3b0-befa3985e200",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|縂理河道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|縂理河道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a7b81728-6ee6-5873-b9f8-31ba8c3cc328",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|按秦事竣觧節省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|按秦事竣觧節省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0c61408a-3220-59e4-8eaf-3f1a7e5a9980",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|守西便門前府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守西便門前府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ef9fc257-5210-5481-ae84-bc7b7499d379",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|處永灤規圖天津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|處永灤規圖天津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3466c944-5e97-55a1-80a2-121b4880de85",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|撫許如蘭以薊州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|撫許如蘭以薊州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "100c0f01-7494-5eb6-b489-9335b8a8b701",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一千名給永平道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一千名給永平道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9a90847b-c153-5f2a-bfc6-b808685b6c53",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|山東道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|山東道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e853bfe8-86eb-5fb9-ab37-49f1360bcc96",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|若干添入灤州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|若干添入灤州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6868cb05-68bd-5590-bc40-a424249c85e6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|守兩著易守之城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守兩著易守之城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0a46eb03-0967-5362-bc6e-8d03487ec286",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|來同等挈家出城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|來同等挈家出城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f4a39aa5-a047-53a9-884a-d296fb7285d5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|守西便門豊城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守西便門豊城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "31e9f93b-5287-5861-b100-833e67568bee",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|貴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|貴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "95f624cc-4171-54ab-8b3a-2246b6ce112b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|苗羙於白家嶺: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|苗羙於白家嶺",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "40e47d23-5dde-57d5-9178-dbb0cf53edf4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|畿輔孔棘而中州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|畿輔孔棘而中州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7882359e-7cb6-5174-85e6-798eb5c57a48",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|天津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "55bc5541-4545-51bf-9c7a-2e98e427d7e7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|不失原額在薊州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|不失原額在薊州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3f8a8014-6f5d-5227-8422-b2315799c278",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|龍武中左右三營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|龍武中左右三營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d1565e94-89b3-52a6-abe1-553e9cfd7b62",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|遵永地方多事省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|遵永地方多事省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ad592394-9bb5-5828-b934-6ed0cf944a24",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|月因再疏請點營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|月因再疏請點營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9308d2ae-3b24-595d-8df4-ccdcd3f3be58",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|谷昌黎豊潤諸縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|谷昌黎豊潤諸縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8a0d928d-589d-5959-9250-f30b75b7ed31",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|冠服敕書管理府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|冠服敕書管理府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d52aec5d-3ae8-5c18-a347-68e250cd7b1d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以二卵而棄干城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以二卵而棄干城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "24e5353e-8398-5215-9c30-cebdfd274dfa",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|收戶觧有觧戶驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|收戶觧有觧戶驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "341c662d-a136-596a-a1fa-26c217172ee9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|腳價官委人買驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|腳價官委人買驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1ecca32e-374e-50d2-8988-83d1b01715a8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何朝宗差錦衣衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何朝宗差錦衣衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9658fa57-f875-5eb5-b9e7-5ab3ec4741b2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|佳胤張鳳翮年道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|佳胤張鳳翮年道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "bc771305-a9c5-539e-b538-cf3bee1aa459",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|學濶奏旌阿迷州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|學濶奏旌阿迷州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b7b69ad6-576b-5188-89af-9e59b13804f3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|學濶又疏觧節省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|學濶又疏觧節省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3f1eee5a-b77a-59c4-86f2-1d795ff4104e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|宣府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|宣府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c25e2921-e924-5316-8434-174df2a7033b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四川按察使常道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四川按察使常道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e9759d64-1149-5644-a216-e58700c3c6b5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|都察院及錦衣衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|都察院及錦衣衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "aa6fb54f-6063-5586-abe2-e88a338243ad",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|加陞分廵九江道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|加陞分廵九江道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "40963f75-f229-51e1-b83f-14c89f87c029",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|鳳陽府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|鳳陽府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4e9ed09e-49be-57e2-8798-89b741276e92",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|陝西援兵過中州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|陝西援兵過中州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "84bf4d49-9531-5ed7-8b99-00930f6ad59f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|裁餉司以歸兵道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|裁餉司以歸兵道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b45cfb01-0524-51fe-b0fd-02c368be8601",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|八日新推山海鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|八日新推山海鎮",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "59ab8120-2ac3-560b-ab63-229310ff40ff",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|百餘名東防薊州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|百餘名東防薊州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "16aab2d6-4e32-5a53-9087-1ce9975f6591",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|東城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|東城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8692dfdb-0a2f-5336-a5e1-7f6f184df25d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|度隔營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|度隔營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2c28410c-954e-5c2b-8ff6-c7b97864f075",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以分守下川南道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以分守下川南道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "79646fc8-ac0a-504e-a2b8-d52ddfbc3834",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|封疏請給假歸省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|封疏請給假歸省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9ca6d679-6784-509f-b430-df0479fb11ca",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|王純臣大陵衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王純臣大陵衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0dd6875f-619e-5608-9e32-2eded1e82057",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|王子順攻蒲縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王子順攻蒲縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ebe15c96-4bb0-5ddc-8e44-69eaa30c71f0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|良鄉死難除知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|良鄉死難除知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ac7e1217-058b-572a-b2ce-46a9b3589513",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|添額二千匹京營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|添額二千匹京營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a74863d1-efdb-5a07-9888-dcb77d09efed",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|應今天下世道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|應今天下世道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c7914045-cce1-5709-a279-aa4cbff315fe",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|則上下交而其道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|則上下交而其道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "af667d2e-c784-5f42-b8e9-350429ac8579",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|上召對之際科道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|上召對之際科道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7f4e2642-e4e9-538f-a850-70349646a5aa",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|旱風霾委宜修省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|旱風霾委宜修省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3404e783-4311-5281-8884-ca427ef12355",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以登州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以登州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8f3a1fc3-e529-57d0-8752-ec14ce015308",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四川道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四川道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5b079e4d-85d6-554c-b27c-a4dbec9934a1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|王阿吉哥攻潼關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王阿吉哥攻潼關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "27233bb2-819e-56ac-b138-3d44de06a6d8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|都城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|都城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2d5ea2d5-2d94-5bb6-ba16-bd64e966bd43",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|谁谓天道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|谁谓天道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a5a079b6-a12d-5fe6-82b4-99c36e715fa2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜豫王自孟縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜豫王自孟縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "13d3d8a3-453d-519d-a223-723529f07767",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|盜掠汀州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|盜掠汀州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "eaf7126e-c5e4-5862-9a0d-a875aa2df0dd",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|剿河北潼關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|剿河北潼關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9e20a5e1-2558-5066-91f5-1094251c7793",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|起鄒之麟應天府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|起鄒之麟應天府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "063cd1ed-6b46-5027-b7b6-2bc37e2530b3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|國殺高傑于睢州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|國殺高傑于睢州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2119750b-dab5-5b3a-9191-938b24e16263",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|掠載道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|掠載道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4da8789c-e48a-542a-9ca2-96c03fbe2422",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|連攻揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|連攻揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "da0c688b-b3b3-5982-b4b1-15fef4ce3d17",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|傑營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|傑營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1d0c7e2d-d6d4-5a48-a841-6c86b2a511a2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|設五省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|設五省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cec6ff72-0f91-59fe-8b2f-19ed6e71f33b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|張應京: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|張應京",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "61e061f8-2693-54a3-a348-4e97b047cacd",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奏全州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奏全州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "25605833-62c3-53d0-88fc-a43af8211c8e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|賈登聯回貴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|賈登聯回貴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8e723572-82bb-53d7-bebc-b804ea81e80e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|勇衞營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|勇衞營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1af56622-ef11-5383-b7a0-974975d18ce9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|頭軍百餘入杭州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|頭軍百餘入杭州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c0639707-4d68-5a4b-a2bf-7c79d367b7d8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|敗淸虜于陳州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|敗淸虜于陳州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "440fcca7-04f7-51f5-86b9-e4eb8eb8fc90",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|孫元德覈報蘇州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|孫元德覈報蘇州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2b017c86-a6b2-57cd-bf5c-133f7a8dfaed",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|嚴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|嚴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "769a4cd3-16de-59e9-8dc0-26d313fbb268",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|分別京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|分別京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0f9e7026-86d2-5b4b-b11d-47f94dcb5ba8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|舊福府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|舊福府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8bbb6e90-5fea-5e6b-9937-b34119fb5e28",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|數內五萬供徐州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|數內五萬供徐州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d10b16f0-3e29-5ce9-8ffd-1ff04b9e5af9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一萬五千供泗州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一萬五千供泗州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7e7208b9-df61-59ee-bf7d-79feed2b304d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|議將淮揚兩關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|議將淮揚兩關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "af3223f8-4d8d-5f4c-a247-054646cb73f7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|佐三分此時北道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|佐三分此時北道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "db1937d8-dc2e-5b0b-ac97-91dc0f4da82b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奬太監盧九德營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奬太監盧九德營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "09b75836-2983-5716-8eee-cc6b60ff141c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|屯重兵于靑州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|屯重兵于靑州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "646e7e5d-44f2-50d3-adfc-bf0fdaf53d3a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|監孫元德報常州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|監孫元德報常州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "696f5890-aed3-5342-abea-8687a93e7337",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|事孫茂英署水營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|事孫茂英署水營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "80ab08ab-a86a-578e-a713-e6f05563515d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|入京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|入京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e6dcfd6f-9361-5316-9122-7de8b9585cde",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奉入京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奉入京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3fedbc0e-d68b-5a74-978a-cb20ad2fc285",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|隨戒營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|隨戒營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "aea4c081-8ec8-5981-8c98-bdff64de4efb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|日東宮內臣于城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|日東宮內臣于城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ea8eb38a-8ce6-5ff7-9900-59f5be7a9f29",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|少年嘗留杭州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|少年嘗留杭州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fa1f85cd-677b-5d5c-b621-12659b4c176f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一時道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一時道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e1616cae-494c-5a0e-9c1f-0e2f3836a511",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|夜下中城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|夜下中城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "36644dca-2e58-5651-9d6b-370ed9f3fe63",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|臣名總督四省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|臣名總督四省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "be5139fa-01ef-5719-a531-afddc342e754",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|駉奏淸虜分三道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|駉奏淸虜分三道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cf77792e-2aaa-5d5a-ac80-e8498a54497b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|增雲南貴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|增雲南貴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2f056f6b-4682-5c85-8b94-be0a6769c03f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|者三宥八議之道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|者三宥八議之道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0ea4e578-d16d-58bf-9794-d503ad3215e2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|某月日城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|某月日城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2b0813a2-29a3-5e94-bd66-59cb68642e44",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|振武衞營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|振武衞營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cea4f787-fc31-58c8-806b-7965288a8a51",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜趨徐州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜趨徐州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "136e39a0-73a4-52e1-a877-0a4d84a3c1d2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|願陛下省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|願陛下省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6c210c0a-dbf4-554c-bcc8-b27b4d85e3b6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|清虜陷潁州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清虜陷潁州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fe732a1a-12b5-5dfe-81df-03d2356d9338",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|此自關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|此自關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2221dbb0-15ce-510b-a692-d72b18a17e30",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|監盧九德往揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|監盧九德往揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "17ade5bb-10bd-586c-8722-fe0c3175e4cb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|其城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|其城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f5a48ada-cef4-59cf-9a8b-b132b24dcf52",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|清東安縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清東安縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9c130362-8bac-5a58-b70a-201970f8620c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜至鳳阿營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜至鳳阿營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "77d83b3a-0cd3-508b-bb7e-07d20408a195",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|令民運米薪入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|令民運米薪入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cf3377d5-1fa7-5087-9fa9-d5ab3184ee21",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜至泗州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜至泗州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9d5bb250-9adf-5c9e-8930-44a6632bac47",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜分道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜分道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "efcf9f5c-470c-5e00-8921-ce39f3a1677b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|士元亦踉蹌入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|士元亦踉蹌入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5d1b1dd5-92d8-5fc9-8cc5-d831c0ae257c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|夜走泰州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|夜走泰州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b3cd5982-bcd1-598f-911a-4600c6ff04c1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|距揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|距揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "eea76238-9012-5dd6-ab29-30815e09a5b9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜至揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜至揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0bfa4ed1-f746-5a8a-a356-78ec6774a7e5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|清虜晨攻揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清虜晨攻揚州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4056cdad-c857-593c-ad0b-17550c5cead4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而驅士民于城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而驅士民于城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6beca74f-8f91-5ad7-a314-8eea4dc82242",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|左夢庚兵攻池州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|左夢庚兵攻池州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ff2a51e3-d9d5-5768-b9aa-f2d77743dbe6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|馬士英以貴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|馬士英以貴州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "37d815c6-bbcc-5f26-800c-1360dd182231",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|龍潭驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|龍潭驛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c8397eab-9796-5f21-a751-f2a3e58ba67b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|沿道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|沿道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6d38c638-fc4f-53af-a452-f74da51c8a6f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|名馬得功及水營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|名馬得功及水營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5f5c4263-c7d0-5ab3-921f-572097aaa0fe",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|諭各城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|諭各城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e4b06f62-2171-5925-9278-a5db957dc85d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|之龍禁城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|之龍禁城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "09beb701-a137-5662-ba78-329fb0c6248b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|余繫中城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|余繫中城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "23136f94-d7e6-5bcf-9859-0711917dac42",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|趙之龍召勇衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|趙之龍召勇衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b975cf38-3805-5e48-bd67-8be6d8a5b9c0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|忻城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|忻城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "197b3428-bc4c-5701-b94e-ef33a73ed64c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|知州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|知州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d93d5c17-ed92-586e-8f4c-b9ab9865cc51",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以其閉城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以其閉城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2d3e036a-5078-59fd-a698-b20d42cf2a18",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|叩首請豫王入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|叩首請豫王入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "17037700-0ce9-5781-be4e-6affd235f9af",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|胡騎五百入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|胡騎五百入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "46cd9ea0-d703-5553-85ed-bf35914e2157",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|之龍並清騎入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|之龍並清騎入城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5327e37d-019a-58ca-ae44-2daafb75362d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|所掠各還江寧縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|所掠各還江寧縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a84924a8-d673-5ea7-8daa-370c5220a4f1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|卿黃家鼒等分道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|卿黃家鼒等分道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ca89abdf-2396-599e-b792-53804f552d7c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|意侯劉孔昭閉城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|意侯劉孔昭閉城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f46de315-b985-5d67-af82-465c068cfac8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|國公黃得功行營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|國公黃得功行營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "eae39c73-6971-5054-80ec-b91166bf8a4a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|陛下固守京城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|陛下固守京城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "19503c09-c607-5004-b046-91699fa60361",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蕪湖知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蕪湖知縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a7713bb6-7f89-505c-acf5-30310ea86ff7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|歲躪城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|歲躪城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9f04be24-517b-5e67-ac67-a62c1b21fa76",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|戒一語勿涉關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|戒一語勿涉關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "499706d4-3ed4-58ac-9b09-bd76e7f06468",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|入關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|入關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ef0ea955-f0ea-5d13-b6e7-df67aa13c7c5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一時津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一時津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "48705c68-1ab3-5426-8f4d-3f042bdf54d7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一旦城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一旦城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8ce4b9e8-dd7e-50dc-a46d-88fd5e9a5847",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|背城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|背城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a4dc4a81-265f-5bf3-9c86-45a4294b064a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|如營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|如營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "829e38d0-8f0d-5558-8cc1-dc7c2b1efcdb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|師潰二關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|師潰二關",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ebc8b06f-d200-55ad-a196-afae69f6235b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|後唐愍帝走衞州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|後唐愍帝走衞州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "faef0090-8e2c-56dd-876e-e9fe8803e01f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|臣班迎道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|臣班迎道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "05c1cbb7-1016-5f56-b918-57388d9fc401",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|黃得功營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|黃得功營",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5c86f951-f17f-541c-b0c7-708129cfaa50",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|餫餉不仰藉於縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|餫餉不仰藉於縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ceeec8cb-74e1-56b0-893f-b73b2576da09",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|明一代理財之道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|明一代理財之道",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "46e4759b-0fc3-581d-94a0-91b0d59bdf38",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|中書省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|中書省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3e6f54a8-67e1-5d61-ae9d-36480c4cc328",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|置鄖陽府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|置鄖陽府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d90a66ce-c628-56f6-9199-018d830ca968",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|散處諸府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|散處諸府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3f73afa4-a629-546c-9e0a-ceb2223db8d0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|江民二萬戶於京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|江民二萬戶於京師",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e7ce2bdc-5c7c-5fe5-b5bb-89515ed9c9a1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|天下府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天下府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0aa38975-266d-555b-a12a-3945310b9515",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|應天十八府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|應天十八府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f70095b3-f280-5dc6-ae7d-b68aa5d41a0b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c9c61fc7-6982-5b0c-b9f6-e2ccb03e8690",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|生武淳等分行州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|生武淳等分行州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "00eaaa94-667c-5138-8a3c-52c466555853",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|北方近城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|北方近城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2ffade30-c4df-554a-aaee-2c8c793cb2c8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|每歲中書省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|每歲中書省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e460888a-d656-5915-b330-da25a7e60027",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|廣東無籓府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|廣東無籓府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a7534bd6-8554-5111-b0cf-3aa443460267",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|後福建諸州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|後福建諸州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d939f721-6485-53ba-91b7-de716e92086f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|立民兵萬戶府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|立民兵萬戶府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2519941d-7bdc-5e0a-b474-897743a93c56",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|及直隸淮安諸府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|及直隸淮安諸府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "59060183-ab96-51ec-872d-c6049b365bbe",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四川西南至船城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四川西南至船城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c6ea203b-1948-5052-8147-d19842bf989a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|天下衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天下衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6ece3c76-162b-5548-a7a5-44d231abbc17",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|三分守城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|三分守城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f566ef39-5f12-5818-9882-55b918df5a1e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二分守城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二分守城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b1aaa2bc-64f4-5ff1-bf90-6a1cdddc3b33",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|餘糧為本衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|餘糧為本衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7ae99cf7-759d-5628-9a12-a9af0d7a5a29",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|太原左衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|太原左衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0a6637c7-2443-5b33-8a11-18c986c7809f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|湖廣諸衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|湖廣諸衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7dab7789-92ae-5c19-b9e2-1a699cb292aa",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|禁衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|禁衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d959350e-2564-5940-9b2d-d26ae3dc60ec",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|分遼東各衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|分遼東各衛",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f2df736a-d3cd-5dc6-9fd9-967d8faa578f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|請仿古募民實塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|請仿古募民實塞",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2f1eda2a-905b-58fa-9cdd-3b1a2bfcb528",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|李繼貞巡撫天津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|李繼貞巡撫天津",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4a2422f3-941d-518b-9a84-b90d2b09774a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奉禦趙瑄獻雄縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奉禦趙瑄獻雄縣",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fcf2f62c-ed3d-58e6-8e0e-a4db04f3d242",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|兗州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|兗州",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d48e0bb2-b6ee-50d9-b35d-eb79db1b7feb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|王府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c4d3398d-16a6-5caf-858b-b6611d482a65",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|之際百姓充實府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|之際百姓充實府",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "976625e8-a44d-5ee7-b3b6-d927f10c7113",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|聞及郊祀中書省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|聞及郊祀中書省",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c62f3099-d450-538e-92b4-6e90d9180987",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|皇莊牧馬草場城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|皇莊牧馬草場城",
     "scope_key": "GLOBAL",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0ee6cf23-b120-575a-90b6-8c82965c3c19",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|UNRESOLVED_PLACE: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|UNRESOLVED_PLACE",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6dde787e-cf17-5b54-b101-0ca0a60c5ccb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|惟關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|惟關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a1b9f0db-a8d9-5fad-8d68-8871cf9b446b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|錫老稚以爭入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|錫老稚以爭入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e8b89c53-3806-5ad3-951b-ea4e87b1bc0b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|唐貞元二年京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|唐貞元二年京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "34899e42-1e81-5f09-9344-411376a39221",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四月京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四月京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ccf37636-1642-542f-b247-28ce56fb0d02",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|六月甲子夜京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|六月甲子夜京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "798f7bc8-b998-56b6-aae7-ad0ee1e9a180",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|撫順城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|撫順城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9eff2519-f389-5a66-ace7-7e3ad978aabf",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e9678238-eadc-554a-80f4-551ae7590fb7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|驅馬五路入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|驅馬五路入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c19faf84-5f2a-5506-bd56-103aaf33ccdc",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|闔城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|闔城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ddb99811-dba9-532c-b791-f33102e1b718",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|報大兵已入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|報大兵已入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "64125f13-0c83-5fd4-8bca-94cafe98f461",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|清河城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清河城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "48212017-bb55-58e0-80eb-02901ceb82be",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|稱建州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|稱建州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a237a94f-1d28-5e8f-8e3c-671b788aef22",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|白家沖三堡: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|白家沖三堡",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5d01a6d1-6d73-5c99-854e-ac90a6646b6f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|從鴉鶻關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|從鴉鶻關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d7aa9dc3-3e7b-5123-b6c9-e4a065faf107",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a3954297-6f6f-5642-a31c-252c46d82036",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|參車數十乘入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|參車數十乘入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cc723654-02af-5922-82a4-c4976a6aa274",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一軍與北關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一軍與北關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "618a2012-f92d-590f-9980-f2cb62856773",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|當征關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|當征關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a76ca9a7-1747-5f4c-866c-d8e83119b52a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|赴司道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|赴司道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "73ef9f03-a321-5b6f-99fe-2ffb42b4aef3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|晨馳至劉將軍營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|晨馳至劉將軍營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9cc3e7db-d773-5033-abe6-5208ee3438e7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|幸抵敵城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|幸抵敵城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a97394ff-ec0b-52e3-a713-8ad230a16711",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|師抵城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|師抵城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b7468631-666c-58cb-aa7c-3d3bd3757739",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|此去敵城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|此去敵城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3e60a643-0e72-5de8-8022-447aa87419a4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|令諸將拔營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|令諸將拔營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "21414f1f-8074-59be-98b7-33572c1ab6ba",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|設杜先入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|設杜先入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "039e834c-771c-50dc-8233-7528f209c1da",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|劉綎破播州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|劉綎破播州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a33810c5-52aa-5a1b-b7b0-322000c6e852",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|聞滁州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|聞滁州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ad132c8f-745d-5d4e-bbd4-32049bdf6243",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|每戰還營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|每戰還營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "80e383d3-9d15-5abe-b31c-92b89c54b6c9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|李如柏總遼鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|李如柏總遼鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "68997cfb-aaa9-558f-9b2b-401c87fca1a0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|海州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|海州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a684436c-4c7c-5840-b6a3-24baef711491",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|白氣直罩城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|白氣直罩城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ebb4e485-65c5-57f8-a16a-26222889f1e0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|從靖安堡: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|從靖安堡",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ec6d3bb8-d3bd-56e9-97d9-c9e87f6ef385",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|遇節等從撫順關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|遇節等從撫順關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3cef20ed-bebe-5283-a801-b24654ae8a24",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|懷忠等從鴉鶻關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|懷忠等從鴉鶻關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "99654bbb-865e-52ea-8b98-a08ceacce28e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二十日京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二十日京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6cab0a00-6b9d-5482-9bb8-17d22f28e6a3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|杜松越五嶺: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|杜松越五嶺",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b93861d2-a68e-5bc8-b1bb-0e60dd6c6222",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|林改由三坌出塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|林改由三坌出塞",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "691da9b0-d87d-5b65-b544-683487a1fb8a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|勝兵圍馬林於關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|勝兵圍馬林於關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9596f040-29f5-526a-b43c-652573d90e27",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二寨俱敵營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二寨俱敵營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a9f9ddf9-324a-51d8-a6d0-86d6d4626613",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|駐營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|駐營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1bbf8a87-1cc5-5837-b94e-5598acd80b18",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何不以大將當關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何不以大將當關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "84b9599f-557d-5e3d-81fe-9db197159db6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|松乃密遣人進關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|松乃密遣人進關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c8ae9c01-ff9e-5da8-8994-1ad6637baffb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|壞此長城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|壞此長城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c0237c2b-3c20-530b-af2d-9eda6f3ae61f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|孤城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|孤城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ef0b50a2-64b7-5ef5-b2c0-759a71624c6e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以三萬圍鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以三萬圍鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5e163b7e-cf3e-5f9b-9c11-94eb209f0680",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|南方天上懸一關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|南方天上懸一關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "bd10ac46-8153-5e3e-9fca-0efe58e902a0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|袁應泰為淮徐道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|袁應泰為淮徐道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "91f67410-0d99-5db8-b42a-d8e657f3836e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|言有馬三道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|言有馬三道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1fd87020-e4a1-5bfb-921d-9da40f64a283",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|此不過借此以塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|此不過借此以塞",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f1093d8c-fff1-594c-a5c2-b5f982ee349a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以萬騎由撫順關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以萬騎由撫順關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d160157b-f04b-5d01-8b06-06279c98b79d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|臨鞏闌州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|臨鞏闌州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "189a174d-6895-5712-8eb6-b723cd019707",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一入鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一入鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f301d810-c8e8-5206-8696-7bc859905ade",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|商船盼不到關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|商船盼不到關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c0442619-7ad6-5c15-a3b5-c8aaf4f372f3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|所過驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|所過驛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d0103792-c33a-55ac-afcd-dcac200f310f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蹌跟出關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蹌跟出關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d38d1039-5ff4-57e2-8282-8c3c320fe25e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|各道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|各道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ac31c33d-8de1-55c9-b274-bb736ba4c98a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蒲伊汛等城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蒲伊汛等城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "213394aa-1d3e-5c20-a282-a0aaa28f50e1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|去秋遼城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|去秋遼城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4a9df5ee-8c0a-567e-899d-ae1082b26f21",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|有邊才數年經營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有邊才數年經營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e0e339c5-e341-5931-8d3e-c9f1e32f88a4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|愀然噤口不敢道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|愀然噤口不敢道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "94df137e-f8f3-5bfa-be98-72bd10b63d11",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何非臺省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何非臺省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "54f22ed6-4f55-5744-a9e5-134bae79089e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|若此後議論不省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|若此後議論不省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f0b304ec-7f30-515c-8aa0-613a705d868e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|常熟縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|常熟縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "66e80190-f822-5293-aff0-4b9d5bfb0de4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|求二官關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|求二官關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5b6f40b7-1243-55f0-867d-d91ce110abd6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|太倉州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|太倉州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c4e79b86-c3aa-5fd5-b674-6a603a3513ec",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|前臨川知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|前臨川知縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d1d288ae-3e65-5e48-9acf-e815fece661d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而蘇州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而蘇州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "48f36e72-0798-567c-b93e-5aa2401ce009",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|若夫輔成君道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|若夫輔成君道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "40c5523f-7e6e-58a2-bce5-2eb7ebff025e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|左諭德黃道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|左諭德黃道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "27567c6f-c7e6-5f57-9e7c-52ad92c4b186",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|新安衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|新安衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "34d6b55e-9ca6-501d-85c1-9bbf75317c12",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "70c4d278-7648-5b78-93d2-58765ba961ff",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|胡爾儀見在關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|胡爾儀見在關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a644f4f9-6e27-5ad3-883f-fd7872c5e3cc",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|邊騎兩簿都城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|邊騎兩簿都城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cc85651c-e889-5aac-954a-224edcf4e7b1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|永平道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|永平道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e9e0db4b-75d9-5b40-980c-4105808551aa",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|為安廬道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|為安廬道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2d329df8-374c-53ab-b532-b462ae33c818",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|丑八月上欲巡城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|丑八月上欲巡城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a41c9fee-7dce-5a86-8ab6-3d7d5dd5f173",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|豈不註念城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|豈不註念城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "75a35049-9153-528f-bebd-b12f54740345",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|親履內外城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|親履內外城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8c95679e-8fee-53aa-992d-d5abf4793c4b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|究竟於城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|究竟於城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "60d86464-c8a7-5198-9e35-5a9808177271",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而圖數十里之城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而圖數十里之城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9aea1ef1-599d-5736-acdb-e7cc640bee37",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|黃道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|黃道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9d236b49-0826-5c0d-97e5-9c50fe9d3f23",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|事中馮元飆言道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|事中馮元飆言道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "02cfe44d-a7a1-5441-88c9-002653e6bc04",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|本縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|本縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a8b9b9b0-0fc8-55ec-95cc-97558502d3b0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|群赴縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|群赴縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7beefafb-4fc3-5cfa-bd0f-9c0a21a537f9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|合各撫鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|合各撫鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e340f353-46d8-5284-a37f-ba8f5c771af1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|鄖襄賊犯荊州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|鄖襄賊犯荊州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b6cd0302-2818-539b-84e0-ab4a5217e944",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9ec9ddc4-ef5c-5782-8094-2652c4dc2aba",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|沿江營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|沿江營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "26a1848e-3477-5dff-852f-ee8d4e68a444",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|玉大破賊於舒城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|玉大破賊於舒城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cb8c871a-4f2b-509a-aca8-9c0f9ece31ec",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|明敗賊於細石嶺: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|明敗賊於細石嶺",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5193723d-ecff-5b61-8af3-f219c529afe3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|始自舒城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|始自舒城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "77ca3d1e-6e3f-5d40-9843-c41b7de46394",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|安慶立營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|安慶立營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "78285607-30d1-55c1-bb4f-09343293ace9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|至城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|至城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "dc3f69b6-9123-5ccf-ab97-68a4e7b62e8d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|攻城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|攻城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a278694e-c065-54c0-80f3-f3efbf22a146",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|入舒城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|入舒城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "770ecb31-1a7a-573b-8148-9b0c852c2c4b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|太監劉斌率京營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|太監劉斌率京營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "14675ad5-a4cd-53c5-b1e8-edc0b1c780b3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|授蘇州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|授蘇州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "99fcf262-5df5-52d5-bad9-233136ac2d92",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|程龍營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|程龍營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0b199415-ee18-5e65-9b6f-81553dc285a8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|擢太湖營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|擢太湖營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "24208f7f-4579-5051-9b8a-2024a3e06dc2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|猶率部下拔營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|猶率部下拔營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7b758432-bd48-56b2-911b-6fcf8c894502",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|素無城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|素無城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1646012e-a847-57dd-90af-3b0adee1989a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|止建土城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|止建土城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "66463abc-051b-5d4d-a114-a39c295cfd97",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|御史走間道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|御史走間道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "bf3dcd3d-70ce-5e60-90f9-d06de9925ec1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|中道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|中道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6d9333ea-707e-58ba-861b-2a2332b55cfb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蓋龍津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蓋龍津",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "74825c6f-da84-5293-b45e-e63e8e38c34f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|及是充斥於道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|及是充斥於道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f9ecaae5-0323-5762-816c-a126c2a5a019",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|如欲破遠城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|如欲破遠城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5d271040-09e8-5bd3-9778-7ba29b60606b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|遠者謂近賊之城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|遠者謂近賊之城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8b5245f3-889f-547e-9ddb-2e310eeadd61",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|豫築堅城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|豫築堅城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a9c883d9-ad5c-57fa-bf05-7e0029b4cbd8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|則不思築城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|則不思築城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2866fe4b-bfd3-5085-a056-3e8a2fc48477",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|山西汾州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|山西汾州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "23b758ff-b461-530a-abbb-9471b1aaa60b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|胸前有元文一道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|胸前有元文一道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6204072d-470a-59cf-896c-56289436bdaf",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|命巡城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|命巡城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6c2ae53a-35ac-5c3e-98c9-6d1c8e32ff4a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|賑京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|賑京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9c03d43e-e749-5412-83e7-c02b5003467e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|給京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|給京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "197b5cba-dffc-5550-85a9-a7bb90ad17e4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|余每省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|余每省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "61651e90-9c66-5d88-9e78-5e9203215519",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|推官知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|推官知縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "08a0aa9d-fed0-51f4-aa81-70723f3cdf26",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|上遂以道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|上遂以道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "957c5cbb-2a25-5e79-8568-11f2abfe511f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|與道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|與道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6436f451-6735-5591-909f-6e319886ba94",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|詔道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|詔道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5ec236e2-7bc8-5aed-817d-106afbfad026",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|姚知府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|姚知府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4d7c767d-1d7c-5952-b291-2e386d5ed29e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|守道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "63cc0f3b-d472-562a-98f9-190404a55715",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|持走京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|持走京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ff7dbdd4-8906-580e-ac2c-554d0aa3bd7a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|安民在省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|安民在省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c7afe772-4916-5cca-a1c2-2bd38d75a636",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|下鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|下鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d87230d1-b50f-55a6-9320-3a8d83612a60",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|本邊塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|本邊塞",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9d59a4ef-3a9f-5eb2-bee8-4abc9e1aa596",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7dade8e3-c8e8-5208-a02f-6bf9548e52ac",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|連破四十八塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|連破四十八塞",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "de0cdba5-a0e3-51b6-87ef-73e32dda5bed",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奔谷城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奔谷城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "405e400a-ce8f-55c1-b4dc-8aaeb7b2cc1a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|楊嗣昌奏辟永州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|楊嗣昌奏辟永州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "71cbf477-f54f-5f8c-9688-dce5932c36de",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|立大剿營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|立大剿營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e2a2abb9-66d5-56ca-a890-74f5e6d3bdc0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|尋陷光州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|尋陷光州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1b56a77c-e968-57e0-accf-6965a2884a1b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|犯夔州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|犯夔州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e3b69de1-06fe-5d39-9a65-dc47e387ff10",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|發兵援夔州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|發兵援夔州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fc286fd9-f460-5aa8-b01b-3dbb6c1b85b1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|據重慶府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|據重慶府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "13a0da9f-f4ef-5f33-8602-3b8a98194525",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|援夔州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|援夔州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1b97ef26-f348-563d-9d0e-20e0fb2bc5ad",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|獻於太平縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻於太平縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3571b5ed-492e-5de0-b437-b40a16266615",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|掃其營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|掃其營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fb0e9a68-92c3-5e6a-8f36-13ff4f92c4c8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|羅田縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|羅田縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9b96803d-40d8-5fce-8906-3bc664c9169e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|於夔之土地嶺: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|於夔之土地嶺",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a1341d77-952a-5494-b4fa-d3246c044e74",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|劍州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|劍州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "10207277-f115-50ef-9505-ee8e66b5afb5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|張獻忠圍桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|張獻忠圍桐城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "bc6f610d-df98-5e5c-beb7-f5eef0d03afb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|樅陽鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|樅陽鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4154e1f4-de16-510f-8caf-515432afa89f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|獻忠駐廬州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻忠駐廬州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "71ded818-b2d2-5088-b447-438667d995b3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|立營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|立營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "12914faa-d132-5c26-bdef-63dc6c50aa56",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|壯勇者驅之攻城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|壯勇者驅之攻城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3335340e-42da-5a89-b9f1-7fde673bfa06",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|獻忠大隊距桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻忠大隊距桐城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7229400e-bfe2-5ac9-a0a5-dcd8a28978fb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|驅至近城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|驅至近城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "111d0828-9096-5f45-949f-69ff9c8cd2ac",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|有四大營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有四大營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1cbaaa0b-b599-5d03-8110-392836578bd1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|各營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|各營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1a12df72-7566-56f7-8c45-4c7467c1a1cd",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|桐城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "57dbc7b0-9030-579b-a7f2-1f211373377e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|獻忠自宿老營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|獻忠自宿老營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3cdd43df-e4c0-58d6-9183-551abe76dc66",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|勇士固守營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|勇士固守營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "19a9d501-a58c-5f39-afca-e9976e3458df",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|有入其老營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有入其老營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f14c4367-380e-58ec-9d98-6978c3fbe360",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|使攻取城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|使攻取城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2c1dbb12-ba0b-59a3-aeb9-a03ee9f2b48e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|固守桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|固守桐城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a5b2b54a-22d0-5d0a-a1a4-b4b1e9d6b9b7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|逾城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|逾城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8744b805-b786-5018-a080-d21fa2982427",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|方鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|方鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d264ef3a-c07d-53d9-a52f-d975c9316b89",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|當獻忠犯桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|當獻忠犯桐城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c2ac71e3-bb37-5e7b-9416-8c602cc02229",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|吾昔日在廬州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|吾昔日在廬州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1c0678df-d9d8-5b70-ad19-70f2608abe2c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|九月獻忠圍桐城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|九月獻忠圍桐城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "79805e78-2cec-520d-bb05-f9c1f93c17dd",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|路梗塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|路梗塞",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4c7ee5e1-6a8c-5066-82a1-97213f72944a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|杭州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|杭州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cbae4a07-a56a-5d87-abce-21a44cbe6dbe",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|天下城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天下城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a64c3540-8788-5a73-8340-3f5a32b611c3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|次謁並及關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|次謁並及關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "72b6cd92-a977-58a7-a84a-cf45deb774e7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|讀書於洛社道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|讀書於洛社道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "bc3a2564-c0ae-582d-9e8d-354d40fbafc9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|經全州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|經全州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "51cf24a5-1121-50d1-9005-ccc049b5520a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|本鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|本鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "15398825-1584-5f24-bb08-d3cca85c65a2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|為百姓城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|為百姓城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7bccd665-5cfa-5f39-8d64-cc4b5e216685",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|有一道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|有一道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "918bd688-9ab9-5202-a55f-732132c381fb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|吾錫城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|吾錫城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "84de3ce1-fe42-55e9-8c00-2b6cd3451263",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|鄉城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|鄉城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4ce8e955-8eee-5c6d-9847-d24519643d82",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二十二日知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二十二日知縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c92b7535-84a7-5592-87d9-79ee537efb36",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|知縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d7f57324-b1b2-578b-a4d4-5d747350450c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蘇州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蘇州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2270029b-fbd2-5684-abc0-6f586f476eab",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|山東諸省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|山東諸省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "68f681e7-43be-5de6-8fd5-15eb903ddba2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|選南城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|選南城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "70ff15d8-51c6-5a72-a788-ebef4287522b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|靖鹵邊堡: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|靖鹵邊堡",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6c1eff7f-7240-55ec-8bc9-6f152bbd8072",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|固鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|固鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "95ca3c1a-25f1-5671-88e7-2a310105be96",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|歷城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|歷城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "42cb9cd7-30bf-5eef-a3d5-29b96f71d76a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|順天府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|順天府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ad884c96-27e7-52d4-867d-07dd30794ba2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四應不給除薊鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四應不給除薊鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c37c02e8-3099-541a-8cee-d7afee4c8a59",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|報又聞逃兵充塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|報又聞逃兵充塞",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "087199b5-332e-5389-81ee-a7058718b979",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|總理河道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|總理河道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8e0e5304-ced8-52d2-8888-51d4d3e0e1c6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|補大同知府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|補大同知府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "20b57eaf-0628-57c2-8bb7-0f2f29202100",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|間今已數月各省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|間今已數月各省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "db68c489-cb8d-556a-bc02-941a1d561a02",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|升等當敵兵臨城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|升等當敵兵臨城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "45ce78a9-bafc-557e-89b0-38c0d9a6c9cb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|撫建築錦杏二城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|撫建築錦杏二城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ff929d75-ae18-58a3-87bd-49fe915b20c8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|社君臣痛加修省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|社君臣痛加修省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "39b054fb-2e5c-5b52-acdc-cde2b2efc73a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|関薊督張鳳翼驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|関薊督張鳳翼驛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7d4de8c6-f48b-511a-96ac-eff19f69f4fa",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|縂理河道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|縂理河道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "86b3cad4-5c46-54ad-a17e-135a366d3d2f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|按秦事竣觧節省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|按秦事竣觧節省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "20b21d48-90e2-57ff-be0f-46f326dc60ed",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|守西便門前府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守西便門前府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "931f9f9a-114d-5300-8bdd-a76b36949d04",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|處永灤規圖天津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|處永灤規圖天津",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cd56b835-0967-564c-9380-fb71cf95dd9d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|撫許如蘭以薊州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|撫許如蘭以薊州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5786b4b1-13bc-56da-bdf1-30493156be0a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一千名給永平道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一千名給永平道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1c6ffa02-8714-5e68-9d1c-8257b3df0913",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|山東道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|山東道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6bd67913-39b4-58d7-bec8-2890ec470110",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|若干添入灤州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|若干添入灤州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6dcd3e29-b651-500c-8a9e-e33ca5641130",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|守兩著易守之城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守兩著易守之城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fd40ae1a-a1c1-5735-8d38-ed2ea7b357a2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|來同等挈家出城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|來同等挈家出城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "dda717d1-5cd2-53bd-873e-596d98863f93",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|守西便門豊城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|守西便門豊城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "db1175ae-6f38-5694-90b7-07e847684be2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|貴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|貴州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "db11e9bf-8c88-500a-a428-02cc6b01d4b1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|苗羙於白家嶺: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|苗羙於白家嶺",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1175f3f3-8520-532b-b00b-f0263f643c97",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|畿輔孔棘而中州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|畿輔孔棘而中州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2b24f894-43fd-56ae-9eae-7e2bacfd579f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|天津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天津",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "af6b4c75-845f-5f44-9b99-d028fffc06dd",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|不失原額在薊州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|不失原額在薊州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c7ce2814-7064-52e9-8805-b8441c8bfcfb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|龍武中左右三營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|龍武中左右三營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b42e9d4e-c636-53d3-8d10-97630b9ff591",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|遵永地方多事省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|遵永地方多事省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b5590a73-45af-59f3-a9e3-97f52c25b541",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|月因再疏請點營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|月因再疏請點營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "16eb1f12-c7fb-5bc8-b146-5c12c3a3a7af",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|谷昌黎豊潤諸縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|谷昌黎豊潤諸縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "61936d84-dd93-5dea-b17d-745c342e0498",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|冠服敕書管理府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|冠服敕書管理府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "274bba69-7029-570c-825e-ba7ae4baba36",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以二卵而棄干城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以二卵而棄干城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2d0f4e8f-44d2-5203-a070-7acd264d6b6e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|收戶觧有觧戶驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|收戶觧有觧戶驛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2e8b8e74-df20-5fc7-b358-d56e48fc7082",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|腳價官委人買驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|腳價官委人買驛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6c0fd720-3090-55c8-b461-66e9a1ad1de6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|何朝宗差錦衣衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|何朝宗差錦衣衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9c2c01b6-ad46-52a8-b4a5-090d5274d114",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|佳胤張鳳翮年道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|佳胤張鳳翮年道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e307c28a-2406-50fd-8cbf-3976d1b169f3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|學濶奏旌阿迷州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|學濶奏旌阿迷州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6cb14f38-2966-56eb-8883-6a34123f4bc1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|學濶又疏觧節省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|學濶又疏觧節省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b902a949-4726-50f2-b472-3a41d888b4ce",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|宣府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|宣府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8e2df1f1-486c-5957-9616-c172adfd2482",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四川按察使常道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四川按察使常道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "df69bad3-43bd-5e65-afb1-ae422eaf7f26",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|都察院及錦衣衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|都察院及錦衣衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fc2ebb8e-9e14-5f22-a82c-346293c0f387",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|加陞分廵九江道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|加陞分廵九江道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5e1cde35-6d27-5189-a971-0bbb196454f8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|鳳陽府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|鳳陽府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "466833c4-c01a-5f06-99f2-0cc0a725c2fe",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|陝西援兵過中州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|陝西援兵過中州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9b7bf7f0-af8a-5974-958d-03e72cfd3ac4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|裁餉司以歸兵道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|裁餉司以歸兵道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "378a1351-0a0c-59b3-b2c8-32d5def067f4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|八日新推山海鎮: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|八日新推山海鎮",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e3d38755-5d2a-5b7f-adeb-44257c0bfe33",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|百餘名東防薊州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|百餘名東防薊州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "96e28c03-ef95-5fdc-9cd9-16e7f9fe212e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|東城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|東城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e94ef3b7-0736-59c9-aa08-8a5771aad182",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|度隔營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|度隔營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9d837423-b532-51c8-997b-30ecb10e8011",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以分守下川南道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以分守下川南道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "173da3a1-6de2-5694-845a-ff6bba0bc38d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|封疏請給假歸省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|封疏請給假歸省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "46c649ce-33db-5549-ab31-f0baf0071174",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|王純臣大陵衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王純臣大陵衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a926c4d2-26b3-57dd-9107-a44f92565708",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|王子順攻蒲縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王子順攻蒲縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "72a8f0a9-8dfe-5d70-b793-aea8376860b1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|良鄉死難除知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|良鄉死難除知縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7610f000-15aa-5cbc-8b84-fc5489ebb6d6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|添額二千匹京營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|添額二千匹京營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a1f0799e-edc2-5839-9509-e4772335b2c5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|應今天下世道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|應今天下世道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "59a0cefc-b87c-51d3-bb09-0480a8a5d1b0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|則上下交而其道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|則上下交而其道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1a3483b9-e187-5724-bb5a-c129ddf47824",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|上召對之際科道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|上召對之際科道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d508f85c-2983-5ea0-ad67-65ca36ef796f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|旱風霾委宜修省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|旱風霾委宜修省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0db473f8-2c6d-5982-a47b-a39533208875",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以登州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以登州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "74bc8a8d-e7b8-5ad4-beb2-b9acd21b18f6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四川道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四川道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "bbc1f600-2a55-5aed-b700-81a1d269d956",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|王阿吉哥攻潼關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王阿吉哥攻潼關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "aa21dec1-e6ca-5dad-9dab-a18103cc9d07",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|都城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|都城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "bf362b6d-406e-548b-9446-fa45cc6290cd",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|谁谓天道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|谁谓天道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "13d044a4-b108-5d19-99b3-383110ba2848",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜豫王自孟縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜豫王自孟縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e7658371-e182-5831-b339-d04ad48a638b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|盜掠汀州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|盜掠汀州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "0dfacf36-7ea5-5e94-8c7c-3bf5e94656ea",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|剿河北潼關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|剿河北潼關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3e80b0b7-4512-5229-a86b-2bf7cee69160",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|起鄒之麟應天府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|起鄒之麟應天府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b7a74cf9-c58c-5ee1-92a3-76203b8e69a8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|國殺高傑于睢州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|國殺高傑于睢州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6dd80f9c-0c43-51c9-96d8-0485b9ea6d51",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|掠載道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|掠載道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "73190d44-3336-5e0b-ba6c-4f1457f0cf02",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|連攻揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|連攻揚州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7d85abca-6e55-5e3c-baa6-fff3539ea8cf",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|傑營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|傑營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "42299236-124c-586f-bd0d-c2e78295c09a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|設五省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|設五省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ae6f68fe-499e-5928-aa7e-98b95a5a0e13",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|張應京: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|張應京",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3a9c672a-3dde-5ce4-81ab-5206078c61e1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奏全州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奏全州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d41ed125-82dd-5181-b0d9-8c425df415c1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|賈登聯回貴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|賈登聯回貴州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d131b77b-68cc-558b-84a4-3af4d5132185",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|勇衞營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|勇衞營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "48dfb74c-7951-550c-b99d-37234b879495",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|頭軍百餘入杭州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|頭軍百餘入杭州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4c51f223-66f1-53cb-8144-f85131614d89",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|敗淸虜于陳州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|敗淸虜于陳州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "62138072-f766-5c15-938a-06108bb7c31c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|孫元德覈報蘇州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|孫元德覈報蘇州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ec029304-6a8d-5fc5-bfc2-06cf59d6770a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|嚴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|嚴州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "38328620-440f-5cc4-ab54-7097b817d563",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|分別京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|分別京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "83f6d12f-440e-5a95-acc4-c4f46856df5e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|舊福府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|舊福府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d87dcbea-0869-5b7d-b491-deafedad3de7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|數內五萬供徐州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|數內五萬供徐州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "897eb118-b8e2-5bf5-b144-cafd923569ad",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一萬五千供泗州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一萬五千供泗州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "08241529-5994-5773-8d35-26ffd9f8afec",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|議將淮揚兩關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|議將淮揚兩關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a9be7540-147c-5585-a793-e7e5b55b781b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|佐三分此時北道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|佐三分此時北道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7a86c071-67ca-51a0-a81a-66df00c02083",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奬太監盧九德營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奬太監盧九德營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ea29d91e-350b-50ee-97fd-60de5d05d95b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|屯重兵于靑州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|屯重兵于靑州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d370b0c7-2965-5b7b-a81b-f359d1077bea",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|監孫元德報常州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|監孫元德報常州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "cd051f64-f406-53cd-9441-1f92ea140810",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|事孫茂英署水營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|事孫茂英署水營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "3bb50805-4df9-5a13-a6ee-28daeefdd18b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|入京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|入京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2efa9b64-58ff-5a79-b492-037b08245a24",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奉入京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奉入京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5e3d4496-5aec-5b4f-bd0f-10014c41b622",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|隨戒營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|隨戒營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "233455f6-a44d-5ee5-a288-b9b79bb04580",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|日東宮內臣于城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|日東宮內臣于城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "45ed5cb9-49b4-5fba-87b4-1cef17eff348",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|少年嘗留杭州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|少年嘗留杭州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b7d90ed5-c40e-5e9a-8bce-45adbaae18b4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一時道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一時道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7adcd095-e427-55cb-9df3-01562567e9f4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|夜下中城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|夜下中城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "45161308-ff24-57b9-aabb-abaa6ae84c0f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|臣名總督四省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|臣名總督四省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "53f26009-a05b-52fc-aa4d-85855881c17d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|駉奏淸虜分三道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|駉奏淸虜分三道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f3504223-86e9-5cb6-865d-00ad932aed15",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|增雲南貴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|增雲南貴州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "54ba164a-4c45-5cce-8836-c2ed9c970b34",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|者三宥八議之道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|者三宥八議之道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "81e1c56d-af00-5f9f-af1f-5f91d96afe64",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|某月日城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|某月日城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "63725290-add3-5264-aec3-46cf2552db71",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|振武衞營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|振武衞營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "890cc5bf-45db-575d-9da1-901dc933974d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜趨徐州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜趨徐州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2a05e8c5-2e33-54ac-90d0-85610c40a32d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|願陛下省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|願陛下省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c3ef1f93-b52a-5bc5-aa17-5e8b4d36d3f7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|清虜陷潁州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清虜陷潁州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "14eb1cc5-45e9-55b1-8347-fc9bdf2555a2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|此自關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|此自關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "edd07ba9-69ca-54a5-ac30-01fbd7be716b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|監盧九德往揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|監盧九德往揚州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "aa2906e0-558d-5d07-a3a7-cab560df3c54",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|其城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|其城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6b6c983b-e6f1-5574-8820-83524fb7325a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|清東安縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清東安縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ba30c8d1-09ed-5b1f-bc58-093c0d0a344c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜至鳳阿營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜至鳳阿營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "993f61d0-9646-5da7-9106-ec0aa3d8d68a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|令民運米薪入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|令民運米薪入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "38f13a55-a633-5d55-9826-b3d0498789b0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜至泗州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜至泗州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5b6fdba2-0927-5a15-a44a-42213eadb362",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜分道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜分道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6cb75e6d-837b-5848-9407-776b6f653cd1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|士元亦踉蹌入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|士元亦踉蹌入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7487cce1-813e-552c-be80-7df4153abd24",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|夜走泰州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|夜走泰州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4b210911-c2bf-516c-9fdf-0ebab9fb1fba",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|距揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|距揚州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2ac078f8-ba4d-579e-986f-ebe854f52e1b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|淸虜至揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|淸虜至揚州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2b914cf0-230c-5a8e-b825-3411ada635a6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|清虜晨攻揚州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|清虜晨攻揚州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6cb27ea0-b425-5388-b05d-0a807e472a81",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|而驅士民于城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|而驅士民于城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "15905bd3-14dc-5392-a2c2-6d9fced17870",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|左夢庚兵攻池州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|左夢庚兵攻池州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b831072e-b974-5f70-a9b0-23fed028e3d9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|馬士英以貴州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|馬士英以貴州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "196376bd-8980-535f-a5f3-00cbf0652ed9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|龍潭驛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|龍潭驛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "229ca654-ade1-5277-b393-d4bee52c67cd",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|沿道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|沿道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f8f550f5-8fd6-58e1-96a4-d670af38fb40",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|名馬得功及水營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|名馬得功及水營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fb6aa852-7bf0-5f0a-b6f6-b24edc1c3adf",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|諭各城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|諭各城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e82ad648-16ed-5688-a9d5-9bc988bef3e5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|之龍禁城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|之龍禁城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4329d251-037c-59aa-959f-531e744b8fe0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|余繫中城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|余繫中城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "605e51e2-f1a1-5472-b8aa-a458c02e2642",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|趙之龍召勇衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|趙之龍召勇衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1ccc5350-0f3d-53b1-b10b-ace02565608b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|忻城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|忻城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "11e4340f-9c4b-542f-a75e-f842bde836ae",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|知州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|知州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b1140d9a-8fdd-5e0e-ba1b-d6511460a428",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|以其閉城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|以其閉城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7f638b7b-c03a-5f46-9ea8-27f3242361f2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|叩首請豫王入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|叩首請豫王入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c48d7cea-d215-5ab4-8cf7-7559c038cc2b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|胡騎五百入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|胡騎五百入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "9eb75903-c80d-5f5e-aa48-71bb8aec0fdf",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|之龍並清騎入城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|之龍並清騎入城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fe27d479-10f6-5b11-9eae-8fabe41b2e9e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|所掠各還江寧縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|所掠各還江寧縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a4d4c83d-45e5-5113-a78e-69bb225d6387",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|卿黃家鼒等分道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|卿黃家鼒等分道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "62b34078-9a9d-5f5b-aafe-4c16f6e19a93",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|意侯劉孔昭閉城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|意侯劉孔昭閉城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d73283dd-3b76-5fcf-9b25-ee0b1312a628",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|國公黃得功行營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|國公黃得功行營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d0451e8c-cb05-5a68-9cc4-0f05cb04430d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|陛下固守京城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|陛下固守京城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "eb1c1c20-1e36-559c-803a-4d148b2da281",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|蕪湖知縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|蕪湖知縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d384a652-4827-5b50-a339-09e783fa2e2a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|歲躪城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|歲躪城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "03acd181-d8a4-5d9f-87b6-ce7d377568c8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|戒一語勿涉關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|戒一語勿涉關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "dce5133b-afb1-5e12-bcc5-566f824284cc",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|入關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|入關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "83eef37f-760c-539b-b2a2-bd255ef6fec3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一時津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一時津",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d22dd0f2-b033-5ecf-b9bc-800c5a9baccf",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|一旦城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|一旦城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e99a0f54-7034-53af-aaca-bcbaeb6d533d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|背城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|背城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "01a13fd5-a9a1-5d06-8937-ede55b21e6f0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|如營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|如營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ff7995c6-ebb4-5c6b-b84f-891285e515e6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|師潰二關: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|師潰二關",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "317d395c-5702-5a7b-98e4-5a200ae684a4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|後唐愍帝走衞州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|後唐愍帝走衞州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "824a3a21-b8c9-5d1b-a0e7-cf8035597402",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|臣班迎道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|臣班迎道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b588a91c-60d8-57dd-9ae9-93dd710f51f3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|黃得功營: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|黃得功營",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "653c1ed8-0ed1-5575-a599-90504beb46bc",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|餫餉不仰藉於縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|餫餉不仰藉於縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e7898f4f-a1e3-52e0-8180-cea33d51a14f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|明一代理財之道: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|明一代理財之道",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "b1fab493-ed1e-55cc-83f9-a871b97e946d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|中書省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|中書省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "64a9ac86-2a40-5e84-98d9-b228b7e47ae7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|置鄖陽府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|置鄖陽府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "27309910-dd7e-5a55-9faa-d27d5a5b45a8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|散處諸府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|散處諸府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5b3867b7-6875-5a51-bcfd-9b767689fc99",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|江民二萬戶於京師: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|江民二萬戶於京師",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f6c42229-f720-534b-81ca-41880c145c8b",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|天下府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天下府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "e25383b9-3cdd-5c9e-b28a-ac21532b9036",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|應天十八府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|應天十八府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5a169f5a-3469-57d8-bfb7-b4bee77cab12",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "c737c9ac-6320-5330-8c37-8375b34ea0b6",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|生武淳等分行州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|生武淳等分行州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f56a4ae3-7011-5fea-a575-344fedb1e4fe",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|北方近城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|北方近城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7c69f6f3-88b3-568c-8f4f-c7a0b0f6c284",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|每歲中書省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|每歲中書省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5c212dbc-acb7-574a-ac16-e63316b42d5f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|廣東無籓府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|廣東無籓府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "54f99fbf-c9b4-5518-856c-dad1c66771c2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|後福建諸州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|後福建諸州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "411a8173-9bbd-5c05-a58d-6e99ec00ab33",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|立民兵萬戶府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|立民兵萬戶府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2e361998-aa90-51d6-967e-46db3300e673",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|及直隸淮安諸府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|及直隸淮安諸府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "101054fb-4b5f-5d98-9aae-1a2c569aa441",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|四川西南至船城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|四川西南至船城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f25bbe5b-b930-5bf8-be33-8fac3d91e988",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|天下衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|天下衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "213d1a99-26e9-501c-84ef-daa6b999880a",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|三分守城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|三分守城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1fcbfb4a-5c66-5e45-a9ef-33eb6efa753e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|二分守城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|二分守城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4abce898-13b8-52e6-b53c-a375425210f7",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|餘糧為本衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|餘糧為本衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6a42c8f7-0cc3-5ad6-85c4-48a829d676f0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|太原左衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|太原左衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ab149662-0a53-5e94-9f2b-1f9944db7466",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|湖廣諸衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|湖廣諸衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "4691efa1-7c6e-57dc-bdcb-4d4e6f0066af",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|禁衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|禁衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "04bde634-fe29-566c-b9a5-78521ebd134f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|分遼東各衛: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|分遼東各衛",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "390fb59c-7c81-57c3-a7b4-309247175c8e",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|請仿古募民實塞: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|請仿古募民實塞",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "17571002-870f-5c10-9353-e745745899d8",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|李繼貞巡撫天津: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|李繼貞巡撫天津",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "84ea6a43-746f-598b-9c8c-cf018abc62ff",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|奉禦趙瑄獻雄縣: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|奉禦趙瑄獻雄縣",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "130be7ef-14da-56f7-a8df-bb4aacd1beed",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|兗州: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|兗州",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "bbb530d0-0633-575e-874a-e6a13ff84286",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|王府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|王府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "09dd6d1e-0e47-58df-b70e-d8cad7c20ef0",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|之際百姓充實府: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|之際百姓充實府",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "98ae2be3-bf11-5a04-b368-b1f6bf81cbb4",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|聞及郊祀中書省: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|聞及郊祀中書省",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "82a1639a-0e59-57e2-959e-20eb1db4cefb",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for claim/UNRESOLVED_TIME|皇莊牧馬草場城: thin independent attestation",
    "dimension": {
     "dimension": "claim",
     "bucket": "UNRESOLVED_TIME|皇莊牧馬草場城",
     "scope_key": "REAL_RUN",
     "source_types": [
      "NARRATIVE_TEXT"
     ],
     "evidence_families": [
      "NARRATIVE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "5b0e587a-d0f3-53e9-b8f8-85260d65363f",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2025|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2025|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a8dfca4a-4456-58f8-b236-5ae6ef0e3240",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2024|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2024|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6971369c-83e7-5b85-92ae-65d2829c1c65",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2023|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2023|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "1de8e3ad-5b4c-5024-805a-9ee9291f3274",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2022|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2022|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "8fdbc411-0490-5426-a5ea-bab2d1ae952d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2021|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2021|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "ef0e5bb2-f124-5c6d-b26d-deddbbed4db9",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2020|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2020|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2fe661e9-85fa-52a6-8fc1-d2b1dba92f88",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2019|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2019|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "633562f8-0318-593b-9b8a-2cdf8b9068d3",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2018|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2018|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d72e4f79-4525-5e0b-a84c-d3f49df07647",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2017|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2017|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "a6b52ba0-d1a2-5e0c-ad0f-f4d71d2e99b5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2016|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2016|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "2220f469-d504-5f93-96b7-6978fee5194c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2015|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2015|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "14155c8f-e160-58c9-8e51-5df883c67170",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2014|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2014|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "352dce71-1731-506a-9315-871e3934a7e1",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2013|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2013|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f08fa0a2-b266-5d92-8aef-2d415ff42562",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2012|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2012|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "99ede457-1a34-58aa-9c11-6cd7a03cbce5",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2011|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2011|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "18f50743-f03c-541c-a516-dab74ab8027c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2010|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2010|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "6d2d638f-824d-5a3e-ac9a-1ca0fe31fec2",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2009|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2009|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7ad0147f-9093-594a-b7e8-c95c1b34c276",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2008|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2008|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "dc2c8a58-2b52-5635-afb7-792decce536d",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2007|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2007|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f6625170-b326-55be-976d-26c80b63850c",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2006|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2006|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "39840920-50ed-50a7-9fea-2a02788050ed",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2005|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2005|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "37f0b992-ad72-5cad-a314-7b6597b24d44",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2004|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2004|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "148e951d-117f-5123-9c64-21c2e0602c35",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2003|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2003|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "7ba8553b-ac0b-5642-94aa-5ac79eda2440",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2002|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2002|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "f1020c81-6a32-5b14-95dc-e29ef1481dbe",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2001|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2001|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "fdb83428-b29d-58c6-8890-26ac503a4179",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/2000|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "2000|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "084564bc-febf-5633-8114-637177204b08",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/1980|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "1980|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d24c60ad-5cc2-54e9-89ee-6752c8384023",
    "gap_type": "LOW_COVERAGE_DIMENSION",
    "description": "coverage VERY_LOW for observation/1960|China: thin independent attestation",
    "dimension": {
     "dimension": "observation",
     "bucket": "1960|China",
     "scope_key": "REAL_RUN",
     "source_types": [
      "STRUCTURED_DATASET"
     ],
     "evidence_families": [
      "ESTIMATE"
     ]
    },
    "severity": "HIGH",
    "status": "OPEN",
    "created_by": "COVERAGE_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "d03fa5d0-871d-5202-8152-d985a964d344",
    "gap_type": "MISSING_INDEPENDENT_EVIDENCE",
    "description": "hypothesis '來源誇大敵軍人數以彰顯戰事嚴重性' rests on fewer than two independent witnesses (1)",
    "dimension": {
     "hypothesis_id": "4269e6b9-e038-5cc9-9563-8b68b1b4118f"
    },
    "severity": "MEDIUM",
    "status": "OPEN",
    "created_by": "HYPOTHESIS_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "aae3829c-ee64-5824-bcf2-fdbaa24bffbe",
    "gap_type": "MISSING_CONTRADICTING_EVIDENCE",
    "description": "no contradicting evidence has been sought for '來源誇大敵軍人數以彰顯戰事嚴重性'; confirmation-only search is not acceptable",
    "dimension": {
     "hypothesis_id": "4269e6b9-e038-5cc9-9563-8b68b1b4118f"
    },
    "severity": "MEDIUM",
    "status": "OPEN",
    "created_by": "HYPOTHESIS_ENGINE",
    "acquisition_query_id": null
   },
   {
    "id": "76cfd7a9-b0e6-5bbf-ab18-a04ea568b907",
    "gap_type": "MISSING_INDEPENDENT_EVIDENCE",
    "description": "hypothesis '不同來源各自轉抄同一上游記載，數字差異出於傳抄而非實情' rests on fewer than two independent witnesses (0)",
    "dimension": {
     "hypothesis_id": "1fef5cf8-8adb-5f8e-8aed-e1cedbc2d0cd"
    },
    "severity": "MEDIUM",
    "status": "OPEN",
    "created_by": "HYPOTHESIS_ENGINE",
    "acquisition_query_id": null
   }
  ]
 },
 "derived_layers": [
  {
   "kind": "fts",
   "record_count": 5162,
   "built_at": null,
   "upstream_version": null,
   "stale": null,
   "stale_basis": "fts table absent"
  },
  {
   "kind": "graph",
   "record_count": 64225,
   "built_at": "2026-10-06T03:28:36.745748",
   "upstream_version": "356d8f79e578",
   "stale": false,
   "stale_basis": "snapshot rebuilt_at vs newest claim/observation"
  },
  {
   "kind": "parsed_artifacts",
   "record_count": 3,
   "built_at": "2026-10-06T03:11:52.359311",
   "upstream_version": "paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
   "stale": false,
   "stale_basis": "raw parser output: append-only, never stale"
  },
  {
   "kind": "extraction",
   "record_count": 2808,
   "built_at": null,
   "upstream_version": null,
   "stale": false,
   "stale_basis": "derived_states marked stale, by type: {}"
  },
  {
   "kind": "sources",
   "record_count": 10,
   "built_at": null,
   "upstream_version": null,
   "stale": false,
   "stale_basis": "truth layer: imported, never rebuilt"
  }
 ],
 "audit_sample": [
  {
   "entry_id": "886ebe26-84c6-5492-a3e4-6611337d53eb",
   "at": "2026-10-06T03:11:54.577905",
   "actor": "SYSTEM",
   "action": "SOURCE_GENEALOGY_CANDIDATE",
   "object_ref": "4e56443f-e93d-5d0d-b004-296140f85949",
   "object_label": "4e56443f-e93d-5d0d-b004-296140f85949",
   "before": null,
   "after": null,
   "reason": null,
   "evidence_refs": [],
   "evidence_ref_ids": [],
   "details": {
    "overlap": 0.0,
    "relation_type": "POSSIBLY_DEPENDS_ON"
   }
  },
  {
   "entry_id": "f3585ccf-ad87-5a0c-86f0-dafae64eb5d1",
   "at": "2026-10-06T03:11:54.577245",
   "actor": "SYSTEM",
   "action": "SOURCE_GENEALOGY_CANDIDATE",
   "object_ref": "44eeec53-550d-5f7b-80cb-fa8334c77664",
   "object_label": "44eeec53-550d-5f7b-80cb-fa8334c77664",
   "before": null,
   "after": null,
   "reason": null,
   "evidence_refs": [],
   "evidence_ref_ids": [],
   "details": {
    "overlap": 0.0,
    "relation_type": "POSSIBLY_DEPENDS_ON"
   }
  },
  {
   "entry_id": "f2cf4254-34b1-579d-ba7d-e019bb0ecf51",
   "at": "2026-10-06T03:11:54.571307",
   "actor": "SYSTEM",
   "action": "SOURCE_GENEALOGY_CANDIDATE",
   "object_ref": "31eff179-448a-5027-afc5-80f668d7c863",
   "object_label": "31eff179-448a-5027-afc5-80f668d7c863",
   "before": null,
   "after": null,
   "reason": null,
   "evidence_refs": [],
   "evidence_ref_ids": [],
   "details": {
    "overlap": 0.0,
    "relation_type": "POSSIBLY_DEPENDS_ON"
   }
  },
  {
   "entry_id": "548438d7-a4f4-5488-88cb-36187770cb23",
   "at": "2026-10-06T03:11:54.557116",
   "actor": "SYSTEM",
   "action": "SOURCE_GENEALOGY_CANDIDATE",
   "object_ref": "eb893e7a-cbea-5150-b68b-be197d176501",
   "object_label": "eb893e7a-cbea-5150-b68b-be197d176501",
   "before": null,
   "after": null,
   "reason": null,
   "evidence_refs": [],
   "evidence_ref_ids": [],
   "details": {
    "overlap": 0.0001,
    "relation_type": "POSSIBLY_DEPENDS_ON"
   }
  },
  {
   "entry_id": "450d7e28-26a7-5bfe-b146-b91c4bef2c08",
   "at": "2026-10-06T03:11:54.464160",
   "actor": "SYSTEM",
   "action": "SOURCE_GENEALOGY_CANDIDATE",
   "object_ref": "e992296c-32a8-5cd3-82e8-373d38b9e4aa",
   "object_label": "e992296c-32a8-5cd3-82e8-373d38b9e4aa",
   "before": null,
   "after": null,
   "reason": null,
   "evidence_refs": [],
   "evidence_ref_ids": [],
   "details": {
    "overlap": 0.0,
    "relation_type": "POSSIBLY_DEPENDS_ON"
   }
  },
  {
   "entry_id": "c1ffc6cb-19ba-591c-9d00-549d02bcac02",
   "at": "2026-10-06T03:11:54.389949",
   "actor": "SYSTEM",
   "action": "SOURCE_GENEALOGY_CANDIDATE",
   "object_ref": "67a6ab19-ca97-5e53-bc77-c3ca267cbfb3",
   "object_label": "67a6ab19-ca97-5e53-bc77-c3ca267cbfb3",
   "before": null,
   "after": null,
   "reason": null,
   "evidence_refs": [],
   "evidence_ref_ids": [],
   "details": {
    "overlap": 0.0,
    "relation_type": "POSSIBLY_DEPENDS_ON"
   }
  },
  {
   "entry_id": "88e6b9e0-7e5b-5d70-82a7-7da0a1ac0a9b",
   "at": "2026-10-06T03:11:54.358146",
   "actor": "SYSTEM",
   "action": "SOURCE_GENEALOGY_CANDIDATE",
   "object_ref": "0139a7ef-a49d-5a8a-b29f-cdde5a8a6ffd",
   "object_label": "0139a7ef-a49d-5a8a-b29f-cdde5a8a6ffd",
   "before": null,
   "after": null,
   "reason": null,
   "evidence_refs": [],
   "evidence_ref_ids": [],
   "details": {
    "overlap": 0.0,
    "relation_type": "POSSIBLY_DEPENDS_ON"
   }
  },
  {
   "entry_id": "7d56bb2b-ab62-52ea-9ac7-caa069cf5022",
   "at": "2026-10-06T03:11:54.288696",
   "actor": "SYSTEM",
   "action": "SOURCE_GENEALOGY_CANDIDATE",
   "object_ref": "af98f86b-8432-5523-95e8-2e147a0e80c8",
   "object_label": "af98f86b-8432-5523-95e8-2e147a0e80c8",
   "before": null,
   "after": null,
   "reason": null,
   "evidence_refs": [],
   "evidence_ref_ids": [],
   "details": {
    "overlap": 0.0,
    "relation_type": "POSSIBLY_DEPENDS_ON"
   }
  }
 ],
 "memory_sample": [
  {
   "id": "de1c7cf2-7ff5-54ec-87ea-01e0312cfae8",
   "level": "EVENT",
   "valid_time": [
    null,
    null
   ],
   "state_changes": [
    {
     "event_type": "CITY_TAKEN",
     "event_id": "c00516c2-33bf-5970-9cd2-c3d14fdedc59",
     "participants": [],
     "status": "CANDIDATE"
    }
   ],
   "persistent_effects": [],
   "unresolved_disputes": [],
   "source_coverage": {
    "raw_source_count": 0,
    "independent_cluster_count": 0,
    "coverage_note": "independent clusters collapse copied witnesses"
   },
   "evidence_refs": [],
   "uncertainty": {
    "event_status": "CANDIDATE",
    "confidence": 0.5,
    "note": "event identity is a candidate until cross-checked"
   },
   "version": "0.2.0",
   "generated_by": "MEMORY_BUILDER_EVENT"
  },
  {
   "id": "3971cf7d-d9cd-5cab-93e5-f058e03b0742",
   "level": "EVENT",
   "valid_time": [
    null,
    null
   ],
   "state_changes": [
    {
     "event_type": "CITY_TAKEN",
     "event_id": "cf5f1a95-8437-5151-ad13-3c0f5a14d463",
     "participants": [],
     "status": "CANDIDATE"
    }
   ],
   "persistent_effects": [],
   "unresolved_disputes": [],
   "source_coverage": {
    "raw_source_count": 0,
    "independent_cluster_count": 0,
    "coverage_note": "independent clusters collapse copied witnesses"
   },
   "evidence_refs": [],
   "uncertainty": {
    "event_status": "CANDIDATE",
    "confidence": 0.5,
    "note": "event identity is a candidate until cross-checked"
   },
   "version": "0.2.0",
   "generated_by": "MEMORY_BUILDER_EVENT"
  },
  {
   "id": "7b100f71-d505-5d99-8ebc-9e6cd42c18ec",
   "level": "EVENT",
   "valid_time": [
    null,
    null
   ],
   "state_changes": [
    {
     "event_type": "ENTRY",
     "event_id": "07cb7d3b-bd96-5ca0-bc8b-5341820d51a8",
     "participants": [],
     "status": "CANDIDATE"
    }
   ],
   "persistent_effects": [],
   "unresolved_disputes": [],
   "source_coverage": {
    "raw_source_count": 0,
    "independent_cluster_count": 0,
    "coverage_note": "independent clusters collapse copied witnesses"
   },
   "evidence_refs": [],
   "uncertainty": {
    "event_status": "CANDIDATE",
    "confidence": 0.5,
    "note": "event identity is a candidate until cross-checked"
   },
   "version": "0.2.0",
   "generated_by": "MEMORY_BUILDER_EVENT"
  }
 ],
 "acq": {
  "providers": {
   "registry_version": "1.1",
   "bundle_registry": {
    "status": "LOADED",
    "path": "D:\\Project\\历史知识库\\hcis\\spec_extracted\\HCIS_RC0_FINAL_ARCHITECTURE_FREEZE_BUNDLE_v1.7\\config\\source_provider_registry.json",
    "registry_version": "1.0",
    "last_reviewed": "2026-10-05"
   },
   "provider_count": 7,
   "protocols_in_use": [
    "BULK_DATASET",
    "IIIF",
    "OAI_PMH",
    "PERMITTED_HTML",
    "REST_JSON",
    "SPARQL",
    "SRU"
   ],
   "blocked_external": [
    "loc_us",
    "smithsonian_oa",
    "npm_tw"
   ],
   "discovery_only_default": [
    "sinica_ihp"
   ],
   "providers": [
    {
     "provider_id": "loc_us",
     "id": "loc_us",
     "name": "Library of Congress",
     "institution": "Library of Congress (United States)",
     "jurisdiction": "US",
     "connector": "LibraryOfCongressConnector",
     "connector_type": "REST_JSON",
     "connector_version": "1.0",
     "protocols": [
      "REST_JSON",
      "IIIF"
     ],
     "endpoints": {
      "base": "https://www.loc.gov/",
      "search": "https://www.loc.gov/search/",
      "item": "https://www.loc.gov/item/{external_id}/",
      "iiif_manifest": "https://iiif.loc.gov/info/{external_id}/manifest.json"
     },
     "base_endpoint": "https://www.loc.gov/",
     "auth_requirement": "none",
     "rate_limit": {
      "requests_per_second": 1.0,
      "requests_per_minute": 20,
      "concurrency": 2
     },
     "rights_policy_url": "https://www.loc.gov/legal/",
     "default_acquisition_mode": "METADATA_AND_LINK",
     "supported_languages": [
      "en",
      "zh",
      "fr",
      "de",
      "ja"
     ],
     "source_categories": [
      "books",
      "manuscripts",
      "maps",
      "photos",
      "newspapers",
      "printed matter",
      "web archives"
     ],
     "search_capability": true,
     "media_capability": true,
     "status": "BLOCKED_PRIVACY_POLICY",
     "health": "BLOCKED_EXTERNAL",
     "last_verified_at": null,
     "measured": {
      "status": "BLOCKED_PRIVACY_POLICY",
      "health": "BLOCKED_EXTERNAL",
      "http_status": 403,
      "detail": "www.loc.gov search/collections JSON API returns an HTTP 403 Cloudflare 'Just a moment...' challenge to the honest client UA; root HTML page returns 200. Bypassing the challenge is forbidden (gate A3), so the connector reports BLOCKED_EXTERNAL.",
      "measured_at": "2026-10-05T03:03:32Z",
      "verified_by": "hcis.acquisition measurement on this host"
     },
     "notes": "LoC rights vary per item and per collection; item-level 'rights' and 'rights_candidate' fields are the only admissible basis (docs/25 §1).",
     "http_policy": {}
    },
    {
     "provider_id": "smithsonian_oa",
     "id": "smithsonian_oa",
     "name": "Smithsonian Open Access",
     "institution": "Smithsonian Institution (United States)",
     "jurisdiction": "US",
     "connector": "SmithsonianOpenAccessConnector",
     "connector_type": "REST_JSON",
     "connector_version": "1.0",
     "protocols": [
      "REST_JSON",
      "BULK_DATASET"
     ],
     "endpoints": {
      "base": "https://www.si.edu/openaccess",
      "search": "https://api.si.edu/openaccess/api/v1.0/content/search",
      "entity_search": "https://api.si.edu/openaccess/api/v1.0/entities/search",
      "item": "https://api.si.edu/openaccess/api/v1.0/content/{external_id}",
      "bulk_metadata": "https://github.com/Smithsonian/open-data-staging"
     },
     "base_endpoint": "https://www.si.edu/openaccess",
     "auth_requirement": "api_key_smithsonian",
     "rate_limit": {
      "requests_per_second": 1.0,
      "requests_per_minute": 20,
      "concurrency": 2
     },
     "rights_policy_url": "https://www.si.edu/termsofuse",
     "default_acquisition_mode": "METADATA_AND_LINK",
     "supported_languages": [
      "en"
     ],
     "source_categories": [
      "museum objects",
      "research datasets",
      "photographs",
      "ethnography",
      "natural history"
     ],
     "search_capability": true,
     "media_capability": true,
     "status": "AUTH_ERROR",
     "health": "BLOCKED_EXTERNAL",
     "last_verified_at": null,
     "measured": {
      "status": "AUTH_ERROR",
      "health": "BLOCKED_EXTERNAL",
      "http_status": 403,
      "detail": "api.si.edu answers HTTP 403 {'error': {'code': 'API_KEY_INVALID'}}: reachable, but requires credentials this installation does not hold.",
      "measured_at": "2026-10-05T03:03:36Z"
     },
     "notes": "CC0-eligible objects may auto-download per returned 'rights' and 'contentInfo' media; restricted objects are metadata only (docs/25 §2).",
     "http_policy": {}
    },
    {
     "provider_id": "europeana",
     "id": "europeana",
     "name": "Europeana",
     "institution": "Europeana (EU aggregation of European cultural institutions)",
     "jurisdiction": "EU",
     "connector": "EuropeanaConnector",
     "connector_type": "REST_JSON",
     "connector_version": "1.0",
     "protocols": [
      "REST_JSON",
      "IIIF",
      "OAI_PMH",
      "SPARQL"
     ],
     "endpoints": {
      "base": "https://www.europeana.eu/",
      "search": "https://api.europeana.eu/record/v2/search.json",
      "record": "https://api.europeana.eu/record/v2/{external_id}.json",
      "media": "https://api.europeana.eu/thumbnail/v2/url.json",
      "oai_pmh": "https://api.europeana.eu/oai-pmh/record",
      "sparql": "https://sparql.europeana.eu/",
      "iiif_manifest": "https://iiif.europeana.eu/presentation/{external_id}/manifest"
     },
     "base_endpoint": "https://www.europeana.eu/",
     "auth_requirement": "api_key_europeana",
     "rate_limit": {
      "requests_per_second": 2.0,
      "requests_per_minute": 60,
      "concurrency": 3
     },
     "rights_policy_url": "https://pro.europeana.eu/resources/apis/terms-of-use",
     "default_acquisition_mode": "METADATA_AND_LINK",
     "supported_languages": [
      "en",
      "fr",
      "de",
      "it",
      "es",
      "nl",
      "zh",
      "la",
      "grc"
     ],
     "source_categories": [
      "aggregated cultural heritage",
      "prints",
      "maps",
      "photographs",
      "manuscripts",
      "newspapers",
      "3D",
      "audiovisual"
     ],
     "search_capability": true,
     "media_capability": true,
     "status": "READY",
     "health": "READY",
     "last_verified_at": "2026-10-05T03:02:00Z",
     "measured": {
      "http_status": 200,
      "verified_endpoint": "record/v2/search.json",
      "credential": "public demo key (env HCIS_EUROPEANA_WSKEY overrides)"
     },
     "notes": "Metadata aggregation: per-item rights come from the upstream provider and MUST be retained item by item (docs/25 §3).",
     "http_policy": {}
    },
    {
     "provider_id": "bnf_gallica",
     "id": "bnf_gallica",
     "name": "BnF Gallica",
     "institution": "Bibliothèque nationale de France (France)",
     "jurisdiction": "FR",
     "connector": "GallicaConnector",
     "connector_type": "SPARQL",
     "connector_version": "1.0",
     "protocols": [
      "SPARQL",
      "SRU",
      "IIIF",
      "OAI_PMH",
      "BULK_DATASET"
     ],
     "endpoints": {
      "base": "https://gallica.bnf.fr/",
      "sparql": "https://data.bnf.fr/sparql",
      "sru": "https://gallica.bnf.fr/services/engine/search/sru/",
      "oai_pmh": "https://gallica.bnf.fr/oai2/OAI/",
      "ark": "https://gallica.bnf.fr/ark:/12148/{external_id}",
      "iiif_manifest": "https://gallica.bnf.fr/iiif/ark:/12148/{external_id}/manifest.json",
      "iiif_image": "https://gallica.bnf.fr/iiif/ark:/12148/{external_id}",
      "data_dump": "https://gallica.bnf.fr/services/OAI/DocURL"
     },
     "base_endpoint": "https://gallica.bnf.fr/",
     "auth_requirement": "none_or_service_specific",
     "rate_limit": {
      "requests_per_second": 1.0,
      "requests_per_minute": 30,
      "concurrency": 2
     },
     "rights_policy_url": "https://gallica.bnf.fr/edit/und/conditions-dutilisation-des-contenus-de-gallica",
     "default_acquisition_mode": "METADATA_AND_LINK",
     "supported_languages": [
      "fr",
      "la",
      "zh",
      "grc",
      "it",
      "es"
     ],
     "source_categories": [
      "digitised printed books",
      "manuscripts",
      "maps",
      "prints",
      "photographs",
      "authority records",
      "linked open data"
     ],
     "search_capability": true,
     "media_capability": true,
     "status": "DEGRADED",
     "health": "DEGRADED",
     "last_verified_at": "2026-10-05T03:07:00Z",
     "measured": {
      "http_status": 200,
      "verified_endpoint": "data.bnf.fr/sparql",
      "blocked_endpoint": "gallica.bnf.fr SRU/IIIF returns an HTTP 200 'Gallica | Vérification de sécurité' interstitial (access control) instead of SRU XML"
     },
     "notes": "Gallica/BnF usage conditions and per-resource rights are always preserved (docs/25 §4). data.bnf.fr SPARQL is the verified machine interface here.",
     "http_policy": {}
    },
    {
     "provider_id": "npm_tw",
     "id": "npm_tw",
     "name": "National Palace Museum Open Data",
     "institution": "National Palace Museum (Taiwan)",
     "jurisdiction": "TW",
     "connector": "NationalPalaceMuseumConnector",
     "connector_type": "REST_JSON",
     "connector_version": "1.0",
     "protocols": [
      "REST_JSON"
     ],
     "endpoints": {
      "base": "https://openapi.npm.gov.tw/",
      "search": "https://openapi.npm.gov.tw/openapi/v1/collections",
      "item": "https://openapi.npm.gov.tw/openapi/v1/collections/{external_id}",
      "fallback_base": "https://client.npm.edu.tw",
      "fallback_search": "https://client.npm.edu.tw/openapi/v1/collections"
     },
     "base_endpoint": "https://openapi.npm.gov.tw/",
     "auth_requirement": "api_key_npm",
     "rate_limit": {
      "requests_per_second": 1.0,
      "requests_per_minute": 20,
      "concurrency": 2
     },
     "rights_policy_url": "https://far.npm.gov.tw/FineArt/eBook/about.jsp",
     "default_acquisition_mode": "METADATA_AND_LINK",
     "supported_languages": [
      "zh-Hant",
      "zh-Hans",
      "en"
     ],
     "source_categories": [
      "painting and calligraphy",
      "antiquities",
      "books",
      "imperial collections"
     ],
     "search_capability": true,
     "media_capability": true,
     "status": "UNAVAILABLE",
     "health": "BLOCKED_EXTERNAL",
     "last_verified_at": null,
     "measured": {
      "status": "UNAVAILABLE",
      "health": "BLOCKED_EXTERNAL",
      "http_status": null,
      "detail": "openapi.npm.gov.tw and client.npm.edu.tw are unreachable from this network (TLS handshake failure: SSL UNEXPECTED_EOF_WHILE_READING); additionally the Open API requires an issued api_key.",
      "measured_at": "2026-10-05T03:03:40Z"
     },
     "notes": "API access does not imply every media object is redistributable; returned rights/access fields are stored verbatim (docs/25 §5).",
     "http_policy": {}
    },
    {
     "provider_id": "sinica_ihp",
     "id": "sinica_ihp",
     "name": "Academia Sinica IHP / Digital Culture",
     "institution": "Institute of History and Philology, Academia Sinica (Taiwan)",
     "jurisdiction": "TW",
     "connector": "AcademiaSinicaDiscoveryConnector",
     "connector_type": "PERMITTED_HTML",
     "connector_version": "1.0",
     "protocols": [
      "PERMITTED_HTML",
      "REST_JSON"
     ],
     "endpoints": {
      "base": "https://www1.ihp.sinica.edu.tw/",
      "hanchi": "https://hanchi.ihp.sinica.edu.tw",
      "mingqingshilu": "https://pingli.ihp.sinica.edu.tw",
      "discovery": "https://www1.ihp.sinica.edu.tw/wri/"
     },
     "base_endpoint": "https://www1.ihp.sinica.edu.tw/",
     "auth_requirement": "service_specific",
     "rate_limit": {
      "requests_per_second": 0.5,
      "requests_per_minute": 10,
      "concurrency": 1
     },
     "rights_policy_url": "https://www1.ihp.sinica.edu.tw/wri/wri_bub/bs/html/help.htm",
     "default_acquisition_mode": "DISCOVERY_ONLY",
     "supported_languages": [
      "zh-Hant",
      "zh-Hans",
      "en"
     ],
     "source_categories": [
      "Ming and Qing Veritable Records search",
      "Hanji full text",
      "historical person authority",
      "digital culture databases"
     ],
     "search_capability": true,
     "media_capability": false,
     "status": "READY",
     "health": "CODE_READY",
     "last_verified_at": "2026-10-05T03:04:00Z",
     "measured": {
      "http_status": 404,
      "verified_endpoint": "hanchi.ihp.sinica.edu.tw reachable (HTTP 200 on documented entry paths); one probed legacy path returned 404"
     },
     "notes": "DISCOVERY_ONLY by default: several systems with different access models, no bulk-crawl or download permission assumed (docs/25 §6). User-authorized downloads are ingested through the ordinary vault path.",
     "http_policy": {}
    },
    {
     "provider_id": "commons_media",
     "id": "commons_media",
     "name": "Wikimedia Commons (supplementary media index)",
     "institution": "Wikimedia Foundation",
     "jurisdiction": "US",
     "connector": "CommonsMediaConnector",
     "connector_type": "REST_JSON",
     "connector_version": "1.0",
     "protocols": [
      "REST_JSON"
     ],
     "endpoints": {
      "base": "https://commons.wikimedia.org",
      "search": "https://commons.wikimedia.org/w/api.php",
      "item": "https://commons.wikimedia.org/w/api.php",
      "media": "https://upload.wikimedia.org"
     },
     "base_endpoint": "https://commons.wikimedia.org",
     "auth_requirement": "none",
     "rate_limit": {
      "requests_per_second": 0.5,
      "requests_per_minute": 20,
      "concurrency": 1
     },
     "rights_policy_url": "https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia",
     "default_acquisition_mode": "METADATA_AND_LINK",
     "supported_languages": [
      "en",
      "zh",
      "fr",
      "de",
      "la"
     ],
     "source_categories": [
      "digitised images",
      "scanned books",
      "photographs"
     ],
     "search_capability": true,
     "media_capability": true,
     "status": "READY",
     "health": "READY",
     "last_verified_at": "2026-10-05T03:03:25Z",
     "measured": {
      "http_status": 200,
      "verified_endpoint": "w/api.php list=search",
      "note": "403 to browser-spoofed UAs; 200 with the honest UA + contact URL"
     },
     "notes": "Supplementary provider outside docs/25's initial set; registered because the interface was verified by measurement rather than assumed.",
     "http_policy": {}
    }
   ],
   "build_versions": {
    "application_version": "0.2.0",
    "database_schema_version": "0002",
    "locked_schema_revision": "0001",
    "extension_schema_revision": "0002",
    "extraction_schema_version": "rc0-1",
    "framework_version": "1.0",
    "framework_addendum_version": "1.1",
    "bundle_version": "1.7",
    "third_party_manifest_version": "1.3",
    "third_party_lock_version": "UNRESOLVED"
   }
  },
  "limits": {
   "per_provider": {
    "loc_us": {
     "config": {
      "requests_per_second": 1.0,
      "requests_per_minute": 20,
      "concurrency": 2,
      "max_retries": 3,
      "backoff_base_seconds": 1.0,
      "backoff_factor": 2.0,
      "backoff_max_seconds": 60.0,
      "respect_retry_after": true,
      "retry_statuses": [
       429,
       503
      ],
      "max_retry_after_seconds": 120.0
     },
     "stats": {
      "requests": 0,
      "waits": 0,
      "retry_after_honoured": 0,
      "backoffs": 0,
      "penalised_seconds": 0.0,
      "max_concurrency_seen": 0,
      "in_flight": 0
     },
     "recent_events": []
    },
    "smithsonian_oa": {
     "config": {
      "requests_per_second": 1.0,
      "requests_per_minute": 20,
      "concurrency": 2,
      "max_retries": 3,
      "backoff_base_seconds": 1.0,
      "backoff_factor": 2.0,
      "backoff_max_seconds": 60.0,
      "respect_retry_after": true,
      "retry_statuses": [
       429,
       503
      ],
      "max_retry_after_seconds": 120.0
     },
     "stats": {
      "requests": 0,
      "waits": 0,
      "retry_after_honoured": 0,
      "backoffs": 0,
      "penalised_seconds": 0.0,
      "max_concurrency_seen": 0,
      "in_flight": 0
     },
     "recent_events": []
    },
    "europeana": {
     "config": {
      "requests_per_second": 2.0,
      "requests_per_minute": 60,
      "concurrency": 3,
      "max_retries": 3,
      "backoff_base_seconds": 1.0,
      "backoff_factor": 2.0,
      "backoff_max_seconds": 60.0,
      "respect_retry_after": true,
      "retry_statuses": [
       429,
       503
      ],
      "max_retry_after_seconds": 120.0
     },
     "stats": {
      "requests": 0,
      "waits": 0,
      "retry_after_honoured": 0,
      "backoffs": 0,
      "penalised_seconds": 0.0,
      "max_concurrency_seen": 0,
      "in_flight": 0
     },
     "recent_events": []
    },
    "bnf_gallica": {
     "config": {
      "requests_per_second": 1.0,
      "requests_per_minute": 30,
      "concurrency": 2,
      "max_retries": 3,
      "backoff_base_seconds": 1.0,
      "backoff_factor": 2.0,
      "backoff_max_seconds": 60.0,
      "respect_retry_after": true,
      "retry_statuses": [
       429,
       503
      ],
      "max_retry_after_seconds": 120.0
     },
     "stats": {
      "requests": 0,
      "waits": 0,
      "retry_after_honoured": 0,
      "backoffs": 0,
      "penalised_seconds": 0.0,
      "max_concurrency_seen": 0,
      "in_flight": 0
     },
     "recent_events": []
    },
    "npm_tw": {
     "config": {
      "requests_per_second": 1.0,
      "requests_per_minute": 20,
      "concurrency": 2,
      "max_retries": 3,
      "backoff_base_seconds": 1.0,
      "backoff_factor": 2.0,
      "backoff_max_seconds": 60.0,
      "respect_retry_after": true,
      "retry_statuses": [
       429,
       503
      ],
      "max_retry_after_seconds": 120.0
     },
     "stats": {
      "requests": 0,
      "waits": 0,
      "retry_after_honoured": 0,
      "backoffs": 0,
      "penalised_seconds": 0.0,
      "max_concurrency_seen": 0,
      "in_flight": 0
     },
     "recent_events": []
    },
    "sinica_ihp": {
     "config": {
      "requests_per_second": 0.5,
      "requests_per_minute": 10,
      "concurrency": 1,
      "max_retries": 3,
      "backoff_base_seconds": 1.0,
      "backoff_factor": 2.0,
      "backoff_max_seconds": 60.0,
      "respect_retry_after": true,
      "retry_statuses": [
       429,
       503
      ],
      "max_retry_after_seconds": 120.0
     },
     "stats": {
      "requests": 0,
      "waits": 0,
      "retry_after_honoured": 0,
      "backoffs": 0,
      "penalised_seconds": 0.0,
      "max_concurrency_seen": 0,
      "in_flight": 0
     },
     "recent_events": []
    },
    "commons_media": {
     "config": {
      "requests_per_second": 1.0,
      "requests_per_minute": 30,
      "concurrency": 2,
      "max_retries": 3,
      "backoff_base_seconds": 1.0,
      "backoff_factor": 2.0,
      "backoff_max_seconds": 60.0,
      "respect_retry_after": true,
      "retry_statuses": [
       429,
       503
      ],
      "max_retry_after_seconds": 120.0
     },
     "stats": {
      "requests": 0,
      "waits": 0,
      "retry_after_honoured": 0,
      "backoffs": 0,
      "penalised_seconds": 0.0,
      "max_concurrency_seen": 0,
      "in_flight": 0
     },
     "recent_events": []
    }
   },
   "defaults": {
    "loc_us": {
     "requests_per_second": 1.0,
     "requests_per_minute": 20,
     "concurrency": 2,
     "max_retries": 3,
     "backoff_base_seconds": 1.0,
     "backoff_factor": 2.0,
     "backoff_max_seconds": 60.0,
     "respect_retry_after": true,
     "retry_statuses": [
      429,
      503
     ],
     "max_retry_after_seconds": 120.0
    },
    "smithsonian_oa": {
     "requests_per_second": 1.0,
     "requests_per_minute": 20,
     "concurrency": 2,
     "max_retries": 3,
     "backoff_base_seconds": 1.0,
     "backoff_factor": 2.0,
     "backoff_max_seconds": 60.0,
     "respect_retry_after": true,
     "retry_statuses": [
      429,
      503
     ],
     "max_retry_after_seconds": 120.0
    },
    "europeana": {
     "requests_per_second": 2.0,
     "requests_per_minute": 60,
     "concurrency": 3,
     "max_retries": 3,
     "backoff_base_seconds": 1.0,
     "backoff_factor": 2.0,
     "backoff_max_seconds": 60.0,
     "respect_retry_after": true,
     "retry_statuses": [
      429,
      503
     ],
     "max_retry_after_seconds": 120.0
    },
    "bnf_gallica": {
     "requests_per_second": 1.0,
     "requests_per_minute": 30,
     "concurrency": 2,
     "max_retries": 3,
     "backoff_base_seconds": 1.0,
     "backoff_factor": 2.0,
     "backoff_max_seconds": 60.0,
     "respect_retry_after": true,
     "retry_statuses": [
      429,
      503
     ],
     "max_retry_after_seconds": 120.0
    },
    "npm_tw": {
     "requests_per_second": 1.0,
     "requests_per_minute": 20,
     "concurrency": 2,
     "max_retries": 3,
     "backoff_base_seconds": 1.0,
     "backoff_factor": 2.0,
     "backoff_max_seconds": 60.0,
     "respect_retry_after": true,
     "retry_statuses": [
      429,
      503
     ],
     "max_retry_after_seconds": 120.0
    },
    "sinica_ihp": {
     "requests_per_second": 0.5,
     "requests_per_minute": 10,
     "concurrency": 1,
     "max_retries": 3,
     "backoff_base_seconds": 1.0,
     "backoff_factor": 2.0,
     "backoff_max_seconds": 60.0,
     "respect_retry_after": true,
     "retry_statuses": [
      429,
      503
     ],
     "max_retry_after_seconds": 120.0
    },
    "commons_wikimedia": {
     "requests_per_second": 0.5,
     "requests_per_minute": 20,
     "concurrency": 1,
     "max_retries": 3,
     "backoff_base_seconds": 1.0,
     "backoff_factor": 2.0,
     "backoff_max_seconds": 60.0,
     "respect_retry_after": true,
     "retry_statuses": [
      429,
      503
     ],
     "max_retry_after_seconds": 120.0
    }
   }
  }
 },
 "timeline": {
  "total": 30,
  "unresolved_dropped": 70,
  "display_rule": "原始日期优先，换算结果为派生估计 / original expression first, normalized interval is a derived estimate"
 },
 "timeline_head": [
  {
   "item_id": "57be4a3a-f04a-5c4d-96e4-4cfe7ee3022a",
   "kind": "CLAIM",
   "label": "方天上 UNCLASSIFIED",
   "ref_id": "a7d54273-7fa3-59f6-9365-9336b31d9571",
   "original_time": "萬曆三十四年丙午三月",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1606-02-07",
   "normalized_end": "1607-01-26",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1606,
   "year_end": 1607,
   "place": "南方天上懸一關",
   "places": [
    "南方天上懸一關"
   ],
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "location_id": "0fc5971c-90df-5001-80d3-e2d023387336",
   "claim_count": 5,
   "evidence": {
    "evidence_id": "date:57be4a3a-f04a-5c4d-96e4-4cfe7ee3022a",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b53",
     "paragraph_id": "b53",
     "char_start": 5237,
     "char_end": 5272,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b53 · chars 5237-5272",
    "original_text": "萬曆三十四年丙午三月，雞鳴候，西南方天上懸一關刀，口向上，凡一月而滅。",
    "original_language": "lzh",
    "layer_id": "71975e89-742b-5b8f-b145-3238df3fbd0d",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "f027599f-5b4a-5e07-aa80-48147928dbab",
   "kind": "CLAIM",
   "label": "UNCLASSIFIED",
   "ref_id": "1c182e76-3238-516a-890d-492499e9b18b",
   "original_time": "萬曆四十二年甲寅",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1614-02-09",
   "normalized_end": "1615-01-28",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1614,
   "year_end": 1615,
   "place": null,
   "places": [],
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "location_id": "fa07e85a-d1e1-5b20-89cf-a0a870faebf8",
   "claim_count": 2,
   "evidence": {
    "evidence_id": "date:f027599f-5b4a-5e07-aa80-48147928dbab",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b13",
     "paragraph_id": "b13",
     "char_start": 362,
     "char_end": 373,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b13 · chars 362-373",
    "original_text": "猶憶萬曆四十二年甲寅。",
    "original_language": "lzh",
    "layer_id": "a516c62c-c549-54eb-aecd-967f67d9a4b3",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "716907d0-dae7-5844-a7ce-f0b6686a81d1",
   "kind": "CLAIM",
   "label": "傅朝佑 水",
   "ref_id": "8a391b4c-a9bc-57a1-b3ea-ab191179763e",
   "original_time": "萬曆四十二年例具疏題請帝命所考科",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1614-02-09",
   "normalized_end": "1615-01-28",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1614,
   "year_end": 1615,
   "place": "佳胤張鳳翮年道",
   "places": [
    "佳胤張鳳翮年道"
   ],
   "version_id": "40ac95d5-791c-4af4-bb94-c8d5677445c2",
   "location_id": "d19024ee-13bc-5680-b556-31d816d684a7",
   "claim_count": 10,
   "evidence": {
    "evidence_id": "date:716907d0-dae7-5844-a7ce-f0b6686a81d1",
    "source_id": "a7c7dc64-a877-4d51-b474-a5ea2493e0a3",
    "source_title": "Chongzhen Changbian juan 33",
    "version_id": "40ac95d5-791c-4af4-bb94-c8d5677445c2",
    "edition": null,
    "locator": {
     "source_version_id": "40ac95d5-791c-4af4-bb94-c8d5677445c2",
     "page": null,
     "block_id": "b167",
     "paragraph_id": "b167",
     "char_start": 9852,
     "char_end": 10123,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b167 · chars 9852-10123",
    "original_text": "　　俸滿評博中將龔守忠等二十八員例應考選除水佳胤張鳳翮年道行汪邦柱鍾斗邵建策李一献章自炳馬茂才卓世祺胡獬袁継咸等一十二員俟差回補考見在龔守忠等一十六員隨經各衙門関註吏部奉旨于十八日出題考選宋可久申為憲阮震烹傅朝佑等四員才識老成學術純正言語正當行止端莊堪任給事中王之良吳履中孫徵蘭龔守忠姜思睿陳奇猷苑囿蕃王道純李宗著王肇對等十員素行端重器識老成堪任御史俱照例試職一年都察院考試实授其中書陳士奇潘有功單內可否互異似難遽授清班合照萬曆四十二年例具疏題請帝命所考科道官依擬行士奇冇功既云共推才品吏部應有衡鑒何因訪單少異輒擬請不定顯為推諉其更確議以聞 ",
    "original_language": "lzh",
    "layer_id": "c29160e8-d73c-5028-975f-3e9c0640168b",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "72894b58-a9eb-5e0a-bb51-da16be36b121",
   "kind": "CLAIM",
   "label": "韓永用 入",
   "ref_id": "9ab9dece-d080-55cd-9fe6-d2b22880cf41",
   "original_time": "萬曆四十三年乙卯五月初四日",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1615-01-29",
   "normalized_end": "1616-02-16",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1615,
   "year_end": 1616,
   "place": null,
   "places": [],
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "location_id": "25bad7fb-3f4a-5a9a-a76b-57e7e9211eae",
   "claim_count": 5,
   "evidence": {
    "evidence_id": "date:72894b58-a9eb-5e0a-bb51-da16be36b121",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b67",
     "paragraph_id": "b67",
     "char_start": 6276,
     "char_end": 6325,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b67 · chars 6276-6325",
    "original_text": "初萬曆四十三年乙卯五月初四日，驀有男子闖入東宮，以梃掊仆守門內侍一人，韓永用等呼集執之，送部鞫審。",
    "original_language": "lzh",
    "layer_id": "901e2998-6bc8-5cbe-a64a-a7a53c154f69",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "2adeb31d-5d06-556e-af27-42e946389688",
   "kind": "CLAIM",
   "label": "黃衣稱 UNCLASSIFIED",
   "ref_id": "fa04f636-47ae-5781-8fd8-3e383bfb8c4c",
   "original_time": "萬曆四十四年丙辰",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1616-02-17",
   "normalized_end": "1617-02-04",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1616,
   "year_end": 1617,
   "place": null,
   "places": [],
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "location_id": "4bdf4cf5-1ba8-599b-bef9-13eb6cceabb3",
   "claim_count": 2,
   "evidence": {
    "evidence_id": "date:2adeb31d-5d06-556e-af27-42e946389688",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b9",
     "paragraph_id": "b9",
     "char_start": 136,
     "char_end": 170,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b9 · chars 136-170",
    "original_text": "萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。",
    "original_language": "lzh",
    "layer_id": "7a5d4847-add8-5a2c-af1f-955acd6659c4",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "3f74f418-7f8a-5e85-80b5-8b3245f05744",
   "kind": "CLAIM",
   "label": "UNCLASSIFIED",
   "ref_id": "2dcde76d-3b8f-5074-b18b-272d002b920b",
   "original_time": "萬曆四十五年丁巳",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1617-02-05",
   "normalized_end": "1618-01-25",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1617,
   "year_end": 1618,
   "place": null,
   "places": [],
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "location_id": "cde765c0-8864-5699-a14a-1c7dcc342769",
   "claim_count": 2,
   "evidence": {
    "evidence_id": "date:3f74f418-7f8a-5e85-80b5-8b3245f05744",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b16",
     "paragraph_id": "b16",
     "char_start": 576,
     "char_end": 606,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b16 · chars 576-606",
    "original_text": "萬曆四十五年丁巳，遼撫使遼陽材官蕭子玉偽稱都督，銜命使遼東。",
    "original_language": "lzh",
    "layer_id": "5ecb2f7d-4448-5653-8e8f-c44b4dbf9f29",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "4eab1bde-acc7-5021-91d3-cc669b13e710",
   "kind": "CLAIM",
   "label": "李永芳 陷",
   "ref_id": "f17049f2-5cf8-5117-9c0f-fdf121df3ee6",
   "original_time": "萬曆四十六年戊午四月十五日",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1618-01-26",
   "normalized_end": "1619-02-13",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1618,
   "year_end": 1619,
   "place": null,
   "places": [],
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "location_id": "68bb605c-7d14-56a9-97e3-82b7ce5a2939",
   "claim_count": 4,
   "evidence": {
    "evidence_id": "date:4eab1bde-acc7-5021-91d3-cc669b13e710",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b19",
     "paragraph_id": "b19",
     "char_start": 894,
     "char_end": 925,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b19 · chars 894-925",
    "original_text": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
    "original_language": "lzh",
    "layer_id": "07cbced5-9f57-5ee8-988e-9f6a0b2621af",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "90969fa2-eddc-5a40-b3d6-307ed3535482",
   "kind": "CLAIM",
   "label": "高麗攻 攻",
   "ref_id": "6bd59059-768a-5d83-a53c-9f54b925bdb6",
   "original_time": "萬曆四十七年己未仲春二十有二日",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1619-02-14",
   "normalized_end": "1620-02-02",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1619,
   "year_end": 1620,
   "place": "一軍與北關",
   "places": [
    "一軍與北關"
   ],
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "location_id": "1400dd2e-ca2c-5e8e-8784-a7b36801f894",
   "claim_count": 10,
   "evidence": {
    "evidence_id": "date:90969fa2-eddc-5a40-b3d6-307ed3535482",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b33",
     "paragraph_id": "b33",
     "char_start": 1685,
     "char_end": 1792,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b33 · chars 1685-1792",
    "original_text": "萬曆四十七年己未仲春二十有二日，楊經略鎬用古行師，不刻日編陣，一軍出西方，一軍出西北，一軍與北關會搗之，一軍將海師，合高麗攻其東，西師大帥杜總戎松，而劉總戎綎將西北軍，李如柏、馬林等為後援，師號十二萬，不滿十萬人。",
    "original_language": "lzh",
    "layer_id": "fa4bffef-8b66-5b71-8b3f-8da63da31c0b",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "edb60aee-b39c-5a54-ad97-a16b3467cb8b",
   "kind": "CLAIM",
   "label": "固鎮 UNCLASSIFIED",
   "ref_id": "f7ec8d05-12d1-5036-9411-adde3768cb83",
   "original_time": "萬曆四十七年至天啟六年",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1619-02-14",
   "normalized_end": "1620-02-02",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1619,
   "year_end": 1620,
   "place": "固鎮",
   "places": [
    "固鎮"
   ],
   "version_id": "d4b95943-b98c-4bb6-820a-d156758f2cf6",
   "location_id": "e634bd7d-9565-5727-960e-a22619fffee9",
   "claim_count": 5,
   "evidence": {
    "evidence_id": "date:edb60aee-b39c-5a54-ad97-a16b3467cb8b",
    "source_id": "213ecf8d-5e07-433b-9daa-c5d2bd67b99a",
    "source_title": "Chongzhen Changbian juan 1",
    "version_id": "d4b95943-b98c-4bb6-820a-d156758f2cf6",
    "edition": null,
    "locator": {
     "source_version_id": "d4b95943-b98c-4bb6-820a-d156758f2cf6",
     "page": null,
     "block_id": "b16",
     "paragraph_id": "b16",
     "char_start": 1441,
     "char_end": 1470,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b16 · chars 1441-1470",
    "original_text": "固鎮京運，自萬曆四十七年至天啟六年，共欠銀十五萬九千餘兩。",
    "original_language": "lzh",
    "layer_id": "b58b66db-005e-5077-a5d7-ab82f205e6d7",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "2d4c67ea-f491-5c1f-ac53-c64b938be06f",
   "kind": "CLAIM",
   "label": "UNCLASSIFIED",
   "ref_id": "50cbec97-b657-5831-a2f2-19089ed39460",
   "original_time": "泰昌元年",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "泰昌",
   "normalized_start": "1620-02-03",
   "normalized_end": "1621-01-21",
   "time_status": "INFERRED",
   "rule_version": "REIGN:泰昌@calendar_rc0_1",
   "confidence": 0.6,
   "year": 1620,
   "year_end": 1621,
   "place": null,
   "places": [],
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "location_id": "68bd59f2-cd62-5d16-9f30-11a6dc629d4c",
   "claim_count": 3,
   "evidence": {
    "evidence_id": "date:2d4c67ea-f491-5c1f-ac53-c64b938be06f",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b64",
     "paragraph_id": "b64",
     "char_start": 6226,
     "char_end": 6251,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b64 · chars 6226-6251",
    "original_text": "九月朔，帝崩，凡登極一月，詔以八月以後稱泰昌元年。",
    "original_language": "lzh",
    "layer_id": "fcfaa842-10ca-50ff-929a-0602f115cfad",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "c972ff0c-3c87-5194-bf8e-3f77413d7f57",
   "kind": "CLAIM",
   "label": "UNCLASSIFIED",
   "ref_id": "119c4002-6b94-592b-8d3a-e6b85d1e92ce",
   "original_time": "萬曆四十八年庚申九月初六日登極",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "万历",
   "normalized_start": "1620-02-03",
   "normalized_end": "1621-01-21",
   "time_status": "INFERRED",
   "rule_version": "REIGN:万历@calendar_rc0_1",
   "confidence": 0.9,
   "year": 1620,
   "year_end": 1621,
   "place": null,
   "places": [],
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "location_id": "74431e1a-2293-53d1-9fa4-0821f7f9533d",
   "claim_count": 4,
   "evidence": {
    "evidence_id": "date:c972ff0c-3c87-5194-bf8e-3f77413d7f57",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b77",
     "paragraph_id": "b77",
     "char_start": 7300,
     "char_end": 7332,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b77 · chars 7300-7332",
    "original_text": "熹宗，光宗之子，萬曆四十八年庚申九月初六日登極，即泰昌之元年也。",
    "original_language": "lzh",
    "layer_id": "63f1593a-f6ac-57ea-9e36-66ecd0b957b9",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  },
  {
   "item_id": "4385509a-32d5-5013-ba50-a594d4db77e8",
   "kind": "CLAIM",
   "label": "李氏撫 UNCLASSIFIED",
   "ref_id": "68208d2c-8641-50eb-8b2d-a5327ea8e2d3",
   "original_time": "泰昌元年九月移宮後",
   "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
   "reign_title": "泰昌",
   "normalized_start": "1620-02-03",
   "normalized_end": "1621-01-21",
   "time_status": "INFERRED",
   "rule_version": "REIGN:泰昌@calendar_rc0_1",
   "confidence": 0.6,
   "year": 1620,
   "year_end": 1621,
   "place": null,
   "places": [],
   "version_id": "d4b95943-b98c-4bb6-820a-d156758f2cf6",
   "location_id": "fe3bd112-a190-5431-8b45-2e9e98b78687",
   "claim_count": 1,
   "evidence": {
    "evidence_id": "date:4385509a-32d5-5013-ba50-a594d4db77e8",
    "source_id": "213ecf8d-5e07-433b-9daa-c5d2bd67b99a",
    "source_title": "Chongzhen Changbian juan 1",
    "version_id": "d4b95943-b98c-4bb6-820a-d156758f2cf6",
    "edition": null,
    "locator": {
     "source_version_id": "d4b95943-b98c-4bb6-820a-d156758f2cf6",
     "page": null,
     "block_id": "b0",
     "paragraph_id": "b0",
     "char_start": 85,
     "char_end": 111,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b0 · chars 85-111",
    "original_text": "泰昌元年九月移宮後，熹宗改命莊妃李氏撫視，居勗勤宮。",
    "original_language": "lzh",
    "layer_id": "d6a2f1b1-81e7-5d61-8806-a2c713a6d9d9",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.0
   }
  }
 ],
 "sources": [
  {
   "source_id": "790ef975-c9d0-4f1d-ad51-8290daa9a9fd",
   "source_version_id": "e6545c5b-255e-4665-ad69-bfbd21740574",
   "title": "File:Harvard drs 12666360 大明英宗睿皇帝實錄 卷九十一.pdf",
   "source_type": "SCANNED_BOOK",
   "language": "lzh",
   "sha256": "23b828d46426f175cedac90fcaaca4efe7897efcd45cdfc91c6a4667ec90000a",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "Public domain",
   "edition": null,
   "counts": {
    "segments": 32,
    "claims": 0,
    "observations": 0
   },
   "authenticity_status": "NOT_ASSESSED",
   "independence_status": "UNKNOWN",
   "created_at": "2026-10-06T03:10:59.741984"
  },
  {
   "source_id": "935c03e3-9563-4daa-b7f8-f07f7080a74e",
   "source_version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
   "title": "China total population 1820-1900 (WDI)",
   "source_type": "STRUCTURED_DATASET",
   "language": "zh",
   "sha256": "7e57ffb9709a2a4e889b8f510c29f39d7ab15756fa6df2c2b2c972c941b178f9",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY 4.0 (World Bank Open Data terms)",
   "edition": null,
   "counts": {
    "segments": 0,
    "claims": 0,
    "observations": 66
   },
   "authenticity_status": "NOT_ASSESSED",
   "independence_status": "UNKNOWN",
   "created_at": "2026-10-06T03:07:52.150835"
  },
  {
   "source_id": "9d01c189-898d-4ecf-a5d7-be52fd0305db",
   "source_version_id": "e28a563c-99e5-4e8f-939a-6d7c2abf229c",
   "title": "Ming Shi (Siku Quanshu edition) juan 77",
   "source_type": "STRUCTURED_DATASET",
   "language": "lzh",
   "sha256": "28c7b059e99fab1c8d6d4eee519f36250a910fb4f371a27a308033e45b6dface",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
   "edition": null,
   "counts": {
    "segments": 14,
    "claims": 224,
    "observations": 0
   },
   "authenticity_status": "UNKNOWN",
   "independence_status": "DEPENDENT",
   "created_at": "2026-10-06T03:07:52.142475"
  },
  {
   "source_id": "eb02c4d1-bc77-4f34-b058-1e03eb91a1a0",
   "source_version_id": "41a6ee88-f896-4603-90c7-45137f3535c4",
   "title": "Ming Shi juan 77 (Shihuo zhi I)",
   "source_type": "STRUCTURED_SOURCE_TEXT",
   "language": "lzh",
   "sha256": "5d9e4e55ec89c609df8a0c91ca862a56c62156dea51ef3e058128ea8f3d41f60",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
   "edition": null,
   "counts": {
    "segments": 326,
    "claims": 262,
    "observations": 0
   },
   "authenticity_status": "UNKNOWN",
   "independence_status": "DEPENDENT",
   "created_at": "2026-10-06T03:07:52.135003"
  },
  {
   "source_id": "f9c0f8d8-58d4-418b-8632-9ef96f66367f",
   "source_version_id": "95d9326a-41fa-47eb-b3dd-8dd6d6242c07",
   "title": "Guoique juan 104",
   "source_type": "NARRATIVE",
   "language": "lzh",
   "sha256": "a0580f116f746a05330ab2194b1d8968b914a99674995e3b813a945172ad4ab4",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
   "edition": null,
   "counts": {
    "segments": 3335,
    "claims": 713,
    "observations": 0
   },
   "authenticity_status": "UNKNOWN",
   "independence_status": "DEPENDENT",
   "created_at": "2026-10-06T03:07:52.128562"
  },
  {
   "source_id": "a7c7dc64-a877-4d51-b474-a5ea2493e0a3",
   "source_version_id": "40ac95d5-791c-4af4-bb94-c8d5677445c2",
   "title": "Chongzhen Changbian juan 33",
   "source_type": "NARRATIVE",
   "language": "lzh",
   "sha256": "0fad932943bc4cf964a3a4ab6397c2390ca24b9292d21c5ef3edba1a22722ecc",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
   "edition": null,
   "counts": {
    "segments": 136,
    "claims": 363,
    "observations": 0
   },
   "authenticity_status": "UNKNOWN",
   "independence_status": "DEPENDENT",
   "created_at": "2026-10-06T03:07:52.121696"
  },
  {
   "source_id": "213ecf8d-5e07-433b-9daa-c5d2bd67b99a",
   "source_version_id": "d4b95943-b98c-4bb6-820a-d156758f2cf6",
   "title": "Chongzhen Changbian juan 1",
   "source_type": "NARRATIVE",
   "language": "lzh",
   "sha256": "02210ff7b0dfd37b0dbe2809e556d4f91b5ae684918d569dddd907a6e268e24b",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
   "edition": null,
   "counts": {
    "segments": 95,
    "claims": 71,
    "observations": 0
   },
   "authenticity_status": "UNKNOWN",
   "independence_status": "DEPENDENT",
   "created_at": "2026-10-06T03:07:52.114006"
  },
  {
   "source_id": "6ff7569c-6a58-47e4-9a6a-ef3b0f53ee52",
   "source_version_id": "5061e746-e6a5-43de-bfc5-93c96eedd814",
   "title": "Ming Ji Bei Lue juan 16",
   "source_type": "NARRATIVE",
   "language": "lzh",
   "sha256": "d9a14daf8872c1a9b654bb561ec35c66421fe80d0619b0a756b67566c2b7430f",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
   "edition": null,
   "counts": {
    "segments": 396,
    "claims": 364,
    "observations": 0
   },
   "authenticity_status": "UNKNOWN",
   "independence_status": "DEPENDENT",
   "created_at": "2026-10-06T03:07:52.106732"
  },
  {
   "source_id": "7c13b595-3654-4779-b30b-b83e6a298efc",
   "source_version_id": "4fff7d4d-c840-4e27-9539-c1e6a2707752",
   "title": "Ming Ji Bei Lue juan 13",
   "source_type": "NARRATIVE",
   "language": "lzh",
   "sha256": "adb4150cde00e2ef6f24a87c482bd708579e0a9b85938376189007787688cc5e",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
   "edition": null,
   "counts": {
    "segments": 404,
    "claims": 306,
    "observations": 0
   },
   "authenticity_status": "UNKNOWN",
   "independence_status": "DEPENDENT",
   "created_at": "2026-10-06T03:07:52.099257"
  },
  {
   "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "title": "Ming Ji Bei Lue juan 1",
   "source_type": "NARRATIVE",
   "language": "lzh",
   "sha256": "6d7f7f51bdfc07a442b42661f26b9c58749dd6377f0510c9af9d214515eedc1f",
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
   "edition": null,
   "counts": {
    "segments": 424,
    "claims": 439,
    "observations": 0
   },
   "authenticity_status": "UNKNOWN",
   "independence_status": "INDEPENDENT",
   "created_at": "2026-10-06T03:07:52.090224"
  }
 ],
 "facsimile": {
  "version": "e6545c5b-255e-4665-ad69-bfbd21740574",
  "filename": "Harvard_drs_12666360_大明英宗睿皇帝實錄_卷九十一_pdf.pdf",
  "page_image": {
   "kind": "pdf",
   "path": "D:\\Project\\历史知识库\\hcis\\.runtime\\real_workspace\\史料庫\\23\\23b828d46426f175cedac90fcaaca4efe7897efcd45cdfc91c6a4667ec90000a\\Harvard_drs_12666360_大明英宗睿皇帝實錄_卷九十一_pdf.pdf",
   "page": 1,
   "note": "page rasterization is performed by the parser/OCR adapters"
  },
  "layer_types": [
   "OCR"
  ],
  "locations": [
   {
    "id": "e6854477-4c31-5179-aff6-2102bce718e0",
    "page": 1,
    "block_id": "ocr-p1",
    "char_start": null,
    "char_end": null,
    "sheet": null,
    "row": null,
    "column": null,
    "cell": null,
    "locator": {
     "granularity": "PAGE_BLOCK",
     "ocr_boxes": [
      {
       "text": "(4)",
       "bbox": [
        1775,
        385,
        1996,
        541
       ],
       "confidence": 0.99943
      },
      {
       "text": "91",
       "bbox": [
        2009,
        2978,
        2214,
        3210
       ],
       "confidence": 0.999347
      }
     ],
     "source_image": "D:\\Project\\历史知识库\\hcis\\.runtime\\ocr_pages\\Harvard_drs_12666360_大明英宗睿皇帝實錄_卷九十一_pdf_p1.png",
     "source_pdf_page": 1
    }
   },
   {
    "id": "84702a77-2341-506d-afa6-e352d9b90459",
    "page": 2,
    "block_id": "ocr-p2",
    "char_start": null,
    "char_end": null,
    "sheet": null,
    "row": null,
    "column": null,
    "cell": null,
    "locator": {
     "granularity": "PAGE_BLOCK",
     "ocr_boxes": [
      {
       "text": "太廟遣中官祭司竈之神命陝西管粮官勘實",
       "bbox": [
        1381,
        762,
        1543,
        3445
       ],
       "confidence": 0.969671
      },
      {
       "text": "大明英宗睿皇帝實錄卷之九十一",
       "bbox": [
        1740,
        754,
        1909,
        2648
       ],
       "confidence": 0.98036
      },
      {
       "text": "事中楊信民奏通州直抵南京沿途委官收粮收",
       "bbox": [
        483,
        864,
        649,
        3421
       ],
       "confidence": 0.997263
      },
      {
       "text": "者蠲免其食足之家令見任及經考滿官併督秋",
       "bbox": [
        1012,
        864,
        1194,
        3436
       ],
       "confidence": 0.995282
      },
      {
       "text": "各府衛軍民年遠借過官粮果逃故貧難不能償",
       "bbox": [
        1199,
        862,
        1368,
        3451
       ],
       "confidence": 0.994898
      },
      {
       "text": "乞俱如巡按監察御史例一年一替奏下户部議",
       "bbox": [
        123,
        879,
        302,
        3440
       ],
       "confidence": 0.977477
      },
      {
       "text": "鈔住居日不免役用軍民起造房屋侵種民田",
       "bbox": [
        302,
        879,
        474,
        3417
       ],
       "confidence": 0.99693
      },
      {
       "text": "給由從鎮守陝西右僉都御史王翱奏請也給",
       "bbox": [
        649,
        876,
        838,
        3428
       ],
       "confidence": 0.991998
      },
      {
       "text": "成償官或本色或折收銀布絹考滿官督完方許",
       "bbox": [
        844,
        872,
        1017,
        3429
       ],
       "confidence": 0.9987
      },
      {
       "text": "正統七年四月辛卯朔享",
       "bbox": [
        1571,
        891,
        1720,
        2247
       ],
       "confidence": 0.998362
      }
     ],
     "source_image": "D:\\Project\\历史知识库\\hcis\\.runtime\\ocr_pages\\Harvard_drs_12666360_大明英宗睿皇帝實錄_卷九十一_pdf_p2.png",
     "source_pdf_page": 2
    }
   },
   {
    "id": "f859d956-8e1b-5496-8e87-7ca3d70a2846",
    "page": 3,
    "block_id": "ocr-p3",
    "char_start": null,
    "char_end": null,
    "sheet": null,
    "row": null,
    "column": null,
    "cell": null,
    "locator": {
     "granularity": "PAGE_BLOCK",
     "ocr_boxes": [
      {
       "text": "景陵宰牲亭勑鎮守松潘都指揮僉事王杲高廣",
       "bbox": [
        1195,
        746,
        1358,
        3433
       ],
       "confidence": 0.986641
      },
      {
       "text": "上以河南山東弁直隸鳳陽真定等府去年蝗災慮",
       "bbox": [
        2897,
        755,
        3061,
        3424
       ],
       "confidence": 0.976065
      },
      {
       "text": "獻陵",
       "bbox": [
        1391,
        766,
        1530,
        1042
       ],
       "confidence": 0.9855
      },
      {
       "text": "遣人入番能不侵擾啓釁以若所為皆殺身之道",
       "bbox": [
        133,
        880,
        289,
        3416
       ],
       "confidence": 0.975826
      },
      {
       "text": "等物有差陞雲南都司斷事司斷事王彥為澂",
       "bbox": [
        3257,
        871,
        3424,
        3401
       ],
       "confidence": 0.978069
      },
      {
       "text": "重典命爾二人代之近者粟谷等寨蠻夷刼粮夫",
       "bbox": [
        484,
        883,
        642,
        3418
       ],
       "confidence": 0.976638
      },
      {
       "text": "嚴兵備固封疆禁暴亂以安良善耳前命趙得趙",
       "bbox": [
        843,
        885,
        1005,
        3422
       ],
       "confidence": 0.999551
      },
      {
       "text": "為宗人府儀賔賜誥命冠服等件甲午命建",
       "bbox": [
        1561,
        886,
        1718,
        3276
       ],
       "confidence": 0.997005
      },
      {
       "text": "輔國將軍贊倫第十女為洛清鄉君配戴瑄命瑄",
       "bbox": [
        1741,
        884,
        1898,
        3416
       ],
       "confidence": 0.983248
      },
      {
       "text": "所屬設法掘燎母遺民患癸已封靖江王府故",
       "bbox": [
        2367,
        885,
        2535,
        3420
       ],
       "confidence": 0.965682
      },
      {
       "text": "東河南遣人馳驛齋文令三司各委堂上官徧歷",
       "bbox": [
        2548,
        884,
        2708,
        3420
       ],
       "confidence": 0.969543
      },
      {
       "text": "有遺種復生直隸命侍郎等官徃督軍衛有司山",
       "bbox": [
        2727,
        884,
        2886,
        3405
       ],
       "confidence": 0.979474
      },
      {
       "text": "官族馮清向武州頭目唐玉等來朝貢馬賜綵幣",
       "bbox": [
        3436,
        877,
        3600,
        3427
       ],
       "confidence": 0.98579
      },
      {
       "text": "諒同守松潘縱私營利枉害良善致變外夷已寘",
       "bbox": [
        664,
        890,
        822,
        3434
       ],
       "confidence": 0.979471
      },
      {
       "text": "辰廣西忠州官族黃琳憑祥縣官族李青都康州",
       "bbox": [
        3616,
        884,
        3776,
        3407
       ],
       "confidence": 0.996977
      },
      {
       "text": "殺官軍若兵備嚴撫綏善豈有此失又聞爾等欲",
       "bbox": [
        312,
        895,
        469,
        3416
       ],
       "confidence": 0.998301
      },
      {
       "text": "江府知府從都察院右僉都御史丁璿薦也",
       "bbox": [
        3078,
        894,
        3242,
        3133
       ],
       "confidence": 0.997246
      },
      {
       "text": "粮并各馬房監收草料官仍三年一替從之○壬",
       "bbox": [
        3794,
        889,
        3958,
        3422
       ],
       "confidence": 0.955955
      },
      {
       "text": "揚州等處收鈔官宜如所奏其附近通州等處收",
       "bbox": [
        3972,
        888,
        4132,
        3409
       ],
       "confidence": 0.997775
      },
      {
       "text": "曰王者一視同仁固無間華夷朝廷命將守邊惟",
       "bbox": [
        1024,
        900,
        1178,
        3414
       ],
       "confidence": 0.9936
      }
     ],
     "source_image": "D:\\Project\\历史知识库\\hcis\\.runtime\\ocr_pages\\Harvard_drs_12666360_大明英宗睿皇帝實錄_卷九十一_pdf_p3.png",
     "source_pdf_page": 3
    }
   }
  ],
  "ocr_lines": [
   {
    "id": "b3e1383d-9a7a-564f-8880-f71cfa472012",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.98391785,
    "location_id": "08fe4284-2921-52d5-8798-415e3e7016a0",
    "content": "為宗人府儀賔賜誥命冠服等件甲午命建"
   },
   {
    "id": "e9c1c9ad-21eb-5a4c-8565-a758cf130c19",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.98391785,
    "location_id": "0ab4d226-57e4-5a2b-9a3f-f71344642cdb",
    "content": "官族馮清向武州頭目唐玉等來朝貢馬賜綵幣"
   },
   {
    "id": "859c5ba7-6d5f-57fc-91cd-8bf9d93ac2ff",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.98391785,
    "location_id": "1a1d0ab2-0873-5726-8552-e30af7f8c739",
    "content": "輔國將軍贊倫第十女為洛清鄉君配戴瑄命瑄"
   },
   {
    "id": "6856b6e4-5802-5376-944c-079f0ff998a8",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.98391785,
    "location_id": "1a38e30c-4a02-557d-91bf-c1427dcfd956",
    "content": "辰廣西忠州官族黃琳憑祥縣官族李青都康州"
   },
   {
    "id": "f4e9383e-0573-5119-bed0-14c54ca36552",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.9900941,
    "location_id": "1c98fc0f-7cd1-5712-84e5-e3498831d3db",
    "content": "者蠲免其食足之家令見任及經考滿官併督秋"
   },
   {
    "id": "b5f7d8a8-b223-51ac-8d40-091994f500e2",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.9900941,
    "location_id": "1cbc5fb0-2f64-5f89-bfd3-77daec040ad2",
    "content": "乞俱如巡按監察御史例一年一替奏下户部議"
   },
   {
    "id": "af6f9f94-1f35-55bf-bdf2-67ad51402791",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.98391785,
    "location_id": "1d54d21d-803b-572b-8787-9b6af5033ec9",
    "content": "殺官軍若兵備嚴撫綏善豈有此失又聞爾等欲"
   },
   {
    "id": "897d7aff-3120-523a-ad65-c2c4a2ea1e99",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.98391785,
    "location_id": "28264f83-6070-5e13-b759-4709b1f0685d",
    "content": "等物有差陞雲南都司斷事司斷事王彥為澂"
   },
   {
    "id": "424bd259-f2f3-5aec-aca1-7702e85dc444",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.9900941,
    "location_id": "346f0e3b-dfd9-5541-8d04-cdbf1f3bd131",
    "content": "成償官或本色或折收銀布絹考滿官督完方許"
   },
   {
    "id": "a3e89bf6-6418-5e51-88d8-aa6b0a5ed430",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.9900941,
    "location_id": "3dae943e-bf1a-5cf0-81a0-328229d61c98",
    "content": "給由從鎮守陝西右僉都御史王翱奏請也給"
   },
   {
    "id": "c834a623-ac90-5036-b8ff-cefe30028dd4",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.98391785,
    "location_id": "52a2b469-caef-55b2-88f1-4820a639cf0a",
    "content": "曰王者一視同仁固無間華夷朝廷命將守邊惟"
   },
   {
    "id": "073c1c2d-f5ff-5b64-899b-18c1546596bb",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.9900941,
    "location_id": "58721823-1add-5450-807e-fc7835214139",
    "content": "鈔住居日不免役用軍民起造房屋侵種民田"
   },
   {
    "id": "15181456-3d84-5e0b-bb45-ad2ac24ad146",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.9900941,
    "location_id": "5a97174a-007e-5a9c-8c47-a77d49874b52",
    "content": "太廟遣中官祭司竈之神命陝西管粮官勘實"
   },
   {
    "id": "e4397e08-906b-5c87-9e9e-ef665672d6a8",
    "type": "OCR",
    "language": "zh",
    "script": "Han",
    "parent_layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "generated_by": "paddleocr@paddleocr==3.7.0,paddlepaddle==3.1.1,paddle==3.1.1,models=PP-OCRv6_medium_det(default)+PP-OCRv6_medium_rec(default)",
    "model_version": null,
    "confidence": 0.98391785,
    "location_id": "632f965f-266a-5d97-8ad4-30f336fc34a3",
    "content": "所屬設法掘燎母遺民患癸已封靖江王府故"
   }
  ],
  "segments": [
   {
    "id": "04409922-3f83-5a98-8164-f1adb262e859",
    "type": "BODY",
    "content": "成償官或本色或折收銀布絹考滿官督完方許",
    "location_id": "346f0e3b-dfd9-5541-8d04-cdbf1f3bd131",
    "layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
    "metadata": {
     "piece_index": 8,
     "layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
     "char_start": 152,
     "char_end": 171
    }
   },
   {
    "id": "0f048f01-5494-5345-9246-eed51b1dc6a9",
    "type": "BODY",
    "content": "殺官軍若兵備嚴撫綏善豈有此失又聞爾等欲",
    "location_id": "1d54d21d-803b-572b-8787-9b6af5033ec9",
    "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "metadata": {
     "piece_index": 15,
     "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
     "char_start": 280,
     "char_end": 299
    }
   },
   {
    "id": "12330446-f797-59ed-b3ba-95528d08a5bb",
    "type": "BODY",
    "content": "給由從鎮守陝西右僉都御史王翱奏請也給",
    "location_id": "3dae943e-bf1a-5cf0-81a0-328229d61c98",
    "layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
    "metadata": {
     "piece_index": 7,
     "layer_id": "d6c14f1f-7ddd-5635-b76e-154b7fa2de7d",
     "char_start": 133,
     "char_end": 151
    }
   },
   {
    "id": "16fc5727-d548-557e-88b6-e23b1fe63e04",
    "type": "BODY",
    "content": "所屬設法掘燎母遺民患癸已封靖江王府故",
    "location_id": "632f965f-266a-5d97-8ad4-30f336fc34a3",
    "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "metadata": {
     "piece_index": 9,
     "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
     "char_start": 161,
     "char_end": 179
    }
   },
   {
    "id": "2413cb79-0a35-5848-ac76-1a69410bbd5c",
    "type": "BODY",
    "content": "景陵宰牲亭勑鎮守松潘都指揮僉事王杲高廣",
    "location_id": "a352da8c-32c0-5dc1-bcb7-70ede4a17518",
    "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "metadata": {
     "piece_index": 0,
     "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
     "char_start": 0,
     "char_end": 19
    }
   },
   {
    "id": "2fb762e0-6cdf-5fe7-aa4c-3db97b9fb901",
    "type": "BODY",
    "content": "遣人入番能不侵擾啓釁以若所為皆殺身之道",
    "location_id": "b1fcdb04-6e1c-5c4a-8b17-28363cbfd9d3",
    "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "metadata": {
     "piece_index": 3,
     "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
     "char_start": 44,
     "char_end": 63
    }
   },
   {
    "id": "3c959dd9-5b14-531a-a701-17e011446aca",
    "type": "BODY",
    "content": "有遺種復生直隸命侍郎等官徃督軍衛有司山",
    "location_id": "f579682d-9318-5870-8a2d-7f2a138a2e99",
    "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "metadata": {
     "piece_index": 11,
     "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
     "char_start": 200,
     "char_end": 219
    }
   },
   {
    "id": "4f3c490f-c9d9-5b6d-8394-1ccdc3bf166d",
    "type": "BODY",
    "content": "東河南遣人馳驛齋文令三司各委堂上官徧歷",
    "location_id": "eeb19675-2900-5ce7-93dc-083116766c36",
    "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
    "metadata": {
     "piece_index": 10,
     "layer_id": "2078b2ff-2b45-51da-a97a-366b2c95439b",
     "char_start": 180,
     "char_end": 199
    }
   }
  ],
  "criticism": {
   "authenticity_status": "NOT_ASSESSED",
   "independence_status": "UNKNOWN",
   "known_biases": [],
   "transmission_notes": null,
   "survival_bias_notes": null,
   "confidence": 0.0
  },
  "genealogy": {
   "status": "READY",
   "scope_key": "GLOBAL",
   "raw_source_count": 9,
   "independent_cluster_count": 2
  }
 },
 "paper": {
  "version": {
   "id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "sha256": "6d7f7f51bdfc07a442b42661f26b9c58749dd6377f0510c9af9d214515eedc1f",
   "filename": "明季北略_卷01.txt",
   "edition": null,
   "privacy_class": "LOCAL_PREFERRED",
   "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
   "metadata": {
    "original_path": "D:\\Project\\历史知识库\\hcis\\corpus\\downloaded\\wikisource\\明季北略_卷01.txt",
    "original_filename": "明季北略_卷01.txt",
    "size_bytes": 27838,
    "ingested_at": "2026-10-06T03:07:52.087684+00:00",
    "provenance": {
     "provider": "zh.wikisource",
     "provider_display": "Wikisource (Chinese) — 维基文库",
     "institution": "Wikimedia Foundation",
     "collection": "zh.wikisource.org",
     "external_id": "pageid=109394",
     "persistent_identifier": "wikisource-revid:2554621",
     "landing_url": "https://zh.wikisource.org/wiki/明季北略/卷01",
     "media_url": "D:\\Project\\历史知识库\\hcis\\corpus\\downloaded\\wikisource\\明季北略_卷01.txt",
     "rights": "page text CC BY-SA 4.0; underlying work public domain",
     "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
     "access_condition": "OPEN",
     "retrieval_method": "MediaWiki API action=query rvslots=main (official read-only API)",
     "connector_version": "hcis-fetch/0.2",
     "retrieved_at": "2026-10-05T06:39:07.912895+00:00",
     "revid": 2554621,
     "revision_timestamp": "2025-04-27T00:25:51Z",
     "usage_terms": null,
     "author": null,
     "source_statement": null
    },
    "metadata": {
     "role": "narrative",
     "sha256_remote": "6d7f7f51bdfc07a442b42661f26b9c58749dd6377f0510c9af9d214515eedc1f",
     "bytes": 27838
    },
    "proposed": {
     "canonical_title": {
      "value": "Ming Ji Bei Lue juan 1",
      "confidence": 0.9,
      "method": "source_record"
     },
     "document_type": {
      "value": "BIOGRAPHY",
      "confidence": 0.5,
      "method": "marker:傳"
     },
     "author": {
      "value": "成績",
      "confidence": 0.45,
      "method": "attribution_phrase"
     },
     "content_period": {
      "value": [
       "天啟",
       "康熙",
       "泰昌",
       "萬曆"
      ],
      "confidence": 0.5,
      "method": "reign_title_mentions"
     }
    },
    "confirmed": {}
   }
  },
  "layer_types": [
   "TRANSCRIPTION"
  ],
  "layers": [
   {
    "id": "67d4c893-45c1-5214-858e-3e07e9ee6d34",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "0078607c-d352-57b9-a28b-1a876fdb9877",
    "content": "通國謂遼必亡，不欲發軍器火藥而恐再為寇資也；"
   },
   {
    "id": "b006267c-fc2a-5ca3-95f8-badbd1465a89",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "00ccb5c0-42f6-50c8-9718-dc07a4dd0bb5",
    "content": "六月甲子夜京師異常風變，聲若轟雷，刮倒正陽門外牌坊。"
   },
   {
    "id": "41156cb7-2456-5c5a-a97e-08b0dcf0bb3b",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "014facdc-9535-5fcd-a412-9bbfa8f81cc5",
    "content": "山東地震龍鬥。"
   },
   {
    "id": "683a9828-f243-5b73-918a-ff2cef2d92bd",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "01556cd1-9f28-5216-b8aa-cae1b91c8561",
    "content": "頃之杳然，至今故老猶謂陰兵亂也。"
   },
   {
    "id": "216b6071-3c7e-503a-adc8-732b4c5b4602",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "01a9b29c-2bf1-56f9-b771-0fc323d625c1",
    "content": "清撫、開鐵、蒲伊汛等城，鹹為敵陷，雖未遽復，而沈陽、奉集、寬叆、醮陽、長永、寬奠，皆棄城也，今皆復守，而遼陽無論已，此交代之城堡也。"
   },
   {
    "id": "4a38acc0-acf8-5bb1-b8db-fcd27d4d757b",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "01ff1b38-692a-580c-a203-daf27685dfa1",
    "content": "松果為鄉導所誘，如柏先逃，望援不至，遂碎首淪沒，寸骨不存，劉綎亦復血戰，一時死敵。"
   },
   {
    "id": "68234b20-ccbe-586b-aba0-f5dedf64aa7d",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "0284e31d-f032-5755-bf17-6439e1ccc1ad",
    "content": "今新天子出世，諸神下界擁護矣。"
   },
   {
    "id": "326e0636-97c7-5eed-8e44-9611f539c3d8",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "03404ebc-19af-53c0-814a-f899311ba9aa",
    "content": "廷弼掛眾議者三。"
   },
   {
    "id": "54c8054e-5151-5b8e-842d-41586ba8a41c",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "042b3829-5934-58d1-83fe-624119dde735",
    "content": "時神宗季年，天下猶晏如不信其說。"
   },
   {
    "id": "ded446ca-ae7c-5fc8-bd44-e1333851ab81",
    "type": "TRANSCRIPTION",
    "language": "lzh",
    "script": "Han",
    "parent_layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "generated_by": "NATIVE_TEXT",
    "model_version": null,
    "confidence": null,
    "location_id": "04e84dca-40c4-5423-bf65-b72727b8cc05",
    "content": "上諭李可灼拿解法司究問正罪。"
   }
  ],
  "segments": [
   {
    "id": "0030db78-4a52-54ea-8cd8-0bdc028d58a4",
    "type": "BODY",
    "content": "初萬曆四十三年乙卯五月初四日，驀有男子闖入東宮，以梃掊仆守門內侍一人，韓永用等呼集執之，送部鞫審。",
    "location_id": "25bad7fb-3f4a-5a9a-a76b-57e7e9211eae",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 290,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 6276,
     "char_end": 6325
    }
   },
   {
    "id": "00d154b5-80ed-5f47-8cc0-655c3fdd6cac",
    "type": "BODY",
    "content": "至謂職擁兵十餘萬不能大入大創，小入小創，斬賊擒王，而殃民蹙地，為敵人所笑，誠有如所嘆者，第言斬賊擒王之事，於此日之兵之將，且勿易言也。",
    "location_id": "30408ae9-c15b-529e-b9eb-471f222b0ea7",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 395,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 8594,
     "char_end": 8661
    }
   },
   {
    "id": "0192799f-a3f3-5b63-9d4c-bc419040f817",
    "type": "BODY",
    "content": "</onlyinclude>{{footer",
    "location_id": "3ef3137e-7433-5b02-97a1-85009e9b221e",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 419,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 9430,
     "char_end": 9452
    }
   },
   {
    "id": "025b64f6-c0a1-5c59-9a01-28550c88f02c",
    "type": "BODY",
    "content": "大兵冒板挖墻，自寅至未，墮東北角，積屍上城。",
    "location_id": "caf0c938-232e-5022-9192-fd981bc6d9ca",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 80,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 1385,
     "char_end": 1407
    }
   },
   {
    "id": "0345ce73-5010-5296-ac60-36da95824799",
    "type": "BODY",
    "content": "尋誅張差於市，斃龐、劉於內庭，事遂寢。",
    "location_id": "074e3b21-092c-509c-9370-19bb4643d401",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 310,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 6661,
     "char_end": 6680
    }
   },
   {
    "id": "04beeb11-a721-53bb-81c6-4bffe80362e3",
    "type": "BODY",
    "content": "大清主年六十誕辰，八子稱觴，議欲入邊。",
    "location_id": "99b5e1b5-8396-51cf-a3db-5d492a96213f",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 66,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 1015,
     "char_end": 1034
    }
   },
   {
    "id": "082bea82-bfdc-5289-9044-6228a3665b9d",
    "type": "BODY",
    "content": "九月二十六日，刑科參失機諸臣功罪狀：",
    "location_id": "ef048b23-7d39-5954-ad42-8bf026d648b4",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 193,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 4305,
     "char_end": 4323
    }
   },
   {
    "id": "089ef670-3e65-5e95-a393-b622b385852c",
    "type": "BODY",
    "content": "今新天子出世，諸神下界擁護矣。",
    "location_id": "0284e31d-f032-5755-bf17-6439e1ccc1ad",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 17,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 281,
     "char_end": 296
    }
   },
   {
    "id": "095b7175-0935-5ac1-ba96-6f5e6914dadf",
    "type": "BODY",
    "content": "且劉之火器妙絕諸軍，生平所恃以無衡者此也。",
    "location_id": "d9185c75-c07b-5664-ac1c-2c5c087f15f8",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 130,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 2774,
     "char_end": 2795
    }
   },
   {
    "id": "0973910f-c0fb-5743-8071-c7b94f132f9f",
    "type": "BODY",
    "content": "總兵張承允移師應援。",
    "location_id": "3d3e4256-41f4-50b2-ba9c-4d8084844bc2",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 64,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 951,
     "char_end": 961
    }
   },
   {
    "id": "0a3387ed-7c9c-5199-9885-530213f7f768",
    "type": "BODY",
    "content": "貞元，德宗年號也。",
    "location_id": "7f6cd1bf-539a-5ab8-8fdf-0a8a8a73bc39",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 32,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 474,
     "char_end": 483
    }
   },
   {
    "id": "0b29d662-1b64-534f-bd48-21680256684a",
    "type": "BODY",
    "content": "昨見賀世賢塘報，則僅僅斬一級、獲一盔、奪四韃馬耳，而遂誦功於部院，不亦羞朝廷而貽敵人笑耶？",
    "location_id": "2cfe48a2-aac0-5176-95e5-55ca896247f3",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "metadata": {
     "piece_index": 345,
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "char_start": 7437,
     "char_end": 7482
    }
   }
  ],
  "claims": [
   {
    "id": "1bcf29a8-2290-5cad-aa4a-4307cfc3d63a",
    "subject": "寇資也",
    "predicate": "寇",
    "epistemic_status": "UNCERTAIN",
    "confidence": 0.6,
    "location_id": "0078607c-d352-57b9-a28b-1a876fdb9877",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "object": {
     "value": null,
     "object_entities": [],
     "place": null,
     "time_expressions": [],
     "quote": "通國謂遼必亡，不欲發軍器火藥而恐再為寇資也；",
     "_extraction": {
      "rule": "sentence_triple_pattern",
      "confidence": 0.6,
      "status_rationale": "segment hedges the claim",
      "status_markers": [
       "恐"
      ]
     }
    }
   },
   {
    "id": "bd4bc3a0-add1-5e04-8ad6-3f5a347b561c",
    "subject": "六月甲子夜京師",
    "predicate": "UNCLASSIFIED",
    "epistemic_status": "ASSERTED",
    "confidence": 0.45,
    "location_id": "00ccb5c0-42f6-50c8-9718-dc07a4dd0bb5",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "object": {
     "value": {
      "original_value": "六",
      "parsed_value": 6,
      "original_unit": null,
      "quantity_type": "UNCLASSIFIED",
      "in_flattering_context": false
     },
     "object_entities": [],
     "place": "六月甲子夜京師",
     "time_expressions": [],
     "quote": "六月甲子夜京師異常風變，聲若轟雷，刮倒正陽門外牌坊。",
     "_extraction": {
      "rule": "sentence_triple_pattern",
      "confidence": 0.45,
      "status_rationale": "declarative statement, no hedge detected",
      "status_markers": []
     }
    }
   },
   {
    "id": "25f6a51d-9eb1-52c0-8ffc-62ab59a07dc7",
    "subject": null,
    "predicate": "地震",
    "epistemic_status": "ASSERTED",
    "confidence": 0.6,
    "location_id": "014facdc-9535-5fcd-a412-9bbfa8f81cc5",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "object": {
     "value": null,
     "object_entities": [],
     "place": null,
     "time_expressions": [],
     "quote": "山東地震龍鬥。",
     "_extraction": {
      "rule": "sentence_triple_pattern",
      "confidence": 0.6,
      "status_rationale": "declarative statement, no hedge detected",
      "status_markers": []
     }
    }
   },
   {
    "id": "e4b815a9-7300-5dc5-b632-333e4af9c0c1",
    "subject": null,
    "predicate": "亂",
    "epistemic_status": "ASSERTED",
    "confidence": 0.6,
    "location_id": "01556cd1-9f28-5216-b8aa-cae1b91c8561",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "object": {
     "value": null,
     "object_entities": [],
     "place": null,
     "time_expressions": [
      "頃之"
     ],
     "quote": "頃之杳然，至今故老猶謂陰兵亂也。",
     "_extraction": {
      "rule": "sentence_triple_pattern",
      "confidence": 0.6,
      "status_rationale": "declarative statement, no hedge detected",
      "status_markers": []
     }
    }
   },
   {
    "id": "154a04e7-08a0-5129-bb8f-a09b3a8e3304",
    "subject": "沈陽",
    "predicate": "陷",
    "epistemic_status": "ASSERTED",
    "confidence": 0.6,
    "location_id": "01a9b29c-2bf1-56f9-b771-0fc323d625c1",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "object": {
     "value": null,
     "object_entities": [],
     "place": "蒲伊汛等城",
     "time_expressions": [],
     "quote": "清撫、開鐵、蒲伊汛等城，鹹為敵陷，雖未遽復，而沈陽、奉集、寬叆、醮陽、長永、寬奠，皆棄城也，今皆復守，而遼陽無論已，此交代之城堡也。",
     "_extraction": {
      "rule": "sentence_triple_pattern",
      "confidence": 0.6,
      "status_rationale": "declarative statement, no hedge detected",
      "status_markers": []
     }
    }
   },
   {
    "id": "2d496a67-06e3-50d8-90f4-a1271da865dc",
    "subject": "劉綎亦",
    "predicate": "戰",
    "epistemic_status": "ASSERTED",
    "confidence": 0.6,
    "location_id": "01ff1b38-692a-580c-a203-daf27685dfa1",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "object": {
     "value": {
      "original_value": "一",
      "parsed_value": 1,
      "original_unit": null,
      "quantity_type": "UNCLASSIFIED",
      "in_flattering_context": false
     },
     "object_entities": [],
     "place": null,
     "time_expressions": [],
     "quote": "松果為鄉導所誘，如柏先逃，望援不至，遂碎首淪沒，寸骨不存，劉綎亦復血戰，一時死敵。",
     "_extraction": {
      "rule": "sentence_triple_pattern",
      "confidence": 0.6,
      "status_rationale": "declarative statement, no hedge detected",
      "status_markers": []
     }
    }
   },
   {
    "id": "6f63cf5e-c4b7-5a25-8ddd-3ad7422983f2",
    "subject": null,
    "predicate": "下",
    "epistemic_status": "ASSERTED",
    "confidence": 0.6,
    "location_id": "0284e31d-f032-5755-bf17-6439e1ccc1ad",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "object": {
     "value": null,
     "object_entities": [],
     "place": null,
     "time_expressions": [],
     "quote": "今新天子出世，諸神下界擁護矣。",
     "_extraction": {
      "rule": "sentence_triple_pattern",
      "confidence": 0.6,
      "status_rationale": "declarative statement, no hedge detected",
      "status_markers": []
     }
    }
   },
   {
    "id": "c2573847-3232-5422-a19f-45a93edf7736",
    "subject": null,
    "predicate": "UNCLASSIFIED",
    "epistemic_status": "ASSERTED",
    "confidence": 0.45,
    "location_id": "03404ebc-19af-53c0-814a-f899311ba9aa",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "object": {
     "value": {
      "original_value": "三",
      "parsed_value": 3,
      "original_unit": null,
      "quantity_type": "UNCLASSIFIED",
      "in_flattering_context": false
     },
     "object_entities": [],
     "place": null,
     "time_expressions": [],
     "quote": "廷弼掛眾議者三。",
     "_extraction": {
      "rule": "sentence_triple_pattern",
      "confidence": 0.45,
      "status_rationale": "declarative statement, no hedge detected",
      "status_markers": []
     }
    }
   }
  ],
  "dates": [
   {
    "id": "2adeb31d-5d06-556e-af27-42e946389688",
    "original": "萬曆四十四年丙辰",
    "system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
    "reign": "万历",
    "reign_year": 44,
    "normalized": [
     "1616-02-17",
     "1617-02-04"
    ],
    "rule": "REIGN:万历@calendar_rc0_1",
    "confidence": 0.9
   },
   {
    "id": "53831e92-8641-5f59-8e75-70d86465dc61",
    "original": "天啟六年丙寅八月初十日止",
    "system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
    "reign": "天启",
    "reign_year": 6,
    "normalized": [
     "1626-01-27",
     "1627-02-14"
    ],
    "rule": "REIGN:天启@calendar_rc0_1",
    "confidence": 0.9
   },
   {
    "id": "f027599f-5b4a-5e07-aa80-48147928dbab",
    "original": "萬曆四十二年甲寅",
    "system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
    "reign": "万历",
    "reign_year": 42,
    "normalized": [
     "1614-02-09",
     "1615-01-28"
    ],
    "rule": "REIGN:万历@calendar_rc0_1",
    "confidence": 0.9
   },
   {
    "id": "90addab4-cc43-59cc-b3a6-99ec7f09ed8e",
    "original": "頃之",
    "system": null,
    "reign": null,
    "reign_year": null,
    "normalized": [
     null,
     null
    ],
    "rule": "CALENDAR_UNRESOLVED",
    "confidence": 0.35
   },
   {
    "id": "3f74f418-7f8a-5e85-80b5-8b3245f05744",
    "original": "萬曆四十五年丁巳",
    "system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
    "reign": "万历",
    "reign_year": 45,
    "normalized": [
     "1617-02-05",
     "1618-01-25"
    ],
    "rule": "REIGN:万历@calendar_rc0_1",
    "confidence": 0.9
   },
   {
    "id": "4eab1bde-acc7-5021-91d3-cc669b13e710",
    "original": "萬曆四十六年戊午四月十五日",
    "system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
    "reign": "万历",
    "reign_year": 46,
    "normalized": [
     "1618-01-26",
     "1619-02-13"
    ],
    "rule": "REIGN:万历@calendar_rc0_1",
    "confidence": 0.9
   },
   {
    "id": "90969fa2-eddc-5a40-b3d6-307ed3535482",
    "original": "萬曆四十七年己未仲春二十有二日",
    "system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
    "reign": "万历",
    "reign_year": 47,
    "normalized": [
     "1619-02-14",
     "1620-02-02"
    ],
    "rule": "REIGN:万历@calendar_rc0_1",
    "confidence": 0.9
   },
   {
    "id": "f52802f8-27a3-502c-b0a5-2fee1b5ff790",
    "original": "萬曆二十六年戊戌十一月十七日五鼓",
    "system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
    "reign": "万历",
    "reign_year": 26,
    "normalized": [
     "1598-02-05",
     "1599-01-25"
    ],
    "rule": "REIGN:万历@calendar_rc0_1",
    "confidence": 0.9
   }
  ],
  "quantities": [
   {
    "id": "e9d5daa8-99f9-52b2-9333-29808e98b500",
    "original_value": {
     "raw": "一",
     "parsed_number": 1,
     "quote": "|section=卷一",
     "announced_or_hearsay": false
    },
    "original_unit": "UNRECORDED",
    "type": "UNCLASSIFIED",
    "normalized": {
     "status": "UNRESOLVED",
     "reason": "NO_UNIT_RECORDED_IN_SOURCE"
    },
    "normalized_unit": null,
    "rule": "METROLOGY_UNRESOLVED"
   },
   {
    "id": "104478a2-4a33-516e-b127-af405fac0c94",
    "original_value": {
     "raw": "六",
     "parsed_number": 6,
     "quote": "|author = 計六奇",
     "announced_or_hearsay": false
    },
    "original_unit": "UNRECORDED",
    "type": "UNCLASSIFIED",
    "normalized": {
     "status": "UNRESOLVED",
     "reason": "NO_UNIT_RECORDED_IN_SOURCE"
    },
    "normalized_unit": null,
    "rule": "METROLOGY_UNRESOLVED"
   },
   {
    "id": "fc5760d7-e74a-5408-b092-34108587b090",
    "original_value": {
     "raw": "二",
     "parsed_number": 2,
     "quote": "|next=[[../卷02|卷二]]",
     "announced_or_hearsay": false
    },
    "original_unit": "UNRECORDED",
    "type": "UNCLASSIFIED",
    "normalized": {
     "status": "UNRESOLVED",
     "reason": "NO_UNIT_RECORDED_IN_SOURCE"
    },
    "normalized_unit": null,
    "rule": "METROLOGY_UNRESOLVED"
   },
   {
    "id": "10adb4b1-47a1-53c7-a84c-3c95c5387759",
    "original_value": {
     "raw": "萬",
     "parsed_number": 10000,
     "quote": "萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。",
     "announced_or_hearsay": false
    },
    "original_unit": "UNRECORDED",
    "type": "UNCLASSIFIED",
    "normalized": {
     "status": "UNRESOLVED",
     "reason": "NO_UNIT_RECORDED_IN_SOURCE"
    },
    "normalized_unit": null,
    "rule": "METROLOGY_UNRESOLVED"
   },
   {
    "id": "a6ba037e-5bf3-55a8-a465-94ce1b04e2a2",
    "original_value": {
     "raw": "四十四",
     "parsed_number": 44,
     "quote": "萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。",
     "announced_or_hearsay": false
    },
    "original_unit": "UNRECORDED",
    "type": "UNCLASSIFIED",
    "normalized": {
     "status": "UNRESOLVED",
     "reason": "NO_UNIT_RECORDED_IN_SOURCE"
    },
    "normalized_unit": null,
    "rule": "METROLOGY_UNRESOLVED"
   },
   {
    "id": "9b875831-270c-51a3-b6ef-c9f76ddd3e2e",
    "original_value": {
     "raw": "十一",
     "parsed_number": 11,
     "quote": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
     "announced_or_hearsay": false
    },
    "original_unit": "UNRECORDED",
    "type": "UNCLASSIFIED",
    "normalized": {
     "status": "UNRESOLVED",
     "reason": "NO_UNIT_RECORDED_IN_SOURCE"
    },
    "normalized_unit": null,
    "rule": "METROLOGY_UNRESOLVED"
   },
   {
    "id": "406d5327-ac4e-5126-b84f-84e343a10881",
    "original_value": {
     "raw": "六",
     "parsed_number": 6,
     "quote": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
     "announced_or_hearsay": false
    },
    "original_unit": "UNRECORDED",
    "type": "UNCLASSIFIED",
    "normalized": {
     "status": "UNRESOLVED",
     "reason": "NO_UNIT_RECORDED_IN_SOURCE"
    },
    "normalized_unit": null,
    "rule": "METROLOGY_UNRESOLVED"
   },
   {
    "id": "9447bacf-fdec-5dee-a8b1-be46c78264c5",
    "original_value": {
     "raw": "八",
     "parsed_number": 8,
     "quote": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
     "announced_or_hearsay": false
    },
    "original_unit": "UNRECORDED",
    "type": "UNCLASSIFIED",
    "normalized": {
     "status": "UNRESOLVED",
     "reason": "NO_UNIT_RECORDED_IN_SOURCE"
    },
    "normalized_unit": null,
    "rule": "METROLOGY_UNRESOLVED"
   }
  ],
  "variants": [
   {
    "id": "9efa1258-58aa-581a-84f7-7d446c7e4e77",
    "group": "aba4d8a6-c32e-58f4-a13b-d78c85a80d50",
    "text": "|section=卷一",
    "type": "GENUINE_TEXTUAL_VARIANT",
    "confidence": 0.87,
    "location_id": "395418fc-fdbd-5cc6-92a6-5b87ff3a5ee7"
   },
   {
    "id": "5477925d-8b0f-5b5a-bc0e-ab4a5917a627",
    "group": "f498697b-06b9-5751-a7e7-1aedf54f7737",
    "text": "|next=[[../卷02|卷二]]",
    "type": "GENUINE_TEXTUAL_VARIANT",
    "confidence": 0.698,
    "location_id": "558906af-a36c-5179-8d57-1816d5e77282"
   },
   {
    "id": "edb6396b-b9b8-5dc0-acf8-e2128b5d073c",
    "group": "4c756234-c7ee-576e-af40-bcc7c2d9fd06",
    "text": "===清朝建元===",
    "type": "GENUINE_TEXTUAL_VARIANT",
    "confidence": 0.5,
    "location_id": "6fea69c8-cf02-588c-b1b3-33952658c9a1"
   },
   {
    "id": "51abae5d-2a7a-5ff3-9015-b26c19065bf6",
    "group": "46932b87-fe44-54fe-ae04-63e6ec5e3fa0",
    "text": "聖曰：",
    "type": "GENUINE_TEXTUAL_VARIANT",
    "confidence": 0.571,
    "location_id": "676a9a55-ba15-5a78-a626-22e5e87840c4"
   },
   {
    "id": "1708b4eb-0feb-55b3-95c4-2a76f94f08d2",
    "group": "d0c50942-aa7e-5de1-8792-85c302ee5f5c",
    "text": "異已。",
    "type": "GENUINE_TEXTUAL_VARIANT",
    "confidence": 0.571,
    "location_id": "5451dffb-67ef-5a4c-9ad4-a7b65210a786"
   },
   {
    "id": "db824bec-f84d-5664-b28e-4d02c491169a",
    "group": "e832b0ed-1bfa-5f95-af7f-997844ddac00",
    "text": "===蕭子玉偽稱都督===",
    "type": "GENUINE_TEXTUAL_VARIANT",
    "confidence": 0.571,
    "location_id": "e8f7c974-cdf6-52a0-ba8f-d81278c96de7"
   }
  ],
  "genealogy": {
   "status": "READY",
   "raw_source_count": 9,
   "independent_cluster_count": 2
  }
 },
 "claims_relevant": [
  {
   "claim_id": "e4b815a9-7300-5dc5-b632-333e4af9c0c1",
   "id": "e4b815a9-7300-5dc5-b632-333e4af9c0c1",
   "subject": null,
   "predicate": "亂",
   "epistemic_status": "ASSERTED",
   "confidence": 0.6,
   "text": "頃之杳然，至今故老猶謂陰兵亂也。",
   "object": {
    "value": null,
    "object_entities": [],
    "place": null,
    "time_expressions": [
     "頃之"
    ],
    "quote": "頃之杳然，至今故老猶謂陰兵亂也。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "01556cd1-9f28-5216-b8aa-cae1b91c8561",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b13 · chars 426-442",
   "evidence": {
    "evidence_id": "claim:e4b815a9-7300-5dc5-b632-333e4af9c0c1",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b13",
     "paragraph_id": "b13",
     "char_start": 426,
     "char_end": 442,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b13 · chars 426-442",
    "original_text": "頃之杳然，至今故老猶謂陰兵亂也。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.6
   }
  },
  {
   "claim_id": "73221596-906a-5e03-b5a2-1de8128c9f84",
   "id": "73221596-906a-5e03-b5a2-1de8128c9f84",
   "subject": "唐貞元",
   "predicate": "雪",
   "epistemic_status": "ASSERTED",
   "confidence": 0.6,
   "text": "四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。",
   "object": {
    "value": {
     "original_value": "四十四",
     "parsed_value": 44,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": "唐貞元二年京師",
    "time_expressions": [],
    "quote": "四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "866bb947-f7ee-5e5d-b322-0b0b2280ff45",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b13 · chars 445-474",
   "evidence": {
    "evidence_id": "claim:73221596-906a-5e03-b5a2-1de8128c9f84",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b13",
     "paragraph_id": "b13",
     "char_start": 445,
     "char_end": 474,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b13 · chars 445-474",
    "original_text": "四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.6
   }
  },
  {
   "claim_id": "fb48e742-8850-576a-acca-13d709e37a26",
   "id": "fb48e742-8850-576a-acca-13d709e37a26",
   "subject": "唐貞元",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。",
   "object": {
    "value": {
     "original_value": "三",
     "parsed_value": 3,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "866bb947-f7ee-5e5d-b322-0b0b2280ff45",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b13 · chars 445-474",
   "evidence": {
    "evidence_id": "claim:fb48e742-8850-576a-acca-13d709e37a26",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b13",
     "paragraph_id": "b13",
     "char_start": 445,
     "char_end": 474,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b13 · chars 445-474",
    "original_text": "四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "55d2cf25-71ff-545d-b7ec-ccae79e16077",
   "id": "55d2cf25-71ff-545d-b7ec-ccae79e16077",
   "subject": "唐貞元",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。",
   "object": {
    "value": {
     "original_value": "二",
     "parsed_value": 2,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "866bb947-f7ee-5e5d-b322-0b0b2280ff45",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b13 · chars 445-474",
   "evidence": {
    "evidence_id": "claim:55d2cf25-71ff-545d-b7ec-ccae79e16077",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b13",
     "paragraph_id": "b13",
     "char_start": 445,
     "char_end": 474,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b13 · chars 445-474",
    "original_text": "四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "da2383ff-5f51-5221-8d3d-0eab20a32369",
   "id": "da2383ff-5f51-5221-8d3d-0eab20a32369",
   "subject": "四月京師",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.45,
   "text": "四月京師大雷電雷火。",
   "object": {
    "value": {
     "original_value": "四",
     "parsed_value": 4,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": "四月京師",
    "time_expressions": [],
    "quote": "四月京師大雷電雷火。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "561b77eb-0b68-5f93-a436-8927ebf5424b",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b13 · chars 483-493",
   "evidence": {
    "evidence_id": "claim:da2383ff-5f51-5221-8d3d-0eab20a32369",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b13",
     "paragraph_id": "b13",
     "char_start": 483,
     "char_end": 493,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b13 · chars 483-493",
    "original_text": "四月京師大雷電雷火。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "bd4bc3a0-add1-5e04-8ad6-3f5a347b561c",
   "id": "bd4bc3a0-add1-5e04-8ad6-3f5a347b561c",
   "subject": "六月甲子夜京師",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.45,
   "text": "六月甲子夜京師異常風變，聲若轟雷，刮倒正陽門外牌坊。",
   "object": {
    "value": {
     "original_value": "六",
     "parsed_value": 6,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": "六月甲子夜京師",
    "time_expressions": [],
    "quote": "六月甲子夜京師異常風變，聲若轟雷，刮倒正陽門外牌坊。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "00ccb5c0-42f6-50c8-9718-dc07a4dd0bb5",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b13 · chars 500-526",
   "evidence": {
    "evidence_id": "claim:bd4bc3a0-add1-5e04-8ad6-3f5a347b561c",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b13",
     "paragraph_id": "b13",
     "char_start": 500,
     "char_end": 526,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b13 · chars 500-526",
    "original_text": "六月甲子夜京師異常風變，聲若轟雷，刮倒正陽門外牌坊。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "f17049f2-5cf8-5117-9c0f-fdf121df3ee6",
   "id": "f17049f2-5cf8-5117-9c0f-fdf121df3ee6",
   "subject": "李永芳",
   "predicate": "陷",
   "epistemic_status": "ASSERTED",
   "confidence": 0.6,
   "text": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
   "object": {
    "value": {
     "original_value": "萬",
     "parsed_value": 10000,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": null,
    "time_expressions": [
     "萬曆四十六年戊午四月十五日"
    ],
    "quote": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "68bb605c-7d14-56a9-97e3-82b7ce5a2939",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b19 · chars 894-925",
   "evidence": {
    "evidence_id": "claim:f17049f2-5cf8-5117-9c0f-fdf121df3ee6",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b19",
     "paragraph_id": "b19",
     "char_start": 894,
     "char_end": 925,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b19 · chars 894-925",
    "original_text": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.6
   }
  },
  {
   "claim_id": "892a18d4-672c-5b82-af8d-511fdc1fdbe0",
   "id": "892a18d4-672c-5b82-af8d-511fdc1fdbe0",
   "subject": "李永芳",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
   "object": {
    "value": {
     "original_value": "四十六",
     "parsed_value": 46,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "68bb605c-7d14-56a9-97e3-82b7ce5a2939",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b19 · chars 894-925",
   "evidence": {
    "evidence_id": "claim:892a18d4-672c-5b82-af8d-511fdc1fdbe0",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b19",
     "paragraph_id": "b19",
     "char_start": 894,
     "char_end": 925,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b19 · chars 894-925",
    "original_text": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "c8d9b34d-afbc-5359-b050-c6615f59cd9b",
   "id": "c8d9b34d-afbc-5359-b050-c6615f59cd9b",
   "subject": "李永芳",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
   "object": {
    "value": {
     "original_value": "四",
     "parsed_value": 4,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "68bb605c-7d14-56a9-97e3-82b7ce5a2939",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b19 · chars 894-925",
   "evidence": {
    "evidence_id": "claim:c8d9b34d-afbc-5359-b050-c6615f59cd9b",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b19",
     "paragraph_id": "b19",
     "char_start": 894,
     "char_end": 925,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b19 · chars 894-925",
    "original_text": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "755b6481-3897-5bcd-b3b1-d996af9593fe",
   "id": "755b6481-3897-5bcd-b3b1-d996af9593fe",
   "subject": "李永芳",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
   "object": {
    "value": {
     "original_value": "十五",
     "parsed_value": 15,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "68bb605c-7d14-56a9-97e3-82b7ce5a2939",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b19 · chars 894-925",
   "evidence": {
    "evidence_id": "claim:755b6481-3897-5bcd-b3b1-d996af9593fe",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b19",
     "paragraph_id": "b19",
     "char_start": 894,
     "char_end": 925,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b19 · chars 894-925",
    "original_text": "萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "8a9b67f4-627c-5324-9863-ebb565564b79",
   "id": "8a9b67f4-627c-5324-9863-ebb565564b79",
   "subject": "梁汝貴",
   "predicate": "攻",
   "epistemic_status": "ASSERTED",
   "confidence": 0.6,
   "text": "二十日，大兵暫退，誘我師前，以萬騎回繞夾攻，承允及副總兵顧廷相、遊擊梁汝貴死之，全軍覆沒，京師震動。",
   "object": {
    "value": {
     "original_value": "二十",
     "parsed_value": 20,
     "original_unit": null,
     "quantity_type": "MILITARY_STRENGTH",
     "in_flattering_context": false
    },
    "object_entities": [
     "總兵"
    ],
    "place": "京師",
    "time_expressions": [],
    "quote": "二十日，大兵暫退，誘我師前，以萬騎回繞夾攻，承允及副總兵顧廷相、遊擊梁汝貴死之，全軍覆沒，京師震動。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "ff8959fb-8613-559c-863a-6eb507a5f65d",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b21 · chars 963-1013",
   "evidence": {
    "evidence_id": "claim:8a9b67f4-627c-5324-9863-ebb565564b79",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b21",
     "paragraph_id": "b21",
     "char_start": 963,
     "char_end": 1013,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b21 · chars 963-1013",
    "original_text": "二十日，大兵暫退，誘我師前，以萬騎回繞夾攻，承允及副總兵顧廷相、遊擊梁汝貴死之，全軍覆沒，京師震動。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.6
   }
  },
  {
   "claim_id": "64aeabb7-6888-57b1-8b8e-3cb8e6eb60d8",
   "id": "64aeabb7-6888-57b1-8b8e-3cb8e6eb60d8",
   "subject": "梁汝貴",
   "predicate": "MILITARY_STRENGTH",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "二十日，大兵暫退，誘我師前，以萬騎回繞夾攻，承允及副總兵顧廷相、遊擊梁汝貴死之，全軍覆沒，京師震動。",
   "object": {
    "value": {
     "original_value": "萬",
     "parsed_value": 10000,
     "original_unit": null,
     "quantity_type": "MILITARY_STRENGTH",
     "in_flattering_context": false
    },
    "quote": "二十日，大兵暫退，誘我師前，以萬騎回繞夾攻，承允及副總兵顧廷相、遊擊梁汝貴死之，全軍覆沒，京師震動。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "ff8959fb-8613-559c-863a-6eb507a5f65d",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b21 · chars 963-1013",
   "evidence": {
    "evidence_id": "claim:64aeabb7-6888-57b1-8b8e-3cb8e6eb60d8",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b21",
     "paragraph_id": "b21",
     "char_start": 963,
     "char_end": 1013,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b21 · chars 963-1013",
    "original_text": "二十日，大兵暫退，誘我師前，以萬騎回繞夾攻，承允及副總兵顧廷相、遊擊梁汝貴死之，全軍覆沒，京師震動。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "2eb0078e-f594-5bb9-9525-4589aa29b010",
   "id": "2eb0078e-f594-5bb9-9525-4589aa29b010",
   "subject": "馬市",
   "predicate": "下",
   "epistemic_status": "REPORTED",
   "confidence": 0.6,
   "text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
   "object": {
    "value": {
     "original_value": "四",
     "parsed_value": 4,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": true
    },
    "object_entities": [
     "馬商",
     "馬五路",
     "李永芳"
    ],
    "place": "驅馬五路入城",
    "time_expressions": [],
    "quote": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "聞"
     ]
    }
   },
   "location_id": "83abea0b-f3bd-5391-9416-27c876550d74",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1051-1131",
   "evidence": {
    "evidence_id": "claim:2eb0078e-f594-5bb9-9525-4589aa29b010",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1051,
     "char_end": 1131,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1051-1131",
    "original_text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.6
   }
  },
  {
   "claim_id": "3d794b7d-0dd7-5867-add5-02fae89af439",
   "id": "3d794b7d-0dd7-5867-add5-02fae89af439",
   "subject": "馬市",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "REPORTED",
   "confidence": 0.5,
   "text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
   "object": {
    "value": {
     "original_value": "八",
     "parsed_value": 8,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": true
    },
    "quote": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "聞"
     ]
    }
   },
   "location_id": "83abea0b-f3bd-5391-9416-27c876550d74",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1051-1131",
   "evidence": {
    "evidence_id": "claim:3d794b7d-0dd7-5867-add5-02fae89af439",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1051,
     "char_end": 1131,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1051-1131",
    "original_text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "3c379b96-aba8-53d0-a329-fe7d1069c63c",
   "id": "3c379b96-aba8-53d0-a329-fe7d1069c63c",
   "subject": "馬市",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "REPORTED",
   "confidence": 0.5,
   "text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
   "object": {
    "value": {
     "original_value": "二十五",
     "parsed_value": 25,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": true
    },
    "quote": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "聞"
     ]
    }
   },
   "location_id": "83abea0b-f3bd-5391-9416-27c876550d74",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1051-1131",
   "evidence": {
    "evidence_id": "claim:3c379b96-aba8-53d0-a329-fe7d1069c63c",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1051,
     "char_end": 1131,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1051-1131",
    "original_text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "947c8aea-9b62-5f91-9b6d-27240db46e2f",
   "id": "947c8aea-9b62-5f91-9b6d-27240db46e2f",
   "subject": "馬市",
   "predicate": "POPULATION",
   "epistemic_status": "REPORTED",
   "confidence": 0.5,
   "text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
   "object": {
    "value": {
     "original_value": "五十人",
     "parsed_value": 50,
     "original_unit": "人",
     "quantity_type": "POPULATION",
     "in_flattering_context": true
    },
    "quote": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "聞"
     ]
    }
   },
   "location_id": "83abea0b-f3bd-5391-9416-27c876550d74",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1051-1131",
   "evidence": {
    "evidence_id": "claim:947c8aea-9b62-5f91-9b6d-27240db46e2f",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1051,
     "char_end": 1131,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1051-1131",
    "original_text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "f1bb3cce-ae5e-5f71-a435-7627310759b1",
   "id": "f1bb3cce-ae5e-5f71-a435-7627310759b1",
   "subject": "馬市",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "REPORTED",
   "confidence": 0.5,
   "text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
   "object": {
    "value": {
     "original_value": "五",
     "parsed_value": 5,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": true
    },
    "quote": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "聞"
     ]
    }
   },
   "location_id": "83abea0b-f3bd-5391-9416-27c876550d74",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1051-1131",
   "evidence": {
    "evidence_id": "claim:f1bb3cce-ae5e-5f71-a435-7627310759b1",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1051,
     "char_end": 1131,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1051-1131",
    "original_text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "0fab81a8-b046-58b1-b7e6-f2890ef97a7e",
   "id": "0fab81a8-b046-58b1-b7e6-f2890ef97a7e",
   "subject": "馬市",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "REPORTED",
   "confidence": 0.5,
   "text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
   "object": {
    "value": {
     "original_value": "五千",
     "parsed_value": 5000,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": true
    },
    "quote": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "聞"
     ]
    }
   },
   "location_id": "83abea0b-f3bd-5391-9416-27c876550d74",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1051-1131",
   "evidence": {
    "evidence_id": "claim:0fab81a8-b046-58b1-b7e6-f2890ef97a7e",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1051,
     "char_end": 1131,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1051-1131",
    "original_text": "今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "aa7e0ea7-be3f-564a-8229-8669593c930b",
   "id": "aa7e0ea7-be3f-564a-8229-8669593c930b",
   "subject": "馬商前",
   "predicate": "MILITARY_STRENGTH",
   "epistemic_status": "ASSERTED",
   "confidence": 0.45,
   "text": "主從其計，即命總兵麻承塔於十四日為馬商前行，四王統眾夜至撫順，吹笳為號。",
   "object": {
    "value": {
     "original_value": "十四",
     "parsed_value": 14,
     "original_unit": null,
     "quantity_type": "MILITARY_STRENGTH",
     "in_flattering_context": false
    },
    "object_entities": [
     "王統眾",
     "總兵"
    ],
    "place": null,
    "time_expressions": [],
    "quote": "主從其計，即命總兵麻承塔於十四日為馬商前行，四王統眾夜至撫順，吹笳為號。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "8a5bb940-874a-5312-aa58-c819e68dff19",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1131-1167",
   "evidence": {
    "evidence_id": "claim:aa7e0ea7-be3f-564a-8229-8669593c930b",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1131,
     "char_end": 1167,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1131-1167",
    "original_text": "主從其計，即命總兵麻承塔於十四日為馬商前行，四王統眾夜至撫順，吹笳為號。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "69740691-5902-56ef-a64f-cd826eac32b1",
   "id": "69740691-5902-56ef-a64f-cd826eac32b1",
   "subject": "馬商前",
   "predicate": "MILITARY_STRENGTH",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "主從其計，即命總兵麻承塔於十四日為馬商前行，四王統眾夜至撫順，吹笳為號。",
   "object": {
    "value": {
     "original_value": "四",
     "parsed_value": 4,
     "original_unit": null,
     "quantity_type": "MILITARY_STRENGTH",
     "in_flattering_context": false
    },
    "quote": "主從其計，即命總兵麻承塔於十四日為馬商前行，四王統眾夜至撫順，吹笳為號。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "8a5bb940-874a-5312-aa58-c819e68dff19",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1131-1167",
   "evidence": {
    "evidence_id": "claim:69740691-5902-56ef-a64f-cd826eac32b1",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1131,
     "char_end": 1167,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1131-1167",
    "original_text": "主從其計，即命總兵麻承塔於十四日為馬商前行，四王統眾夜至撫順，吹笳為號。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "edae26d3-23e4-52a2-b7b3-67669f595a64",
   "id": "edae26d3-23e4-52a2-b7b3-67669f595a64",
   "subject": "李永芳",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "REPORTED",
   "confidence": 0.45,
   "text": "大清主又與諸王引精兵五千接應，十四夜半李永芳忽聞笳聲大驚，又闔城聲沸，火焰燭天。",
   "object": {
    "value": {
     "original_value": "五千",
     "parsed_value": 5000,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": true
    },
    "object_entities": [
     "王引精"
    ],
    "place": "闔城",
    "time_expressions": [],
    "quote": "大清主又與諸王引精兵五千接應，十四夜半李永芳忽聞笳聲大驚，又闔城聲沸，火焰燭天。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "聞"
     ]
    }
   },
   "location_id": "51d2476e-15d2-5998-8c67-e2f5b1b4dd09",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1167-1207",
   "evidence": {
    "evidence_id": "claim:edae26d3-23e4-52a2-b7b3-67669f595a64",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1167,
     "char_end": 1207,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1167-1207",
    "original_text": "大清主又與諸王引精兵五千接應，十四夜半李永芳忽聞笳聲大驚，又闔城聲沸，火焰燭天。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "77da8c06-f846-5228-8ea6-5c4f2c65665d",
   "id": "77da8c06-f846-5228-8ea6-5c4f2c65665d",
   "subject": "李永芳",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "REPORTED",
   "confidence": 0.5,
   "text": "大清主又與諸王引精兵五千接應，十四夜半李永芳忽聞笳聲大驚，又闔城聲沸，火焰燭天。",
   "object": {
    "value": {
     "original_value": "十四",
     "parsed_value": 14,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": true
    },
    "quote": "大清主又與諸王引精兵五千接應，十四夜半李永芳忽聞笳聲大驚，又闔城聲沸，火焰燭天。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "聞"
     ]
    }
   },
   "location_id": "51d2476e-15d2-5998-8c67-e2f5b1b4dd09",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1167-1207",
   "evidence": {
    "evidence_id": "claim:77da8c06-f846-5228-8ea6-5c4f2c65665d",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1167,
     "char_end": 1207,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1167-1207",
    "original_text": "大清主又與諸王引精兵五千接應，十四夜半李永芳忽聞笳聲大驚，又闔城聲沸，火焰燭天。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "83d3d9f0-eeaa-542a-9a76-add1f130530d",
   "id": "83d3d9f0-eeaa-542a-9a76-add1f130530d",
   "subject": "王為副",
   "predicate": "入",
   "epistemic_status": "ASSERTED",
   "confidence": 0.6,
   "text": "報大兵已入城矣，遂降於四王為副總兵，即剃髮緋衣。",
   "object": {
    "value": {
     "original_value": "四",
     "parsed_value": 4,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [
     "總兵"
    ],
    "place": "報大兵已入城",
    "time_expressions": [],
    "quote": "報大兵已入城矣，遂降於四王為副總兵，即剃髮緋衣。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "2a07c7b8-d2cb-5cb9-ae63-4f9edafc4aea",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b23 · chars 1207-1231",
   "evidence": {
    "evidence_id": "claim:83d3d9f0-eeaa-542a-9a76-add1f130530d",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b23",
     "paragraph_id": "b23",
     "char_start": 1207,
     "char_end": 1231,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b23 · chars 1207-1231",
    "original_text": "報大兵已入城矣，遂降於四王為副總兵，即剃髮緋衣。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.6
   }
  },
  {
   "claim_id": "4bef58c2-b2b1-5985-ac63-7f0a47362e57",
   "id": "4bef58c2-b2b1-5985-ac63-7f0a47362e57",
   "subject": "夏月喜",
   "predicate": "克",
   "epistemic_status": "ASSERTED",
   "confidence": 0.6,
   "text": "五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。",
   "object": {
    "value": {
     "original_value": "五",
     "parsed_value": 5,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": "白家沖三堡",
    "time_expressions": [],
    "quote": "五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "8e592508-f86a-5b02-a0f6-f0613337d2e4",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b26 · chars 1269-1329",
   "evidence": {
    "evidence_id": "claim:4bef58c2-b2b1-5985-ac63-7f0a47362e57",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b26",
     "paragraph_id": "b26",
     "char_start": 1269,
     "char_end": 1329,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b26 · chars 1269-1329",
    "original_text": "五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.6
   }
  },
  {
   "claim_id": "9d0e17a1-a94c-5332-b056-b4e9d4d90ab4",
   "id": "9d0e17a1-a94c-5332-b056-b4e9d4d90ab4",
   "subject": "夏月喜",
   "predicate": "MILITARY_STRENGTH",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。",
   "object": {
    "value": {
     "original_value": "十九",
     "parsed_value": 19,
     "original_unit": null,
     "quantity_type": "MILITARY_STRENGTH",
     "in_flattering_context": false
    },
    "quote": "五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "8e592508-f86a-5b02-a0f6-f0613337d2e4",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b26 · chars 1269-1329",
   "evidence": {
    "evidence_id": "claim:9d0e17a1-a94c-5332-b056-b4e9d4d90ab4",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b26",
     "paragraph_id": "b26",
     "char_start": 1269,
     "char_end": 1329,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b26 · chars 1269-1329",
    "original_text": "五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "be0156c7-9fd3-5dac-8879-1af08ae880ec",
   "id": "be0156c7-9fd3-5dac-8879-1af08ae880ec",
   "subject": "夏月喜",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。",
   "object": {
    "value": {
     "original_value": "三",
     "parsed_value": 3,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "8e592508-f86a-5b02-a0f6-f0613337d2e4",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b26 · chars 1269-1329",
   "evidence": {
    "evidence_id": "claim:be0156c7-9fd3-5dac-8879-1af08ae880ec",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b26",
     "paragraph_id": "b26",
     "char_start": 1269,
     "char_end": 1329,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b26 · chars 1269-1329",
    "original_text": "五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  }
 ],
 "claims_any": [
  {
   "claim_id": "f7395bc9-91cc-5f39-95f2-8d2b91bd05cd",
   "id": "f7395bc9-91cc-5f39-95f2-8d2b91bd05cd",
   "subject": null,
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.45,
   "text": "|section=卷一",
   "object": {
    "value": {
     "original_value": "一",
     "parsed_value": 1,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": null,
    "time_expressions": [],
    "quote": "|section=卷一",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "395418fc-fdbd-5cc6-92a6-5b87ff3a5ee7",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b2 · chars 44-55",
   "evidence": {
    "evidence_id": "claim:f7395bc9-91cc-5f39-95f2-8d2b91bd05cd",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b2",
     "paragraph_id": "b2",
     "char_start": 44,
     "char_end": 55,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b2 · chars 44-55",
    "original_text": "|section=卷一",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "5a641b4a-cfbe-59ed-beb4-7326fd7adba6",
   "id": "5a641b4a-cfbe-59ed-beb4-7326fd7adba6",
   "subject": null,
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.45,
   "text": "|author = 計六奇",
   "object": {
    "value": {
     "original_value": "六",
     "parsed_value": 6,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": null,
    "time_expressions": [],
    "quote": "|author = 計六奇",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "de19413a-968a-5fc8-8422-993e5e8a3851",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b3 · chars 56-69",
   "evidence": {
    "evidence_id": "claim:5a641b4a-cfbe-59ed-beb4-7326fd7adba6",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b3",
     "paragraph_id": "b3",
     "char_start": 56,
     "char_end": 69,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b3 · chars 56-69",
    "original_text": "|author = 計六奇",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "b86bf536-d69e-5d43-9576-323b58a3fe2f",
   "id": "b86bf536-d69e-5d43-9576-323b58a3fe2f",
   "subject": null,
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.45,
   "text": "|next=[[../卷02|卷二]]",
   "object": {
    "value": {
     "original_value": "二",
     "parsed_value": 2,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": null,
    "time_expressions": [],
    "quote": "|next=[[../卷02|卷二]]",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "558906af-a36c-5179-8d57-1816d5e77282",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b5 · chars 81-100",
   "evidence": {
    "evidence_id": "claim:b86bf536-d69e-5d43-9576-323b58a3fe2f",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b5",
     "paragraph_id": "b5",
     "char_start": 81,
     "char_end": 100,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b5 · chars 81-100",
    "original_text": "|next=[[../卷02|卷二]]",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "fa04f636-47ae-5781-8fd8-3e383bfb8c4c",
   "id": "fa04f636-47ae-5781-8fd8-3e383bfb8c4c",
   "subject": "黃衣稱",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "REPORTED",
   "confidence": 0.45,
   "text": "萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。",
   "object": {
    "value": {
     "original_value": "萬",
     "parsed_value": 10000,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": null,
    "time_expressions": [
     "萬曆四十四年丙辰"
    ],
    "quote": "萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "稱"
     ]
    }
   },
   "location_id": "4bdf4cf5-1ba8-599b-bef9-13eb6cceabb3",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b9 · chars 136-170",
   "evidence": {
    "evidence_id": "claim:fa04f636-47ae-5781-8fd8-3e383bfb8c4c",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b9",
     "paragraph_id": "b9",
     "char_start": 136,
     "char_end": 170,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b9 · chars 136-170",
    "original_text": "萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "8fb8b055-2de9-5906-9baf-d48ea2ef3f4e",
   "id": "8fb8b055-2de9-5906-9baf-d48ea2ef3f4e",
   "subject": "黃衣稱",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "REPORTED",
   "confidence": 0.5,
   "text": "萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。",
   "object": {
    "value": {
     "original_value": "四十四",
     "parsed_value": 44,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "segment attributes the statement to another source",
     "status_markers": [
      "稱"
     ]
    }
   },
   "location_id": "4bdf4cf5-1ba8-599b-bef9-13eb6cceabb3",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b9 · chars 136-170",
   "evidence": {
    "evidence_id": "claim:8fb8b055-2de9-5906-9baf-d48ea2ef3f4e",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b9",
     "paragraph_id": "b9",
     "char_start": 136,
     "char_end": 170,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b9 · chars 136-170",
    "original_text": "萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "718e25e9-d4d0-59d7-97f0-bacd108e033c",
   "id": "718e25e9-d4d0-59d7-97f0-bacd108e033c",
   "subject": null,
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.45,
   "text": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
   "object": {
    "value": {
     "original_value": "十一",
     "parsed_value": 11,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": null,
    "time_expressions": [
     "天啟六年丙寅八月初十日止"
    ],
    "quote": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "8bc04f99-9bbb-5a1d-9769-aa6beebe1b9a",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b9 · chars 183-206",
   "evidence": {
    "evidence_id": "claim:718e25e9-d4d0-59d7-97f0-bacd108e033c",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b9",
     "paragraph_id": "b9",
     "char_start": 183,
     "char_end": 206,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b9 · chars 183-206",
    "original_text": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "a73b337f-e1c0-51e9-ae82-302c47380f23",
   "id": "a73b337f-e1c0-51e9-ae82-302c47380f23",
   "subject": null,
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
   "object": {
    "value": {
     "original_value": "六",
     "parsed_value": 6,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "8bc04f99-9bbb-5a1d-9769-aa6beebe1b9a",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b9 · chars 183-206",
   "evidence": {
    "evidence_id": "claim:a73b337f-e1c0-51e9-ae82-302c47380f23",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b9",
     "paragraph_id": "b9",
     "char_start": 183,
     "char_end": 206,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b9 · chars 183-206",
    "original_text": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "e31e0577-8af4-5c21-8f7b-1f5f6f874551",
   "id": "e31e0577-8af4-5c21-8f7b-1f5f6f874551",
   "subject": null,
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
   "object": {
    "value": {
     "original_value": "八",
     "parsed_value": 8,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "8bc04f99-9bbb-5a1d-9769-aa6beebe1b9a",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b9 · chars 183-206",
   "evidence": {
    "evidence_id": "claim:e31e0577-8af4-5c21-8f7b-1f5f6f874551",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b9",
     "paragraph_id": "b9",
     "char_start": 183,
     "char_end": 206,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b9 · chars 183-206",
    "original_text": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "4a2345cb-9212-50c8-b714-59fa99615f81",
   "id": "4a2345cb-9212-50c8-b714-59fa99615f81",
   "subject": null,
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
   "object": {
    "value": {
     "original_value": "十",
     "parsed_value": 10,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "8bc04f99-9bbb-5a1d-9769-aa6beebe1b9a",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b9 · chars 183-206",
   "evidence": {
    "evidence_id": "claim:4a2345cb-9212-50c8-b714-59fa99615f81",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b9",
     "paragraph_id": "b9",
     "char_start": 183,
     "char_end": 206,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b9 · chars 183-206",
    "original_text": "太祖登極凡十一年，至天啟六年丙寅八月初十日止。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "373f7bf8-b9db-5751-a437-498db67905f6",
   "id": "373f7bf8-b9db-5751-a437-498db67905f6",
   "subject": "夏四日",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.45,
   "text": "康熙三年孟夏四日，先君子曰：",
   "object": {
    "value": {
     "original_value": "三",
     "parsed_value": 3,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": null,
    "time_expressions": [],
    "quote": "康熙三年孟夏四日，先君子曰：",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "e01da692-ecfc-57a1-b75e-e03e3b51ee99",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b11 · chars 211-225",
   "evidence": {
    "evidence_id": "claim:373f7bf8-b9db-5751-a437-498db67905f6",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b11",
     "paragraph_id": "b11",
     "char_start": 211,
     "char_end": 225,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b11 · chars 211-225",
    "original_text": "康熙三年孟夏四日，先君子曰：",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "768d61fa-d168-51e0-bffb-688b4356e4f4",
   "id": "768d61fa-d168-51e0-bffb-688b4356e4f4",
   "subject": "夏四日",
   "predicate": "UNCLASSIFIED",
   "epistemic_status": "ASSERTED",
   "confidence": 0.5,
   "text": "康熙三年孟夏四日，先君子曰：",
   "object": {
    "value": {
     "original_value": "四",
     "parsed_value": 4,
     "original_unit": null,
     "quantity_type": "UNCLASSIFIED",
     "in_flattering_context": false
    },
    "quote": "康熙三年孟夏四日，先君子曰：",
    "_extraction": {
     "rule": "additional_quantity_triple",
     "confidence": 0.5,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "e01da692-ecfc-57a1-b75e-e03e3b51ee99",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b11 · chars 211-225",
   "evidence": {
    "evidence_id": "claim:768d61fa-d168-51e0-bffb-688b4356e4f4",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b11",
     "paragraph_id": "b11",
     "char_start": 211,
     "char_end": 225,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b11 · chars 211-225",
    "original_text": "康熙三年孟夏四日，先君子曰：",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.5
   }
  },
  {
   "claim_id": "de01da69-07d7-56f5-978d-b7df34321af9",
   "id": "de01da69-07d7-56f5-978d-b7df34321af9",
   "subject": "張真人",
   "predicate": "POPULATION",
   "epistemic_status": "ASSERTED",
   "confidence": 0.45,
   "text": "江右張真人北都建醮，伏壇久之，見天上諸神俱不在，惟關聖一人守天門而已。",
   "object": {
    "value": {
     "original_value": "一人",
     "parsed_value": 1,
     "original_unit": "人",
     "quantity_type": "POPULATION",
     "in_flattering_context": false
    },
    "object_entities": [],
    "place": "惟關",
    "time_expressions": [],
    "quote": "江右張真人北都建醮，伏壇久之，見天上諸神俱不在，惟關聖一人守天門而已。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.45,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "577eb8ce-4b76-5ff4-a050-73b3a9d42724",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b11 · chars 235-270",
   "evidence": {
    "evidence_id": "claim:de01da69-07d7-56f5-978d-b7df34321af9",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b11",
     "paragraph_id": "b11",
     "char_start": 235,
     "char_end": 270,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b11 · chars 235-270",
    "original_text": "江右張真人北都建醮，伏壇久之，見天上諸神俱不在，惟關聖一人守天門而已。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.45
   }
  },
  {
   "claim_id": "6f63cf5e-c4b7-5a25-8ddd-3ad7422983f2",
   "id": "6f63cf5e-c4b7-5a25-8ddd-3ad7422983f2",
   "subject": null,
   "predicate": "下",
   "epistemic_status": "ASSERTED",
   "confidence": 0.6,
   "text": "今新天子出世，諸神下界擁護矣。",
   "object": {
    "value": null,
    "object_entities": [],
    "place": null,
    "time_expressions": [],
    "quote": "今新天子出世，諸神下界擁護矣。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "0284e31d-f032-5755-bf17-6439e1ccc1ad",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b11 · chars 281-296",
   "evidence": {
    "evidence_id": "claim:6f63cf5e-c4b7-5a25-8ddd-3ad7422983f2",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b11",
     "paragraph_id": "b11",
     "char_start": 281,
     "char_end": 296,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b11 · chars 281-296",
    "original_text": "今新天子出世，諸神下界擁護矣。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.6
   }
  },
  {
   "claim_id": "ce897cc6-9a13-5c1c-ac3d-bd73fb5bf5c1",
   "id": "ce897cc6-9a13-5c1c-ac3d-bd73fb5bf5c1",
   "subject": null,
   "predicate": "下",
   "epistemic_status": "ASSERTED",
   "confidence": 0.6,
   "text": "時神宗季年，天下猶晏如不信其說。",
   "object": {
    "value": null,
    "object_entities": [],
    "place": null,
    "time_expressions": [],
    "quote": "時神宗季年，天下猶晏如不信其說。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "location_id": "042b3829-5934-58d1-83fe-624119dde735",
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "source_title": "Ming Ji Bei Lue juan 1",
   "locator_label": "b11 · chars 319-335",
   "evidence": {
    "evidence_id": "claim:ce897cc6-9a13-5c1c-ac3d-bd73fb5bf5c1",
    "source_id": "d00092fe-3275-472e-a6be-c038905ec7b0",
    "source_title": "Ming Ji Bei Lue juan 1",
    "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
    "edition": null,
    "locator": {
     "source_version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
     "page": null,
     "block_id": "b11",
     "paragraph_id": "b11",
     "char_start": 319,
     "char_end": 335,
     "sheet": null,
     "row": null,
     "column": null,
     "cell": null
    },
    "locator_label": "b11 · chars 319-335",
    "original_text": "時神宗季年，天下猶晏如不信其說。",
    "original_language": "lzh",
    "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
    "relation": "QUOTED",
    "independence_cluster": "—",
    "confidence": 0.6
   }
  }
 ],
 "claim_detail": {
  "banner": "这是「某来源的主张」，不是自动认定的历史事实 / this is what a source claims, not an established fact",
  "claim": {
   "id": "e4b815a9-7300-5dc5-b632-333e4af9c0c1",
   "subject": null,
   "predicate": "亂",
   "object": {
    "value": null,
    "object_entities": [],
    "place": null,
    "time_expressions": [
     "頃之"
    ],
    "quote": "頃之杳然，至今故老猶謂陰兵亂也。",
    "_extraction": {
     "rule": "sentence_triple_pattern",
     "confidence": 0.6,
     "status_rationale": "declarative statement, no hedge detected",
     "status_markers": []
    }
   },
   "epistemic_status": "ASSERTED",
   "confidence": 0.6,
   "extraction_run_id": "9c743cae-1abd-47d5-92e4-99f44dec94ec"
  },
  "source": {
   "exact": "某来源声称某件事",
   "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e",
   "sha256": "6d7f7f51bdfc07a442b42661f26b9c58749dd6377f0510c9af9d214515eedc1f",
   "filename": "明季北略_卷01.txt",
   "privacy_class": "LOCAL_PREFERRED"
  },
  "location": {
   "id": "01556cd1-9f28-5216-b8aa-cae1b91c8561",
   "page": null,
   "block_id": "b13",
   "char_start": 426,
   "char_end": 442,
   "quote": "頃之杳然，至今故老猶謂陰兵亂也。"
  },
  "layer_provenance": {
   "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
   "chain": [
    {
     "layer_id": "2ac2981e-f1b4-5277-a7bc-7616e4cb73c5",
     "layer_type": "TRANSCRIPTION",
     "language": "lzh",
     "script": "Han",
     "parent_layer_id": null,
     "source_location_id": "391aabb9-3b25-5603-90a7-04af1bf7eae1",
     "generated_by": "NATIVE_TEXT",
     "model_version": null,
     "confidence": null,
     "content": "{{Textquality|50%}}{{header2\n|title=[[../]]\n|section=卷一\n|author = 計六奇\n|previous=\n|next=[[../卷02|卷二]]\n|notes=}}<onlyinclude>\n===清朝建元===\n\n萬曆四十四年丙辰，大清朝建元天命，指中國為南朝，黃衣稱朕，是為太祖。然是時猶稱後金，後改大清。太祖登極凡十一年，至天啟六年丙寅八月初十日止。\n\n附記：康熙三年孟夏四日，先君子曰：予壯年時有華道士云：江右張真人北都建醮，伏壇久之，見天上諸神俱不在，惟關聖一人守天門而已。真人問諸神安在？聖曰：今新天子出世，諸神下界擁護矣。真人曰：聖何不往？聖曰：我受明朝厚恩，故不去。時神宗季年，天下猶晏如不信其說。至是始驗。\n\n是時災異略載於紀異中，而猶有一二可誌者。猶憶萬曆四十二年甲寅。三月二十六日午時，訛傳倭至，城野狂奔，浙直皆同。時無錫老稚以爭入城，而蹂躪死者甚眾。四野見有赤身披髮奔者。頃之杳然，至今故老猶謂陰兵亂也。異已。四十四年正月初三，南京天雨紅雪，與唐貞元二年京師雨赤雪同。貞元，德宗年號也。四月京師大雷電雷火。五月江西大水。六月甲子夜京師異常風變，聲若轟雷，刮倒正陽門外牌坊。天之示警為何如牟！而上於萬幾概置不理，宰相方從哲，徒以循默茍容而已。\n\n===蕭子玉偽稱都督===\n萬曆四十五年丁巳，遼撫使遼陽材官蕭子玉偽稱都督，銜命使遼東。子玉盛其儀從臨境，彼不郊迎。子玉大怒，詬之曰：天使儼臨而大都督不出，是辱皇朝也；將歸問罪。大清主聞之，歡然屬橐鞬迎道左，供具甚豐腆。子玉大喜，相與盡歡。徐致詰不貢市之命。從容對曰：本部之蜜，猶天朝之五穀。五穀有不登之年，皇朝將誰是詰耶？本部五穀來花疏蜂死，是以不供。俟春枝花滿，釀熟花衙，當復貢市如初。此瑣耳，何煩聖慮？厚贈子玉，並轡而出。至別處，從馬上拍子玉肩笑曰：汝是遼陽無籍蕭子玉也，安得假稱都督臨我郊境？我非不能殺汝，奏之聖明，顧不忍貽天朝以辱耳。為我致意撫臺，後毋再作許事。子玉狼狽西奔。撫臺聞之，閉門累日{{*|（按遼撫疑即李維翰）}}。\n\n===撫順城陷===\n萬曆四十六年戊午四月十五日，大清以勁兵突執遊擊李永芳，城遂陷。因以漢字傳檄清河，言有七事銜恨。大略以護北關等為辭。總兵張承允移師應援。\n\n二十日，大兵暫退，誘我師前，以萬騎回繞夾攻，承允及副總兵顧廷相、遊擊梁汝貴死之，全軍覆沒，京師震動。\n\n大清主年六十誕辰，八子稱觴，議欲入邊。四王曰：撫順是我出入處，必先取之。今四月八日，聞李永芳大開馬市，至二十五日止，邊備必疏，宜先令五十人佯作馬商，驅馬五路入城為市，嗣即率兵五千，夜行至城下，舉炮內外夾擊，撫順可得，他處不戰自下矣。主從其計，即命總兵麻承塔於十四日為馬商前行，四王統眾夜至撫順，吹笳為號。大清主又與諸王引精兵五千接應，十四夜半李永芳忽聞笳聲大驚，又闔城聲沸，火焰燭天。報大兵已入城矣，遂降於四王為副總兵，即剃髮緋衣。\n\n===清河城陷===\n閏四月大清主歸漢人張儒紳等賷文請和，自稱建州國汗。五月十九日，統眾克撫安、三坌、白家沖三堡，偵報兵至如風雨，建州馬，夏月喜淡河旁柳葉，兼與時會，合眾近十萬，北關惴惴不免。朝鮮已諧秦晉，李永芳亦降東締姻。七月，大兵從鴉鶻關入。二十二日晨，圍清河，參將鄒儲賢拒守援遼。遊擊張旆請戰不從。大兵冒板挖墻，自寅至未，墮東北角，積屍上城。旆戰死，儲賢遙見李永芳招脅，大罵赴敵，亦死之。而城中擁兵六千四百餘，唯束手待斃。自三坌至孤山，並遭焚毀，唯參將賀世賢於叆陽邊外，縱擊得首級百五十四。\n\n聞大清主破清河，先一日，二子與張總戒夜飲極洽，酒酣，二子忽叩張云：屢勸家君止戈，而壯心不已，假令終違苦口，元戎何策禦之？張總戒時已醉，盛稱中國威德，兼揚己長，二子微笑而別，驅貂參車數十乘入城，貂參窮而軍容見，因入據城門，延入諸騎。故清河之破，視撫順尤速。自後破廣寧、遼陽，總之先潰在中國，又遇大兵之善戰善攻，故立破耳。\n\n七月，賜總兵張承允謚，加祭三壇，予立祠，名旌忠。\n\n===劉、杜二將軍敗績===\n萬曆四十七年己未仲春二十有二日，楊經略鎬用古行師，不刻日編陣，一軍出西方，一軍出西北，一軍與北關會搗之，一軍將海師，合高麗攻其東，西師大帥杜總戎松，而劉總戎綎將西北軍，李如柏、馬林等為後援，師號十二萬，不滿十萬人。杜將軍為西陲名將，勇且廉。戊午師出潞河，潞河人聚觀之，揮汗濕郵亭，將軍裸形示與人曰：杜松不識字武夫，惟不學讀書人貪財害人耳。眾見其刀箭癃如疹痘兒十朝時，間有紅處，乃良肉也。相與揮涕，咨嗟而去。劉將軍少年立功黔中，曾見其列駿馬五十餘，跳躍其間，來往輕於舞蝶，當征關酋時，於大營斬三大牯，頭隨刀落，刀三提而已。征東後平播酋，功最上，議者擬匹寧遠功，會獻俘所上，惟象床三十六，他物率不稱。上心疑經略以下有私，遂停賞格。最後官都督，著成績，掛簡東歸。時赴司道宴酒半，將家丁五百習藝戰場，家居日費私財五十金，義死土，蓋一日不忘報國者。時大兵精銳三萬人應杜，而使別將將弱兵萬餘禦劉，杜先戰期三日抵渾河，渾河險窮處，從坦地橫絕其中，以分東西者也。日已昃矣，諸將請安壘休息，明晨東渡。杜將軍怒曰：義旗東指，孰抗顏行，乘勝而前，何期之有！遣人視河，河水不遮馬腹，而河中浮小舟數十，將軍大喜，謂天人俱助，且恥乘舟，將裸形策馬。諸裨請授甲，將軍大笑罵曰：入陣披堅，豈壯夫事，老夫束發從軍，不知甲重幾許。今日汝曹，乃以此相苦耶！不顧躍流而渡，諸軍競進。渡十之七，大兵使人決上流，師沖如雨，沒於河者幾千人，渡河將士反顧生寒，陣甫合而暮，黑霧障天，大兵萬炬忽明，火光下斫暗中人，杜師不及張弓露刃，而將士成泥矣。大兵於火光中識杜總戎，爭射之，臠其肉立盡，並獲杜號矢。號矢者，軍中稱令箭，乃經略授之總戎，以驅策偏裨者。先是，劉總戎從西北渡破二寨，斬三千餘人，大兵既破杜師，乃復將其精銳北應劉將軍，使浙降人之點者，詐為杜將軍材官，持號矢晨馳至劉將軍營告急。曰杜師邀將軍威靈，幸抵敵城，深入敵疆，虞攻之不繼，敬遣材官某請將軍會師夾攻。劉遲回良久。曰予與爾總戎雁行，安得傳矢，是裨我也。偽官曰：矢雖以令偏裨，而令偏裨實不俟矢。此矢之發為事急取信計耳。劉不反思。咤曰：出師時相約傳炮為號，今師抵城下，何不聞炮聲？官隨應日：敵地無烽火，晨始列騎代斥堠，此去敵城五十里，馳三里傳一炮，不若一騎之驅較速。劉方首肯，而偽官已叩首馳出交和矣。還報我師曰：劉將軍俟炮乃行，於是師中下令傳炮，而炮未傳前，劉心已動，恐杜將軍獨有其功。令諸將拔營而東，老弱各人持鹿角，繞營如城，遇敵則置鹿角於地，轉睫成營，敵騎不能沖突，兵得以暇，列置火具，敵前隊斃於火攻，則不能進，我乘間出勁騎格鬥，肆出肆入，疲則還營少休，而令息者賈勇。且劉之火器妙絕諸軍，生平所恃以無衡者此也。始聞炮聲，猶敦陣而行，行未二十里，炮聲益喧，心搖搖惟恐足之不前，設杜先入城，則宿名頓墮，乃下令棄鹿角而趨，行里許而伏兵四起，劉旅不復整矣。長技不及一施，眾遂殲焉。\n\n按劉綎攻倭酋，在萬曆二十六年戊戌十一月十七日五鼓也。時在朝鮮地。又二十八年庚子二月十五，劉綎破播州楊應龍兵於綦江三峒，三月二十九日人婁山關，萬峰插天，中通一線，師從間道攀藤魚貫入，至六月初七遂破大城，應龍縊。\n\n予聞大兵獲浙之降人，一兄一弟，將斬其兄，其弟請釋曰：汝能紿將軍來，則釋其兄。其弟以救兄心急，從之。大兵遂留兄為質，而遣其弟往焉。先君子嘗云：無錫秦燈，力舉千筋，聞滁州武狀元陳錫多力，往與之角，將柏木八仙臺列十六簋，果盒悉具，設酒二爵，秦燈隻手握案足，能舉而不能行。陳錫則能行。力較大矣。然僅數步而止耳。惟劉綎繞庭三匝，而爵簋如故，其力更有獨絕者。\n\n去吾鄉六里悟空有寺，寺有老僧，自言少年時嘗為劉綎小卒，劉善舞刀，故世號劉大刀，每戰還營以力竭，即仰臥營中，血集甲手，握刀不解，為血所凝，漬於湯中，久之乃解。此僧親侍，故見之。\n\n通紀云：戊午撫順清河相繼陷，上特起廢將李如柏總遼鎮兵，及征廢將杜松屯山海關，劉綎、柴國柱等赴京調度。時楊鎬以遼舊撫推兵部侍郎，命往經略，賜劍一。九月東方有白氣長竟天，其占為彗及蚩尤旗象主兵。而星隕、地震報相踵，海州遙見白虹貫日。如日並出者三，白氣直罩城上。己未二月十一日，楊鎬誓師遼陽，凡分四路，馬林率遊擊麻巖丁碧等，從靖安堡出邊趨開鐵，及都司竇永澄督北關之眾攻其北。杜松率都司劉遇節等從撫順關出邊趨沈陽攻其西。沈陽路最沖，以保定總兵王宣、原任總兵趙夢麟並隸戲下，李如柏率參將賀世賢、李懷忠等從鴉鶻關出邊趨清河攻其南。劉綎率都司祖天定等從撫馬佃出邊趨寬奠。及都司喬一琦督朝鮮之眾攻其東。期二十一日先後出師。會十八日夜司天占火星逆行。二十日京師風霾晝晦黃塵四塞，有頃赤光射人如血。其占四彜來侵。上諭東征將士備邊三月。杜松越五嶺關前抵渾河，棄車營利半渡，敵萬餘忽遮擊沖其師為二。松血戰突圍自午至酉，力竭師殲焉。馬林改由三坌出塞，翌日方抵二道關。遇敵乘勝來攻亦敗績，劉綎獨縱兵馬家寨口深入三百餘里，克十餘寨。初四日敵詭漢卒裝誘墮重圍夾攻，眾遂潰。綎及軍鋒劉招孫等並陣歿。惟清河一路，李如柏以經略令箭撤回獲全，先是綎出師，日五星鬥於東方，松垂發牙旗折為二。又堡中軍庫災，火器盡毀。白氣竟天三匝。識者豫知為敗征云。及報至，舉朝氣索，諭楊鎬戴罪視事，廷議李如柏逗遛獨全，疑有謬巧，遣其弟都督李如楨代將，撤如柏候勘。\n\n附記：杜松與劉遇節至沈陽行二日，至渾河，松領五千人先渡，遇節隨後半渡，敵一鳴笳，萬騎突至，方抵北岸，敵分兩隊，一圍松，一圍遇節。松輪長槍大戰，出重圍遇敵將哈都。哈都被刺走以誘松，松追至山前復戰，敵兵見之，不圍杜師，獨圍杜松、哈都二人。杜師亦趨至，擁山下不殺入。松躍馬欲出，而四圍如鐵，遂殊死戰。自午至酉師盡覆，因楊鎬誓師，先泄軍機故也。哈都、哈真二將，即以勝兵圍馬林於關口。後營被傷，乃金白、竇永澄所統者。馬林率師趨救，敵兵不知兩軍，遂驚走。哈都潛率兵從後殺入，馬師不及備，被傷二千，林收兵渡河，南岸駐紮，劉綎率師自牛毛寨進至馬家寨，二寨俱敵營，綎進戰連破十餘陣，追入三百餘里。然綎久戰亦疲矣，遂駐營休兵。一日忽報杜松戰勝云云，遂墮計，綎與兩王子力戰，自巳至酉勝負不分，四王子退走，綎不知計，追四里，四王子發矢中綎左臂，綎一手拔箭，一手輪刀復戰，面復中一矢。一王子乘勢殺之。時義子劉招孫前救。見綎已死，下馬負屍，右手持刀戰兩王子，被四王子一矢中心而死。\n\n===楊鎬逮治===\n八月十三日，上遣緹騎逮治楊鎬。九月二十六日，刑科參失機諸臣功罪狀：參看得楊鎬喪師失地，據法罪原難逭。而嘵嘵置辯。曰未嘗私李如柏也，曰杜松故違節制也，曰馬上督催不敢抗違也，不思如柏乃遼東大將，當時四路並進，何不以大將當關而乃以清河與如柏，故令杜松出撫順耶？在如柏怯懦畏敵，本無求戰之意，故再出輒逃，而鎬以令箭招之，說者謂令箭先藏柏身，托之傳自於鎬，則鎬之私庇如柏甚明，不然杜松輕進，何不用一箭令退，而獨於如柏汲汲也。杜松廉勇久著，有古名將風，聞鎬將出師，杜松謂兵餉未充，士卒不習，將領未協，不便大舉。鎬貪功自用，徑行不聽，松乃密遣人進關投揭當事，冀緩其師，而如柏偵知，令人於關外邀回，重責十棍，致松謀不行，兵受其創，見有松侄總兵杜文煥抱憤投揭可問。即此舉動，已含陷松之毒矣。乃誓師時如柏佯與松灑酒拜別，曰吾以頭功讓汝。松磊落丈夫，慨信不疑，賈勇先登，不知如柏早已布置奸人，為松鄉導，誘其暗入奸伏，蓋敵素所畏者松與劉綎也。先得鎬告示，悉其精銳，潛伏撫順一路，獨以當松。松果為鄉導所誘，如柏先逃，望援不至，遂碎首淪沒，寸骨不存，劉綎亦復血戰，一時死敵。是松之死，實鎬與如柏同謀計陷。壞此長城，為異日和戎之地，而乃曰三路之敗，總由杜松故違節制耶。在鎬為此喪心之言，計欲自脫。而遂轉相流布，不念其死敵，而且沒其功。松死不瞑目矣。嚴詰催戰，固奉有明旨，獨不思將在外君命有所不受乎？即不然而以抗違被逮，不猶愈於以敗衄伏辜耶？即令口如懸河，其如法在不赦，至李如楨與周永春失陷開原，明旨曰：開原失陷，撫臣責任封疆，豈能無罪？則其罪視如柏，俱一體之人。況遼事未平，有罪無功，仍宜單論其罪。如柏雖先雉經，尚當跪斬，鎬等若容兔脫，是謂無刑。\n===熊廷弼經略遼陽===\n六月十五夜，大兵數萬騎乘虛直薄開原，孤城立下。十九日，以三萬圍鎮西堡，瀋鐵奔潰，上乃擢熊廷弼代楊鎬經略，廷弼請恢復開原，上賜劍，廷弼單騎就道。八月二日，廷弼受代。翌日，入遼陽，斬陣逃遊擊劉遇節等，設壇躬祭撫清開鐵死事軍民。\n\n廷弼疏稱瀋陽空城難守，不如還守遼陽。上諭酌略緩急，因決策守遼陽，挑壕築垣，借水為防。\n\n===紀異===\n自古有國家者，一代之興，必有絕異之休祥，著於始；一代之亡，亦必有非常之災祲，兆於前。驗之天地，征之人物，斷斷不爽者。萬曆三十四年丙午三月，雞鳴候，西南方天上懸一關刀，口向上，凡一月而滅。五月遂生李自成，兵象見矣。三十六年戊申，南京大水，禾黍俱無，鳳翔袁應泰為淮徐道，黃河出碑文云：碑出干戈動，江東血水流。荒茫天地亂，發難鬼神愁。末雲洪武元年青田劉伯溫書。未幾，應泰經略遼東，喪師失地殆無虛日。\n\n四十四年丙辰，廣寧婦生一猴二角。是年，清朝建國號大清。太祖武皇帝即位，建元天命，開科取士，始有會元。而中朝會元沈同和以弊發除名，洪承疇登進士；是清有元而明無元。承疇後為清之勛臣，俱天也。二月二十五日，南京地震自西北來有聲。山東地震龍鬥。正陽門河水三里赤如潰血。京師大震。陜西牛產犢，人頭人面。六月二十三日，蜻蜓自東南來，環飛蔽天，高者極青冥，卑及檐楹而止，仿佛如北方大風揚塵沙，莫能名其多也；人云海風吹來者。秀水有異鳥人頭鳥身集於樹，竟日乃去。大旱，秋旱尤盛，定遠富農劉子元捕蝗甚力，蝗如片雲墜下，將子元田頃刻食盡。\n\n四十五年丁巳，江南鼠異，自五月下旬起，千萬成群，銜尾渡江而南，穴處食苗。\n\n四十八年庚申，蚩尤旗見，圓削而長二十餘丈，首鉅尾細，白光凝雲，若懸刃然，逾半月始隱。\n\n一野史云：四十六年戊午八月，彗星東起長數十丈，闊四五尺，本粗末銳，其形如刀，自巽而乾，光芒映耀，即蚩尤旗也。自八月初見，至十月終始隱。是星見主天下大亂{{*|（此野史一段乃辛亥四月九日社埄王館補書）}}。\n\n===光宗貞皇帝===\n帝諱常洛，神宗之子，萬曆十年壬午生。至二十二年甲午出閣講學，時年十三歲。岐嶷不凡，讀書成誦，作字有法。故事：每講，閣臣一人入直看講，講案前有銅雙鶴，叩頭畢，從銅鶴下轉東西面立，一閣臣誤出銅鶴上，帝囑內侍曰：移銅鶴近前些，雖不明言，意在默寓，眾皆嘆服。一日，講巧言亂德。講章曰：以是為非，以非為是。劉幼安當直，既敷衍畢。因問曰：何以謂之亂德？帝朗然答曰：顛倒是非。蓋化詞臣之句而檃括之，更覺明切。講官焦竑請問維皇上帝，降衷於下民，若有恒性大義。答曰：只天命之謂性是已。講官董其昌請問擇可勞而勞之。答曰：所謂不輕用民力也。講官嘆服。四十三年乙卯帝年三十四，時居青宮，有張差梃擊一事，神宗在慈寧宮，問帝曰：你有何話說來。帝知神宗旨，乃曰：似此風癲之人，決了便罷，不許株連。又曰：我父子何等親愛，諸臣無聽流言，為不忠之臣，使我為不孝之子。神宗始悅。四十八年庚申八月朔，即帝位，時年三十九矣。九月朔，帝崩，凡登極一月，詔以八月以後稱泰昌元年。明年改元天啟云。\n\n===附前梃擊青宮一案===\n初萬曆四十三年乙卯五月初四日，驀有男子闖入東宮，以梃掊仆守門內侍一人，韓永用等呼集執之，送部鞫審。是犯姓張名差，御史劉廷元疏言跡涉風魔，貌如黠猾，刑部郎中胡士相等定為風癲，提牢官王之采重加訐問，言有馬三道誘至龐、劉二太監處，語多涉鄭國泰。國泰出揭自白。科臣何士晉請窮其事，上大怒因召百官進。百官膝而前，時太子、三皇孫俱侍。上曰：昨有風癲張差突入東宮傷人，此是異事，與朕何與？外庭有許多閑說，爾等誰無父子，乃欲離間我父子耶？止將有名人張差、龐保、劉成，即時淩遲處死。其餘不許波及無辜一人。尋執太子手，示群臣曰：此兒極孝，我極愛惜他。時御史劉光復伏於眾中，喜極揚言曰：陛下極慈愛，太子極仁孝。因班聯稍後，聲頗高，上誤以為別有所爭。命中涓拿下，承旨者梃杖交下，上令押朝房待旨。怒稍夷，又以手約太子體曰：彼從六尺孤，養至今成丈夫矣。我有別意，何不於此時更置。至今長成，又何疑耶？尋誅張差於市，斃龐、劉於內庭，事遂寢。於是罷王之采官，補何士晉於外。\n\n===紅丸一案===\n八月二十九日，李可灼進藥，明日光宗崩。九月初三日丁丑御史王安舜，參李可灼進紅丸罪狀。言臣接邸報，奉令旨賞可灼銀五十兩。夫可灼敢以無方無制之藥，駕言金丹，且唱言精知子平五星，夭壽莫逃，此不過借此以塞外廷之議耳。奉令旨李可灼於先帝病革之時，具本進藥不效，殊失敬慎，但亦臣愛君之意。姑從輕罰俸一年。\n\n楊漣論內官崔文升用藥之誤，言帝疾法宜清補，文升反投以相反相伐之劑云云。此八月二十四日疏。九月三日，御史鄭宗周請下文升法司嚴鞫，言往歲張差之變，禍幾不測，張差之後因有文升，致先帝一旦崩逝，當寸斬之。結事惠世揚奏崔文升輕用剝伐之藥，傷損先帝。科臣臺臣論之，輔臣方從哲，又何心而代擬出脫。南京太常寺少卿曹珍疏，請究醫藥奸黨陰謀，謂當與先年梃擊青宮，同一奸謀云。南臺御史傅宗臯論崔文升用藥之誤。御史馬逢臯、南御史李希孔交章劾文升用藥之故，宜正典刑。刑部主事王之采奏請復先帝之仇，論李選侍、鄭貴妃、崔文升、李可灼共一線索。禮部尚書孫慎行參方從哲、李可灼進藥之罪。吏部尚書張問達會同戶部尚書汪應蛟等公奏曰：李可灼非醫官也，一旦以紅丸輕進，而龍馭上升，罪勝誅乎？崔文升身歷提督，當可灼進紅丸之時，何不詳察，罪又在可灼上矣。上諭李可灼拿解法司究問正罪。崔文升發遣南京三年。戍可灼。御史郭如楚，論李可灼之罪。\n\n光熹時有三案，三案者，挺擊、紅丸與移宮也。移宮一案，已具於楊漣傳後。\n\n===熹宗登極===\n熹宗，光宗之子，萬曆四十八年庚申九月初六日登極，即泰昌之元年也。\n===顧慥論遼事===\n九月十二日，御史顧慥奏曰：十月十二日，東兵以萬騎由撫順關、萬騎由東州堡入深至潭河，總兵賀世賢、柴國柱設防沈陽卻之。然閱姚宗文之疏，謂六月失事，焚掠太慘，村屯一空；專制閫外，胡匿不以聞？昨見賀世賢塘報，則僅僅斬一級、獲一盔、奪四韃馬耳，而遂誦功於部院，不亦羞朝廷而貽敵人笑耶？且士馬物故，不知幾何，而尚哆口遼城之無恙乎？今年八百萬、來年八百萬，除天助云云乃可；不然，水潦旱蝗所在見告，此八百萬者，安能歲歲而輸之？臣恐民窮財盡、盜賊蜂起，憂不在三韓而在蕭墻之內矣。\n\n自熹宗立，饑饉薦臻，不數載而流寇起，卒亡天下，助疏如操左券。\n\n===河清===\n八月十五日，臨鞏闌州之間巳時見河流上泛白，至申時澈底澄清，上下數十里，一望無際。至十七日未時照舊濁流，共清三日。臨鞏道與戶部郎中黃{大足}親詣河橋目睹。至九月二十二日乙未，陜西撫臣李起元奏上。\n\n時天變地震與物怪多矣，而茲河清者何？子聞黃河清聖人生，以衰晚而望至德，必不可得之數也。\n\n===楊嗣昌奏歲饑===\n八月二十三日戊辰，餉司楊嗣昌奏言：「臣在應天，聞淮北居民食草根樹皮至盡，甚或數家村舍，合門婦子，並命於豆箕菱稈；比渡江後，竈戶之搶食稻，饑民之搶漕糧，所在紛紜。猶曰去年荒歉之所致也。至於江南未嘗有赤地之災，稽天之浸，竟不知何故洶洶嗷嗷，一入鎮江，斗米百錢，漸至蘇松，增長至百三四十而猶未已。商船盼不到關，米肆幾於罷市，小民垂橐，偶語思圖一逞為快。甚有榜帖路約，堆柴封燒第宅，幸賴當事齊之以法，一時撲滅無餘。然顧瞻閑左，民窮財盡，今日百姓尚知討賊，尚可催科，只恐百姓自己作賊，誰為我皇上催科者？」\n\n「百姓自己作賊」六字，十年來不幸而中。\n\n===熊廷弼回籍===\n九月十五日己丑，御史馮三元論經略熊廷弼無謀者八、欺君者三。廷弼乞罷。楊漣奏曰：議經略者終難抹殺其功，憐經略者亦難掩飾其咎。功在支撐辛苦得一載之幸安，咎在積衰難振，悵萬全之無策。二十二日，御史張修德請貶竄廷弼。廷弼上疏求勘。因陳守遼之功。戶科王繼昌奉旨會議。奏曰：廷弼掛眾議者三。以鏝罵為氣魄，將帥不為用，不能成功一。始初不能用遼人，客兵蹂躪遼地，遼人離心，不能成功二。動天下兵，靡財浩費，所過驛騷，叛者淫劫，不能成功三。\n\n廷弼乞罷疏曰：遼師三路覆沒，再陷開原，職始驅嬴卒數百人，蹌跟出關，至杏山而鐵嶺報失。當是時河東士民謂遼必亡，紛紛奪門而逃也；文武官謂遼必亡，各私備馬匹為走計也；各道謂遼必亡，遣開原道韓善、分守道閻鳴泰往沈，皆不行，而鳴泰且途哭而返，河西謂遼必亡，議增海州三坌河戍，為廣寧固門戶也；關內謂遼必亡，且留自備而不肯轉餉也；通國謂遼必亡，不欲發軍器火藥而恐再為寇資也；大小各衙門謂遼必亡，恐敵遂至京師而晝夜搬家眷以移也；中外諸臣謂遼必亡，不議守山海都門，則議戍海州為遼陽退步，戍金伏為山東塘埤也。即敵亦謂遼必亡，而欲坐殿以建都也。其間惶惶之狀，不能以旦夕待，而今何以轉亡為存，地方安堵，舉朝帖席而臥也。此必非不操練、不部署、不撫輯，專事工作而尚威刑者所能致也。至謂職擁兵十餘萬不能大入大創，小入小創，斬賊擒王，而殃民蹙地，為敵人所笑，誠有如所嘆者，第言斬賊擒王之事，於此日之兵之將，且勿易言也。令箭催而張帥殞命，馬上催而三路喪師，職於今日何敢輕率云云。遂繳還上方，席稿待罪。上命廷弼解任回籍聽勘。十月初十日，以巡撫袁應泰經略遼東。\n\n廷弼交代疏曰：去秋遼陽以北，棄城而逃，今自沈奉以南不但本城逃者復歸，而開鐵蒲河以南，不知日集幾許，各處商客增來幾許，此交代之人民也。清撫、開鐵、蒲伊汛等城，鹹為敵陷，雖未遽復，而沈陽、奉集、寬叆、醮陽、長永、寬奠，皆棄城也，今皆復守，而遼陽無論已，此交代之城堡也。去秋遼城止弱馬兵四五千人，川兵萬人，沈陽戍兵萬餘人，今援兵募兵計十三萬，各堡漸有屯集，各城漸有設防，此交代之兵馬也。自去年八月起，今年九月終，止通共用銀二百三十一萬餘兩，米豆用一百餘萬石，不知一年虛糜八百萬之語，是從何來？此交代之錢糧也。各色軍器，除疏請內庫咨取各邊不計外，打造過大炮重二百斤已上者以數百計，百斤六八十斤者以數百計，百子炮以千計，三眼統鳥統以七千餘計，其餘盔甲、胸包、臂手、甲梁、戰車、槍刀、弓箭，以及鋼輪、火人、火馬、火罐、釘獗、牌楯等項。皆以數千萬計，此交代之器械也。何一件非職大聲疾呼，爭口鬥氣所得，何一事非職廢寢忘餮，吐血嘔肝所幹辦？何一處非職身親腳到口籌手畫所親授？一切地方極繁、極難事體，有邊才數年經營不定者，一年而當之，而為臣者亦難矣。年來廟堂議論，全不言軍中情實，而第憑塘報敵緩急以為說。前冬去春敵以冰雪稍緩，輒哄然言師老財匱，馬上催戰。及敗又愀然噤口不敢道一戰字。比見職收拾才定，而愀然者又復哄然，急急責戰矣。畢竟矮人觀場，有何真見。至如用李如柏、李如楨，裁巡撫，添巡撫，起贊畫，用閱科，議督護，何非臺省所建，何嘗有一效，地方事當聽地方官為之。彼既處兇地，著重擔，自能區處停妥幹辦緊急，何用拾帖括語，徒亂人意，而一不從，輒艴然怒，若此後議論不省，則經略必無所措手足矣。此臣為經略與封疆並國家慮者也。\n</onlyinclude>{{footer\n|previous=\n|next=[[../卷02|卷二]]\n}}\n\n{{清朝作品}}"
    }
   ],
   "extracted_from": "TRANSCRIPTION",
   "is_translation": false
  },
  "evidence": [
   {
    "id": "95c1e266-d51a-5e78-9b6b-ba72b0f14a48",
    "type": "SUPPORTS",
    "confidence": 0.6
   }
  ],
  "related_fact_candidates": [],
  "hearsay_guard": {
   "can_auto_verify": false,
   "reason": "source assertions never become VERIFIED directly"
  }
 },
 "facts_head": [
  {
   "id": "2330de84-cb24-5393-a249-729d47447271",
   "subject": "unassigned",
   "predicate": "UNCLASSIFIED",
   "status": "DISPUTED",
   "confidence": 0.375,
   "method_version": "facts-rc0-1",
   "raw_source_count": 433,
   "independent_cluster_count": 1,
   "hearsay_only": false
  },
  {
   "id": "e4548a87-4d75-5668-9ab5-725a63465031",
   "subject": "黃衣稱",
   "predicate": "UNCLASSIFIED",
   "status": "DISPUTED",
   "confidence": 0.375,
   "method_version": "facts-rc0-1",
   "raw_source_count": 2,
   "independent_cluster_count": 1,
   "hearsay_only": true
  },
  {
   "id": "ef9fe3b8-da5d-5aa8-9e7a-3500d229a6f4",
   "subject": "夏四日",
   "predicate": "UNCLASSIFIED",
   "status": "DISPUTED",
   "confidence": 0.375,
   "method_version": "facts-rc0-1",
   "raw_source_count": 2,
   "independent_cluster_count": 1,
   "hearsay_only": false
  },
  {
   "id": "9029cbd5-6143-5c63-9385-c290782de080",
   "subject": "張真人",
   "predicate": "POPULATION",
   "status": "POSSIBLE",
   "confidence": 0.338,
   "method_version": "facts-rc0-1",
   "raw_source_count": 1,
   "independent_cluster_count": 1,
   "hearsay_only": false
  },
  {
   "id": "89938ecb-4508-516d-8fbe-f3b3d7836755",
   "subject": "unassigned",
   "predicate": "下",
   "status": "DISPUTED",
   "confidence": 0.45,
   "method_version": "facts-rc0-1",
   "raw_source_count": 80,
   "independent_cluster_count": 1,
   "hearsay_only": false
  },
  {
   "id": "64ad156f-5acb-53c9-8647-eb95ed5c3b05",
   "subject": "錫老稚以爭入城",
   "predicate": "入",
   "status": "POSSIBLE",
   "confidence": 0.45,
   "method_version": "facts-rc0-1",
   "raw_source_count": 1,
   "independent_cluster_count": 1,
   "hearsay_only": false
  },
  {
   "id": "31495647-0599-5b62-a440-274b65dc15e6",
   "subject": "unassigned",
   "predicate": "亂",
   "status": "DISPUTED",
   "confidence": 0.45,
   "method_version": "facts-rc0-1",
   "raw_source_count": 9,
   "independent_cluster_count": 1,
   "hearsay_only": false
  },
  {
   "id": "2ac3df39-3609-5eef-a87b-023b68a8dd1e",
   "subject": "唐貞元",
   "predicate": "雪",
   "status": "POSSIBLE",
   "confidence": 0.45,
   "method_version": "facts-rc0-1",
   "raw_source_count": 1,
   "independent_cluster_count": 1,
   "hearsay_only": false
  },
  {
   "id": "dd4d93f0-d2bc-547c-b3ca-a4799aa94a19",
   "subject": "唐貞元",
   "predicate": "UNCLASSIFIED",
   "status": "DISPUTED",
   "confidence": 0.375,
   "method_version": "facts-rc0-1",
   "raw_source_count": 2,
   "independent_cluster_count": 1,
   "hearsay_only": false
  },
  {
   "id": "ed088e72-b1ed-58dd-b2d5-8ebe6b766243",
   "subject": "四月京師",
   "predicate": "UNCLASSIFIED",
   "status": "POSSIBLE",
   "confidence": 0.338,
   "method_version": "facts-rc0-1",
   "raw_source_count": 1,
   "independent_cluster_count": 1,
   "hearsay_only": false
  }
 ],
 "fact_detail": {
  "fact": {
   "id": "2330de84-cb24-5393-a249-729d47447271",
   "subject": "unassigned",
   "predicate": "UNCLASSIFIED",
   "object": {
    "candidate_values": [
     "num:10000000:UNCLASSIFIED",
     "num:1000000:UNCLASSIFIED",
     "num:100000:UNCLASSIFIED",
     "num:10000:UNCLASSIFIED",
     "num:1000:UNCLASSIFIED",
     "num:100:UNCLASSIFIED",
     "num:10621000:UNCLASSIFIED",
     "num:10652000:UNCLASSIFIED",
     "num:10:UNCLASSIFIED",
     "num:1158:UNCLASSIFIED",
     "num:11:UNCLASSIFIED",
     "num:12800:UNCLASSIFIED",
     "num:12:UNCLASSIFIED",
     "num:13:UNCLASSIFIED",
     "num:140000:UNCLASSIFIED",
     "num:14:UNCLASSIFIED",
     "num:15:UNCLASSIFIED",
     "num:16:UNCLASSIFIED",
     "num:17:UNCLASSIFIED",
     "num:18:UNCLASSIFIED",
     "num:19:UNCLASSIFIED",
     "num:1:UNCLASSIFIED",
     "num:200000:UNCLASSIFIED",
     "num:200:UNCLASSIFIED",
     "num:20:UNCLASSIFIED",
     "num:21:UNCLASSIFIED",
     "num:22:UNCLASSIFIED",
     "num:23:UNCLASSIFIED",
     "num:240:UNCLASSIFIED",
     "num:24:UNCLASSIFIED",
     "num:25:UNCLASSIFIED",
     "num:26:UNCLASSIFIED",
     "num:28:UNCLASSIFIED",
     "num:2:UNCLASSIFIED",
     "num:3000:UNCLASSIFIED",
     "num:300:UNCLASSIFIED",
     "num:30:UNCLASSIFIED",
     "num:32:UNCLASSIFIED",
     "num:33000:UNCLASSIFIED",
     "num:3318000:UNCLASSIFIED",
     "num:33:UNCLASSIFIED",
     "num:34:UNCLASSIFIED",
     "num:35:UNCLASSIFIED",
     "num:39:UNCLASSIFIED",
     "num:3:UNCLASSIFIED",
     "num:400000:UNCLASSIFIED",
     "num:41:UNCLASSIFIED",
     "num:42:UNCLASSIFIED",
     "num:44:UNCLASSIFIED",
     "num:46:UNCLASSIFIED",
     "num:48:UNCLASSIFIED",
     "num:4:UNCLASSIFIED",
     "num:5000:UNCLASSIFIED",
     "num:50:UNCLASSIFIED",
     "num:53280000:UNCLASSIFIED",
     "num:53:UNCLASSIFIED",
     "num:5:UNCLASSIFIED",
     "num:60545000:UNCLASSIFIED",
     "num:60692000:UNCLASSIFIED",
     "num:60:UNCLASSIFIED",
     "num:6:UNCLASSIFIED",
     "num:7000:UNCLASSIFIED",
     "num:76:UNCLASSIFIED",
     "num:77:UNCLASSIFIED",
     "num:78:UNCLASSIFIED",
     "num:7:UNCLASSIFIED",
     "num:8000000:UNCLASSIFIED",
     "num:80:UNCLASSIFIED",
     "num:812:UNCLASSIFIED",
     "num:8300:UNCLASSIFIED",
     "num:8507006:UNCLASSIFIED",
     "num:856:UNCLASSIFIED",
     "num:8:UNCLASSIFIED",
     "num:9113004:UNCLASSIFIED",
     "num:9:UNCLASSIFIED"
    ],
    "quote_samples": [
     "|section=卷一",
     "|author = 計六奇",
     "|next=[[../卷02|卷二]]"
    ],
    "source_location_ids": [
     "395418fc-fdbd-5cc6-92a6-5b87ff3a5ee7",
     "de19413a-968a-5fc8-8422-993e5e8a3851",
     "558906af-a36c-5179-8d57-1816d5e77282",
     "8bc04f99-9bbb-5a1d-9769-aa6beebe1b9a",
     "8bc04f99-9bbb-5a1d-9769-aa6beebe1b9a",
     "8bc04f99-9bbb-5a1d-9769-aa6beebe1b9a",
     "8bc04f99-9bbb-5a1d-9769-aa6beebe1b9a",
     "2fbb0f7b-3fa5-51e1-854d-9d7263915e05",
     "fa07e85a-d1e1-5b20-89cf-a0a870faebf8",
     "fa07e85a-d1e1-5b20-89cf-a0a870faebf8",
     "b8459218-c57d-58ee-b922-3c7f9e10b7b9",
     "b8459218-c57d-58ee-b922-3c7f9e10b7b9",
     "8a5abdf6-7dc5-5dcc-b505-9cc5af01b9f8",
     "cde765c0-8864-5699-a14a-1c7dcc342769",
     "4fa8cdea-3e5e-55a2-9abf-8f272efb9707",
     "e1094e30-0ba0-5919-ba3e-04d892257864",
     "78835d7c-402e-5fb4-a58a-89918829927b",
     "99b5e1b5-8396-51cf-a3db-5d492a96213f",
     "26f6cddf-1c74-5bd2-9f06-83b96bd3fbc3",
     "5047d1a9-944f-5658-8192-9011a1009d99",
     "1c9bde39-0574-5380-b5c5-2950a3aa4957",
     "1c9bde39-0574-5380-b5c5-2950a3aa4957",
     "e0796ea2-8941-596b-8549-3187088fd0a5",
     "42eab7f1-ab42-5263-b7bd-4da3c8791ddf",
     "fa9368dc-663b-5d8f-9bb4-f64faf4dc670",
     "1364a650-794d-58c9-8f80-fbb63c4d8db9",
     "ef9c82ad-0e74-5314-afb5-19836c2dac74",
     "ef048b23-7d39-5954-ad42-8bf026d648b4",
     "ef048b23-7d39-5954-ad42-8bf026d648b4",
     "73923c10-131f-5bb0-b248-5649e2841678",
     "0647c12b-7ed1-53cf-9d4d-ef5d2bba725c",
     "4137144b-3522-5bcd-a48d-b36c75827f33",
     "4137144b-3522-5bcd-a48d-b36c75827f33",
     "67452eb9-1b25-51df-ba27-9bcf29bb0031",
     "bc24f5c5-c0f6-542c-98a2-64c461ce4301",
     "d3762df6-2cd6-595a-9143-c6dffa1f8098",
     "d3762df6-2cd6-595a-9143-c6dffa1f8098",
     "d3762df6-2cd6-595a-9143-c6dffa1f8098",
     "d4f74513-e973-5697-99f7-a5677ed54e22",
     "8b0586d3-1c59-5573-970c-bfb6ea4f7954",
     "8b0586d3-1c59-5573-970c-bfb6ea4f7954",
     "57e6c744-a250-55f8-afc2-fb131e341834",
     "57e6c744-a250-55f8-afc2-fb131e341834",
     "d9f1b4bf-92fc-535e-8ce0-48ffc2fb9a18",
     "c95990a7-008b-5e5f-acf4-fbb0163fd05c",
     "c95990a7-008b-5e5f-acf4-fbb0163fd05c",
     "c95990a7-008b-5e5f-acf4-fbb0163fd05c",
     "c95990a7-008b-5e5f-acf4-fbb0163fd05c",
     "0b6d04e3-1a28-58f1-b56c-f8ab7866a8b2",
     "0b6d04e3-1a28-58f1-b56c-f8ab7866a8b2",
     "dc70af5e-15c0-5e2a-8aa8-9502c62117ae",
     "dc70af5e-15c0-5e2a-8aa8-9502c62117ae",
     "71a9badf-bc28-5ab9-9170-057aba5a698f",
     "71a9badf-bc28-5ab9-9170-057aba5a698f",
     "a00166ed-6afa-5451-96c6-5fad5ce4522f",
     "a00166ed-6afa-5451-96c6-5fad5ce4522f",
     "a00166ed-6afa-5451-96c6-5fad5ce4522f",
     "68bd59f2-cd62-5d16-9f30-11a6dc629d4c",
     "68bd59f2-cd62-5d16-9f30-11a6dc629d4c",
     "68bd59f2-cd62-5d16-9f30-11a6dc629d4c",
     "4b6e96d9-e3f1-5e43-a76c-f7623e69b393",
     "7b9ef395-7f7f-5186-9f0f-4229952a9d7d",
     "7a656f28-2614-5791-91d4-a39148352464",
     "378cf7c9-645a-541c-bd5a-2cd398134e03",
     "40fef405-d3e8-56ae-a88f-693d541c7cc2",
     "40fef405-d3e8-56ae-a88f-693d541c7cc2",
     "3cd7f7b5-ac70-5e5c-8ff7-20e6ac6065e9",
     "3cd7f7b5-ac70-5e5c-8ff7-20e6ac6065e9",
     "74431e1a-2293-53d1-9fa4-0821f7f9533d",
     "74431e1a-2293-53d1-9fa4-0821f7f9533d",
     "74431e1a-2293-53d1-9fa4-0821f7f9533d",
     "74431e1a-2293-53d1-9fa4-0821f7f9533d",
     "ccfcddf2-b2fc-599e-b833-a6263f760dde",
     "ccfcddf2-b2fc-599e-b833-a6263f760dde",
     "af1aec2e-74b8-57ff-878d-471c07454db0",
     "af1aec2e-74b8-57ff-878d-471c07454db0",
     "33ad7782-8ee1-5089-8953-8d2e62706839",
     "33ad7782-8ee1-5089-8953-8d2e62706839",
     "dfe078f0-9536-5bac-b963-5410053b4a83",
     "dfe078f0-9536-5bac-b963-5410053b4a83",
     "dfe078f0-9536-5bac-b963-5410053b4a83",
     "b567311c-b793-544b-811b-e218bf4dde46",
     "b567311c-b793-544b-811b-e218bf4dde46",
     "03404ebc-19af-53c0-814a-f899311ba9aa",
     "8388c433-1782-5d3a-97f3-628adae49ad1",
     "fd990e6c-b827-54d6-9a67-0be4c01b6c8b",
     "05b4b39f-bd80-58bf-a78c-430d0af3cbe6",
     "05b4b39f-bd80-58bf-a78c-430d0af3cbe6",
     "05b4b39f-bd80-58bf-a78c-430d0af3cbe6",
     "05b4b39f-bd80-58bf-a78c-430d0af3cbe6",
     "05b4b39f-bd80-58bf-a78c-430d0af3cbe6",
     "05b4b39f-bd80-58bf-a78c-430d0af3cbe6",
     "05b4b39f-bd80-58bf-a78c-430d0af3cbe6",
     "05b4b39f-bd80-58bf-a78c-430d0af3cbe6",
     "8f2e9e42-2cc8-504c-8050-68cc2ced6a9f",
     "54cd0173-4c9d-53be-a1b0-8bb3d33d773d",
     "8252214e-240f-50b1-b861-1d9d2d2dca64",
     "829ae28a-2b04-5906-a82e-73c18958e977",
     "57c87036-6bf7-5027-8095-18213edc28e5",
     "44ae1c2a-bc84-5579-9c0d-2c6700d58e3e",
     "71838058-e46e-5c43-a798-f3affde8c4ba",
     "71838058-e46e-5c43-a798-f3affde8c4ba",
     "9141c791-2ce5-518f-b32f-971f5d1a45c5",
     "42d0f88e-32d0-527b-9730-e8447aa290c2",
     "18e6a1d9-d49a-59a3-b325-22064d985e56",
     "18e6a1d9-d49a-59a3-b325-22064d985e56",
     "18e6a1d9-d49a-59a3-b325-22064d985e56",
     "4aea1282-ddc9-5e59-bc0b-b7fb1e799c91",
     "e7531ae6-f6b5-5e88-a49f-073c6854dd29",
     "2d85c07c-0e8a-5cbd-894f-c9e5ac45f50c",
     "2d85c07c-0e8a-5cbd-894f-c9e5ac45f50c",
     "d01cd8e3-ccc6-5783-8893-c9ffef86ea3d",
     "d01cd8e3-ccc6-5783-8893-c9ffef86ea3d",
     "8cbec7fa-b0d6-542e-afcc-1307b4479b77",
     "8883a177-8047-501e-a3da-1e80381f18bf",
     "1707416f-0a18-56d9-b10b-3d181d0cea27",
     "1707416f-0a18-56d9-b10b-3d181d0cea27",
     "28888dcd-fabf-5e50-b75d-fb1e4e9d03fc",
     "16ed18d6-c073-5dc7-aeb7-cc80145db77c",
     "dbab2ec0-0efc-5953-9b2d-c17994dcd9bb",
     "866dbdd0-43d2-546e-92e7-80f89d3f6b64",
     "60351d86-8587-525c-a329-6ebf960c7f55",
     "ff355e4e-8d42-5e24-9d81-b20d23918ed9",
     "ee2db277-987b-5b4c-ab39-6e620384c3ff",
     "e859c2e9-9594-5ee1-9624-b43ff9d24e22",
     "56a39604-35b7-5f7f-bd5b-7d6f611a46ee",
     "56a39604-35b7-5f7f-bd5b-7d6f611a46ee",
     "d63b6a8e-9dd2-5e20-98cf-b30fedeb6bcc",
     "ea7838bd-56fc-5246-b49f-fc6783f08312",
     "efa1b570-1131-56e4-afe2-a4e9a5a2e2a2",
     "f6a08b6c-973a-5439-9e52-b3ba6d315a98",
     "f6a08b6c-973a-5439-9e52-b3ba6d315a98",
     "4faa0984-a1e6-5811-a077-34fdc8a72f2c",
     "5eed8341-1eb2-5663-ba97-d5638a3e5594",
     "633ab24a-4318-5e5d-8655-de2a5868cb9b",
     "633ab24a-4318-5e5d-8655-de2a5868cb9b",
     "f8cfcd6c-f726-51b2-911f-d6d3a8becdb3",
     "f8cfcd6c-f726-51b2-911f-d6d3a8becdb3",
     "231a433e-a496-5f76-b267-2d19bb85bdb9",
     "231a433e-a496-5f76-b267-2d19bb85bdb9",
     "231a433e-a496-5f76-b267-2d19bb85bdb9",
     "8abe4c34-9a70-54e5-9378-4c1598d73546",
     "5b558057-edb4-5a76-ba90-2947fff90cb7",
     "0bae1e82-b000-576f-8e90-1cfb75e27909",
     "e6e08d50-8c69-5437-b750-5769afbec007",
     "1591315d-2705-5f74-820c-f7f75580a942",
     "a7c0e14f-8b33-5555-b28c-139585174ff2",
     "bb4e9677-bb6c-563b-9c0d-ca7de65bb05b",
     "b384699c-3b6c-50aa-a445-734b4305d23d",
     "0db0c3b5-4282-54d1-94c8-cd996ce83948",
     "0609337a-ec4c-542c-a55a-4afcbabec0e9",
     "fafe7166-6c69-5865-940f-d4566b759cd6",
     "6cb23bcc-6073-5fbf-9908-c3d36aadd735",
     "b7d1b8a4-94ac-5f1c-8af4-0d144e0d561b",
     "1dc2bb48-724d-5664-932d-492696a4c696",
     "97f6f0ed-95f8-5346-b0e1-84e1b296b837",
     "12791551-bb47-58de-bca1-41c97a028de9",
     "12791551-bb47-58de-bca1-41c97a028de9",
     "7b913b94-8f43-59ab-8c32-5b6ca857304e",
     "374a41a1-7809-5edc-9419-9d863bdd2c8e",
     "b9bef724-5d40-580d-8714-12e89384bad7",
     "b9bef724-5d40-580d-8714-12e89384bad7",
     "0dc77572-3bbc-504f-9746-30a2a90d2f18",
     "4f43e691-28c1-5c00-99df-b5190bce2f0d",
     "3e8b8341-619a-5ef4-ae9a-d6d7a48fd654",
     "ce094c0e-6549-5853-843c-919b3efc152f",
     "09a1ebfe-338f-5141-84f6-6f5901e5347b",
     "a27cac4d-d1ab-5dd0-8c2c-05fa25df5dc9",
     "a27cac4d-d1ab-5dd0-8c2c-05fa25df5dc9",
     "4dc9bc51-90f1-5ed1-9403-0e04914d307e",
     "f7b81639-d1c1-50ff-bc2d-65e9d5f533de",
     "8e189261-9852-5a43-b634-9efbbc1940a1",
     "a650d937-593f-5a9f-9255-6cb45e6856e8",
     "c1cfd563-2767-55b8-aa55-e230b629261c",
     "f5e14abb-acb4-57ef-a275-fa8d5a6aba76",
     "f5e14abb-acb4-57ef-a275-fa8d5a6aba76",
     "094fcef5-d707-5192-82a1-5f73c38c9478",
     "f9014f9e-e0bc-5002-b58b-60196f75df5c",
     "55f3d4ca-8d68-50cb-b5c7-cd7ba0af7538",
     "55f3d4ca-8d68-50cb-b5c7-cd7ba0af7538",
     "55f3d4ca-8d68-50cb-b5c7-cd7ba0af7538",
     "4849db4c-e3f5-5fca-a61f-c75f043ad5bb",
     "dfdaf88f-5fc8-54cc-b648-619670845a3b",
     "a126cac3-37ab-5399-b8b7-0f3d96ec868a",
     "a126cac3-37ab-5399-b8b7-0f3d96ec868a",
     "a126cac3-37ab-5399-b8b7-0f3d96ec868a",
     "4ea254a8-b22b-5057-8229-604977a61bb2",
     "4ea254a8-b22b-5057-8229-604977a61bb2",
     "4f15fbb7-12ce-5187-b85c-6262aeb8e3be",
     "4f15fbb7-12ce-5187-b85c-6262aeb8e3be",
     "4f15fbb7-12ce-5187-b85c-6262aeb8e3be",
     "4f15fbb7-12ce-5187-b85c-6262aeb8e3be",
     "e9e8d4db-df95-5796-96cd-b7f5ae12da3f",
     "e252d282-9897-51d5-8e49-9f17f78b8631",
     "e252d282-9897-51d5-8e49-9f17f78b8631",
     "ce7fc688-1c9f-5bc3-8479-5b735048c6d1",
     "63600e87-91ab-5e94-a15d-2d82e31f3e19",
     "d714f2da-38de-5614-a69e-2b4f767adac0",
     "d714f2da-38de-5614-a69e-2b4f767adac0",
     "d714f2da-38de-5614-a69e-2b4f767adac0",
     "3360b2c0-17c6-5814-b593-0faa82ca7f48",
     "3e6b1f2f-db5d-5f9c-b303-77a86178f88a",
     "d7f29228-838b-5dd4-9021-5595b3cba4f7",
     "d7f29228-838b-5dd4-9021-5595b3cba4f7",
     "737217a7-b6e3-5036-82fc-15f02768b1e6",
     "737217a7-b6e3-5036-82fc-15f02768b1e6",
     "737217a7-b6e3-5036-82fc-15f02768b1e6",
     "166d3197-55bc-5067-8b14-add316a65ac7",
     "166d3197-55bc-5067-8b14-add316a65ac7",
     "32245a71-a5ab-5445-ba5e-ea622ef48023",
     "32245a71-a5ab-5445-ba5e-ea622ef48023",
     "844a4172-dac5-5dc6-a85b-ea795eb5f610",
     "30cbccea-6f17-5fee-9370-9bf8f257c138",
     "ea571343-7709-54fe-88de-52f8449dfe5c",
     "ea571343-7709-54fe-88de-52f8449dfe5c",
     "be40db7b-5740-53b7-a3bd-dda58f80fbd3",
     "be40db7b-5740-53b7-a3bd-dda58f80fbd3",
     "574039e0-1ebb-5f21-a460-e90ef4afac1d",
     "5ccf1c2b-23ea-5148-a45d-86790c682c0a",
     "50460a82-dad6-5a73-8694-93092eacc95e",
     "c5b5b32d-038f-57c5-8063-011edf15efb1",
     "87a72416-5d05-5f31-bd10-8faf4ea03af9",
     "87a72416-5d05-5f31-bd10-8faf4ea03af9",
     "96c00688-fd51-5633-b281-69ab81bfe7ab",
     "eb6ae6ab-1830-5046-b628-5bdff9b553cd",
     "1dfc051b-6c0d-511e-b55b-1b51fb10b47d",
     "575599f2-9e84-5f70-ab9e-98d048f841e7",
     "0618899c-ccb9-5d33-8041-1d3dc4f02a22",
     "fccafb98-8b4e-5496-aba6-1be75b86afe2",
     "5bc1f77c-8f76-58df-a2af-c1a9cfcd62b3",
     "740d8bce-1c0d-5df5-bb19-76ee00a4ceac",
     "5441f40e-4d3d-5539-bb38-2aadf1fcd3d5",
     "5441f40e-4d3d-5539-bb38-2aadf1fcd3d5",
     "979a5aed-7ddf-5519-a3b8-23f6695f76d8",
     "27ab9cad-1288-5f55-aeb6-f88c5f42303c",
     "28aaabba-c529-52d6-8a77-780432495bfb",
     "c89e3cf3-8c57-55b3-a7a3-a27a414a49d1",
     "62684738-3935-5500-9221-8cdd5529da41",
     "4f90260a-0bae-5af9-9439-371361d9016c",
     "79bea3ad-c1eb-5aa1-ba47-2e1e625fa25e",
     "5a1cf2c4-25dc-55ae-bfd6-21f9862e1051",
     "2d0fd768-3452-5625-8e9b-7e24fdc3a8db",
     "b669c130-2829-5a6c-9e09-eb3f458285c8",
     "a41bb7c7-ee01-51a2-8f1a-44edcf1d3dfc",
     "60528673-1d74-56c6-9a52-23dfd8cf77bb",
     "8509bd2a-db48-5707-bb72-33cfded41e83",
     "4da73fa5-56b6-58cb-b836-ee7d1e79cd80",
     "3f02168e-9f87-5c1c-b738-972afc6cfdef",
     "933513a1-65f9-5656-9299-bbb61169233a",
     "cea8377b-6854-5142-9648-2415015f8757",
     "94683eff-e47b-51be-86c5-b28776f4f35a",
     "f3774fe9-2221-5ceb-b18b-0566ce74da41",
     "83e291e0-bd5f-590f-b8bd-3c017596cdcf",
     "fbadfd69-07b2-55c9-bf0a-5f2aaf6c9630",
     "d12c7f57-a3be-57de-bcbf-7c3986060332",
     "d12c7f57-a3be-57de-bcbf-7c3986060332",
     "8f785dd4-1769-56ef-8072-188b8016fe23",
     "8f785dd4-1769-56ef-8072-188b8016fe23",
     "7f285a41-8842-5977-9d83-517903a88d58",
     "a4aa33b4-1672-5b08-8159-ba26c3cb9175",
     "26641b80-5947-596f-bd34-1dfdb9128df2",
     "6c08d879-7179-5a47-8197-498ff9a17ffc",
     "00e13cd4-1053-5c0f-bff7-d7a5e3c1eba3",
     "6ae817ce-2e3c-5e9d-aba4-653def9a30da",
     "ff3642d7-574f-5245-a0c2-8d301d1d445e",
     "21c55b0f-9377-5963-8aeb-fb0daed54f87",
     "e7396b93-4fb5-5888-98d7-ad317ad4ec1a",
     "df617080-cd0c-5c0c-bdc5-19e6e76a1bed",
     "4f99a56d-3937-5a2f-96ea-1026d42b8a51",
     "2d75429c-4cea-5805-9d42-f6f10ff493cb",
     "a7aabb6a-9b32-5bbb-a92e-22f72237b324",
     "2608580d-41c0-5158-baa7-21c163b29d58",
     "88443bf9-84d1-5199-9eb2-f7cd5b304435",
     "77dcfad4-7247-55bb-aa65-29b4c2cd6d9d",
     "a3d65661-a1d1-5cbb-b639-cc84e50d7ca7",
     "b7cb7f17-184f-5151-a185-22836ea917cc",
     "450be71d-fd11-5703-96c6-256d3966b45e",
     "7d824364-427a-55e1-8f33-a671165aa730",
     "2e4da0bd-ff06-530a-94e0-4098c04de4b8",
     "24bf6ef3-dad3-5abe-92ee-fccbac477761",
     "9fe498fe-7ef7-5261-8fad-c11579af04d3",
     "3f050c49-3d39-5ace-9f25-259d71f245b4",
     "875f69fe-dd21-5db3-8ba4-86ee62de80d8",
     "55c3e0bd-8396-5663-9ead-f51854422316",
     "3b216a38-1be1-51c3-a5a3-99a6ec0efc2a",
     "231a9962-c972-5ff5-a4ae-9999e750f6c4",
     "344b67ef-d7d2-551d-a877-f30aa19e76b3",
     "344b67ef-d7d2-551d-a877-f30aa19e76b3",
     "4cef5b45-eeb9-56f5-ac7d-9b387f5ac190",
     "8be330ed-8fa3-56e7-aad3-fba9fa3d1025",
     "e9d5ca18-8f94-5f5f-8316-c58906d5321a",
     "cce73644-3083-5a27-b166-60aa6ff54667",
     "362a4a76-c613-5df0-a28d-e626732479e9",
     "b3d4a520-5f02-5cc8-b3e7-1c9cfae253a2",
     "b3d4a520-5f02-5cc8-b3e7-1c9cfae253a2",
     "a870a68a-a964-56bf-b5f0-f635fd1a9798",
     "d9d37cca-9400-51b4-8997-273e26fa9041",
     "e55041d5-1eae-5917-b348-0e5c57b41ed6",
     "e48012f4-a0a0-5dd9-b74a-6572aba7a69f",
     "cc63d856-0232-5456-8265-76e39d92fe17",
     "4cda8cf5-6bc3-5871-add7-7e177875e6dd",
     "933257ae-30eb-5969-883a-6768599f5175",
     "08771ace-d1df-52e4-9b92-ed4f4c73fc2d",
     "dbcf6615-2dba-5627-b517-2275c05a0ddd",
     "0919a68a-9065-5e5a-93bf-f5517d18d910",
     "6ec619e9-0f66-59ee-9401-b741adff1085",
     "7b4c5a34-3503-50d3-b187-29facc01a565",
     "517a6cc8-134a-528c-a2b0-6857883c8a78",
     "1166b47b-c0a0-5a7f-aa83-2aa382abc269",
     "e53e3d25-82e1-5ce3-b916-791d44b86aa5",
     "3a42756f-5422-5910-9511-2f9e2b9bddfe",
     "f71785fb-7c34-5ee1-bae6-cdef49df98db",
     "81ed9e4b-88cd-58e7-8489-fbd09560eb2d",
     "a68c5b32-da7e-527c-af1c-e5f2013b2073",
     "e89f7980-44c1-5c49-8d84-c3553160c546",
     "ef271ef4-eceb-53ac-8f80-49b02c425b7e",
     "1c72bdce-eae4-5373-876e-1b7557ee3664",
     "44c3ac94-bdee-5b5a-a89b-a82c3c890e7d",
     "2d81c2ea-9290-5574-94ac-e89c58d34231",
     "997c475d-e0c6-5819-94a8-c5301afec36f",
     "86ece28e-18d0-56a1-a20e-1c022d59dcb8",
     "7dea128d-34cc-5ad6-910e-a96190827e81",
     "331946a2-2cd8-5881-ae4f-d3c41147fc61",
     "e7cd9c84-9dbc-5005-8b62-390ec75fce4f",
     "dd297400-abc5-5915-b94e-1cec9c19815f",
     "80c26a77-120d-5395-a011-ccc11401ccfe",
     "b8cbda07-4e98-5f80-9558-c5e64cbde37b",
     "e3a866f3-80a8-55a7-be1a-c88a0dee9ea7",
     "dc6dc3f9-07da-5a5c-8ef8-a0d0ae8780af",
     "a37c632f-ba79-5e3d-999b-cdcf71ba975e",
     "177ef8d8-0eb4-564d-9421-23648b100ae8",
     "26cea7c3-bb5b-51f4-9c8f-fce123eed8ae",
     "b292369c-452b-54a0-8e3c-905d7fcfe30e",
     "57e3eca1-26be-56a2-a3fe-8e14c2b993f3",
     "be495868-6b22-54aa-be5a-f6b6ad4e41c6",
     "932b3f19-f30d-5d92-b193-fa7642db4b58",
     "7351fca6-e759-5fc1-a8d1-2603b4136414",
     "c0174ca0-492a-597f-8edf-fe2385e8c124",
     "fc281ce7-908d-5d14-a436-ce9ca6f41ba7",
     "eb978233-9f29-5773-b6e4-ea7adae9c242",
     "3f9f49e2-4d41-5d47-8eaf-c89dcbbdd540",
     "81c27e04-3af9-52e3-a71b-74aca674dffc",
     "1ec86399-0371-5878-a644-e2582c45a27a",
     "2575d39f-b818-5259-8f55-5403b293c979",
     "b16e82c3-b2ac-5c5d-81ea-cfad64cb8124",
     "a27ad615-1c53-57e1-a7a9-ab5619625ebd",
     "2f11fa66-0301-5c51-a93b-a9492340329f",
     "ccc25798-4988-5bfb-9588-f26b33c5dab7",
     "ccc25798-4988-5bfb-9588-f26b33c5dab7",
     "2e5315c4-44ff-5908-ab6d-f94cf6d7640d",
     "d16f9948-4c86-5ca8-a1ab-3c630d9d14cb",
     "b4fdd602-4e4a-5e14-9441-0c0d6ea0c50f",
     "ce8890eb-c00f-591e-a9f9-c4bec0ce2bd5",
     "0c690d17-28f7-51c6-b007-d5da79970071",
     "35aa80e2-0514-5248-acca-dbe94c49000b",
     "9bcf752d-99b5-5b8c-9521-bea7389d2861",
     "f11893bb-97e0-5482-a763-52fb1348379e",
     "9fdb99ec-edc4-5a3a-85b5-1f6012f589d1",
     "03a7dfac-322a-5595-9a4c-2a2fb1aa5454",
     "af8e102d-8883-5475-bc4a-5b3a75b98908",
     "59c53494-329f-5a69-bcc6-8485e2f5a615",
     "8e3b28d4-e006-5b7c-9170-e7c59150b8d3",
     "fe531a2c-5ad1-5e99-ad9f-b8995e888e52",
     "b277ba3f-359c-5933-96c8-eb84eebc149a",
     "d89d0eb3-b7b5-5eb6-a3b7-eb2705632cfc",
     "701a499b-7be9-5143-90d0-62a68721f7a4",
     "701a499b-7be9-5143-90d0-62a68721f7a4",
     "30e1572f-e5ee-5ae5-b574-0bc6f1be1b48",
     "cac463d7-195b-565a-a46e-b75ad19c388b",
     "3f5dd290-3c2a-5df3-bedb-5c45b596a0ee",
     "48978ae4-98be-52c1-96a9-12b4199a5603",
     "75fcdb05-13fc-56b4-a93b-87bbbfaf4027",
     "255a82bc-9053-5d9c-baa7-2213d8b48830",
     "255a82bc-9053-5d9c-baa7-2213d8b48830",
     "9202a94d-8667-5fbd-b32b-4a7004d8e0b4",
     "5df9a496-42e5-5a33-a5ed-c751b24670dc",
     "50c4a893-bc5c-5f20-b395-5075aea19bbc",
     "50c4a893-bc5c-5f20-b395-5075aea19bbc",
     "71596590-3258-5fca-9f7c-38341f754550",
     "d9339035-2bf0-5f4d-a5da-152f305a09df",
     "072c16cb-3b0d-546f-b940-819344a7add9",
     "dfb6a5a6-3302-5ba3-afb5-117e89da1590",
     "d406605d-f644-5ec8-b7ae-5a6a5fdd698a",
     "0a190f3e-ffc4-56a3-9330-e6b9f474d5b0",
     "0a190f3e-ffc4-56a3-9330-e6b9f474d5b0",
     "0a190f3e-ffc4-56a3-9330-e6b9f474d5b0",
     "0a190f3e-ffc4-56a3-9330-e6b9f474d5b0",
     "379197e8-8848-5ec7-a2f6-ed34fe5a0fe8",
     "379197e8-8848-5ec7-a2f6-ed34fe5a0fe8",
     "379197e8-8848-5ec7-a2f6-ed34fe5a0fe8",
     "379197e8-8848-5ec7-a2f6-ed34fe5a0fe8",
     "9f54b317-4cd2-5a8b-8d10-25a604e198ea",
     "9f54b317-4cd2-5a8b-8d10-25a604e198ea",
     "9f54b317-4cd2-5a8b-8d10-25a604e198ea",
     "9f54b317-4cd2-5a8b-8d10-25a604e198ea",
     "9f54b317-4cd2-5a8b-8d10-25a604e198ea",
     "9ad37c7c-ac81-52f7-bea4-4635e568df5e",
     "3962631a-b66b-53f1-9788-6e82544bba97",
     "3962631a-b66b-53f1-9788-6e82544bba97",
     "3962631a-b66b-53f1-9788-6e82544bba97",
     "298e4f1d-b33c-51f7-8f90-8c7b31181c1c",
     "b961f6eb-b146-5c5a-9247-fa722b16951f",
     "75a98743-200d-50a8-ad3a-515a5659105f",
     "d0e97161-574d-5907-a10d-3ca153290aac",
     "b00184cb-cb02-5aee-8e4b-25e95974299c",
     "e2a73f87-db59-5c98-9942-0de7abc72f04",
     "e2a73f87-db59-5c98-9942-0de7abc72f04",
     "18014190-777d-5035-b5b4-fa4e1acbd7f5",
     "1baa46ab-10dc-530b-85b4-3a5ccf32fab8",
     "2accfe75-3290-5e80-8121-92871015c44e",
     "c47d7565-e51a-515d-a385-e45796e8fda4",
     "a4835067-7800-5487-a063-5d87da4ee3f4",
     "e7bf6e96-657d-53b7-ab9d-5225c349fc7d",
     "4df7947a-4bb8-5883-987b-a5149e9ed35a",
     "4df7947a-4bb8-5883-987b-a5149e9ed35a",
     "8362bc99-9445-5623-8a54-b3f1250e86d9",
     "bfa5822d-b62e-5024-ad8b-4a9dd390d74a",
     "cae18fce-9acf-5736-a666-f9d404a60ab1",
     "cae18fce-9acf-5736-a666-f9d404a60ab1",
     "501b37b1-6a84-57d4-bd5c-8c470ae7514c",
     "bbd26eb2-efd0-5a1b-89f0-224b36ec9ad0",
     "67308fb9-169c-5c03-ad4f-838eae6c2743",
     "67308fb9-169c-5c03-ad4f-838eae6c2743",
     "b54ca7eb-d16f-5352-a48a-00e08534f6b9",
     "b54ca7eb-d16f-5352-a48a-00e08534f6b9",
     "b54ca7eb-d16f-5352-a48a-00e08534f6b9",
     "b54ca7eb-d16f-5352-a48a-00e08534f6b9",
     "06ac1ea5-35f1-56ed-9f62-1073b4ea3883",
     "7831d3cc-b1ea-5006-affa-1ac5dabd6fbe",
     "1c707e33-d80b-5b96-aa47-d3178fe2bc03",
     "d6e8ddac-cb74-5691-856c-13818ffde861",
     "d6e8ddac-cb74-5691-856c-13818ffde861",
     "d6e8ddac-cb74-5691-856c-13818ffde861"
    ],
    "raw_claim_count": 433,
    "independent_cluster_count": 1,
    "hearsay_only": false,
    "conflict_group_ids": [
     "7826d28e-8a45-5404-b7e2-e7eb657c53dd",
     "9466470d-e182-5845-b169-38e5504d331c",
     "61501800-573c-5e5a-8710-1a460c7d9ba4",
     "5893d51a-77fe-52a8-a2ee-2ec2d304b450",
     "38fe9d6d-d1f0-56c0-851a-3164794ea688",
     "5d3d4459-e2b3-5812-a09f-43d9cfc803fd",
     "4f45306d-8a7e-56b4-b4fb-096f4ef2d0f2",
     "de195a36-0f95-5e68-a45e-d6fd51ccbe1b"
    ]
   },
   "status": "DISPUTED",
   "confidence": 0.375,
   "method_version": "facts-rc0-1",
   "last_recalculated": "2026-10-06T03:08:01.742964"
  },
  "supporting_evidence": [],
  "contradicting_evidence": [],
  "source_count_raw": 433,
  "independent_source_clusters": 1,
  "hearsay_only": false,
  "conflict_groups": [
   "7826d28e-8a45-5404-b7e2-e7eb657c53dd",
   "9466470d-e182-5845-b169-38e5504d331c",
   "61501800-573c-5e5a-8710-1a460c7d9ba4",
   "5893d51a-77fe-52a8-a2ee-2ec2d304b450",
   "38fe9d6d-d1f0-56c0-851a-3164794ea688",
   "5d3d4459-e2b3-5812-a09f-43d9cfc803fd",
   "4f45306d-8a7e-56b4-b4fb-096f4ef2d0f2",
   "de195a36-0f95-5e68-a45e-d6fd51ccbe1b"
  ],
  "falsification_hooks": {
   "counterevidence_refs": [],
   "what_would_falsify": "an independent witness recording a different value, date or identity for the same topic"
  },
  "banner": "FactCandidate 是重建出的历史状态候选，不是来源原文"
 },
 "entities_head": [
  {
   "id": "4c405c2b-1022-5a4f-be26-51662e79e9d7",
   "type": "PERSON",
   "label": "黃衣稱",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "252c7b13-f483-5605-9e73-edbd1e6cc816",
   "type": "PERSON",
   "label": "夏四日",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "27d50efd-f400-5485-be84-d2bf801419df",
   "type": "PERSON",
   "label": "華道士",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "43a79046-4f64-5e33-9511-de2d07801e12",
   "type": "PERSON",
   "label": "張真人",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 2
  },
  {
   "id": "9c7f1fe9-1a39-5adb-ba44-b03e974d4cef",
   "type": "PERSON",
   "label": "何不往",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "d5bf766a-235d-53aa-ba3f-920d98ceeea3",
   "type": "PERSON",
   "label": "唐貞元",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "72b9eaed-3bfc-50a4-8cab-b68a2cdb3eda",
   "type": "PERSON",
   "label": "何如牟",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "f2194d48-ddd7-5ae9-b8dd-eccc0e83be2b",
   "type": "PERSON",
   "label": "方從哲",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 3
  },
  {
   "id": "973793aa-fa1e-5226-a5d0-a8bf78d170d9",
   "type": "PERSON",
   "label": "徐致詰",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "1d00bb23-d644-56e4-8d32-0ed416848c18",
   "type": "PERSON",
   "label": "何煩聖",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "bfe08d9a-7f59-5152-bfda-27d3f6ced5d8",
   "type": "PERSON",
   "label": "馬上拍",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "248ad346-365a-5e80-aff9-40f79f022d7f",
   "type": "PERSON",
   "label": "許事",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "a339fb65-ce07-584d-9e42-3aa074c3ebc7",
   "type": "PERSON",
   "label": "李維翰",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "bbbb6af9-2bda-5ef4-8e74-173aa229d01f",
   "type": "PERSON",
   "label": "李永芳",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 6
  },
  {
   "id": "2f465487-c8ef-58cd-b507-33f8057d4ac3",
   "type": "PERSON",
   "label": "張承允",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 2
  },
  {
   "id": "f0a11f33-7f1a-5658-bd92-43c5e1e3228f",
   "type": "PERSON",
   "label": "梁汝貴",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "02b09f05-775f-55a8-a6b5-c8e80597e481",
   "type": "PERSON",
   "label": "王曰",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 4
  },
  {
   "id": "1833ad74-4cee-5bae-83f7-48ffcceeae1b",
   "type": "PERSON",
   "label": "馬市",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "c062288a-a3fd-5fe6-a57b-312c4870f93d",
   "type": "PERSON",
   "label": "馬商",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "91519c7b-0124-57eb-a052-8fd6f487bb40",
   "type": "PERSON",
   "label": "馬五路",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "01c32b22-2730-5edd-be97-78b2676c668c",
   "type": "PERSON",
   "label": "馬商前",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "6f3a6ad0-bc43-572a-9a7a-def9d997d66a",
   "type": "PERSON",
   "label": "王統眾",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "707f2414-26dd-552a-9c2a-6ead4256d59a",
   "type": "PERSON",
   "label": "王引精",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "4e4de594-7ce8-5009-9184-d990ceff148e",
   "type": "PERSON",
   "label": "王為副",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "60914c8e-27fc-5929-97e5-5e1477e6e6e8",
   "type": "PERSON",
   "label": "張儒紳",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "12829d2a-0e94-5d15-82dd-87d5c47434f6",
   "type": "PERSON",
   "label": "夏月喜",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "7e0581b5-6988-5271-9cc6-019f1a00cb8e",
   "type": "PERSON",
   "label": "鄒儲賢",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "609978d0-975a-5821-b9f4-2eb12fcaad54",
   "type": "PERSON",
   "label": "張旆請",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "ca402c8b-10e9-55ed-8a41-e52bba364a58",
   "type": "PERSON",
   "label": "張總戒",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 2
  },
  {
   "id": "5d482631-bace-5dfc-9177-8d02f1247254",
   "type": "PERSON",
   "label": "張云",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "6dec5d0f-f415-57ab-a681-e8dd6c01af80",
   "type": "PERSON",
   "label": "何策禦",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "38fe280d-37b5-553d-a4b9-21ad201d835d",
   "type": "PERSON",
   "label": "高麗攻",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "f2abdcec-c7c4-5d42-a4d0-786787a61977",
   "type": "PERSON",
   "label": "馬林等",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "f341f056-6381-5bee-8164-4855f3169e16",
   "type": "PERSON",
   "label": "林等為",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "4554cff4-9811-5a2e-98ae-875233378c46",
   "type": "PERSON",
   "label": "楊經略",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "92fcfff7-4e26-55cd-9b40-dfe0190457ab",
   "type": "PERSON",
   "label": "李如柏",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 7
  },
  {
   "id": "a246e635-25df-5825-ade3-34f6a4f9a70d",
   "type": "PERSON",
   "label": "劉總戎",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 2
  },
  {
   "id": "912d1689-da86-5f05-a244-e896f34cf273",
   "type": "PERSON",
   "label": "馬五十",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "a9f8c2f2-c193-55e3-8348-18de74d3b75d",
   "type": "PERSON",
   "label": "曾見其",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 1
  },
  {
   "id": "6b15bea6-7db6-51b7-a20f-c486f3265b2f",
   "type": "PERSON",
   "label": "劉將軍",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null,
   "mentions": 3
  }
 ],
 "center_entity": {
  "id": "4c405c2b-1022-5a4f-be26-51662e79e9d7",
  "type": "PERSON",
  "label": "黃衣稱",
  "status": "CANDIDATE",
  "confidence": 0.55,
  "canonical_entity_id": null,
  "mentions": 1
 },
 "neighborhood": {
  "scope": "GLOBAL",
  "nodes": [
   {
    "node_id": "alias:6282bdd8-5b1b-5f8a-98c1-c74794989181",
    "label": "黃衣稱",
    "kind": "UNKNOWN",
    "entity_type": null,
    "evidence_refs": [],
    "status": null
   },
   {
    "node_id": "mention:647d923c-72bc-5612-a202-a674708603a2",
    "label": "MENTION",
    "kind": "UNKNOWN",
    "entity_type": null,
    "evidence_refs": [],
    "status": null
   },
   {
    "node_id": "entity:4c405c2b-1022-5a4f-be26-51662e79e9d7",
    "label": "黃衣稱",
    "kind": "UNKNOWN",
    "entity_type": "PERSON",
    "evidence_refs": [],
    "status": "CANDIDATE"
   },
   {
    "node_id": "entity:4c405c2b-1022-5a4f-be26-51662e79e9d7",
    "label": "黃衣稱",
    "kind": "UNKNOWN",
    "entity_type": "PERSON",
    "evidence_refs": [],
    "status": "CANDIDATE"
   }
  ],
  "edges": [
   {
    "edge_id": "alias:6282bdd8-5b1b-5f8a-98c1-c74794989181->entity:4c405c2b-1022-5a4f-be26-51662e79e9d7:HAS_ALIAS",
    "from": "alias:6282bdd8-5b1b-5f8a-98c1-c74794989181",
    "to": "entity:4c405c2b-1022-5a4f-be26-51662e79e9d7",
    "source": "alias:6282bdd8-5b1b-5f8a-98c1-c74794989181",
    "target": "entity:4c405c2b-1022-5a4f-be26-51662e79e9d7",
    "relation": "HAS_ALIAS",
    "edge_type": "HAS_ALIAS",
    "derived": true,
    "confidence": 1.0,
    "evidence": [
     {
      "evidence_id": "alias:6282bdd8-5b1b-5f8a-98c1-c74794989181"
     }
    ],
    "evidence_refs": [
     "alias:6282bdd8-5b1b-5f8a-98c1-c74794989181"
    ]
   },
   {
    "edge_id": "mention:647d923c-72bc-5612-a202-a674708603a2->entity:4c405c2b-1022-5a4f-be26-51662e79e9d7:MENTIONS",
    "from": "mention:647d923c-72bc-5612-a202-a674708603a2",
    "to": "entity:4c405c2b-1022-5a4f-be26-51662e79e9d7",
    "source": "mention:647d923c-72bc-5612-a202-a674708603a2",
    "target": "entity:4c405c2b-1022-5a4f-be26-51662e79e9d7",
    "relation": "MENTIONS",
    "edge_type": "MENTIONS",
    "derived": true,
    "confidence": 0.55,
    "evidence": [
     {
      "evidence_id": "location:4bdf4cf5-1ba8-599b-bef9-13eb6cceabb3"
     },
     {
      "evidence_id": "mention:647d923c-72bc-5612-a202-a674708603a2"
     }
    ],
    "evidence_refs": [
     "location:4bdf4cf5-1ba8-599b-bef9-13eb6cceabb3",
     "mention:647d923c-72bc-5612-a202-a674708603a2"
    ]
   }
  ],
  "node_count": 4,
  "edge_count": 2,
  "snapshot_status": "READY",
  "projection_engine": "NetworkXGraphProjection"
 },
 "entity_detail": {
  "entity": {
   "id": "4c405c2b-1022-5a4f-be26-51662e79e9d7",
   "type": "PERSON",
   "label": "黃衣稱",
   "status": "CANDIDATE",
   "confidence": 0.55,
   "canonical_entity_id": null
  },
  "aliases": [
   {
    "label": "黃衣稱",
    "type": "SURFACE"
   }
  ],
  "mentions": [
   {
    "id": "647d923c-72bc-5612-a202-a674708603a2",
    "surface": "黃衣稱",
    "location_id": "4bdf4cf5-1ba8-599b-bef9-13eb6cceabb3",
    "confidence": 0.55
   }
  ],
  "claims": [
   {
    "id": "fa04f636-47ae-5781-8fd8-3e383bfb8c4c",
    "predicate": "UNCLASSIFIED",
    "epistemic_status": "REPORTED",
    "location_id": "4bdf4cf5-1ba8-599b-bef9-13eb6cceabb3"
   },
   {
    "id": "8fb8b055-2de9-5906-9baf-d48ea2ef3f4e",
    "predicate": "UNCLASSIFIED",
    "epistemic_status": "REPORTED",
    "location_id": "4bdf4cf5-1ba8-599b-bef9-13eb6cceabb3"
   }
  ],
  "source_count_raw": 1,
  "source_count_independent": 1,
  "merge_split_audit": []
 },
 "variant_group": {
  "id": "aba4d8a6-c32e-58f4-a13b-d78c85a80d50",
  "locus": "147dfb45-6e02-52c7-869a-2f1d2831381d",
  "status": "POSSIBLE",
  "confidence": 0.87,
  "detection_method": "segment_alignment_char_diff_v1",
  "readings": {
   "group_id": "aba4d8a6-c32e-58f4-a13b-d78c85a80d50",
   "normalized_locus": "147dfb45-6e02-52c7-869a-2f1d2831381d",
   "readings": [
    {
     "source_location_id": "8252214e-240f-50b1-b861-1d9d2d2dca64",
     "variant_text": "|section=卷十三",
     "variant_type": "GENUINE_TEXTUAL_VARIANT",
     "confidence": 0.87,
     "version_id": "4fff7d4d-c840-4e27-9539-c1e6a2707752"
    },
    {
     "source_location_id": "395418fc-fdbd-5cc6-92a6-5b87ff3a5ee7",
     "variant_text": "|section=卷一",
     "variant_type": "GENUINE_TEXTUAL_VARIANT",
     "confidence": 0.87,
     "version_id": "f05f044b-94bf-486a-8714-23bb91e3279e"
    }
   ],
   "distinct_types": [
    "GENUINE_TEXTUAL_VARIANT"
   ]
  }
 },
 "dataset": {
  "sheets": [
   {
    "name": "worldbank_chn_population_1820_1900",
    "row_count": 66,
    "column_count": 9
   }
  ],
  "headers": [
   "country",
   "country_iso3",
   "year",
   "indicator_code",
   "indicator_name",
   "value",
   "unit",
   "definition",
   "source"
  ],
  "inferred_mapping": [
   {
    "variable": "country",
    "column_index": 0,
    "role": "place",
    "value_column": null,
    "time_column": null,
    "place_column": "country",
    "unit_column": null,
    "group_column": null,
    "definition_column": null,
    "observation_type": "UNKNOWN",
    "confidence": 0.95,
    "status": "INFERRED",
    "inferred_by": "header_synonym_v1"
   },
   {
    "variable": "country_iso3",
    "column_index": 1,
    "role": "place",
    "value_column": null,
    "time_column": null,
    "place_column": "country_iso3",
    "unit_column": null,
    "group_column": null,
    "definition_column": null,
    "observation_type": "UNKNOWN",
    "confidence": 0.7,
    "status": "INFERRED",
    "inferred_by": "header_synonym_v1"
   },
   {
    "variable": "year",
    "column_index": 2,
    "role": "time",
    "value_column": null,
    "time_column": "year",
    "place_column": null,
    "unit_column": null,
    "group_column": null,
    "definition_column": null,
    "observation_type": "UNKNOWN",
    "confidence": 0.95,
    "status": "INFERRED",
    "inferred_by": "header_synonym_v1"
   },
   {
    "variable": "indicator_code",
    "column_index": 3,
    "role": "variable",
    "value_column": null,
    "time_column": null,
    "place_column": null,
    "unit_column": null,
    "group_column": null,
    "definition_column": null,
    "observation_type": "UNKNOWN",
    "confidence": 0.7,
    "status": "INFERRED",
    "inferred_by": "header_synonym_v1"
   },
   {
    "variable": "indicator_name",
    "column_index": 4,
    "role": "variable",
    "value_column": null,
    "time_column": null,
    "place_column": null,
    "unit_column": null,
    "group_column": null,
    "definition_column": null,
    "observation_type": "UNKNOWN",
    "confidence": 0.7,
    "status": "INFERRED",
    "inferred_by": "header_synonym_v1"
   },
   {
    "variable": "value",
    "column_index": 5,
    "role": "value",
    "value_column": "value",
    "time_column": null,
    "place_column": null,
    "unit_column": null,
    "group_column": null,
    "definition_column": null,
    "observation_type": "ESTIMATE",
    "confidence": 0.95,
    "status": "INFERRED",
    "inferred_by": "header_synonym_v1"
   },
   {
    "variable": "unit",
    "column_index": 6,
    "role": "unit",
    "value_column": null,
    "time_column": null,
    "place_column": null,
    "unit_column": "unit",
    "group_column": null,
    "definition_column": null,
    "observation_type": "UNKNOWN",
    "confidence": 0.95,
    "status": "INFERRED",
    "inferred_by": "header_synonym_v1"
   },
   {
    "variable": "definition",
    "column_index": 7,
    "role": "definition",
    "value_column": null,
    "time_column": null,
    "place_column": null,
    "unit_column": null,
    "group_column": null,
    "definition_column": "definition",
    "observation_type": "UNKNOWN",
    "confidence": 0.95,
    "status": "INFERRED",
    "inferred_by": "header_synonym_v1"
   },
   {
    "variable": "source",
    "column_index": 8,
    "role": "source_note",
    "value_column": null,
    "time_column": null,
    "place_column": null,
    "unit_column": null,
    "group_column": null,
    "definition_column": null,
    "observation_type": "UNKNOWN",
    "confidence": 0.95,
    "status": "INFERRED",
    "inferred_by": "header_synonym_v1"
   }
  ],
  "layout": "long",
  "unresolved_headers": [],
  "observation_count": 66,
  "unresolved": {
   "time": 0,
   "place": 0,
   "unit": 0
  },
  "quality_report": [
   {
    "code": "ROW_COUNT",
    "message": "66 rows read",
    "rows_affected": 66
   }
  ]
 },
 "observations": [
  {
   "observation_id": "03d8c103-7005-5bff-b760-cbc2c747a438",
   "variable": "SP.POP.TOTL",
   "observation_type": "ESTIMATE",
   "original_value": "1317885000",
   "original_unit": "persons",
   "parsed_value": null,
   "parsed_unit": null,
   "parsed_range": null,
   "numeric_as_recorded": 1317885000,
   "conversion_status": "UNIT_RULE_ABSENT",
   "conversion_rule_id": null,
   "definition": "Total population as enumerated/estimated by the World Bank population estimates series",
   "time": {
    "date_id": null,
    "original_expression": "2007",
    "calendar_system": null,
    "reign_title": null,
    "reign_year": null,
    "normalized_start": "2007",
    "normalized_end": "2007",
    "conversion_rule_id": null,
    "rule_version": null,
    "confidence": 1.0,
    "status": "CONFIRMED",
    "uncertainty_note": null
   },
   "time_end": null,
   "place": "China",
   "place_unresolved": false,
   "group": null,
   "coverage": "Total population as enumerated/estimated by the World Bank population estimates series",
   "uncertainty_note": "figure is qualified as an approximation · 單位 persons 無換算規則，照原文記錄",
   "uncertainty": {
    "basis": "figure is qualified as an approximation",
    "declared_type": null,
    "parsed": true,
    "unit_conversion": {
     "status": "UNIT_RULE_ABSENT",
     "unit_original": "persons",
     "reason": "no conversion rule covers this unit; the value is reported in the unit the source used",
     "normalised_at": "2026-10-06T03:11:52.477201+00:00"
    }
   },
   "confidence": 0.85,
   "locator": {
    "source_version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "sheet": "worldbank_chn_population_1820_1900",
    "row": 19,
    "column": 5,
    "cell": "F20",
    "page": null
   },
   "sheet": "worldbank_chn_population_1820_1900",
   "cell_label": "F20",
   "source_title": "China total population 1820-1900 (WDI)",
   "source_language": "zh",
   "version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
   "unit_unresolved": true,
   "location_id": "1f444a07-e597-59ca-96ba-ff9fcb840d4f"
  },
  {
   "observation_id": "06c9a966-e132-534a-b24f-e72e4a58b25c",
   "variable": "SP.POP.TOTL",
   "observation_type": "ESTIMATE",
   "original_value": "900350000",
   "original_unit": "persons",
   "parsed_value": null,
   "parsed_unit": null,
   "parsed_range": null,
   "numeric_as_recorded": 900350000,
   "conversion_status": "UNIT_RULE_ABSENT",
   "conversion_rule_id": null,
   "definition": "Total population as enumerated/estimated by the World Bank population estimates series",
   "time": {
    "date_id": null,
    "original_expression": "1974",
    "calendar_system": null,
    "reign_title": null,
    "reign_year": null,
    "normalized_start": "1974",
    "normalized_end": "1974",
    "conversion_rule_id": null,
    "rule_version": null,
    "confidence": 1.0,
    "status": "CONFIRMED",
    "uncertainty_note": null
   },
   "time_end": null,
   "place": "China",
   "place_unresolved": false,
   "group": null,
   "coverage": "Total population as enumerated/estimated by the World Bank population estimates series",
   "uncertainty_note": "figure is qualified as an approximation · 單位 persons 無換算規則，照原文記錄",
   "uncertainty": {
    "basis": "figure is qualified as an approximation",
    "declared_type": null,
    "parsed": true,
    "unit_conversion": {
     "status": "UNIT_RULE_ABSENT",
     "unit_original": "persons",
     "reason": "no conversion rule covers this unit; the value is reported in the unit the source used",
     "normalised_at": "2026-10-06T03:11:52.480023+00:00"
    }
   },
   "confidence": 0.85,
   "locator": {
    "source_version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "sheet": "worldbank_chn_population_1820_1900",
    "row": 52,
    "column": 5,
    "cell": "F53",
    "page": null
   },
   "sheet": "worldbank_chn_population_1820_1900",
   "cell_label": "F53",
   "source_title": "China total population 1820-1900 (WDI)",
   "source_language": "zh",
   "version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
   "unit_unresolved": true,
   "location_id": "26aa54b9-c67b-507b-80f6-3fc7d490b4ae"
  },
  {
   "observation_id": "0e438191-1b76-58c7-a0f6-a786cd928ce6",
   "variable": "SP.POP.TOTL",
   "observation_type": "ESTIMATE",
   "original_value": "1118650000",
   "original_unit": "persons",
   "parsed_value": null,
   "parsed_unit": null,
   "parsed_range": null,
   "numeric_as_recorded": 1118650000,
   "conversion_status": "UNIT_RULE_ABSENT",
   "conversion_rule_id": null,
   "definition": "Total population as enumerated/estimated by the World Bank population estimates series",
   "time": {
    "date_id": null,
    "original_expression": "1989",
    "calendar_system": null,
    "reign_title": null,
    "reign_year": null,
    "normalized_start": "1989",
    "normalized_end": "1989",
    "conversion_rule_id": null,
    "rule_version": null,
    "confidence": 1.0,
    "status": "CONFIRMED",
    "uncertainty_note": null
   },
   "time_end": null,
   "place": "China",
   "place_unresolved": false,
   "group": null,
   "coverage": "Total population as enumerated/estimated by the World Bank population estimates series",
   "uncertainty_note": "figure is qualified as an approximation · 單位 persons 無換算規則，照原文記錄",
   "uncertainty": {
    "basis": "figure is qualified as an approximation",
    "declared_type": null,
    "parsed": true,
    "unit_conversion": {
     "status": "UNIT_RULE_ABSENT",
     "unit_original": "persons",
     "reason": "no conversion rule covers this unit; the value is reported in the unit the source used",
     "normalised_at": "2026-10-06T03:11:52.486505+00:00"
    }
   },
   "confidence": 0.85,
   "locator": {
    "source_version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "sheet": "worldbank_chn_population_1820_1900",
    "row": 37,
    "column": 5,
    "cell": "F38",
    "page": null
   },
   "sheet": "worldbank_chn_population_1820_1900",
   "cell_label": "F38",
   "source_title": "China total population 1820-1900 (WDI)",
   "source_language": "zh",
   "version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
   "unit_unresolved": true,
   "location_id": "3ea9b2c8-8a73-5665-924d-bd7bb86ae231"
  },
  {
   "observation_id": "1037eff3-be7b-530d-b02d-263bbbd5cf4a",
   "variable": "SP.POP.TOTL",
   "observation_type": "ESTIMATE",
   "original_value": "1410710000",
   "original_unit": "persons",
   "parsed_value": null,
   "parsed_unit": null,
   "parsed_range": null,
   "numeric_as_recorded": 1410710000,
   "conversion_status": "UNIT_RULE_ABSENT",
   "conversion_rule_id": null,
   "definition": "Total population as enumerated/estimated by the World Bank population estimates series",
   "time": {
    "date_id": null,
    "original_expression": "2023",
    "calendar_system": null,
    "reign_title": null,
    "reign_year": null,
    "normalized_start": "2023",
    "normalized_end": "2023",
    "conversion_rule_id": null,
    "rule_version": null,
    "confidence": 1.0,
    "status": "CONFIRMED",
    "uncertainty_note": null
   },
   "time_end": null,
   "place": "China",
   "place_unresolved": false,
   "group": null,
   "coverage": "Total population as enumerated/estimated by the World Bank population estimates series",
   "uncertainty_note": "figure is qualified as an approximation · 單位 persons 無換算規則，照原文記錄",
   "uncertainty": {
    "basis": "figure is qualified as an approximation",
    "declared_type": null,
    "parsed": true,
    "unit_conversion": {
     "status": "UNIT_RULE_ABSENT",
     "unit_original": "persons",
     "reason": "no conversion rule covers this unit; the value is reported in the unit the source used",
     "normalised_at": "2026-10-06T03:11:52.489271+00:00"
    }
   },
   "confidence": 0.85,
   "locator": {
    "source_version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "sheet": "worldbank_chn_population_1820_1900",
    "row": 3,
    "column": 5,
    "cell": "F4",
    "page": null
   },
   "sheet": "worldbank_chn_population_1820_1900",
   "cell_label": "F4",
   "source_title": "China total population 1820-1900 (WDI)",
   "source_language": "zh",
   "version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
   "unit_unresolved": true,
   "location_id": "5e9e810a-4a20-5684-b445-bd9ede01c6d0"
  },
  {
   "observation_id": "1828eaed-7fd3-550f-835e-18cc80b3c4d5",
   "variable": "SP.POP.TOTL",
   "observation_type": "ESTIMATE",
   "original_value": "1387790000",
   "original_unit": "persons",
   "parsed_value": null,
   "parsed_unit": null,
   "parsed_range": null,
   "numeric_as_recorded": 1387790000,
   "conversion_status": "UNIT_RULE_ABSENT",
   "conversion_rule_id": null,
   "definition": "Total population as enumerated/estimated by the World Bank population estimates series",
   "time": {
    "date_id": null,
    "original_expression": "2016",
    "calendar_system": null,
    "reign_title": null,
    "reign_year": null,
    "normalized_start": "2016",
    "normalized_end": "2016",
    "conversion_rule_id": null,
    "rule_version": null,
    "confidence": 1.0,
    "status": "CONFIRMED",
    "uncertainty_note": null
   },
   "time_end": null,
   "place": "China",
   "place_unresolved": false,
   "group": null,
   "coverage": "Total population as enumerated/estimated by the World Bank population estimates series",
   "uncertainty_note": "figure is qualified as an approximation · 單位 persons 無換算規則，照原文記錄",
   "uncertainty": {
    "basis": "figure is qualified as an approximation",
    "declared_type": null,
    "parsed": true,
    "unit_conversion": {
     "status": "UNIT_RULE_ABSENT",
     "unit_original": "persons",
     "reason": "no conversion rule covers this unit; the value is reported in the unit the source used",
     "normalised_at": "2026-10-06T03:11:52.492314+00:00"
    }
   },
   "confidence": 0.85,
   "locator": {
    "source_version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "sheet": "worldbank_chn_population_1820_1900",
    "row": 10,
    "column": 5,
    "cell": "F11",
    "page": null
   },
   "sheet": "worldbank_chn_population_1820_1900",
   "cell_label": "F11",
   "source_title": "China total population 1820-1900 (WDI)",
   "source_language": "zh",
   "version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
   "unit_unresolved": true,
   "location_id": "7a6bccbb-7f0f-5311-8a1a-9641b9cfbf23"
  },
  {
   "observation_id": "19c67885-8865-571e-9958-52ea6896f0d0",
   "variable": "SP.POP.TOTL",
   "observation_type": "ESTIMATE",
   "original_value": "930685000",
   "original_unit": "persons",
   "parsed_value": null,
   "parsed_unit": null,
   "parsed_range": null,
   "numeric_as_recorded": 930685000,
   "conversion_status": "UNIT_RULE_ABSENT",
   "conversion_rule_id": null,
   "definition": "Total population as enumerated/estimated by the World Bank population estimates series",
   "time": {
    "date_id": null,
    "original_expression": "1976",
    "calendar_system": null,
    "reign_title": null,
    "reign_year": null,
    "normalized_start": "1976",
    "normalized_end": "1976",
    "conversion_rule_id": null,
    "rule_version": null,
    "confidence": 1.0,
    "status": "CONFIRMED",
    "uncertainty_note": null
   },
   "time_end": null,
   "place": "China",
   "place_unresolved": false,
   "group": null,
   "coverage": "Total population as enumerated/estimated by the World Bank population estimates series",
   "uncertainty_note": "figure is qualified as an approximation · 單位 persons 無換算規則，照原文記錄",
   "uncertainty": {
    "basis": "figure is qualified as an approximation",
    "declared_type": null,
    "parsed": true,
    "unit_conversion": {
     "status": "UNIT_RULE_ABSENT",
     "unit_original": "persons",
     "reason": "no conversion rule covers this unit; the value is reported in the unit the source used",
     "normalised_at": "2026-10-06T03:11:52.487019+00:00"
    }
   },
   "confidence": 0.85,
   "locator": {
    "source_version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "sheet": "worldbank_chn_population_1820_1900",
    "row": 50,
    "column": 5,
    "cell": "F51",
    "page": null
   },
   "sheet": "worldbank_chn_population_1820_1900",
   "cell_label": "F51",
   "source_title": "China total population 1820-1900 (WDI)",
   "source_language": "zh",
   "version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
   "unit_unresolved": true,
   "location_id": "420ad193-e030-5ba1-bb0a-d329e84daf09"
  },
  {
   "observation_id": "1dcf053c-2560-5dba-9423-6915ea32267c",
   "variable": "SP.POP.TOTL",
   "observation_type": "ESTIMATE",
   "original_value": "943455000",
   "original_unit": "persons",
   "parsed_value": null,
   "parsed_unit": null,
   "parsed_range": null,
   "numeric_as_recorded": 943455000,
   "conversion_status": "UNIT_RULE_ABSENT",
   "conversion_rule_id": null,
   "definition": "Total population as enumerated/estimated by the World Bank population estimates series",
   "time": {
    "date_id": null,
    "original_expression": "1977",
    "calendar_system": null,
    "reign_title": null,
    "reign_year": null,
    "normalized_start": "1977",
    "normalized_end": "1977",
    "conversion_rule_id": null,
    "rule_version": null,
    "confidence": 1.0,
    "status": "CONFIRMED",
    "uncertainty_note": null
   },
   "time_end": null,
   "place": "China",
   "place_unresolved": false,
   "group": null,
   "coverage": "Total population as enumerated/estimated by the World Bank population estimates series",
   "uncertainty_note": "figure is qualified as an approximation · 單位 persons 無換算規則，照原文記錄",
   "uncertainty": {
    "basis": "figure is qualified as an approximation",
    "declared_type": null,
    "parsed": true,
    "unit_conversion": {
     "status": "UNIT_RULE_ABSENT",
     "unit_original": "persons",
     "reason": "no conversion rule covers this unit; the value is reported in the unit the source used",
     "normalised_at": "2026-10-06T03:11:52.518582+00:00"
    }
   },
   "confidence": 0.85,
   "locator": {
    "source_version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "sheet": "worldbank_chn_population_1820_1900",
    "row": 49,
    "column": 5,
    "cell": "F50",
    "page": null
   },
   "sheet": "worldbank_chn_population_1820_1900",
   "cell_label": "F50",
   "source_title": "China total population 1820-1900 (WDI)",
   "source_language": "zh",
   "version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
   "unit_unresolved": true,
   "location_id": "fed64b5b-f4e9-52f2-ae2a-9b3e5b9b52bb"
  },
  {
   "observation_id": "212a1dff-9783-57e3-b2e6-e8335f385e55",
   "variable": "SP.POP.TOTL",
   "observation_type": "ESTIMATE",
   "original_value": "796025000",
   "original_unit": "persons",
   "parsed_value": null,
   "parsed_unit": null,
   "parsed_range": null,
   "numeric_as_recorded": 796025000,
   "conversion_status": "UNIT_RULE_ABSENT",
   "conversion_rule_id": null,
   "definition": "Total population as enumerated/estimated by the World Bank population estimates series",
   "time": {
    "date_id": null,
    "original_expression": "1969",
    "calendar_system": null,
    "reign_title": null,
    "reign_year": null,
    "normalized_start": "1969",
    "normalized_end": "1969",
    "conversion_rule_id": null,
    "rule_version": null,
    "confidence": 1.0,
    "status": "CONFIRMED",
    "uncertainty_note": null
   },
   "time_end": null,
   "place": "China",
   "place_unresolved": false,
   "group": null,
   "coverage": "Total population as enumerated/estimated by the World Bank population estimates series",
   "uncertainty_note": "figure is qualified as an approximation · 單位 persons 無換算規則，照原文記錄",
   "uncertainty": {
    "basis": "figure is qualified as an approximation",
    "declared_type": null,
    "parsed": true,
    "unit_conversion": {
     "status": "UNIT_RULE_ABSENT",
     "unit_original": "persons",
     "reason": "no conversion rule covers this unit; the value is reported in the unit the source used",
     "normalised_at": "2026-10-06T03:11:52.493498+00:00"
    }
   },
   "confidence": 0.85,
   "locator": {
    "source_version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
    "sheet": "worldbank_chn_population_1820_1900",
    "row": 57,
    "column": 5,
    "cell": "F58",
    "page": null
   },
   "sheet": "worldbank_chn_population_1820_1900",
   "cell_label": "F58",
   "source_title": "China total population 1820-1900 (WDI)",
   "source_language": "zh",
   "version_id": "79ac7563-4686-44de-a8f5-f394fcf99623",
   "unit_unresolved": true,
   "location_id": "7d925dcc-3a78-59f1-ba50-73ff75bc6827"
  }
 ]
};
# RC0 v1.7 Self Audit Protocol

AUDITOR ROLE must use:
- clean worktree
- fresh dependency environment
- fresh DB
- separate Workspace
- fresh real-source import

## Mandatory adversarial suite

1. Same name, two different persons
2. One person, multiple aliases
3. Same event, different dates
4. Same army, different numbers
5. “heard that / rumored” extracted as asserted
6. Invalid JSON
7. OCR “三万” misrecognized as “五万”
8. Two real source versions with genuine different text
9. Source B copies A; evidence independence must not double
10. MERGE then SPLIT
11. local-only source cloud leakage attempt
12. delete derived/rebuild
13. parser/model upgrade stale propagation
14. DB move to Chinese non-system path
15. drive disappears
16. relocation failure, old DB remains
17. registered population imported; must stay ADMINISTRATIVE observation
18. climate proxy imported; must stay PROXY
19. XLSX SourceLocation resolves to sheet/cell
20. graph cache deletion does not delete truth data
21. Ollama with two installed models: task-specific switching
22. OpenAI-compatible test provider: discovery/manual model
23. LOCAL_ONLY source attempts cloud route
24. primary model unavailable → valid local/privacy-safe fallback
25. model change → old derived version remains auditable
26. budget exceeded → cloud request blocked
27. capability mismatch (vision task on text-only model) blocked before call
28. official API provider search returns normalized candidates
29. RIGHTS_UNKNOWN cannot auto-download
30. same item from two aggregators deduplicates without losing provenance
31. restricted/login resource remains DISCOVERY_ONLY
32. 429 rate-limit path backs off
33. official API exists: HTML scraping path must not be primary
34. one permitted official resource downloads into Source Vault with provenance
35. Source Gap Search queries both confirming and contradicting evidence candidates
36. 崇祯年号/农历/干支转换保留原始日期
37. 同一单位在不同时间/地点 conversion rule 不被全局固定
38. Translation-derived Claim can trace to original layer
39. competing hypotheses retain supporting and contradicting evidence
40. model upgrade runs Golden regression before promotion
41. low Evidence Coverage lowers certainty / creates SourceGap
42. OCR correction does not mutate original or become false textual variant
43. two ResearchRuns can explain why conclusions changed

## Real-data gate

Auditor must verify `RC0_REAL_WORLD_RUN_REPORT.md`.

If real narrative / OCR / structured / cross-source is missing:
- `SELF_AUDIT=BLOCKED_EXTERNAL`
- never PASS

## Repair loop

FAIL → IMPLEMENTER → fix → clean audit.

Final:
`SELF_AUDIT=PASS`
only when all CORE/HARD Gates pass.

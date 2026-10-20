/* Shared real-data extraction + Knowledge Sphere geometry for the five directions.
   Visual language lives in each vN.html; this file only prepares truth. */
(function () {
  const D = window.HISTORA_DATA;
  const num = (v, d) => (v === null || v === undefined || v === '' ? (d === undefined ? null : d) : v);
  const short = (s, n) => { s = String(s || ''); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
  const id4 = (s) => String(s || '').slice(0, 8);

  // ---------- corpus truth (never invented) ----------
  const T = D.graph_meta.truth_counts || {};
  const corpus = {
    sources: T.sources, source_versions: T.source_versions, locations: T.source_locations,
    claims: T.claims, evidence: T.evidence, observations: T.observations,
    entities: T.entities, mentions: T.entity_mentions, events: T.event_candidates,
    facts: T.fact_candidates, relations: T.source_relations, deps: T.dependency_edges,
    audit: T.audit_events, graph_nodes: D.graph_meta.node_count, graph_edges: D.graph_meta.edge_count,
    engine: D.graph_meta.projection_engine, snapshot: D.graph_meta.snapshot_status,
    rebuilt: D.graph_meta.derived_at, coverage_cells: D.coverage.total,
    timeline_total: D.timeline.total, timeline_dropped: D.timeline.unresolved_dropped,
  };

  const question = D.question;
  const fac = D.fac_detail || D.fact_detail;
  const infl = {
    id: fac.fact.id, subject: fac.fact.subject, predicate: fac.fact.predicate,
    status: fac.fact.status, confidence: fac.fact.confidence,
    raw: fac.source_count_raw, indep: fac.independent_source_clusters,
    hearsay: fac.hearsay_only, conflicts: (fac.conflict_groups || []).length,
    values: ((fac.fact.object || {}).candidate_values || []).slice(0, 10),
    falsify: (fac.falsification_hooks || {}).what_would_falsify,
  };

  const paper = D.paper || {};
  const claim = (D.claims_relevant && D.claims_relevant[0]) || D.claims_any[0] || {};
  const cd = D.claim_detail || {};
  const harv = D.facsimile || {};
  const boxes = [];
  (harv.locations || []).forEach((l) => {
    ((l.locator || {}).ocr_boxes || []).forEach((b) => boxes.push({
      loc: l.id, page: (l.locator || {}).source_pdf_page, text: b.text,
      bbox: b.bbox, conf: b.confidence, gran: (l.locator || {}).granularity,
    }));
  });
  const ocrLines = (harv.ocr_lines || []).map((l) => ({
    id: l.id, type: l.type, text: l.content, conf: l.confidence,
    gen: l.generated_by, parent: l.parent_layer_id, loc: l.location_id, script: l.script,
  }));

  const versions = (D.sources || []).map((s) => ({
    sid: s.source_id, vid: s.source_version_id,
    title: s.title, type: s.source_type, lang: s.language, sha: s.sha256,
    privacy: s.privacy_class, license: s.license, counts: s.counts,
    auth: s.authenticity_status, indep: s.independence_status, created: s.created_at,
  }));

  const genealogy = harv.genealogy || paper.genealogy || {};

  // ---------- sphere population: nodes exist only because the API says so ----------
  // shells: 0 question | 1 hypotheses | 2 world objects | 3 claims | 4 source versions
  const nodes = [];
  const byId = {};
  function add(n) { if (!byId[n.id]) { byId[n.id] = n; nodes.push(n); } return n; }

  if (question) add({ id: 'q:' + question.id, label: question.question, shell: 0,
    kind: 'QUESTION', status: question.status, scope: question.scope });

  // shell 2: entities + fact candidates + timeline-anchored items
  (D.entities_head || []).slice(0, 26).forEach((e) => add({
    id: 'entity:' + e.id, label: e.label, shell: 2, kind: 'ENTITY',
    entity_type: e.type, status: e.status, conf: e.confidence, mentions: (e.mentions || []).length,
  }));
  (D.facts_head || []).slice(0, 12).forEach((f) => add({
    id: 'fact:' + f.id, label: short((f.subject || '') + ' ' + (f.predicate || ''), 22),
    shell: 2, kind: 'FACT', status: f.status, conf: f.confidence,
    raw: f.raw_source_count, indep: f.independent_cluster_count,
  }));
  (D.timeline_head || []).forEach((t) => add({
    id: t.kind.toLowerCase() + ':' + t.ref_id, label: t.label, shell: 2,
    kind: t.kind, status: t.time_status, year: t.year,
    original_time: t.original_time, place: t.place, loc: t.location_id, vid: t.version_id,
    claims: t.claim_count, unresolved: !t.year,
  }));

  // shell 3: claims (what a source asserts)
  (D.claims_relevant || []).slice(0, 26).forEach((c) => add({
    id: 'claim:' + c.claim_id, label: short(c.text, 26), shell: 3, kind: 'CLAIM',
    status: c.epistemic_status, conf: c.confidence, predicate: c.predicate,
    vid: c.source_version_id, loc: c.location_id, src: c.source_title,
  }));

  // shell 4: the witnesses
  versions.forEach((v) => add({
    id: 'version:' + v.vid, label: short(v.title, 24), shell: 4, kind: 'SOURCE_VERSION',
    status: v.type, vtype: v.type, claims: (v.counts || {}).claims,
    segments: (v.counts || {}).segments, indep: v.indep, auth: v.auth,
  }));

  // ---------- edges: only relations the payloads actually carry ----------
  const edges = [];
  const seen = {};
  function link(a, b, rel, extra) {
    if (!byId[a] || !byId[b]) return;
    const k = a + '>' + b + '>' + rel;
    if (seen[k]) return; seen[k] = 1;
    edges.push(Object.assign({ from: a, to: b, relation: rel }, extra || {}));
  }
  nodes.filter((n) => n.shell === 3).forEach((n) => {
    if (n.vid) link(n.id, 'version:' + n.vid, 'SOURCED_FROM_VERSION');
    if (n.loc) link(n.id, 'loc:' + n.loc, 'ATTESTED_AT');
  });
  nodes.filter((n) => n.kind === 'CLAIM' || n.kind === 'EVENT').forEach((n) => {
    if (n.vid) link(n.id, 'version:' + n.vid, 'LOCATED_IN_VERSION');
  });
  (D.neighborhood ? D.neighborhood.edges : []).forEach((e) => {
    const a = e.from || e.source, b = e.to || e.target;
    if (byId[a] && byId[b]) link(a, b, e.relation, { conf: e.confidence });
  });
  // the real selected claim + its evidence object
  if (cd.claim) {
    const cidn = add({ id: 'claim:' + cd.claim.id, label: short(cd.claim.quote || cd.claim.text, 26),
      shell: 3, kind: 'CLAIM', status: cd.claim.epistemic_status || claim.epistemic_status,
      predicate: cd.claim.predicate, selected: true });
    if (cd.source && cd.source.version_id) link(cidn.id, 'version:' + cd.source.version_id, 'SOURCED_FROM_VERSION');
    (cd.evidence || []).forEach((ev) => add({
      id: 'evidence:' + ev.id, label: ev.type, shell: 3.5, kind: 'EVIDENCE',
      status: ev.type, conf: ev.confidence,
    }) && link(cidn.id, 'evidence:' + ev.id, ev.type === 'CONTRADICTS' ? 'CONTRADICTS' : 'SUPPORTS_CLAIM',
      { conf: ev.confidence }));
  }

  const relationFamilies = {};
  edges.forEach((e) => { relationFamilies[e.relation] = (relationFamilies[e.relation] || 0) + 1; });

  // ---------- projection: unit sphere, pole = time, longitude = place ----------
  // Renderers scale by their own radius, so every direction gets the same truth.
  // Items with no resolvable time are NOT hidden: they sit on a marked band.
  const timed = nodes.filter((n) => typeof n.year === 'number' && isFinite(n.year));
  const yrs = timed.map((n) => n.year);
  const yMin = yrs.length ? Math.min.apply(null, yrs) : 1600;
  const yMax = yrs.length ? Math.max.apply(null, yrs) : 1650;

  function place(n) {
    if (n.place) return n.place;
    if (n.scope && n.scope.place) return String(n.scope.place).split('/')[0];
    if (n.src) return String(n.src).slice(0, 12);
    if (n.label && /[\u4e00-\u9fff]/.test(n.label) && n.kind === 'SOURCE_VERSION') {
      return String(n.label).slice(0, 8);
    }
    return null;
  }
  const SHELL_R = [0, 0.2, 0.44, 0.7, 0.95, 0.82];
  const placeKeys = {};
  nodes.forEach((n) => { const p = place(n); if (p) placeKeys[p] = (placeKeys[p] || 0) + 1; });
  const placeOrder = Object.keys(placeKeys).sort((a, b) => placeKeys[b] - placeKeys[a] || (a < b ? -1 : 1));
  const placeAngle = {};
  placeOrder.forEach((p, i) => { placeAngle[p] = (i / Math.max(1, placeOrder.length)) * Math.PI * 2; });
  // stable hash -> longitude, so unlocated nodes spread instead of stacking at 0
  function hashLon(id) {
    let h = 2166136261;
    for (let i = 0; i < id.length; i++) { h ^= id.charCodeAt(i); h = (h * 16777619) >>> 0; }
    return (h % 10000) / 10000 * Math.PI * 2;
  }

  let seq = 0;
  function project(n) {
    const shell = Math.max(0, Math.min(5, Math.round(n.shell)));
    const R = SHELL_R[shell];
    const id = n.id + '#' + (seq++);
    if (shell === 0) return { x: 0, y: 0, z: 0, R: 0, lat: 0, lon: 0, band: 'question', id: id };
    const hasTime = typeof n.year === 'number' && isFinite(n.year);
    const p = place(n);
    let lat, lon, band;
    if (hasTime) {
      lat = ((n.year - yMin) / Math.max(1, yMax - yMin) - 0.5) * 1.62;
      band = 'timed';
    } else if (n.kind === 'SOURCE_VERSION') {
      lat = -0.06 + (hashLon(id) / 6.283) * 0.12; band = 'witness';
    } else {
      // undated: a *band* with thickness, not a hidden pile — you can see how
      // much of the corpus has no resolvable time
      lat = 0.54 + (hashLon(id + n.kind) / 6.283) * 0.36; band = 'undated';
    }
    lon = p ? placeAngle[p] : hashLon(id);
    if (!p) band = band === 'undated' ? 'undated-unlocated' : band;
    const cl = Math.cos(lat);
    return { x: R * cl * Math.cos(lon), y: Math.sin(lat) * 0.94, z: R * cl * Math.sin(lon),
      R: R, lat: lat, lon: lon, band: band, id: id };
  }

  const bands = {};
  nodes.forEach((n) => { const b = project(n).band; bands[b] = (bands[b] || 0) + 1; });

  // ---------- coverage diagnosis (what the cells actually say) ----------
  const cc = (D.coverage.cells) || [];
  const covDiag = {
    cells: cc.length,
    dimensions: Object.keys(cc.reduce((a, c) => { a[(c.dimensions || {}).dimension] = 1; return a; }, {})),
    families: Object.keys(cc.reduce((a, c) => { ((c.dimensions || {}).evidence_families || []).forEach(f => a[f] = 1); return a; }, {})),
    types: Object.keys(cc.reduce((a, c) => { ((c.dimensions || {}).source_types || []).forEach(f => a[f] = 1); return a; }, {})),
    unresolvedTime: cc.filter(c => String((c.dimensions || {}).bucket || '').indexOf('UNRESOLVED_TIME') >= 0).length,
    unresolvedPlace: cc.filter(c => String((c.dimensions || {}).bucket || '').indexOf('UNRESOLVED_PLACE') >= 0).length,
    maxRaw: cc.reduce((m, c) => Math.max(m, c.source_count_raw || 0), 0),
    maxIndep: cc.reduce((m, c) => Math.max(m, c.source_count_independent || 0), 0),
    sampleBuckets: cc.slice(0, 6).map(c => (c.dimensions || {}).bucket),
  };

  window.HISTORA_VIEW = {
    D: D, corpus: corpus, question: question, infl: infl, claim: claim, cd: cd,
    claims_relevant: D.claims_relevant, claims_any: D.claims_any, facts_head: D.facts_head,
    covDiag: covDiag,
    paper: paper, harv: harv, boxes: boxes, ocrLines: ocrLines, versions: versions,
    genealogy: genealogy, nodes: nodes, edges: edges, byId: byId,
    relationFamilies: relationFamilies, coverage: D.coverage, gaps: D.gaps,
    runs: D.runs, derived: D.derived_layers, modules: D.modules, storage: D.storage,
    conflicts: D.conflicts_head, variants: D.variant_group, entities: D.entities_head,
    acq: D.acq, memory: D.memory_sample, timeline: D.timeline_head,
    obs: D.observations, dataset: D.dataset, clusters: (D.clusters || {}).clusters || [],
    yMin: yMin, yMax: yMax, placeOrder: placeOrder, places: placeKeys, place: place,
    project: project, bands: bands, SHELL_R: SHELL_R, hashLon: hashLon,
    num: num, short: short, id4: id4,
    counts: { nodes: nodes.length, edges: edges.length, timed: timed.length,
      unresolved: nodes.length - timed.length },
  };
})();

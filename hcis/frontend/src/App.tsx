import { Suspense, lazy } from "react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import { ApiError } from "./types";
import { api, IS_MOCK, MOCK_STORAGE } from "./api/client";
import { useResource } from "./hooks";
import { Chip, ErrorState, Loading, PageHead } from "./ui";
import { FirstRun, Recovery } from "./pages/Workspace";
import Home from "./pages/Home";

const Sources = lazy(() => import("./pages/Sources"));
const DatasetList = lazy(() => import("./pages/DatasetList"));
const DatasetReader = lazy(() => import("./pages/DatasetReader"));
const Reader = lazy(() => import("./pages/Reader"));
const Jobs = lazy(() => import("./pages/Jobs"));
const Entities = lazy(() => import("./pages/Entities"));
const EntityDetail = lazy(() => import("./pages/EntityDetail"));
const Events = lazy(() => import("./pages/Events"));
const EventDetail = lazy(() => import("./pages/EventDetail"));
const Claims = lazy(() => import("./pages/Claims"));
const ClaimDetail = lazy(() => import("./pages/ClaimDetail"));
const FactCandidateDetail = lazy(() => import("./pages/FactCandidateDetail"));
const Conflicts = lazy(() => import("./pages/Conflicts"));
const ConflictDetail = lazy(() => import("./pages/ConflictDetail"));
const Timeline = lazy(() => import("./pages/Timeline"));
const Graph = lazy(() => import("./pages/Graph"));
const Research = lazy(() => import("./pages/Research"));
const Acquisition = lazy(() => import("./pages/Acquisition"));
const Audit = lazy(() => import("./pages/Audit"));
const Settings = lazy(() => import("./pages/Settings"));
const Models = lazy(() => import("./pages/Models"));

/** The 13 frozen navigation sections (spec 09). Source Acquisition is the additional
 *  nav block mandated by spec 09 §Source Acquisition + spec 24 §14, kept visually
 *  separate so the frozen list stays exactly 13. */
const NAV: { n: number; to: string; label: string }[] = [
  { n: 1, to: "/", label: "首页" },
  { n: 2, to: "/sources", label: "史料库" },
  { n: 3, to: "/datasets", label: "数据集" },
  { n: 4, to: "/jobs", label: "处理任务" },
  { n: 5, to: "/entities", label: "人物与实体" },
  { n: 6, to: "/events", label: "事件" },
  { n: 7, to: "/claims", label: "Claims & Evidence" },
  { n: 8, to: "/conflicts", label: "冲突与异文" },
  { n: 9, to: "/timeline", label: "时间线" },
  { n: 10, to: "/graph", label: "图谱" },
  { n: 11, to: "/research", label: "搜索 / 研究" },
  { n: 12, to: "/audit", label: "审计" },
  { n: 13, to: "/settings", label: "设置" },
];

function Nav() {
  const loc = useLocation();
  const is = (to: string) => (to === "/" ? loc.pathname === "/" : loc.pathname === to || loc.pathname.startsWith(`${to}/`));
  return (
    <nav className="nav" aria-label="主导航">
      <div className="brand">HCIS <small>RC0 · 历史因果情报系统</small></div>
      <div className="nav-group">证据优先 Evidence First</div>
      {NAV.map((x) => (
        <Link key={x.n} to={x.to} className={is(x.to) ? "active" : ""}>
          <span className="num">{x.n}</span><span>{x.label}</span>
        </Link>
      ))}
      <div className="nav-group">采集（扩展导航块）</div>
      <Link to="/acquisition" className={is("/acquisition") ? "active" : ""}><span className="num">+</span><span>史料采集</span></Link>
      <div className="spacer" />
      <div className="small muted" style={{ padding: "8px" }}>
        {IS_MOCK ? <Chip value="FIXTURE UI" tone="unknown" label="FIXTURE UI（非真实数据）" /> : <Chip value="LIVE" tone="ok" label="backend 127.0.0.1:8765" />}
      </div>
    </nav>
  );
}

function Shell({ storage }: { storage: import("./types").StorageStatus }) {
  const loc = useLocation();
  return (
    <div className="app">
      <Nav />
      <div className="main">
        <div className="topbar">
          <span className="crumbs mono">{loc.pathname}</span>
          <span className="spacer" />
          <Chip value={storage.state} tone={storage.state === "OK" ? "ok" : storage.state === "NOT_INITIALIZED" ? "muted" : "bad"} label={`STORAGE ${storage.state}`} />
          <span className="mono small muted">{storage.workspace_root ?? "—"}</span>
          <Link className="btn sm" to="/settings#storage">工作区</Link>
        </div>
        <div className="scroll">
          <Suspense fallback={<Loading />}>
            <Routes>
              <Route path="/" element={<Home storage={storage} />} />
              <Route path="/sources" element={<Sources />} />
              <Route path="/sources/:sourceId" element={<Sources />} />
              <Route path="/reader/:versionId" element={<Reader />} />
              <Route path="/datasets" element={<DatasetList />} />
              <Route path="/datasets/:versionId" element={<DatasetReader />} />
              <Route path="/jobs" element={<Jobs />} />
              <Route path="/jobs/:jobId" element={<Jobs />} />
              <Route path="/entities" element={<Entities />} />
              <Route path="/entities/:entityId" element={<EntityDetail />} />
              <Route path="/events" element={<Events />} />
              <Route path="/events/:eventId" element={<EventDetail />} />
              <Route path="/claims" element={<Claims />} />
              <Route path="/claims/:claimId" element={<ClaimDetail />} />
              <Route path="/facts/:factId" element={<FactCandidateDetail />} />
              <Route path="/conflicts" element={<Conflicts />} />
              <Route path="/conflicts/:conflictId" element={<ConflictDetail />} />
              <Route path="/timeline" element={<Timeline />} />
              <Route path="/graph" element={<Graph />} />
              <Route path="/research" element={<Research />} />
              <Route path="/acquisition" element={<Acquisition />} />
              <Route path="/audit" element={<Audit />} />
              <Route path="/settings" element={<Settings storage={storage} />} />
              <Route path="/settings/models" element={<Models />} />
              <Route path="*" element={<NotFound />} />
            </Routes>
          </Suspense>
        </div>
      </div>
    </div>
  );
}

function NotFound() {
  return <PageHead title="404 未找到路由" sub={<span>此路径未实现。返回<Link to="/">首页</Link>。</span>} />;
}

/** Boot gate: the app never renders an empty library when storage is broken. */
export default function App() {
  const st = useResource(() => api.storageStatus(), []);

  if (st.loading) {
    return <div className="gate"><div className="box"><Loading label="正在校验工作区 storage status…" /></div></div>;
  }

  if (st.error) {
    return (
      <div className="gate">
        <div className="box stack">
          <PageHead title="HCIS 无法启动工作区" sub="后端存储状态不可读取。应用不会显示成「空库」——这是明确的故障屏。" />
          <ErrorState error={st.error} onRetry={st.reload} />
          {IS_MOCK && <div className="small muted">当前为 fixture 模式（VITE_HCIS_MOCK_STORAGE={MOCK_STORAGE}）。</div>}
        </div>
      </div>
    );
  }

  const storage = st.data!;
  if (storage.state === "NOT_INITIALIZED") return <FirstRun onDone={st.reload} />;
  if (storage.state === "STORAGE_UNAVAILABLE") return <Recovery storage={storage} onRetry={st.reload} />;

  return <Shell storage={storage} />;
}

export function ApiErrorNote({ error }: { error: ApiError | unknown }) {
  return <ErrorState error={error} />;
}

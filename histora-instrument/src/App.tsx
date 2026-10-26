import type { ComponentType } from 'react';
import { BrowserRouter, Route, Routes, useParams } from 'react-router-dom';
import { TooltipProvider } from '@/components/ui/tooltip';
import { AppShell } from '@/flows/shell/AppShell';
import { ModelControlPage, ToolStub } from '@/flows/tools/ToolPages';
import { ObjectDetail } from '@/flows/object/ObjectDetail';
import { Reader } from '@/flows/reader/Reader';
import { RQWorkspace } from '@/flows/rq/RQWorkspace';
import { SphereHome } from '@/flows/sphere/SphereHome';
import { Conflicts, Coverage, Entities, Timeline } from '@/flows/views/Views';

import { AcquisitionPage, AuditPage, GoldenPage, RunsPage, StoragePage } from '@/flows/tools/Pages';

const TOOL_PAGES: Record<string, ComponentType> = {
  models: ModelControlPage,
  acquisition: AcquisitionPage,
  runs: RunsPage,
  golden: GoldenPage,
  audit: AuditPage,
  storage: StoragePage,
};

function ToolRoute() {
  const { id = '' } = useParams();
  const Page = TOOL_PAGES[id];
  return Page ? <Page /> : <ToolStub id={id} />;
}

function App() {
  return (
    <TooltipProvider>
      <BrowserRouter>
        <AppShell>
          <Routes>
            <Route path="/" element={<SphereHome />} />
            <Route path="/object/:id" element={<ObjectDetail />} />
            <Route path="/reader/:id" element={<Reader />} />
            <Route path="/rq" element={<RQWorkspace />} />
            <Route path="/rq/:id" element={<RQWorkspace />} />
            <Route path="/timeline" element={<Timeline />} />
            <Route path="/coverage" element={<Coverage />} />
            <Route path="/conflicts" element={<Conflicts />} />
            <Route path="/entities" element={<Entities />} />
            <Route path="/tools/:id" element={<ToolRoute />} />
            {/* `/runs/:runId` 以前没有路由，链接会一路落到 `*`（球体）——
                看上去像"点了没反应回到主页"。现在它有自己的落点，
                并且 id 不存在时由 RunsPage 明确说找不到，不静默改看第一条。 */}
            <Route path="/runs/:runId" element={<RunsPage />} />
            <Route path="*" element={<SphereHome />} />
          </Routes>
        </AppShell>
      </BrowserRouter>
    </TooltipProvider>
  );
}

export default App;

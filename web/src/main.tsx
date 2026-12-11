import { StrictMode, Suspense, lazy } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { resolveView } from './route'
import Landing from './landing/Landing.tsx'

const view = resolveView()
// One lazy page per entry: the workbench and the judge walkthrough load only on their own routes.
const Page = lazy(() => (view === 'judge' ? import('./judge/Judge.tsx') : import('./App.tsx')))
document.documentElement.dataset.view = view
if (view === 'workbench') document.title = 'Workbench · The Missing API'
if (view === 'judge') document.title = 'Judge walkthrough · The Missing API'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Suspense fallback={null}>{view === 'landing' ? <Landing /> : <Page />}</Suspense>
  </StrictMode>,
)

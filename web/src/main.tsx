import { StrictMode, Suspense, lazy } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { resolveView } from './route'
import Landing from './landing/Landing.tsx'

const view = resolveView()
const Workbench = lazy(() => import('./App.tsx'))
document.documentElement.dataset.view = view
if (view === 'workbench') document.title = 'Workbench · The Missing API'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Suspense fallback={null}>{view === 'workbench' ? <Workbench /> : <Landing />}</Suspense>
  </StrictMode>,
)

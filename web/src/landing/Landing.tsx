import { Suspense, lazy, useEffect } from 'react';
import { OrbitHero } from './OrbitHero';
import './landing.css';

// The case and its GSAP reveal load after the hero so the headline and CTA paint first.
const LastSeatCase = lazy(() => import('./LastSeatCase'));

export default function Landing() {
  // The in-page link to the case should move keyboard focus with it.
  useEffect(() => {
    const onHash = () => {
      const target = document.getElementById(window.location.hash.slice(1));
      if (target && target.tabIndex < 0) target.focus({ preventScroll: true });
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  return (
    <div className="lp">
      <a className="skip" href="#case">
        Skip to the sample case
      </a>
      <header className="lp-header">
        <a className="lp-brand" href="/">
          The Missing API
        </a>
        <nav aria-label="Primary">
          <a href="#case">Sample case</a>
          <a href="/workbench">Workbench</a>
        </nav>
      </header>
      <main>
        <OrbitHero />
        <Suspense fallback={<div id="case" className="case-pending" />}>
          <LastSeatCase />
        </Suspense>
      </main>
      <footer className="lp-footer">
        <p>
          Recorded mode replays a saved Gemini investigation, so the workbench runs without an API key. Every sample on
          this page comes from the synthetic fixtures in the repository.
        </p>
        <p className="mono">The Missing API · evidence workbench</p>
      </footer>
    </div>
  );
}

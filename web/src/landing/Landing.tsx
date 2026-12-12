import { useEffect } from 'react';
import { ComponentsCarousel } from './ComponentsCarousel';
import { FeatureShowcase } from './FeatureShowcase';
import { Hero } from './Hero';
import { Architecture, Cta, LastSeatCase, Modes, Replay, SiteFooter, Values, Withdrawal } from './Sections';
import { SiteNav } from './SiteNav';
import { RefundExample } from './Refund';
import { Faq, HowItWorks } from './Story';
import { UseCases } from './Uses';
import { Verdicts } from './Verdicts';
import './landing.css';
import './story.css';
import './nav-morph.css';
import './type.css';
import './hero.css';
import './refund.css';
import './uses.css';

export default function Landing() {
  // In-page links should move keyboard focus along with the scroll position.
  useEffect(() => {
    const onHash = () => {
      const target = document.getElementById(window.location.hash.slice(1));
      if (!target) return;
      if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
      target.focus({ preventScroll: true });
    };
    window.addEventListener('hashchange', onHash);
    // A direct visit to /#faq arrives before the sections exist, so the browser cannot scroll there by itself.
    if (window.location.hash) {
      const target = document.getElementById(window.location.hash.slice(1));
      if (target) {
        target.scrollIntoView();
        onHash();
      }
    }
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  return (
    <div className="ma-root ma-landing">
      <a className="ma-skip" href="#main">
        Skip to content
      </a>
      <SiteNav />
      <main id="main">
        <Hero />
        <RefundExample />
        <UseCases />
        <HowItWorks />
        <LastSeatCase />
        <FeatureShowcase />
        <Values />
        <ComponentsCarousel />
        <Modes />
        <Verdicts />
        <Replay />
        <Withdrawal />
        <Architecture />
        <Faq />
        <Cta />
      </main>
      <SiteFooter />
    </div>
  );
}

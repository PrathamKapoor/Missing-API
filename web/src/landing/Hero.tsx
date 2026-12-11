import { HeroCanvas } from "./HeroCanvas";
import { ArrowRightIcon, WorkbenchIcon } from "./Icons";
import { WORKBENCH } from "./content";

/** Primary action: the workbench button and two short lines about how the demo runs. */
export function WorkbenchBlock() {
  return (
    <>
      <a href={WORKBENCH} className="ma-btn-light">
        <WorkbenchIcon />
        Open the workbench
      </a>
      <p className="ma-hero__meta" data-ribbon-clear>Recorded mode by default · no API key</p>
      <a href="#case" className="ma-hero__meta" data-ribbon-clear>
        See the last-seat case
      </a>
    </>
  );
}

export function Hero() {
  return (
    <section className="ma-hero">
      <div className="ma-hero__canvas">
        <HeroCanvas />
      </div>
      <div className="ma-hero__content">
        <h1>Could the agent have known?</h1>
        <p className="ma-hero__sub">
          The Missing API shows when two decisions look identical to an AI and tests which permitted lookup would tell
          them apart.
        </p>
        <div className="ma-hero__cta">
          <WorkbenchBlock />
        </div>
        <a href="#modes" className="ma-pill-news">
          Live mode: Gemini with --live
          <ArrowRightIcon />
        </a>
      </div>
    </section>
  );
}

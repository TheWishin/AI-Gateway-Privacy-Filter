import { de } from "../texts/de";

/** Visible demo limits on every view (release-d1-demo.md section 7). */
export function DemoBanner() {
  return (
    <section className="demo-banner" aria-label={de.demo.regionLabel}>
      <span className="demo-label">{de.demo.label}</span> <span>{de.demo.notice}</span>
    </section>
  );
}

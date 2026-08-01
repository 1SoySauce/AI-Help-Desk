interface PhaseNoticeProps {
  title: string;
  description: string;
}

export function PhaseNotice({ title, description }: PhaseNoticeProps) {
  return (
    <section className="panel phase-notice">
      <span className="eyebrow">Foundation preview</span>
      <h1>{title}</h1>
      <p>{description}</p>
      <div className="notice">
        This route is scaffolded and ready for its feature implementation in the next phases.
      </div>
    </section>
  );
}


// Permanent banner (SRS 1.4, FR-F5): always visible, cannot be dismissed.
export default function Disclaimer() {
  return (
    <p className="disclaimer" role="note">
      <strong>Information only. Not legal advice.</strong> Laws change; verify with the official source or a
      qualified professional.
    </p>
  )
}

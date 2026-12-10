/** The Querystone mark: two piers and the keystone that locks them. Drawn inline (no
 * image file); the piers take the text colour and the keystone the accent, so it follows
 * the theme. The same shapes are the tab icon (index.html) and docs/assets/. */
export function BrandMark({ size = 28 }: { size?: number }) {
  return (
    <svg
      className="brand-mark"
      width={size}
      height={size}
      viewBox="0 0 64 64"
      aria-hidden="true"
      focusable="false"
    >
      <path d="M19.74 12.57A26 26 0 0 0 6 35.5L6 57.5L19.5 57.5L19.5 35.5A12.5 12.5 0 0 1 25.16 25.04Z" />
      <path d="M44.26 12.57A26 26 0 0 1 58 35.5L58 57.5L44.5 57.5L44.5 35.5A12.5 12.5 0 0 0 38.84 25.04Z" />
      <path className="brand-keystone" d="M42.09 7.03L21.91 7.03L29.74 25.04L34.26 25.04Z" />
    </svg>
  );
}

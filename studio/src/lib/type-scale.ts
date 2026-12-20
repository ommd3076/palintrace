type TypeScaleVariant = "default" | "compact";
interface TypeScalePair {
  size: number;
  leading: number;
}
interface TypeScaleStep {
  default: number;
  compact: number;
}

const typeStyles = {
  display: { default: { size: 28, leading: 34 }, compact: { size: 24, leading: 30 } },
  title: { default: { size: 16, leading: 22 }, compact: { size: 15, leading: 20 } },
  subtitle: { default: { size: 14, leading: 20 }, compact: { size: 13, leading: 18 } },
  body: { default: { size: 13, leading: 20 }, compact: { size: 12, leading: 18 } },
  caption: { default: { size: 12, leading: 16 }, compact: { size: 11, leading: 14 } },
} as const satisfies Record<string, Record<TypeScaleVariant, TypeScalePair>>;

type TypeScaleRole = keyof typeof typeStyles;
const typeScale = Object.fromEntries(
  Object.entries(typeStyles).map(([role, step]) => [
    role,
    { default: step.default.size, compact: step.compact.size },
  ]),
) as Record<TypeScaleRole, TypeScaleStep>;

/**
 * One class string per role and step (size + leading). Literal strings on
 * purpose: Tailwind only generates classes it can read in source, and
 * tailwind-merge only treats them as font-size / line-height because they are
 * arbitrary `text-[length:…]` values rather than bare role names. The size
 * falls back to the role's pixel value where the `--fs-*` tokens were never
 * installed.
 */
const typeClasses = {
  default: {
    display: "text-[length:var(--fs-display,28px)] leading-[34px]",
    title: "text-[length:var(--fs-title,16px)] leading-[22px]",
    subtitle: "text-[length:var(--fs-subtitle,14px)] leading-[20px]",
    body: "text-[length:var(--fs-body,13px)] leading-[20px]",
    caption: "text-[length:var(--fs-caption,12px)] leading-[16px]",
  },
  compact: {
    display: "text-[length:var(--fs-display,20px)] leading-[30px]",
    title: "text-[length:var(--fs-title,15px)] leading-[20px]",
    subtitle: "text-[length:var(--fs-subtitle,13px)] leading-[18px]",
    body: "text-[length:var(--fs-body,12px)] leading-[18px]",
    caption: "text-[length:var(--fs-caption,11px)] leading-[14px]",
  },
} as const satisfies Record<TypeScaleVariant, Record<TypeScaleRole, string>>;

/** The class string for one role at one step (size + leading). */
function typeClass(role: TypeScaleRole, variant: TypeScaleVariant = "default"): string {
  return typeClasses[variant][role];
}

/** Editable fields add this after their role. iOS Safari zooms the page into
 *  a focused field set under 16px, so touch screens get 16px. It sets the
 *  size only: the role's leading and the field's fixed height stay. */
const fieldTouchClass = "pointer-coarse:text-[16px]";

export { typeStyles, typeScale, typeClasses, typeClass, fieldTouchClass };
export type { TypeScaleRole, TypeScaleVariant, TypeScalePair, TypeScaleStep };

"use client";

import { forwardRef, type ComponentProps } from "react";
import LegacyPromptBar from "../beautiful-ui/primitives/PromptBar";
import { BeautifulUIRoot } from "../beautiful-ui/BeautifulUIRoot";

export type PromptBarProps = NonNullable<ComponentProps<typeof LegacyPromptBar>>;

export const PromptBar = forwardRef<HTMLDivElement, PromptBarProps>((props, ref) => (
  <BeautifulUIRoot ref={ref}>
    <LegacyPromptBar {...props} />
  </BeautifulUIRoot>
));

PromptBar.displayName = "PromptBar";

export default PromptBar;

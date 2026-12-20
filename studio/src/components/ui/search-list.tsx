"use client";

import { forwardRef, type ComponentProps } from "react";
import LegacySearchList from "../beautiful-ui/primitives/SearchList";
import { BeautifulUIRoot } from "../beautiful-ui/BeautifulUIRoot";

export type SearchListProps = NonNullable<ComponentProps<typeof LegacySearchList>>;

export const SearchList = forwardRef<HTMLDivElement, SearchListProps>((props, ref) => (
  <BeautifulUIRoot ref={ref}>
    <LegacySearchList {...props} />
  </BeautifulUIRoot>
));

SearchList.displayName = "SearchList";

export default SearchList;

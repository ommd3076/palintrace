"use client";

import {
  useCallback,
  useLayoutEffect,
  useRef,
  useState,
  type AriaRole,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
} from "react";
import { useReducedMotion } from "../hooks/useReducedMotion";
import "../beautiful-ui.css";

type GlideMenuProps = {
  children: ReactNode;
  className?: string;
  highlightClassName?: string;
  rowSelector?: string;
  role?: AriaRole;
  ariaLabel?: string;
};

/** A single hover layer that glides between interactive menu rows. */
export default function GlideMenu({
  children,
  className = "",
  highlightClassName = "inset-x-0 rounded-[var(--radius-control)] bg-[var(--hover)]",
  rowSelector = "[data-menu-row]",
  role,
  ariaLabel,
}: GlideMenuProps) {
  const reducedMotion = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  const activeRowRef = useRef<HTMLElement | null>(null);
  const [box, setBox] = useState<{ top: number; height: number } | null>(null);
  const [visible, setVisible] = useState(false);

  const measure = useCallback((row: HTMLElement) => {
    const container = ref.current;
    if (!container || !container.contains(row)) return;
    const containerRect = container.getBoundingClientRect();
    const rowRect = row.getBoundingClientRect();
    const next = { top: rowRect.top - containerRect.top, height: rowRect.height };
    setBox((current) =>
      current && current.top === next.top && current.height === next.height ? current : next,
    );
  }, []);

  const moveTo = useCallback(
    (target: EventTarget | null) => {
      const container = ref.current;
      if (!(target instanceof Element) || !container) return;
      const row = target.closest(rowSelector);
      if (!(row instanceof HTMLElement) || !container.contains(row)) return;
      activeRowRef.current = row;
      measure(row);
      setVisible(true);
    },
    [measure, rowSelector],
  );

  useLayoutEffect(() => {
    const container = ref.current;
    if (!container || typeof ResizeObserver === "undefined") return;
    const update = () => {
      const row = activeRowRef.current;
      if (!row?.isConnected || !container.contains(row)) {
        activeRowRef.current = null;
        setVisible(false);
        return;
      }
      measure(row);
    };
    const observer = new ResizeObserver(update);
    observer.observe(container);
    container.querySelectorAll<HTMLElement>(rowSelector).forEach((row) => observer.observe(row));
    update();
    window.addEventListener("resize", update);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", update);
    };
  }, [children, measure, rowSelector]);

  const rows = () =>
    Array.from(ref.current?.querySelectorAll<HTMLElement>(rowSelector) ?? []).filter(
      (row) => !row.hasAttribute("disabled") && row.getAttribute("aria-disabled") !== "true",
    );

  const moveFocus = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    const items = rows();
    if (items.length === 0) return;
    const current =
      event.target instanceof Element
        ? (event.target.closest(rowSelector) as HTMLElement | null)
        : null;
    const currentIndex = current ? items.indexOf(current) : -1;
    const nextIndex =
      event.key === "Home"
        ? 0
        : event.key === "End"
          ? items.length - 1
          : event.key === "ArrowUp"
            ? currentIndex <= 0
              ? items.length - 1
              : currentIndex - 1
            : (currentIndex + 1) % items.length;
    event.preventDefault();
    items[nextIndex]?.focus();
    moveTo(items[nextIndex]);
  };

  const leavePointer = () => {
    const focused = document.activeElement;
    if (focused instanceof Element && ref.current?.contains(focused)) {
      moveTo(focused);
      return;
    }
    activeRowRef.current = null;
    setVisible(false);
  };

  return (
    <div
      ref={ref}
      role={role}
      aria-label={ariaLabel}
      onPointerMove={(event) => moveTo(event.target)}
      onPointerLeave={leavePointer}
      onFocusCapture={(event) => moveTo(event.target)}
      onBlurCapture={(event) => {
        if (!ref.current?.contains(event.relatedTarget as Node | null)) {
          activeRowRef.current = null;
          setVisible(false);
        }
      }}
      onKeyDownCapture={moveFocus}
      className={`group/glide-menu relative ${className}`}
    >
      <span
        aria-hidden
        className={`pointer-events-none absolute ${highlightClassName}`}
        style={{
          top: 0,
          height: box?.height ?? 0,
          opacity: box && visible ? 1 : 0,
          transform: `translate3d(0, ${box?.top ?? 0}px, 0)`,
          willChange: "transform, height, opacity",
          transition: reducedMotion
            ? "none"
            : "transform 240ms cubic-bezier(0.23,1,0.32,1), height 240ms cubic-bezier(0.23,1,0.32,1), opacity 160ms ease",
        }}
      />
      {children}
    </div>
  );
}

"use client";

// Adapted from Fluid Functionalism's CodeBlock (MIT, Micka Touillaud).
import {
  forwardRef,
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type HTMLAttributes,
  type ReactNode,
} from "react";
import { motion, useReducedMotion } from "framer-motion";
import { useIcon } from "@/lib/icon-context";
import { useShape } from "@/lib/shape-context";
import { useSizeVariant, type SizeVariant } from "@/lib/size-context";
import { spring } from "@/lib/springs";
import { typeClass } from "@/lib/type-scale";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Tooltip } from "@/components/ui/tooltip";

export interface CodeBlockProps extends Omit<HTMLAttributes<HTMLDivElement>, "title" | "onCopy"> {
  /** Exact text to copy, including whitespace. Omit only for the original streaming sample. */
  code?: string;
  language?: string;
  /** Replaces the language label in the header. */
  title?: ReactNode;
  /** Highlighted markup. Supply its plain text in code, and include any line numbers here. */
  children?: ReactNode;
  lineNumbers?: boolean;
  wrap?: boolean;
  /** Maximum height of the scrollable body in pixels, excluding the header. */
  maxHeight?: number;
  /** Float the copy action over the body. */
  hideHeader?: boolean;
  /** Receives the original string after a successful copy. */
  onCopy?: (code: string) => void;
  size?: SizeVariant;
}

async function copyText(code: string) {
  try {
    await navigator.clipboard.writeText(code);
    return true;
  } catch {
    // Embedded previews and insecure contexts can disallow async clipboard access.
    const previous = document.activeElement;
    const field = document.createElement("textarea");
    field.value = code;
    field.readOnly = true;
    field.style.cssText = "position:fixed;top:0;opacity:0;font-size:16px";
    document.body.appendChild(field);
    try {
      field.select();
      field.setSelectionRange(0, field.value.length);
      return document.execCommand("copy");
    } catch {
      return false;
    } finally {
      field.remove();
      if (previous instanceof HTMLElement) previous.focus({ preventScroll: true });
    }
  }
}

const shown = { opacity: 1, scale: 1, filter: "blur(0px)" };
const hidden = { opacity: 0, scale: 0.6, filter: "blur(4px)" };
const enter = { duration: spring.fast.duration, ease: "easeOut" } as const;
const leave = { ...spring.fast.exit, ease: "easeIn" } as const;

function CopyButton({
  code,
  onCopy,
  floating,
}: Pick<CodeBlockProps, "onCopy"> & { code: string; floating: boolean }) {
  const CopyIcon = useIcon("copy");
  const reduce = useReducedMotion();
  const [visible, setVisible] = useState(false);
  // Keep the outgoing glyph through its exit and redraw it on repeated copies.
  const [result, setResult] = useState({ ok: true, count: 0 });
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const request = useRef(0);

  useEffect(() => {
    return () => {
      request.current++;
      if (timer.current) clearTimeout(timer.current);
    };
  }, []);

  async function handleCopy() {
    const id = ++request.current;
    const ok = await copyText(code);
    if (id !== request.current) return;
    setResult(({ count }) => ({ ok, count: count + 1 }));
    setVisible(true);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => setVisible(false), 2000);
    if (ok) onCopy?.(code);
  }

  const outcome = result.ok ? "Copied" : "Copy failed";
  const arrive = reduce ? { duration: 0 } : enter;
  const depart = reduce ? { duration: 0 } : leave;

  return (
    <>
      <Tooltip content={visible ? outcome : "Copy"}>
        <Button
          type="button"
          variant="ghost"
          size="icon-compact"
          aria-label="Copy code"
          onClick={handleCopy}
          className={cn(
            "group/copy size-6 shrink-0",
            floating && "absolute right-1.5 top-1.5 z-10",
          )}
        >
          <span aria-hidden="true" className="grid size-3.5 place-items-center">
            <motion.span
              className="col-start-1 row-start-1 flex [&_svg]:transition-[stroke-width] [&_svg]:duration-80 group-hover/copy:[&_svg]:stroke-[2]"
              initial={false}
              animate={visible ? hidden : shown}
              transition={visible ? depart : arrive}
            >
              <CopyIcon size={14} strokeWidth={1.5} />
            </motion.span>
            <motion.span
              className={cn("col-start-1 row-start-1 flex", !result.ok && "text-destructive")}
              initial={false}
              animate={visible ? shown : hidden}
              transition={visible ? arrive : depart}
            >
              <svg
                width={14}
                height={14}
                viewBox="2 4 20 16"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <motion.path
                  key={result.count}
                  d={result.ok ? "M6 12L10 16L18 8" : "M9 9L15 15M15 9L9 15"}
                  initial={reduce ? false : { pathLength: 0 }}
                  animate={{ pathLength: 1 }}
                  transition={arrive}
                />
              </svg>
            </motion.span>
          </span>
        </Button>
      </Tooltip>
      <span className="sr-only" role="status" aria-live="polite" aria-atomic="true">
        {visible && <span key={result.count}>{outcome}</span>}
      </span>
    </>
  );
}

// Older BoringUI installs exposed only <CodeBlock onCopy={...} />. Keep that
// specimen isolated from supplied code, including empty strings and live streams.
const sample = `export async function churnBatch() {
  const flavor = await getFlavor("pistachio");
  const base = await dairy.fetch({ flavor });
  await freezer.store(base, { temp: "-14C" });
  return base.gallons;
}`;

function NumberedLines({ code, demo }: { code: string; demo: boolean }) {
  const lines = code.replace(/\r?\n$/, "").split(/\r?\n/);
  const width = `${String(lines.length).length}ch`;
  const reduce = useReducedMotion();

  return lines.map((line, i) => {
    const row = (
      <>
        <span
          aria-hidden="true"
          style={{ width }}
          className="mr-4 shrink-0 select-none text-right tabular-nums text-muted-foreground"
        >
          {i + 1}
        </span>
        <span className="min-w-0 flex-1">{line || "\n"}</span>
      </>
    );
    return demo && !reduce ? (
      <motion.span
        key={i}
        className="flex"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ ...enter, delay: i * spring.slow.duration }}
      >
        {row}
      </motion.span>
    ) : (
      <span key={i} className="flex">
        {row}
      </span>
    );
  });
}

export const CodeBlock = forwardRef<HTMLDivElement, CodeBlockProps>(
  (
    {
      code,
      language,
      title,
      children,
      lineNumbers,
      wrap = false,
      maxHeight,
      hideHeader = false,
      onCopy,
      size,
      className,
      ...props
    },
    ref,
  ) => {
    const shape = useShape();
    const density = useSizeVariant(size);
    const demo = code === undefined && children == null;
    const text = demo ? sample : (code ?? "");
    const heading = title ?? language ?? (demo ? "churn.ts" : null);
    // Markup alone doesn't tell us which text belongs on the clipboard.
    const copy = (demo || code !== undefined) && (
      <CopyButton code={text} onCopy={onCopy} floating={hideHeader} />
    );

    return (
      <div
        ref={ref}
        data-slot="code-block"
        className={cn(
          "relative w-full min-w-0 overflow-hidden bg-[color-mix(in_oklab,currentColor_7%,transparent)] text-foreground",
          shape.bg,
          className,
        )}
        {...props}
      >
        {hideHeader ? (
          copy
        ) : (
          <div
            className={cn(
              "flex items-center justify-between gap-2 pl-[1em] pr-1.5",
              typeClass("caption", density),
              density === "compact" ? "h-8" : "h-9",
            )}
          >
            <span className="min-w-0 truncate text-muted-foreground">{heading}</span>
            {copy}
          </div>
        )}
        <ScrollArea
          orientation={wrap ? "vertical" : "both"}
          viewportTabIndex={0}
          style={
            maxHeight == null
              ? undefined
              : ({ "--code-max-height": `${maxHeight}px` } as CSSProperties)
          }
          viewportClassName={cn(
            "focus-visible:outline-1 focus-visible:-outline-offset-1 focus-visible:outline-[var(--focus-ring)]",
            maxHeight != null ? "max-h-(--code-max-height) scroll-fade" : !wrap && "scroll-fade-x",
            // Radix measures content with display:table. Constrain that wrapper
            // when wrapping so a long unbroken token cannot widen the viewport.
            wrap && "[&>div]:w-full [&>div]:table-fixed",
          )}
        >
          <div
            className={cn(
              "min-w-full px-[1em] py-[0.75em] font-mono",
              typeClass("caption", density),
              hideHeader ? copy && "pr-10" : "pt-0",
              "[&_pre]:m-0 [&_pre]:bg-transparent! [&_pre]:p-0 [&_pre]:[font:inherit] [&_code]:[font:inherit]",
              wrap
                ? "w-full [&_pre]:whitespace-pre-wrap [&_pre]:[overflow-wrap:anywhere]"
                : "w-max [&_pre]:whitespace-pre",
            )}
          >
            {children ?? (
              <pre>
                <code>
                  {(lineNumbers ?? demo) ? <NumberedLines code={text} demo={demo} /> : text}
                </code>
              </pre>
            )}
          </div>
        </ScrollArea>
      </div>
    );
  },
);

CodeBlock.displayName = "CodeBlock";
export default CodeBlock;

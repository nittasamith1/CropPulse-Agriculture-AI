import React from "react";
import { Check } from "lucide-react";

function renderInlineBold(text: string): React.ReactNode[] {
  // Strip unbalanced stray asterisks after converting **bold** spans cleanly
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={i} className="font-extrabold text-soil-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={i}>{part.replace(/\*/g, "")}</React.Fragment>;
  });
}

export function FormattedAnswer({ text }: { text: string }) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");

  const blocks: React.ReactNode[] = [];
  let listItems: { kind: "bullet" | "number"; num?: string; body: string }[] = [];

  const flushList = (keyPrefix: string) => {
    if (!listItems.length) return;
    const itemsCopy = [...listItems];
    listItems = [];
    blocks.push(
      <ul key={keyPrefix} className="space-y-2.5">
        {itemsCopy.map((item, idx) => (
          <li
            key={idx}
            className="flex items-start gap-3 rounded-2xl border border-oat-200 bg-oat-50/80 px-3.5 py-2.5 text-[15px] leading-relaxed text-soil-900"
          >
            {item.kind === "number" ? (
              <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-crop-700 text-xs font-extrabold text-white">
                {item.num}
              </span>
            ) : (
              <span className="mt-1 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-crop-100 text-crop-800">
                <Check className="h-3.5 w-3.5" />
              </span>
            )}
            <span className="flex-1">{renderInlineBold(item.body)}</span>
          </li>
        ))}
      </ul>
    );
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(`list-${idx}`);
      return;
    }

    // Markdown headings (### Heading) or standalone bold section labels (**Heading:**)
    const headingMatch = line.match(/^#{1,4}\s+(.+)$/);
    const boldHeaderMatch = line.match(/^\*\*([^*]+:)\*\*$/);
    if (headingMatch || boldHeaderMatch) {
      flushList(`list-${idx}`);
      const title = (headingMatch ? headingMatch[1] : boldHeaderMatch![1]).replace(/\*\*/g, "");
      blocks.push(
        <div key={`hdr-${idx}`} className="pt-1">
          <h3 className="inline-flex items-center rounded-xl bg-crop-50 px-3 py-1 text-sm font-extrabold text-crop-800">
            {title}
          </h3>
        </div>
      );
      return;
    }

    // Numbered items: "1. Do this"
    const numMatch = line.match(/^(\d+)[.)]\s+(.+)$/);
    if (numMatch) {
      listItems.push({ kind: "number", num: numMatch[1], body: numMatch[2] });
      return;
    }

    // Bullet items: "- Do this" or "* Do this"
    const bulletMatch = line.match(/^[-*•]\s+(.+)$/);
    if (bulletMatch) {
      listItems.push({ kind: "bullet", body: bulletMatch[1] });
      return;
    }

    // Plain readable paragraph
    flushList(`list-${idx}`);
    blocks.push(
      <p key={`p-${idx}`} className="text-[15px] font-medium leading-relaxed text-soil-900">
        {renderInlineBold(line)}
      </p>
    );
  });

  flushList("list-end");

  return <div className="space-y-3">{blocks}</div>;
}

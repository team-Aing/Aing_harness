import styles from "./FileEntry.module.css";

type Row = { text: string; type: string; before?: number; after?: number };

function parse(diff: string): Row[] {
  const rows: Row[] = [];
  let before = 0;
  let after = 0;
  let started = false;
  for (const text of diff.replace(/\n$/, "").split("\n")) {
    const hunk = /^@@ -(\d+)(?:,\d+)? \+(\d+)/.exec(text);
    if (hunk) {
      [before, after, started] = [Number(hunk[1]), Number(hunk[2]), true];
      rows.push({ text, type: "meta" });
    } else if (!started || text.startsWith("\\")) {
      // File headers and "No newline at end of file" are not lines of the file.
      rows.push({ text, type: "meta" });
    } else if (text.startsWith("+")) rows.push({ text, type: "added", after: after++ });
    else if (text.startsWith("-")) rows.push({ text, type: "removed", before: before++ });
    else rows.push({ text, type: "same", before: before++, after: after++ });
  }
  return rows;
}

export function DiffView({ diff }: { diff: string }) {
  return (
    <pre className={styles.diff} tabIndex={0}>
      {parse(diff).map((row, index) => (
        <span
          key={index}
          className={styles.line}
          data-kind={row.type}
          data-before={row.before}
          data-after={row.after}
        >
          {row.text || " "}
        </span>
      ))}
    </pre>
  );
}

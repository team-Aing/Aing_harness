import styles from "./FileEntry.module.css";

export function DiffView({ diff }: { diff: string }) {
  const lines = diff.replace(/\n$/, "").split("\n");
  const firstHunk = lines.findIndex((line) => line.startsWith("@@"));

  function kind(line: string, index: number) {
    // Lines before the first hunk are file headers, not changes.
    if (line.startsWith("@@") || index < firstHunk) return "meta";
    if (line.startsWith("+")) return "added";
    if (line.startsWith("-")) return "removed";
    return "same";
  }

  return (
    <pre className={styles.diff} tabIndex={0}>
      {lines.map((line, index) => (
        <span key={index} className={styles[kind(line, index)]} data-kind={kind(line, index)}>
          {line || " "}
        </span>
      ))}
    </pre>
  );
}

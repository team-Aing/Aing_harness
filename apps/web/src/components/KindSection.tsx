import { useId, type ReactNode } from "react";
import { KIND_LABEL } from "@/lib/labels";
import type { Kind } from "@/lib/types";
import styles from "./Workbench.module.css";

export function KindSection({
  kind,
  total,
  chosen,
  allOn,
  onToggleAll,
  children,
}: {
  kind: Kind;
  total: number;
  chosen: number;
  allOn: boolean;
  // Missing when no item of this kind fits.
  onToggleAll?: () => void;
  children: ReactNode;
}) {
  const headingId = useId();
  const action = allOn ? "모두 해제" : "모두 고르기";

  return (
    <section className={styles.kind} aria-labelledby={headingId}>
      <div className={styles.head}>
        <h2 id={headingId}>{KIND_LABEL[kind]}</h2>
        <span className={styles.tally}>
          {chosen}/{total}
        </span>
        {onToggleAll && (
          <button
            type="button"
            className="button"
            aria-label={`${KIND_LABEL[kind]} ${action}`}
            onClick={onToggleAll}
          >
            {action}
          </button>
        )}
      </div>
      <ul className={styles.items}>{children}</ul>
    </section>
  );
}

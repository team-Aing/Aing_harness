import styles from "./Icon.module.css";

const PATHS = {
  folder:
    "M3 6.5A1.5 1.5 0 0 1 4.5 5H9l2 2.5h8.5A1.5 1.5 0 0 1 21 9v8.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5z",
  branch:
    "M6 4v12M6 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM18 8a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM18 8c0 5-6 4-11 8",
  back: "M19 12H5M11 6l-6 6 6 6",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4",
} as const;

export function Icon({ name, size = 18 }: { name: keyof typeof PATHS; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      style={{ flex: "none" }}
    >
      <path d={PATHS[name]} />
    </svg>
  );
}

export function Logo() {
  return (
    <span className={styles.logo}>
      <svg width="26" height="26" viewBox="60 60 280 290" aria-hidden="true">
        <path d="M200 109l83 194" stroke="#8a55f5" strokeWidth="42" strokeLinecap="round" />
        <path d="M200 109l-83 194" stroke="#1f4fff" strokeWidth="42" strokeLinecap="round" />
        <circle cx="200" cy="248" r="18" fill="#3cc3ff" />
      </svg>
      aing harness
    </span>
  );
}

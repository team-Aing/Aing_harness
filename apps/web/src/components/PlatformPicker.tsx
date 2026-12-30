import { PLATFORM_LABEL } from "@/lib/labels";
import { PLATFORMS } from "@/lib/selection";
import type { Platform } from "@/lib/types";
import styles from "./PlatformPicker.module.css";

const OPTIONS: { label: string; platforms: Platform[] }[] = [
  { label: "모두 사용", platforms: PLATFORMS },
  ...PLATFORMS.map((platform) => ({ label: PLATFORM_LABEL[platform], platforms: [platform] })),
];

export function PlatformPicker({
  platforms,
  onChange,
}: {
  platforms: Platform[];
  onChange: (platforms: Platform[]) => void;
}) {
  return (
    <fieldset className={styles.picker} aria-label="사용하는 도구">
      {OPTIONS.map((option) => (
        <label key={option.label}>
          <input
            type="radio"
            name="platforms"
            checked={option.platforms.join() === platforms.join()}
            onChange={() => onChange(option.platforms)}
          />
          {option.label}
        </label>
      ))}
    </fieldset>
  );
}

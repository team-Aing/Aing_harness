export interface CustomPreset {
  name: string;
  items: string[];
}

const KEY = "aing.presets";

function isPreset(value: unknown): value is CustomPreset {
  const preset = value as CustomPreset | null;
  return (
    typeof preset?.name === "string" &&
    Array.isArray(preset.items) &&
    preset.items.every((id) => typeof id === "string")
  );
}

export function loadPresets(): CustomPreset[] {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(stored) ? stored.filter(isPreset) : [];
  } catch {
    return [];
  }
}

export function storePresets(presets: CustomPreset[]): boolean {
  try {
    localStorage.setItem(KEY, JSON.stringify(presets));
    return true;
  } catch {
    return false;
  }
}

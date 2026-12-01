export const TARGET_MODEL = "gemini-3.5-flash-lite";

export const DEPRECATED_MODEL_MAP: Record<string, string> = {
  "gemini-2.5-flash": TARGET_MODEL,
  "gemini-2.5-flash-preview": TARGET_MODEL,
  "gemini-2.5-flash-latest": TARGET_MODEL,
  "gemini-2.0-flash": TARGET_MODEL,
  "gemini-2.0-flash-lite": TARGET_MODEL,
};

export interface ModelFinding {
  line: number;
  matched: string;
  replacement: string;
}

const MODEL_PATTERN =
  /(models\/)?(gemini-2\.5-flash-preview|gemini-2\.5-flash-latest|gemini-2\.5-flash|gemini-2\.0-flash-lite|gemini-2\.0-flash)(?![\w.-])/g;

export function scanAndMigrateSource(source: string): {
  findings: ModelFinding[];
  migrated: string;
} {
  const findings: ModelFinding[] = [];
  const lines = source.split(/\r?\n/);

  const migratedLines = lines.map((lineText, idx) =>
    lineText.replace(MODEL_PATTERN, (full, prefix = "", modelId: string) => {
      const target = `${prefix}${DEPRECATED_MODEL_MAP[modelId] ?? TARGET_MODEL}`;
      findings.push({
        line: idx + 1,
        matched: full,
        replacement: target,
      });
      return target;
    })
  );

  return {
    findings,
    migrated: migratedLines.join("\n"),
  };
}

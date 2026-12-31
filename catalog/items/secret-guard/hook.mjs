// secret-guard: blocks `git commit` when it would record a private key, an access token, or
// a secret file such as .env. PreToolUse hook for the Bash and PowerShell tools; exit code 2
// blocks. The secret itself is never printed.
//
// Settings (optional), in .harness.local.json at the repository root:
//   {"secretGuard": {"allow": ["tests/fixtures/key.pem"]}}
//
// Known limits: only well-known formats are recognized, so passwords and in-house keys in
// ordinary files pass. Encoded, split, compressed, UTF-16 and binary content, and files over
// 1 MiB, are not read. In a file that is already committed only lines absent from HEAD count.
// The command text is read, never run: git aliases, scripts that call git, `bash -c`, and
// commits made outside this agent are not inspected, and files that an earlier part of the
// same command line creates or downloads are not seen.

import {
  allowList, git, pendingCommits, readRecorded, runGuard, shown,
} from "../../shared/commit.mjs";

const MIB = 1024 * 1024;

// Formats with a fixed prefix and length, so that ordinary text does not match.
const TOKENS = [
  ["GitHub token", "gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{82}"],
  ["AWS access key id", "(?:AKIA|ASIA)[A-Z0-9]{16}"],
  ["Slack token", "xox[abeoprs]-(?:\\d+-){1,3}[A-Za-z0-9]{18,}|xapp-\\d-[A-Z0-9]+-\\d+-[a-f0-9]{64}"],
  ["Google API key", "AIza[A-Za-z0-9_-]{35}"],
  ["Anthropic API key", "sk-ant-(?:api|admin)\\d\\d-[A-Za-z0-9_-]{80,}"],
  ["OpenAI API key", "sk-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{40,}|sk-[A-Za-z0-9]{48}"],
  ["Stripe live key", "[sr]k_live_[A-Za-z0-9]{24,}"],
  ["npm token", "npm_[A-Za-z0-9]{36}"],
  ["Hugging Face token", "hf_[A-Za-z0-9]{34}"],
  ["PyPI token", "pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{50,}"],
].map(([kind, source]) => [kind, new RegExp(`(?<![A-Za-z0-9_-])(?:${source})(?![A-Za-z0-9_-])`, "g")]);

const PLACEHOLDER = /example|x{5,}|your[-_]|placeholder|(.)\1{7,}/i;

// A header only counts when key material follows it, so that code naming the header passes.
// What may sit between them: line breaks, written or real, quotes, and PEM header lines.
const PRIVATE_KEY = new RegExp(
  "-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----" +
    "(?:\\\\[nr]|[\\s\"'`+,]|[A-Za-z-]+:[^\\n]*\\n)*([A-Za-z0-9+/]{40,})",
  "g",
);

const TEMPLATE = /\.(example|sample|template)$/i;
const ENV_FILE = /^\.env(\..+)?$/i;
const SSH_KEY = /^id_(rsa|dsa|ecdsa|ed25519)$/i;

const lineOf = (text, index) => text.slice(0, index).split("\n").length;

// [line, kind] for every secret in the text.
function scan(text, name) {
  const found = [];
  text.split("\n").forEach((line, i) => {
    for (const [kind, pattern] of TOKENS) {
      const real = [...line.matchAll(pattern)].some(([token]) => !PLACEHOLDER.test(token));
      if (real) found.push([i + 1, kind]);
    }
  });
  for (const match of text.matchAll(PRIVATE_KEY)) {
    if (/EXAMPLE|x{8,}|^(.)\1+$/.test(match[1])) continue;
    const first = lineOf(text, match.index);
    const last = lineOf(text, match.index + match[0].length);
    found.push([first, "private key", last]);
  }
  if (name === "credentials.json") {
    for (const match of text.matchAll(/"private_key"\s*:\s*"([^"]{40,})"/g)) {
      const line = lineOf(text, match.index);
      if (!PLACEHOLDER.test(match[1]) && !found.some(([at]) => at === line)) {
        found.push([line, "private key"]);
      }
    }
  }
  return found;
}

function headLines(root, file) {
  try {
    return new Set(git(root, ["cat-file", "blob", `HEAD:${file}`]).split(/\r?\n/));
  } catch {
    return null; // Not in HEAD, so every line is new.
  }
}

// Findings in one file as "line: kind" strings.
function inspect(root, file, info) {
  const name = file.slice(file.lastIndexOf("/") + 1).toLowerCase();
  const env = ENV_FILE.test(name) && !TEMPLATE.test(name);
  const named = env ? "environment file" : SSH_KEY.test(name) ? "SSH private key file" : null;
  const buffer = info.size > MIB ? null : readRecorded(root, file, info);
  if (!buffer || buffer.subarray(0, 8000).includes(0)) return named ? [`(${named})`] : [];

  const text = buffer.toString("utf8");
  const lines = text.split(/\r?\n/);
  const old = headLines(root, file);
  const isNew = (from, to = from) => !old || lines.slice(from - 1, to).some((l) => !old.has(l));
  const results = scan(text, name)
    .filter(([from, , to]) => isNew(from, to))
    .map(([line, kind]) => `:${line} (${kind})`);
  if (named) {
    // An environment file counts once it sets a value; comments and empty names do not.
    const value = env ? /^(?!\s*#)[^=]+=\s*(?!(""|'')?\s*$)\S/ : /\S/;
    lines.forEach((line, i) => {
      const reported = results.some((r) => r.startsWith(`:${i + 1} `));
      if (!reported && value.test(line) && isNew(i + 1)) results.push(`:${i + 1} (${named})`);
    });
  }
  return results.length > 5
    ? [...results.slice(0, 5), ` (and ${results.length - 5} more lines)`]
    : results;
}

runGuard("secret-guard", (input) => {
  const problems = new Set();
  for (const { root, files } of pendingCommits(input)) {
    const allow = allowList("secret-guard", root, "secretGuard");
    for (const [file, info] of files) {
      if (allow.has(file)) continue;
      for (const finding of inspect(root, file, info)) problems.add(`  ${shown(file)}${finding}`);
    }
  }
  if (!problems.size) return null;
  return [
    "secret-guard blocked this commit. These look like secrets (values are not shown):",
    ...problems,
    "How to fix. Run each step as a separate command, then run git commit again.",
    "  - Unstage: git restore --staged <file> (before the first commit: git rm --cached <file>)",
    "  - Move the value into an environment variable or an untracked .env file, and add that",
    "    file to .gitignore. Commit a .env.example with empty values if others need the names.",
    "  - If the value was ever pushed or shared, rotate it: removing the line is not enough.",
    "    Tell the user.",
    '  - Not a real secret: ask the user, then add the path to "secretGuard.allow" in',
    "    .harness.local.json",
    "",
  ].join("\n");
});

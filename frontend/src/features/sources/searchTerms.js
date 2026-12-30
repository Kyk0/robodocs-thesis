/** The words of a search and the tools that it can be limited to. */

export function toolChoices(stats) {
  const stacks = new Set(
    [
      ...(stats?.stack_choices?.ros ?? []),
      stats?.stack_choices?.isaac,
      ...(stats?.stack_choices?.extra ?? []),
    ].filter(Boolean),
  );
  const byLabel = new Map();
  for (const [key, source] of Object.entries(stats?.sources ?? {})) {
    const entry = byLabel.get(source.label) ?? {
      label: source.label,
      keys: [],
      stack: stacks.has(source.label),
    };
    entry.keys.push(key);
    byLabel.set(source.label, entry);
  }
  return [...byLabel.values()].sort((a, b) => a.label.localeCompare(b.label));
}

const STOP_WORDS = new Set(
  "how do does the to in of is an and or for what with can my on it be set use get from this that when where which why".split(
    " ",
  ),
);
export const words = (query) =>
  [...new Set(query.toLowerCase().match(/[\w.:/-]{2,}/g) ?? [])].filter(
    (word) => !STOP_WORDS.has(word),
  );

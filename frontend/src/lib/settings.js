/** The answer settings of this browser and the request fields they become. */
const KEY = "answerSettings";

export function defaultSettings(info) {
  return {
    thinking: info.generation_defaults.thinking,
    k: info.rag_defaults.top_k,
    temperature: "",
    maxTokens: "",
    model: info.models.default,
  };
}

export function loadSettings(info) {
  const standard = defaultSettings(info);
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    const settings = { ...standard, ...saved };
    if (!info.models.running.includes(settings.model)) settings.model = standard.model;
    return settings;
  } catch {
    return standard;
  }
}

export function saveSettings(settings) {
  try {
    localStorage.setItem(KEY, JSON.stringify(settings));
  } catch {
    // Without storage the settings hold until the page is closed.
  }
}

export function settingsBody(settings, info) {
  return {
    rag: { top_k: Number(settings.k) },
    generation: {
      thinking: settings.thinking,
      ...(settings.temperature !== "" && { temperature: Number(settings.temperature) }),
      ...(settings.maxTokens !== "" && { max_tokens: Number(settings.maxTokens) }),
      ...(settings.model !== info.models.default && { model: settings.model }),
    },
  };
}

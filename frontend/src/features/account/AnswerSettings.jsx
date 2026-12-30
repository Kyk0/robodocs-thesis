/** The answer settings, kept in this browser for every new question. */
import { useEffect, useState } from "react";
import { fetchSettings } from "../../api/index.js";
import { loadSettings, saveSettings } from "../../lib/settings.js";
import SettingsPanel from "./SettingsPanel.jsx";

export default function AnswerSettings() {
  const [info, setInfo] = useState(null);
  const [settings, setSettings] = useState(null);
  useEffect(() => {
    fetchSettings()
      .then((reply) => {
        setInfo(reply);
        setSettings(loadSettings(reply));
      })
      .catch(() => {});
  }, []);
  if (!settings) return null;

  function change(next) {
    setSettings(next);
    saveSettings(next);
  }
  return <SettingsPanel info={info} settings={settings} onChange={change} />;
}

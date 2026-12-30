/** The fields of the answer settings with the ranges that the server allows. */
import { RotateCcw } from "lucide-react";
import { Button } from "../../components/ui/Button.jsx";
import { Input, Select } from "../../components/ui/Input.jsx";
import { Switch } from "../../components/ui/Switch.jsx";
import { defaultSettings } from "../../lib/settings.js";

export default function SettingsPanel({ info, settings, onChange }) {
  const { ranges, thinking_defaults: thinking, generation_defaults: defaults } = info;
  const set = (name) => (e) => onChange({ ...settings, [name]: e.target.value });

  return (
    <div className="text-sm">
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Labelled label="Model" id="set-model">
          <Select id="set-model" value={settings.model} onChange={set("model")}>
            {info.models.running.map((model) => (
              <option key={model}>{model}</option>
            ))}
            {info.models.running.length === 0 && <option value="">no model running</option>}
          </Select>
        </Labelled>
        <Labelled label={`Passages per answer (${ranges.top_k[0]}–${ranges.top_k[1]})`} id="set-k">
          <Input
            id="set-k"
            type="number"
            min={ranges.top_k[0]}
            max={ranges.top_k[1]}
            step="1"
            value={settings.k}
            onChange={set("k")}
          />
        </Labelled>
        <Labelled
          label={`Temperature (${ranges.temperature[0]}–${ranges.temperature[1]})`}
          id="set-temperature"
        >
          <Input
            id="set-temperature"
            type="number"
            min={ranges.temperature[0]}
            max={ranges.temperature[1]}
            step="0.1"
            placeholder={String(settings.thinking ? thinking.temperature : defaults.temperature)}
            value={settings.temperature}
            onChange={set("temperature")}
          />
        </Labelled>
        <Labelled
          label={`Answer length, tokens (${ranges.max_tokens[0]}–${ranges.max_tokens[1]})`}
          id="set-length"
        >
          <Input
            id="set-length"
            type="number"
            min={ranges.max_tokens[0]}
            max={ranges.max_tokens[1]}
            step="1"
            placeholder={String(settings.thinking ? thinking.max_tokens : defaults.max_tokens)}
            value={settings.maxTokens}
            onChange={set("maxTokens")}
          />
        </Labelled>
        <Switch
          id="set-thinking"
          label="Let the model think first"
          checked={settings.thinking}
          onCheckedChange={(on) => onChange({ ...settings, thinking: on })}
          className="self-end pb-2"
        />
      </div>
      <p className="mt-3 text-sm text-muted">
        An empty temperature or answer length uses the default of the mode (shown in grey). Models
        are started and stopped by the operator, not here.
      </p>
      <Button size="sm" className="mt-3" onClick={() => onChange(defaultSettings(info))}>
        <RotateCcw aria-hidden="true" /> Back to defaults
      </Button>
    </div>
  );
}

function Labelled({ label, id, children }) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-medium text-muted">
        {label}
      </label>
      {children}
    </div>
  );
}

/** The message while the language model is not running. */
import { Alert } from "../../components/ui/Alert.jsx";

const LLM_ASLEEP =
  "The language model is not running. Ask the operator to run deploy/robodocs start llm; it takes 1 to 2 minutes.";

export default function LlmAsleepBanner() {
  return (
    <Alert tone="warn" role="status" title="Model asleep" className="mb-3">
      {LLM_ASLEEP}
    </Alert>
  );
}

/** Sample data: the answer settings and the example questions. */

export const settings = {
  rag_defaults: { rag: true, top_k: 6 },
  generation_defaults: {
    model: "Qwen/Qwen3.5-9B",
    thinking: false,
    temperature: 0,
    max_tokens: 1024,
  },
  ranges: { temperature: [0, 2], max_tokens: [64, 4096], top_k: [1, 20] },
  limits: { question_chars: 4000, log_chars: 20000, comment_chars: 500 },
  stacks: ["ROS 2", "Isaac Lab", "MuJoCo", "Nav2"],
  thinking_defaults: { temperature: 0.6, max_tokens: 4096 },
  models: { default: "Qwen/Qwen3.5-9B", running: ["Qwen/Qwen3.5-9B", "Qwen/Qwen3.8-27B"] },
};

export const examples = {
  source: "synthetic_v5_tune.jsonl",
  seed: 20261125,
  per_tool: 1,
  groups: [
    {
      tool: "ROS 2",
      examples: [
        {
          id: "D5-0010",
          question: "How do I set a best-effort QoS profile on an rclpy subscriber?",
          stack: "ROS 2 Jazzy",
        },
      ],
    },
    {
      tool: "Isaac Lab",
      examples: [
        {
          id: "D5-0020",
          question: "How do I create a manager-based RL environment in Isaac Lab?",
          stack: "Isaac Lab 2.3.2",
        },
      ],
    },
    {
      tool: "Nav2",
      examples: [
        {
          id: "D5-0030",
          question: "How do I send a goal to Nav2 from Python?",
          stack: "ROS 2 Jazzy + Nav2",
        },
      ],
    },
  ],
};

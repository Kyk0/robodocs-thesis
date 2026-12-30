/** The chosen versions and tools, and their text form such as "ROS 2 Jazzy + Nav2". */
const isRos = (label) => label.startsWith("ROS 2 ");

export const ALL_DOCS = { ros: "", tools: [] };

export const isAllDocs = (stack) => !stack?.ros && !stack?.tools?.length;

export function stackText(stack) {
  if (!stack) return "";
  return [stack.ros, ...stack.tools].filter(Boolean).join(" + ");
}

export function stackFromText(text) {
  const labels = text ? text.split(" + ") : [];
  return { ros: labels.find(isRos) ?? "", tools: labels.filter((label) => !isRos(label)) };
}

export function stackChoices(stats) {
  const choices = stats.stack_choices ?? {};
  const extras = stats.extra_stacks ?? [];
  return {
    rosVersions: [...(choices.ros ?? []), ...extras.filter(isRos)],
    otherTools: [choices.isaac, ...extras.filter((label) => !isRos(label))].filter(Boolean),
  };
}

"""Suggest a stack when the question names a tool or version that is not selected."""

import functools
import re

from robodocs.indexing.sources.catalogue import load_catalogue, load_stacks

_catalogue = functools.cache(load_catalogue)

ROS = "ROS 2 "
ALIASES = {
    "navigation2": ["nav2"],
    "nav 2": ["nav2"],
    "moveit": ["moveit 2"],
    "moveit2": ["moveit 2"],
    "ros2 control": ["ros2_control"],
    "ros2-control": ["ros2_control"],
    "gazebo": ["gazebo harmonic", "gazebo fortress"],
    "gz sim": ["gazebo harmonic"],
    "ignition gazebo": ["gazebo fortress"],
    "isaaclab": ["isaac lab"],
    "isaac-lab": ["isaac lab"],
    "isaac sim": ["isaac lab"],
    "sb3": ["stable-baselines3"],
    "stable baselines3": ["stable-baselines3"],
    "stable baselines": ["stable-baselines3"],
    "cyclonedds": ["cyclone dds"],
    "fastdds": ["fast dds"],
    "fast-dds": ["fast dds"],
    "fastrtps": ["fast dds"],
    "fast rtps": ["fast dds"],
    "rsl_rl": ["rsl-rl"],
    "rsl rl": ["rsl-rl"],
    "rslrl": ["rsl-rl"],
    "unitree": ["unitree rl gym", "unitree sdk"],
    "unitree_rl_gym": ["unitree rl gym"],
    "unitree_sdk2": ["unitree sdk"],
    "unitree_sdk2_python": ["unitree sdk"],
    "unitree_ros2": ["unitree sdk"],
}


def sources_of(label):
    low = label.lower()
    return [key for key, src in _catalogue().items() if any(w in low for w in src.stack_words)]


def choices(loaded):
    offered = load_stacks().choices()
    catalogue = _catalogue()
    extra = [
        label for label in offered.get("extra", []) if any(s in loaded for s in sources_of(label))
    ]
    return {
        label: sorted({catalogue[s].tool for s in sources_of(label) if s in loaded} - {"ROS 2"})
        for label in [*offered["ros"], offered["isaac"], *extra]
    }


def names(label, tools):
    base = re.sub(r"\s+\d[\w.]*$", "", label).lower()
    own = {base.removeprefix(ROS.lower()), "ros 2", "ros2"} if label.startswith(ROS) else {base}
    return own | {tool.lower() for tool in tools}


def named(question, labels):
    table = {name: [name] for label, tools in labels.items() for name in names(label, tools)}
    table.update({alias: targets for alias, targets in ALIASES.items() if alias not in table})
    pattern = "|".join(re.escape(name) for name in sorted(table, key=len, reverse=True))
    found = re.findall(rf"(?<![\w-])({pattern})(?![\w-])", question.lower())
    return {target for word in found for target in table[word]}


def propose(question, current, labels):
    found = named(question, labels)
    hits = [label for label, tools in labels.items() if names(label, tools) & found]
    chosen = current.split(" + ") if current else []
    ros = [label for label in hits if label.startswith(ROS)]
    distros = [label for label in ros if names(label, []) & found - {"ros 2", "ros2"}]
    ros = distros or ros
    if ros:
        ros = [next((label for label in ros if label in chosen), ros[0])]
    proposal = ros + [label for label in hits if not label.startswith(ROS)]
    if not proposal or set(proposal) <= set(chosen):
        return None
    return " + ".join(proposal)

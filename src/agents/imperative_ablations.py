"""Revision controls for the IEEE Access resubmission. ImperativeAgentV2 itself is untouched.

Component ablations of the evaluated ImperativeAgentV2 (each removes exactly one component):
  ImperativeNoToolRestriction   every tool-calling phase offers the full tool set
  ImperativeNoTextForcing       text-only phases may also call tools (no tool_choice="none")
  ImperativeNoVerificationPhase identification goes straight to PLANNING; no VERIFICATION gate
  ImperativeNoPlanningPhase     verification goes straight to EXECUTION; no PLANNING/ordering phase

Prompt-content controls (Reviewer 1, point 2):
  ImperativeWithSkills          ImperativeAgentV2 + the DeclarativeAgent's skill block, so the two
                                agents carry the same procedural information and differ only in
                                orchestration
  BaselineLengthPlacebo         baseline + a length-matched block of banking knowledge-base text
                                that no task requires and that contains no procedures or tool names
                                (src/skills/placebo/placebo-reference.md, built by
                                scripts/build_placebo.py)
"""

import copy
from pathlib import Path

from tau2.data_model.message import (
    AssistantMessage,
    MultiToolMessage,
    SystemMessage,
    ToolMessage,
    UserMessage,
)

from agents.baseline_agent import BaselineAgent
from agents.cached_generate import generate_cached as generate
from agents.declarative_agent import DeclarativeAgent
from agents.imperative_agent_v2 import PHASES_V2, ImperativeAgentV2

PLACEBO_FILE = Path(__file__).parent.parent / "skills" / "placebo" / "placebo-reference.md"


class _ConfigurableImperativeV2(ImperativeAgentV2):
    """ImperativeAgentV2 with its phase table on the instance, so a subclass can edit it.

    generate_next_message is ImperativeAgentV2's, line for line, except that it reads
    self.phases instead of the module-level PHASES_V2. With self.phases == PHASES_V2 the
    behaviour is identical.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.phases = copy.deepcopy(PHASES_V2)

    def _get_tools_for_phase(self, phase):
        allowed = self.phases[phase]["allowed_tools"]
        return [self.all_tools[n] for n in allowed if n in self.all_tools]

    def _build_phase_instruction(self, phase):
        info = self.phases[phase]
        allowed = [t for t in info["allowed_tools"] if t in self.all_tools]
        return (
            f"\n<current_phase>\n"
            f"You are in the {phase} phase.\n"
            f"Your goal: {info['goal']}\n"
            f"Available tools: {', '.join(allowed) if allowed else 'none (respond with text only)'}\n"
            f"</current_phase>"
        )

    def generate_next_message(self, message, state):
        if isinstance(message, UserMessage) and message.is_audio:
            raise ValueError("Audio messages not supported.")
        if isinstance(message, MultiToolMessage):
            state.messages.extend(message.tool_messages)
        else:
            state.messages.append(message)

        new_phase = self._determine_phase(message, state)
        if new_phase != state.phase:
            state.phase = new_phase
            state.phase_retries = 0
        else:
            state.phase_retries += 1

        phase_tools = self._get_tools_for_phase(state.phase)
        phase_system = SystemMessage(
            role="system",
            content=self.base_system_prompt + self._build_phase_instruction(state.phase),
        )
        messages = [phase_system] + state.messages
        expects_text = self.phases[state.phase]["expect"] == "text"
        history_has_tool_calls = any(
            (isinstance(m, AssistantMessage) and m.is_tool_call())
            or isinstance(m, (ToolMessage, MultiToolMessage))
            for m in state.messages
        )
        if expects_text and history_has_tool_calls:
            tools_arg, tool_choice = list(self.all_tools.values()), "none"
        elif expects_text:
            tools_arg, tool_choice = None, None
        else:
            tools_arg, tool_choice = phase_tools, None

        assistant_message = generate(
            model=self.llm,
            tools=tools_arg,
            tool_choice=tool_choice,
            messages=messages,
            call_name="agent_response",
            **self.llm_args,
        )
        state.messages.append(assistant_message)
        return assistant_message, state


class ImperativeNoToolRestriction(_ConfigurableImperativeV2):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for info in self.phases.values():
            if info["expect"] != "text":
                info["allowed_tools"] = list(self.all_tools)


class ImperativeNoTextForcing(_ConfigurableImperativeV2):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for info in self.phases.values():
            if info["expect"] == "text":
                info["expect"] = "either"
                info["allowed_tools"] = list(self.all_tools)


class ImperativeNoVerificationPhase(_ConfigurableImperativeV2):
    def _determine_phase(self, message, state):
        nxt = super()._determine_phase(message, state)
        return "PLANNING" if nxt == "VERIFICATION" else nxt


class ImperativeNoPlanningPhase(_ConfigurableImperativeV2):
    def _determine_phase(self, message, state):
        nxt = super()._determine_phase(message, state)
        return "EXECUTION" if nxt == "PLANNING" else nxt


class ImperativeWithSkills(ImperativeAgentV2):
    """ImperativeAgentV2 whose standing prompt also carries the DeclarativeAgent's skill block."""

    def __init__(self, *args, skills_pattern="*-v2.md", **kwargs):
        super().__init__(*args, **kwargs)
        loader = DeclarativeAgent.__new__(DeclarativeAgent)
        loader.skills_dir, loader.skills_pattern = Path(__file__).parent.parent / "skills", skills_pattern
        self.skill_content = loader._load_skills()

    @property
    def base_system_prompt(self):
        return super().base_system_prompt + f"\n<skills>\n{self.skill_content}\n</skills>"


class BaselineLengthPlacebo(BaselineAgent):
    """Baseline + length-matched, procedure-free banking text in the same slot as <skills>."""

    @property
    def system_prompt(self):
        return super().system_prompt + f"\n<skills>\n{PLACEBO_FILE.read_text()}\n</skills>"

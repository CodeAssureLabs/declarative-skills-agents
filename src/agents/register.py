"""Agent registration: factory functions + register_all().

Call register_all() before using tau2 CLI to make custom agents
available via --agent declarative_agent / --agent imperative_agent /
--agent declarative_agent_v2 / --agent imperative_agent_v2.
"""

from tau2.registry import registry

from agents.baseline_agent import BaselineAgent
from agents.declarative_agent import DeclarativeAgent
from agents.imperative_agent import ImperativeAgent
from agents.imperative_agent_v2 import ImperativeAgentV2
from agents.imperative_agent_v3 import ImperativeAgentV3
from agents.precondition_gate_agent import PreconditionGateAgent


def create_baseline_agent(tools, domain_policy, **kwargs):
    """Factory for BaselineAgent (tau2 LLMAgent + prompt caching, no skills)."""
    return BaselineAgent(
        tools=tools,
        domain_policy=domain_policy,
        llm=kwargs.get("llm"),
        llm_args=kwargs.get("llm_args"),
    )


def create_declarative_agent(tools, domain_policy, **kwargs):
    """Factory for DeclarativeAgent (v1 skill files: *.md)."""
    return DeclarativeAgent(
        tools=tools,
        domain_policy=domain_policy,
        llm=kwargs.get("llm"),
        llm_args=kwargs.get("llm_args"),
    )


def create_declarative_agent_v2(tools, domain_policy, **kwargs):
    """Factory for DeclarativeAgent with v2 skill files only (*-v2.md)."""
    return DeclarativeAgent(
        tools=tools,
        domain_policy=domain_policy,
        llm=kwargs.get("llm"),
        llm_args=kwargs.get("llm_args"),
        skills_pattern="*-v2.md",
    )


def create_imperative_agent(tools, domain_policy, **kwargs):
    """Factory for ImperativeAgent v1."""
    return ImperativeAgent(
        tools=tools,
        domain_policy=domain_policy,
        llm=kwargs.get("llm"),
        llm_args=kwargs.get("llm_args"),
    )


def create_imperative_agent_v2(tools, domain_policy, **kwargs):
    """Factory for ImperativeAgentV2 (expanded state machine with PLANNING phase)."""
    return ImperativeAgentV2(
        tools=tools,
        domain_policy=domain_policy,
        llm=kwargs.get("llm"),
        llm_args=kwargs.get("llm_args"),
    )


def create_imperative_agent_v3(tools, domain_policy, **kwargs):
    """Factory for ImperativeAgentV3 (deterministic task queue + state-driven transitions)."""
    return ImperativeAgentV3(
        tools=tools,
        domain_policy=domain_policy,
        llm=kwargs.get("llm"),
        llm_args=kwargs.get("llm_args"),
    )


def create_precondition_gate_agent(tools, domain_policy, **kwargs):
    """Factory for PreconditionGateAgent (baseline + hard verified-before-write gate)."""
    return PreconditionGateAgent(
        tools=tools,
        domain_policy=domain_policy,
        llm=kwargs.get("llm"),
        llm_args=kwargs.get("llm_args"),
    )


def register_all():
    """Register all custom agents with the tau2 registry."""
    registry.register_agent_factory(
        factory=create_baseline_agent,
        name="baseline_agent",
    )
    registry.register_agent_factory(
        factory=create_declarative_agent,
        name="declarative_agent",
    )
    registry.register_agent_factory(
        factory=create_declarative_agent_v2,
        name="declarative_agent_v2",
    )
    registry.register_agent_factory(
        factory=create_imperative_agent,
        name="imperative_agent",
    )
    registry.register_agent_factory(
        factory=create_imperative_agent_v2,
        name="imperative_agent_v2",
    )
    registry.register_agent_factory(
        factory=create_imperative_agent_v3,
        name="imperative_agent_v3",
    )
    registry.register_agent_factory(
        factory=create_precondition_gate_agent,
        name="precondition_gate_agent",
    )
    _register_revision_agents()


# --- IEEE Access revision controls (src/agents/imperative_ablations.py) -------
REVISION_AGENTS = {
    "imperative_v2_no_tool_restriction": "ImperativeNoToolRestriction",
    "imperative_v2_no_text_forcing": "ImperativeNoTextForcing",
    "imperative_v2_no_verification_phase": "ImperativeNoVerificationPhase",
    "imperative_v2_no_planning_phase": "ImperativeNoPlanningPhase",
    "imperative_v2_with_skills": "ImperativeWithSkills",
    "baseline_length_placebo": "BaselineLengthPlacebo",
}


def _register_revision_agents():
    import agents.imperative_ablations as abl

    def make(cls):
        def factory(tools, domain_policy, **kwargs):
            return cls(tools=tools, domain_policy=domain_policy,
                       llm=kwargs.get("llm"), llm_args=kwargs.get("llm_args"))
        return factory

    for name, cls_name in REVISION_AGENTS.items():
        registry.register_agent_factory(factory=make(getattr(abl, cls_name)), name=name)

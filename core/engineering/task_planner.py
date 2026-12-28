from pydantic import BaseModel, ConfigDict, Field, field_validator
from .command_runner import COMMANDS
from .test_runner import proposed_runner
from .execution_policy import CFG


class Plan(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    objective: str = Field(min_length=4, max_length=800)
    project: str = Field(min_length=1)
    evidence: list[str]
    files: list[str] = Field(max_length=10)
    steps: list[str] = Field(min_length=1, max_length=CFG["agent"]["maximum_plan_steps"])
    expected: str = Field(min_length=1)
    commands: list[list[str]] = Field(max_length=1)
    risks: list[str] = Field(min_length=1)
    strategy: str = Field(min_length=1)
    acceptance: list[str] = Field(min_length=1)

    @field_validator("commands")
    @classmethod
    def supported(cls, commands):
        if any(command not in COMMANDS.values() for command in commands):
            raise ValueError("Unsupported test command")
        return commands


def plan(task):
    info = task["evidence"]
    runner = proposed_runner(info, task["root"])
    strategy = "No supported test command detected in the sample"
    if runner:
        strategy = "Run "+runner+" after separate approval"
    if "pytest" in info.get("runners", []) and runner != "pytest":
        strategy += ". Pytest cases are outside this run. Check pytest availability in the backend environment."
    files = task["scope"]
    steps = ["Check relevant symbols in " + ", ".join(list(info["sample"])[:4])
             if info["sample"] else "Identify a supported source file before editing"]
    if files:
        for name in files:
            symbols = info["symbols"].get(name, [])
            if info["sample"][name] is None:
                steps.append("Create "+name+" for the requested behaviour")
            else:
                steps.append("Review minimal edit to "+name+(" near "+", ".join(symbols[:3]) if symbols else ""))
        steps.append("Approve the exact diff and checkpoint originals")
    else:
        steps.append("Clarify desired behaviour and select editable paths before implementation")
    if runner:
        steps.append("Request approval for "+runner+" and inspect the reported cases")
    steps.append("Review evidence and compare observed behaviour to the objective")
    return Plan(objective=task["objective"], project=task["project"],
                evidence=list(info["sample"]), files=files, steps=steps,
                expected=task["objective"] if files else "Inspection only",
                commands=[COMMANDS[runner]] if runner else [],
                risks=["Tests execute project code with user permissions and may change files or access the network",
                       "Sampled inspection can miss dependencies and regressions"],
                strategy=strategy,
                acceptance=[task["objective"], "Verify changes stay within scope", "Check targeted regressions and report untested paths"]).model_dump()

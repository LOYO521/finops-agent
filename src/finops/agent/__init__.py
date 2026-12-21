"""Agent 包：对外仅暴露运行时与核心数据契约。"""

from finops.agent.runtime import AgentEvent, AgentResult, run_analysis

__all__ = ["AgentEvent", "AgentResult", "run_analysis"]

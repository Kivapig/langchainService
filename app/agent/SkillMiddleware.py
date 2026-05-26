"""
SkillMiddleware.py
==================
将 skill 元信息（名称 + 描述）注入 System Prompt，
让 LLM 感知到有哪些 skill 可以调用，从而主动触发 load_skill 工具。

与 LangGraph (>=1.0) 的集成方式：
  在 create_react_agent 的 prompt 参数中传入
  SkillMiddleware.inject_skills_prompt。
  prompt callable 接收 state dict，返回消息列表。
"""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Union

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.agent.load_skills import SkillDict


class SkillMiddleware:
    """
    负责把 skill 摘要列表注入到 Agent 的 System Prompt。

    Usage
    -----
    middleware = SkillMiddleware(skills)
    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=middleware.inject_skills_prompt,   # 新版参数名
    )
    """

    _SKILLS_ADDENDUM_TMPL = (
        "\n\n## 可用 Skills（技能库）\n\n"
        "{skills_list}\n\n"
        "当你需要处理某类专业请求时，请先调用 `load_skill` 工具\n"
        "加载对应 skill 的详细说明，再按照说明完成任务。"
    )

    def __init__(self, skills: List[SkillDict]) -> None:
        self._skills = skills
        self._skills_prompt = self._build_skills_prompt(skills)

    # ── 内部构建 ──────────────────────────────────────────────────────────────

    @staticmethod
    def _build_skills_prompt(skills: List[SkillDict]) -> str:
        if not skills:
            return "（当前没有已注册的 skill）"
        lines = [f"- **{s['name']}**：{s['description']}" for s in skills]
        return "\n".join(lines)

    # ── 公开接口 ──────────────────────────────────────────────────────────────

    def inject_skills_prompt(
        self,
        state: Union[Dict[str, Any], Any],
    ) -> List[BaseMessage]:
        """
        LangGraph prompt callable。
        接收 state dict（含 "messages" 键），
        在消息列表前插入携带 skill 摘要的 SystemMessage，
        返回完整的消息列表供 LLM 使用。
        """
        # 从 state 中提取 messages
        if isinstance(state, dict):
            messages: List[BaseMessage] = list(state.get("messages", []))
        else:
            messages = list(getattr(state, "messages", []))

        addendum = self._SKILLS_ADDENDUM_TMPL.format(
            skills_list=self._skills_prompt
        )

        if messages and isinstance(messages[0], SystemMessage):
            # 已有 system message，追加 skill 摘要
            existing = messages[0].content or ""
            messages[0] = SystemMessage(content=existing + addendum)
        else:
            # 没有 system message，插入新的
            messages.insert(0, SystemMessage(content=addendum.strip()))

        return messages

    # ── 运行时动态更新 ────────────────────────────────────────────────────────

    def update_skills(self, skills: List[SkillDict]) -> None:
        """热更新 skill 列表（无需重启）。"""
        self._skills = skills
        self._skills_prompt = self._build_skills_prompt(skills)

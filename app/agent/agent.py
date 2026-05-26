"""
agent.py
========
基于 LangGraph ReAct 模式构建的 Agent。

全流程：
  1. 从 config.yaml 读取 LLM 配置（API Key / Model / Base URL / Timeout）
  2. 从本地 skills/ 目录（+ 可选远程 URL）加载所有 Skill
  3. 通过 SkillMiddleware 将 skill 摘要注入 System Prompt
  4. 通过 skills_tools (load_skill / view_skill_file / run_skill_script) 支持 skill 按需加载
  5. 提供同步 ask() 和异步 aask() / aask_stream() 接口供路由层调用

对外暴露：
  - get_agent()       : 返回已初始化的 AgentExecutor（单例）
  - ask(message)      : 同步问答（返回完整回复字符串）
  - aask(message)     : 异步问答（返回完整回复字符串）
  - aask_stream(msg)  : 异步流式问答（AsyncGenerator[str]）
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import AsyncGenerator, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from app.config import config
from app.agent.load_skills import load_all_skills, SkillDict
from app.agent.SkillMiddleware import SkillMiddleware
from app.agent.skills_tools import SKILL_TOOLS, init_tools

logger = logging.getLogger(__name__)

# ── 常量 ──────────────────────────────────────────────────────────────────────

_SKILLS_DIR = Path(__file__).parent / "skills"

_DEFAULT_SYSTEM_PROMPT = (
    "你是一个专业、友好的 AI 助手。\n"
    "请用中文回答用户的问题，回答要简洁、准确。\n"
    "遇到需要专业领域知识的问题，优先通过 load_skill 工具加载对应的技能指南。"
)

# ── 单例 ──────────────────────────────────────────────────────────────────────

_agent = None          # LangGraph CompiledGraph
_middleware: Optional[SkillMiddleware] = None
_skills: list[SkillDict] = []


# ── 初始化 ────────────────────────────────────────────────────────────────────

def _build_llm() -> ChatOpenAI:
    """从 config.yaml 的 agent.llm 节点构建 ChatOpenAI 实例。"""
    agent_cfg = config.get("agent", {})
    llm_cfg = agent_cfg.get("llm", {})

    api_key   = llm_cfg.get("LLM_API_KEY", "")
    model     = llm_cfg.get("LLM_MODEL_ID", "deepseek-chat")
    base_url  = llm_cfg.get("LLM_BASE_URL", "https://api.deepseek.com/v1")
    timeout   = int(llm_cfg.get("LLM_TIMEOUT", 60))

    if not api_key:
        raise ValueError("config.yaml 中 agent.llm.LLM_API_KEY 未配置")

    logger.info("LLM 配置：model=%s, base_url=%s, timeout=%ss", model, base_url, timeout)

    return ChatOpenAI(
        api_key=api_key,
        model=model,
        base_url=base_url,
        timeout=timeout,
        streaming=True,         # 支持流式
        temperature=0.7,
    )


def _load_skills() -> list[SkillDict]:
    """从 config.yaml 的 agent.skills.url（可选）+ 本地目录加载技能。"""
    agent_cfg = config.get("agent", {})
    skills_cfg = agent_cfg.get("skills", {}) or {}
    remote_url = (skills_cfg.get("url") or "").strip()

    return load_all_skills(
        local_dir=_SKILLS_DIR,
        remote_url=remote_url or None,
    )


def init_agent() -> None:
    """
    初始化 Agent（幂等，多次调用无副作用）。
    在 FastAPI startup 事件中调用。
    """
    global _agent, _middleware, _skills

    if _agent is not None:
        return

    logger.info("初始化 Agent...")

    # 1. 加载 skills
    _skills = _load_skills()

    # 2. 注入 skills 到工具层
    init_tools(_skills, _SKILLS_DIR)

    # 3. 构建 SkillMiddleware
    _middleware = SkillMiddleware(_skills)

    # 4. 构建 LLM
    llm = _build_llm()

    # 5. 构建 LangGraph ReAct Agent
    # 新版 langgraph (>=1.0) 使用 prompt 参数注入 state_modifier
    _agent = create_react_agent(
        model=llm,
        tools=SKILL_TOOLS,
        prompt=_middleware.inject_skills_prompt,
    )

    logger.info(
        "Agent 初始化完成：%d 个 skill，%d 个工具",
        len(_skills),
        len(SKILL_TOOLS),
    )


def get_agent():
    """返回已初始化的 agent（懒初始化）。"""
    if _agent is None:
        init_agent()
    return _agent


# ── 问答接口 ──────────────────────────────────────────────────────────────────

def _build_input(message: str) -> dict:
    """构造 LangGraph 输入消息列表。"""
    return {
        "messages": [
            SystemMessage(content=_DEFAULT_SYSTEM_PROMPT),
            HumanMessage(content=message),
        ]
    }


def ask(message: str) -> str:
    """
    同步问答（阻塞）。

    Parameters
    ----------
    message : str
        用户输入
    Returns
    -------
    str
        Agent 的完整回复
    """
    agent = get_agent()
    result = agent.invoke(_build_input(message))
    # LangGraph 返回 {"messages": [...]}，取最后一条 AI 消息
    messages = result.get("messages", [])
    for msg in reversed(messages):
        if hasattr(msg, "content") and msg.content:
            return str(msg.content)
    return ""


async def aask(message: str) -> str:
    """
    异步问答（一次性返回完整回复）。
    """
    agent = get_agent()
    result = await agent.ainvoke(_build_input(message))
    messages = result.get("messages", [])
    for msg in reversed(messages):
        if hasattr(msg, "content") and msg.content:
            return str(msg.content)
    return ""


async def aask_stream(message: str) -> AsyncGenerator[str, None]:
    """
    异步流式问答，逐 token 产出。

    Yields
    ------
    str
        每次产出的文本片段（token）
    """
    agent = get_agent()

    async for event in agent.astream_events(
        _build_input(message),
        version="v2",
    ):
        kind = event.get("event")
        # 只捕获 LLM 流式 token（chat_model_stream）
        if kind == "on_chat_model_stream":
            chunk = event.get("data", {}).get("chunk")
            if chunk and hasattr(chunk, "content") and chunk.content:
                yield str(chunk.content)

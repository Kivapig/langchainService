"""
skills_tools.py
===============
基于 LangChain @tool 实现三个 Skill 工具：
  - load_skill        : 按名称加载完整 skill 内容
  - view_skill_file   : 读取 skill 目录下的参考文件
  - run_skill_script  : 执行 skill 目录下的 .py / .sh 脚本
"""

from __future__ import annotations

import shlex
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, List, Optional

from langchain_core.tools import tool

if TYPE_CHECKING:
    from app.agent.load_skills import SkillDict

# ── 运行时 SKILLS 列表（由 agent.py 初始化后注入） ───────────────────────────
# 不在模块级直接加载，避免循环依赖和路径问题
_SKILLS: List["SkillDict"] = []
_SKILLS_DIR: Path = Path(__file__).parent / "skills"


def init_tools(skills: List["SkillDict"], skills_dir: Optional[Path] = None) -> None:
    """由 agent 初始化时调用，注入 skills 列表与目录路径。"""
    global _SKILLS, _SKILLS_DIR
    _SKILLS = skills
    if skills_dir is not None:
        _SKILLS_DIR = skills_dir


# ── 工具实现 ─────────────────────────────────────────────────────────────────

def _validate_path(base_dir: Path, target_path: str) -> Path:
    """路径安全校验：防止路径穿越攻击。"""
    abs_base = base_dir.resolve()
    abs_target = (abs_base / target_path).resolve()
    if not str(abs_target).startswith(str(abs_base)):
        raise ValueError(
            f"非法路径访问：{target_path} 超出允许目录"
        )
    return abs_target


@tool
def load_skill(skill_name: str) -> str:
    """
    按名称加载完整 skill 内容到 Agent 上下文。

    当你需要了解某种特定请求类型的处理方式时，调用此工具获取完整的
    操作指南、策略规则和流程说明。

    Args:
        skill_name: Skill 名称（如 "expense_reporting"、"travel_booking"）
    """
    for skill in _SKILLS:
        if skill["name"] == skill_name:
            return f"# Skill 已加载：{skill_name}\n\n{skill['content']}"

    available = ", ".join(s["name"] for s in _SKILLS) or "（暂无可用 skill）"
    return f"未找到 skill '{skill_name}'。可用 skill 列表：{available}"


@tool
def view_skill_file(skill_name: str, file_name: str) -> str:
    """
    查看指定 skill 目录下的参考文件（文档、配置、数据文件等）。

    Args:
        skill_name: Skill 名称
        file_name: 文件名（相对于 skill 目录）
    """
    try:
        skill_dir = _SKILLS_DIR / skill_name
        if not skill_dir.exists():
            return f"错误：skill '{skill_name}' 目录不存在。"

        safe_path = _validate_path(skill_dir, file_name)
        if not safe_path.exists():
            return f"错误：文件 '{file_name}' 在 skill '{skill_name}' 中不存在。"

        size = safe_path.stat().st_size
        if size > 1 * 1024 * 1024:
            return f"错误：文件过大（{size // 1024}KB），请指定更具体的路径。"

        return safe_path.read_text(encoding="utf-8")

    except ValueError as e:
        return f"安全错误：{e}"
    except Exception as e:
        return f"读取文件失败：{e}"


@tool
def run_skill_script(
    skill_name: str,
    script_name: str,
    arguments: Optional[str] = "",
) -> str:
    """
    执行指定 skill 目录下的脚本（支持 .py 和 .sh）。

    Args:
        skill_name: Skill 名称
        script_name: 脚本文件名
        arguments: 传给脚本的命令行参数（可选）
    """
    try:
        skill_dir = _SKILLS_DIR / skill_name
        safe_script = _validate_path(skill_dir, script_name)

        if not safe_script.exists():
            return f"错误：脚本 '{script_name}' 不存在。"

        if safe_script.suffix == ".py":
            cmd = ["python", str(safe_script)]
        elif safe_script.suffix == ".sh":
            cmd = ["bash", str(safe_script)]
        else:
            return f"错误：不支持的脚本类型 '{safe_script.suffix}'（仅支持 .py / .sh）。"

        if arguments:
            cmd.extend(shlex.split(arguments))

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
            cwd=str(skill_dir),
        )

        if result.returncode == 0:
            return f"脚本执行成功：\n{result.stdout}"
        else:
            return f"脚本执行失败（退出码 {result.returncode}）：\n{result.stderr}"

    except subprocess.TimeoutExpired:
        return "错误：脚本执行超时（60s 限制）。"
    except ValueError as e:
        return f"安全错误：{e}"
    except Exception as e:
        return f"执行脚本失败：{e}"


# ── 导出 ──────────────────────────────────────────────────────────────────────

# 供 agent.py 直接导入的工具列表
SKILL_TOOLS = [load_skill, view_skill_file, run_skill_script]

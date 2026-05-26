"""
load_skills.py
==============
扫描本地 skills/ 目录（或通过配置的远程 URL 拉取），
解析每个子目录下的 SKILL.md，返回统一格式的技能列表。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional, TypedDict

import requests
import yaml

logger = logging.getLogger(__name__)


# ── 数据结构 ─────────────────────────────────────────────────────────────────

class SkillDict(TypedDict):
    """单个 Skill 的元信息 + 正文内容。"""
    name: str
    description: str
    content: str          # SKILL.md 正文（去掉 frontmatter）
    source: str           # "local" | "remote"
    dir: Optional[str]    # 本地路径（仅 local）


# ── 工具函数 ─────────────────────────────────────────────────────────────────

def _parse_skill_md(content: str, fallback_name: str) -> tuple[str, str, str]:
    """
    解析 SKILL.md，返回 (name, description, body)。
    支持 YAML frontmatter（--- ... ---）格式。
    """
    parts = content.split("---", maxsplit=2)
    if len(parts) >= 3:
        try:
            meta = yaml.safe_load(parts[1].strip()) or {}
        except yaml.YAMLError:
            meta = {}
        name = str(meta.get("name", fallback_name))
        description = str(meta.get("description", f"Skill: {name}"))
        body = parts[2].strip()
    else:
        name = fallback_name
        description = f"Skill: {name}"
        body = content.strip()
    return name, description, body


# ── 加载函数 ─────────────────────────────────────────────────────────────────

def load_skills_from_dir(skills_dir: str | Path) -> List[SkillDict]:
    """
    扫描本地目录，解析每个子目录下的 SKILL.md。

    Parameters
    ----------
    skills_dir : str | Path
        相对于本文件的相对路径，或绝对路径。
    """
    skills: List[SkillDict] = []

    base_dir = Path(__file__).parent
    skills_path = (
        Path(skills_dir) if Path(skills_dir).is_absolute()
        else base_dir / skills_dir
    )

    if not skills_path.exists():
        logger.warning("skills 目录不存在，跳过本地加载：%s", skills_path)
        return skills

    for skill_dir in sorted(skills_path.iterdir()):
        if not skill_dir.is_dir():
            continue
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.exists():
            logger.debug("跳过（无 SKILL.md）：%s", skill_dir)
            continue

        try:
            raw = skill_file.read_text(encoding="utf-8")
            name, description, body = _parse_skill_md(raw, skill_dir.name)
            skills.append(
                SkillDict(
                    name=name,
                    description=description,
                    content=body,
                    source="local",
                    dir=str(skill_dir),
                )
            )
            logger.debug("加载本地 skill：%s", name)
        except Exception as exc:
            logger.error("加载 skill 失败 [%s]: %s", skill_dir, exc)

    logger.info("本地 skill 共加载 %d 个", len(skills))
    return skills


def load_skills_from_url(url: str) -> List[SkillDict]:
    """
    从远程 URL（JSON 或 YAML 格式）加载 skill 列表。

    期望的 JSON 结构：
    [
      { "name": "...", "description": "...", "content": "..." },
      ...
    ]
    """
    skills: List[SkillDict] = []
    if not url:
        return skills

    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()

        ct = resp.headers.get("Content-Type", "")
        if "yaml" in ct or url.endswith((".yaml", ".yml")):
            data = yaml.safe_load(resp.text)
        else:
            data = resp.json()

        for item in data:
            skills.append(
                SkillDict(
                    name=str(item.get("name", "unknown")),
                    description=str(item.get("description", "")),
                    content=str(item.get("content", "")),
                    source="remote",
                    dir=None,
                )
            )
        logger.info("远程 skill 共加载 %d 个（来源：%s）", len(skills), url)
    except Exception as exc:
        logger.error("远程 skill 加载失败 [%s]: %s", url, exc)

    return skills


def load_all_skills(
    local_dir: str | Path = "skills",
    remote_url: str | None = None,
) -> List[SkillDict]:
    """
    合并本地目录与远程 URL 的 skill，本地优先（同名时本地覆盖远程）。
    """
    local = load_skills_from_dir(local_dir)
    remote = load_skills_from_url(remote_url or "")

    # 以 name 去重，本地优先
    merged: dict[str, SkillDict] = {s["name"]: s for s in remote}
    for s in local:
        merged[s["name"]] = s

    result = list(merged.values())
    logger.info("合并后 skill 总计 %d 个", len(result))
    return result

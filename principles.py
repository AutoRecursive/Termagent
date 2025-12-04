"""Principles management for Termagent"""
import os
from pathlib import Path
from config import PRINCIPLES_FILE


def load_principles() -> str:
    """Load principles from ~/.termagent/principles"""
    if PRINCIPLES_FILE.exists():
        with open(PRINCIPLES_FILE, 'r', encoding='utf-8') as f:
            content = f.read().strip()
            if content:
                return content
    return ""


def save_principles(principles: str) -> None:
    """Save principles to ~/.termagent/principles"""
    with open(PRINCIPLES_FILE, 'w', encoding='utf-8') as f:
        f.write(principles.strip())


def add_principle(principle: str) -> None:
    """Add a new principle to the principles file"""
    existing = load_principles()
    if existing:
        new_content = f"{existing}\n\n{principle}"
    else:
        new_content = principle
    save_principles(new_content)


def get_principles_prompt() -> str:
    """Get formatted principles for prompt"""
    principles = load_principles()
    if principles:
        return f"\n\n## 用户原则 (User Principles):\n{principles}\n"
    return ""


"""User approval mechanism for command execution"""
import sys
import signal
from typing import Optional, Callable


class ApprovalCancelled(Exception):
    """Raised when user cancels approval"""
    pass


def request_approval(
    code: str,
    language: str = "shell",
    description: Optional[str] = None
) -> bool:
    """
    Request user approval before executing code/command.
    Returns True if approved, False if rejected.
    Raises ApprovalCancelled if interrupted.
    """
    # Display code block in Claude-style format
    print("\n" + "=" * 70)
    print(f"📋 准备执行 {language} 代码:")
    if description:
        print(f"   描述: {description}")
    print("-" * 70)
    
    # Format code block
    lines = code.split('\n')
    for i, line in enumerate(lines, 1):
        print(f"{i:4d} | {line}")
    
    print("-" * 70)
    print("⚠️  执行此代码可能会修改系统或文件，请确认是否继续？")
    print("=" * 70)
    
    # Request approval with interrupt handling
    try:
        while True:
            try:
                response = input("执行? [y/n]: ").strip().lower()
                if response in ['y', 'yes', '是']:
                    return True
                elif response in ['n', 'no', '否']:
                    return False
                else:
                    print("请输入 y (是) 或 n (否)")
            except (EOFError, KeyboardInterrupt):
                print("\n\n❌ 已取消")
                raise ApprovalCancelled("User cancelled approval")
    except KeyboardInterrupt:
        print("\n\n❌ 已取消")
        raise ApprovalCancelled("User cancelled approval")


def request_command_approval(
    command: str,
    working_directory: Optional[str] = None
) -> bool:
    """
    Request user approval before executing shell command.
    Returns True if approved, False if rejected.
    Raises ApprovalCancelled if interrupted.
    """
    # Display command in Claude-style format
    print("\n" + "=" * 70)
    print("📋 准备执行 shell 命令:")
    if working_directory:
        print(f"   工作目录: {working_directory}")
    print("-" * 70)
    print(f"$ {command}")
    print("-" * 70)
    print("⚠️  执行此命令可能会修改系统或文件，请确认是否继续？")
    print("=" * 70)
    
    # Request approval with interrupt handling
    try:
        while True:
            try:
                response = input("执行? [y/n]: ").strip().lower()
                if response in ['y', 'yes', '是']:
                    return True
                elif response in ['n', 'no', '否']:
                    return False
                else:
                    print("请输入 y (是) 或 n (否)")
            except (EOFError, KeyboardInterrupt):
                print("\n\n❌ 已取消")
                raise ApprovalCancelled("User cancelled approval")
    except KeyboardInterrupt:
        print("\n\n❌ 已取消")
        raise ApprovalCancelled("User cancelled approval")


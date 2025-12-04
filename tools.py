"""Tool definitions and execution for Termagent"""
import subprocess
import os
import base64
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
import json
from config import CODE_DIR, TEMP_DIR
from approval import request_approval, request_command_approval, ApprovalCancelled

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def get_tools_definition() -> List[Dict[str, Any]]:
    """Get tools definition for OpenAI API"""
    return [
        {
            "type": "function",
            "function": {
                "name": "execute_command",
                "description": "在终端执行命令。可以执行任何 shell 命令，包括运行脚本、安装包、操作文件等。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {
                            "type": "string",
                            "description": "要执行的 shell 命令"
                        },
                        "working_directory": {
                            "type": "string",
                            "description": "执行命令的工作目录（可选）"
                        }
                    },
                    "required": ["command"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "读取文件内容。支持文本文件和代码文件。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {
                            "type": "string",
                            "description": "要读取的文件路径（绝对路径或相对路径）"
                        },
                        "max_lines": {
                            "type": "integer",
                            "description": "最大读取行数（可选，默认读取全部）"
                        }
                    },
                    "required": ["file_path"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "write_file",
                "description": "写入或创建文件。如果文件存在则覆盖。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {
                            "type": "string",
                            "description": "文件路径（绝对路径或相对路径）"
                        },
                        "content": {
                            "type": "string",
                            "description": "要写入的文件内容"
                        }
                    },
                    "required": ["file_path", "content"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "list_directory",
                "description": "列出目录内容。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "directory_path": {
                            "type": "string",
                            "description": "要列出的目录路径（绝对路径或相对路径）"
                        }
                    },
                    "required": ["directory_path"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "read_image",
                "description": "读取图像文件并返回 base64 编码。支持常见图像格式（PNG, JPG, JPEG, GIF, WEBP 等）。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "image_path": {
                            "type": "string",
                            "description": "图像文件路径（绝对路径或相对路径）"
                        }
                    },
                    "required": ["image_path"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "execute_code",
                "description": "执行代码片段。支持 Python、Shell、JavaScript 等。代码会保存到 ~/.termagent/code/ 目录并执行。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "code": {
                            "type": "string",
                            "description": "要执行的代码"
                        },
                        "language": {
                            "type": "string",
                            "description": "代码语言（python, shell, javascript 等）",
                            "enum": ["python", "shell", "javascript", "bash", "sh"]
                        },
                        "save_file": {
                            "type": "boolean",
                            "description": "是否保存代码文件（默认 true）"
                        }
                    },
                    "required": ["code", "language"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "search_files",
                "description": "在目录中搜索文件或内容。支持文件名搜索和内容搜索。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pattern": {
                            "type": "string",
                            "description": "搜索模式（文件名或内容）"
                        },
                        "directory": {
                            "type": "string",
                            "description": "搜索目录（可选，默认当前目录）"
                        },
                        "file_type": {
                            "type": "string",
                            "description": "文件类型过滤（可选，如 .py, .txt 等）"
                        }
                    },
                    "required": ["pattern"]
                }
            }
        }
    ]


def execute_tool(
    tool_name: str,
    arguments: Dict[str, Any],
    require_approval: bool = True
) -> Dict[str, Any]:
    """Execute a tool and return result"""
    try:
        if tool_name == "execute_command":
            return execute_command(
                arguments.get("command"),
                arguments.get("working_directory"),
                require_approval=require_approval
            )
        elif tool_name == "read_file":
            return read_file(
                arguments.get("file_path"),
                arguments.get("max_lines")
            )
        elif tool_name == "write_file":
            return write_file(
                arguments.get("file_path"),
                arguments.get("content")
            )
        elif tool_name == "list_directory":
            return list_directory(arguments.get("directory_path"))
        elif tool_name == "read_image":
            return read_image(arguments.get("image_path"))
        elif tool_name == "execute_code":
            return execute_code(
                arguments.get("code"),
                arguments.get("language"),
                arguments.get("save_file", True),
                require_approval=require_approval
            )
        elif tool_name == "search_files":
            return search_files(
                arguments.get("pattern"),
                arguments.get("directory"),
                arguments.get("file_type")
            )
        else:
            return {"error": f"Unknown tool: {tool_name}"}
    except ApprovalCancelled:
        return {"error": "用户取消了执行", "cancelled": True}
    except Exception as e:
        return {"error": f"Tool execution error: {str(e)}"}


def execute_command(
    command: str,
    working_directory: Optional[str] = None,
    require_approval: bool = True
) -> Dict[str, Any]:
    """Execute a shell command"""
    try:
        # Request approval before execution
        if require_approval:
            try:
                approved = request_command_approval(command, working_directory)
                if not approved:
                    return {"error": "用户拒绝了执行", "cancelled": True}
            except ApprovalCancelled:
                return {"error": "用户取消了执行", "cancelled": True}
        
        cwd = Path(working_directory).expanduser() if working_directory else None
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=300  # 5 minute timeout
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode
        }
    except subprocess.TimeoutExpired:
        return {"error": "Command timeout (exceeded 5 minutes)"}
    except KeyboardInterrupt:
        return {"error": "命令执行被中断", "cancelled": True}
    except Exception as e:
        return {"error": f"Command execution error: {str(e)}"}


def read_file(file_path: str, max_lines: Optional[int] = None) -> Dict[str, Any]:
    """Read file content"""
    try:
        path = Path(file_path).expanduser()
        if not path.exists():
            return {"error": f"File not found: {file_path}"}
        
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            if max_lines:
                lines = []
                for i, line in enumerate(f):
                    if i >= max_lines:
                        break
                    lines.append(line)
                content = ''.join(lines)
                truncated = True
            else:
                content = f.read()
                truncated = False
        
        return {
            "success": True,
            "content": content,
            "truncated": truncated,
            "file_path": str(path)
        }
    except Exception as e:
        return {"error": f"File read error: {str(e)}"}


def write_file(file_path: str, content: str) -> Dict[str, Any]:
    """Write file content"""
    try:
        path = Path(file_path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return {
            "success": True,
            "file_path": str(path),
            "message": f"File written successfully"
        }
    except Exception as e:
        return {"error": f"File write error: {str(e)}"}


def list_directory(directory_path: str) -> Dict[str, Any]:
    """List directory contents"""
    try:
        path = Path(directory_path).expanduser()
        if not path.exists():
            return {"error": f"Directory not found: {directory_path}"}
        if not path.is_dir():
            return {"error": f"Not a directory: {directory_path}"}
        
        items = []
        for item in sorted(path.iterdir()):
            items.append({
                "name": item.name,
                "type": "directory" if item.is_dir() else "file",
                "size": item.stat().st_size if item.is_file() else None
            })
        
        return {
            "success": True,
            "items": items,
            "directory": str(path)
        }
    except Exception as e:
        return {"error": f"Directory listing error: {str(e)}"}


def read_image(image_path: str) -> Dict[str, Any]:
    """Read image and return base64 encoded"""
    try:
        if not HAS_PIL:
            return {"error": "PIL/Pillow not installed. Install with: pip install pillow"}
        
        path = Path(image_path).expanduser()
        if not path.exists():
            return {"error": f"Image not found: {image_path}"}
        
        # Open and validate image
        img = Image.open(path)
        img_format = img.format or "PNG"
        
        # Convert to RGB if necessary (for JPEG compatibility)
        if img_format in ["JPEG", "JPG"] and img.mode != "RGB":
            img = img.convert("RGB")
        
        # Save to bytes
        import io
        buffer = io.BytesIO()
        img.save(buffer, format=img_format)
        img_bytes = buffer.getvalue()
        
        # Encode to base64
        base64_str = base64.b64encode(img_bytes).decode('utf-8')
        
        return {
            "success": True,
            "base64": base64_str,
            "format": img_format,
            "size": img.size,
            "mode": img.mode,
            "image_path": str(path)
        }
    except Exception as e:
        return {"error": f"Image read error: {str(e)}"}


def execute_code(
    code: str,
    language: str,
    save_file: bool = True,
    require_approval: bool = True
) -> Dict[str, Any]:
    """Execute code snippet"""
    try:
        # Request approval before execution
        if require_approval:
            try:
                approved = request_approval(code, language)
                if not approved:
                    return {"error": "用户拒绝了执行", "cancelled": True}
            except ApprovalCancelled:
                return {"error": "用户取消了执行", "cancelled": True}
        
        import time
        timestamp = int(time.time())
        
        if language in ["python", "py"]:
            ext = ".py"
            if save_file:
                code_file = CODE_DIR / f"code_{timestamp}.py"
                with open(code_file, 'w', encoding='utf-8') as f:
                    f.write(code)
            
            result = subprocess.run(
                ["python3", "-c", code] if not save_file else ["python3", str(code_file)],
                capture_output=True,
                text=True,
                timeout=300
            )
            
        elif language in ["shell", "bash", "sh"]:
            ext = ".sh"
            if save_file:
                code_file = CODE_DIR / f"code_{timestamp}.sh"
                with open(code_file, 'w', encoding='utf-8') as f:
                    f.write(code)
                os.chmod(code_file, 0o755)
            
            result = subprocess.run(
                code if not save_file else ["bash", str(code_file)],
                shell=True,
                capture_output=True,
                text=True,
                timeout=300
            )
            
        elif language == "javascript":
            ext = ".js"
            if save_file:
                code_file = CODE_DIR / f"code_{timestamp}.js"
                with open(code_file, 'w', encoding='utf-8') as f:
                    f.write(code)
            
            result = subprocess.run(
                ["node", "-e", code] if not save_file else ["node", str(code_file)],
                capture_output=True,
                text=True,
                timeout=300
            )
        else:
            return {"error": f"Unsupported language: {language}"}
        
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode,
            "code_file": str(code_file) if save_file else None
        }
    except subprocess.TimeoutExpired:
        return {"error": "Code execution timeout (exceeded 5 minutes)"}
    except KeyboardInterrupt:
        return {"error": "代码执行被中断", "cancelled": True}
    except Exception as e:
        return {"error": f"Code execution error: {str(e)}"}


def search_files(pattern: str, directory: Optional[str] = None, file_type: Optional[str] = None) -> Dict[str, Any]:
    """Search for files or content"""
    try:
        import subprocess
        search_dir = Path(directory).expanduser() if directory else Path.cwd()
        
        if not search_dir.exists():
            return {"error": f"Directory not found: {directory}"}
        
        # Use find for file name search
        if file_type:
            find_cmd = f'find "{search_dir}" -name "*{pattern}*" -type f -name "*{file_type}"'
        else:
            find_cmd = f'find "{search_dir}" -name "*{pattern}*" -type f'
        
        result = subprocess.run(
            find_cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=60
        )
        
        files = [f.strip() for f in result.stdout.split('\n') if f.strip()]
        
        # Also try grep for content search
        grep_files = []
        if len(files) < 10:  # Only if not too many files
            try:
                grep_cmd = f'grep -r -l "{pattern}" "{search_dir}"' + (f' --include="*{file_type}"' if file_type else '')
                grep_result = subprocess.run(
                    grep_cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                grep_files = [f.strip() for f in grep_result.stdout.split('\n') if f.strip()]
            except:
                pass
        
        all_files = list(set(files + grep_files))
        
        return {
            "success": True,
            "files": all_files[:50],  # Limit to 50 results
            "count": len(all_files),
            "pattern": pattern,
            "directory": str(search_dir)
        }
    except Exception as e:
        return {"error": f"Search error: {str(e)}"}


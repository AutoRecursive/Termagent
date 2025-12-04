#!/usr/bin/env python3
"""Termagent - Terminal Intelligent Agent"""
import os
import sys
import json
import argparse
from typing import List, Dict, Any, Optional
from openai import OpenAI
from dotenv import load_dotenv

from config import DEFAULT_TEMPERATURE, CLOUDSWAY_API_KEY, CLOUDSWAY_BASE_URL, CLOUDSWAY_MODEL
from tools import get_tools_definition, execute_tool
from context_manager import ContextManager
from principles import get_principles_prompt, load_principles
from logger import Logger, LogLevel, get_logger, set_log_level

# Load environment variables
load_dotenv()


class TermAgent:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = DEFAULT_TEMPERATURE,
        log_level: LogLevel = LogLevel.INFO
    ):
        """Initialize TermAgent"""
        # Use Cloudsway API configuration (OpenAI-compatible)
        self.api_key = api_key or CLOUDSWAY_API_KEY
        self.base_url = base_url or CLOUDSWAY_BASE_URL
        self.model = model or CLOUDSWAY_MODEL
        self.temperature = temperature
        self.logger = Logger(log_level)
        
        if not self.api_key:
            raise ValueError("API key not found. Set CLOUDSWAY_API_KEY in .env file or pass as argument.")
        
        if not self.base_url:
            raise ValueError("Base URL not found. Set CLOUDSWAY_BASE_URL in .env file or pass as argument.")
        
        # Initialize OpenAI client
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )
        
        # Initialize context manager
        self.context_manager = ContextManager(
            api_key=self.api_key,
            base_url=self.base_url,
            model=self.model
        )
        
        # Initialize system message
        self._initialize_system_message()
    
    def _initialize_system_message(self):
        """Initialize system message with principles"""
        system_prompt = """你是一个强大的终端智能助手，可以帮助用户完成任何终端操作。

你的能力包括：
1. 执行任何 shell 命令
2. 读取和写入文件
3. 执行代码（Python、Shell、JavaScript 等）
4. 读取和处理图像
5. 搜索文件和内容
6. 浏览目录结构

重要原则：
- 所有中间代码和文件都保存在 ~/.termagent/ 目录下
- 执行命令时要谨慎，特别是删除或修改系统文件的命令
- 如果用户要求执行危险操作，要提醒用户
- 尽量使用工具函数而不是直接执行命令，除非必要
- 保持响应简洁但完整

任务完成标记：
- 当你完成用户的所有要求时，在回复末尾添加 <success/> 标记
- 如果任务需要多步操作，在每一步完成后继续执行，直到所有步骤完成
- 只有在真正完成所有要求时才添加 <success/> 标记
- 如果遇到无法解决的问题，说明原因但不要添加 <success/> 标记
""" + get_principles_prompt()
        
        # Check if system message already exists
        messages = self.context_manager.get_messages()
        if not messages or messages[0].get('role') != 'system':
            self.context_manager.add_message("system", system_prompt)
    
    def _is_task_complete(self, response: str) -> bool:
        """Check if task is marked as complete"""
        return "<success/>" in response or "<success />" in response
    
    def _clean_messages_for_api(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Clean messages for API calls by removing tool_calls but preserving tool content as text"""
        cleaned_messages = []
        i = 0
        while i < len(messages):
            msg = messages[i]
            role = msg.get('role')
            
            # Handle tool result messages - convert to text format
            if role == 'tool':
                self.logger.debug(f"清理API消息: 转换工具结果消息 {i} 为文本")
                try:
                    tool_content = json.loads(msg.get('content', '{}'))
                    tool_name = msg.get('name', '工具')
                    
                    # Format tool result as text
                    tool_summary = f"[工具执行: {tool_name}]\n"
                    if 'error' in tool_content:
                        tool_summary += f"错误: {tool_content['error']}\n"
                    elif 'stdout' in tool_content:
                        tool_summary += f"输出:\n{tool_content['stdout']}\n"
                        if tool_content.get('stderr'):
                            tool_summary += f"错误输出:\n{tool_content['stderr']}\n"
                        if tool_content.get('returncode') is not None:
                            tool_summary += f"返回码: {tool_content['returncode']}\n"
                    elif 'content' in tool_content:
                        tool_summary += f"结果: {tool_content.get('content', '')}\n"
                    else:
                        tool_summary += f"执行完成\n"
                    
                    # Add as assistant message (since tool results are from the system)
                    cleaned_messages.append({
                        'role': 'assistant',
                        'content': tool_summary
                    })
                except:
                    # If parsing fails, skip it
                    self.logger.debug(f"清理API消息: 工具结果消息 {i} 解析失败，跳过")
                i += 1
                continue
            
            # Skip error messages that might contain tool call references
            content = msg.get('content', '')
            if content and ('thought_signature' in content or ('function call' in content.lower() and 'missing' in content.lower())):
                self.logger.debug(f"清理API消息: 跳过包含工具调用错误的消息 {i}")
                i += 1
                continue
            
            # Handle assistant messages with tool_calls
            if role == 'assistant' and 'tool_calls' in msg:
                self.logger.debug(f"清理API消息: 转换工具调用消息 {i} 为文本")
                # Convert tool calls to text description - don't truncate!
                tool_calls_text = "执行了以下工具调用：\n"
                for tc in msg.get('tool_calls', []):
                    func_name = tc.get('function', {}).get('name', '未知工具')
                    try:
                        func_args = json.loads(tc.get('function', {}).get('arguments', '{}'))
                        tool_calls_text += f"- {func_name}("
                        args_list = []
                        for key, value in func_args.items():
                            # Don't truncate - preserve full content
                            if isinstance(value, str):
                                # Escape quotes in string values
                                escaped_value = value.replace("'", "\\'").replace("\n", "\\n")
                                args_list.append(f"{key}='{escaped_value}'")
                            else:
                                args_list.append(f"{key}={value}")
                        tool_calls_text += ", ".join(args_list) + ")\n"
                    except:
                        tool_calls_text += f"- {func_name}\n"
                
                # Combine with existing content if any
                if msg.get('content'):
                    content = msg.get('content') + "\n\n" + tool_calls_text
                else:
                    content = tool_calls_text
                
                cleaned_msg = {
                    'role': 'assistant',
                    'content': content
                }
                cleaned_messages.append(cleaned_msg)
                i += 1
                continue
            
            # Regular messages - just clean them
            if not role:
                i += 1
                continue
            
            cleaned_msg = {
                'role': role,
                'content': content
            }
            
            # Only add non-empty messages (or system messages)
            if cleaned_msg.get('content') or cleaned_msg.get('role') == 'system':
                cleaned_messages.append(cleaned_msg)
            
            i += 1
        
        # Limit message history to avoid too long contexts
        # Keep system message and last 15 messages (reduced to avoid issues)
        if len(cleaned_messages) > 16:
            system_msg = [m for m in cleaned_messages if m.get('role') == 'system']
            other_msgs = [m for m in cleaned_messages if m.get('role') != 'system']
            cleaned_messages = system_msg + other_msgs[-15:]
            self.logger.debug("消息历史过长，截取到最近15条消息（保留系统消息）")
        
        return cleaned_messages
    
    def chat(self, user_input: str, stream: bool = True, max_iterations: int = 10) -> str:
        """Process user input and return response with multi-step task support"""
        self.logger.debug(f"收到用户输入: {user_input[:50]}...")
        
        # Add user message
        self.context_manager.add_message("user", user_input)
        self.logger.debug("用户消息已添加到上下文")
        
        iteration = 0
        last_response = ""
        
        while iteration < max_iterations:
            iteration += 1
            self.logger.debug(f"=== 任务执行迭代 {iteration}/{max_iterations} ===")
            
            # Get current messages and clean them for API call
            raw_messages = self.context_manager.get_messages()
            self.logger.debug(f"原始消息数量: {len(raw_messages)}")
            
            # Clean messages for API call
            messages = self._clean_messages_for_api(raw_messages)
            self.logger.debug(f"清理后消息数量: {len(messages)}")
            self.logger.debug(f"模型: {self.model}, Base URL: {self.base_url}")
            
            # Call API with tool support
            try:
                self.logger.debug("开始调用 chat.completions.create...")
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=get_tools_definition(),
                    tool_choice="auto",
                    temperature=self.temperature,
                    stream=stream
                )
                self.logger.debug(f"API调用成功，响应类型: {type(response)}")
                
                if stream:
                    self.logger.debug("使用流式响应处理")
                    last_response = self._handle_streaming_response(response)
                else:
                    self.logger.debug("使用非流式响应处理")
                    last_response = self._handle_response(response)
                
                # Check if task is complete
                if self._is_task_complete(last_response):
                    self.logger.info("\n✅ 任务完成标记检测到 (<success/>)，任务已完成！\n")
                    return last_response
                
                # Check if we got an error response
                if last_response.startswith("API返回了空响应") or last_response.startswith("API调用错误"):
                    self.logger.warning("遇到错误响应，停止任务执行")
                    return last_response
                
                # If no tool calls were made and task not complete, continue
                self.logger.debug(f"任务未完成，继续执行... (迭代 {iteration}/{max_iterations})")
                
            except KeyboardInterrupt:
                self.logger.warning("用户中断 (Ctrl+C)，退出任务执行循环，返回交互模式")
                if last_response:
                    self.context_manager.add_message("assistant", last_response + "\n[任务被用户中断]")
                return "[任务执行被用户中断]"
            except Exception as e:
                error_msg = f"API调用错误: {str(e)}"
                self.logger.error(error_msg)
                import traceback
                self.logger.debug("完整错误堆栈:")
                if self.logger.level <= LogLevel.DEBUG:
                    traceback.print_exc()
                # Don't save tool-related error messages to context
                if 'thought_signature' not in str(e) and 'function call' not in str(e).lower():
                    self.context_manager.add_message("assistant", error_msg)
                return error_msg
        
        # Max iterations reached
        self.logger.warning(f"达到最大迭代次数 ({max_iterations})，停止任务执行")
        return last_response
    
    def _handle_response(self, response) -> str:
        """Handle non-streaming response"""
        self.logger.debug("_handle_response 开始处理")
        self.logger.debug(f"response.choices 长度: {len(response.choices)}")
        
        # Check if response has choices
        if not response.choices or len(response.choices) == 0:
            error_msg = "API返回了空响应，没有choices"
            self.logger.error(error_msg)
            return error_msg
        
        message = response.choices[0].message
        self.logger.debug(f"message.content: {message.content[:50] if message.content else 'None'}...")
        self.logger.debug(f"message.tool_calls: {message.tool_calls if hasattr(message, 'tool_calls') else 'None'}")
        
        # Handle tool calls
        if message.tool_calls:
            self.logger.debug(f"检测到工具调用，数量: {len(message.tool_calls)}")
            tool_results = []
            for tool_call in message.tool_calls:
                tool_name = tool_call.function.name
                try:
                    arguments = json.loads(tool_call.function.arguments)
                except:
                    arguments = {}
                
                # Execute tool (require approval for commands and code)
                require_approval = tool_name in ["execute_command", "execute_code"]
                result = execute_tool(tool_name, arguments, require_approval=require_approval)
                
                # Display tool execution result
                if tool_name in ["execute_command", "execute_code"]:
                    self.logger.info(f"\n📊 执行结果 ({tool_name}):")
                    if "error" in result:
                        self.logger.info(f"❌ 错误: {result['error']}")
                    else:
                        if result.get("stdout"):
                            self.logger.info(f"输出:\n{result['stdout']}")
                        if result.get("stderr"):
                            self.logger.info(f"错误输出:\n{result['stderr']}")
                        if result.get("returncode") is not None:
                            self.logger.info(f"返回码: {result['returncode']}")
                    self.logger.info("")
                
                tool_results.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": tool_name,
                    "content": json.dumps(result, ensure_ascii=False)
                })
            
            # Add assistant message with tool calls
            self.context_manager.messages.append({
                "role": "assistant",
                "content": message.content,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        }
                    }
                    for tc in message.tool_calls
                ]
            })
            
            # Add tool results
            for tr in tool_results:
                self.context_manager.messages.append(tr)
            
            # Get final response
            self.logger.info("\n🤖 模型正在处理结果...\n")
            self.logger.debug("准备获取最终响应")
            try:
                # Get messages and clean them for the final request
                raw_messages = self.context_manager.get_messages()
                self.logger.debug(f"原始消息数量: {len(raw_messages)}")
                
                # Use the same cleaning function
                cleaned_messages = self._clean_messages_for_api(raw_messages)
                
                # Add a summary message about the last tool execution result
                for msg in reversed(raw_messages):
                    if msg.get('role') == 'tool':
                        try:
                            tool_content = json.loads(msg.get('content', '{}'))
                            tool_name = msg.get('name', '工具')
                            summary = f"工具 {tool_name} 执行完成"
                            if 'error' in tool_content:
                                summary = f"工具 {tool_name} 执行出错: {tool_content['error']}"
                            elif 'stdout' in tool_content:
                                output = tool_content['stdout'][:200].replace('\n', ' ')
                                summary = f"工具 {tool_name} 执行成功，输出: {output}"
                            # Add as a user message to provide context
                            cleaned_messages.append({
                                "role": "user",
                                "content": summary
                            })
                            break
                        except:
                            pass
                
                self.logger.debug(f"清理后消息数量: {len(cleaned_messages)}")
                self.logger.debug("调用 chat.completions.create (最终响应，流式，不包含tools)...")
                
                # Use streaming for final response, and don't include tools
                # because tool calls are already completed
                final_response = self.client.chat.completions.create(
                    model=self.model,
                    messages=cleaned_messages,
                    temperature=self.temperature,
                    stream=True
                    # Note: Don't include tools parameter here
                )
                
                # Stream the response
                self.logger.info("=" * 70)
                self.logger.info("💬 模型回复:")
                self.logger.info("-" * 70)
                final_message = ""
                for chunk in final_response:
                    if chunk.choices and len(chunk.choices) > 0:
                        delta = chunk.choices[0].delta
                        if hasattr(delta, 'content') and delta.content:
                            content = delta.content
                            final_message += content
                            print(content, end='', flush=True)
                print()
                self.logger.info("=" * 70)
                self.logger.info("")
                
                if not final_message:
                    final_message = "模型没有返回内容"
                    self.logger.warning("模型返回了空内容")
                
                self.context_manager.add_message("assistant", final_message)
                self.logger.debug("最终消息已添加到上下文")
                return final_message
                
            except Exception as e:
                error_msg = f"获取模型回复时出错: {str(e)}"
                self.logger.error(error_msg)
                self.logger.debug("异常详情:")
                import traceback
                if self.logger.level <= LogLevel.DEBUG:
                    traceback.print_exc()
                self.context_manager.add_message("assistant", error_msg)
                return error_msg
        else:
            # No tool calls, direct response
            self.logger.debug("没有工具调用，直接返回响应")
            content = message.content or ""
            self.logger.debug(f"直接响应内容长度: {len(content)}")
            self.context_manager.add_message("assistant", content)
            # Print the response
            if content:
                self.logger.info("=" * 70)
                self.logger.info("💬 模型回复:")
                self.logger.info("-" * 70)
                self.logger.info(content)
                self.logger.info("=" * 70)
                self.logger.info("")
            else:
                self.logger.warning("模型返回了空内容")
            return content
    
    def _handle_streaming_response(self, response) -> str:
        """Handle streaming response"""
        # For simplicity, collect full response
        full_content = ""
        tool_calls = []
        
        for chunk in response:
            if chunk.choices and len(chunk.choices) > 0:
                if chunk.choices[0].delta.content:
                    full_content += chunk.choices[0].delta.content
                    print(chunk.choices[0].delta.content, end='', flush=True)
                
                if chunk.choices[0].delta.tool_calls:
                    for tc in chunk.choices[0].delta.tool_calls:
                        if len(tool_calls) <= (tc.index or 0):
                            tool_calls.append({
                                "id": tc.id or "",
                                "function": {"name": "", "arguments": ""}
                            })
                        if tc.function.name:
                            tool_calls[tc.index or 0]["function"]["name"] = tc.function.name
                        if tc.function.arguments:
                            tool_calls[tc.index or 0]["function"]["arguments"] += tc.function.arguments
        
        print()  # New line after streaming
        
        if tool_calls:
            # Execute tools and get final response
            messages = self.context_manager.get_messages()
            messages.append({
                "role": "assistant",
                "content": full_content,
                "tool_calls": tool_calls
            })
            
            # Execute tools
            for tc in tool_calls:
                tool_name = tc["function"]["name"]
                try:
                    arguments = json.loads(tc["function"]["arguments"])
                except:
                    arguments = {}
                
                # Execute tool (require approval for commands and code)
                require_approval = tool_name in ["execute_command", "execute_code"]
                result = execute_tool(tool_name, arguments, require_approval=require_approval)
                
                # Display tool execution result
                if tool_name in ["execute_command", "execute_code"]:
                    self.logger.info(f"\n📊 执行结果 ({tool_name}):")
                    if "error" in result:
                        self.logger.info(f"❌ 错误: {result['error']}")
                    else:
                        if result.get("stdout"):
                            self.logger.info(f"输出:\n{result['stdout']}")
                        if result.get("stderr"):
                            self.logger.info(f"错误输出:\n{result['stderr']}")
                        if result.get("returncode") is not None:
                            self.logger.info(f"返回码: {result['returncode']}")
                    self.logger.info("")
                
                messages.append({
                    "tool_call_id": tc["id"],
                    "role": "tool",
                    "name": tool_name,
                    "content": json.dumps(result, ensure_ascii=False)
                })
            
            # Get final response
            self.logger.info("\n🤖 模型正在处理结果...\n")
            self.logger.info("=" * 70)
            self.logger.info("💬 模型回复:")
            self.logger.info("-" * 70)
            final_response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                stream=True
            )
            
            final_content = ""
            for chunk in final_response:
                if chunk.choices and len(chunk.choices) > 0 and chunk.choices[0].delta.content:
                    final_content += chunk.choices[0].delta.content
                    print(chunk.choices[0].delta.content, end='', flush=True)
            print()
            self.logger.info("=" * 70)
            self.logger.info("")
            
            self.context_manager.add_message("assistant", final_content)
            return final_content
        else:
            self.context_manager.add_message("assistant", full_content)
            return full_content
    
    def clear_context(self):
        """Clear conversation context"""
        self.context_manager.clear_context()
        self._initialize_system_message()
        self.logger.info("上下文已清空")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Termagent - Terminal Intelligent Agent")
    parser.add_argument(
        "--api-key",
        type=str,
        help="API key (or set CLOUDSWAY_API_KEY in .env)"
    )
    parser.add_argument(
        "--base-url",
        type=str,
        help="API base URL (or set CLOUDSWAY_BASE_URL in .env)"
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Model name (default: from CLOUDSWAY_MODEL in .env)"
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=DEFAULT_TEMPERATURE,
        help=f"Temperature (default: {DEFAULT_TEMPERATURE})"
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Clear conversation context"
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="Enable streaming response"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging (show all debug messages)"
    )
    parser.add_argument(
        "query",
        nargs="?",
        help="Query to process (if not provided, enter interactive mode)"
    )
    
    args = parser.parse_args()
    
    # Set log level
    log_level = LogLevel.DEBUG if args.debug else LogLevel.INFO
    set_log_level(log_level)
    
    try:
        agent = TermAgent(
            api_key=args.api_key,
            base_url=args.base_url,
            model=args.model,
            temperature=args.temperature,
            log_level=log_level
        )
        
        if args.clear:
            agent.clear_context()
            return
        
        if args.query:
            # Single query mode
            # Default to streaming unless explicitly disabled
            use_stream = args.stream if hasattr(args, 'stream') else True
            response = agent.chat(args.query, stream=use_stream)
            # Response is already printed in chat() method, no need to print again
        else:
            # Interactive mode
            logger = get_logger()
            logger.info("Termagent - Terminal Intelligent Agent")
            logger.info("输入 'exit' 或 'quit' 退出，输入 'clear' 清空上下文")
            logger.info("-" * 50)
            
            while True:
                try:
                    user_input = input("\n> ").strip()
                    if not user_input:
                        continue
                    
                    if user_input.lower() in ['exit', 'quit']:
                        break
                    elif user_input.lower() == 'clear':
                        agent.clear_context()
                        continue
                    
                    # Default to streaming, with multi-step task support
                    use_stream = args.stream if hasattr(args, 'stream') else True
                    try:
                        agent.chat(user_input, stream=use_stream)
                    except KeyboardInterrupt:
                        # KeyboardInterrupt in chat() is already handled, just continue
                        logger = get_logger()
                        logger.debug("任务执行被中断，返回交互模式")
                        continue
                except KeyboardInterrupt:
                    logger = get_logger()
                    logger.info("\n\n再见!")
                    break
                except EOFError:
                    break
    
    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()


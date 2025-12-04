"""Context management with summarization"""
import json
from pathlib import Path
from typing import List, Dict, Any
from config import CONTEXT_FILE, MAX_CONTEXT_TOKENS, SUMMARY_THRESHOLD
from openai import OpenAI
import os

# Initialize tokenizer (lazy loading to avoid network issues on import)
_encoding = None

def get_encoding():
    """Get tiktoken encoding, with fallback if network fails"""
    global _encoding
    if _encoding is None:
        try:
            import tiktoken
            try:
                _encoding = tiktoken.encoding_for_model("gpt-4")
            except Exception as e:
                try:
                    _encoding = tiktoken.get_encoding("cl100k_base")
                except Exception as e2:
                    # If all else fails, use a simple character-based fallback
                    # This is not accurate but allows the program to run
                    class SimpleEncoding:
                        def encode(self, text):
                            # Rough approximation: 1 token ≈ 4 characters
                            return list(range(len(text) // 4 + 1))
                    _encoding = SimpleEncoding()
        except ImportError:
            # tiktoken not installed, use fallback
            class SimpleEncoding:
                def encode(self, text):
                    # Rough approximation: 1 token ≈ 4 characters
                    return list(range(len(text) // 4 + 1))
            _encoding = SimpleEncoding()
    return _encoding


def count_tokens(text: str) -> int:
    """Count tokens in text"""
    enc = get_encoding()
    if hasattr(enc, 'encode'):
        return len(enc.encode(text))
    else:
        # Fallback: rough approximation
        return len(text) // 4 + 1


class ContextManager:
    def __init__(self, api_key: str = None, base_url: str = None, model: str = "gpt-4o"):
        """Initialize context manager"""
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL")
        self.model = model
        self.client = None
        if self.api_key:
            self.client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url
            )
        self.messages: List[Dict[str, Any]] = []
        self.load_context()

    def load_context(self) -> None:
        """Load context from file"""
        if CONTEXT_FILE.exists():
            try:
                with open(CONTEXT_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.messages = data.get('messages', [])
            except:
                self.messages = []

    def save_context(self) -> None:
        """Save context to file"""
        with open(CONTEXT_FILE, 'w', encoding='utf-8') as f:
            json.dump({'messages': self.messages}, f, ensure_ascii=False, indent=2)

    def add_message(self, role: str, content: str) -> None:
        """Add a message to context"""
        self.messages.append({"role": role, "content": content})
        self.check_and_summarize()
        self.save_context()

    def get_messages(self) -> List[Dict[str, Any]]:
        """Get current messages"""
        return self.messages.copy()

    def get_context_tokens(self) -> int:
        """Calculate total tokens in context"""
        total = 0
        for msg in self.messages:
            content = msg.get('content', '')
            if isinstance(content, str):
                total += count_tokens(content)
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and 'text' in item:
                        total += count_tokens(item['text'])
        return total

    def check_and_summarize(self) -> None:
        """Check if context is too long and summarize if needed"""
        tokens = self.get_context_tokens()
        if tokens > MAX_CONTEXT_TOKENS * SUMMARY_THRESHOLD and self.client:
            self.summarize_context()

    def summarize_context(self) -> None:
        """Summarize old messages and keep recent ones"""
        if not self.client or len(self.messages) < 3:
            return

        # Keep system message and last few messages
        system_msgs = [msg for msg in self.messages if msg.get('role') == 'system']
        recent_msgs = self.messages[-5:]  # Keep last 5 messages
        
        # Messages to summarize
        to_summarize = self.messages[len(system_msgs):-5] if len(self.messages) > len(system_msgs) + 5 else []
        
        if not to_summarize:
            return

        # Create summary prompt
        conversation_text = "\n".join([
            f"{msg['role']}: {msg.get('content', '')}" 
            for msg in to_summarize
        ])
        
        summary_prompt = f"""请总结以下对话内容，保留重要信息和上下文，使其简洁但完整：

{conversation_text}

总结："""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": summary_prompt}],
                temperature=0.3,
                max_tokens=1000
            )
            summary = response.choices[0].message.content
            
            # Replace old messages with summary
            self.messages = system_msgs + [
                {"role": "assistant", "content": f"[历史对话总结] {summary}"}
            ] + recent_msgs
            
            self.save_context()
        except Exception as e:
            print(f"警告: 上下文总结失败: {e}")

    def clear_context(self) -> None:
        """Clear all context"""
        self.messages = []
        self.save_context()


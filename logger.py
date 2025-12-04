"""Logging system for Termagent"""
import sys
from enum import IntEnum
from typing import Optional


class LogLevel(IntEnum):
    """Log levels"""
    DEBUG = 0
    INFO = 1
    WARNING = 2
    ERROR = 3


class Logger:
    """Simple logger with levels"""
    
    def __init__(self, level: LogLevel = LogLevel.INFO):
        self.level = level
    
    def debug(self, message: str):
        """Print debug message"""
        if self.level <= LogLevel.DEBUG:
            print(f"[DEBUG] {message}", file=sys.stderr)
    
    def info(self, message: str):
        """Print info message"""
        if self.level <= LogLevel.INFO:
            print(message)
    
    def warning(self, message: str):
        """Print warning message"""
        if self.level <= LogLevel.WARNING:
            print(f"⚠️  {message}")
    
    def error(self, message: str):
        """Print error message"""
        if self.level <= LogLevel.ERROR:
            print(f"❌ {message}")


# Global logger instance
_logger: Optional[Logger] = None


def get_logger() -> Logger:
    """Get global logger instance"""
    global _logger
    if _logger is None:
        _logger = Logger(LogLevel.INFO)
    return _logger


def set_log_level(level: LogLevel):
    """Set global log level"""
    global _logger
    if _logger is None:
        _logger = Logger(level)
    else:
        _logger.level = level


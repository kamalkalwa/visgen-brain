# utils/logger.py

import logging
import os
import sys

env = os.getenv('ENV', 'dev')

class LogLevel:
    DEBUG = logging.DEBUG
    INFO = logging.INFO
    WARNING = logging.WARNING
    ERROR = logging.ERROR
    CRITICAL = logging.CRITICAL

class CustomLogger(logging.Logger):
    def _log(self, level, msg, args, exc_info=None, extra=None, stack_info=False, stacklevel=1):
        # Increase stacklevel by 1 to skip this method in the stack
        super()._log(level, msg, args, exc_info, extra, stack_info, stacklevel + 1)

class Logger:
    # ANSI escape codes for colors
    COLORS = {
        'DEBUG': '\033[94m',  # Blue
        'INFO': '\033[92m',   # Green
        'WARNING': '\033[93m', # Yellow
        'ERROR': '\033[91m',   # Red
        'CRITICAL': '\033[41m', # White text on Red background
        'RESET': '\033[0m'     # Reset to default
    }

    def __init__(self, name: str, env: str):
        self.logger = CustomLogger(name)
        self.env = env
        self.setup_logger()

    def setup_logger(self):
        level = LogLevel.DEBUG if self.env == 'dev' else LogLevel.INFO
        self.logger.setLevel(level)

        # Updated formatter to include filename and line number
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s')

        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

        # File handler
        log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs')
        os.makedirs(log_dir, exist_ok=True)
        file_handler = logging.FileHandler(os.path.join(log_dir, f'{self.env}.log'))
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

    def debug(self, message):
        self.logger.debug(f"{self.COLORS['DEBUG']}DEBUG: {message}{self.COLORS['RESET']}", stacklevel=2)

    def info(self, message):
        self.logger.info(f"{self.COLORS['INFO']}INFO: {message}{self.COLORS['RESET']}", stacklevel=2)

    def warning(self, message):
        self.logger.warning(f"{self.COLORS['WARNING']}WARNING: {message}{self.COLORS['RESET']}", stacklevel=2)

    def error(self, message):
        self.logger.error(f"{self.COLORS['ERROR']}ERROR: {message}{self.COLORS['RESET']}", stacklevel=2)

    def critical(self, message):
        self.logger.critical(f"{self.COLORS['CRITICAL']}CRITICAL: {message}{self.COLORS['RESET']}", stacklevel=2)

    def set_level(self, level):
        self.logger.setLevel(level)


logger = Logger(__name__, env='dev')
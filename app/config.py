import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    QUERY: str = os.getenv('QUERY', 'пальто из натуральной шерсти')
    WORKERS: int = int(os.getenv('WORKERS', 5))
    TIMEOUT: int = int(os.getenv('TIMEOUT', 5))
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')


config = Config()

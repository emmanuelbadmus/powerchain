from typing import Callable, Optional, Dict, Any
from dataclasses import dataclass

@dataclass
class McpTool:
    name: str
    description: str
    schema: Dict[str, Any]
    func: Callable

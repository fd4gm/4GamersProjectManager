"""Registra a API instalada, sem assumir parâmetros de outra versão."""
import dataclasses
import importlib.metadata
import inspect
import json

import claude_agent_sdk as sdk

print(json.dumps({
    "versao": importlib.metadata.version("claude-agent-sdk"),
    "query": str(inspect.signature(sdk.query)),
    "opcoes": str(inspect.signature(sdk.ClaudeAgentOptions)),
    "resultado": [f.name for f in dataclasses.fields(sdk.ResultMessage)],
}, ensure_ascii=False, indent=2))

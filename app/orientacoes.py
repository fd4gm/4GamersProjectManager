"""Contexto da execução: mensagens entram somente na sessão ativa do job."""
from contextvars import ContextVar

execucao_atual = ContextVar('execucao_atual', default=None)

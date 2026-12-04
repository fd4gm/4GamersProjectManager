"""Subprocessos sem shell, UTF-8, prioridade baixa e cancelamento."""
import asyncio
import os
import subprocess


async def executar(cmd, cwd=None, timeout=3600, env=None, stdin=None):
    flags = (subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW) if os.name == 'nt' else 0
    proc = await asyncio.create_subprocess_exec(*map(str, cmd), cwd=cwd,
        env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', **(env or {})},
        creationflags=flags, stdin=asyncio.subprocess.PIPE if stdin is not None else None,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(proc.communicate(stdin.encode('utf-8') if isinstance(stdin,str) else stdin), timeout)
    except (asyncio.CancelledError, TimeoutError):
        if proc.returncode is None:
            if os.name=='nt':
                killer=await asyncio.create_subprocess_exec('taskkill','/PID',str(proc.pid),'/T','/F',creationflags=subprocess.CREATE_NO_WINDOW,
                    stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
                await killer.wait()
            else:proc.kill()
        await proc.wait()
        raise
    return {'comando': subprocess.list2cmdline(list(map(str, cmd))), 'codigo': proc.returncode,
            'stdout': out.decode('utf-8', 'replace'), 'stderr': err.decode('utf-8', 'replace')}

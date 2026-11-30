"""Garante CUDA antes de chamar o script existente, que tem fallback CPU."""
import runpy
import sys

if __name__ == '__main__':
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError('PyTorch CUDA indisponível; instale torch/torchaudio com CUDA antes da diarização.')
    sys.argv = sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name='__main__')

"""Roda uma solução contra o modelo simulado. Usado por teste_offline.py.

Uso: python testes/_executar.py solucoes/p2 avaliar
     python testes/_executar.py solucoes/p3 perguntas "pergunta 1" "pergunta 2" ...
Respostas para input() (confirmação humana) vêm da variável RESPOSTAS_INPUT, separadas por "|".
"""
import builtins
import os
import runpy
import sys

pasta, modo, *perguntas = sys.argv[1:]
sys.path.insert(0, os.path.abspath(pasta))
respostas = iter(os.getenv("RESPOSTAS_INPUT", "").split("|"))
builtins.input = lambda prompt="": (print(prompt, end=""), next(respostas))[1]

import agente  # noqa: E402

if agente.PROVEDOR == "openrouter":  # redireciona a API externa para o servidor local
    from openai import OpenAI
    agente.cliente = OpenAI(base_url=os.environ["URL_SIMULADA"] + "/v1", api_key="teste")

if modo == "avaliar":
    runpy.run_path("avaliar.py", run_name="__main__")
else:
    historico = None
    for pergunta in perguntas:
        print(f"\nvocê> {pergunta}")
        texto, trajetoria, historico = agente.rodar(pergunta, historico=historico)
        for t in trajetoria:
            print(f"  [passo {t['passo']}] {t['ferramenta']}({t['args']}) -> {str(t['saida'])[:90]}")
        print(f"agente> {texto}")
        print(f"(mensagens no histórico: {len(historico)})")

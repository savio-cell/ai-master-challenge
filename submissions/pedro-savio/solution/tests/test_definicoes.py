"""Guarda do registro de métricas (docs/definicoes-de-metricas.md): toda função citada tem que existir."""
import importlib
import re
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs" / "definicoes-de-metricas.md"


def _referencias():
    return sorted(set(re.findall(r"`(leadscorer\.[A-Za-z_\.]+)`", DOC.read_text(encoding="utf-8"))))


def _resolve(ref: str):
    partes = ref.split(".")
    for i in range(len(partes), 0, -1):  # tenta o maior módulo importável e resolve o resto por atributo
        try:
            obj = importlib.import_module(".".join(partes[:i]))
        except ModuleNotFoundError:
            continue
        for attr in partes[i:]:
            obj = getattr(obj, attr)
        return obj
    raise AssertionError(f"módulo não encontrado para {ref}")


def test_registro_existe_e_cita_funcoes():
    assert DOC.exists() and len(_referencias()) >= 8


def test_toda_funcao_citada_no_registro_existe():
    for ref in _referencias():
        assert callable(_resolve(ref)), ref


def test_scripts_de_analise_citados_existem():
    analysis = Path(__file__).resolve().parents[1] / "analysis"
    for nome in set(re.findall(r"`analysis/([a-z_]+\.py)`", DOC.read_text(encoding="utf-8"))):
        assert (analysis / nome).exists(), nome

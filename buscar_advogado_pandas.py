import sys
import json
import unicodedata
import zipfile
from pathlib import Path

import pandas as pd

# Advogado-alvo da busca (pode ser sobrescrito via argv[2]).
ADVOGADO_PADRAO = "GISELE GOMES DIAS DIONIZIO ALVES"


def normalizar(texto: str) -> str:
    """Remove acentos, espaços extras e deixa em maiúsculas para comparar nomes."""
    if not texto:
        return ""
    nfkd = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    return " ".join(sem_acento.upper().split())


def iter_items(zip_path: Path):
    """Percorre cada arquivo .json do ZIP e gera (nome_arquivo, item)."""
    with zipfile.ZipFile(zip_path) as zf:
        nomes_json = [n for n in zf.namelist() if n.lower().endswith(".json")]
        print(f"[*] {len(nomes_json)} arquivo(s) JSON dentro de {zip_path.name}")
        for nome in sorted(nomes_json):
            with zf.open(nome) as fp:
                try:
                    dados = json.load(fp)
                except json.JSONDecodeError as e:
                    print(f"    !! falha ao ler {nome}: {e}")
                    continue
            itens = dados.get("items", []) if isinstance(dados, dict) else []
            for item in itens:
                yield nome, item


def advogado_no_item(item: dict, alvo_norm: str) -> dict | None:
    """Retorna os dados do advogado se ele constar na comunicação; senão None."""
    for vinculo in item.get("destinatarioadvogados") or []:
        adv = vinculo.get("advogado") or {}
        if normalizar(adv.get("nome")) == alvo_norm:
            return adv
    return None


def buscar_df(zip_path: Path, alvo: str) -> pd.DataFrame:
    """Varre o ZIP e devolve um DataFrame com as comunicações do advogado."""
    alvo_norm = normalizar(alvo)
    linhas = []
    total = 0
    for arquivo, item in iter_items(zip_path):
        total += 1
        adv = advogado_no_item(item, alvo_norm)
        if adv is None:
            continue
        destinatarios = [d.get("nome") for d in item.get("destinatarios") or []]
        linhas.append(
            {
                "arquivo": arquivo,
                "id": item.get("id"),
                "data": item.get("datadisponibilizacao") or item.get("data_disponibilizacao"),
                "tribunal": item.get("siglaTribunal"),
                "orgao": item.get("nomeOrgao"),
                "tipo_comunicacao": item.get("tipoComunicacao"),
                "classe": item.get("nomeClasse"),
                "numero_processo": item.get("numeroprocessocommascara") or item.get("numero_processo"),
                "advogado_nome": adv.get("nome"),
                "advogado_oab": f"{adv.get('numero_oab')}/{adv.get('uf_oab')}",
                "link": item.get("link"),
                "destinatarios": " | ".join(destinatarios),
                "texto": item.get("texto"),
            }
        )
    print(f"[*] {total} comunicações varridas, {len(linhas)} com o advogado.")

    colunas = [
        "arquivo", "id", "data", "tribunal", "orgao", "tipo_comunicacao",
        "classe", "numero_processo", "advogado_nome", "advogado_oab",
        "link", "destinatarios", "texto",
    ]
    df = pd.DataFrame(linhas, columns=colunas)
    if not df.empty:
        df["data"] = pd.to_datetime(df["data"], format="%d/%m/%Y", errors="coerce")
    return df


def main() -> int:
    if len(sys.argv) > 1:
        zip_path = Path(sys.argv[1])
    else:
        downloads = Path(__file__).parent / "downloads"
        zips = sorted(downloads.glob("*.zip"), key=lambda p: p.stat().st_mtime)
        if not zips:
            print("Nenhum ZIP encontrado em downloads/. Informe o caminho como argumento.")
            return 1
        zip_path = zips[-1]

    alvo = sys.argv[2] if len(sys.argv) > 2 else ADVOGADO_PADRAO

    if not zip_path.exists():
        print(f"Arquivo não encontrado: {zip_path}")
        return 1

    print(f"[*] ZIP : {zip_path}")
    print(f"[*] Busca: {alvo}")
    df = buscar_df(zip_path, alvo)

    # opções de exibição para ver o DataFrame inteiro no terminal
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 60)

    print("\n=== DataFrame (visão resumida) ===")
    if df.empty:
        print("(nenhum registro encontrado)")
    else:
        print(df[["data", "numero_processo", "tipo_comunicacao", "classe", "orgao", "advogado_oab"]])

        print("\n=== Resumo ===")
        print(f"Total de publicações : {len(df)}")
        print(f"Período              : {df['data'].min():%d/%m/%Y} a {df['data'].max():%d/%m/%Y}")
        print("\nPor tipo de comunicação:")
        print(df["tipo_comunicacao"].value_counts().to_string())

    # salva o DataFrame para reuso (Excel/CSV)
    base = zip_path.with_name(f"{zip_path.stem}__{normalizar(alvo).replace(' ', '_')}_df")
    df.to_csv(base.with_suffix(".csv"), index=False, encoding="utf-8-sig")
    print(f"\n[*] CSV salvo em {base.with_suffix('.csv')}")
    try:
        df.to_excel(base.with_suffix(".xlsx"), index=False)
        print(f"[*] XLSX salvo em {base.with_suffix('.xlsx')}")
    except ModuleNotFoundError:
        print("[i] Para gerar .xlsx instale: py -m pip install openpyxl")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

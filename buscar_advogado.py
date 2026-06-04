import sys
import csv
import json
import unicodedata
import zipfile
from pathlib import Path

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


def buscar(zip_path: Path, alvo: str) -> list[dict]:
    """Varre o ZIP e devolve as comunicações em que o advogado aparece."""
    alvo_norm = normalizar(alvo)
    encontrados = []
    total = 0
    for arquivo, item in iter_items(zip_path):
        total += 1
        adv = advogado_no_item(item, alvo_norm)
        if adv is None:
            continue
        destinatarios = [d.get("nome") for d in item.get("destinatarios") or []]
        encontrados.append(
            {
                "arquivo": arquivo,
                "id": item.get("id"),
                "data_disponibilizacao": item.get("datadisponibilizacao")
                or item.get("data_disponibilizacao"),
                "tribunal": item.get("siglaTribunal"),
                "orgao": item.get("nomeOrgao"),
                "tipo_comunicacao": item.get("tipoComunicacao"),
                "classe": item.get("nomeClasse"),
                "numero_processo": item.get("numeroprocessocommascara")
                or item.get("numero_processo"),
                "advogado_nome": adv.get("nome"),
                "advogado_oab": f"{adv.get('numero_oab')}/{adv.get('uf_oab')}",
                "link": item.get("link"),
                "destinatarios": destinatarios,
                "texto": item.get("texto"),
            }
        )
    print(f"[*] {total} comunicações varridas, {len(encontrados)} com o advogado.")
    return encontrados


def salvar(resultados: list[dict], base: Path) -> None:
    """Grava os resultados em JSON e CSV ao lado do ZIP."""
    json_out = base.with_suffix(".json")
    json_out.write_text(
        json.dumps(resultados, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[*] JSON salvo em {json_out}")

    if not resultados:
        return
    csv_out = base.with_suffix(".csv")
    colunas = [c for c in resultados[0] if c != "destinatarios"]
    with open(csv_out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=colunas + ["destinatarios"])
        writer.writeheader()
        for r in resultados:
            linha = {k: r.get(k) for k in colunas}
            linha["destinatarios"] = " | ".join(r.get("destinatarios") or [])
            writer.writerow(linha)
    print(f"[*] CSV salvo em {csv_out}")


def main() -> int:
    if len(sys.argv) > 1:
        zip_path = Path(sys.argv[1])
    else:
        # padrão: pega o ZIP mais recente da pasta downloads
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
    resultados = buscar(zip_path, alvo)

    for r in resultados:
        print("-" * 70)
        print(f"  Processo : {r['numero_processo']}")
        print(f"  Órgão    : {r['orgao']}")
        print(f"  Tipo     : {r['tipo_comunicacao']}  |  Classe: {r['classe']}")
        print(f"  Data     : {r['data_disponibilizacao']}")
        print(f"  Advogado : {r['advogado_nome']} (OAB {r['advogado_oab']})")
        if r["link"]:
            print(f"  Link     : {r['link']}")

    base = zip_path.with_name(f"{zip_path.stem}__{normalizar(alvo).replace(' ', '_')}")
    salvar(resultados, base)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

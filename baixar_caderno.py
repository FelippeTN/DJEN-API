import sys
import json
from pathlib import Path

import requests

API_BASE = "https://comunicaapi.pje.jus.br/api/v1/caderno"
HEADERS = {
    "User-Agent": "PJe-DataCollector/1.0",
    "Accept": "application/json",
}
TIMEOUT = 60


def obter_link_zip(data: str, tribunal: str = "TJSP", caderno: str = "D") -> dict:
    """Consulta o endpoint e retorna o JSON com a URL do ZIP."""
    url = f"{API_BASE}/{tribunal}/{data}/{caderno}"
    print(f"[1/2] GET {url}")
    resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    print(f"      status={resp.status_code} content-type={resp.headers.get('Content-Type')}")
    resp.raise_for_status()

    # tenta interpretar como JSON; se não for, mostra os bytes brutos
    try:
        return resp.json()
    except json.JSONDecodeError:
        print("Resposta não é JSON. Conteúdo bruto:")
        print(resp.text[:2000])
        raise


def baixar_zip(url_zip: str, destino: Path) -> Path:
    """Baixa o ZIP em streaming para o caminho destino."""
    print(f"[2/2] GET {url_zip}")
    with requests.get(url_zip, headers=HEADERS, timeout=TIMEOUT, stream=True) as r:
        print(f"      status={r.status_code} content-type={r.headers.get('Content-Type')} "
              f"size={r.headers.get('Content-Length')}")
        r.raise_for_status()
        destino.parent.mkdir(parents=True, exist_ok=True)
        with open(destino, "wb") as f:
            for chunk in r.iter_content(chunk_size=64 * 1024):
                if chunk:
                    f.write(chunk)
    print(f"      salvo em {destino} ({destino.stat().st_size} bytes)")
    return destino


def main() -> int:
    data = sys.argv[1] if len(sys.argv) > 1 else "2026-05-22"
    tribunal = sys.argv[2] if len(sys.argv) > 2 else "TJRJ"
    caderno = sys.argv[3] if len(sys.argv) > 3 else "D"

    payload = obter_link_zip(data, tribunal, caderno)
    print("Resposta JSON:")
    print(json.dumps(payload, indent=2, ensure_ascii=False))

    # a resposta esperada é {"url": "..."}, mas o nome do campo pode variar.
    url_zip = (
        payload.get("url")
        or payload.get("link")
        or payload.get("arquivo")
        or payload.get("downloadUrl")
    )
    if not url_zip:
        print("Não foi possível localizar o campo de URL na resposta.")
        return 1

    nome_arquivo = f"caderno_{tribunal}_{data}_{caderno}.zip"
    destino = Path(__file__).parent / "downloads" / nome_arquivo
    baixar_zip(url_zip, destino)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

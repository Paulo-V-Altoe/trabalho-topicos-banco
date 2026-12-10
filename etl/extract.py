"""Etapa 1 do ETL: inventário e leitura dos arquivos .7z do MTE.

    python etl/extract.py              lista o inventário (base, ano, tipo, tamanho)
    python etl/extract.py --hash       grava também o SHA-256 em logs/inventario.csv

Quem descompacta de fato é o staging.py, usando a classe FluxoDescompactado.
O .txt não é gravado em disco: a RAIS descompactada passa de 200 GB e não cabe
no disco, e gravar os temporários deixava o processo lento.
"""
import argparse
import csv
import hashlib
import io
import queue
import re
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

import py7zr
from py7zr.io import Py7zIO, WriterFactory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config.caminhos import DIR_CAGED, DIR_RAIS, LOGS  # noqa: E402

_CAGED_LEGADO = re.compile(r"CAGEDEST_(\d{2})(\d{4})\.7z$", re.I)
_CAGED_NOVO = re.compile(r"CAGED(MOV|FOR|EXC)(\d{4})(\d{2})\.7z$", re.I)
# arquivos de estabelecimentos da RAIS não são usados, o modelo usa só os vínculos
_RAIS_IGNORAR = re.compile(r"^(ESTB\d{4}|RAIS_ESTAB_PUB)\.7z$", re.I)


@dataclass
class Arquivo:
    base: str        # caged | rais
    ano: int
    tipo: str        # EST (CAGED legado), MOV, FOR, EXC, VINC (RAIS)
    caminho: Path

    @property
    def nome(self) -> str:
        return self.caminho.stem


def inventario(bases=("caged", "rais"), anos=None) -> list[Arquivo]:
    itens = []
    if "caged" in bases:
        for p in sorted(DIR_CAGED.rglob("*.7z")):
            if m := _CAGED_LEGADO.search(p.name):
                itens.append(Arquivo("caged", int(m[2]), "EST", p))
            elif m := _CAGED_NOVO.search(p.name):
                itens.append(Arquivo("caged", int(m[2]), m[1].upper(), p))
    if "rais" in bases:
        for pasta in sorted(d for d in DIR_RAIS.iterdir() if d.is_dir() and d.name.isdigit()):
            for p in sorted(pasta.glob("*.7z")):
                if not _RAIS_IGNORAR.match(p.name):
                    itens.append(Arquivo("rais", int(pasta.name), "VINC", p))
    if anos:
        itens = [i for i in itens if i.ano in anos]
    return itens


def sha256(caminho: Path, bloco: int = 8 << 20) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        while b := f.read(bloco):
            h.update(b)
    return h.hexdigest()


class FluxoDescompactado(io.RawIOBase):
    """Lê o arquivo de dentro do .7z sem gravá-lo em disco.

    Uma thread descompacta com o py7zr e coloca blocos de 8 MB numa fila, e este
    objeto funciona como um arquivo aberto para leitura. Durante a leitura ele
    converte de latin1 para UTF-8 quando precisa (o leitor de CSV só aceita UTF-8),
    conta as linhas e os bytes do arquivo original para a validação e guarda o
    primeiro bloco sem conversão, de onde saem o cabeçalho e a amostra.
    Sem isso seria preciso gravar uns 250 GB de .txt temporário.
    """

    _FIM = object()

    def __init__(self, arquivo: Path, bloco: int = 8 << 20):
        super().__init__()
        self._fila: queue.Queue = queue.Queue(maxsize=8)
        self._erro: list[BaseException] = []
        self._bloco = bloco
        self.membros: list[str] = []
        self.bytes = 0
        self.linhas = 0
        self._ultimo = b"\n"
        self._pend = memoryview(b"")
        self._fim = False
        self.converter_latin1 = False
        threading.Thread(target=self._produzir, args=(arquivo,), daemon=True).start()
        self.inicio = self._pegar()  # primeiro bloco cru, ainda não consumido
        self._inicio_pendente = True

    # Produtor: roda na thread e enche a fila
    def _produzir(self, arquivo: Path):
        fluxo = self

        class Escritor(Py7zIO):
            def __init__(self):
                self.buf = bytearray()
                self.tam = 0

            def write(self, b):
                self.buf += b
                self.tam += len(b)
                if len(self.buf) >= fluxo._bloco:
                    fluxo._fila.put(bytes(self.buf))
                    self.buf.clear()
                return len(b)

            def descarregar(self):
                if self.buf:
                    fluxo._fila.put(bytes(self.buf))
                    self.buf.clear()

            def read(self, size=None):
                return b""

            def seek(self, offset, whence=0):
                return 0

            def flush(self):
                pass

            def size(self):
                return self.tam

        class Fabrica(WriterFactory):
            def __init__(self):
                self.escritores = []

            def create(self, nome):
                fluxo.membros.append(nome)
                if len(fluxo.membros) > 1:
                    raise RuntimeError(f"{arquivo.name}: mais de um arquivo dentro do .7z")
                e = Escritor()
                self.escritores.append(e)
                return e

        try:
            fab = Fabrica()
            with py7zr.SevenZipFile(arquivo) as z:
                z.extractall(factory=fab)
            for e in fab.escritores:
                e.descarregar()
        except BaseException as e:  # repassado ao consumidor
            self._erro.append(e)
        finally:
            self._fila.put(self._FIM)

    # Consumidor: leitura feita pelo pyarrow
    def _pegar(self) -> bytes:
        b = self._fila.get()
        if b is self._FIM:
            self._fim = True
            if self._erro:
                raise self._erro[0]
            return b""
        self.bytes += len(b)
        self.linhas += b.count(b"\n")
        self._ultimo = b[-1:]
        return b

    def _converter(self, b: bytes) -> bytes:
        return b.decode("latin-1").encode("utf-8") if self.converter_latin1 else b

    def readable(self):
        return True

    def readinto(self, destino) -> int:
        while not len(self._pend):
            if self._inicio_pendente:
                self._inicio_pendente = False
                self._pend = memoryview(self._converter(self.inicio))
            elif self._fim:
                return 0
            else:
                self._pend = memoryview(self._converter(self._pegar()))
        n = min(len(destino), len(self._pend))
        destino[:n] = self._pend[:n]
        self._pend = self._pend[n:]
        return n

    def linhas_de_dados(self) -> int:
        """Linhas do arquivo original sem o cabeçalho (chamar após ler tudo)."""
        return self.linhas + (0 if self._ultimo in (b"\n", b"") else 1) - 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hash", action="store_true", help="calcula SHA-256 e grava logs/inventario.csv")
    args = ap.parse_args()

    itens = inventario()
    resumo = {}
    for i in itens:
        chave = (i.base, i.ano)
        n, mb = resumo.get(chave, (0, 0))
        resumo[chave] = (n + 1, mb + i.caminho.stat().st_size / 1e6)
    for (base, ano), (n, mb) in sorted(resumo.items()):
        print(f"{base:5} {ano}  {n:3} arquivos  {mb:8,.0f} MB")
    print(f"total: {len(itens)} arquivos")

    if args.hash:
        LOGS.mkdir(exist_ok=True)
        with open(LOGS / "inventario.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["base", "ano", "tipo", "arquivo", "bytes", "sha256"])
            for i in itens:
                w.writerow([i.base, i.ano, i.tipo, i.caminho.name, i.caminho.stat().st_size, sha256(i.caminho)])
        print(f"gravado {LOGS / 'inventario.csv'}")


if __name__ == "__main__":
    main()

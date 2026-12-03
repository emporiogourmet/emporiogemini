"""Roda todas as baterias de teste do Emporio Gourmet e mostra um resumo.

Uso:  python3 testes/rodar_todos.py
Requisitos: Python 3 com Playwright (pip install playwright && python -m playwright install chromium)

Os testes usam um Firebase simulado: nada é gravado no projeto real.
"""
import glob, os, re, subprocess, sys, time

PASTA = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(PASTA)

def main():
    servidor = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "--bind", "127.0.0.1"],
                                cwd=RAIZ, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)   # o teste de instalação (13) usa este servidor local
    total_ok, total_falhas, linhas = 0, 0, []
    try:
        for arq in sorted(glob.glob(os.path.join(PASTA, "[0-9]*.py"))):
            nome = os.path.basename(arq)
            t0 = time.time()
            r = subprocess.run([sys.executable, arq], capture_output=True, text=True, timeout=1800)
            saida = r.stdout + r.stderr
            m = re.search(r"RESULTADO.*?: (\d+) (?:verificações )?OK, (\d+) falharam", saida)
            if m:
                ok, falhas = int(m.group(1)), int(m.group(2))
            else:
                ok, falhas = 0, 1   # a bateria nem terminou: conta como falha
            total_ok += ok; total_falhas += falhas
            status = "OK   " if falhas == 0 and m else "FALHA"
            linhas.append(f"{status} {nome:<46} {ok:>4} ok  {falhas:>3} falhas  ({time.time()-t0:.0f}s)")
            if falhas or not m:
                linhas.append("        " + "\n        ".join(saida.strip().splitlines()[-6:]))
    finally:
        servidor.terminate()
    print("\n".join(linhas))
    print(f"\nTOTAL: {total_ok} verificações OK, {total_falhas} falharam")
    return 1 if total_falhas else 0

if __name__ == "__main__":
    sys.exit(main())

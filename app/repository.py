import sqlite3
from pathlib import Path

CAMINHO_BANCO = "dados/historico.db"

def obter_conexao():
    conexao = sqlite3.connect(CAMINHO_BANCO, timeout=60.0)
    conexao.execute("PRAGMA journal_mode=WAL;") #modo Write-Ahead Logging permite processamento mais rápido de grandes volumes de dados
    conexao.execute("PRAGMA synchronous=NORMAL;") #proteção contra corrupção do banco com o modo WAL ativado
    conexao.execute("PRAGMA cache_size=-32000;") #32MB
    conexao.execute("PRAGMA temp_store=MEMORY;")
    return conexao

def preparar_banco_para_insercao():
    Path("dados").mkdir(exist_ok=True)
    if Path(CAMINHO_BANCO).exists():
        Path(CAMINHO_BANCO).unlink() #Limpa banco a cada execução do endpoint /processar-historico
        
    conexao = obter_conexao()
    cursor = conexao.cursor()
    cursor.execute("CREATE TABLE historico (id TEXT PRIMARY KEY)")
    return conexao, cursor

def inserir_lote(cursor, lote: list[tuple]):
    cursor.executemany("INSERT OR IGNORE INTO historico (id) VALUES (?)", lote)

def finalizar_insercao(conexao):
    conexao.commit()
    conexao.close()

def verificar_lote_sqlite(identificadores: list[str]) -> set:
    conexao = obter_conexao()
    cursor = conexao.cursor()
    encontrados = set()
    
    for i in range(0, len(identificadores), 900):
        chunk = identificadores[i:i+900]
        placeholders = ",".join(["?"] * len(chunk))
        query = f"SELECT id FROM historico WHERE id IN ({placeholders})"
        cursor.execute(query, chunk)
        
        for linha in cursor.fetchall():
            encontrados.add(linha[0])
            
    conexao.close()
    return encontrados
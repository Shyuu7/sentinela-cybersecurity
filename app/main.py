import json
import time
import os
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException

from app.bloom_filter import BloomFilter
from app import repository
from app.enums import Classificacao, VerificacaoDefinitiva
from app.schemas import RequisicaoConsultaIndividual, RequisicaoHistorico, RequisicaoConsultasLote

app = FastAPI(title="Sentinela Cybersecurity")

ultima_execucao_timestamp = None

#============= PROCESSAMENTO INICIAL =============
@app.post("/processar-historico")
def processar_historico(req: RequisicaoHistorico):
    global ultima_execucao_timestamp
    
    caminho = Path(req.caminho_arquivo)
    if not caminho.exists():
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
    
    conexao, cursor = repository.preparar_banco_para_insercao()
    
    filtro = BloomFilter(req.quantidade_entradas, req.taxa_falso_positivo)
    
    inicio = time.perf_counter()
    lote_sqlite = []
    
    with open(caminho, "r", encoding="utf-8") as arquivo:
        for linha in arquivo:
            ident = linha.strip()
            if not ident: continue
            
            filtro.adicionar(ident)
            
            lote_sqlite.append((ident,))
            
            if len(lote_sqlite) >= 100000:
                repository.inserir_lote(cursor, lote_sqlite)
                lote_sqlite.clear()
                
    if lote_sqlite:
        repository.inserir_lote(cursor, lote_sqlite)
        
    repository.finalizar_insercao(conexao)
    
    filtro.salvar("dados/bloom.filter")
    tempo_total = time.perf_counter() - inicio
    
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    ultima_execucao_timestamp = timestamp
    
    metricas_historico = {
        "timestamp": timestamp,
        "tempo_processamento_segundos": round(tempo_total, 2),
        "memoria_filtro_bytes": filtro.memoria_ocupada_bytes(),
        "quantidade_bits": filtro.quantidade_bits,
        "quantidade_hashes": filtro.quantidade_hashes
    }
    
    with open(f"dados/metricas_historico_{timestamp}.json", "w") as f:
        json.dump(metricas_historico, f)

    return {
        "status": "sucesso",
        "timestamp": timestamp,
        "tempo_processamento_segundos": round(tempo_total, 2),
        "memoria_filtro_bytes": filtro.memoria_ocupada_bytes(),
        "quantidade_bits": filtro.quantidade_bits,
        "quantidade_hashes": filtro.quantidade_hashes
    }

#============= CONSULTA INDIVIDUAL =============
@app.post("/consulta-individual")
def processar_consulta_individual(req: RequisicaoConsultaIndividual):
    caminho_filtro = Path("dados/bloom.filter")
    if not caminho_filtro.exists():
        raise HTTPException(status_code=400, detail="Histórico não processado. Rode /processar-historico primeiro.")

    filtro = BloomFilter.carregar("dados/bloom.filter")
    inicio = time.perf_counter()
    
    ident = req.identificador
    
    possivelmente_conhecido = filtro.consultar(ident)
    
    if not possivelmente_conhecido:
        tempo_total = time.perf_counter() - inicio
        return {
            "identificador": ident,
            "classificacao_preliminar": Classificacao.DEFINITIVAMENTE_DESCONHECIDO,
            "verificacao_definitiva": VerificacaoDefinitiva.DISPENSADA,
            "tempo_consulta_segundos": round(tempo_total, 6)
        }
    
    encontrados = repository.verificar_lote_sqlite([ident])
    
    if ident in encontrados:
        verificacao = VerificacaoDefinitiva.ENCONTRADO
    else:
        verificacao = VerificacaoDefinitiva.NAO_ENCONTRADO
        
    tempo_total = time.perf_counter() - inicio    
    return {
        "identificador": ident,
        "classificacao_preliminar": Classificacao.POSSIVELMENTE_CONHECIDO,
        "verificacao_definitiva": verificacao,
        "tempo_consulta_segundos": round(tempo_total, 6)
    }

#============= CONSULTA EM LOTE =============
@app.post("/consulta-lote")
def processar_consultas_lote(req: RequisicaoConsultasLote):
    global ultima_execucao_timestamp
    
    if not ultima_execucao_timestamp:
        raise HTTPException(status_code=400, detail="Rode /processar-historico primeiro.")
    
    caminho_consultas = Path(req.caminho_arquivo)
    if not caminho_consultas.exists():
        raise HTTPException(status_code=404, detail="Arquivo de consultas não encontrado.")
    
        
    filtro = BloomFilter.carregar("dados/bloom.filter")
    inicio = time.perf_counter()
    
    total_consultas = 0
    dispensadas = 0
    verificacoes = 0
    falsos_positivos = 0
    encontrados = 0
    
    suspeitos = []
    
    timestamp = ultima_execucao_timestamp
    
    caminho_saida = f"dados/resultados_{timestamp}.txt"
    caminho_temp = f"dados/temp_{timestamp}.tmp"
    
    with open(caminho_temp, "w", encoding="utf-8") as temp:
        with open(caminho_consultas, "r", encoding="utf-8") as f:
            for linha in f:
                ident = linha.strip()
                if not ident: continue
                total_consultas += 1
                
                if filtro.consultar(ident):
                    verificacoes += 1
                    suspeitos.append(ident)
                    temp.write(f"{ident}\n")
                    temp.write(f"Classificação: {Classificacao.POSSIVELMENTE_CONHECIDO.value}\n")
                    temp.write("||STATUS_DEFINITIVO||\n")
                else:
                    dispensadas += 1
                    temp.write(f"{ident}\n")
                    temp.write(f"Classificação: {Classificacao.DEFINITIVAMENTE_DESCONHECIDO.value}\n")
                    temp.write(f"Verificação definitiva: {VerificacaoDefinitiva.DISPENSADA.value}\n\n")
                    
    confirmados_no_banco = repository.verificar_lote_sqlite(suspeitos)
    
    for ident in suspeitos:
        if ident in confirmados_no_banco:
            encontrados += 1
        else:
            falsos_positivos += 1
                
    tempo_total = time.perf_counter() - inicio
    desconhecidos_reais = total_consultas - encontrados
    taxa_fp = falsos_positivos / desconhecidos_reais if desconhecidos_reais > 0 else 0

    with open(caminho_saida, "w", encoding="utf-8") as out:
        out.write("=" * 60 + "\n")
        out.write("RELATÓRIO DE EXECUÇÃO - SENTINELA CYBERSECURITY\n")
        out.write("=" * 60 + "\n")
        out.write(f"Tempo total de consultas: {tempo_total:.2f} segundos\n")
        out.write(f"Total de consultas processadas: {total_consultas}\n")
        out.write(f"Consultas dispensadas: {dispensadas}\n")
        out.write(f"Verificações definitivas realizadas: {verificacoes}\n")
        out.write(f"Alarmes falsos identificados: {falsos_positivos}\n")
        out.write(f"Taxa de alarmes falsos: {taxa_fp:.4f} ({taxa_fp*100:.2f}%)\n")
        out.write("=" * 60 + "\n\n")
        out.write("========== DETALHAMENTO DAS CLASSIFICAÇÕES ==========\n\n")

        with open(caminho_temp, "r", encoding="utf-8") as temp:
            ident_atual = ""
            for linha_temp in temp:
                if linha_temp.startswith("USR-"):
                    ident_atual = linha_temp.strip()
                    out.write(linha_temp)
                elif linha_temp == "||STATUS_DEFINITIVO||\n":
                    if ident_atual in confirmados_no_banco:
                        status = VerificacaoDefinitiva.ENCONTRADO.value
                    else:
                        status = VerificacaoDefinitiva.NAO_ENCONTRADO.value
                    out.write(f"Verificação definitiva: {status}\n\n")
                else:
                    out.write(linha_temp)
                    
    os.remove(caminho_temp)

    metricas_lote = {
        "timestamp": timestamp,
        "tempo_consultas_segundos": round(tempo_total, 2),
        "total_consultas": total_consultas,
        "dispensadas": dispensadas,
        "verificacoes_definitivas": verificacoes,
        "falsos_positivos": falsos_positivos,
        "taxa_observada_alarmes_falsos": round(taxa_fp, 4),
        "arquivo_resultados": caminho_saida
    }
    
    with open(f"dados/metricas_lote_{timestamp}.json", "w") as f:
        json.dump(metricas_lote, f)

    return metricas_lote


#============= RELATORIO =============
@app.get("/relatorio")
def gerar_relatorio(timestamp: str = None):
    global ultima_execucao_timestamp
    
    if not timestamp:
        timestamp = ultima_execucao_timestamp #se o parametro não for passado, carrega o da última execução
        
    if not timestamp:
        raise HTTPException(status_code=400, detail="Nenhuma execução encontrada. Rode o histórico e o lote primeiro.")
    
    caminho_hist = Path(f"dados/metricas_historico_{timestamp}.json")
    caminho_lote = Path(f"dados/metricas_lote_{timestamp}.json")
    
    if not caminho_hist.exists() or not caminho_lote.exists():
        raise HTTPException(status_code=404, detail=f"Métricas para o timestamp {timestamp} não encontradas.")
        
    with open(caminho_hist, "r") as f:
        hist = json.load(f)
        
    with open(caminho_lote, "r") as f:
        lote = json.load(f)
        
    caminho_txt = f"dados/relatorio_final_{timestamp}.txt"

    relatorio = {
        "desempenho_e_memoria": {
            "tempo_construcao_historico_segundos": hist["tempo_processamento_segundos"],
            "memoria_filtro_bloom_bytes": hist["memoria_filtro_bytes"],
            "quantidade_bits_filtro": hist["quantidade_bits"],
            "quantidade_hashes_por_item": hist["quantidade_hashes"],
            "tempo_processamento_consultas_segundos": lote["tempo_consultas_segundos"]
        },
        "qualidade_das_classificacoes": {
            "total_consultas_processadas": lote["total_consultas"],
            "consultas_dispensadas_pelo_filtro": lote["dispensadas"],
            "verificacoes_definitivas_realizadas": lote["verificacoes_definitivas"],
            "alarmes_falsos": lote["falsos_positivos"],
            "taxa_observada_alarmes_falsos": lote["taxa_observada_alarmes_falsos"]
        },
        "arquivo_relatorio": caminho_txt
    }
    
    with open(caminho_txt, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("RELATÓRIO COMPLETO DE EXECUÇÃO\n")
        f.write("=" * 60 + "\n\n")
        
        f.write("MÉTRICAS DE DESEMPENHO E MEMÓRIA\n")
        f.write(f"Tempo de processamento do histórico: {hist['tempo_processamento_segundos']} s\n")
        f.write(f"Tempo de processamento das consultas: {lote['tempo_consultas_segundos']} s\n")
        f.write(f"Memória ocupada pelo Bloom Filter: {hist['memoria_filtro_bytes']} bytes\n")
        f.write(f"Configuração do filtro: {hist['quantidade_bits']} bits / {hist['quantidade_hashes']} hashes\n\n")
        
        f.write("QUALIDADE DAS CLASSIFICAÇÕES\n")
        f.write(f"Total de consultas processadas: {lote['total_consultas']}\n")
        f.write(f"Consultas poupadas do banco (Dispensadas): {lote['dispensadas']}\n")
        f.write(f"Idas ao banco (Verificações definitivas): {lote['verificacoes_definitivas']}\n")
        f.write(f"Alarmes falsos: {lote['falsos_positivos']}\n")
        
        taxa_pct = lote['taxa_observada_alarmes_falsos'] * 100
        f.write(f"Taxa de alarmes falsos observada: {lote['taxa_observada_alarmes_falsos']:.4f} ({taxa_pct:.2f}%)\n")

    return relatorio
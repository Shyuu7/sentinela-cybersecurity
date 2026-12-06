import os
import json
from fastapi.testclient import TestClient
import pytest
from app.main import app

client = TestClient(app)

def carregar_configuracoes(): #fallback para caso o arquivo de config seja deletado
    caminho_json = "tests/configuracoes.json"
    if os.path.exists(caminho_json):
        with open(caminho_json, "r", encoding="utf-8") as f:
            return json.load(f)
    
    return [
        {"nome": "A", "taxa": 0.05},
        {"nome": "B", "taxa": 0.01},
        {"nome": "C", "taxa": 0.001},
        {"nome": "D", "taxa": 0.1}
    ]

def test_avaliacao_experimental():
    caminho_consultas = "dados/consultas.txt"
    caminho_historico = "dados/historico.txt"
    
    if not os.path.exists(caminho_historico):
        pytest.fail(f"Arquivo {caminho_historico} não encontrado.")
        
    with open(caminho_historico, "r", encoding="utf-8") as arq:
        total_historico_arquivo = sum(1 for linha in arq if linha.strip())
        
    if not os.path.exists(caminho_consultas):
        pytest.fail(f"Arquivo {caminho_consultas} não encontrado. Gere os dados primeiro.")
        
    with open(caminho_consultas, "r", encoding="utf-8") as arq:
        total_consultas_arquivo = sum(1 for linha in arq if linha.strip())
        
    print(f"\nTotal de identificadores detectados no histórico.txt: {total_historico_arquivo}")
    print(f"Total de consultas detectadas no arquivo consultas.txt: {total_consultas_arquivo}")
    
    configuracoes = carregar_configuracoes()
    print(f"Configurações carregadas: {[c['nome'] for c in configuracoes]}")
    
    with open("tests/resultados_experimento.txt", "w", encoding="utf-8") as f:
        f.write("="*200 + "\n")
        f.write("AVALIAÇÃO EXPERIMENTAL\n")
        f.write("="*200 + "\n\n")
        
        resultados = []

        for config in configuracoes:
            nome = config["nome"]
            taxa = config["taxa"]
            
            print(f"\nProcessando configuração {nome} (Taxa Alvo: {taxa*100}%)...")

            resp_hist = client.post("/processar-historico", json={
                "caminho_arquivo": caminho_historico,
                "quantidade_entradas": total_historico_arquivo,
                "taxa_falso_positivo": taxa
            })
            
            assert resp_hist.status_code == 200, "Falha ao processar histórico"
            dados_hist = resp_hist.json()

            resp_lote = client.post("/consulta-lote", json={
                "caminho_arquivo": caminho_consultas
            })
            
            assert resp_lote.status_code == 200, "Falha ao processar lote"
            dados_lote = resp_lote.json()
            
            assert dados_lote["total_consultas"] == total_consultas_arquivo, \
                f"API processou {dados_lote['total_consultas']} mas o arquivo tem {total_consultas_arquivo}"
                
            print(f"Memória do Filtro: {dados_hist['memoria_filtro_bytes'] / (1024*1024):.2f} MB")
            print(f"Tempo Histórico: {dados_hist['tempo_processamento_segundos']:.2f}s")
            print(f"Tempo Consulta: {dados_lote['tempo_consultas_segundos']:.2f}s")
            print(f"Dispensadas: {dados_lote['dispensadas']}")
            print(f"Verificações no BD: {dados_lote['verificacoes_definitivas']}")
            print(f"Alarmes Falsos: {dados_lote['falsos_positivos']}")
            print(f"Taxa Observada: {dados_lote['taxa_observada_alarmes_falsos']*100:.4f}%")
            
            caminho_relatorio_config = f"tests/relatorio_config_{nome}.txt"
            
            with open(caminho_relatorio_config, "w", encoding="utf-8") as rf:
                rf.write(f"RELATÓRIO DA CONFIGURAÇÃO {nome} (Taxa Alvo: {taxa*100}%)\n")
                rf.write("="*50 + "\n")
                rf.write(f"Memória do Filtro: {dados_hist['memoria_filtro_bytes'] / (1024*1024):.2f} MB\n")
                rf.write(f"Tempo Histórico: {dados_hist['tempo_processamento_segundos']:.2f}s\n")
                rf.write(f"Tempo Consulta: {dados_lote['tempo_consultas_segundos']:.2f}s\n")
                rf.write(f"Total de Consultas: {dados_lote['total_consultas']}\n")
                rf.write(f"Dispensadas: {dados_lote['dispensadas']}\n")
                rf.write(f"Verificações Definitivas: {dados_lote['verificacoes_definitivas']}\n")
                rf.write(f"Alarmes Falsos: {dados_lote['falsos_positivos']}\n")
                rf.write(f"Taxa de Alarmes Falsos: {dados_lote['taxa_observada_alarmes_falsos']*100:.4f}%\n")
                
            resp_relatorio = client.get("/relatorio")
            assert resp_relatorio.status_code == 200, "Falha ao gerar relatório consolidado"
            
            caminho_relatorio = resp_relatorio.json().get("arquivo_relatorio")
            
            print(f"\n--- CONTEÚDO DO RELATÓRIO ({caminho_relatorio}) ---")
            if os.path.exists(caminho_relatorio):
                with open(caminho_relatorio, "r", encoding="utf-8") as arq_rel:
                    print(arq_rel.read())
            else:
                print("Arquivo não encontrado no disco.")
            print("--------------------------------------------------")
                
            resultados.append({
                "Config": nome,
                "Taxa Alvo": f"{taxa*100}%",
                "Memória (MB)": f"{dados_hist['memoria_filtro_bytes'] / (1024*1024):.2f}",
                "T. Histórico (s)": f"{dados_hist['tempo_processamento_segundos']:.2f}",
                "T. Consulta (s)": f"{dados_lote['tempo_consultas_segundos']:.2f}",
                "Dispensadas": dados_lote['dispensadas'],
                "Verif. Def.": dados_lote['verificacoes_definitivas'],
                "Alarmes Falsos": dados_lote['falsos_positivos'],
                "Taxa Observada": f"{dados_lote['taxa_observada_alarmes_falsos']*100:.2f}%"
            })

        cabecalho = list(resultados[0].keys())
        
        f.write(f"{' | '.join(f'{c:<20}' for c in cabecalho)}\n")
        f.write("-" * 200 + "\n")

        for linha in resultados:
            valores = [str(linha[c]) for c in cabecalho]
            f.write(f"{' | '.join(f'{v:<20}' for v in valores)}\n")
            
        f.write("="*200 + "\n")
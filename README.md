# Sentinela Cybersecurity
Sistema de verificação de identificadores históricos baseado em um Bloom Filter implementado em Python.

O projeto recebe um arquivo com identificadores históricos, constrói uma estrutura compacta de pré-verificação e utiliza SQLite para confirmar definitivamente os identificadores classificados como possivelmente conhecidos.

## Funcionalidades

- Processamento incremental de arquivos históricos.
- Configuração da quantidade esperada de registros.
- Configuração da taxa desejada de alarmes falsos.
- Bloom Filter implementado pelo projeto.
- Consulta individual de identificadores.
- Consulta em lote de identificadores.
- Verificação definitiva por SQLite.
- Exportação detalhada dos resultados com timestamp.
- Métricas de memória, tempo e qualidade das classificações.
- Avaliação experimental automatizada com diferentes taxas de falsos positivos.

## Tecnologias utilizadas

- Python 3.11 ou superior
- FastAPI
- SQLite (com otimizações de I/O e cache)
- MurmurHash 3
- Pydantic
- pytest
- Uvicorn

A biblioteca `mmh3` é utilizada somente para calcular funções de hash auxiliares. A estrutura principal do Bloom Filter foi implementada diretamente no projeto, no arquivo `bloom_filter.py`.

## Estrutura do projeto
```
sentinela-cybersecurity/
├── app/
│   ├── bloom_filter.py
│   ├── enums.py
│   ├── main.py
│   ├── repository.py
│   └── schemas.py
├── dados/
│   ├── .gitkeep
│   └── (artefatos gerados em tempo de execução)
├── tests/
│   ├── test_bloom_filter.py
│   ├── test_experimento.py
│   └── configuracoes.json
├── util/
│   └── gerar_txts.py
├── pyproject.toml
├── run.py
└── README.md
```

## Pré-requisitos

- Python 3.11 ou superior
- Ambiente virtual (opcional)

## Geração dos dados de teste (Opcional)
Os arquivos `historico.txt` e `consultas.txt` são grandes e não estão versionados no Git. Para gerá-los com os volumes padrão (2M e 500k), execute:

```python
uv run python util/gerar_txts.py
```

O script de geração aceita parâmetros dinâmicos. Para ver as opções, use `--help`:

```python
uv run python util/gerar_txts.py --n-historico 100000 --n-consultas 20000 --prop-conhecidos 0.5
```

## Instalação
Na raiz do projeto, crie e ative o ambiente virtual:

```python
python -m venv .venv
..venv\Scripts\Activate.ps1
```

Instale as dependências:

```python
pip install fastapi uvicorn mmh3 pydantic pytest httpx2
```

Se estiver utilizando uv (recomendado):

```python
uv sync
```

## Execução da API
Execute o servidor:

```python
python run.py
```

ou

```python
uv run run.py
```

A API estará disponível em `http://127.0.0.1:8000`.
A documentação interativa (Swagger) estará disponível em `http://127.0.0.1:8000/docs`.

## Processamento do histórico
Envie uma requisição `POST` para `/processar-historico`.

Exemplo de corpo:

```json
{
"caminho_arquivo": "dados/historico.txt",
"quantidade_entradas": 2000000,
"taxa_falso_positivo": 0.01
}
```

O processo:

1. Lê o arquivo em streaming (economia de memória).
2. Popula o Bloom Filter e insere no SQLite na mesma passada.
3. Salva o filtro em `dados/bloom.filter`.
4. Gera um arquivo de métricas versionado: `dados/metricas_historico_{timestamp}.json`.

## Consulta individual
Envie uma requisição `POST` para `/consulta-individual`.

Exemplo:

```json
{
"identificador": "USR-92AC110F"
}
```

## Consulta em lote
Envie uma requisição `POST` para `/consulta-lote`.

Exemplo:

```json
{
"caminho_arquivo": "dados/consultas.txt"
}
```
O endpoint processa o arquivo em streaming, aplica o Bloom Filter, e usa o SQLite apenas para os suspeitos.
Ele gera:

- `dados/resultados_{timestamp}.txt`: classificação detalhada.
- `dados/metricas_lote_{timestamp}.json`: métricas da execução.

## Relatório consolidado
Envie uma requisição `GET` para `/relatorio`.

Por padrão, ele lê os dados da última execução realizada. Se quiser um relatório de uma execução antiga, passe o timestamp via query string (ex: `/relatorio?timestamp=2026-12-04_14-30-00`).

O endpoint gera o arquivo `dados/relatorio_final_{timestamp}.txt` com todos os dados de desempenho e qualidade.

## Detalhes Técnicos e Otimizações

- **Bloom Filter:** Usa um `bytearray` nativo do Python (economia de memória). Implementa Double Hashing com `mmh3` e sementes independentes.
- **Streaming:** Nenhum arquivo é carregado inteiro na memória. A leitura, o processamento e a escrita são feitos linha a linha (ou em lotes controlados).
- **SQLite Otimizado:** O banco usa `journal_mode=WAL`, `synchronous=NORMAL` e cache de 32 MB (`cache_size=-32000`), garantindo inserções e leituras rápidas sem sobrecarregar a RAM.
- **Separação de Responsabilidades:** Todas as queries SQL estão isoladas em `repository.py`. O `main.py` apenas orquestra as chamadas.

## Garantia contra falsos negativos
O Bloom Filter pode produzir falsos positivos, mas não falsos negativos em condições normais:

- Identificadores presentes no histórico ativam todas as posições correspondentes.
- Nenhum identificador processado corretamente deverá ser considerado definitivamente desconhecido.

## Avaliação experimental
O teste automatizado lê as configurações do arquivo `tests/configuracoes.json`. Você pode adicionar, remover ou alterar as taxas e configurações desejadas editando apenas esse arquivo.

Conteúdo padrão do `tests/configuracoes.json`:
```json
[
    {"nome": "A", "taxa": 0.05},
    {"nome": "B", "taxa": 0.01},
    {"nome": "C", "taxa": 0.001},
    {"nome": "D", "taxa": 0.1}
]
```

O parâmetro `quantidade_entradas` é calculado automaticamente com base na quantidade de linhas presente no arquivo `historico.txt`.

Para rodar a avaliação completa e ver os relatórios parciais no terminal:

```python
uv run pytest tests/test_experimento.py -s
```

O teste gera a tabela comparativa final em `tests/resultados_experimento.txt` e um relatório consolidado por configuração na pasta `dados/`.

Exemplo de resultado registrado:

| Configuração | Taxa Alvo | Memória | Tempo Histórico | Tempo Consultas | Dispensadas | Verificações | Alarmes falsos | Taxa Observada |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 5% | 1,49 MB | 6,34 s | 1,28 s | 332197 | 167803 | 17662 | 5,05% |
| B | 1% | 2,29 MB | 7,31 s | 1,37 s | 346416 | 153584 | 3443 | 0,98% |
| C | 0,1% | 3,43 MB | 8,06 s | 1,55 s | 349499 | 150501 | 360 | 0,10% |
| D | 10,0% | 1,14 MB | 6,41s | 1,30s | 314809 | 185191 | 35050 | 10,02% |

## Análise dos resultados
A configuração de 5% utiliza menos memória, mas produz mais consultas encaminhadas ao SQLite e uma taxa observada maior. O Bloom Filter fica mais compacto, porém menos seletivo.

A configuração de 0,1% exige aproximadamente 3,43 MB, mas apresenta a menor quantidade de alarmes falsos e o menor custo de verificação definitiva. O tempo de construção aumenta conforme cresce a estrutura de bits.

## Arquivos gerados
Todos os artefatos são gerados na pasta `dados/` com timestamps para preservar o histórico de execuções:

- `dados/bloom.filter`: Filtro persistido (sobrescrito a cada treinamento).
- `dados/historico.db`: Repositório SQLite.
- `dados/metricas_historico_{timestamp}.json`: Métricas de construção.
- `dados/metricas_lote_{timestamp}.json`: Métricas das consultas.
- `dados/resultados_{timestamp}.txt`: Classificação detalhada.
- `dados/relatorio_final_{timestamp}.txt`: Relatório consolidado.

## Execução básica

1. (Opcional) Gerar os dados através do script `gerar_txts.py`.
2. Processar o histórico por `/processar-historico`.
3. Executar consultas individuais ou por `/consulta-lote`.
4. Consultar `/relatorio`.
5. Executar `pytest` para a avaliação experimental completa.

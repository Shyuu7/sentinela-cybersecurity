from app.bloom_filter import BloomFilter

def test_sem_falsos_negativos():
    filtro = BloomFilter(quantidade_entradas=1000, taxa_falso_positivo=0.01)
    
    itens = [f"USR-{i:08X}" for i in range(1000)]
    for item in itens:
        filtro.adicionar(item)
        
    #verifica se todos são encontrados
    for item in itens:
        assert filtro.consultar(item) is True, f"Falso negativo para {item}"

def test_taxa_falso_positivo():
    filtro = BloomFilter(quantidade_entradas=1000, taxa_falso_positivo=0.01)
    
    for i in range(1000):
        filtro.adicionar(f"USR-{i:08X}")
        
    falsos_positivos = 0
    total_desconhecidos = 1000
    
    #1000 itens desconhecidos
    for i in range(1000, 2000):
        if filtro.consultar(f"USR-{i:08X}"):
            falsos_positivos += 1
            
    taxa_observada = falsos_positivos / total_desconhecidos
    assert taxa_observada <= 0.02, f"Taxa de FP muito alta: {taxa_observada}"
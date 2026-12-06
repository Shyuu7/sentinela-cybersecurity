import math
import pickle
import mmh3

class BloomFilter:
    def __init__(self, quantidade_entradas: int, taxa_falso_positivo: float):
        #fórmula de livro para calcular o numero de bits no array -> m = ⌈ -n · ln(p) / (ln 2)² ⌉,
        # com p = taxa_falso_positivo e n = quantidade de elementos
        self.quantidade_bits = math.ceil(-quantidade_entradas * math.log(taxa_falso_positivo) / (math.log(2) ** 2))
        
        #fórmula de livro para calcular o numero de hashes por item -> k = ⌊ (m / n) · ln 2 ⌉,
        # com m = número de bits no array e n = quantidade de elementos
        self.quantidade_hashes = round((self.quantidade_bits / quantidade_entradas) * math.log(2))
        
        #construção do array de bytes
        self.array_bits = bytearray(math.ceil(self.quantidade_bits / 8))

    def _obter_posicoes(self, identificador: str) -> list[int]:
        #essa técnica de double hashing diminui a chance de colisão
        h1 = mmh3.hash(identificador, 0, signed=False)
        h2 = mmh3.hash(identificador, 1, signed=False) | 1 # |1 é truque para forçar o segundo hash a ser ímpar e diferente de zero
        
        posicoes = []
        for i in range(self.quantidade_hashes):
            posicao = (h1 + i * h2) % self.quantidade_bits
            posicoes.append(posicao)
        return posicoes

    def adicionar(self, identificador: str) -> None:
        for posicao in self._obter_posicoes(identificador):
            indice_byte = posicao // 8
            indice_bit = posicao % 8
            
            #acende o bit se encontrar
            self.array_bits[indice_byte] |= (1 << indice_bit)

    def consultar(self, identificador: str) -> bool:
        for posicao in self._obter_posicoes(identificador):
            indice_byte = posicao // 8
            indice_bit = posicao % 8
            
            #verificação por algum bit apagado
            if not (self.array_bits[indice_byte] & (1 << indice_bit)):
                return False 
                
        return True

    def memoria_ocupada_bytes(self) -> int:
        return len(self.array_bits)

    def salvar(self, caminho: str) -> None:
        with open(caminho, "wb") as arquivo:
            pickle.dump((self.quantidade_bits, self.quantidade_hashes, self.array_bits), arquivo)

    @classmethod
    def carregar(cls, caminho: str) -> "BloomFilter":
        with open(caminho, "rb") as arquivo:
            qtd_bits, qtd_hashes, array_bits = pickle.load(arquivo)
        
        #gambiarra para conseguir inicializar a classe antes de receber os parâmetros
        filtro = cls.__new__(cls) 
        filtro.quantidade_bits = qtd_bits
        filtro.quantidade_hashes = qtd_hashes
        filtro.array_bits = array_bits
        return filtro
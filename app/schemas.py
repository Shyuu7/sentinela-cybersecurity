from pydantic import BaseModel

class RequisicaoHistorico(BaseModel):
    caminho_arquivo: str
    taxa_falso_positivo: float
    quantidade_entradas: int

    model_config = {
        "json_schema_extra": {
            "example": {
                "caminho_arquivo": "dados/historico.txt",
                "taxa_falso_positivo": 0.01,
                "quantidade_entradas": 2000000
            }
        }
    }
    
class RequisicaoConsultaIndividual(BaseModel):
    identificador: str

    model_config = {
        "json_schema_extra": {
            "example": {
                "identificador": "USR-92AC110F"
            }
        }
    }

class RequisicaoConsultasLote(BaseModel):
    caminho_arquivo: str
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "caminho_arquivo": "dados/consultas.txt"
            }
        }
    }